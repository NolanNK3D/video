"""Valide (et normalise) le script JSON produit par Claude.

  python validate_script.py --in brut.json --type explication|histoire --out script.json

--in accepte soit le JSON du script, soit la sortie brute de `claude -p --output-format json`
(champ structured_output, ou à défaut le texte de "result").
Sortie stdout : {"ok": true, "script": "...", "words": N, "est_seconds": S}
             ou {"ok": false, "errors": [...]}  (code de sortie 2)
"""
from __future__ import annotations

import argparse
import json
import re
import sys

from common import emit, log, write_json

EMOJI_RE = re.compile(r"^\s*[\U0001F000-\U0001FAFF☀-➿⬀-⯿⌀-⏿〰〽㊗㊙]")
HASHTAG_RE = re.compile(r"^#[A-Za-z0-9_]+$")
WORDS_PER_SECOND = 2.9  # mesuré sur Kokoro à 1.1x (≈ 3.1 pour edge-tts)
MIN_WORDS, MAX_WORDS = 100, 170  # ≈ 34 à 58 s


def extract(raw: str) -> dict:
    data = json.loads(raw)
    if isinstance(data, dict) and data.get("type") == "result":  # enveloppe claude -p
        if data.get("is_error"):
            raise ValueError(f"claude a renvoyé une erreur : {data.get('result')}")
        if isinstance(data.get("structured_output"), dict):
            return data["structured_output"]
        text = data.get("result") or ""
        m = re.search(r"\{.*\}", text, re.S)
        if not m:
            raise ValueError("pas de JSON dans la réponse de claude")
        return json.loads(m.group(0))
    return data


def n_words(s: str) -> int:
    return len(re.findall(r"[\wÀ-ÿ'’-]+", s or ""))


def normalize(d: dict) -> dict:
    for k in ("title", "hook", "description"):
        if isinstance(d.get(k), str):
            d[k] = re.sub(r"\s+", " ", d[k]).strip()
    for sc in d.get("scenes") or []:
        for k in ("on_screen_text", "voiceover_text", "visual_hint"):
            if isinstance(sc.get(k), str):
                sc[k] = re.sub(r"\s+", " ", sc[k]).strip()
    tags = []
    for h in d.get("hashtags") or []:
        if isinstance(h, str):
            h = "#" + h.strip().lstrip("#").replace(" ", "")
            if h.lower() not in [t.lower() for t in tags]:
                tags.append(h)
    d["hashtags"] = tags
    return d


def validate(d: dict, expected_type: str) -> list[str]:
    e = []
    for k, t in (("title", str), ("hook", str), ("type", str), ("scenes", list), ("description", str), ("hashtags", list)):
        if not isinstance(d.get(k), t):
            e.append(f"champ '{k}' manquant ou de mauvais type")
    if e:
        return e
    if d["type"] != expected_type:
        e.append(f"type = '{d['type']}' au lieu de '{expected_type}'")
    if not 10 <= len(d["title"]) <= 100:
        e.append(f"title fait {len(d['title'])} caractères (10 à 100)")
    if re.search(r"[<>]", d["title"] + d["description"]):
        e.append("les caractères < et > sont interdits par YouTube (title/description)")
    hw = n_words(d["hook"])
    if not 4 <= hw <= 16:
        e.append(f"hook fait {hw} mots (6 à 14 attendus)")
    if not 3 <= len(d["scenes"]) <= 6:
        e.append(f"{len(d['scenes'])} scènes (3 à 6 attendues)")
    total = hw
    for i, sc in enumerate(d["scenes"], 1):
        if not isinstance(sc, dict):
            e.append(f"scène {i} invalide")
            continue
        for k in ("on_screen_text", "voiceover_text", "visual_hint"):
            if not isinstance(sc.get(k), str) or not sc[k].strip():
                e.append(f"scène {i} : '{k}' manquant")
        if not isinstance(sc.get("illustration"), str) or len(sc.get("illustration", "").split()) < 8:
            e.append(f"scène {i} : 'illustration' manquante ou trop courte")
        st = sc.get("stat")
        if isinstance(st, dict) and st.get("value") and (len(st["value"]) > 12 or len(st.get("label", "")) > 40):
            e.append(f"scène {i} : stat trop longue (valeur 12 car. max, légende 40 car. max)")
        ost, vo, vh = sc.get("on_screen_text", ""), sc.get("voiceover_text", ""), sc.get("visual_hint", "")
        if len(ost) > 45 or n_words(ost) > 8:
            e.append(f"scène {i} : on_screen_text trop long ({len(ost)} car., {n_words(ost)} mots ; max 40 car. / 6 mots)")
        w = n_words(vo)
        total += w
        if not 8 <= w <= 60:
            e.append(f"scène {i} : voiceover_text fait {w} mots (15 à 45 attendus)")
        if re.search(r"[%&/+=()\[\]{}<>*#@]", vo + d["hook"]) or EMOJI_RE.search(vo):
            e.append(f"scène {i} : symboles, parenthèses ou emoji dans le texte lu (à écrire en toutes lettres)")
        if not EMOJI_RE.match(vh):
            e.append(f"scène {i} : visual_hint doit commencer par un emoji")
    if not MIN_WORDS <= total <= MAX_WORDS:
        e.append(f"{total} mots au total (hook + voix off) ≈ {total / WORDS_PER_SECOND:.0f} s ; "
                 f"il faut {MIN_WORDS} à {MAX_WORDS} mots (viser 120 à 150)")
    if len(d["description"]) < 20 or len(d["description"]) > 1500:
        e.append(f"description de {len(d['description'])} caractères (20 à 1500)")
    if not 3 <= len(d["hashtags"]) <= 8:
        e.append(f"{len(d['hashtags'])} hashtags (4 à 6 attendus)")
    bad = [h for h in d["hashtags"] if not HASHTAG_RE.match(h)]
    if bad:
        e.append(f"hashtags invalides (lettres sans accents, chiffres, _ uniquement) : {bad}")
    if "#shorts" not in [h.lower() for h in d["hashtags"]]:
        e.append("#shorts doit faire partie des hashtags")
    return e


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--in", dest="inp", required=True)
    ap.add_argument("--type", required=True, choices=["explication", "histoire"])
    ap.add_argument("--out", required=True)
    args = ap.parse_args()
    try:
        with open(args.inp, encoding="utf-8-sig") as f:
            d = normalize(extract(f.read()))
    except Exception as ex:  # JSON illisible
        emit({"ok": False, "errors": [f"JSON illisible : {ex}"]})
        sys.exit(2)
    errors = validate(d, args.type)
    if errors:
        for x in errors:
            log(f"  - {x}")
        emit({"ok": False, "errors": errors, "script": d})
        sys.exit(2)
    write_json(args.out, d)
    total = n_words(d["hook"]) + sum(n_words(s["voiceover_text"]) for s in d["scenes"])
    emit({"ok": True, "script": args.out, "title": d["title"], "words": total,
          "est_seconds": round(total / WORDS_PER_SECOND)})


if __name__ == "__main__":
    main()
