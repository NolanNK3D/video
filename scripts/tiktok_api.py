"""Envoi automatique d'une vidéo dans la boîte de réception TikTok (brouillon).

API Content Posting, mode « Upload » (scope video.upload) : la vidéo arrive en
brouillon dans l'appli TikTok, on la publie soi-même (légende + son).

Le jeton de rafraîchissement change à chaque usage : il est gardé chiffré dans
tiktok_token.enc (clé dérivée du Client secret), que le workflow recommite.
Premier lancement : secret GitHub TIKTOK_REFRESH_TOKEN (créé par tiktok_auth.py).
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import urllib.parse
import urllib.request
from pathlib import Path

from common import ROOT, log

API = "https://open.tiktokapis.com/v2"
TOKEN_FILE = ROOT / "tiktok_token.enc"
CHUNK_MAX = 64 * 1024 * 1024
CHUNK = 10 * 1024 * 1024


def _fernet(secret: str):
    from cryptography.fernet import Fernet
    key = base64.urlsafe_b64encode(hashlib.sha256(("rico-tiktok:" + secret).encode()).digest())
    return Fernet(key)


def save_refresh(token: str, secret: str, path: Path = TOKEN_FILE) -> None:
    path.write_bytes(_fernet(secret).encrypt(token.encode()))


def load_refresh(secret: str) -> str:
    if TOKEN_FILE.exists():
        try:
            return _fernet(secret).decrypt(TOKEN_FILE.read_bytes()).decode()
        except Exception as e:  # noqa: BLE001
            log(f"tiktok_token.enc illisible ({e}) : on prend le secret GitHub")
    return os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip()


def _post(url: str, data, headers: dict, timeout: int = 60) -> dict:
    body = urllib.parse.urlencode(data).encode() if isinstance(data, dict) and \
        headers.get("Content-Type", "").startswith("application/x-www-form") else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} {url} : {e.read().decode(errors='replace')[:400]}") from None


def token_request(params: dict) -> dict:
    res = _post(f"{API}/oauth/token/", params, {"Content-Type": "application/x-www-form-urlencoded"})
    if "access_token" not in res:
        raise RuntimeError(f"jeton TikTok refusé : {res}")
    return res


def access_token(key: str, secret: str) -> str:
    refresh = load_refresh(secret)
    if not refresh:
        raise RuntimeError("aucun jeton TikTok (lancer tiktok_auth.py puis créer le secret TIKTOK_REFRESH_TOKEN)")
    params = {"client_key": key, "client_secret": secret, "grant_type": "refresh_token"}
    try:
        res = token_request({**params, "refresh_token": refresh})
    except RuntimeError:
        backup = os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip()
        if not backup or backup == refresh:
            raise
        log("jeton TikTok du dépôt refusé : essai avec le secret GitHub")
        res = token_request({**params, "refresh_token": backup})
    if res.get("refresh_token"):
        save_refresh(res["refresh_token"], secret)
    return res["access_token"]


def upload_inbox(video: Path) -> dict:
    key = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
    secret = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
    if not key or not secret:
        return {"ok": False, "skipped": "secrets TikTok absents"}
    tok = access_token(key, secret)
    size = video.stat().st_size
    if size <= CHUNK_MAX:
        chunk, n = size, 1
    else:
        chunk, n = CHUNK, size // CHUNK  # le dernier morceau absorbe le reste (< 2×CHUNK)
    auth = {"Authorization": f"Bearer {tok}", "Content-Type": "application/json; charset=UTF-8"}
    init = _post(f"{API}/post/publish/inbox/video/init/",
                 {"source_info": {"source": "FILE_UPLOAD", "video_size": size,
                                  "chunk_size": chunk, "total_chunk_count": n}}, auth)
    if init.get("error", {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"init TikTok refusé : {init['error']}")
    up_url, pid = init["data"]["upload_url"], init["data"]["publish_id"]
    data = video.read_bytes()
    for i in range(n):
        a = i * chunk
        b = size if i == n - 1 else a + chunk
        req = urllib.request.Request(up_url, data=data[a:b], method="PUT", headers={
            "Content-Type": "video/mp4", "Content-Length": str(b - a),
            "Content-Range": f"bytes {a}-{b - 1}/{size}"})
        with urllib.request.urlopen(req, timeout=600) as r:
            log(f"TikTok morceau {i + 1}/{n} : HTTP {r.status}")
    status = "?"
    for _ in range(12):
        time.sleep(5)
        st = _post(f"{API}/post/publish/status/fetch/", {"publish_id": pid}, auth)
        status = st.get("data", {}).get("status", "?")
        if status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE", "FAILED"):
            break
    if status == "FAILED":
        raise RuntimeError(f"TikTok a rejeté la vidéo : {st}")
    log(f"TikTok : brouillon envoyé ({status})")
    return {"ok": True, "publish_id": pid, "status": status, "chunks": n}
