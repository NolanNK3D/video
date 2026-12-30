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
    from common import CHANNEL
    folders = [MUSIC / CHANNEL] if CHANNEL == "nuit" else []  # Minuit 3D : musiques sombres à part
    folders += [MUSIC / kind] if kind and (MUSIC / kind).is_dir() else []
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


def make_sfx_track(times: list[float], d: float, vol: float, out: Path, events=None) -> None:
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
        if start >= len(track):
            continue
        seg = (noise * env * vol)[: len(track) - start]
        track[start:start + len(seg)] += seg
    for kind, t in events or []:
        snd = accent(kind, sr, np)
        start = max(0, int(t * sr))
        if start >= len(track):  # bruitage après la fin (voix plus courte que prévu) : ignoré
            continue
        piece = (snd * vol * ACCENT_GAIN.get(kind, 1.0))[: len(track) - start]
        track[start:start + len(piece)] += piece
    sf.write(out, np.stack([track, track], axis=1)[: int(d * sr)], sr, subtype="PCM_16")


ACCENT_GAIN = {"boom": 2.2, "pop": 1.3, "fail": 1.4, "ding": 1.1}


def accent(kind: str, sr: int, np):
    """Bruitages synthétisés (originaux, sans droits) : boum, pop, son raté, ding."""
    def t_(sec):
        return np.arange(int(sec * sr), dtype=np.float32) / sr
    if kind == "boom":  # impact grave pour l'accroche
        t = t_(0.7)
        f = 85 * np.exp(-t * 3) + 40
        return (np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 5)).astype(np.float32)
    if kind == "pop":  # bulle courte quand une étiquette apparaît
        t = t_(0.09)
        f = 900 * np.exp(-t * 25) + 400
        return (np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-t * 40)).astype(np.float32)
    if kind == "fail":  # « wah-wah » descendant (moment raté)
        out = []
        for i, base in enumerate((392, 370, 349, 311)):
            t = t_(0.28 if i < 3 else 0.6)
            vib = 1 + 0.02 * np.sin(2 * np.pi * 6 * t)
            tone = np.sin(2 * np.pi * np.cumsum(base * vib) / sr) + 0.4 * np.sin(4 * np.pi * np.cumsum(base * vib) / sr)
            out.append(tone * np.minimum(1, t * 30) * np.exp(-t * (2 if i < 3 else 2.5)))
        return (np.concatenate(out) * 0.5).astype(np.float32)
    if kind == "ding":  # cloche claire pour la chute
        t = t_(1.0)
        return ((np.sin(2 * np.pi * 1320 * t) + 0.5 * np.sin(2 * np.pi * 2640 * t)) * np.exp(-t * 4) * 0.6).astype(np.float32)
    return np.zeros(1, np.float32)


def accents(voice: Path) -> list[tuple[str, float]]:
    """Moments forts du format Rico, d'après segments.json et script.json (à côté de voice.wav)."""
    seg_p, scr_p = voice.parent / "segments.json", voice.parent / "script.json"
    if not seg_p.exists() or not scr_p.exists():
        return []
    segs = read_json(seg_p).get("segments", [])
    script = read_json(scr_p)
    if not script.get("ville"):
        return [("ding", segs[-1]["start"])] if segs else []
    ev = [("boom", 0.02)]
    prev = {}
    for s in segs:
        if s.get("kind") != "scene":
            continue
        sc = script["scenes"][s["scene"]] if s["scene"] < len(script.get("scenes", [])) else {}
        labels = {a.get("id"): a.get("label") for a in sc.get("stage", {}).get("actors", [])}
        if any(v and prev.get(k) != v for k, v in labels.items()):
            ev.append(("pop", s["scene_start"] + 0.22))
        prev.update(labels)
        txt = (sc.get("voiceover_text") or "").lower()
        if "ah non hein" in txt or "oh come on" in txt:
            ev.append(("fail", s["start"] + 0.9))
    if segs:  # horreur : impact grave sur la chute au lieu de la cloche
        ev.append(("boom" if script.get("horreur") else "ding", segs[-1]["start"]))
    return ev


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
        events = accents(voice) if c.get("accents", True) else []
        make_sfx_track(times, d, c.get("sfx_volume", 0.25), sfx_wav, events)
        log(f"Bruitages : {', '.join(k for k, _ in events) or 'aucun'}")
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
