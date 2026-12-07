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
    c = {**DEFAULTS, **c}
    from common import CHANNEL
    return {**c, **c.get(f"channel_{CHANNEL}", {})} if CHANNEL else c  # réglages propres à une chaîne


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


def transitions(voice: Path) -> list[float]:
    """Débuts des scènes (après le hook) lus dans segments.json, à côté de voice.wav."""
    seg = voice.parent / "segments.json"
    if not seg.exists():
        return []
    return [s["scene_start"] for s in read_json(seg).get("segments", [])[1:] if s.get("scene_start", 0) > 0.5]


def make_sfx_track(times: list[float], d: float, vol: float, out: Path) -> None:
    """Piste de whoosh (bruit filtré, montée rapide puis coupure) calée juste avant chaque changement de scène.
    Générée en numpy : plus fiable qu'un graphe ffmpeg asplit/adelay/amix."""
    import numpy as np
    import soundfile as sf
    sr = 48000
    track = np.zeros(int(d * sr) + sr, np.float32)
    n = int(0.42 * sr)
    rng = np.random.default_rng(7)
    for t in times:
        noise = rng.standard_normal(n).astype(np.float32)
        # filtre passe-bande grossier : lissage (coupe les aigus) puis dérivée (coupe les graves)
        k = np.ones(6, np.float32) / 6
        noise = np.convolve(noise, k, mode="same")
        noise = np.diff(noise, prepend=0) * 3
        x = np.linspace(0, 1, n, dtype=np.float32)
        env = np.where(x < 0.72, (x / 0.72) ** 2.5, np.clip((1 - x) / 0.28, 0, 1) ** 1.5)
        start = max(0, int((t - 0.3) * sr))
        seg = noise * env * vol
        track[start:start + n] += seg[: len(track) - start]
    sf.write(out, np.stack([track, track], axis=1)[: int(d * sr)], sr, subtype="PCM_16")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--video", required=True)
    ap.add_argument("--voice", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--type", choices=["explication", "histoire", "ville"])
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
    times = transitions(voice) if c.get("sfx", True) else []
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
        )
        inputs = ["-i", str(video), "-i", str(voice), "-stream_loop", "-1", "-i", str(music)]
        sfx_idx = 3
        log(f"Musique : {music.name}")
    else:
        graph = f"[1:a]{voice_chain}[v];"
        inputs = ["-i", str(video), "-i", str(voice)]
        sfx_idx = 2
        log("Aucune musique dans assets/music : voix seule")
    beds = ["[v]"] + (["[md]"] if music else [])
    if times:
        sfx_wav = out.with_suffix(".sfx.wav")
        make_sfx_track(times, d, c.get("sfx_volume", 0.25), sfx_wav)
        inputs += ["-i", str(sfx_wav)]
        graph += f"[{sfx_idx}:a]aresample=48000,apad,atrim=0:{d:.3f}[sfx];"
        beds.append("[sfx]")
        log(f"Whoosh à {len(times)} changement(s) de scène")
    graph += ("".join(beds) + f"amix=inputs={len(beds)}:duration=first:dropout_transition=0:normalize=0,"
              "alimiter=limit=0.89:level=false[a]")

    cmd = [ff, "-v", "error", "-y", *inputs, "-filter_complex", graph, "-map", "0:v:0", "-map", "[a]",
           "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
           "-t", f"{d:.3f}", "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if times:
        sfx_wav.unlink(missing_ok=True)
    if r.returncode != 0 or not out.exists():
        fail(f"échec ffmpeg : {r.stderr.strip()[-800:]}")
    emit({"ok": True, "final": str(out.resolve()), "music": music.name if music else None, "duration": round(d, 3)})


if __name__ == "__main__":
    main()
