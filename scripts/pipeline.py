"""Orchestration des étapes, appelée par n8n (une étape par nœud) ou en entier à la main.

  python pipeline.py pick                         choisit le sujet, crée le dossier (JSON avec run_dir)
  python pipeline.py <étape> --run DOSSIER        script | illustrate | voice | render | mix | upload | tiktok | done
  python pipeline.py fail --run DOSSIER [--step X] [--error "..."]   passe le sujet en "erreur"
  python pipeline.py all [--run DOSSIER]          enchaîne tout (sans n8n), "erreur" en cas d'échec

Chaque étape lit DOSSIER/topic.json et DOSSIER/state.json, appelle le script dédié avec des
arguments sous forme de liste (aucun passage par cmd.exe : les sujets avec & % " sont sans risque),
enregistre son résultat dans state.json et écrit une ligne JSON sur stdout.
Logs détaillés : DOSSIER/pipeline.log
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from common import FINAL, ROOT, SCRIPTS, emit, fail, log, read_json, write_json

PY = sys.executable
STEPS = ["script", "illustrate", "voice", "render", "mix", "upload", "tiktok", "done"]


def logfile(run: Path, msg: str) -> None:
    with open(run / "pipeline.log", "a", encoding="utf-8") as f:
        f.write(f"[{datetime.now():%H:%M:%S}] {msg}\n")


def run_tool(run: Path, step: str, cmd: list[str], timeout: int) -> dict:
    """Lance un script, journalise stderr, renvoie le JSON de sa dernière ligne stdout."""
    logfile(run, f"== {step} : {' '.join(Path(c).name if i < 2 else c for i, c in enumerate(cmd))}")
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{step} : délai dépassé ({timeout} s)")
    if p.stderr.strip():
        logfile(run, p.stderr.rstrip())
        log(p.stderr.rstrip()[-3000:])
    lines = [ln for ln in p.stdout.strip().splitlines() if ln.strip().startswith("{")]
    try:
        res = json.loads(lines[-1]) if lines else {}
    except json.JSONDecodeError:
        res = {}
    dt = round(time.time() - t0, 1)
    if p.returncode != 0 or not res.get("ok"):
        err = res.get("error") or res.get("errors") or p.stderr.strip()[-500:] or f"code {p.returncode}"
        logfile(run, f"ÉCHEC {step} ({dt} s) : {err}")
        raise RuntimeError(f"{step} : {err}")
    logfile(run, f"OK {step} ({dt} s)")
    res["seconds"] = dt
    return res


def load(run: Path) -> tuple[dict, dict]:
    if not (run / "topic.json").exists():
        fail(f"{run}/topic.json introuvable (dossier de travail invalide)")
    state = read_json(run / "state.json") if (run / "state.json").exists() else {}
    return read_json(run / "topic.json"), state


def save_step(run: Path, step: str, res: dict) -> None:
    state = read_json(run / "state.json") if (run / "state.json").exists() else {}
    state[step] = res
    write_json(run / "state.json", state)


def do_step(step: str, run: Path) -> dict:
    topic, state = load(run)
    s = lambda name: str(SCRIPTS / name)  # noqa: E731
    final = FINAL / f"{topic['run_id']}.mp4"

    if step == "script":
        res = run_tool(run, step, [PY, s("generate_script.py"), "--sujet", topic["sujet"], "--type", topic["type"],
                                   "--out", str(run)], 1400)
    elif step == "illustrate" and topic["type"] == "ville":
        res = {"ok": True, "skipped": "format ville : décors 3D, pas d'illustrations"}
    elif step == "illustrate":
        res = run_tool(run, step, [PY, s("illustrate.py"), "--dir", str(run)], 1500)
    elif step == "voice":
        res = run_tool(run, step, [PY, s("tts.py"), "--script", str(run / "script.json"), "--out", str(run)], 900)
    elif step == "render":
        res = run_tool(run, step, [PY, s("render.py"), "--dir", str(run)], 3600)
    elif step == "mix":
        res = run_tool(run, step, [PY, s("mix.py"), "--video", str(run / "video.mp4"), "--voice",
                                   str(run / "voice.wav"), "--out", str(final), "--type", topic["type"]], 600)
    elif step == "upload":
        res = run_tool(run, step, [PY, s("upload_youtube.py"), "--video", str(final),
                                   "--script", str(run / "script.json")], 1800)
    elif step == "tiktok":
        url = state.get("upload", {}).get("url", "")
        res = run_tool(run, step, [PY, s("tiktok.py"), "--video", str(final), "--script", str(run / "script.json"),
                                   "--name", topic["run_id"], "--youtube-url", url], 300)
    elif step == "done":
        res = run_tool(run, step, [PY, s("pick_topic.py"), "set", "--sujet", topic["sujet"], "--statut", "fait"], 60)
        res.update(youtube=state.get("upload", {}).get("url"), final=str(final))
    else:
        fail(f"étape inconnue : {step}")
    save_step(run, step, res)
    return res


def mark_failed(run: Path, step: str, error: str) -> dict:
    topic, _ = load(run)
    logfile(run, f"!! erreur à l'étape {step or '?'} : {error}")
    subprocess.run([PY, str(SCRIPTS / "pick_topic.py"), "set", "--sujet", topic["sujet"], "--statut", "erreur"],
                   cwd=ROOT, capture_output=True, text=True)
    save_step(run, "failed", {"step": step, "error": error, "at": datetime.now().isoformat(timespec="seconds")})
    return {"ok": True, "marked": "erreur", "sujet": topic["sujet"], "step": step, "error": error,
            "log": str(run / "pipeline.log")}


def pick() -> dict:
    p = subprocess.run([PY, str(SCRIPTS / "pick_topic.py"), "pick"], cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8")
    if p.stderr.strip():
        log(p.stderr.rstrip())
    res = json.loads(p.stdout.strip().splitlines()[-1])
    if p.returncode != 0 or not res.get("ok"):
        fail(res.get("error", "pick a échoué"))
    return res


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("action", choices=["pick", "all", "fail", *STEPS])
    ap.add_argument("--run")
    ap.add_argument("--step", default="")
    ap.add_argument("--error", default="")
    args = ap.parse_args()

    if args.action == "pick":
        emit(pick())
        return

    if args.action == "all":
        if args.run:
            run = Path(args.run)
        else:
            res = pick()
            if not res.get("found"):
                emit(res)
                return
            run = Path(res["run_dir"])
        current = ""
        try:
            t0 = time.time()
            for step in STEPS:
                current = step
                log(f"\n===== {step} =====")
                do_step(step, run)
            topic, state = load(run)
            emit({"ok": True, "sujet": topic["sujet"], "final": state["done"]["final"],
                  "youtube": state["upload"].get("url"), "seconds": round(time.time() - t0, 1)})
        except Exception as e:
            emit(mark_failed(run, current, str(e)))
            sys.exit(1)
        return

    if not args.run:
        fail("--run DOSSIER est requis")
    run = Path(args.run)
    if args.action == "fail":
        emit(mark_failed(run, args.step, args.error or "erreur signalée par n8n"))
        return
    try:
        emit({"ok": True, **do_step(args.action, run)})
    except Exception as e:
        fail(str(e))


if __name__ == "__main__":
    main()
