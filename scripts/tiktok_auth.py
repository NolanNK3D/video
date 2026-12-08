"""Autorisation TikTok, à lancer UNE fois sur ton PC (comme pour YouTube).

  .venv\\Scripts\\python.exe scripts\\tiktok_auth.py

Demande la Client key et le Client secret (Sandbox), ouvre le navigateur,
puis copie le jeton dans le presse-papiers : colle-le dans le secret GitHub
TIKTOK_REFRESH_TOKEN. Le jeton est aussi écrit dans secrets/tiktok_refresh_token.txt.
"""
from __future__ import annotations

import hashlib
import http.server
import secrets
import string
import subprocess
import sys
import urllib.parse
import webbrowser
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from tiktok_api import token_request  # noqa: E402

PORT = 3455
REDIRECT = f"http://127.0.0.1:{PORT}/callback/"
SCOPES = "user.info.basic,video.upload"


def main() -> None:
    key = secret = ""
    while not key:
        key = input("Colle la Client key (clic droit pour coller) puis Entrée : ").strip()
    while not secret:
        secret = input("Colle le Client secret (clic droit pour coller) puis Entrée : ").strip()
    print("\033[2J\033[H", end="")  # efface l'écran : le secret ne reste pas affiché
    verifier = "".join(secrets.choice(string.ascii_letters + string.digits + "-._~") for _ in range(64))
    challenge = hashlib.sha256(verifier.encode()).hexdigest()  # TikTok Desktop : SHA-256 en hexadécimal
    state = secrets.token_urlsafe(16)
    url = "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": key, "scope": SCOPES, "response_type": "code", "redirect_uri": REDIRECT,
        "state": state, "code_challenge": challenge, "code_challenge_method": "S256"})
    got: dict = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
            got.update({k: v[0] for k, v in q.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<h2>C'est bon, tu peux fermer cet onglet.</h2>".encode())

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", PORT), H)
    print("\nConnecte-toi avec le compte TikTok de RICO dans le navigateur qui s'ouvre…")
    webbrowser.open(url)
    while "code" not in got and "error" not in got:
        srv.handle_request()
    if "error" in got or got.get("state") != state:
        sys.exit(f"Refusé par TikTok : {got}")
    res = token_request({"client_key": key, "client_secret": secret, "code": got["code"],
                         "grant_type": "authorization_code", "redirect_uri": REDIRECT,
                         "code_verifier": verifier})
    refresh = res["refresh_token"]
    out = Path(__file__).resolve().parent.parent / "secrets" / "tiktok_refresh_token.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text(refresh, encoding="utf-8")
    try:
        subprocess.run("clip", input=refresh.encode(), shell=True, check=True)
        print("\nOK ! Jeton copié dans le presse-papiers.")
    except Exception:  # noqa: BLE001
        print(f"\nOK ! Jeton enregistré dans {out}")
    print("Crée le secret GitHub TIKTOK_REFRESH_TOKEN et colle-le dedans (Ctrl+V). Ne l'envoie à personne.")
    print(f"Scopes accordés : {res.get('scope')}")


if __name__ == "__main__":
    main()
