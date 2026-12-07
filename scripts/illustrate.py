"""Illustrations cartoon (SVG) de chaque scène, dessinées par Claude Code (headless).

  python illustrate.py --dir DOSSIER [--workers 4]

Lit DOSSIER/script.json (character, hook_illustration, scenes[].illustration) et écrit
DOSSIER/img_hook.svg et DOSSIER/img_0.svg, img_1.svg… (1080x1920). Les appels sont faits en parallèle.
Une image ratée est retentée une fois ; si elle rate encore, la scène réutilise l'image précédente.
stdout : {"ok": true, "images": N, "failed": [...]}
"""
from __future__ import annotations

import argparse
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from common import ROOT, SCRIPTS, emit, fail, log, read_json
from generate_script import claude_bin

SVG_RE = re.compile(r"<svg\b.*?</svg>", re.S)


def draw(prompt: str, model: str, timeout: int = 420) -> str:
    p = subprocess.run([claude_bin(), "-p", "--model", model, "--system-prompt-file",
                        str(SCRIPTS / "prompt_illustration.md"), "--tools", "", "--strict-mcp-config",
                        "--setting-sources", "project", "--no-session-persistence"],
                       input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, cwd=ROOT)
    m = SVG_RE.search(p.stdout)
    if not m:
        raise RuntimeError(f"pas de SVG (code {p.returncode}) {p.stderr[-200:]}")
    svg = m.group(0)
    root = ET.fromstring(svg)  # lève une erreur si le SVG est mal formé
    if len(list(root.iter())) < 25:
        raise RuntimeError("SVG trop pauvre")
    if "viewBox" not in svg[:300]:
        svg = svg.replace("<svg", '<svg viewBox="0 0 1080 1920"', 1)
    return svg


def job(name: str, prompt: str, out: Path, model: str) -> tuple[str, str | None]:
    for attempt in (1, 2):
        t0 = time.time()
        try:
            out.write_text(draw(prompt, model), encoding="utf-8")
            log(f"  {name} : OK en {time.time() - t0:.0f} s")
            return name, None
        except Exception as e:  # noqa: BLE001
            log(f"  {name} : essai {attempt} raté ({e})")
            err = str(e)
    return name, err


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--model", default="sonnet")
    args = ap.parse_args()
    run = Path(args.dir)
    s = read_json(run / "script.json")
    char = s.get("character", "")
    base = f"PERSONNAGE PRINCIPAL (à dessiner exactement ainsi s'il apparaît) : {char}\n\n" if char else ""
    jobs = [("img_hook", base + f"SCÈNE À DESSINER (plan d'accroche, très expressif) : {s.get('hook_illustration') or s['hook']}")]
    for i, sc in enumerate(s["scenes"]):
        jobs.append((f"img_{i}", base + f"SCÈNE À DESSINER : {sc.get('illustration') or sc.get('visual_hint', '')}"))

    log(f"{len(jobs)} illustrations à dessiner ({args.workers} en parallèle)")
    with ThreadPoolExecutor(args.workers) as ex:
        results = list(ex.map(lambda j: job(j[0], j[1], run / f"{j[0]}.svg", args.model), jobs))
    failed = [n for n, err in results if err]
    names = [n for n, _ in jobs]
    # Secours : une image manquante reprend la précédente (ou la suivante pour la première).
    for i, n in enumerate(names):
        if not (run / f"{n}.svg").exists():
            src = next((run / f"{m}.svg" for m in names[i::-1] + names[i:] if (run / f"{m}.svg").exists()), None)
            if src:
                (run / f"{n}.svg").write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    if len(failed) == len(jobs):
        fail("aucune illustration n'a pu être dessinée")
    emit({"ok": True, "images": len(jobs) - len(failed), "failed": failed})


if __name__ == "__main__":
    main()
