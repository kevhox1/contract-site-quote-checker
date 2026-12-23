"""Build the static web app's data from saved runs. No API calls: python app/build.py"""
from __future__ import annotations

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SETS = [("dev", "used while building", "sample A"), ("blind", "unseen, run once", "sample B (unseen)")]


def main() -> None:
    index = []
    for s, name, desc in SETS:
        p = ROOT / "runs" / s / "latest.json"
        if not p.exists():
            continue
        run = json.loads(p.read_text())
        rd = lambda n: list(csv.DictReader((ROOT / "data" / s / n).open()))
        key = json.loads((ROOT / "eval" / f"{s}_answer_key.json").read_text())
        docs = sorted(x.name for x in (ROOT / "data" / s / "docs").glob("*.pdf"))
        out = {k: run[k] for k in ["set", "run", "model", "prompt_versions", "seconds", "tokens", "cost_usd", "site", "rules", "results", "pack", "score", "totals"]}
        out.update({"role": name, "requests": rd("expedite_requests.csv"), "deviations": rd("deviations.csv"), "changes": rd("change_controls.csv"),
                    "docs": docs, "key_summary": {**key["summary"], "types": len({i["type"] for q in key["quotes"].values() for i in q["issues"]})}})
        (ROOT / "app" / "data" / f"{s}.json").write_text(json.dumps(out))
        short = run["site"]["name"].split()[0]
        index.append({"set": s, "role": name, "label": f"{desc[0].upper() + desc[1:]}: {short}", "site": run["site"]["name"], "score": run["score"], "totals": run["totals"],
                      "seconds": run["seconds"], "cost_usd": run["cost_usd"], "run": run["run"]})
    (ROOT / "app" / "data" / "index.json").write_text(json.dumps(index, indent=1))
    print("built", [i["set"] for i in index])


if __name__ == "__main__":
    main()
