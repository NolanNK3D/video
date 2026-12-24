"""Utilitaires partagés : chemins absolus, outils externes, JSON, logs.

Tous les scripts écrivent leurs logs sur stderr et leur résultat (JSON) sur stdout,
pour que n8n puisse parser stdout sans être gêné par les messages de progression.
"""
from __future__ import annotations

import glob
import json
import os
import re
import shutil
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
OUTPUT = ROOT / "output"
RUNS = OUTPUT / "runs"
FINAL = OUTPUT / "final"
TIKTOK = OUTPUT / "a_poster_tiktok"
MUSIC = ROOT / "assets" / "music"
SECRETS = ROOT / "secrets"
CHANNEL = os.environ.get("VF_CHANNEL", "").strip()  # "" = Minute Mystère, "ville" = Rico Cubik FR, "town" = Rico Cubik EN
RICO = CHANNEL in ("ville", "town", "nuit")  # chaînes au format Rico (3D en blocs) ; nuit = Minuit 3D (horreur)
LANG = "en" if CHANNEL == "town" else "fr"
SUJETS_CSV = Path(os.environ.get("VF_SUJETS_CSV") or ROOT / (f"sujets_{CHANNEL}.csv" if CHANNEL else "sujets.csv"))  # surcharge pour les tests
REMOTION = ROOT / "remotion"

# Sortie UTF-8 même quand n8n lance le process avec une console cp1252.
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


def log(*args) -> None:
    print(*args, file=sys.stderr, flush=True)


def emit(obj) -> None:
    """Résultat machine sur stdout (une seule ligne JSON)."""
    print(json.dumps(obj, ensure_ascii=False), flush=True)


def fail(msg: str, code: int = 1):
    emit({"ok": False, "error": msg})
    log(f"ERREUR: {msg}")
    sys.exit(code)


def read_json(path) -> dict:
    with open(path, "r", encoding="utf-8-sig") as f:
        return json.load(f)


def write_json(path, obj) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm(s: str) -> str:
    """Normalise pour comparer : minuscules, sans accents, espaces compactés."""
    return re.sub(r"\s+", " ", strip_accents(s or "").lower()).strip()


def slugify(s: str, maxlen: int = 40) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", norm(s)).strip("-")
    return s[:maxlen].rstrip("-") or "video"


def _which_or_glob(name: str, globs: list[str]) -> str | None:
    p = shutil.which(name)
    if p:
        return p
    for g in globs:
        hits = sorted(glob.glob(os.path.expandvars(g)), reverse=True)
        if hits:
            return hits[0]
    return None


def ffmpeg_bin(tool: str = "ffmpeg") -> str:
    """Chemin absolu de ffmpeg/ffprobe, même si le PATH de n8n ne le contient pas."""
    env = os.environ.get(f"VF_{tool.upper()}")
    if env and Path(env).exists():
        return env
    p = _which_or_glob(tool, [
        rf"%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg*\ffmpeg-*\bin\{tool}.exe",
        rf"%LOCALAPPDATA%\Microsoft\WinGet\Links\{tool}.exe",
        rf"C:\ffmpeg\bin\{tool}.exe",
    ])
    if not p:
        fail(f"{tool} introuvable (installe-le : winget install Gyan.FFmpeg)")
    return p


def espeak_dir() -> str | None:
    for d in (os.environ.get("VF_ESPEAK_DIR"), r"C:\Program Files\eSpeak NG", r"C:\Program Files (x86)\eSpeak NG"):
        if d and Path(d, "libespeak-ng.dll").exists():
            return d
    return None


STATS = ROOT / (f"stats_{CHANNEL}.json" if CHANNEL else "stats.json")  # écrit par analytics.py


def load_stats() -> dict:
    """Statistiques de la chaîne (vide si pas encore assez de recul)."""
    try:
        return read_json(STATS) if STATS.exists() else {}
    except Exception:
        return {}
