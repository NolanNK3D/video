"""Gestion de sujets.csv (colonnes : sujet,type,statut).

  pick                          -> prend la 1re ligne "à faire", la passe en "en cours",
                                   crée le dossier de travail et renvoie un JSON.
  set --sujet "..." --statut fait|erreur|"à faire"
                                -> met à jour le statut de la ligne correspondante.
  list                          -> affiche le CSV.

Le statut intermédiaire "en cours" empêche deux exécutions (manuelle + planifiée)
de traiter le même sujet. Si une exécution plante sans repasser la ligne en
"erreur", remets-la à la main en "à faire".
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import sys
import tempfile
from datetime import datetime

from common import RUNS, SUJETS_CSV, emit, fail, log, norm, slugify, write_json

FIELDS = ["sujet", "type", "statut"]
TYPES = {"explication", "histoire", "ville"}
STATUTS = {"a faire": "à faire", "en cours": "en cours", "fait": "fait", "erreur": "erreur"}


def load() -> list[dict]:
    if not SUJETS_CSV.exists():
        fail(f"{SUJETS_CSV} introuvable")
    raw = SUJETS_CSV.read_bytes()
    text = None
    for enc in ("utf-8-sig", "cp1252"):  # Excel FR peut réenregistrer en cp1252
        try:
            text = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    sample = text[:2048]
    delim = ";" if sample.count(";") > sample.count(",") else ","  # Excel FR utilise ";"
    rows = list(csv.DictReader(io.StringIO(text), delimiter=delim))
    out = []
    for r in rows:
        r = {norm(k): (v or "").strip() for k, v in r.items() if k}
        if not r.get("sujet"):
            continue
        out.append({"sujet": r["sujet"], "type": norm(r.get("type", "")) or "explication",
                    "statut": STATUTS.get(norm(r.get("statut", "")), r.get("statut", "") or "à faire")})
    return out


def save(rows: list[dict]) -> None:
    # Écriture atomique : fichier temporaire puis remplacement.
    fd, tmp = tempfile.mkstemp(dir=SUJETS_CSV.parent, suffix=".csv")
    with os.fdopen(fd, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, SUJETS_CSV)


def cmd_pick(_args) -> None:
    rows = load()
    for i, r in enumerate(rows):
        if r["statut"] == "à faire":
            if r["type"] not in TYPES:
                fail(f"type invalide '{r['type']}' pour le sujet '{r['sujet']}' (attendu : explication|histoire)")
            r["statut"] = "en cours"
            save(rows)
            run_id = datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + slugify(r["sujet"])
            run_dir = RUNS / run_id
            run_dir.mkdir(parents=True, exist_ok=True)
            write_json(run_dir / "topic.json", {"sujet": r["sujet"], "type": r["type"], "run_id": run_id})
            log(f"Sujet choisi (ligne {i + 2}) : {r['sujet']} [{r['type']}]")
            emit({"ok": True, "found": True, "sujet": r["sujet"], "type": r["type"],
                  "run_id": run_id, "run_dir": str(run_dir)})
            return
    log("Aucun sujet 'à faire' dans sujets.csv")
    emit({"ok": True, "found": False})


def cmd_set(args) -> None:
    statut = STATUTS.get(norm(args.statut))
    if not statut:
        fail(f"statut inconnu '{args.statut}'")
    rows = load()
    target = norm(args.sujet)
    # Priorité à la ligne "en cours" (celle que le workflow traite), sinon première correspondance.
    matches = [r for r in rows if norm(r["sujet"]) == target]
    if not matches:
        fail(f"sujet introuvable : {args.sujet}")
    row = next((r for r in matches if r["statut"] == "en cours"), matches[0])
    old = row["statut"]
    row["statut"] = statut
    save(rows)
    log(f"'{row['sujet']}' : {old} -> {statut}")
    emit({"ok": True, "sujet": row["sujet"], "old": old, "statut": statut})


def cmd_list(_args) -> None:
    for i, r in enumerate(load()):
        log(f"{i + 2:>3}  [{r['statut']:^8}]  {r['type']:<11}  {r['sujet']}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("pick")
    s = sub.add_parser("set")
    s.add_argument("--sujet", required=True)
    s.add_argument("--statut", required=True)
    sub.add_parser("list")
    args = p.parse_args()
    {"pick": cmd_pick, "set": cmd_set, "list": cmd_list}[args.cmd](args)


if __name__ == "__main__":
    main()
