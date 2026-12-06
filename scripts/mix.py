"""Mixage musique + voix (ducking) et export du MP4 final.

  python mix.py --video video.mp4 --voice voice.wav --out final.mp4 [--type explication|histoire] [--music fichier]

- Musique choisie au hasard dans assets/music/<type>/ si ce dossier existe, sinon dans assets/music/
  (mp3, wav, m4a, ogg, flac), en évitant les 3 dernières utilisées (output/music_history.json).
- La musique boucle si elle est trop courte, fondu d'entrée 0,5 s et de sortie 1,5 s.
- Niveaux : voix normalisée à -14 LUFS, musique à -27 LUFS puis baissée encore pendant que la voix parle
  (compresseur sidechain) : environ -18 dB sous la voix pendant les paroles. Réglable dans config.json → mix.
- Vidéo copiée sans réencodage ; audio AAC 48 kHz stéréo 192 kb/s ; limiteur à -1 dBTP.
- Sans musique disponible : la voix seule est normalisée (pas d'erreur, "music": null).
"""
from __future__ import annotations

import argparse
import json
import random
import subprocess
from pathlib import Path

from common import MUSIC, OUTPUT, ROOT, emit, fail, ffmpeg_bin, log, read_json, write_json

EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".flac", ".aac"}
HISTORY = OUTPUT / "music_history.json"
DEFAULTS = {"voice_lufs": -14, "music_lufs": -27, "duck_threshold": 0.08, "duck_ratio": 2, "fade_in": 0.5, "fade_out": 1.5}


def cfg() -> dict:
    p = ROOT / "config.json"
    c = read_json(p).get("mix", {}) if p.exists() else {}
    return {**DEFAULTS, **c}


def probe_duration(path: Path) -> float:
    out = subprocess.run([ffmpeg_bin("ffprobe"), "-v", "error", "-show_entries", "format=duration",
                          "-of", "json", str(path)], capture_output=True, text=True, check=True).stdout
    return float(json.loads(out)["format"]["duration"])


def pick_music(kind: str | None) -> Path | None:
    folders = [MUSIC / kind] if kind and (MUSIC / kind).is_dir() else []
    folders.append(MUSIC)
    for folder in folders:
        files = sorted(p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in EXTS)
        if not files:
            continue
        recent = read_json(HISTORY) if HISTORY.exists() else []
        fresh = [f for f in files if f.name not in recent[-3:]] or files
        choice = random.choice(fresh)
        write_json(HISTORY, (recent + [choice.name])[-20:])
        return choice
    return None


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--type", choices=["explication", "histoire"])
    ap.add_argument("--music", help="forcer un fichier musique")
    args = ap.parse_args()

    video, voice, out = Path(args.video), Path(args.voice), Path(args.out)
    for f in (video, voice):
        if not f.exists():
            fail(f"fichier introuvable : {f}")
    out.parent.mkdir(parents=True, exist_ok=True)
    c = cfg()
    d = probe_duration(video)
    music = Path(args.music) if args.music else pick_music(args.type)
    if music and not music.exists():
        fail(f"musique introuvable : {music}")

    ff = ffmpeg_bin()
    voice_chain = (f"aresample=48000,aformat=channel_layouts=stereo,"
                   f"loudnorm=I={c['voice_lufs']}:TP=-1.5:LRA=11,aresample=48000,apad,atrim=0:{d:.3f}")
    if music:
        fo_start = max(0.0, d - c["fade_out"])
        graph = (
            f"[1:a]{voice_chain},asplit=2[v][sc];"
            f"[2:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{d:.3f},asetpts=N/SR/TB,"
            f"loudnorm=I={c['music_lufs']}:TP=-2:LRA=11,aresample=48000,"
            f"afade=t=in:d={c['fade_in']},afade=t=out:st={fo_start:.3f}:d={c['fade_out']}[m];"
            f"[m][sc]sidechaincompress=threshold={c['duck_threshold']}:ratio={c['duck_ratio']}:attack=15:release=400[md];"
            f"[v][md]amix=inputs=2:duration=first:dropout_transition=0:normalize=0,"
            f"alimiter=limit=0.89:level=false[a]"
        )
        inputs = ["-i", str(video), "-i", str(voice), "-stream_loop", "-1", "-i", str(music)]
        log(f"Musique : {music.name}")
    else:
        graph = f"[1:a]{voice_chain},alimiter=limit=0.89:level=false[a]"
        inputs = ["-i", str(video), "-i", str(voice)]
        log("Aucune musique dans assets/music : voix seule")

    cmd = [ff, "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "0:v:0", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-t", f"{d:.3f}", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0 or not out.exists():
        fail(f"échec ffmpeg : {r.stderr.strip()[-800:]}")
    emit({"ok": True, "final": str(out.resolve()), "music": music.name if music else None, "duration": round(d, 3)})


if __name__ == "__main__":
    main()
