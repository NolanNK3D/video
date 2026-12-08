"""Prépare la publication TikTok manuelle (pas d'auto-post possible gratuitement).

  python tiktok.py --video final.mp4 --script script.json --name RUN_ID

Copie la vidéo dans output/a_poster_tiktok/RUN_ID.mp4 et écrit RUN_ID.txt
(titre, description + hashtags prêts à coller, lien YouTube si fourni).
"""
from __future__ import annotations

import argparse
import shutil
from pathlib import Path

from common import CHANNEL, TIKTOK, emit, fail, log, read_json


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
    inbox: dict = {"skipped": "chaîne sans TikTok auto"}
    if CHANNEL == "ville":
        try:
            from tiktok_api import upload_inbox
            inbox = upload_inbox(video)
        except Exception as e:  # noqa: BLE001 - TikTok ne doit jamais bloquer YouTube
            log(f"TikTok brouillon : échec ({e})")
            inbox = {"ok": False, "error": str(e)[:300]}
    emit({"ok": True, "video": str(dst), "txt": str(txt), "tiktok_inbox": inbox})


if __name__ == "__main__":
    main()
