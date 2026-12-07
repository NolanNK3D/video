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

from common import CHANNEL, SECRETS, emit, fail, log, read_json

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.readonly",
]
CLIENT_SECRET = SECRETS / "client_secret.json"
TOKEN = SECRETS / (f"youtube_token_{CHANNEL}.json" if CHANNEL else "youtube_token.json")  # un jeton par chaîne
CATEGORIES = {"explication": "27", "histoire": "27", "ville": "24"}  # 27 = Éducation (24 = Divertissement)
RETRIABLE_STATUS = {500, 502, 503, 504}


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
            creds = Credentials.from_authorized_user_info(json.loads(env_token), SCOPES)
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
    creds = Credentials.from_authorized_user_file(str(TOKEN), SCOPES)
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


def upload(video: Path, script: dict, privacy: str, synthetic: bool) -> dict:
    from googleapiclient.errors import HttpError
    from googleapiclient.http import MediaFileUpload

    tags = [h.lstrip("#") for h in script.get("hashtags", [])]
    hashtags = " ".join(script.get("hashtags", []))
    description = f"{script.get('description', '').strip()}\n\n{hashtags}".strip()
    title = script["title"].replace("<", "").replace(">", "")[:100]
    body = {
        "snippet": {
            "title": title,
            "description": description[:4900],
            "tags": tags,
            "categoryId": CATEGORIES.get(script.get("type", ""), "27"),
            "defaultLanguage": "fr",
            "defaultAudioLanguage": "fr",
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": synthetic,
        },
    }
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
    real_privacy = response.get("status", {}).get("privacyStatus", privacy)
    return {"video_id": vid, "url": f"https://youtube.com/shorts/{vid}",
            "studio_url": f"https://studio.youtube.com/video/{vid}/edit",
            "privacy": real_privacy, "title": title}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--auth", action="store_true")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--video")
    ap.add_argument("--script")
    ap.add_argument("--privacy", choices=["private", "unlisted", "public"])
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
    emit({"ok": True, **upload(video, read_json(args.script), privacy, bool(cfg.get("synthetic_media", False)))})


if __name__ == "__main__":
    main()
