"""Step 3: code applies the verified rules to each quote line, using the batch plan, release history,
change controls, deviations and the expedite log. No model call here: every verdict and every dollar
is computed and traceable."""
from __future__ import annotations

import re
from datetime import date, timedelta

from .common import money

LABEL = {
    "cu_not_required": "HPLC content uniformity not required (weight variation covers this lot)",
    "micro_not_due": "Microbial test not due under the skip-lot program",
    "dis_over": "Extra dissolution stages quoted up front",
    "pv_commercial": "Process validation support on a commercial lot",
    "above_rate": "Price above Schedule A",
    "early_increase": "Price increase applied before its effective date",
    "handling_over": "Materials handling fee above 5%",
    "site_error_retest": "Retest charged for an investigation the site caused",
    "duplicate": "Duplicate line",
    "qty_over": "Per-lot item charged more than once",
    "math_error": "Line amount does not equal quantity × price",
    "expedite_unrequested": "Expedite fee with no written request",
    "expedite_over": "Expedite fee above 25% of release testing",
}
QUESTION_LABEL = {
    "not_on_rate_card": "Line not in Schedule A or the protocol",
    "not_in_protocol": "Test the protocol does not list",
    "price_term": "Lot starts after the price term ends",
    "deviation_unknown": "Retest with no matching deviation",
    "unreadable": "Line could not be matched to the printed quote",
    "rule_missing": "Rule could not be verified",
    "missing_required": "Required test missing from the quote",
}


def party_in(party: str, phrases: list[str]) -> bool:
    """Deviation log party vs the clause's wording, e.g. "Site" vs "Site error", "Halden-supplied material" vs "a Halden-supplied material"."""
    p = party.lower().strip()
    for x in phrases:
        x = re.sub(r"^(a|an|the) ", "", x.lower().strip())
        if p == x or x.startswith(p + " ") or p.startswith(x + " ") or p.endswith(" " + x) or x.endswith(" " + p):
            return True
    return False


def d(s: str) -> date:
    return date.fromisoformat(s)


def price_on(rules: dict, code: str, when: date) -> tuple[float | None, dict | None, dict | None]:
    """Schedule A price in effect on a date, plus the cite, plus any later change (for early-increase checks)."""
    base = rules["rate_card"].get(code)
    if not base:
        return None, None, None
    price, cite, later = base["price"]["value"], base["price"], None
    for ch in sorted(rules["price_changes"], key=lambda c: c["effective"]):
        if ch["code"] != code:
            continue
        if d(ch["effective"]) <= when:
            price, cite = ch["price"]["value"], ch["cite"]
        elif later is None:
            later = ch
    return money(price), cite, later


def lot_facts(plan: dict, history: list[dict], changes: list[dict], rules: dict) -> dict:
    """Per lot: commercial lots since the last micro test and since the last approved process change.
    Released lots use the recorded micro result; planned lots assume each test is run when the protocol says it is due."""
    by_prod: dict[str, list[dict]] = {}
    for h in history:
        by_prod.setdefault(h["product_code"], []).append(h)
    out = {}
    for prod, lots in by_prod.items():
        pr = rules["products"].get(prod) or {}
        n_mic = pr.get("micro_every_nth")
        reset = bool(pr.get("micro_after_change"))
        lots.sort(key=lambda x: (x["start_date"], x["lot"]))
        cc = {c["first_affected_lot"]: c for c in changes if c["product_code"] == prod}
        since_m, last_m, since_c, last_cc, pending = 0, None, None, None, False
        for h in lots:
            p = plan.get(h["lot"])
            btype = p["batch_type"] if p else h["batch_type"]
            if h["lot"] in cc:
                since_c, last_cc, pending = 0, cc[h["lot"]], True
            # the first commercial lot on or after a change's first affected lot (validation lots come first for a PV change)
            first = btype == "commercial" and pending
            if btype == "commercial":
                pending = False
            f = {"batch_type": btype, "first_after_change": first, "change_validation": last_cc and last_cc.get("validation")}
            if btype == "commercial":
                since_m += 1
                if since_c is not None:
                    since_c += 1
                f.update({"since_micro": since_m, "last_micro_lot": last_m, "since_change": since_c,
                          "change": last_cc and last_cc["change_id"], "change_lot": last_cc and last_cc["first_affected_lot"]})
                if h.get("micro_tested") in ("Y", "N"):
                    tested = h["micro_tested"] == "Y"
                else:
                    tested = bool(n_mic and since_m >= n_mic["value"]) or (reset and f["first_after_change"])
                if tested:
                    since_m, last_m = 0, h["lot"]
            else:
                f.update({"since_micro": 0, "last_micro_lot": None, "since_change": None,
                          "change": last_cc and last_cc["change_id"], "change_lot": last_cc and last_cc["first_affected_lot"]})
                since_m, last_m = 0, h["lot"]
            out[h["lot"]] = f
    return out


def _observed(y: int) -> set[date]:
    out = set()
    for m, dd in ((1, 1), (7, 4), (12, 25)):
        h = date(y, m, dd)
        out |= {h, h - timedelta(days=1) if h.weekday() == 5 else h + timedelta(days=1) if h.weekday() == 6 else h}
    return out


HOLIDAYS = set().union(*(_observed(y) for y in range(2023, 2031)))


def is_bday(x: date) -> bool:
    return x.weekday() < 5 and x not in HOLIDAYS


def business_day(x: date) -> date:
    """A deadline that lands on a weekend or holiday moves to the business day before it."""
    while not is_bday(x):
        x -= timedelta(days=1)
    return x


def bdays_before(x: date, n: int) -> date:
    while n:
        x -= timedelta(days=1)
        n -= is_bday(x)
    return x


def check_quote(q: dict, rules: dict, plan: dict, facts: dict, devs: dict, requests: list[dict]) -> dict:
    p = plan.get(q["lot"])
    pr = rules["products"].get(q["product_code"])
    res = {k: q[k] for k in ["quote_no", "file", "lot", "product_code", "planned_start", "quote_date", "halden_po", "total", "revision"]}
    res["revision"] = re.sub(r"(?i)^rev(ision)?\.?\s*", "", str(res.get("revision") or "0")) or "0"
    res.update({"lines": [], "findings": [], "questions": [], "plan": p, "facts": facts.get(q["lot"]), "problems": []})
    if rules.get("review_days"):
        res["respond_by"] = business_day(d(q["quote_date"]) + timedelta(days=int(rules["review_days"]["value"]))).isoformat()
    if not p or not pr or not res["facts"]:
        res["problems"].append("lot not in the batch plan" if not p else "no rules for this product" if not pr else "lot not in the release history")
        res["saving"] = 0.0
        return res
    when = d(p["planned_start"])
    fx = res["facts"]
    val = p["batch_type"] == "process validation"
    seen: dict[str, int] = {}
    challenged: set[int] = set()

    def find(kind, v, saving, why, cites):
        res["findings"].append({"id": "", "type": kind, "label": LABEL[kind], "line": v["line"], "code": v["code"],
                                "saving": money(saving), "why": why, "cites": [c for c in cites if c]})
        v["status"] = "challenge"
        challenged.add(v["line"])

    def ask(kind, v, text, cites=(), amount=None):
        res["questions"].append({"line": v["line"] if v else None, "kind": kind, "label": QUESTION_LABEL[kind], "text": text,
                                 "amount": amount, "cites": [c for c in cites if c]})
        if v:
            v["status"] = "question"

    # term: a lot that starts after the price term
    if rules.get("price_fixed_through") and when > d(rules["price_fixed_through"]):
        ask("price_term", None, f"Lot {q['lot']} starts {when:%B %-d, %Y}, after prices are fixed (through {d(rules['price_fixed_through']):%B %-d, %Y}). "
            f"The quote uses current Schedule A prices and there is no signed amendment for the new term. Confirm the price that will apply before approving.",
            [rules["price_term"]])
    lines = []
    for ln in q["lines"]:
        v = {"line": ln["line"], "section": ln["section"], "code": ln["code"].strip(), "description": ln["description"], "qty": ln["qty"],
             "unit_price": ln["unit_price"], "amount": ln["amount"], "verified": ln["verified"], "status": "ok", "notes": []}
        res["lines"].append(v)
        lines.append(v)
    mat = next((v for v in lines if v["code"] == "MAT"), None)
    for v in lines:
        code, qty, unit, amt = v["code"], v["qty"], v["unit_price"], v["amount"]
        if not v["verified"]:
            ask("unreadable", v, f"Line {v['line']} could not be matched to the printed quote. Check it by hand.")
            continue
        if code == "F-EXP":
            continue
        if code == "MAT":
            v["notes"].append("pass-through at supplier cost; check against the supplier invoices when the invoice arrives")
            continue
        if code == "MAT-H":
            pct = rules.get("handling_pct")
            if not pct or not mat:
                ask("rule_missing", v, f"Line {v['line']}: the handling rule or the materials line could not be verified, so the fee was not checked.")
                continue
            exp = money(mat["amount"] * pct["value"] / 100)
            if amt > exp + 0.005:
                find("handling_over", v, amt - exp, f"Handling is {pct['value']:g}% of materials: {pct['value']:g}% × ${mat['amount']:,.2f} = ${exp:,.2f}. The quote charges ${amt:,.2f}, which is {100 * amt / mat['amount']:.1f}% of materials.",
                     [rules["materials_rule"]])
            else:
                v["notes"].append(f"{pct['value']:g}% of materials (${exp:,.2f})")
            continue
        exp_unit, cite, later = price_on(rules, code, when)
        if exp_unit is None:
            ask("not_on_rate_card", v, f"Line {v['line']} \"{v['description']}\" ({code or 'no code'}) is not in Schedule A and protocol {pr['protocol']} does not list it. "
                f"Ask the site what it is, which Halden request it comes from and the agreed price.", [pr["other_tests_rule"]], amt)
            continue
        if code.startswith("T-") and code not in pr["every_lot_codes"] and code not in ("T-DIS", "T-CU", "T-MIC"):
            ask("not_in_protocol", v, f"Line {v['line']} {code} ({v['description']}) is in Schedule A, but protocol {pr['protocol']} does not list it and says no other tests are required "
                f"without a written revision. Ask which Halden request it comes from; if there is none, remove it.", [pr["other_tests_rule"]], amt)
            continue
        # duplicates and per-lot quantities
        if code in seen and code != "S-RET":
            find("duplicate", v, amt, f"Line {v['line']} repeats line {seen[code]} ({code}).", [])
            continue
        seen[code] = v["line"]
        # is it required for this lot?
        required, reason, rcite = True, None, None
        if code in pr["every_lot_codes"] or code == "T-DIS":
            reason, rcite = "required on every lot", pr["release_rule"] if code != "T-DIS" else pr["dissolution_rule"]
        elif code == "T-CU":
            n, rcite = pr["cu_first_n_after_change"], pr["cu_rule"]
            if val:
                required, reason = bool(pr["cu_validation_required"]), "process validation lot"
            elif not n:
                ask("rule_missing", v, f"Line {v['line']}: the content uniformity rule for {q['product_code']} could not be verified. Decide by hand.", [rcite], amt)
                continue
            elif fx["since_change"] is not None and fx["since_change"] <= n["value"]:
                reason = f"commercial lot {fx['since_change']} after change {fx['change']}; the protocol requires it for the first {n['value']:g}"
            else:
                required = False
                reason = (f"commercial lot {fx['since_change']} after change {fx['change']} (first affected lot {fx['change_lot']}); the protocol requires it only for the first {n['value']:g}"
                          if fx["since_change"] is not None else "no approved process change on record")
        elif code == "T-MIC":
            n, rcite = pr["micro_every_nth"], pr["micro_rule"]
            if val:
                required, reason = bool(pr["micro_validation_required"]), "process validation lot"
            else:
                k = fx["since_micro"]
                last = f" (last tested: {fx['last_micro_lot']})" if fx["last_micro_lot"] else ""
                after = bool(pr.get("micro_after_change")) and fx.get("first_after_change")
                required = (bool(n) and k >= n["value"]) or bool(after)
                if after:
                    reason = f"first commercial lot after change {fx['change']}; the protocol tests it"
                else:
                    rcite = n or rcite          # the skip-lot sentence itself
                    reason = f"commercial lot {k} since the last micro test{last}; the skip-lot program tests every {n['value']:g}th"
        elif code == "S-PVX":
            rcite = pr["pv_rule"]
            required = val
            reason = "the batch plan designates a process validation lot" if val else (
                "the batch plan shows a commercial lot, the process is validated for commercial manufacture" + (f", and the latest change control on record ({fx['change']}) requires no new validation" if fx.get("change") and str(fx.get("change_validation", "")).lower().startswith("no") else ""))
        elif code == "S-RET":
            m = re.search(r"DEV-\d+", v["description"])
            dv = devs.get(m.group(0)) if m else None
            if not dv:
                ask("deviation_unknown", v, f"Line {v['line']} charges an investigation but no matching deviation is in the deviation log. Ask the site for the deviation number and root cause.",
                    [rules["retest_rule"]], amt)
                continue
            party = dv["root_cause_party"]
            rcite = rules["retest_rule"]
            if party_in(party, rules["retest_free_when"]):
                required, reason = False, f"{dv['deviation_id']} root cause is assigned to {party} ({dv['root_cause']})"
            elif party_in(party, rules["retest_chargeable_when"]):
                reason = f"{dv['deviation_id']} root cause is assigned to {party}, so Schedule A applies"
            else:
                ask("rule_missing", v, f"Line {v['line']}: {dv['deviation_id']} root cause party \"{party}\" is not named in the retest clause. Decide by hand.", [rcite], amt)
                continue
        if required is False:
            kind = {"T-CU": "cu_not_required", "T-MIC": "micro_not_due", "S-PVX": "pv_commercial", "S-RET": "site_error_retest"}[code]
            extra = [rules.get("pv_report_cite")] if code == "S-PVX" else []
            find(kind, v, amt, f"Not chargeable: {reason}.", [rcite] + extra)
            continue
        if reason:
            v["notes"].append(reason)
        qty_ok = qty
        if code == "T-DIS" and pr["dissolution_routine_stages"] and qty > pr["dissolution_routine_stages"]["value"]:
            qty_ok = pr["dissolution_routine_stages"]["value"]
            find("dis_over", v, (qty - qty_ok) * unit, f"Quoted {qty:g} stages; routine testing is Stage 1 only. Stages 2 and 3 run only if Stage 1 fails.", [pr["dissolution_rule"]])
        elif rules["rate_card"][code]["unit"].lower() == "per lot" and qty > 1:
            qty_ok = 1
            find("qty_over", v, (qty - 1) * unit, f"{code} is priced per lot; the quote charges {qty:g}.", [rules["rate_card"][code]["price"]])
        if unit > exp_unit + 0.004:
            if later and abs(unit - later["price"]["value"]) < 0.005:
                find("early_increase", v, (unit - exp_unit) * qty_ok,
                     f"The new price ${unit:,.2f} applies to lots starting on or after {d(later['effective']):%B %-d, %Y}. This lot starts {when:%B %-d, %Y}, so ${exp_unit:,.2f} applies.",
                     [later["cite"], rules.get("price_date_rule")])
            else:
                find("above_rate", v, (unit - exp_unit) * qty_ok, f"Quoted ${unit:,.2f}; Schedule A in effect on {when:%B %-d, %Y} is ${exp_unit:,.2f}.", [cite])
        elif unit < exp_unit - 0.004:
            v["notes"].append(f"priced below Schedule A (${exp_unit:,.2f})")
        else:
            v["notes"].append(f"matches Schedule A (${exp_unit:,.2f})" + (" after Amendment 1" if cite is not rules["rate_card"][code]["price"] else ""))
        if abs(amt - qty * unit) > 0.004 and v["line"] not in challenged:
            diff = amt - qty * unit
            if diff > 0:
                find("math_error", v, diff, f"{qty:g} × ${unit:,.2f} = ${qty * unit:,.2f}, but the line says ${amt:,.2f}.", [])
            else:
                v["notes"].append(f"line is ${-diff:,.2f} under quantity x price")
    # required tests the quote leaves out (a supply and compliance risk, not a saving)
    for code, rule in (("T-CU", "cu_rule"), ("T-MIC", "micro_rule")):
        if code in seen:
            continue
        n = pr["cu_first_n_after_change"] if code == "T-CU" else pr["micro_every_nth"]
        due = val or (code == "T-CU" and fx["since_change"] is not None and n and fx["since_change"] <= n["value"]) or \
            (code == "T-MIC" and ((n and fx["since_micro"] >= n["value"]) or (pr.get("micro_after_change") and fx.get("first_after_change"))))
        if due:
            ask("missing_required", None, f"{code} is required for lot {q['lot']} but is not on the quote. Confirm the site will run it.", [pr[rule]])
    # expedite: written request before testing, and 25% of release testing
    for v in lines:
        if v["code"] != "F-EXP" or not v["verified"]:
            continue
        reqs = [r for r in requests if r["lot"] == q["lot"] and d(r["date"]) <= when]
        if rules.get("expedite_needs_written_request") and not reqs:
            find("expedite_unrequested", v, v["amount"], f"No written expedite request for lot {q['lot']} in the request log before testing began.", [rules.get("expedite_rule")])
            continue
        v["notes"].append(f"written request {reqs[0]['request_id']} on {d(reqs[0]['date']):%B %-d, %Y}")
        pct = rules.get("expedite_pct")
        base = money(sum(x["amount"] for x in lines if x["code"].startswith("T-") and x["line"] not in challenged and x["status"] != "question"))
        if pct:
            exp = money(base * pct["value"] / 100)
            if v["amount"] > exp + 0.005:
                find("expedite_over", v, v["amount"] - exp, f"{pct['value']:g}% of release testing (${base:,.2f}) is ${exp:,.2f}; the quote charges ${v['amount']:,.2f}.", [rules["expedite_rule"]])
            else:
                v["notes"].append(f"{pct['value']:g}% of ${base:,.2f} release testing = ${exp:,.2f}")
    total_lines = money(sum(v["amount"] for v in lines))
    if abs(total_lines - q["total"]) > 0.004:
        res["problems"].append(f"quote total ${q['total']:,.2f} differs from the sum of its lines ${total_lines:,.2f}")
    # approving the first commercial lot after a revalidation depends on that validation report
    res["conditions"] = []
    if fx.get("first_after_change") and str(fx.get("change_validation") or "").lower().startswith("yes"):
        res["conditions"].append(f"Commercial status assumes the validation report for {fx['change']} is approved before this lot starts on {when:%B %-d, %Y}. "
                                 f"Confirm the approval date before issuing the PO.")
    res["saving"] = money(sum(f["saving"] for f in res["findings"]))
    return res


def check_all(quotes, rules, plan, history, changes, deviations, requests) -> list[dict]:
    facts = lot_facts(plan, history, changes, rules)
    devs = {x["deviation_id"]: x for x in deviations}
    out = [check_quote(q, rules, plan, facts, devs, requests) for q in sorted(quotes, key=lambda q: (q["planned_start"], q["quote_no"]))]
    n = m = 0
    for r in out:
        for f in r["findings"]:
            n += 1
            f["id"] = f"F{n:02d}"
        for x in r["questions"]:
            m += 1
            x["id"] = f"Q{m:02d}"
    return out
