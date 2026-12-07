"""Rendu Remotion d'un dossier de travail.

  python render.py --dir DOSSIER [--script script.json] [--out video.mp4] [--safe-zones] [--still SECONDES]

Lit script.json + segments.json + words.json + voice.wav dans DOSSIER, écrit props.json,
puis lance `remotion render` avec --public-dir=DOSSIER (staticFile("voice.wav") pointe dessus).
La composition ("Explication" ou "Histoire") est choisie d'après script.type.
--still N : rend seulement l'image à N secondes en PNG (contrôle visuel rapide).
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import time
from pathlib import Path

from common import REMOTION, emit, fail, ffmpeg_bin, log, read_json, write_json

COMPOSITIONS = {"explication": "Explication", "histoire": "Histoire", "ville": "Ville"}


def node_bin() -> str:
    p = os.environ.get("VF_NODE") or shutil.which("node") or r"C:\Program Files\nodejs\node.exe"
    if not Path(p).exists():
        fail("node.exe introuvable")
    return p


def build_props(run_dir: Path, script_path: Path, safe_zones: bool) -> dict:
    script = read_json(script_path)
    meta = read_json(run_dir / "segments.json")
    words = read_json(run_dir / "words.json")
    return {
        "script": script,
        "audio": "voice.wav",
        "duration": meta["duration"],
        "segments": meta["segments"],
        "words": words,
        "showSafeZones": safe_zones,
        "images": images(run_dir, len(script.get("scenes", []))),
    }


def images(run_dir: Path, n: int) -> dict | None:
    """Illustrations produites par illustrate.py (img_hook.svg, img_0.svg…), sinon None."""
    scenes = [f"img_{i}.svg" for i in range(n)]
    if not all((run_dir / f).exists() for f in scenes):
        return None
    return {"hook": "img_hook.svg" if (run_dir / "img_hook.svg").exists() else scenes[0], "scenes": scenes}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    ap.add_argument("--script", help="défaut : DOSSIER/script.json")
    ap.add_argument("--out", help="défaut : DOSSIER/video.mp4")
    ap.add_argument("--safe-zones", action="store_true", help="affiche les zones de l'interface (debug)")
    ap.add_argument("--still", type=float, help="rend une seule image (PNG) à ce temps en secondes")
    ap.add_argument("--thumb", action="store_true", help="rend seulement la miniature (thumbnail.jpg)")
    ap.add_argument("--concurrency", default=os.environ.get("VF_RENDER_CONCURRENCY", "50%"))
    args = ap.parse_args()

    run_dir = Path(args.dir).resolve()
    script_path = Path(args.script).resolve() if args.script else run_dir / "script.json"
    for f in (script_path, run_dir / "segments.json", run_dir / "words.json", run_dir / "voice.wav"):
        if not f.exists():
            fail(f"fichier manquant : {f}")

    props = build_props(run_dir, script_path, args.safe_zones)
    comp = "Ville" if props["script"].get("ville") else "Cartoon" if props["images"] else COMPOSITIONS.get(props["script"].get("type", ""))
    if not comp:
        fail(f"type inconnu : {props['script'].get('type')!r} (attendu : explication|histoire)")
    props_path = run_dir / "props.json"
    write_json(props_path, props)

    cli = REMOTION / "node_modules" / "@remotion" / "cli" / "remotion-cli.js"
    if not cli.exists():
        fail(f"Remotion non installé ({cli}) : lance `npm install` dans {REMOTION}")

    if args.thumb:
        thumb = render_thumb(cli, props_path, run_dir) if comp == "Ville" else None
        emit({"ok": bool(thumb), "thumbnail": str(thumb) if thumb else None})
        return
    if args.still is not None:
        out = Path(args.out).resolve() if args.out else run_dir / f"still_{args.still:g}s.png"
        cmd = [node_bin(), str(cli), "still", "src/index.ts", comp, str(out),
               f"--props={props_path}", f"--public-dir={run_dir}", f"--frame={round(args.still * 30)}"]
    else:
        out = Path(args.out).resolve() if args.out else run_dir / "video.mp4"
        cmd = [node_bin(), str(cli), "render", "src/index.ts", comp, str(out),
               f"--props={props_path}", f"--public-dir={run_dir}", f"--concurrency={args.concurrency}"]
    if comp == "Ville":
        cmd.append("--gl=swangle")  # 3D WebGL sans carte graphique (GitHub Actions)

    log(f"Rendu {comp} -> {out}")
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=REMOTION, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, encoding="utf-8", errors="replace")
    tail = "\n".join(proc.stdout.strip().splitlines()[-25:])
    log(tail)
    if proc.returncode != 0 or not out.exists():
        fail(f"échec du rendu Remotion (code {proc.returncode}) : {tail[-600:]}")
    thumb = render_thumb(cli, props_path, run_dir) if comp == "Ville" and args.still is None else None
    emit({"ok": True, "composition": comp, "video": str(out), "render_seconds": round(time.time() - t0, 1),
          "thumbnail": str(thumb) if thumb else None})


def render_thumb(cli: Path, props_path: Path, run_dir: Path) -> Path | None:
    """Miniature (composition Thumb) → thumbnail.jpg (< 2 Mo). Un échec ne bloque pas la vidéo."""
    png, jpg = run_dir / "thumbnail.png", run_dir / "thumbnail.jpg"
    p = subprocess.run([node_bin(), str(cli), "still", "src/index.ts", "Thumb", str(png), f"--props={props_path}",
                        f"--public-dir={run_dir}", "--gl=swangle"], cwd=REMOTION, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0 or not png.exists():
        log(f"miniature impossible : {p.stdout[-300:]}")
        return None
    subprocess.run([ffmpeg_bin(), "-v", "error", "-y", "-i", str(png), "-q:v", "3", str(jpg)], check=False)
    return jpg if jpg.exists() else None


if __name__ == "__main__":
    main()
