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

from common import ROOT, SCRIPTS, emit, fail, log, read_json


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


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sujet", required=True)
    ap.add_argument("--type", required=True, choices=["explication", "histoire"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="")
    ap.add_argument("--attempts", type=int, default=2)
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args()

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cfg = read_json(ROOT / "config.json").get("script", {}) if (ROOT / "config.json").exists() else {}
    model = args.model or cfg.get("model") or "sonnet"
    schema = read_json(SCRIPTS / "script_schema.json")
    base = (SCRIPTS / "prompt_script.md").read_text(encoding="utf-8-sig")
    base = base.replace("{{SUJET}}", args.sujet).replace("{{TYPE}}", args.type)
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
