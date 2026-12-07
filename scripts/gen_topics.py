"""Ajoute des sujets "à faire" dans sujets.csv quand il en reste trop peu (Claude Code headless).

  python gen_topics.py [--min 6] [--count 12]

Si sujets.csv contient moins de --min sujets "à faire", demande --count nouveaux sujets à Claude,
variés (thèmes et types différents), en évitant tous les sujets déjà présents.
stdout : {"ok": true, "added": N, "todo": M}
"""
from __future__ import annotations

import argparse
import json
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
                    "type": {"type": "string", "enum": ["ville"] if CHANNEL == "ville" else ["explication", "histoire"]},
                },
                "required": ["sujet", "type"],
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
- Pas de sujets politiques, médicaux (conseils de santé), financiers (conseils d'investissement) ni choquants.
- N'en reprends AUCUN de cette liste (déjà traités ou prévus) :
{existing}
"""


PROMPT_VILLE = """Propose {count} règles de ville absurdes pour des YouTube Shorts « Dans cette ville » en français.

Chaque sujet commence par « Dans cette ville, » et énonce UNE règle absurde, FUN et surprenante, comprise en une seconde,
qui donne envie de savoir ce qui va se passer. Il faut que ça fasse rire ou rêver, pas une règle « scolaire » ou banale.
Exemples du NIVEAU attendu (ne les reprends pas) :
« Dans cette ville, chaque fois que tu éternues, tu te téléportes »,
« Dans cette ville, les chiens sont les patrons et les humains les animaux de compagnie »,
« Dans cette ville, tout ce que tu dessines devient réel pendant une heure »,
« Dans cette ville, quand tu danses, la gravité disparaît ».

Règles :
- INTERDIT : notes, école, devoirs, taille qui dépend d'un chiffre, règles trop proches de ça.
- Thèmes qui marchent le MIEUX (au moins la moitié des sujets) : la VIE MODERNE qui devient réelle sur le corps ou la vie
  des gens : téléphone, scroll, textos, notifications, likes, abonnés, aura, temps d'écran, argent, prénom, selfies,
  messages vocaux, batterie… (ex. « plus tu scrolles, plus tes jambes s'allongent »). L'effet se voit sur les gens ou
  en étiquette au-dessus des têtes (« 9 000 abonnés », « aura -500 », « 12 € »).
- Environ un sujet sur trois avec le twist « …sauf moi » (Rico est l'exception) ou « …et c'est moi » (ça tombe sur lui).
- Autres thèmes : super-pouvoirs absurdes, gravité, âge, taille, danse, rire, chance, vitesse, popularité,
  fêtes, sport délirant, rôles inversés (enfants qui dirigent, grands-parents champions…), concours, anniversaires.
- La vidéo ne montre QUE des personnages humains en blocs dans 6 décors (rue, parc, salle de classe, maison, magasin, stade),
  avec des étiquettes au-dessus des têtes. L'effet de la règle doit donc se voir SUR LES GENS : ils rétrécissent, deviennent
  géants, sautent très haut, dansent sans pouvoir s'arrêter, rient, pleurent, tombent, courent, changent d'âge, de niveau,
  de score, de super-pouvoir (affiché en étiquette)…
- INTERDIT : animaux, monstres, nourriture vivante, véhicules, objets magiques visibles, météo : on ne peut pas les dessiner.
- Tout public, pas de violence, pas de marques ni de noms de jeux vidéo.
- type = "ville" pour tous.
- Varie fortement les idées. N'en reprends AUCUNE de cette liste :
{existing}
"""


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
    prompt = (PROMPT_VILLE if CHANNEL == "ville" else PROMPT).format(count=args.count, existing=existing)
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
                       input=prompt, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=300)
    try:
        data = json.loads(p.stdout)
        if data.get("is_error"):
            raise ValueError(data.get("result"))
        topics = data["structured_output"]["topics"]
    except Exception as e:
        fail(f"génération des sujets impossible (code {p.returncode}) : {e} {p.stderr[-300:]}")

    seen = {norm(r["sujet"]) for r in rows}
    added = 0
    for t in topics:
        s, ty = " ".join(t.get("sujet", "").split()), t.get("type")
        if s and ty in TYPES and norm(s) not in seen:
            rows.append({"sujet": s, "type": ty, "statut": "à faire"})
            seen.add(norm(s))
            added += 1
            log(f"  + [{ty}] {s}")
    save(rows)
    emit({"ok": True, "added": added, "todo": todo + added})


if __name__ == "__main__":
    main()
