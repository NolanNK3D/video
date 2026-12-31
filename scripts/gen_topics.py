"""Ajoute des sujets "à faire" dans sujets.csv quand il en reste trop peu (Claude Code headless).

  python gen_topics.py [--min 6] [--count 12]

Si sujets.csv contient moins de --min sujets "à faire", demande --count nouveaux sujets à Claude,
variés (thèmes et types différents), en évitant tous les sujets déjà présents.
stdout : {"ok": true, "added": N, "todo": M}
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess

from common import CHANNEL, SCRIPTS, emit, fail, log, norm
from generate_script import claude_bin
from pick_topic import TYPES, load, save
from common import load_stats

SCHEMA = {
    "type": "object",
    "properties": {
        "topics": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "sujet": {"type": "string", "description": "Sujet précis et intrigant, 4 à 14 mots"},
                    "type": {"type": "string", "enum": ["ville"] if CHANNEL in ("ville", "town", "nuit") else ["explication", "histoire"]},
                    "score": {"type": "integer", "description": "Potentiel viral de 1 à 10, noté SÉVÈREMENT"},
                },
                "required": ["sujet", "type", "score"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["topics"],
    "additionalProperties": False,
}

PROMPT = """Propose {count} sujets de vidéos courtes (YouTube Shorts) en français, pour un large public.

Deux types :
- "explication" : comment ou pourquoi quelque chose fonctionne (science, corps humain, technologie, nature, quotidien).
- "histoire" : une histoire vraie marquante (personnage, arnaque, exploit, mystère, invention, catastrophe, record).

Règles :
- Environ moitié "explication", moitié "histoire", dans un ordre mélangé.
- Varie fortement les thèmes : jamais deux sujets proches dans la liste.
- Sujets précis et intrigants, qui donnent envie de cliquer, avec des faits solides et vérifiables.
- Formules qui cartonnent chez « Les génies des sciences » (174 k abonnés, jusqu'à 400 k vues) — idées nouvelles seulement :
  • le PARADOXE : « Normalement, [chose évidente] ne devrait pas [exister / marcher] » ;
  • le « ET SI… » : « Et si [constante du monde] était différente ? » (la lumière, la gravité, la Lune…) ;
  • le GÉNIE + DÉTAIL HUMAIN inattendu : « [Savant célèbre] a [fait un truc fou]… avant de [l'exploit] » ;
  • le CHIFFRE VERTIGINEUX : « Un nombre plus grand que tout », « plier une feuille 42 fois… » ;
  • le FAIT CONTRE-INTUITIF du quotidien ou de saison (« le soleil se couche plus tôt le 12 décembre que le 21 ») ;
  • le LIEN SURPRENANT entre toi et l'Histoire (« ton verre d'eau a été bu par un dinosaure »).
- Titre = la phrase choc elle-même, 35 à 70 caractères, compréhensible sans contexte, sans « Comment fonctionne… ».
- UN SEUL sujet par titre, cohérent du début à la fin (jamais deux idées collées, ex. interdit : « Le fromage de Noël :
  pourquoi la neige crisse »). Relis chaque titre : il doit avoir du sens pour quelqu'un qui ne connaît pas le sujet.
- Pas de sujets politiques, médicaux (conseils de santé), financiers (conseils d'investissement) ni choquants.
- N'en reprends AUCUN de cette liste (déjà traités ou prévus) :
{existing}
"""


PROMPT_VILLE = """Propose {count} sujets pour des YouTube Shorts « Dans cette ville » en français (mois en cours : {month}).

Analyse des 30 meilleures vidéos du genre (500 000 à 1,3 million de vues) : les gagnantes ont une règle ULTRA SIMPLE,
universelle, comprise en une seconde par un enfant de 10 ans comme par un adulte, qui touche une émotion de base
(argent, pouvoir, amour, honte, interdit, injustice, mystère). Titre COURT : 35 à 60 caractères.

TOP 30 DES CHAÎNES DU GENRE (déc. 2026, vues moyennes de leurs dernières vidéos : 300 000 à 10 millions) — ce qui
fait les plus gros scores (10 à 44 millions de vues) :
A. L'INFO CACHÉE RENDUE VISIBLE au-dessus des têtes : « Tout le monde peut voir tes mensonges », « …combien de personnes
   t'aiment », « Ton nombre indique ta force », « Il voyait un mot au-dessus de la tête de chacun ». Parfait pour nos étiquettes.
B. L'ENFANT AU POUVOIR UNIQUE : « Le garçon qui pouvait emprunter le talent des autres », « L'enfant qui pouvait traverser
   n'importe quoi », « Tout ce qu'il touchait devenait de l'or » (titre sans « Dans cette ville »).
C. L'AMOUR / LE CRUSH (énorme chez les 12-18 ans) : « Ton prénom choisit ta petite amie », « Et si tu restais collé à ton
   crush ? », « Si vos prénoms partagent une lettre, vous ne pourrez jamais sortir ensemble ».
D. LA RÈGLE DANGEREUSE ET MYSTÉRIEUSE (sans violence) : « Ne sors JAMAIS la nuit », « Ne lui dis jamais ton prénom »,
   « Les statues bougent… », « Respirer est payant ».
E. LE MONDE ENTIER TRANSFORMÉ, titre ultra court avec « … » : « Le monde des fruits… », « Tout le monde vit dans une seule
   tour », « Chacun a sa propre planète ».
G. LA LOI DU MAIRE (format à des millions de vues, au moins 1 sujet sur 3) : une loi absurde que la police fait
   appliquer, et le héros est le seul hors-la-loi : « Dans cette ville, être en retard est un crime », « Dans cette ville,
   le Maire a interdit les anniversaires ». Jamais la taille ni « être petit » (déjà fait par un concurrent).
F. L'ÉMOTION QUI FAIT PLEURER, avec une fin qui sauve : « Il a sauvé toute son école parce qu'il était en retard ».
Les titres SANS « Dans cette ville » sont autorisés et souvent plus forts (formats B, E, F). Les mèmes du moment
(« chut », « Patrick », danses virales) marchent aussi en FR, mais seulement s'ils sont encore d'actualité.

Les FORMULES qui cartonnent (utilise-les, mais avec des idées 100 % nouvelles) :
1. L'INTERDIT : « Dans cette ville, il est interdit de … » (dire non, s'asseoir, pleurer, chuchoter…) → l'enjeu est immédiat.
2. LE PRIX : « Dans cette ville, [geste banal] coûte [somme] € » → chaque action devient un drame.
3. LE STATUT : « Dans cette ville, le premier / le dernier / le plus … devient roi / maire / riche ».
4. LE DESTIN À 10 ANS : « Dans cette ville, à dix ans, on reçoit … pour toute sa vie » (métier, pouvoir, âge, couleur…).
5. « TOUT LE MONDE … SAUF MOI » : tout le monde a / est quelque chose, sauf Rico (environ 1 sujet sur 3).
6. « … ET C'EST DE MA FAUTE » : quelque chose d'énorme arrive à toute la ville, et c'est Rico la cause.
7. LE MYSTÈRE : « Dans cette ville, on n'a pas le droit de …, alors pourquoi … ? » → question qui force à regarder la fin.
8. LA SAISON : en décembre, Noël, le Père Noël, les cadeaux, le réveillon ; en été les vacances ; etc. (2 ou 3 sujets).

Règles :
- ÉCOLE (notes, profs, bulletin, récré, cantine) : notre MEILLEUR thème (24 700 et 10 700 vues, 85 % regardés) → environ
  1 sujet sur 3, jamais deux à la suite.
- PRIORITÉ à la VIE RÉELLE D'UN ADO avec un enjeu personnel immédiat (notes, crush, parents, argent de poche, téléphone,
  Noël et cadeaux en décembre, anniversaire, meilleur ami). Les règles abstraites (rois, vœux, pouvoirs magiques) marchent
  2 à 4 fois moins chez nous.
- AU MAXIMUM 1 sujet sur la taille (grandir / rétrécir / géant) par lot.
- AUCUN RAPPORT entre deux sujets : chaque sujet dans un univers totalement différent (argent, pouvoir, sommeil, corps,
  âge, vérité, émotions, musique, temps, fêtes…). Jamais deux sujets du même thème, et alterne les formules
  (jamais deux « sauf moi » à la suite). Vérifie aussi qu'aucun sujet ne ressemble aux 5 derniers de la liste ci-dessous.
- Sois ORIGINAL : des concepts qu'on n'a jamais vus, qui font dire « quoi ?! » en une seconde.
- Pas de copie : les exemples ci-dessus montrent des MÉCANIQUES, ne reprends jamais leur idée précise (ni « respirer payant »,
  ni « voir les mensonges », ni « emprunter le talent ») ; n'utilise pas non plus les idées déjà vues ailleurs (interdit de dire non, Père Noël méchant, premier réveillé roi,
  toucher le sol coûte 10 €, dieu qui choisit à 10 ans, tous les bébés nés le même jour, 100 mots par jour…).
- La vidéo ne montre QUE des personnages humains en blocs dans 6 décors (rue, parc, salle de classe, maison, magasin, stade),
  avec des étiquettes au-dessus des têtes (prix, âge, score, statut). L'effet doit se voir SUR LES GENS : taille (de
  minuscule à 5 m maximum), actions (danser, courir, pleurer, rire, tomber, s'asseoir), étiquettes. Le Père Noël = un humain.
- INTERDIT : animaux, monstres, nourriture vivante, véhicules, objets magiques visibles, météo, « plus haut que le ciel ».
- Tout public, pas de violence, pas de marques, pas de noms de jeux vidéo, pas de religion ni de politique, pas de
  thème d'origine ou d'orientation.
- Évite les règles compliquées à deux étages (« chaque like sur ta photo te fait grandir d'un centimètre » = trop long).
- PAS de format « compteur » (« 10 fois… ») : il a échoué chez nous (1 600 vues).
- type = "ville" pour tous.
- Varie fortement les formules. N'en reprends AUCUNE de cette liste :
{existing}
"""


# Titres des concurrents (top 30) : un sujet trop proche est rejeté (pas de copie).
PROMPT_NUIT = """Propose {count} histoires d'horreur pour des YouTube Shorts français en 3D (chaîne « Minuit 3D »,
public 13-25 ans, mois en cours : {month}). Chaque histoire sera une SÉRIE DE 3 ÉPISODES racontés en « tu », où les
spectateurs votent la suite en commentaire (A ou B).
Chaque sujet = le TITRE de la série, 4 à 10 mots, qui glace et intrigue en une seconde. Formats qui marchent :
- une RÈGLE à ne pas enfreindre : « Ne réponds jamais si on frappe trois fois… », « Si ta mère t'appelle après minuit, raccroche » ;
- un DÉTAIL IMPOSSIBLE : « Ton reflet a cligné des yeux avant toi », « Il y a une porte de trop dans ta maison » ;
- une SITUATION du quotidien qui dérape : « Le dernier bus ne s'arrête jamais à ton arrêt », « Ton baby-sitting finit à 3h13 » ;
- un MESSAGE / APPEL : « Tu reçois un SMS de ton propre numéro », « 1 appel manqué : toi ».
Règles : lieux du quotidien (maison, couloir, école la nuit, forêt, rue, magasin, parc) ; peur psychologique, jamais
gore ni violence ; pas de personnes réelles, pas de faits divers réels, pas de marques, pas de copie de creepypastas
connues ; chaque sujet totalement différent des autres (lieu, menace, mécanique).
type = "ville" pour tous. Évite ces sujets déjà faits :
{existing}
"""

COMPETITORS = [
    "etre petit est un crime", "dans ma ville etre petit",
    "tout le monde peut voir tes mensonges", "combien de personnes vous aiment", "voir la veritable ombre de chacun",
    "ton nombre indique ta force", "emprunter le talent des autres", "traverser n'importe quoi",
    "tout ce qu'il touchait se transformait en or", "respirer est payant", "interdit de courir", "les statues bougent",
    "ton prenom choisit ta petite amie", "restais collee a ton crush", "prenoms partagent une lettre",
    "ne sors jamais la nuit", "ne lui dis jamais ton prenom", "le monde des fruits", "une seule tour",
    "chacun a sa propre planete", "1 000 000 de pas", "tout le monde vit dans une seule tour", "une ficelle dans le dos", "faites un calin echangez vos ages",
    "a chaque mensonge vous retrecissez", "interdit de dire non", "pere noel est mechant", "premier reveille devient roi",
    "toucher le sol coute", "un dieu te choisit", "tous les bebes sont nes le meme jour", "100 mots par jour",
    "invisibilites", "clones", "fois en or", "fois en slime", "voler 10 secondes", "fois sur les murs", "fois en lave",
]
STOP = set("dans cette ville ce monde le la les un une des de du d l a au aux et ou en ton ta tes ta son sa ses tu te t "
           "il elle on qui que quand chaque tout tous toute plus moi je j me m mon ma est sont pour par sur ne pas jamais "
           "the in this town world you your is a of to and".split())


def words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", norm(s)) if w not in STOP and len(w) > 2}


# Concepts des concurrents, détectés même reformulés (deux motifs doivent apparaître).
CONCEPTS = [
    (r"respir", r"pay|co[uû]t|euro|dollar|prix|cher"), (r"(voi|vois|voit|affich|lire|lit)", r"mens|menti|mensonge"),
    (r"emprunt|vole|copie", r"talent|rire|don|pouvoir des autres"), (r"travers", r"mur|tout|n.importe"),
    (r"touch", r"\bor\b|dor[eé]"), (r"(voi|vois|voit|affich)", r"ombre"), (r"pr[eé]nom", r"amou|copine|petite amie|crush|sortir|mari|epous|couple"),
    (r"statue", r"boug"), (r"interdit|jamais", r"courir"), (r"sol", r"co[uû]t|pay|euro"), (r"m[eê]me jour", r"b[eé]b[eé]|n[eé]s"),
    (r"(nombre|chiffre)", r"force"), (r"p[eè]re no[eë]l", r"m[eé]chant"), (r"interdit", r"\bnon\b"), (r"(100|cent) mots", r"jour"),
    (r"invisib", r"\b10\b|dix"), (r"clone", r".*"), (r"c[aâ]lin", r"[aâ]ge"),
]


def concept_copy(s: str) -> str | None:
    n = norm(s)
    for a, b in CONCEPTS:
        if re.search(a, n) and re.search(b, n):
            return f"concept {a} + {b}"
    return None


def too_close(s: str, others) -> str | None:
    """Renvoie le titre trop proche (au moins 2 mots importants en commun et la moitié des mots du sujet)."""
    a = words(s)
    for o in others:
        b = words(o)
        common = a & b
        if len(common) >= 2 and len(common) >= len(a) / 2:
            return o
    return None


def series_topics(rows: list[dict], existing: str, n: int, model: str, todo: int) -> None:
    """Minuit 3D : n séries de 3 épisodes, entrelacées 2 par 2 (épisode 1 de A et B le même jour, puis 2, puis 3)
    pour laisser une journée de vote en commentaire entre deux épisodes."""
    ep_re = re.compile(r"\s*\((?:é|e)pisode\s*\d\)\s*$", re.I)
    done = {norm(ep_re.sub("", r["sujet"])) for r in rows}
    prompt = PROMPT_NUIT.format(count=n * 3, existing="\n".join(sorted({"- " + ep_re.sub("", r["sujet"]) for r in rows[-300:]}))
                                or "- (aucun)", month=["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
                                "septembre", "octobre", "novembre", "décembre"][__import__("datetime").date.today().month - 1])
    prompt += ("\nNOTE chaque sujet (champ score, 1 à 10) comme un producteur exigeant : 10 = des millions de vues "
               "(compris en 1 seconde, frisson immédiat, envie de voir la suite) ; sois sévère.\n")
    st = load_stats()
    if st.get("top"):
        prompt += ("\nSéries qui ont LE MIEUX marché sur la chaîne :\n" + "\n".join(f"- {t}" for t in st["top"])
                   + "\nCelles qui ont le MOINS marché :\n" + "\n".join(f"- {t}" for t in st["flop"]) + "\n")
    log(f"{todo} épisode(s) à faire : demande de {n} nouvelles séries à Claude")
    p = subprocess.run([claude_bin(), "-p", "--output-format", "json", "--json-schema", json.dumps(SCHEMA),
                        "--model", model, "--system-prompt-file", str(SCRIPTS / "prompt_system.md"),
                        "--tools", "", "--strict-mcp-config", "--setting-sources", "project",
                        "--no-session-persistence"],
                       input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    try:
        data = json.loads(p.stdout)
        if data.get("is_error"):
            raise ValueError(data.get("result"))
        topics = sorted(data["structured_output"]["topics"], key=lambda x: -int(x.get("score") or 0))
        log("Tournoi : " + " | ".join(f"{x.get('score')}/10 {x.get('sujet', '')[:40]}" for x in topics[:6]) + " …")
    except Exception as e:
        fail(f"génération des sujets impossible (code {p.returncode}) : {e} {p.stderr[-300:]}")
    picked: list[str] = []
    for t in topics:
        s = " ".join(t.get("sujet", "").split()).rstrip(" .")
        if s and norm(s) not in done and not any(too_close(s, [x]) for x in picked):
            picked.append(s)
            done.add(norm(s))
        if len(picked) >= n:
            break
    picked = picked[: len(picked) // 2 * 2] or picked
    for i in range(0, len(picked), 2):
        pair = picked[i:i + 2]
        for ep in (1, 2, 3):
            for s in pair:
                rows.append({"sujet": f"{s} (Épisode {ep})", "type": "ville", "statut": "à faire"})
        log("  + séries : " + " / ".join(pair))
    save(rows)
    emit({"ok": True, "added": len(picked) * 3, "todo": todo + len(picked) * 3})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--min", type=int, default=6)
    ap.add_argument("--count", type=int, default=12)
    ap.add_argument("--model", default="sonnet")
    args = ap.parse_args()

    rows = load()
    todo = sum(r["statut"] == "à faire" for r in rows)
    if todo >= args.min:
        emit({"ok": True, "added": 0, "todo": todo})
        return

    existing = "\n".join(f"- {r['sujet']}" for r in rows[-300:]) or "- (aucun)"
    if CHANNEL == "nuit":
        return series_topics(rows, existing, max(2, args.count // 3 // 2 * 2), args.model, todo)
    prompt = (PROMPT_VILLE if CHANNEL in ("ville", "town") else PROMPT).format(
        count=args.count * 3, existing=existing,
        month=["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
               "novembre", "décembre"][__import__("datetime").date.today().month - 1])
    if CHANNEL == "town":
        prompt = ("CHAÎNE ANGLAISE : écris tous les sujets en anglais américain naturel. « Dans cette ville, » devient "
                  "« In this town, » ; format compteur en anglais (« 10 times giant »). Thèmes qui parlent aux ados "
                  "américains (money, phones, friends, holidays like Christmas…).\n\n") + prompt
    prompt += ("\nNOTE chaque sujet (champ score, 1 à 10) comme un producteur exigeant : 10 = il ferait des millions de vues "
               "(compris en 1 seconde, émotion forte, enjeu personnel, image spectaculaire, envie de commenter) ; "
               "5 = banal ; sois sévère, la majorité doit être sous 7.\n")
    st = load_stats()
    if st.get("top"):
        prompt += ("\nStatistiques de la chaîne. Vidéos qui ont LE MIEUX marché :\n" + "\n".join(f"- {t}" for t in st["top"])
                   + "\nVidéos qui ont le MOINS marché :\n" + "\n".join(f"- {t}" for t in st["flop"])
                   + "\nPropose davantage de sujets dans l'esprit des meilleures (thème, ton, type d'intrigue), "
                     "évite l'esprit des moins bonnes, sans jamais reprendre un sujet déjà traité.\n")
    log(f"{todo} sujet(s) à faire : demande de {args.count} nouveaux sujets à Claude")
    p = subprocess.run([claude_bin(), "-p", "--output-format", "json", "--json-schema", json.dumps(SCHEMA),
                        "--model", args.model, "--system-prompt-file", str(SCRIPTS / "prompt_system.md"),
                        "--tools", "", "--strict-mcp-config", "--setting-sources", "project",
                        "--no-session-persistence"],
                       input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    try:
        data = json.loads(p.stdout)
        if data.get("is_error"):
            raise ValueError(data.get("result"))
        topics = data["structured_output"]["topics"]
        # tournoi : on a demandé 3 fois plus d'idées, on ne garde que les mieux notées
        topics = sorted(topics, key=lambda x: -int(x.get("score") or 0))
        log("Tournoi : " + " | ".join(f"{x.get('score')}/10 {x.get('sujet', '')[:40]}" for x in topics[:6]) + " …")
        topics = topics[: args.count * 2]  # marge pour les rejets (copie, doublon, taille)
    except Exception as e:
        fail(f"génération des sujets impossible (code {p.returncode}) : {e} {p.stderr[-300:]}")

    seen = {norm(r["sujet"]) for r in rows}
    added = size_count = school_count = 0
    rico = CHANNEL in ("ville", "town")
    for t in topics:
        s, ty = " ".join(t.get("sujet", "").split()), t.get("type")
        if CHANNEL not in ("ville", "town") and re.search(r"\bexcept[ée]\b|\bsauf\b|\bhors\b", s, re.I):
            log(f"sujet rejeté (fait référence à la liste d'exclusion) : {s}")
            continue
        if rico and re.search(r"taille|grandi|plus grand|retreci|geant|minuscule|tiny|giant|shrink|grow", norm(s)):
            size_count += 1
            if size_count > 1:
                log(f"sujet rejeté (déjà un sujet sur la taille dans ce lot) : {s}")
                continue
        if rico and re.search(r"ecole|classe|prof|note|controle|bulletin|devoir|cantine|recre|eleve|school|teacher|grade", norm(s)):
            school_count += 1
            if school_count > max(1, args.count // 3):
                log(f"sujet rejeté (assez de sujets école dans ce lot) : {s}")
                continue
        twin = rico and (concept_copy(s) or too_close(s, COMPETITORS) or too_close(s, [r["sujet"] for r in rows[-40:]]))
        if twin:
            log(f"sujet rejeté (trop proche de « {twin} ») : {s}")
            continue
        if s and ty in TYPES and norm(s) not in seen:
            rows.append({"sujet": s, "type": ty, "statut": "à faire"})
            seen.add(norm(s))
            added += 1
            log(f"  + [{ty}] {s}")
            if added >= args.count:
                break
    save(rows)
    emit({"ok": True, "added": added, "todo": todo + added})


if __name__ == "__main__":
    main()
