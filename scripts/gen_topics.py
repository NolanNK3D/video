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

Chaque sujet commence par « Dans cette ville, » et énonce UNE règle absurde, visuelle et drôle, comprise en une seconde,
qui crée des situations et un retournement possible. Exemples de forme (ne les reprends pas) :
« Dans cette ville, ta taille dépend de ta note », « Dans cette ville, chaque mensonge te fait vieillir d'un an ».

Règles :
- Visible à l'écran (taille, âge, couleur, chiffre au-dessus de la tête, objet qui apparaît, argent, vitesse…).
- Lié à la vie d'un jeune : école, famille, amis, sport, argent de poche, téléphone, anniversaire, cantine…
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
