"""Run the quote checker on one data room: python -m agent.run --set dev"""
from __future__ import annotations

import argparse
import csv
import json
import time
from datetime import datetime
from pathlib import Path

from .check import check_all
from .common import MODEL, ROOT, client, money
from .negotiate import PROMPT_VERSION as NEG_V, negotiate
from .read_quotes import PROMPT_VERSION as Q_V, read_all
from .read_rules import PROMPT_VERSION as R_V, read_rules
from .score import score

PRICE = {"in": 4.0, "out": 20.0}  # $ per million tokens, claude-opus-5-5


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="dev")
    ap.add_argument("--label", default="")
    ap.add_argument("--pack-only", action="store_true", help="reuse rules, quotes and checks from latest.json; redo only the drafts")
    a = ap.parse_args()
    if a.pack_only:
        p = ROOT / "runs" / a.set / "latest.json"
        run = json.loads(p.read_text())
        pack, nu = negotiate(client(), run["results"], run["rules"], run["site"])
        run["pack"], run["prompt_versions"]["negotiate"] = pack, NEG_V
        p.write_text(json.dumps(run, indent=2))
        print("pack redone:", pack["rejected"], "attempts", pack["attempts"], "tokens", nu["in"], nu["out"])
        return
    data = ROOT / "data" / a.set
    t0 = time.time()
    cl = client()
    rules, ru = read_rules(cl, data / "docs")
    quotes, qu = read_all(cl, data / "quotes")
    rd = lambda n: list(csv.DictReader((data / n).open()))
    plan = {r["lot"]: r for r in rd("batch_plan.csv")}
    results = check_all(quotes, rules, plan, rd("release_history.csv"), rd("change_controls.csv"), rd("deviations.csv"), rd("expedite_requests.csv"))
    q0 = next(q for q in quotes if q["header_verified"])
    site = {"name": q0["site_name"], "am": q0["prepared_by"], "am_title": q0["prepared_by_title"]}
    pack, nu = negotiate(cl, results, rules, site)
    secs = round(time.time() - t0, 1)
    tin = ru["usage"]["in"] + sum(u["in"] for u in qu) + nu["in"]
    tout = ru["usage"]["out"] + sum(u["out"] for u in qu) + nu["out"]
    key_path = ROOT / "eval" / f"{a.set}_answer_key.json"
    sc = score(results, json.loads(key_path.read_text())) if key_path.exists() else None
    out = {"set": a.set, "run": datetime.now().isoformat(timespec="seconds"), "label": a.label, "model": MODEL,
           "prompt_versions": {"rules": R_V, "quotes": Q_V, "negotiate": NEG_V}, "seconds": secs,
           "tokens": {"in": tin, "out": tout}, "cost_usd": money(tin / 1e6 * PRICE["in"] + tout / 1e6 * PRICE["out"]),
           "site": site, "rules": rules, "results": results, "pack": pack, "score": sc,
           "totals": {"quotes": len(results), "quoted": money(sum(r["total"] for r in results)),
                      "challenge": money(sum(r["saving"] for r in results)),
                      "findings": sum(len(r["findings"]) for r in results), "questions": sum(len(r["questions"]) for r in results)}}
    d = ROOT / "runs" / a.set
    d.mkdir(parents=True, exist_ok=True)
    (d / "latest.json").write_text(json.dumps(out, indent=2))
    (d / f"{datetime.now():%Y%m%d-%H%M%S}.json").write_text(json.dumps(out, indent=2))
    print(f"{a.set}: {secs}s, ${out['cost_usd']}, findings {out['totals']['findings']}, questions {out['totals']['questions']}, "
          f"challenge ${out['totals']['challenge']:,.2f} of ${out['totals']['quoted']:,.2f}")
    if sc:
        print(f"score: caught {sc['caught']}/{sc['issues']} (exact $ {sc['exact_dollars']}), decoys flagged {len(sc['decoys_flagged'])}/{sc['decoys']}, "
              f"false positives {len(sc['false_positives'])}, questions {sc['questions_found']}/{sc['questions']}, gate {sc['gate']}")
        for m in sc["missed"]:
            print("  MISSED", m)
        for m in sc["false_positives"]:
            print("  EXTRA", m)
        for m in sc["decoys_flagged"]:
            print("  DECOY", m)
        for m in sc["questions_missed"]:
            print("  QMISS", m)
        for m in sc["extra_questions"]:
            print("  QEXTRA", m)
    print("rules dropped:", rules["dropped"])
    print("quote lines unverified:", sum(1 for r in results for v in r["lines"] if not v["verified"]), "| problems:", [p for r in results for p in r["problems"]])
    print("negotiation rejected:", pack["rejected"], "attempts", pack["attempts"])


if __name__ == "__main__":
    main()
