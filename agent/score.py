"""Step 5: compare the run to the answer key. The key is never shown to the model.
A planted issue counts only if the same quote, line, type and exact dollars are found. A decoy counts as flagged
if the tool challenges it or raises a question on it. Extra findings and extra questions both count against the gate."""
from __future__ import annotations

DECOY_CODE = {"cu_required": "T-CU", "micro_due": "T-MIC", "micro_due_change": "T-MIC", "expedite_requested": "F-EXP", "increase_applied": "M-",
              "retest_halden": "S-RET", "pv_validation": "S-PVX"}
Q_KIND = {"sop_line": "not_on_rate_card", "kf_line": "not_in_protocol", "price_term": "price_term"}


def score(results: list[dict], key: dict) -> dict:
    by = {r["quote_no"]: r for r in results}
    caught, exact, missed, extra, decoys_flagged, qs_found, qs_missed, q_extra = [], 0, [], [], [], [], [], []
    matched, qmatched = set(), set()
    for qno, k in key["quotes"].items():
        r = by.get(qno, {"findings": [], "questions": [], "lines": []})
        for i in k["issues"]:
            hit = next((f for f in r["findings"] if f["type"] == i["type"] and f["line"] == i["line"] and f["id"] not in matched), None)
            if hit:
                matched.add(hit["id"])
                caught.append({"quote": qno, **i, "found": hit["saving"]})
                exact += abs(hit["saving"] - i["saving"]) < 0.005
            else:
                missed.append({"quote": qno, **i})
        for dname in k["decoys"]:
            code = DECOY_CODE[dname]
            lines = {v["line"] for v in r["lines"] if v["code"].startswith(code)}
            if any(f["line"] in lines for f in r["findings"]) or any(x["line"] in lines for x in r["questions"]):
                decoys_flagged.append({"quote": qno, "decoy": dname})
        for qn in k["questions"]:
            hit = next((x for x in r["questions"] if x["kind"] == Q_KIND[qn] and x["id"] not in qmatched), None)
            if hit:
                qmatched.add(hit["id"])
                qs_found.append({"quote": qno, "question": qn, "line": hit["line"]})
            else:
                qs_missed.append({"quote": qno, "question": qn})
    for r in results:
        for f in r["findings"]:
            if f["id"] not in matched:
                extra.append({"quote": r["quote_no"], "id": f["id"], "type": f["type"], "line": f["line"], "saving": f["saving"]})
        for x in r["questions"]:
            if x["id"] not in qmatched:
                q_extra.append({"quote": r["quote_no"], "id": x["id"], "kind": x["kind"], "line": x["line"]})
    n = sum(len(k["issues"]) for k in key["quotes"].values())
    gate = len(caught) == n and exact == n and not decoys_flagged and not extra and not qs_missed and not q_extra
    return {"issues": n, "caught": len(caught), "exact_dollars": exact, "missed": missed, "false_positives": extra,
            "decoys": sum(len(k["decoys"]) for k in key["quotes"].values()), "decoys_flagged": decoys_flagged,
            "questions": sum(len(k["questions"]) for k in key["quotes"].values()), "questions_found": len(qs_found),
            "questions_missed": qs_missed, "extra_questions": q_extra,
            "key_savings": key["summary"]["savings"], "found_savings_on_caught": round(sum(c["found"] for c in caught), 2),
            "gate": "PASS" if gate else "FAIL"}
