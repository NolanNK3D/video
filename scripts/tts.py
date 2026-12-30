"""Voix off scène par scène, puis alignement mot par mot.

  python tts.py --script script.json --out DOSSIER [--engine auto|kokoro|piper|edge] [--speed 1.1] [--no-align]

Segments lus : [hook] + scenes[].voiceover_text. Chaque segment est synthétisé séparément,
les silences de début/fin sont rognés, puis tout est concaténé avec une courte pause.

Sorties dans DOSSIER :
  voice.wav       voix complète (mono)
  segments.json   moteur, durée totale, début/fin/durée de chaque segment
  words.json      (via align.py) [{word, start, end, seg}]

Moteurs (dans l'ordre en mode auto ; le même moteur est utilisé pour toute la vidéo) :
  1. Kokoro, voix ff_siwis (local)
  2. Piper, voix fr_FR-siwis-medium (local, téléchargée au 1er usage)
  3. edge-tts, voix fr-FR-DeniseNeural (gratuit mais nécessite Internet)
"""
from __future__ import annotations

import os

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import argparse
import asyncio
import subprocess
import tempfile
import time
import traceback
import urllib.request
import warnings
from pathlib import Path

import numpy as np
import soundfile as sf

from common import CHANNEL, LANG, ROOT, emit, espeak_dir, fail, ffmpeg_bin, log, read_json, write_json

warnings.filterwarnings("ignore")

GAP_S = 0.05        # pause entre segments (courte = rythme plus vif)
LEAD_S = 0.05       # silence au tout début
TAIL_S = 0.40       # silence à la fin (laisse respirer la dernière phrase)
VOICES_DIR = ROOT / "assets" / "voices"


# ---------------------------------------------------------------- moteurs ---

class KokoroEngine:
    name = "kokoro"
    sr = 24000

    def __init__(self, speed: float, voice: str | None = None):
        self.voice = voice or "ff_siwis"
        d = espeak_dir()
        if d:  # espeak-ng système (sinon misaki utilise espeakng-loader embarqué)
            os.environ.setdefault("PHONEMIZER_ESPEAK_LIBRARY", str(Path(d, "libespeak-ng.dll")))
            os.environ.setdefault("PHONEMIZER_ESPEAK_PATH", str(Path(d, "espeak-ng.exe")))
        from kokoro import KPipeline
        self.pipe = KPipeline(lang_code="f", repo_id="hexgrad/Kokoro-82M")
        self.speed = speed

    def synth(self, text: str) -> np.ndarray:
        parts = [a.numpy() if hasattr(a, "numpy") else np.asarray(a)
                 for _, _, a in self.pipe(text, voice=self.voice, speed=self.speed)]
        if not parts:
            raise RuntimeError(f"Kokoro n'a rien produit pour : {text!r}")
        return np.concatenate(parts).astype(np.float32)


class PiperEngine:
    name = "piper"
    BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"

    def __init__(self, speed: float, voice: str | None = None):
        # format "fr_FR-tom-medium" ou "fr_FR-upmc-medium:1" (numéro de locuteur)
        name, _, spk = (voice or "fr_FR-siwis-medium").partition(":")
        locale, ident, quality = name.split("-")
        VOICES_DIR.mkdir(parents=True, exist_ok=True)
        model = VOICES_DIR / f"{name}.onnx"
        for f in (model, Path(str(model) + ".json")):
            if not f.exists():
                log(f"Téléchargement voix Piper : {f.name}")
                url = f"{self.BASE}{locale.split('_')[0]}/{locale}/{ident}/{quality}/{f.name}"
                urllib.request.urlretrieve(url, f)
        from piper import PiperVoice, SynthesisConfig
        self.voice = PiperVoice.load(str(model))
        self.sr = self.voice.config.sample_rate
        self.cfg = SynthesisConfig(length_scale=1.0 / speed, speaker_id=int(spk) if spk else None)

    def synth(self, text: str) -> np.ndarray:
        chunks = [c.audio_float_array for c in self.voice.synthesize(text, syn_config=self.cfg)]
        if not chunks:
            raise RuntimeError(f"Piper n'a rien produit pour : {text!r}")
        return np.concatenate(chunks).astype(np.float32)


class EdgeEngine:
    name = "edge"
    sr = 24000
    def __init__(self, speed: float, voice: str | None = None):
        import edge_tts  # noqa: F401
        self.VOICE = voice or "fr-FR-HenriNeural"
        self.rate = f"{round((speed - 1) * 100):+d}%"
        self.ffmpeg = ffmpeg_bin()

    def synth(self, text: str, hook: bool = False) -> np.ndarray:
        import edge_tts
        # Le hook est dit plus vite et un peu plus aigu : plus d'énergie dès la 1re seconde.
        rate = f"{int(self.rate.rstrip('%')) + 8:+d}%" if hook else self.rate
        pitch = "+6Hz" if hook else "+2Hz"
        with tempfile.TemporaryDirectory() as td:
            mp3, wav = Path(td, "a.mp3"), Path(td, "a.wav")
            asyncio.run(edge_tts.Communicate(text, self.VOICE, rate=rate, pitch=pitch).save(str(mp3)))
            subprocess.run([self.ffmpeg, "-v", "error", "-y", "-i", str(mp3), "-ac", "1", "-ar", str(self.sr), str(wav)],
                           check=True)
            a, _ = sf.read(wav, dtype="float32")
        return a


class NoAudio(RuntimeError):
    pass


class GeminiEngine:
    """Voix Gemini (Google AI Studio, gratuite avec une clé) : très expressive, dirigée par une consigne de ton.

    Toute la narration est générée en UNE requête (débit naturel, peu de quota), puis découpée en segments
    grâce à Whisper (voir synthesize_whole)."""
    name = "gemini"
    sr = 24000
    MODELS = ["gemini-3.1-flash-tts-preview", "gemini-2.5-flash-preview-tts"]
    STYLE = ("Lis le texte ci-dessous en français, comme un créateur de vidéos courtes très énergique qui raconte "
             "une histoire incroyable à ses potes : rythme rapide, voix souriante et expressive, beaucoup "
             "d'intonation, surprise sur les retournements, une micro-pause avant chaque chute. "
             "Ne lis pas cette consigne, lis seulement le texte.\n\nTexte :\n")
    STYLE_EN = ("Read the text below in natural American English, like a very energetic short-video creator telling "
                "an unbelievable story to friends: fast pace, smiling and expressive voice, lots of intonation, "
                "surprise on the twists, a tiny pause before each punchline. "
                "Do not read these instructions, only the text.\n\nText:\n")

    STYLE_NUIT = ("Lis le texte ci-dessous en français comme un conteur d'histoires d'horreur : voix grave, basse et "
                  "posée, presque un murmure, rythme lent qui fait monter l'angoisse, longues pauses avant les phrases "
                  "qui font peur, ton calme et inquiétant (jamais joyeux). "
                  "Ne lis pas cette consigne, lis seulement le texte.\n\nTexte :\n")

    # repli si le filtre refuse le style « horreur » (finishReason=SAFETY) : ton conteur neutre
    STYLE_NUIT_SOFT = ("Lis le texte ci-dessous en français comme un conteur qui raconte une histoire mystérieuse au coin "
                       "du feu : voix calme, posée et grave, rythme lent, pauses pour le suspense. "
                       "Ne lis pas cette consigne, lis seulement le texte.\n\nTexte :\n")

    def __init__(self, speed: float, voice: str | None = None):
        self.key = os.environ.get("GEMINI_API_KEY", "").strip()
        self.soft = False
        if not self.key:
            raise RuntimeError("GEMINI_API_KEY absente")
        cfg = load_config()
        self.voice = voice or "Puck"
        locked = cfg.get(f"gemini_models_{CHANNEL}") if CHANNEL else None
        self.models = locked or ([m for m in [cfg.get("gemini_model")] if m] + self.MODELS)
        self.tempo = float(cfg.get(f"gemini_tempo_{CHANNEL}", cfg.get("gemini_tempo", 1.0)))
        self.ffmpeg = ffmpeg_bin()

    def _call(self, model: str, text: str) -> bytes:
        import base64
        import json as _json
        style = ((self.STYLE_NUIT_SOFT if self.soft else self.STYLE_NUIT) if CHANNEL == "nuit"
                 else self.STYLE_EN if LANG == "en" else self.STYLE)
        body = {"contents": [{"parts": [{"text": style + text}]}],
                "generationConfig": {"responseModalities": ["AUDIO"],
                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.voice}}}}}
        if CHANNEL == "nuit":  # fiction d'horreur tout public : on évite les refus abusifs du filtre
            body["safetySettings"] = [{"category": c, "threshold": "BLOCK_ONLY_HIGH"} for c in (
                "HARM_CATEGORY_DANGEROUS_CONTENT", "HARM_CATEGORY_HARASSMENT", "HARM_CATEGORY_HATE_SPEECH",
                "HARM_CATEGORY_SEXUALLY_EXPLICIT")]
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=_json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": self.key})
        with urllib.request.urlopen(req, timeout=240) as r:
            data = _json.loads(r.read())
        cand = (data.get("candidates") or [{}])[0]
        for part in (cand.get("content") or {}).get("parts", []):
            if "inlineData" in part:
                return base64.b64decode(part["inlineData"]["data"])
        # arrive de temps en temps avec les modèles TTS en préversion (finishReason OTHER) : on réessaie
        raise NoAudio(f"pas d'audio (finishReason={cand.get('finishReason')}) {str(data)[:200]}")

    def synth(self, text: str) -> np.ndarray:
        import urllib.error
        last = None
        for model in self.models:
            for attempt in range(4):
                try:
                    pcm = self._call(model, text)
                    a = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768.0
                    log(f"  Gemini {model} / {self.voice} : {len(a) / self.sr:.1f} s d'audio")
                    expect = len(text.split()) / 2.3  # débit parlé normal (secondes)
                    if len(text.split()) > 20 and not 0.45 * expect < len(a) / self.sr < 1.6 * expect:
                        # les modèles en préversion « déraillent » parfois (boucles, charabia) : on refuse
                        raise NoAudio(f"durée anormale ({len(a) / self.sr:.0f} s pour environ {expect:.0f} s attendues)")
                    return self._tempo(a)
                except urllib.error.HTTPError as e:
                    last = f"{model} HTTP {e.code} {e.read()[:200]!r}"
                    log(f"  {last}")
                    if e.code == 429 and attempt < 2:
                        time.sleep(40)  # quota par minute : on attend
                        continue
                    break  # 404 (modèle inconnu), 400… : modèle suivant
                except (NoAudio, urllib.error.URLError, TimeoutError) as e:
                    last = f"{model} {str(e)[:200]}"
                    log(f"  {last} (essai {attempt + 1})")
                    if "SAFETY" in str(e) and CHANNEL == "nuit" and not self.soft:
                        self.soft = True  # style plus neutre, même voix
                        log("  filtre de sécurité : nouvel essai avec un style de conteur neutre")
                    time.sleep(5)
        raise RuntimeError(f"Gemini indisponible : {last}")

    def _tempo(self, a: np.ndarray) -> np.ndarray:
        if abs(self.tempo - 1.0) < 0.01:
            return a
        p = subprocess.run([self.ffmpeg, "-v", "error", "-f", "f32le", "-ar", str(self.sr), "-ac", "1", "-i", "-",
                            "-filter:a", f"atempo={self.tempo}", "-f", "f32le", "-"], input=a.tobytes(),
                           capture_output=True, check=True)
        return np.frombuffer(p.stdout, dtype=np.float32).copy()


ENGINES = {"kokoro": KokoroEngine, "piper": PiperEngine, "edge": EdgeEngine, "gemini": GeminiEngine}


def load_config() -> dict:
    """Section "tts" de config.json (ordre des moteurs, voix, débit)."""
    p = ROOT / "config.json"
    return read_json(p).get("tts", {}) if p.exists() else {}


# ------------------------------------------------------------------ audio ---

def trim(a: np.ndarray, sr: int, thresh: float = 0.01, pad_s: float = 0.03) -> np.ndarray:
    idx = np.where(np.abs(a) > thresh)[0]
    if len(idx) == 0:
        return a
    pad = int(pad_s * sr)
    return a[max(0, idx[0] - pad): min(len(a), idx[-1] + pad)]


def build_segments(script: dict) -> list[dict]:
    segs = []
    if (script.get("hook") or "").strip():
        segs.append({"kind": "hook", "text": script["hook"].strip()})
    for i, sc in enumerate(script.get("scenes", [])):
        t = (sc.get("voiceover_text") or "").strip()
        if t:
            segs.append({"kind": "scene", "scene": i, "text": t})
    if not segs:
        fail("script sans hook ni voiceover_text")
    return segs


def synthesize_all(engine, segs: list[dict]) -> tuple[np.ndarray, list[dict]]:
    sr = engine.sr
    out = [np.zeros(int(LEAD_S * sr), np.float32)]
    t = LEAD_S
    for i, s in enumerate(segs):
        t0 = time.time()
        hook = s["kind"] == "hook"
        a = trim(engine.synth(s["text"], hook=hook) if engine.name == "edge" else engine.synth(s["text"]), sr)
        dur = len(a) / sr
        s.update(index=i, start=round(t, 3), end=round(t + dur, 3))
        log(f"  [{engine.name}] seg {i} ({s['kind']}) {dur:5.2f}s  calcul {time.time() - t0:4.1f}s  {s['text'][:60]}")
        out.append(a)
        t += dur
        gap = TAIL_S if i == len(segs) - 1 else GAP_S
        out.append(np.zeros(int(gap * sr), np.float32))
        t += gap
    # Chaque segment "possède" aussi la pause qui le suit : les scènes se touchent sans trou.
    for i, s in enumerate(segs):
        s["scene_end"] = segs[i + 1]["start"] if i + 1 < len(segs) else round(t, 3)
        s["duration"] = round(s["scene_end"] - (s["start"] if i else 0.0), 3)
    segs[0]["scene_start"] = 0.0
    for i in range(1, len(segs)):
        segs[i]["scene_start"] = segs[i]["start"]
    audio = np.concatenate(out)
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = (audio / peak * 0.89).astype(np.float32)  # normalisation crête ~ -1 dBFS
    return audio, segs


def synthesize_whole(engine, segs: list[dict]) -> tuple[np.ndarray, list[dict]]:
    """Une seule synthèse pour tout le texte, puis début/fin de chaque segment retrouvés par Whisper."""
    import align
    sr = engine.sr
    t0 = time.time()
    a = trim(engine.synth("\n".join(s["text"] for s in segs)), sr)
    audio = np.concatenate([np.zeros(int(LEAD_S * sr), np.float32), a, np.zeros(int(TAIL_S * sr), np.float32)])
    total = len(audio) / sr
    log(f"  [{engine.name}] {len(segs)} segments, {total:.1f} s, calcul {time.time() - t0:.1f} s")
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = (audio / peak * 0.89).astype(np.float32)
    # Même fichier que le voice.wav final : l'alignement des sous-titres réutilisera cette transcription.
    with tempfile.TemporaryDirectory() as td:
        wav = Path(td, "v.wav")
        sf.write(wav, audio, sr, subtype="PCM_16")
        heard = align.transcribe(wav, [s["text"] for s in segs])
    import difflib
    said = [t["k"] for t in align.script_tokens([dict(s, index=i) for i, s in enumerate(segs)])]
    match = difflib.SequenceMatcher(None, said, [h["k"] for h in heard], autojunk=False)
    ratio = sum(b.size for b in match.get_matching_blocks()) / max(1, len(said))
    if ratio < 0.4:  # voix inintelligible ou texte différent : moteur suivant plutôt qu'une vidéo ratée
        raise RuntimeError(f"voix inintelligible ({ratio:.0%} des mots reconnus)")
    for i, s in enumerate(segs):
        s.update(index=i, start=0.0, end=total)
    toks = align.script_tokens(segs)
    align.transfer_timings(toks, heard, segs)
    for i, s in enumerate(segs):
        ts = [t for t in toks if t["seg"] == i]
        s["start"], s["end"] = round(ts[0]["start"], 3), round(ts[-1]["end"], 3)
    for i in range(1, len(segs)):  # ordre strict, même si Whisper s'est trompé
        segs[i]["start"] = max(segs[i]["start"], segs[i - 1]["start"] + 0.2)
        segs[i - 1]["end"] = min(segs[i - 1]["end"], segs[i]["start"])
    for i, s in enumerate(segs):
        s["scene_end"] = segs[i + 1]["start"] if i + 1 < len(segs) else round(total, 3)
        s["scene_start"] = 0.0 if i == 0 else s["start"]
        s["duration"] = round(s["scene_end"] - s["scene_start"], 3)
    return audio, segs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--script", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--engine", default="auto", choices=["auto", *ENGINES])
    ap.add_argument("--voice", help="voix pour --engine (ex. fr-FR-HenriNeural, fr_FR-tom-medium)")
    ap.add_argument("--speed", type=float, help="débit (défaut : config.json, sinon 1.1)")
    ap.add_argument("--no-align", action="store_true")
    args = ap.parse_args()

    cfg = load_config()
    speed = args.speed or cfg.get("speed", 1.1)
    voices = {**cfg.get("voices", {}), **(cfg.get(f"voices_{CHANNEL}", {}) if CHANNEL else {})}
    if args.engine == "auto":
        # voix verrouillée par chaîne (ex. Rico : toujours Gemini/Puck, jamais de voix de secours)
        order = cfg.get(f"order_{CHANNEL}") if CHANNEL else None
        order = order or cfg.get("order", list(ENGINES))
    else:
        order = [args.engine]
        if args.voice:
            voices[args.engine] = args.voice

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    script = read_json(args.script)

    audio = segs = engine = None
    errors = []
    for name in order:
        try:
            log(f"Moteur TTS : {name} ({voices.get(name, 'voix par défaut')}, débit {speed})")
            t0 = time.time()
            engine = ENGINES[name](speed, voices.get(name))
            audio, segs = (synthesize_whole if name == "gemini" else synthesize_all)(engine, build_segments(script))
            log(f"Voix générée avec {name} en {time.time() - t0:.1f}s")
            break
        except Exception as e:
            log(traceback.format_exc())
            errors.append(f"{name}: {e}")
            log(f"Échec {name} -> moteur suivant")
    if audio is None:
        fail("tous les moteurs TTS ont échoué : " + " | ".join(errors))

    wav = out / "voice.wav"
    sf.write(wav, audio, engine.sr, subtype="PCM_16")
    duration = round(len(audio) / engine.sr, 3)
    meta = {"engine": engine.name, "voice": voices.get(engine.name), "sample_rate": engine.sr, "duration": duration,
            "fallback_errors": errors, "segments": segs}
    write_json(out / "segments.json", meta)
    result = {"ok": True, "engine": engine.name, "voice": str(wav), "duration": duration,
              "segments": str(out / "segments.json"), "n_segments": len(segs)}

    if not args.no_align:
        import align
        result.update(align.run(out))
    emit(result)


if __name__ == "__main__":
    main()
