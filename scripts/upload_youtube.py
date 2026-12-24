"""Upload YouTube (Data API v3, OAuth "application de bureau").

  python upload_youtube.py --auth                       1re autorisation (ouvre le navigateur), crée le token
  python upload_youtube.py --check                      vérifie le token et affiche la chaîne
  python upload_youtube.py --video final.mp4 --script script.json [--privacy private|unlisted|public]

Fichiers (dossier secrets/, à ne jamais partager) :
  client_secret.json   identifiants OAuth téléchargés depuis Google Cloud Console
  youtube_token.json   jeton créé par --auth, rafraîchi automatiquement à chaque utilisation

Projet Google non audité : YouTube force les vidéos uploadées par l'API en PRIVÉ, quel que soit
--privacy. D'où "private" par défaut (config.json → youtube.privacy). Après un audit réussi,
passer youtube.privacy à "public".
"""
from __future__ import annotations

import argparse
import json
import os
import random
import time
from pathlib import Path

from common import CHANNEL, LANG, RICO, SECRETS, emit, fail, log, read_json

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",  # stats (analytics.py)
]
CLIENT_SECRET = SECRETS / "client_secret.json"
TOKEN = SECRETS / (f"youtube_token_{CHANNEL}.json" if CHANNEL else "youtube_token.json")  # un jeton par chaîne
CATEGORIES = {"explication": "27", "histoire": "27", "ville": "24"}  # le format Rico (type ville) sert aussi à la chaîne anglaise  # 27 = Éducation (24 = Divertissement)
RETRIABLE_STATUS = {500, 502, 503, 504}
# hashtags ajoutés à chaque vidéo, en plus de ceux écrits par Claude
CHANNEL_TAGS = {"": ["#shorts", "#minutemystere", "#lesavaistu", "#histoirevraie"],
                "town": ["#inthistown", "#story", "#roblox", "#animation", "#storytime", "#fyp", "#ricocubik"],
                "ville": ["#danscetteville", "#histoire", "#roblox", "#animation", "#storytime", "#pourtoi", "#fyp",
                          "#ricocubik"],
                "nuit": ["#histoirequifaitpeur", "#horreur", "#creepy", "#animation", "#storytime", "#pourtoi", "#fyp",
                         "#minuit3d"]}
# musiques de assets/music/ville : Kevin MacLeod, licence CC BY 4.0 (crédit obligatoire)
MUSIC_CREDIT = {"town": "Music: Kevin MacLeod (incompetech.com), licensed under CC BY 4.0",
                "ville": "Musique : Kevin MacLeod (incompetech.com), licence CC BY 4.0",
                "": "Musique : Kevin MacLeod (incompetech.com), licence CC BY 4.0",
                "nuit": "Musique : Kevin MacLeod (incompetech.com), licence CC BY 4.0"}


def publish_at() -> str | None:
    """Heure de mise en ligne programmée (config youtube.publish_hours, heure de Paris), selon VF_SLOT."""
    cfg = load_cfg()
    hours = cfg.get(f"publish_hours_{CHANNEL}") if CHANNEL else None
    hours = hours or cfg.get("publish_hours")
    if not hours:
        return None
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo
    tz = ZoneInfo(cfg.get(f"publish_tz_{CHANNEL}") or "Europe/Paris")
    slot = int(os.environ.get("VF_SLOT", "0"))
    now = datetime.now(tz)
    h = hours[slot % len(hours)]
    t = now.replace(hour=int(h), minute=int((h % 1) * 60), second=0, microsecond=0)
    if t <= now + timedelta(minutes=20):
        t += timedelta(days=1)
    return t.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_cfg() -> dict:
    from common import ROOT
    p = ROOT / "config.json"
    return read_json(p).get("youtube", {}) if p.exists() else {}


def authorize():
    from google_auth_oauthlib.flow import InstalledAppFlow
    if not CLIENT_SECRET.exists():
        fail(f"{CLIENT_SECRET} introuvable : télécharge le client OAuth depuis Google Cloud Console")
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET), SCOPES)
    log("Ouverture du navigateur pour autoriser l'accès à ta chaîne YouTube…")
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline",
                                  authorization_prompt_message="Si le navigateur ne s'ouvre pas, va sur : {url}",
                                  success_message="Autorisation réussie, tu peux fermer cet onglet.")
    TOKEN.write_text(creds.to_json(), encoding="utf-8")
    log(f"Jeton enregistré : {TOKEN}")
    return creds


def get_credentials():
    from google.auth.exceptions import RefreshError
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    env_token = os.environ.get("YOUTUBE_TOKEN_JSON", "").strip()  # GitHub Actions : contenu de youtube_token.json
    if env_token:
        try:
            creds = Credentials.from_authorized_user_info(json.loads(env_token))
        except Exception as e:
            fail(f"secret YOUTUBE_TOKEN_JSON invalide ({e}) : recopie tout le contenu de secrets/youtube_token.json")
        try:
            creds.refresh(Request())
        except RefreshError as e:
            fail(f"le jeton YouTube a expiré ou a été révoqué ({e}) : relance --auth sur le PC puis mets à jour "
                 "le secret YOUTUBE_TOKEN_JSON (et vérifie que l'appli Google est 'En production')")
        return creds
    if not TOKEN.exists():
        fail(f"pas de jeton ({TOKEN}) : lance d'abord  python scripts/upload_youtube.py --auth")
    creds = Credentials.from_authorized_user_file(str(TOKEN))
    if not creds.valid:
        if not creds.refresh_token:
            fail("jeton sans refresh_token : relance --auth")
        try:
            creds.refresh(Request())
        except RefreshError as e:
            fail(f"le jeton a expiré ou a été révoqué ({e}). Si l'appli est encore en mode 'Test', "
                 "passe-la 'En production' puis relance --auth")
        TOKEN.write_text(creds.to_json(), encoding="utf-8")
        log("Jeton rafraîchi")
    return creds


def youtube_client():
    from googleapiclient.discovery import build
    return build("youtube", "v3", credentials=get_credentials(), cache_discovery=False)


def channel_info(yt) -> dict:
    r = yt.channels().list(part="snippet,status", mine=True).execute()
    items = r.get("items", [])
    if not items:
        fail("aucune chaîne YouTube sur ce compte Google (crée-la sur youtube.com d'abord)")
    c = items[0]
    return {"channel_id": c["id"], "channel_title": c["snippet"]["title"]}


def upload(video: Path, script: dict, privacy: str, synthetic: bool, thumb: Path | None = None) -> dict:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    tags_all = script.get("hashtags", []) + CHANNEL_TAGS.get(CHANNEL, CHANNEL_TAGS[""])
    seen, hts = set(), []
    for h in tags_all:  # dédoublonnage, toujours "#" devant, sans espaces
        h = "#" + "".join(h.lstrip("#").split())
        if len(h) > 1 and h.lower() not in seen:
            seen.add(h.lower())
            hts.append(h)
    tags = [h.lstrip("#") for h in hts]
    if RICO:  # même ordre que les chaînes qui marchent : 5 fixes, 1 thème, #pourtoi #fyp
        core = CHANNEL_TAGS[CHANNEL]
        theme = [h for h in hts if h.lower() not in {c.lower() for c in core} and h.lower() != "#shorts"][:2]
        hts = core[:5] + theme + core[5:7]
    hashtags = " ".join(hts[:9])
    credit = MUSIC_CREDIT.get(CHANNEL, "")
    description = "\n\n".join(x for x in (script.get("description", "").strip(), hashtags, credit) if x)
    title = script["title"].replace("<", "").replace(">", "")
    emo = "".join(script.get("title_emojis", "").split())[:8]  # emojis seulement dans le titre YouTube, pas dans la vidéo
    if emo and not any(ord(c) > 0x2500 for c in title[-3:]):
        title = f"{title.rstrip()} {emo}"
    title = title[:100]
    body = {
        "snippet": {
            "title": title,
            "description": description[:4900],
            "tags": tags,
            "categoryId": CATEGORIES.get(script.get("type", ""), "27"),
            "defaultLanguage": LANG,
            "defaultAudioLanguage": LANG,
        },
        "status": {
            "privacyStatus": "private" if privacy == "scheduled" else privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": synthetic,
        },
    }
    if privacy == "scheduled" and (when := publish_at()):
        body["status"]["publishAt"] = when  # privée puis publique automatiquement à cette heure
        log(f"Mise en ligne programmée : {when} (UTC)")
    yt = youtube_client()
    media = MediaFileUpload(str(video), mimetype="video/mp4", chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=True)

    response, attempt = None, 0
    log(f"Upload de {video.name} ({video.stat().st_size / 1e6:.1f} Mo) en '{privacy}'…")
    while response is None:
        try:
            status, response = req.next_chunk()
            if status:
                log(f"  {int(status.progress() * 100)} %")
        except HttpError as e:
            if e.resp.status in RETRIABLE_STATUS and attempt < 6:
                attempt += 1
                wait = (2 ** attempt) + random.random()
                log(f"  erreur {e.resp.status}, nouvel essai dans {wait:.0f} s")
                time.sleep(wait)
                continue
            reason = e.reason if hasattr(e, "reason") else str(e)
            if e.resp.status == 400 and body["status"].pop("publishAt", None):
                log(f"  programmation refusée ({reason}) : envoi en privé simple")
                req = yt.videos().insert(part="snippet,status", body=body, media_body=media, notifySubscribers=True)
                continue
            if e.resp.status == 403 and "quota" in str(e).lower():
                fail("quota YouTube API dépassé pour aujourd'hui (réessaie demain)")
            fail(f"erreur YouTube {e.resp.status} : {reason}")
        except (ConnectionError, TimeoutError, OSError) as e:
            if attempt < 6:
                attempt += 1
                wait = (2 ** attempt) + random.random()
                log(f"  erreur réseau ({e}), nouvel essai dans {wait:.0f} s")
                time.sleep(wait)
                continue
            fail(f"erreur réseau : {e}")

    vid = response["id"]
    if thumb and thumb.exists():
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb), mimetype="image/jpeg")).execute()
            log(f"Miniature envoyée : {thumb.name}")
        except Exception as e:  # chaîne non vérifiée par téléphone → miniatures personnalisées interdites
            log(f"  miniature refusée ({str(e)[:200]}) : vérifie la chaîne sur youtube.com/verify")
    real_privacy = response.get("status", {}).get("privacyStatus", privacy)
    if response.get("status", {}).get("publishAt"):
        real_privacy = f"programmée {response['status']['publishAt']}"
    return {"video_id": vid, "url": f"https://youtube.com/shorts/{vid}",
            "studio_url": f"https://studio.youtube.com/video/{vid}/edit",
            "privacy": real_privacy, "title": title}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auth", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--video")
    ap.add_argument("--script")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public", "scheduled"])
    args = ap.parse_args()
    cfg = load_cfg()

    if args.auth:
        authorize()
        from googleapiclient.discovery import build
        emit({"ok": True, **channel_info(build("youtube", "v3", credentials=get_credentials(), cache_discovery=False))})
        return
    if args.check:
        emit({"ok": True, **channel_info(youtube_client())})
        return
    if not (args.video and args.script):
        fail("--video et --script sont requis (ou --auth / --check)")
    video = Path(args.video)
    if not video.exists():
        fail(f"vidéo introuvable : {video}")
    privacy = args.privacy or cfg.get("privacy", "private")
    thumb = Path(args.script).parent / "thumbnail.jpg"
    emit({"ok": True, **upload(video, read_json(args.script), privacy, bool(cfg.get("synthetic_media", False)), thumb)})


if __name__ == "__main__":
    main()
