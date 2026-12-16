"""Génère le script JSON d'une vidéo avec Claude Code (headless) et le valide.

  python generate_script.py --sujet "..." --type explication|histoire --out DOSSIER [--model sonnet]

- claude -p --output-format json --json-schema (sortie structurée), sans outils ni MCP.
- Validation par validate_script.py ; si invalide, nouvel essai avec la liste des erreurs (2 essais max).
- stdout : {"ok": true, "script": ".../script.json", ...} ou {"ok": false, "error": "..."} (code 1).
Fonctionne sous Windows et Linux (remplace l'ancien generate_script.ps1).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from common import LANG, ROOT, SCRIPTS, emit, fail, load_stats, log, read_json, write_json


def claude_bin() -> str:
    cfg = read_json(ROOT / "config.json").get("script", {}) if (ROOT / "config.json").exists() else {}
    for c in (os.environ.get("VF_CLAUDE"), cfg.get("claude"), shutil.which("claude"),
              str(Path.home() / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude"))):
        if c and Path(c).exists():
            return c
    fail("claude introuvable (installe Claude Code ou définis VF_CLAUDE)")


def ask_claude(prompt: str, schema: dict, model: str, system_file: Path, cwd: Path, timeout: int) -> tuple[int, str, str]:
    cmd = [claude_bin(), "-p", "--output-format", "json", "--json-schema", json.dumps(schema, ensure_ascii=False),
           "--model", model, "--system-prompt-file", str(system_file), "--tools", "", "--strict-mcp-config",
           "--setting-sources", "project", "--no-session-persistence"]
    try:
        p = subprocess.run(cmd, input=prompt, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return -1, "", f"délai dépassé ({timeout} s)"
    return p.returncode, p.stdout, p.stderr


def validate_ville(stdout: str, sujet: str = "") -> dict:
    """Contrôles du format « Dans cette ville » (le schéma JSON fait déjà l'essentiel)."""
    from validate_script import extract
    try:
        d = extract(stdout)
    except Exception as e:
        return {"ok": False, "errors": [f"JSON illisible : {e}"]}
    errs: list[str] = []
    cast_list = d.get("ville", {}).get("cast", [])
    cast = {c.get("id") for c in cast_list}
    for c in cast_list:  # cohérence : une fille ne devient pas un garçon d'une scène à l'autre
        g, h = c.get("gender"), c.get("hairStyle")
        if g == "fille" and h not in ("long", "bun"):
            errs.append(f"{c.get('id')} est une fille : hairStyle long ou bun (pas {h})")
        if g == "garçon" and h in ("long", "bun"):
            errs.append(f"{c.get('id')} est un garçon : hairStyle short, spiky, cap ou bald (pas {h})")
        if c.get("id") == "rico" and g != "garçon":
            errs.append("rico est un garçon")
    if "rico" not in cast:
        errs.append("le casting doit commencer par la mascotte rico")
    scenes = d.get("scenes", [])
    if not 8 <= len(scenes) <= 15:
        errs.append(f"{len(scenes)} scènes (attendu 9 à 13)")
    words = len(d.get("hook", "").split()) + sum(len(s.get("voiceover_text", "").split()) for s in scenes)
    if not 110 <= words <= 138:
        errs.append(f"{words} mots au total (attendu 118 à 132)")
    stages = [d.get("ville", {}).get("hook_stage", {})] + [s.get("stage", {}) for s in scenes]
    for i, st in enumerate(stages):
        bad = [a.get("id") for a in st.get("actors", []) if a.get("id") not in cast]
        if bad:
            errs.append(f"scène {i} : personnages inconnus {bad}")
        if not st.get("actors"):
            errs.append(f"scène {i} : aucun personnage")
        for a in st.get("actors", []):
            a["scale"] = max(0.3, min(3.0, float(a.get("scale") or 1)))
    compteur = bool(sujet) and not sujet.lower().startswith(("dans cette ville", "in this town"))  # titre libre
    start = "in this town" if LANG == "en" else "dans cette ville"
    if not compteur and not d.get("title", "").lower().startswith(start):
        errs.append(f"le titre doit commencer par « {start.capitalize()}, »")
    if errs:
        return {"ok": False, "errors": errs, "script": d}
    d["type"] = "ville"
    if compteur and not sujet[:1].isdigit():  # titre libre choisi exprès (format du top 30) : on le garde tel quel
        d["title"] = sujet.rstrip(" .")
    return {"ok": True, "script": d, "title": d["title"], "words": words}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sujet", required=True)
    ap.add_argument("--type", required=True, choices=["explication", "histoire", "ville"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="")
    ap.add_argument("--attempts", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args()

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cfg = read_json(ROOT / "config.json").get("script", {}) if (ROOT / "config.json").exists() else {}
    model = args.model or cfg.get("model") or "sonnet"
    ville = args.type == "ville"
    schema = read_json(SCRIPTS / ("script_schema_ville.json" if ville else "script_schema.json"))
    base = (SCRIPTS / ("prompt_ville.md" if ville else "prompt_script.md")).read_text(encoding="utf-8-sig")
    if ville and LANG == "en":
        base = (SCRIPTS / "prompt_ville_en.md").read_text(encoding="utf-8-sig") + base
    base = base.replace("{{SUJET}}", args.sujet).replace("{{TYPE}}", args.type)
    best = load_stats().get("best_hashtags")
    if best:
        base += ("\n\nHashtags qui marchent le mieux sur la chaîne (d'après ses statistiques) : " + " ".join(best)
                 + ". Reprends ceux qui correspondent au sujet, complète avec des hashtags précis du sujet.\n")
    script_path = out / "script.json"

    errors: list[str] = []
    previous = ""
    for attempt in range(1, args.attempts + 1):
        prompt = base
        if attempt > 1:
            prompt += ("\n\nATTENTION : ta proposition précédente a été refusée par le validateur pour ces raisons :\n- "
                       + "\n- ".join(errors) + f"\n\nProposition refusée :\n{previous}\n\n"
                       "Renvoie une version corrigée qui respecte TOUTES les règles.")
        log(f"Essai {attempt}/{args.attempts} : claude ({model}) pour '{args.sujet}' [{args.type}]")
        t0 = time.time()
        code, stdout, stderr = ask_claude(prompt, schema, model, SCRIPTS / "prompt_system.md", out, args.timeout)
        raw = out / f"claude_raw_{attempt}.json"
        raw.write_text(stdout, encoding="utf-8")
        log(f"  réponse en {time.time() - t0:.0f} s (code {code})")
        if code != 0 or not stdout.strip():
            errors = [f"échec de claude (code {code}) : {(stderr + ' ' + stdout).strip()[:400]}"]
            log(f"  {errors[0]}")
            continue

        if ville:
            res = validate_ville(stdout, args.sujet)
            if res.get("ok"):
                write_json(script_path, res["script"])
                log(f"  script valide : {res['words']} mots")
                emit({"ok": True, "script": str(script_path), "title": res["title"], "words": res["words"],
                      "attempts": attempt, "model": model})
                return
            errors = res["errors"]
            previous = json.dumps(res.get("script"), ensure_ascii=False, indent=2) if res.get("script") else stdout
            continue

        v = subprocess.run([sys.executable, str(SCRIPTS / "validate_script.py"), "--in", str(raw), "--type", args.type,
                            "--out", str(script_path)], capture_output=True, text=True, encoding="utf-8")
        if v.stderr.strip():
            log(v.stderr.rstrip())
        try:
            res = json.loads(v.stdout.strip().splitlines()[-1])
        except Exception:
            res = {"ok": False, "errors": [f"validateur illisible : {v.stdout[-300:]}"]}
        if res.get("ok"):
            log(f"  script valide : {res['words']} mots, environ {res['est_seconds']} s")
            emit({"ok": True, "script": str(script_path), "title": res["title"], "words": res["words"],
                  "est_seconds": res["est_seconds"], "attempts": attempt, "model": model})
            return
        errors = list(res.get("errors") or ["script invalide"])
        previous = json.dumps(res.get("script"), ensure_ascii=False, indent=2) if res.get("script") else stdout
    fail(f"script invalide après {args.attempts} essais : " + " | ".join(errors))


if __name__ == "__main__":
    main()
