"""Lot de nuit : N vidéos d'affilée (GitHub Actions ou à la main).

  python nightly.py [--count 3]

1. complète sujets.csv si besoin (gen_topics.py) ;
2. lance `pipeline.py all` N fois ; une vidéo ratée n'empêche pas les suivantes ;
3. écrit output/nightly_summary.md (résumé lisible dans l'onglet Actions de GitHub).
Code de sortie 1 si aucune vidéo n'a été publiée.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

from common import CHANNEL, OUTPUT, ROOT, SCRIPTS, log


def run(cmd: list[str], timeout: int) -> dict:
    try:
        p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"délai dépassé ({timeout} s)"}
    if p.stderr.strip():
        log(p.stderr.rstrip()[-6000:])
    lines = [ln for ln in p.stdout.splitlines() if ln.strip().startswith("{")]
    try:
        return json.loads(lines[-1])
    except Exception:
        return {"ok": False, "error": (p.stdout + p.stderr)[-500:] or f"code {p.returncode}"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--count", type=int, default=int(os.environ.get("VF_VIDEOS_PER_NIGHT", "2")))
    args = ap.parse_args()
    py = sys.executable
    today = time.strftime("%Y-%m-%d", time.gmtime())
    marker = ROOT / (f"last_batch_{CHANNEL}.txt" if CHANNEL else "last_batch.txt")
    if os.environ.get("VF_SKIP_IF_DONE_TODAY") and marker.exists() and marker.read_text().strip() == today:
        print(f"Lot du {today} déjà fait : rien à faire.")
        return

    stats = run([py, str(SCRIPTS / "analytics.py")], 180)  # ce qui marche sur la chaîne (facultatif)
    log(f"Stats : {stats}")
    topics = run([py, str(SCRIPTS / "gen_topics.py"), "--min", str(args.count * 2)], 400)
    log(f"Sujets : {topics}")

    lines = [f"## Lot de nuit {CHANNEL or 'minute-mystere'} : {args.count} vidéo(s)", ""]
    published = 0
    for i in range(1, args.count + 1):
        log(f"\n########## Vidéo {i}/{args.count} ##########")
        t0 = time.time()
        os.environ["VF_SLOT"] = str(i - 1)  # créneau de mise en ligne (8h, 12h, 18h…)
        res = run([py, str(SCRIPTS / "pipeline.py"), "all"], 5400)
        dt = round((time.time() - t0) / 60, 1)
        if res.get("ok") and res.get("found") is False:
            lines.append(f"- {i}. aucun sujet « à faire »")
            break
        if res.get("ok") and res.get("youtube"):
            published += 1
            lines.append(f"- ✅ {i}. **{res.get('sujet')}** : {res['youtube']} ({dt} min)")
        else:
            lines.append(f"- ❌ {i}. {res.get('sujet', '?')} : échec à l'étape `{res.get('step', '?')}` : "
                         f"{str(res.get('error'))[:300]} ({dt} min)")
    lines += ["", f"**{published}/{args.count} publiée(s)**."]
    if published:
        marker.write_text(today + "\n")
    OUTPUT.mkdir(parents=True, exist_ok=True)
    summary = "\n".join(lines) + "\n"
    (OUTPUT / "nightly_summary.md").write_text(summary, encoding="utf-8")
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as f:
            f.write(summary)
    print(summary)
    sys.exit(0 if published else 1)


if __name__ == "__main__":
    main()
