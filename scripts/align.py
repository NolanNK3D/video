"""Horodatage mot par mot avec faster-whisper.

  python align.py --dir DOSSIER          (lit voice.wav + segments.json, écrit words.json)

Whisper ne sert qu'à mesurer QUAND chaque mot est prononcé : les mots affichés sont ceux
du script (orthographe exacte, chiffres, ponctuation). Les mots du script sont appariés aux
mots reconnus (difflib) ; les mots non reconnus reçoivent un temps interpolé.

GPU CUDA float16 si possible, sinon CPU int8. Variables d'environnement facultatives :
  VF_WHISPER_MODEL  (défaut large-v3-turbo)   VF_WHISPER_DEVICE  (cuda|cpu)
"""
from __future__ import annotations

import os

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")

import argparse
import difflib
import glob
import re
import site
import time
from pathlib import Path

import subprocess

import numpy as np

from common import LANG, emit, ffmpeg_bin, log, norm, read_json, write_json

MODEL = os.environ.get("VF_WHISPER_MODEL", "large-v3-turbo")


def _add_cuda_dlls() -> None:
    """cuBLAS/cuDNN installés par pip (nvidia-*-cu12) : on les rend visibles à ctranslate2."""
    for sp in site.getsitepackages() + [site.getusersitepackages()]:
        for d in glob.glob(os.path.join(sp, "nvidia", "*", "bin")):
            try:
                os.add_dll_directory(d)
            except OSError:
                pass
            os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")


def load_model():
    _add_cuda_dlls()
    from faster_whisper import WhisperModel
    tries = [("cuda", "float16"), ("cpu", "int8")]
    forced = os.environ.get("VF_WHISPER_DEVICE")
    if forced:
        tries = [t for t in tries if t[0] == forced]
    last = None
    for device, ctype in tries:
        try:
            t0 = time.time()
            m = WhisperModel(MODEL, device=device, compute_type=ctype)
            log(f"Whisper {MODEL} chargé sur {device}/{ctype} en {time.time() - t0:.1f}s")
            return m, f"{device}/{ctype}"
        except Exception as e:
            log(f"Whisper indisponible sur {device}/{ctype} : {e}")
            last = e
    raise RuntimeError(f"impossible de charger Whisper : {last}")


def key(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", norm(w))


def script_tokens(segs: list[dict]) -> list[dict]:
    toks = []
    for s in segs:
        for w in s["text"].split():
            toks.append({"word": w, "seg": s["index"], "k": key(w)})
    return toks


def transfer_timings(toks: list[dict], heard: list[dict], segs: list[dict]) -> None:
    a = [t["k"] for t in toks]
    b = [h["k"] for h in heard]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            for i, j in zip(range(i1, i2), range(j1, j2)):
                toks[i]["start"], toks[i]["end"] = heard[j]["start"], heard[j]["end"]
        elif op == "replace":
            # ex. script "29" / entendu "vingt-neuf" : on répartit la plage entendue au prorata des lettres
            t0, t1 = heard[j1]["start"], heard[j2 - 1]["end"]
            _spread(toks[i1:i2], t0, t1)
    # Mots jamais entendus (op "delete") : interpolation entre voisins connus.
    n = len(toks)
    i = 0
    while i < n:
        if "start" in toks[i]:
            i += 1
            continue
        j = i
        while j < n and "start" not in toks[j]:
            j += 1
        seg_lo = segs[toks[i]["seg"]]["start"]
        seg_hi = segs[toks[j - 1]["seg"]]["end"]
        lo = toks[i - 1]["end"] if i > 0 else seg_lo
        hi = toks[j]["start"] if j < n else seg_hi
        if hi - lo < 0.06 * (j - i):  # pas de place entre les voisins : on déborde un peu
            hi = lo + 0.12 * (j - i)
        _spread(toks[i:j], lo, hi)
        i = j


def _spread(toks: list[dict], t0: float, t1: float) -> None:
    weights = [max(1, len(t["k"])) for t in toks]
    total = sum(weights)
    t = t0
    for tok, w in zip(toks, weights):
        d = (t1 - t0) * w / total
        tok["start"], tok["end"] = t, t + d
        t += d


def finalize(toks: list[dict], segs: list[dict]) -> list[dict]:
    out = []
    prev_end = 0.0
    for t in toks:
        s = segs[t["seg"]]
        start = min(max(t["start"], s["start"] - 0.05, prev_end), s["end"])
        end = max(min(t["end"], s["end"] + 0.05), start + 0.05)
        out.append({"word": t["word"], "start": round(start, 3), "end": round(end, 3), "seg": t["seg"]})
        prev_end = start
    return out


_MODEL = None
_HEARD: dict[str, list[dict]] = {}  # empreinte du fichier audio -> mots entendus (évite 2 transcriptions)


def model_once():
    global _MODEL
    if _MODEL is None:
        _MODEL = load_model()
    return _MODEL


def transcribe(wav: Path, texts: list[str]) -> list[dict]:
    """Mots entendus par Whisper dans wav (résultat mis en cache : même fichier = même résultat)."""
    import hashlib
    digest = hashlib.sha256(Path(wav).read_bytes()).hexdigest() + str(hash(tuple(texts)))
    if digest in _HEARD:
        log("Transcription : réutilisée (déjà faite pour ce fichier)")
        return _HEARD[digest]
    model, _ = model_once()
    t0 = time.time()
    prompt = " ".join(texts)[:800]  # aide Whisper à reconnaître le vocabulaire
    # Décodage par ffmpeg (16 kHz mono) plutôt que par PyAV : évite les incompatibilités de versions.
    pcm = subprocess.run([ffmpeg_bin(), "-v", "error", "-i", str(wav), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    audio = np.frombuffer(pcm, dtype=np.float32)
    result, _info = model.transcribe(audio, language=LANG, word_timestamps=True, beam_size=1,
                                     condition_on_previous_text=False, initial_prompt=prompt,
                                     hallucination_silence_threshold=0.5)
    heard = [{"word": w.word.strip(), "start": w.start, "end": w.end, "k": key(w.word)}
             for s in result for w in (s.words or []) if key(w.word)]
    log(f"Transcription : {len(heard)} mots en {time.time() - t0:.1f}s")
    _HEARD[digest] = heard
    return heard


def run(run_dir) -> dict:
    run_dir = Path(run_dir)
    meta = read_json(run_dir / "segments.json")
    segs = meta["segments"]
    wav = run_dir / "voice.wav"
    _, device = model_once()
    heard = transcribe(wav, [s["text"] for s in segs])

    toks = script_tokens(segs)
    transfer_timings(toks, heard, segs)
    words = finalize(toks, segs)
    matched = sum(b.size for b in difflib.SequenceMatcher(None, [t["k"] for t in toks], [h["k"] for h in heard],
                                                          autojunk=False).get_matching_blocks())
    write_json(run_dir / "words.json", words)
    write_json(run_dir / "whisper_raw.json", [{k: v for k, v in h.items() if k != "k"} for h in heard])
    ratio = round(matched / max(1, len(toks)), 3)
    log(f"words.json : {len(words)} mots, {ratio:.0%} reconnus tels quels par Whisper")
    return {"words": str(run_dir / "words.json"), "n_words": len(words), "match_ratio": ratio, "whisper": device}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", required=True)
    args = ap.parse_args()
    emit({"ok": True, **run(args.dir)})


if __name__ == "__main__":
    main()
