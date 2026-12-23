"""Build the static web app's data from saved runs. No API calls: python app/build.py
Writes one JSON per site, index.json (the site list and test results) and portfolio.json
(portfolio totals, error patterns by site and price benchmarks across sites)."""
from __future__ import annotations

import csv
import json
import statistics as st
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ROLE = {"dev": "used while building"}
CATEGORY = {  # how a site manager would group the error types
    "cu_not_required": "Testing scope", "micro_not_due": "Testing scope", "dis_over": "Testing scope", "pv_commercial": "Testing scope",
    "missing_required": "Testing scope",
    "above_rate": "Pricing", "early_increase": "Pricing", "handling_over": "Pricing", "expedite_unrequested": "Pricing", "expedite_over": "Pricing",
    "duplicate": "Arithmetic and duplicates", "math_error": "Arithmetic and duplicates", "qty_over": "Arithmetic and duplicates",
    "site_error_retest": "Investigations",
}
CATS = ["Testing scope", "Pricing", "Arithmetic and duplicates", "Investigations"]
EVERY_LOT = ["T-APP", "T-ID", "T-ASY", "T-RS", "T-DIS", "F-DOC"]
TEST_CODES = ["T-APP", "T-ID", "T-ASY", "T-RS", "T-DIS", "T-CU", "T-MIC", "F-DOC", "S-PVX", "S-RET", "P-PKG"]


def sets() -> list[str]:
    have = [p.parent.name for p in (ROOT / "runs").glob("*/latest.json")]
    order = ["dev", "blind"] + sorted(s for s in have if s not in ("dev", "blind"))
    return [s for s in order if s in have]


def price(rc: dict, code: str):
    x = rc.get(code)
    return x["price"]["value"] if x and x.get("price") else None


def main() -> None:
    index, sites, bench, tests, labels = [], [], {}, {}, {}
    for s in sets():
        run = json.loads((ROOT / "runs" / s / "latest.json").read_text())
        rd = lambda n: list(csv.DictReader((ROOT / "data" / s / n).open()))
        key = json.loads((ROOT / "eval" / f"{s}_answer_key.json").read_text())
        meta_p = ROOT / "data" / s / "site.json"
        meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
        docs = sorted(x.name for x in (ROOT / "data" / s / "docs").glob("*.pdf"))
        role = ROLE.get(s, "unseen, run once")
        out = {k: run[k] for k in ["set", "run", "model", "prompt_versions", "seconds", "tokens", "cost_usd", "site", "rules", "results", "pack", "score", "totals"]}
        out.update({"role": role, "city": meta.get("city"), "requests": rd("expedite_requests.csv"), "deviations": rd("deviations.csv"), "changes": rd("change_controls.csv"),
                    "docs": docs, "key_summary": {**key["summary"], "types": len({i["type"] for q in key["quotes"].values() for i in q["issues"]})}})
        (ROOT / "app" / "data" / f"{s}.json").write_text(json.dumps(out))
        R, name = run["results"], run["site"]["name"]
        short = meta.get("short") or name.split()[0]
        index.append({"set": s, "role": role, "label": short + (" (built against)" if s == "dev" else ""), "site": name, "short": short,
                      "score": run["score"], "totals": run["totals"], "seconds": run["seconds"], "cost_usd": run["cost_usd"], "run": run["run"]})
        # ---- site scorecard ----
        by = {}
        for r in R:
            for f in r["findings"]:
                labels[f["type"]] = f["label"]
                b = by.setdefault(f["type"], {"n": 0, "s": 0.0})
                b["n"] += 1
                b["s"] = round(b["s"] + f["saving"], 2)
        cats = {c: {"n": 0, "s": 0.0} for c in CATS}
        for t, b in by.items():
            c = cats.setdefault(CATEGORY.get(t, "Other"), {"n": 0, "s": 0.0})
            c["n"] += b["n"]
            c["s"] = round(c["s"] + b["s"], 2)
        T = run["totals"]
        clean = sum(1 for r in R if not r["findings"] and not r["questions"])
        nlines = sum(len(r["lines"]) for r in R)
        top = max(cats.items(), key=lambda kv: (kv[1]["s"], kv[1]["n"]))[0] if T["findings"] else None
        prods = sorted({r["product_code"] for r in R})
        sites.append({"set": s, "role": role, "site": name, "short": short, "city": meta.get("city"), "products": prods,
                      "product_names": {c: run["rules"]["products"].get(c, {}).get("product_name", c) for c in prods},
                      "quotes": T["quotes"], "quoted": T["quoted"], "challenge": T["challenge"], "findings": T["findings"], "questions": T["questions"],
                      "lines": nlines, "clean": clean, "by_type": by, "by_cat": cats, "top_cat": top,
                      "score": {k: run["score"][k] for k in ["issues", "caught", "exact_dollars", "decoys", "questions", "questions_found", "gate"]}
                      | {"decoys_flagged": len(run["score"]["decoys_flagged"]), "false_positives": len(run["score"]["false_positives"]),
                         "extra_questions": len(run["score"]["extra_questions"])}})
        # ---- benchmarks, from the prices the checker read off each site's Schedule A ----
        rc, rules = run["rules"]["rate_card"], run["rules"]
        units = {r["product_code"]: int(float(r["batch_size_units"])) for r in rd("batch_plan.csv")}
        inc = {pc["code"]: (pc["price"]["value"], pc["effective"]) for pc in rules.get("price_changes") or [] if pc.get("price")}
        tests[s] = {c: price(rc, c) for c in TEST_CODES}
        for code in prods:
            conv, u = price(rc, f"M-{code}"), units.get(code)
            if not conv or not u:
                continue
            kb = next((ln["qty"] for r in R if r["product_code"] == code for ln in r["lines"] if ln["code"] == "P-PKG"), u / 100_000)
            p = rules["products"].get(code, {})
            routine = sum(price(rc, c) or 0 for c in EVERY_LOT) + ((price(rc, "T-CU") or 0) if p.get("cu_every_lot") else 0) + (price(rc, "T-MIC") or 0) / 10
            pkg = (price(rc, "P-PKG") or 0) * kb
            conv_new = inc.get(f"M-{code}", (None, None))
            bench.setdefault(code, {"name": p.get("product_name", code), "sites": []})["sites"].append({
                "set": s, "short": short, "conv": conv, "conv_new": conv_new[0], "conv_new_from": conv_new[1], "units": u,
                "conv_per_k": round(conv / u * 1000, 2), "pkg_per_lot": round(pkg, 2), "testing_per_lot": round(routine, 2),
                "total_per_k": round((conv + pkg + routine) / u * 1000, 2)})
    # medians and spread per product
    for b in bench.values():
        v = [x["total_per_k"] for x in b["sites"]]
        b["median"] = round(st.median(v), 2)
        b["low"], b["high"] = min(v), max(v)
        b["spread_pct"] = round(100 * (b["high"] - b["low"]) / b["low"], 1)
        for x in b["sites"]:
            x["vs_median_pct"] = round(100 * (x["total_per_k"] - b["median"]) / b["median"], 1)
        b["sites"].sort(key=lambda x: x["total_per_k"])
    med = {c: st.median([t[c] for t in tests.values() if t.get(c)]) for c in TEST_CODES}
    tindex = []
    for s, t in tests.items():
        r = [t[c] / med[c] for c in TEST_CODES if t.get(c) and med.get(c)]
        tindex.append({"set": s, "short": next(x["short"] for x in sites if x["set"] == s), "index": round(100 * st.mean(r), 1), "prices": t})
    tindex.sort(key=lambda x: x["index"])
    agg = lambda k: round(sum(x[k] for x in sites), 2)
    unseen = [x for x in sites if x["set"] != "dev"]
    sc = lambda k, xs: sum(x["score"][k] for x in xs)
    portfolio = {
        "totals": {"sites": len(sites), "quotes": agg("quotes"), "quoted": agg("quoted"), "challenge": agg("challenge"), "findings": agg("findings"),
                   "questions": agg("questions"), "lines": agg("lines"), "clean": agg("clean"),
                   "products": len(bench), "multi_site_products": sum(1 for b in bench.values() if len(b["sites"]) > 1)},
        "test": {"unseen_sites": len(unseen), **{k: sc(k, unseen) for k in ["issues", "caught", "exact_dollars", "decoys", "decoys_flagged", "false_positives",
                                                                           "questions", "questions_found", "extra_questions"]},
                 "gates_passed": sum(1 for x in unseen if x["score"]["gate"] == "PASS"), "cost_usd": round(sum(i["cost_usd"] for i in index), 2),
                 "seconds": round(sum(i["seconds"] for i in index))},
        "sites": sites, "labels": labels, "categories": CATS, "category_of": CATEGORY,
        "bench": bench, "test_prices": {"codes": TEST_CODES, "median": med, "sites": tindex,
                                        "names": {c: (json.loads((ROOT / "runs" / "dev" / "latest.json").read_text())["rules"]["rate_card"].get(c) or {}).get("name", c) for c in TEST_CODES}},
    }
    (ROOT / "app" / "data" / "index.json").write_text(json.dumps(index, indent=1))
    (ROOT / "app" / "data" / "portfolio.json").write_text(json.dumps(portfolio))
    print("built", len(index), "sites;", portfolio["totals"], portfolio["test"])


if __name__ == "__main__":
    main()
