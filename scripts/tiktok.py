"""Prépare la publication TikTok manuelle (pas d'auto-post possible gratuitement).

  python tiktok.py --video final.mp4 --script script.json --name RUN_ID

Copie la vidéo dans output/a_poster_tiktok/RUN_ID.mp4 et écrit RUN_ID.txt
(titre, description + hashtags prêts à coller, lien YouTube si fourni).
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from common import TIKTOK, emit, fail, read_json


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--name", required=True)
    ap.add_argument("--youtube-url", default="")
    args = ap.parse_args()

    video = Path(args.video)
    if not video.exists():
        fail(f"vidéo introuvable : {video}")
    s = read_json(args.script)
    TIKTOK.mkdir(parents=True, exist_ok=True)
    dst = TIKTOK / f"{args.name}.mp4"
    shutil.copy2(video, dst)
    caption = f"{s.get('description', '').strip()} {' '.join(s.get('hashtags', []))}".strip()
    txt = TIKTOK / f"{args.name}.txt"
    lines = [
        f"TITRE : {s.get('title', '')}",
        "",
        "LÉGENDE À COLLER DANS TIKTOK :",
        caption,
    ]
    if args.youtube_url:
        lines += ["", f"YouTube : {args.youtube_url}"]
    txt.write_text("\n".join(lines) + "\n", encoding="utf-8-sig")  # BOM : le Bloc-notes affiche bien les accents
    emit({"ok": True, "video": str(dst), "txt": str(txt)})


if __name__ == "__main__":
    main()
