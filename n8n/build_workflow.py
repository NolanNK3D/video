"""Génère n8n/workflow.json avec les chemins absolus de CE projet.

  python n8n\\build_workflow.py [--hour 10]

Workflow : déclencheur manuel + planifié (1 vidéo/jour) → choix du sujet → script Claude → voix +
sous-titres → rendu Remotion → mixage musique → upload YouTube → copie TikTok → CSV "fait".
Chaque étape a une sortie d'erreur reliée à "Marquer en erreur" (CSV "erreur") puis "Échec".
"""
from __future__ import annotations

import argparse
import json
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / ".venv" / "Scripts" / "python.exe"
PIPE = ROOT / "scripts" / "pipeline.py"
RUN_DIR = "{{ JSON.parse($('Choisir le sujet').item.json.stdout).run_dir }}"

STEPS = [
    ("Script Claude", "script"),
    ("Voix + sous-titres", "voice"),
    ("Rendu Remotion", "render"),
    ("Mixage musique", "mix"),
    ("Upload YouTube", "upload"),
    ("Copie TikTok", "tiktok"),
    ("Sujet fait", "done"),
]


def cmd(args: str) -> str:
    return f'="{PY}" "{PIPE}" {args}'


def node(name, ntype, version, pos, params=None, **extra):
    return {"id": str(uuid.uuid5(uuid.NAMESPACE_URL, "video-factory/" + name)), "name": name, "type": ntype,
            "typeVersion": version, "position": pos, "parameters": params or {}, **extra}


def build(hour: int) -> dict:
    nodes = [
        node("Déclenchement manuel", "n8n-nodes-base.manualTrigger", 1, [0, 0]),
        node("Chaque jour", "n8n-nodes-base.scheduleTrigger", 1.2, [0, 220],
             {"rule": {"interval": [{"field": "days", "daysInterval": 1, "triggerAtHour": hour}]}}),
        node("Choisir le sujet", "n8n-nodes-base.executeCommand", 1, [240, 100], {"command": cmd("pick")}),
        node("Sujet trouvé ?", "n8n-nodes-base.if", 2.2, [480, 100], {
            "conditions": {
                "options": {"caseSensitive": True, "leftValue": "", "typeValidation": "loose", "version": 2},
                "conditions": [{
                    "id": str(uuid.uuid5(uuid.NAMESPACE_URL, "vf-cond-found")),
                    "leftValue": "={{ JSON.parse($json.stdout).found }}",
                    "rightValue": "",
                    "operator": {"type": "boolean", "operation": "true", "singleValue": True},
                }],
                "combinator": "and",
            },
            "options": {},
        }),
        node("Aucun sujet à faire", "n8n-nodes-base.noOp", 1, [720, 320]),
        node("Marquer en erreur", "n8n-nodes-base.executeCommand", 1, [1500, 420],
             {"command": cmd(f'fail --run "{RUN_DIR}" --step "{{{{ $prevNode.name }}}}"')}),
        node("Échec", "n8n-nodes-base.stopAndError", 1, [1740, 420],
             {"errorMessage": "=Échec du pipeline, détails : " + RUN_DIR + "\\pipeline.log"}),
    ]
    connections = {
        "Déclenchement manuel": {"main": [[{"node": "Choisir le sujet", "type": "main", "index": 0}]]},
        "Chaque jour": {"main": [[{"node": "Choisir le sujet", "type": "main", "index": 0}]]},
        "Choisir le sujet": {"main": [[{"node": "Sujet trouvé ?", "type": "main", "index": 0}]]},
        "Sujet trouvé ?": {"main": [[{"node": STEPS[0][0], "type": "main", "index": 0}],
                                    [{"node": "Aucun sujet à faire", "type": "main", "index": 0}]]},
        "Marquer en erreur": {"main": [[{"node": "Échec", "type": "main", "index": 0}]]},
    }
    for i, (name, step) in enumerate(STEPS):
        nodes.append(node(name, "n8n-nodes-base.executeCommand", 1, [720 + i * 240, 100],
                          {"command": cmd(f'{step} --run "{RUN_DIR}"')}, onError="continueErrorOutput"))
        nxt = [{"node": STEPS[i + 1][0], "type": "main", "index": 0}] if i + 1 < len(STEPS) else []
        connections[name] = {"main": [nxt, [{"node": "Marquer en erreur", "type": "main", "index": 0}]]}
    return {
        "id": "vfDailyShorts001",
        "name": "Video Factory - Shorts quotidiens",
        "active": False,
        "nodes": nodes,
        "connections": connections,
        "settings": {"executionOrder": "v1", "timezone": "Europe/Paris", "saveManualExecutions": True},
        "pinData": {},
        "tags": [],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hour", type=int, default=10, help="heure du déclenchement quotidien (0-23)")
    args = ap.parse_args()
    out = Path(__file__).with_name("workflow.json")
    out.write_text(json.dumps(build(args.hour), ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{out} écrit (déclenchement quotidien à {args.hour}h)")


if __name__ == "__main__":
    main()
