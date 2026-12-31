"""Minuit 3D : lit les votes A/B dans les commentaires d'un épisode.

  python scripts/votes.py --title "Ne réponds jamais si on frappe 3 fois… (Épisode 1)"

Un vote par personne (le dernier compte). Égalité ou aucun vote : A.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import emit, log, norm  # noqa: E402

VOTE_RE = re.compile(r"^\W*(?:option\s*|choix\s*|je\s*(?:dis|choisis|vote)\s*|moi\s*)?([ab])\b", re.I)


def parse_vote(text: str) -> str | None:
    t = re.sub(r"<[^>]+>", " ", text or "").strip()
    if {w.upper() for w in re.findall(r"\b[ab]\b", t, re.I)} == {"A", "B"}:
        return None  # « A ou B ? » : pas un vote
    m = VOTE_RE.match(t)
    if m:
        return m.group(1).upper()
    words = re.findall(r"\b[ab]\b", t, re.I)  # « A !!! », « je prends la B »
    letters = {w.upper() for w in words}
    return letters.pop() if len(letters) == 1 and len(t) <= 15 else None  # « il a peur » ne compte pas


def find_video(yt, title: str) -> str | None:
    ch = yt.channels().list(part="contentDetails", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    want = norm(title)[:50]
    req = yt.playlistItems().list(part="snippet", playlistId=uploads, maxResults=50)
    for _ in range(2):  # les 100 dernières vidéos suffisent
        res = req.execute()
        for it in res.get("items", []):
            if norm(it["snippet"]["title"]).startswith(want):
                return it["snippet"]["resourceId"]["videoId"]
        req = yt.playlistItems().list_next(req, res)
        if req is None:
            break
    return None


def count_votes(yt, video_id: str) -> dict:
    votes: dict[str, str] = {}
    req = yt.commentThreads().list(part="snippet", videoId=video_id, maxResults=100, textFormat="plainText")
    for _ in range(10):
        res = req.execute()
        for it in res.get("items", []):
            c = it["snippet"]["topLevelComment"]["snippet"]
            v = parse_vote(c.get("textDisplay", ""))
            if v:
                votes[c.get("authorChannelId", {}).get("value") or c.get("authorDisplayName", "")] = v
        req = yt.commentThreads().list_next(req, res)
        if req is None:
            break
    return {"A": sum(v == "A" for v in votes.values()), "B": sum(v == "B" for v in votes.values())}


def comments_client(yt):
    """Lire des commentaires demande une autorisation très large (gérer la chaîne) : on préfère une simple clé
    d'API (lecture des données publiques seulement), secret YOUTUBE_API_KEY."""
    import os
    key = os.environ.get("YOUTUBE_API_KEY", "").strip()
    if not key:
        return yt
    from googleapiclient.discovery import build
    return build("youtube", "v3", developerKey=key, cache_discovery=False)


def winner(title: str) -> str:
    from upload_youtube import youtube_client
    yt = youtube_client()
    vid = find_video(yt, title)
    if not vid:
        log(f"  vote : vidéo « {title} » introuvable, option A")
        return "A"
    c = count_votes(comments_client(yt), vid)
    log(f"  vote sur {vid} : A={c['A']} B={c['B']}")
    return "B" if c["B"] > c["A"] else "A"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--title", required=True)
    args = ap.parse_args()
    emit({"ok": True, "winner": winner(args.title)})


if __name__ == "__main__":
    main()
