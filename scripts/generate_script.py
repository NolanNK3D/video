"""Génère le script JSON d'une vidéo avec Claude Code (headless) et le valide.

  python generate_script.py --sujet "..." --type explication|histoire --out DOSSIER [--model sonnet]

- claude -p --output-format json --json-schema (sortie structurée), sans outils ni MCP.
- Validation par validate_script.py ; si invalide, nouvel essai avec la liste des erreurs (2 essais max).
- stdout : {"ok": true, "script": ".../script.json", ...} ou {"ok": false, "error": "..."} (code 1).
Fonctionne sous Windows et Linux (remplace l'ancien generate_script.ps1).
"""
from __future__ import annotations

import argparse
import json
import re
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from common import CHANNEL, LANG, ROOT, SCRIPTS, emit, fail, load_stats, log, read_json, slugify, write_json


def claude_bin() -> str:
    cfg = read_json(ROOT / "config.json").get("script", {}) if (ROOT / "config.json").exists() else {}
    for c in (os.environ.get("VF_CLAUDE"), cfg.get("claude"), shutil.which("claude"),
              str(Path.home() / ".local" / "bin" / ("claude.exe" if os.name == "nt" else "claude"))):
        if c and Path(c).exists():
            return c
    fail("claude introuvable (installe Claude Code ou définis VF_CLAUDE)")


def ask_claude(prompt: str, schema: dict, model: str, system_file: Path, cwd: Path, timeout: int) -> tuple[int, str, str]:
    cmd = [claude_bin(), "-p", "--output-format", "json", "--json-schema", json.dumps(schema, ensure_ascii=False),
           "--model", model, "--system-prompt-file", str(system_file), "--tools", "", "--strict-mcp-config",
           "--setting-sources", "project", "--no-session-persistence"]
    try:
        p = subprocess.run(cmd, input=prompt, cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout)
    except subprocess.TimeoutExpired:
        return -1, "", f"délai dépassé ({timeout} s)"
    return p.returncode, p.stdout, p.stderr


def scenes_all(d: dict) -> list:
    return [d.get("ville", {}).get("hook_stage", {})] + [s.get("stage", {}) for s in d.get("scenes", [])]


def validate_ville(stdout: str, sujet: str = "") -> dict:
    """Contrôles du format « Dans cette ville » (le schéma JSON fait déjà l'essentiel)."""
    from validate_script import extract
    try:
        d = extract(stdout)
    except Exception as e:
        return {"ok": False, "errors": [f"JSON illisible : {e}"]}
    errs: list[str] = []
    cast_list = d.get("ville", {}).get("cast", [])
    cast = {c.get("id") for c in cast_list}
    for c in cast_list:  # cohérence : une fille ne devient pas un garçon d'une scène à l'autre
        g, h = c.get("gender"), c.get("hairStyle")
        if g == "fille" and h not in ("long", "bun"):
            errs.append(f"{c.get('id')} est une fille : hairStyle long ou bun (pas {h})")
        if g == "garçon" and h in ("long", "bun"):
            errs.append(f"{c.get('id')} est un garçon : hairStyle short, spiky, cap ou bald (pas {h})")
        if c.get("id") == "rico" and g != "garçon":
            errs.append("rico est un garçon")
    hero = "toi" if NUIT else "rico"
    if hero not in cast:
        errs.append(f"le casting doit commencer par le héros {hero}")
    if NUIT and not any(a.get("fx") in ("shadow", "ghost") for sc in scenes_all(d) for a in sc.get("actors", [])):
        errs.append("la menace (fx shadow ou ghost) doit apparaître au moins une fois")
    if NUIT and EP_NEED_CHOICE.get("on") and len([c for c in d.get("choix") or [] if c.strip()]) != 2:
        errs.append("choix : exactement 2 options courtes (A et B) pour la suite")
    scenes = d.get("scenes", [])
    if not 8 <= len(scenes) <= 15:
        errs.append(f"{len(scenes)} scènes (attendu 9 à 13)")
    words = len(d.get("hook", "").split()) + sum(len(s.get("voiceover_text", "").split()) for s in scenes)
    if not 108 <= words <= 145:
        errs.append(f"{words} mots au total (attendu 118 à 135)")
    stages = [d.get("ville", {}).get("hook_stage", {})] + [s.get("stage", {}) for s in scenes]
    for i, st in enumerate(stages):
        bad = [a.get("id") for a in st.get("actors", []) if a.get("id") not in cast]
        if bad:
            errs.append(f"scène {i} : personnages inconnus {bad}")
        if not st.get("actors"):
            errs.append(f"scène {i} : aucun personnage")
        for a in st.get("actors", []):
            a["scale"] = max(0.3, min(3.0, float(a.get("scale") or 1)))
    compteur = NUIT or (bool(sujet) and not sujet.lower().startswith(("dans cette ville", "in this town")))  # titre libre
    start = "in this town" if LANG == "en" else "dans cette ville"
    if not compteur and not d.get("title", "").lower().startswith(start):
        errs.append(f"le titre doit commencer par « {start.capitalize()}, »")
    if errs:
        return {"ok": False, "errors": errs, "script": d}
    d["type"] = "ville"
    if NUIT:
        d["horreur"] = True
        if not EP_NEED_CHOICE.get("on"):
            d.pop("choix", None)
    if compteur and not sujet[:1].isdigit():  # titre libre choisi exprès (format du top 30) : on le garde tel quel
        d["title"] = sujet.rstrip(" .")
    return {"ok": True, "script": d, "title": d["title"], "words": words}


NUIT = CHANNEL == "nuit"  # Minuit 3D : horreur en séries de 3 épisodes, la suite est votée en commentaire
EP_RE = re.compile(r"\s*\((?:é|e)pisode\s*([123])\)\s*$", re.I)
EP_NEED_CHOICE: dict = {}

NUIT_EP = {
    1: """
## ÉPISODE 1 (sur 3)
- Pose la situation et la règle, fais monter la peur, puis ARRÊTE-TOI sur un DILEMME au pire moment.
- Avant-dernière scène : le dilemme (« La poignée tourne. Tu as deux secondes. »).
- Dernière scène : « Tu ouvres… ou tu te caches ? Écris A ou B en commentaire. » (adapte aux deux options).
- choix = les 2 options, courtes (3 à 6 mots chacune, à l'infinitif ou en « tu ») : A en premier, B en second.
  Les deux options doivent être tentantes et mener à des suites très différentes.
""",
    2: """
## ÉPISODE 2 (sur 3)
Voici l'épisode 1 (JSON) :
{prev}
Les spectateurs ont VOTÉ : {vote}
- title = le sujet tel quel avec « (Épisode 2) ». hook = « Vous avez choisi : » + l'option gagnante, en une phrase choc.
- REPRENDS À L'IDENTIQUE ville.cast de l'épisode 1 (mêmes id, couleurs, menace identique) et le même lieu au départ.
- Raconte ce qui arrive AVEC ce choix : une conséquence surprenante, la menace se rapproche, on découvre un indice sur
  ce qu'elle est. Puis un NOUVEAU dilemme encore plus fort.
- Dernière scène : la question A ou B en commentaire. choix = les 2 nouvelles options (3 à 6 mots).
- L'épisode doit se comprendre même sans avoir vu l'épisode 1 (un rappel en une phrase).
""",
    3: """
## ÉPISODE 3 (FIN)
Voici les épisodes précédents (JSON) :
{prev}
Les spectateurs ont VOTÉ : {vote}
- title = le sujet tel quel avec « (Épisode 3) ». hook = « Vous avez choisi : » + l'option gagnante, en une phrase choc.
- REPRENDS À L'IDENTIQUE ville.cast des épisodes précédents.
- Raconte la FIN avec ce choix : la vérité sur la menace, et un TWIST final glaçant mais logique, qui donne envie de
  revoir l'épisode 1 (un détail du début prend tout son sens). Dernière phrase courte qui fait frissonner.
- Pas de choix A/B dans cet épisode (laisse choix vide) : la dernière phrase est la chute.
""",
}

CRITIC_NUIT = """Tu es le meilleur script doctor de Shorts d'horreur (chaînes d'histoires qui font peur à 10 millions de vues).
Voici un script pour la chaîne Minuit 3D. Rends-le TERRIFIANT, sans changer le sujet, l'épisode ni le format JSON :
1. HOOK glaçant en moins de 3 secondes (une règle, un détail impossible, un message), au présent, en « tu ».
2. Chaque phrase fait monter l'angoisse d'un cran ; supprime tout ce qui est descriptif, mou ou répété.
3. Détails sensoriels concrets (un bruit, une lumière, un souffle) ; la menace se montre peu, puis plus près.
4. Fin : dilemme A/B fort (épisodes 1 et 2, champ choix gardé) ou twist final glaçant et logique (épisode 3).
5. Cohérence totale (même héros « toi », même menace, la règle ne change pas) et tout public (pas de gore).
6. LONGUEUR STRICTE : 115 à 135 mots au total (hook + voix off), 9 à 13 scènes. COMPTE les mots : au-delà de 135,
   la vidéo est refusée. Garde tel quel ce qui est déjà excellent.
Renvoie le script final complet.

SCRIPT ACTUEL :
"""


def nuit_schema(schema: dict, choice: bool) -> dict:
    """Schéma Rico + décors/effets d'horreur + champ choix (A/B)."""
    import copy
    sc = copy.deepcopy(schema)

    def walk(o):
        if isinstance(o, dict):
            e = o.get("enum")
            if isinstance(e, list) and "street" in e:
                o["enum"] = e + [x for x in ("forest", "corridor") if x not in e]
            if isinstance(e, list) and "ghost" in e:
                o["enum"] = e + (["shadow"] if "shadow" not in e else [])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(sc)
    sc["properties"]["choix"] = {"type": "array", "items": {"type": "string"},
                                 "description": "Les 2 options du vote en commentaire (A puis B), 3 à 6 mots chacune"
                                 + ("" if choice else " ; LAISSE VIDE pour l'épisode 3")}
    if choice:
        sc.setdefault("required", []).append("choix")
    return sc


def series_vote(prev_title: str) -> str:
    """Option gagnante du vote (commentaires A/B) de l'épisode précédent ; A par défaut."""
    try:
        sys.path.insert(0, str(SCRIPTS))
        from votes import winner
        return winner(prev_title)
    except Exception as e:
        log(f"  vote illisible ({e}) : option A par défaut")
        return "A"


SERIES = ROOT / "series"  # partie 1 des séries, gardée dans le dépôt pour écrire la partie 2 (même le lendemain)
PART_RE = re.compile(r"\s*\((?:partie|part)\s*([12])\)\s*$", re.I)

SERIES_1 = """
## SÉRIE — PARTIE 1 (sur 2)
Cette vidéo est la PARTIE 1 d'une histoire en deux parties : c'est elle qui fait ABONNER les gens pour voir la suite.
- title = le sujet tel quel, avec « (Partie 1) » à la fin.
- Raconte la mise en place et la montée de l'enjeu (même rythme, même longueur), puis ARRÊTE-TOI au moment le plus fort,
  juste avant la solution : un vrai cliffhanger (« Et c'est là que j'ai vu… », « Sauf que la porte s'est ouverte… »).
- Pas de « Ah non hein ! » ni de fin heureuse dans cette partie : ils arrivent dans la partie 2.
- Dernière scène : la phrase cliffhanger, puis « La suite dans la partie 2 ! » (dans la même voix off).
- description : terminée par « La partie 2 arrive sur la chaîne 👀 » au lieu de la question.
"""

SERIES_2 = """
## SÉRIE — PARTIE 2 (fin)
Cette vidéo est la PARTIE 2 et la FIN de l'histoire dont voici la partie 1 (JSON) :
{part1}
- title = le sujet tel quel, avec « (Partie 2) » à la fin. hook = « Partie 2 : » + une phrase choc qui rappelle l'enjeu.
- Scène 1 : rappel ultra rapide de la partie 1 (une phrase), puis on reprend EXACTEMENT au cliffhanger.
- REPRENDS À L'IDENTIQUE ville.cast de la partie 1 (mêmes id, noms, couleurs, genres, coiffures) et les mêmes lieux.
- Puis : « Ah non hein ! », l'idée maline de Rico, le retournement final et la fin heureuse (règles habituelles).
- La partie 2 doit être comprise même sans avoir vu la partie 1.
"""


CRITIC_VILLE = """Tu es le meilleur script doctor de YouTube Shorts du monde (chaînes d'animation à 10 millions de vues).
Voici un script pour la chaîne Rico Cubik. Rends-le EXCEPTIONNEL, sans changer le sujet ni le format JSON.
Passe chaque point en revue et corrige tout ce qui n'est pas au niveau :
1. HOOK : la règle doit choquer ou intriguer en moins de 3 secondes, mots simples, image spectaculaire (hook_stage).
2. Scène 1 : le twist personnel de Rico arrive TOUT DE SUITE (« Sauf que moi… », « Et moi… ») et crée une question.
3. Chaque phrase donne une raison de rester : enjeu qui monte, relance (« Jusqu'au jour où… », « Sauf que… »).
   Supprime toute phrase molle, descriptive ou répétée ; remplace-la par une action concrète, visuelle, drôle.
4. Vie réelle d'ado : l'enjeu doit parler à un ado de 10-16 ans (honte, amis, parents, crush, argent de poche, école).
5. « Ah non hein ! » au pire moment, puis une idée maline de Rico.
6. Fin : retournement surprenant MAIS logique avec la règle, fin heureuse, et la dernière phrase (courte, percutante)
   doit donner envie de revoir la vidéo depuis le début ou de commenter (effet boucle).
7. Cohérence totale : genres, prénoms, chiffres dits = étiquettes, tailles réalistes, la règle ne change pas.
8. Mise en scène : plans variés (wide, close, low), étiquettes qui racontent l'histoire, actions et expressions justes.
9. LONGUEUR STRICTE : 118 à 135 mots au total (hook + toutes les voix off), 9 à 13 scènes. COMPTE les mots avant de
   répondre : au-delà de 135, la vidéo est refusée. Garde tel quel ce qui est déjà excellent.
Renvoie le script final complet.

SCRIPT ACTUEL :
"""

CRITIC_MM = """Tu es le meilleur script doctor de YouTube Shorts de vulgarisation (chaînes à 1 million d'abonnés).
Voici un script. Rends-le EXCEPTIONNEL, sans changer le sujet, les faits vérifiés ni le format JSON :
1. Hook en moins de 3 secondes : le fait le plus fou ou la question la plus intrigante, en premier.
2. Chaque phrase relance la curiosité ; supprime les phrases molles, les généralités et les répétitions.
3. Un seul fil clair, des images concrètes, un retournement ou un « wow » final, dernière phrase courte qui donne
   envie de revoir ou de commenter.
4. Faits exacts uniquement (si un chiffre est douteux, formule-le prudemment). LONGUEUR STRICTE : 120 à 160 mots au
   total (hook + voix off) ; COMPTE les mots avant de répondre, au-delà la vidéo est refusée.
Renvoie le script final complet.

SCRIPT ACTUEL :
"""


def polish(script: dict, schema: dict, ville: bool, sujet: str, model: str, out: Path, timeout: int, note: str = "") -> dict:
    """Passe de relecture par un « script doctor » ; garde l'original si la version améliorée est invalide."""
    prompt = (CRITIC_NUIT if NUIT else CRITIC_VILLE if ville else CRITIC_MM) + json.dumps(script, ensure_ascii=False, indent=1) + note
    if ville and LANG == "en":
        prompt = "The script is for the ENGLISH channel: keep everything in natural American English.\n\n" + prompt
    t0 = time.time()
    code, stdout, stderr = ask_claude(prompt, schema, model, SCRIPTS / "prompt_system.md", out, timeout)
    (out / "claude_polish.json").write_text(stdout, encoding="utf-8")
    if code != 0 or not stdout.strip():
        log(f"  relecture ignorée (code {code})")
        return script
    if ville:
        res = validate_ville(stdout, sujet)
        if not res.get("ok"):  # une seconde chance avec les erreurs (souvent : trop long)
            log(f"  relecture refusée ({res.get('errors')}) : nouvel essai")
            retry = (prompt + "\n\nTa version améliorée a été REFUSÉE pour : " + "; ".join(res.get("errors") or [])
                     + "\nVersion refusée :\n" + stdout[:6000] + "\nCorrige-la (raccourcis si trop long) et renvoie-la.")
            code, stdout, stderr = ask_claude(retry, schema, model, SCRIPTS / "prompt_system.md", out, timeout)
            res = validate_ville(stdout, sujet) if code == 0 and stdout.strip() else {"ok": False, "errors": ["échec"]}
        if res.get("ok"):
            log(f"  relecture OK en {time.time() - t0:.0f} s : {res['words']} mots")
            return res["script"]
        log(f"  relecture refusée par le validateur : {res.get('errors')}")
        return script
    from validate_script import extract
    try:
        new = extract(stdout)
        if isinstance(new, dict) and new.get("scenes"):
            log(f"  relecture OK en {time.time() - t0:.0f} s")
            return new
    except Exception as e:  # noqa: BLE001
        log(f"  relecture illisible : {e}")
    return script


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sujet", required=True)
    ap.add_argument("--type", required=True, choices=["explication", "histoire", "ville"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--model", default="")
    ap.add_argument("--attempts", type=int, default=3)
    ap.add_argument("--timeout", type=int, default=300)
    args = ap.parse_args()

    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    cfg = read_json(ROOT / "config.json").get("script", {}) if (ROOT / "config.json").exists() else {}
    model = args.model or cfg.get("model") or "sonnet"
    ville = args.type == "ville"
    schema = read_json(SCRIPTS / ("script_schema_ville.json" if ville else "script_schema.json"))
    base = (SCRIPTS / ("prompt_nuit.md" if NUIT else "prompt_ville.md" if ville else "prompt_script.md")).read_text(encoding="utf-8-sig")
    if ville and LANG == "en":
        base = (SCRIPTS / "prompt_ville_en.md").read_text(encoding="utf-8-sig") + base
    base = base.replace("{{SUJET}}", args.sujet).replace("{{TYPE}}", args.type)
    ep_m = EP_RE.search(args.sujet) if NUIT else None
    ep = int(ep_m.group(1)) if ep_m else 0
    ep_file = SERIES / ("nuit-" + slugify(EP_RE.sub("", args.sujet)) + ".json") if ep else None
    if ep:
        schema = nuit_schema(schema, ep < 3)
        EP_NEED_CHOICE["on"] = ep < 3
        hist = json.loads(ep_file.read_text(encoding="utf-8")) if ep_file.exists() else {"episodes": []}
        prev = [e for e in hist["episodes"] if e.get("ep", 0) < ep]
        if ep > 1 and prev:
            last = prev[-1]
            letter = series_vote(last.get("title", ""))
            opts = last.get("choix") or []
            pick = opts[1] if letter == "B" and len(opts) > 1 else (opts[0] if opts else "")
            log(f"  vote de l'épisode {ep - 1} : {letter} ({pick})")
            base += NUIT_EP[ep].replace("{prev}", json.dumps([{k: e.get(k) for k in ("title", "hook", "scenes", "ville", "choix")}
                                                               for e in prev], ensure_ascii=False)[:14000]).replace(
                "{vote}", f"option {letter} : « {pick} »")
        elif ep < 3:
            if ep == 2:
                log("  épisode 1 introuvable : l'épisode 2 est écrit comme un début de série")
            base += NUIT_EP[1]
        else:  # épisode 3 sans les précédents : histoire complète qui se suffit à elle-même
            log("  épisodes précédents introuvables : l'épisode 3 devient une histoire complète")
            base += "\n## HISTOIRE COMPLÈTE\nRaconte une histoire complète avec un twist final glaçant. Pas de choix A/B.\n"
    part_m = PART_RE.search(args.sujet) if ville and not NUIT else None
    part = int(part_m.group(1)) if part_m else 0
    series_file = SERIES / (slugify(PART_RE.sub("", args.sujet)) + ".json") if part else None
    if part == 1:
        base += SERIES_1
    elif part == 2:
        if series_file.exists():
            base += SERIES_2.replace("{part1}", series_file.read_text(encoding="utf-8")[:8000])
        else:  # partie 1 introuvable : histoire complète autonome
            log("  partie 1 introuvable : la partie 2 devient une histoire complète")
            args.sujet = PART_RE.sub("", args.sujet)
            base = base.replace(" (Partie 2)", "").replace(" (partie 2)", "")
            part = 0
    best = load_stats().get("best_hashtags")
    if best:
        base += ("\n\nHashtags qui marchent le mieux sur la chaîne (d'après ses statistiques) : " + " ".join(best)
                 + ". Reprends ceux qui correspondent au sujet, complète avec des hashtags précis du sujet.\n")
    script_path = out / "script.json"

    errors: list[str] = []
    previous = ""
    for attempt in range(1, args.attempts + 1):
        prompt = base
        if attempt > 1:
            prompt += ("\n\nATTENTION : ta proposition précédente a été refusée par le validateur pour ces raisons :\n- "
                       + "\n- ".join(errors) + f"\n\nProposition refusée :\n{previous}\n\n"
                       "Renvoie une version corrigée qui respecte TOUTES les règles.")
        log(f"Essai {attempt}/{args.attempts} : claude ({model}) pour '{args.sujet}' [{args.type}]")
        t0 = time.time()
        code, stdout, stderr = ask_claude(prompt, schema, model, SCRIPTS / "prompt_system.md", out, args.timeout)
        raw = out / f"claude_raw_{attempt}.json"
        raw.write_text(stdout, encoding="utf-8")
        log(f"  réponse en {time.time() - t0:.0f} s (code {code})")
        if code != 0 or not stdout.strip():
            errors = [f"échec de claude (code {code}) : {(stderr + ' ' + stdout).strip()[:400]}"]
            log(f"  {errors[0]}")
            continue

        if ville:
            res = validate_ville(stdout, args.sujet)
            if res.get("ok"):
                if cfg.get("polish", True):
                    note = {1: "\n\nIMPORTANT : c'est la PARTIE 1 d'une série. GARDE le cliffhanger final et « La suite dans "
                               "la partie 2 ! », PAS de résolution ni de « Ah non hein ! » (point 5 et 6 ne s'appliquent pas).",
                            2: "\n\nIMPORTANT : c'est la PARTIE 2 d'une série : garde le rappel du début, le casting "
                               "identique et le « (Partie 2) » du titre."}.get(part, "")
                    if ep:
                        note = (f"\n\nIMPORTANT : c'est l'ÉPISODE {ep} sur 3, garde « (Épisode {ep}) » dans le titre, le casting "
                                + ("et le champ choix (2 options A/B), avec la question A ou B en dernière scène."
                                   if ep < 3 else "identique, et termine sur le twist final (choix vide)."))
                    res["script"] = polish(res["script"], schema, True, args.sujet, cfg.get("critic_model") or model,
                                           out, args.timeout, note)
                    res["title"] = res["script"].get("title", res["title"])
                write_json(script_path, res["script"])
                if ep:
                    SERIES.mkdir(exist_ok=True)
                    hist = json.loads(ep_file.read_text(encoding="utf-8")) if ep_file.exists() else {"episodes": []}
                    hist["episodes"] = [e for e in hist["episodes"] if e.get("ep") != ep] + [{"ep": ep, **res["script"]}]
                    write_json(ep_file, hist)
                if part == 1:
                    SERIES.mkdir(exist_ok=True)
                    write_json(series_file, res["script"])
                log(f"  script valide : {res['words']} mots")
                emit({"ok": True, "script": str(script_path), "title": res["title"], "words": res["words"],
                      "attempts": attempt, "model": model})
                return
            errors = res["errors"]
            previous = json.dumps(res.get("script"), ensure_ascii=False, indent=2) if res.get("script") else stdout
            continue

        v = subprocess.run([sys.executable, str(SCRIPTS / "validate_script.py"), "--in", str(raw), "--type", args.type,
                            "--out", str(script_path)], capture_output=True, text=True, encoding="utf-8")
        if v.stderr.strip():
            log(v.stderr.rstrip())
        try:
            res = json.loads(v.stdout.strip().splitlines()[-1])
        except Exception:
            res = {"ok": False, "errors": [f"validateur illisible : {v.stdout[-300:]}"]}
        if res.get("ok") and cfg.get("polish", True):
            better = polish(read_json(script_path), schema, False, args.sujet, cfg.get("critic_model") or model, out,
                            args.timeout)
            if better is not None:
                tmp = out / "claude_polish_ok.json"
                tmp.write_text(json.dumps(better, ensure_ascii=False), encoding="utf-8")
                v2 = subprocess.run([sys.executable, str(SCRIPTS / "validate_script.py"), "--in", str(tmp), "--type",
                                     args.type, "--out", str(out / "script_polished.json")], capture_output=True,
                                    text=True, encoding="utf-8")
                try:
                    r2 = json.loads(v2.stdout.strip().splitlines()[-1])
                except Exception:
                    r2 = {"ok": False}
                if r2.get("ok"):
                    (out / "script_polished.json").replace(script_path)
                    res = r2
                else:
                    log(f"  relecture refusée par le validateur : {r2.get('errors')}")
        if res.get("ok"):
            log(f"  script valide : {res['words']} mots, environ {res['est_seconds']} s")
            emit({"ok": True, "script": str(script_path), "title": res["title"], "words": res["words"],
                  "est_seconds": res["est_seconds"], "attempts": attempt, "model": model})
            return
        errors = list(res.get("errors") or ["script invalide"])
        previous = json.dumps(res.get("script"), ensure_ascii=False, indent=2) if res.get("script") else stdout
    fail(f"script invalide après {args.attempts} essais : " + " | ".join(errors))


if __name__ == "__main__":
    main()
