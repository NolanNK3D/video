"""Statistiques de la chaîne : quelles vidéos et quels hashtags marchent le mieux.

  python analytics.py        écrit stats.json (ou stats_<chaîne>.json)

Vues / likes / commentaires : API YouTube Data (jeton actuel).
Rétention (% regardé, abonnés gagnés) : API YouTube Analytics, si le jeton a le droit
yt-analytics.readonly (relancer --auth) et que l'API est activée dans Google Cloud.
Les vidéos de moins de 48 h ne comptent pas (pas encore de recul).
Ces stats servent à gen_topics.py (sujets dans l'esprit des meilleures vidéos) et
generate_script.py (hashtags qui marchent).
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from common import STATS, emit, log, write_json
from upload_youtube import get_credentials

ANALYTICS_SCOPE = "https://www.googleapis.com/auth/yt-analytics.readonly"


def main() -> None:
    from googleapiclient.discovery import build
    creds = get_credentials()
    yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
    ch = yt.channels().list(part="contentDetails,statistics", mine=True).execute()["items"][0]
    uploads = ch["contentDetails"]["relatedPlaylists"]["uploads"]
    ids = [it["contentDetails"]["videoId"] for it in
           yt.playlistItems().list(part="contentDetails", playlistId=uploads, maxResults=50).execute().get("items", [])]
    now = datetime.now(timezone.utc)
    videos = {}
    items = yt.videos().list(part="snippet,statistics,status", id=",".join(ids)).execute().get("items", []) if ids else []
    for v in items:
        pub = datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
        if v["status"].get("privacyStatus") != "public":
            continue
        st = v.get("statistics", {})
        videos[v["id"]] = {
            "id": v["id"], "title": v["snippet"]["title"], "published": v["snippet"]["publishedAt"][:10],
            "views": int(st.get("viewCount", 0)), "likes": int(st.get("likeCount", 0)),
            "comments": int(st.get("commentCount", 0)),
            "recent": now - pub < timedelta(hours=48),  # pas encore de recul : compté mais pas classé
            "hashtags": sorted({h.lower() for h in re.findall(r"#\w+", v["snippet"].get("description", ""))}),
        }

    retention = False
    if not creds.has_scopes([ANALYTICS_SCOPE]):
        log("Jeton sans accès Analytics (relancer --auth) : seulement vues/likes")
    else:
        try:
            ya = build("youtubeAnalytics", "v2", credentials=creds, cache_discovery=False)
            r = ya.reports().query(ids="channel==MINE", startDate=(now - timedelta(days=90)).strftime("%Y-%m-%d"),
                                   endDate=now.strftime("%Y-%m-%d"), dimensions="video", sort="-views",
                                   metrics="views,averageViewPercentage,averageViewDuration,subscribersGained",
                                   maxResults=200).execute()
            for vid, _views, pct, dur, subs in r.get("rows", []):
                if vid in videos:
                    videos[vid].update(retention_pct=round(pct, 1), avg_seconds=round(dur), subs_gained=int(subs))
            retention = True
            log(f"Accès Analytics OK ({len(r.get('rows', []))} ligne(s))")
        except Exception as e:
            log(f"API Analytics indisponible ({str(e)[:300]}) : seulement vues/likes")

    def score(v):  # vues, pondérées par la rétention et l'engagement quand on les a
        s = v["views"] * (1 + 10 * (v["likes"] + 2 * v["comments"]) / max(v["views"], 1))
        return s * (0.5 + v.get("retention_pct", 50) / 100)

    ranked = sorted((v for v in videos.values() if not v["recent"]), key=score, reverse=True)
    recent = [v for v in videos.values() if v["recent"]]
    tags: dict[str, list[float]] = {}
    for v in ranked:
        for h in v["hashtags"]:
            tags.setdefault(h, []).append(score(v))
    best_tags = [h for h, s in sorted(((h, sum(s) / len(s)) for h, s in tags.items() if len(s) >= 2),
                                      key=lambda x: -x[1])][:8]
    k = max(1, len(ranked) // 4)
    out = {"updated": now.strftime("%Y-%m-%d"), "retention": retention, "count": len(ranked),
           "top": [v["title"] for v in ranked[:k]] if len(ranked) >= 6 else [],
           "flop": [v["title"] for v in ranked[-k:]] if len(ranked) >= 6 else [],
           "best_hashtags": best_tags if len(ranked) >= 6 else [], "videos": ranked, "recent": recent,
           "total_views": sum(v["views"] for v in videos.values()),
           "subscribers": int(ch.get("statistics", {}).get("subscriberCount") or 0)}
    write_json(STATS, out)
    log(f"{len(ranked)} vidéo(s) analysée(s), rétention={'oui' if retention else 'non'}")
    for v in ranked[:3]:
        log(f"  ★ {v['views']} vues  {v.get('retention_pct', '?')}%  {v['title']}")
    emit({"ok": True, "videos": len(ranked), "retention": retention, "best_hashtags": best_tags})


if __name__ == "__main__":
    main()
