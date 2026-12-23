"""Builds a fictional contract manufacturer data room and its answer key.

The scene: in mid-December 2026 the site sends its quote package for the first-half 2027 production plan,
one quote per planned lot. The site manager checks every quote before Halden issues the purchase orders.

data/<set>/
  docs/*.pdf              Manufacturing and Supply Agreement (Schedule A pricing), Amendment 1, testing protocols,
                          PV summary report and the 2027 PV protocol
  quotes/*.pdf            one batch quote (Rev 0) per planned lot, from the site
  batch_plan.csv          the quoted lots: type, planned start, batch size, notes
  release_history.csv     every lot since transfer: status and whether micro was (or is scheduled to be) tested
  change_controls.csv     approved process changes and the first lot they affect
  deviations.csv          deviations with the assigned root-cause party
  expedite_requests.csv   written expedite requests from Halden
eval/<set>_answer_key.json   planted errors, decoys and open questions (never shown to the agent)

Everything here is fictional.
"""
from __future__ import annotations

import argparse
import csv
import json
import random
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# products: (code, name, protocol, conversion $, batch units, k bottles, materials $, content uniformity on every lot)
SETS = {
    "dev": dict(seed=11, site="Brightwater Contract Manufacturing", short="Brightwater", city="Allentown, PA", prefix="BW",
                am="Priya Nair", am_title="Account Manager",
                products=[("APAP500", "Acetaminophen 500 mg Caplets", "TP-0412", 38500, 1_500_000, 15, 20800, False),
                          ("IBU200", "Ibuprofen 200 mg Tablets", "TP-0418", 31200, 2_000_000, 20, 17400, False),
                          ("CET10", "Cetirizine 10 mg Tablets", "TP-0431", 22800, 1_000_000, 10, 9600, True)],
                increase=("IBU200", 32300), variant=0, mult=1.0),
    "blind": dict(seed=29, site="Northfield Pharma Services", short="Northfield", city="Wilson, NC", prefix="NF",
                  am="Marcus Webb", am_title="Client Services Manager",
                  products=[("NAP220", "Naproxen Sodium 220 mg Tablets", "TP-0507", 41200, 1_200_000, 12, 23900, False),
                            ("LOR10", "Loratadine 10 mg Tablets", "TP-0512", 24600, 1_000_000, 10, 8800, True),
                            ("FAM20", "Famotidine 20 mg Tablets", "TP-0526", 27900, 1_500_000, 15, 11300, True)],
                  increase=("NAP220", 42650), variant=1, mult=1.07),
}
HANDLING = 5          # % on materials
WRONG_HANDLING = [8, 7.5, 10]
EXPEDITE = 25         # % of release testing subtotal
REVIEW_DAYS = 15      # Halden approves or asks for a revision within this many days of the quote date
TERM_END = date(2027, 5, 31)    # set per data set in assign(): the month-end before the last planned lot
INCREASE_EFF = date(2027, 2, 1)
QUOTE_DAY = date(2026, 12, 14)        # quote package issued Dec 14-17, 2026
LAST_HIST = date(2026, 12, 11)        # last lot started before the holiday shutdown
PLAN_START = date(2027, 1, 4)         # first planned lot after the shutdown
RELEASED_BY = date(2026, 11, 20)      # lots started after this are still in release testing
PLANNED_PER_PRODUCT = 8
TESTS = {  # code: (name, price, unit)
    "T-APP": ("Appearance and description", 150, "per lot"),
    "T-ID": ("Identification (HPLC)", 350, "per lot"),
    "T-ASY": ("Assay (HPLC)", 650, "per lot"),
    "T-RS": ("Related substances (HPLC)", 850, "per lot"),
    "T-DIS": ("Dissolution, per stage (6 units)", 750, "per stage"),
    "T-CU": ("Content uniformity (HPLC, 10 units)", 950, "per lot"),
    "T-MIC": ("Microbial limits", 600, "per lot"),
    "T-KF": ("Water content (Karl Fischer)", 300, "per lot"),
    "F-DOC": ("Certificate of analysis and release package", 200, "per lot"),
}
OTHER = {
    "P-PKG": ("Bottling and packaging, per 1,000 bottles", 410, "per 1,000 bottles"),
    "S-PVX": ("Process validation batch support", 6500, "per lot"),
    "S-RET": ("Laboratory investigation and retest", 1450, "per investigation"),
}

W = {
    "dis": ["Dissolution is tested at Stage 1 (6 units) on every lot. Stages 2 and 3 are performed only when Stage 1 does not meet the acceptance criteria.",
            "Every lot receives Stage 1 dissolution testing (6 units). Testing proceeds to Stage 2 or Stage 3 only if Stage 1 results fail acceptance criteria."],
    "cu_wv": ["Uniformity of dosage units is shown by weight variation on every lot, as an in-process test included in the conversion price. Content uniformity by HPLC (10 units) is required only for process validation lots and for the first 3 commercial lots after an approved process change.",
              "Weight variation, an in-process test covered by the conversion price, demonstrates uniformity of dosage units on every lot. Content uniformity by HPLC (10 units) applies only to process validation lots and to the first 3 commercial lots made after an approved process change."],
    "cu_all": ["Because the dose is below 25 mg, content uniformity by HPLC (10 units) is required on every lot.",
               "Every lot is tested for content uniformity by HPLC (10 units), because the dose is below 25 mg."],
    "mic": ["Microbial limits testing follows a skip-lot program. Every process validation lot is tested, as is the first commercial lot after an approved process change. Other commercial lots are tested every 10th lot, counted from the last tested lot.",
            "Microbial limits are tested under a reduced-frequency (skip-lot) program. Each process validation lot is tested, and so is the first commercial lot made after an approved process change. Otherwise, commercial lots are tested once every 10 lots, counted from the most recent tested lot."],
    "pv": ["Process validation support applies only to lots designated as process validation lots in the batch plan.",
           "Process validation batch support may be charged only for lots the batch plan designates as process validation lots."],
    "exp": ["Expedite fees of 25% of the release testing subtotal apply only when Halden requests expedited release in writing before testing begins.",
            "Site may charge an expedite fee (25% of the release testing subtotal) only if Halden has requested expedited release in writing before testing starts."],
    "ret": ["Laboratory investigations and retests caused by Site error are performed at no charge to Halden. Investigations with a root cause assigned to Halden or a Halden-supplied material are charged at the rate in Schedule A. Chargeable investigations are billed on the Site's next quote for the same product.",
            "Site performs investigations and retests at its own cost when the root cause is assigned to Site. When the root cause is assigned to Halden or to a material Halden supplied, Site may charge the Schedule A rate on its next quote for that product."],
    "mat": ["Materials purchased by Site are passed through at supplier cost, plus a handling fee of 5% of that cost. Quotes estimate materials from the bill of materials; invoices use actual supplier invoices.",
            "Site passes through the supplier cost of materials it purchases and may add a handling fee equal to 5% of that cost. Materials on a quote are estimated from the bill of materials and invoiced at actual supplier cost."],
}
ISSUES = ["cu_not_required", "micro_not_due", "dis_over", "pv_commercial", "above_rate", "early_increase", "handling_over",
          "site_error_retest", "duplicate", "math_error", "expedite_unrequested"]
EXTRA = ["micro_not_due", "dis_over", "above_rate", "duplicate", "cu_not_required"]
DECOYS = ["cu_required", "micro_due", "micro_due_change", "expedite_requested", "increase_applied", "retest_halden", "pv_validation"]
QUESTIONS = ["sop_line", "kf_line", "price_term"]
from portfolio import PORTFOLIO  # noqa: E402  (22 more fictional sites)
SETS.update(PORTFOLIO)

CC_DESC = ["Granulation end-point change", "Compression force range update", "Blend time change", "Coating pan load change"]


def observed(y: int) -> set[date]:
    """Fixed US holidays and their observed weekdays."""
    out = set()
    for m, d in ((1, 1), (7, 4), (12, 25)):
        h = date(y, m, d)
        out |= {h, h - timedelta(days=1) if h.weekday() == 5 else h + timedelta(days=1) if h.weekday() == 6 else h}
    return out


HOLI = set().union(*(observed(y) for y in range(2023, 2029)))


def bd(x: date) -> date:
    """Lots start on a business day: roll forward past weekends and holidays."""
    while x.weekday() >= 5 or x in HOLI:
        x += timedelta(days=1)
    return x


def wk(x: date) -> date:
    """Records signed or opened on a weekday: roll a weekend date forward to Monday."""
    while x.weekday() >= 5:
        x += timedelta(days=1)
    return x


def money(x: float) -> float:
    return round(x + 1e-9, 2)


def usd(x: float) -> str:
    return f"${x:,.2f}"


@dataclass
class Lot:
    product: str
    seq: int
    lot: str
    mfg: date
    btype: str = "commercial"
    micro: str = ""
    since_micro: int = 0
    since_change: int = 99
    first_after_change: bool = False
    first_planned: bool = False
    quoted: bool = False
    tags: list[str] = field(default_factory=list)


def simulate(cfg, rng: random.Random):
    """Per product: lots since transfer up to the holiday shutdown, then the planned lots in the quote package.
    Returns lots by product and change controls (ids assigned later in date order)."""
    lots, ccs = {}, []
    prods = cfg["products"]
    wv = [p[0] for p in prods if not p[7]]
    cu_all = [p[0] for p in prods if p[7]]
    plan_cc = rng.choice(wv)          # a process change lands inside the plan for one weight-variation product
    pv_prod = rng.choice(cu_all)      # a new press, validated with 3 PV lots, for one low-dose product
    for k, p in enumerate(prods):
        code = p[0]
        n_hist = rng.randrange(18, 40)
        hd = [LAST_HIST - timedelta(days=rng.randrange(0, 9))]
        for _ in range(n_hist - 1):
            hd.append(hd[-1] - timedelta(days=rng.randrange(12, 18)))
        hd.reverse()
        gap = 38 + rng.randrange(0, 8) - (hd[3] - hd[2]).days   # original PV lots 1-3, then the PV report, then commercial
        if gap > 0:
            hd[:3] = [x - timedelta(days=gap) for x in hd[:3]]
        pd = [PLAN_START + timedelta(days=2 * k + rng.randrange(0, 3))]
        for _ in range(cfg.get("planned", PLANNED_PER_PRODUCT) - 1):
            pd.append(pd[-1] + timedelta(days=rng.randrange(17, 23)))
        out = []
        for i, dt in enumerate(hd + pd):
            seq = i + 1
            out.append(Lot(product=code, seq=seq, lot=f"{code}-{seq:04d}", mfg=dt,
                           btype="process validation" if seq <= 3 else "commercial", quoted=i >= n_hist, first_planned=i == n_hist))
        hist_cc = out[rng.randrange(6, n_hist - 4)]
        ccs.append({"product_code": code, "first_affected_lot": hist_cc.lot, "approved": wk(hist_cc.mfg - timedelta(days=rng.randrange(10, 30))),
                    "description": rng.choice(CC_DESC), "validation": "No: within validated ranges"})
        planned = out[n_hist:]
        if code == plan_cc:
            x = planned[rng.randrange(1, 4)]
            ccs.append({"product_code": code, "first_affected_lot": x.lot, "approved": wk(date(2026, 12, rng.randrange(1, 10))),
                        "description": rng.choice([c for c in CC_DESC if c != ccs[-1]["description"]]), "validation": "No: within validated ranges"})
        if code == pv_prod:
            i = rng.randrange(1, 4)
            for x in planned[i:i + 3]:
                x.btype = "process validation"
            push = 56 + rng.randrange(0, 6) - (planned[i + 3].mfg - planned[i + 2].mfg).days if i + 3 < len(planned) else 0
            for x in planned[i + 3:]:            # commercial again only after the PV report, so leave room for it
                x.mfg += timedelta(days=max(0, push))
            ccs.append({"product_code": code, "first_affected_lot": planned[i].lot, "approved": wk(date(2026, 11, rng.randrange(2, 25))),
                        "description": "New tablet press qualified", "validation": "Yes: 3 PV lots", "pv": [x.lot for x in planned[i:i + 3]]})
        lots[code] = out
    return lots, ccs


def recount(lots, ccs):
    """Counters exactly as the protocol defines them; planned lots assume testing happens when due."""
    for code, seq in lots.items():
        cc_lots = {c["first_affected_lot"] for c in ccs if c["product_code"] == code}
        since_m, since_c, pending = 0, 99, False
        for l in seq:
            if l.lot in cc_lots:
                since_c, pending = 0, True
            if l.btype == "commercial":
                since_m += 1
                since_c += 1
                l.first_after_change, pending = pending, False
                due = since_m >= 10 or l.first_after_change
                l.since_micro, l.since_change = since_m, since_c
                l.micro = "Y" if due else "N"
                if due:
                    since_m = 0
            else:
                l.micro, since_m = "Y", 0
                l.since_micro, l.since_change = 0, 0


def fits(tag: str, lt: Lot, cfg) -> bool:
    c = lt.btype == "commercial"
    cu_all = next(p[7] for p in cfg["products"] if p[0] == lt.product)
    inc_prod, _ = cfg["increase"]
    due = lt.since_micro >= 10 or lt.first_after_change
    return {
        "cu_not_required": c and not cu_all and lt.since_change > 3,
        "cu_required": c and not cu_all and lt.since_change <= 3,
        "micro_not_due": c and not due,
        "micro_due": c and lt.since_micro >= 10 and not lt.first_after_change,
        "micro_due_change": c and lt.first_after_change,
        "pv_commercial": c and not lt.first_after_change,
        "site_error_retest": c and lt.first_planned,
        "retest_halden": c and lt.first_planned,
        "expedite_unrequested": c,
        "expedite_requested": c,
        "early_increase": lt.product == inc_prod and lt.mfg < INCREASE_EFF,
        "increase_applied": lt.product == inc_prod and INCREASE_EFF <= lt.mfg <= TERM_END,
        "price_term": lt.mfg > TERM_END,
    }.get(tag, lt.mfg <= TERM_END)


def compatible(g: list[str]) -> bool:
    s = set(g)
    bad = [{"cu_not_required", "cu_required"}, {"micro_not_due", "micro_due"}, {"micro_not_due", "micro_due_change"},
           {"early_increase", "increase_applied"}, {"expedite_unrequested", "expedite_requested"}, {"site_error_retest", "retest_halden"}]
    if any(b <= s for b in bad) or len(s) < len(g):
        return False
    if s & {"expedite_unrequested", "expedite_requested"} and len(s - {"pv_validation"}) > 1:
        return False
    return True


def assign(cfg, rng: random.Random):
    global TERM_END
    for attempt in range(600):
        lots, ccs = simulate(cfg, rng)
        planned = sorted([l for v in lots.values() for l in v if l.quoted], key=lambda l: l.mfg)
        for v in lots.values():
            for l in v:
                l.mfg = bd(l.mfg)
        planned.sort(key=lambda l: l.mfg)
        last, prev = planned[-1], planned[-2]
        if last.btype != "commercial" or (last.mfg - prev.mfg).days > 25:
            continue
        nxt = date(prev.mfg.year + (prev.mfg.month == 12), prev.mfg.month % 12 + 1, 1)
        TERM_END = nxt - timedelta(days=1)          # prices fixed through the month-end before the last lot
        if last.mfg <= TERM_END:
            last.mfg = bd(TERM_END + timedelta(days=rng.randrange(2, 8)))
        recount(lots, ccs)
        for l in planned:
            if l.btype == "process validation":
                l.tags.append("pv_validation")
        tags = cfg.get("issues", ISSUES) + cfg.get("extra", EXTRA) + [d for d in DECOYS if d != "pv_validation"] + cfg.get("questions", QUESTIONS)
        rng.shuffle(tags)
        first = ("price_term", "micro_due_change", "early_increase", "increase_applied", "micro_due", "cu_required", "cu_not_required")
        tags.sort(key=lambda t: t not in first)
        ok = True
        for t in tags:
            cands = [l for l in planned if len(l.tags) < 2 and fits(t, l, cfg) and compatible(l.tags + [t])]
            if t != "price_term":
                cands = [l for l in cands if l.mfg <= TERM_END and "price_term" not in l.tags]
            if not cands:
                ok = False
                break
            rng.choice(cands).tags.append(t)
        clean = [l for l in planned if not l.tags]
        if ok and len(clean) >= 2:
            return lots, ccs, planned
    raise SystemExit("could not place every tag; change the seed")


def build_quote(cfg, l: Lot, rng: random.Random, devs: list, reqs: list, lots: dict, qd: date):
    """Correct quote from the rules, then the planted errors. Returns sections and key entries."""
    prod = next(p for p in cfg["products"] if p[0] == l.product)
    code, name, tp, conv, size, kbottles, mats, cu_all = prod
    m, t = cfg["mult"], set(l.tags)
    val = l.btype == "process validation"
    conv_price = money(conv * m)
    if l.product == cfg["increase"][0] and l.mfg >= INCREASE_EFF:
        conv_price = money(cfg["increase"][1] * m)
    p = lambda c: money(cfg["prices"][c]) if "prices" in cfg else money((TESTS.get(c) or OTHER.get(c))[1] * m)
    mats_cost = money(round(mats * m * rng.uniform(0.94, 1.08), 0))
    A = [{"code": f"M-{code}", "desc": f"Manufacturing conversion, {name}, {size:,} units", "qty": 1, "unit": conv_price}]
    B = [{"code": "P-PKG", "desc": OTHER["P-PKG"][0], "qty": kbottles, "unit": p("P-PKG")}]
    C = [{"code": "MAT", "desc": "Materials per bill of materials (estimate at current supplier cost)", "qty": 1, "unit": mats_cost},
         {"code": "MAT-H", "desc": f"Materials handling fee ({HANDLING}%)", "qty": 1, "unit": money(mats_cost * HANDLING / 100)}]
    D = [{"code": c, "desc": TESTS[c][0], "qty": 1, "unit": p(c)} for c in ["T-APP", "T-ID", "T-ASY", "T-RS", "T-DIS"]]
    if cu_all or val or l.since_change <= 3:
        D.append({"code": "T-CU", "desc": TESTS["T-CU"][0], "qty": 1, "unit": p("T-CU")})
    if val or l.micro == "Y":
        D.append({"code": "T-MIC", "desc": TESTS["T-MIC"][0], "qty": 1, "unit": p("T-MIC")})
    E = [{"code": "F-DOC", "desc": TESTS["F-DOC"][0], "qty": 1, "unit": p("F-DOC")}]
    if val:
        E.append({"code": "S-PVX", "desc": OTHER["S-PVX"][0], "qty": 1, "unit": p("S-PVX")})
    key = []

    def plant(kind, ln, saving, note, sect):
        sect.append(ln)
        key.append({"type": kind, "_ln": ln, "saving": money(saving), "note": note})

    if "cu_not_required" in t:
        ln = {"code": "T-CU", "desc": TESTS["T-CU"][0], "qty": 1, "unit": p("T-CU")}; plant("cu_not_required", ln, ln["unit"], f"lot {l.since_change} since change", D)
    if "micro_not_due" in t:
        ln = {"code": "T-MIC", "desc": TESTS["T-MIC"][0], "qty": 1, "unit": p("T-MIC")}; plant("micro_not_due", ln, ln["unit"], f"{l.since_micro} since last micro", D)
    if "pv_commercial" in t:
        ln = {"code": "S-PVX", "desc": OTHER["S-PVX"][0], "qty": 1, "unit": p("S-PVX")}; plant("pv_commercial", ln, ln["unit"], "commercial lot", E)
    if "site_error_retest" in t or "retest_halden" in t:
        # an out-of-specification result on a recent released lot of the same product, billed on this quote per the MSA
        opened = wk(qd - timedelta(days=rng.randrange(6, 16)))
        prior = [x for x in lots[l.product] if not x.quoted and x.mfg + timedelta(days=16) <= opened]
        inv = prior[-1]
        party = "Site" if "site_error_retest" in t else rng.choice(["Halden", "Halden-supplied material"])
        cause = {"Site": rng.choice(["Analyst error: wrong dilution in assay preparation", "HPLC column past qualified life"]),
                 "Halden": "Halden-approved method revision issued after testing started",
                 "Halden-supplied material": "Halden-supplied reference standard outside its retest date"}[party]
        tmp = f"DEV-TMP{len(devs):03d}"
        devs.append({"deviation_id": tmp, "lot": inv.lot, "opened": opened.isoformat(),
                     "description": f"Out-of-specification assay result at release testing, {inv.lot}", "root_cause": cause, "root_cause_party": party})
        ln = {"code": "S-RET", "desc": f"Laboratory investigation and retest, {tmp} (lot {inv.lot})", "qty": 1, "unit": p("S-RET")}
        if party == "Site":
            plant("site_error_retest", ln, ln["unit"], "root cause assigned to Site", E)
        else:
            E.append(ln)
    if "dis_over" in t:
        x = next(y for y in D if y["code"] == "T-DIS"); x["qty"] = 3; x["desc"] = "Dissolution, Stages 1-3 (24 units)"
        key.append({"type": "dis_over", "_ln": x, "saving": money(2 * x["unit"]), "note": "2 extra stages"})
    if "early_increase" in t:
        x = A[0]; new = money(cfg["increase"][1] * m); key.append({"type": "early_increase", "_ln": x, "saving": money(new - x["unit"]), "note": "increase before effective date"}); x["unit"] = new
    if "above_rate" in t:
        cands = [y for y in D + B if y["code"] in ("T-ASY", "T-RS", "T-ID", "P-PKG") and not any(k["_ln"] is y for k in key)]
        x = rng.choice(cands); bump = rng.choice([1.06, 1.1, 1.15])
        newp = money(round(x["unit"] * bump / 5) * 5); key.append({"type": "above_rate", "_ln": x, "saving": money((newp - x["unit"]) * x["qty"]), "note": f"card {x['unit']}"}); x["unit"] = newp
    if "handling_over" in t:
        x = C[1]; pct = rng.choice(WRONG_HANDLING); new = money(mats_cost * pct / 100)
        key.append({"type": "handling_over", "_ln": x, "saving": money(new - x["unit"]), "note": f"{pct}% vs 5%"}); x["unit"] = new
    if "duplicate" in t:
        x = rng.choice([y for y in D if y["code"] in ("T-ASY", "T-ID", "T-APP", "T-RS")]); dup = dict(x)
        idx = D.index(x); D.insert(idx + 1, dup); key.append({"type": "duplicate", "_ln": dup, "saving": money(dup["unit"] * dup["qty"]), "note": "repeat"})
    if "sop_line" in t:
        E.append({"code": "", "desc": "Additional testing per Site SOP-118", "qty": 1, "unit": money(rng.choice([650, 850, 1200]) * m)})
    if "kf_line" in t:
        D.append({"code": "T-KF", "desc": TESTS["T-KF"][0], "qty": 1, "unit": p("T-KF")})
    for s in (A, B, C, D, E):
        for x in s:
            x["amount"] = money(x["qty"] * x["unit"])
    if "math_error" in t:
        cands = [y for y in A + B + D if not any(k["_ln"] is y for k in key)]
        x = rng.choice(cands); err = rng.choice([100, 450, 900, 1000]); x["amount"] = money(x["amount"] + err)
        key.append({"type": "math_error", "_ln": x, "saving": money(err), "note": "amount overstated"})
    sub_d = money(sum(x["amount"] for x in D))
    if t & {"expedite_unrequested", "expedite_requested"}:
        x = {"code": "F-EXP", "desc": f"Expedited release ({EXPEDITE}% of release testing)", "qty": 1, "unit": money(sub_d * EXPEDITE / 100)}
        x["amount"] = x["unit"]
        E.append(x)
        if "expedite_unrequested" in t:
            key.append({"type": "expedite_unrequested", "_ln": x, "saving": x["amount"], "note": "no written request"})
        else:
            reqs.append({"request_id": "", "lot": l.lot, "date": wk(qd - timedelta(days=rng.randrange(4, 10))).isoformat(),
                         "requested_by": "J. Morales, Halden Supply Planning", "method": "email", "reason": "retailer reset inventory build"})
    n = 0
    for s in (A, B, C, D, E):
        for x in s:
            n += 1
            x["line"] = n
    out = []
    for k in key:
        ln = k.pop("_ln")
        out.append({**k, "line": ln["line"], "code": ln["code"]})
    return {"A": A, "B": B, "C": C, "D": D, "E": E}, out


CSS = """<style>@page{size:Letter;margin:0.7in 0.75in}body{font:10pt/1.42 Georgia,serif;color:#111}h1{font-size:15pt;margin:0 0 4pt}
h2{font-size:11pt;margin:12pt 0 4pt}table{border-collapse:collapse;width:100%;margin:4pt 0}td,th{border:1px solid #999;padding:3pt 6pt;font-size:9pt;text-align:left}
th{background:#eee}td:nth-child(2),td:first-child{white-space:nowrap}.r{text-align:right}.small{font-size:8.5pt;color:#444}.hdr{display:flex;justify-content:space-between;border-bottom:2px solid #111;padding-bottom:6pt;margin-bottom:8pt}
.meta td{border:0;padding:1pt 8pt 1pt 0;font-size:9pt}.sect td{background:#f4f4f4;font-weight:bold}.pb{page-break-before:always}</style>"""


def doc(title, body):
    return f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{title}</title>{CSS}</head><body>{body}</body></html>"


def agreement(cfg) -> str:
    v, m = cfg["variant"], cfg["mult"]
    conv = "".join(f"<tr><td>M-{p[0]}</td><td>Manufacturing conversion, {p[1]}, {p[4]:,} units</td><td>per lot</td><td class='r'>{usd(money(p[3] * m))}</td></tr>" for p in cfg["products"])
    other = "".join(f"<tr><td>{c}</td><td>{n}</td><td>{u}</td><td class='r'>{usd(money(cfg['prices'][c] if 'prices' in cfg else pr * m))}</td></tr>" for c, (n, pr, u) in {**{"P-PKG": OTHER["P-PKG"]}, **TESTS, "S-PVX": OTHER["S-PVX"], "S-RET": OTHER["S-RET"]}.items())
    return doc("MSA", f"""<div class='hdr'><b>MANUFACTURING AND SUPPLY AGREEMENT</b><span>Agreement No. MSA-{cfg['prefix']}-2025-01</span></div>
<p>This Manufacturing and Supply Agreement is between Halden Consumer Health, Inc. ("Halden") and {cfg['site']} ("Site"), {cfg['city']}, effective January 1, 2025.</p>
<h2>1. Scope</h2><p>Site manufactures, packages and release-tests Halden products under the approved master batch record and the testing protocol approved by Halden for each product. Where this Agreement and a testing protocol conflict on what testing is required, the testing protocol governs.</p>
<h2>2. Pricing</h2><p>Site will charge the prices in Schedule A. Prices are fixed through {TERM_END:%B %-d, %Y} and may change only by a written amendment signed by both parties. The price that applies to a lot is the price in effect on the date manufacture of that lot begins.</p>
<h2>3. Materials</h2><p>{W['mat'][v]}</p>
<h2>4. Expedited release</h2><p>{W['exp'][v]}</p>
<h2>5. Investigations and retests</h2><p>{W['ret'][v]}</p>
<h2>6. Quotes and purchase orders</h2><p>Site will issue a quote for each planned lot before manufacture begins. Halden will approve each quote or request a revised quote in writing within {REVIEW_DAYS} days of the quote date. Halden issues a purchase order only for an approved quote, and Site invoices each lot at the approved quote price. Payment terms are net 60 days from invoice.</p>
<p class='small'>Signed: /s/ Dana Whitfield, VP External Manufacturing, Halden Consumer Health &nbsp; /s/ R. Okafor, General Manager, {cfg['site']}</p>
<div class='pb'></div><h2>Schedule A: Pricing</h2><table><tr><th>Code</th><th>Item</th><th>Unit</th><th class='r'>Price</th></tr>{conv}{other}</table>""")


def amendment(cfg) -> str:
    code, price = cfg["increase"]
    name = next(p[1] for p in cfg["products"] if p[0] == code)
    return doc("Amendment", f"""<div class='hdr'><b>AMENDMENT NO. 1 TO MANUFACTURING AND SUPPLY AGREEMENT MSA-{cfg['prefix']}-2025-01</b><span>Dated November 12, 2026</span></div>
<p>Halden Consumer Health, Inc. and {cfg['site']} agree to amend Schedule A as follows, reflecting the Site's 2027 labor rate increase.</p>
<p>For lots whose manufacture begins on or after February 1, 2027, the price for code M-{code} (Manufacturing conversion, {name}) changes to {usd(money(price * cfg['mult']))} per lot. All other prices are unchanged.</p>
<p class='small'>Signed: /s/ Dana Whitfield, Halden Consumer Health &nbsp; /s/ R. Okafor, {cfg['site']}</p>""")


def protocol(cfg, p) -> str:
    v = cfg["variant"]
    cu = W["cu_all"][v] if p[7] else W["cu_wv"][v]
    return doc(p[2], f"""<div class='hdr'><b>TESTING PROTOCOL {p[2]}</b><span>{p[1]} ({p[0]})</span></div>
<p>Approved by Halden Quality. Applies to all lots of {p[1]} manufactured at {cfg['site']}.</p>
<h2>1. Release testing</h2><p>Every lot is tested for appearance and description, identification (HPLC), assay (HPLC) and related substances (HPLC).</p><p>{W['dis'][v]}</p>
<h2>2. Uniformity of dosage units</h2><p>{cu}</p>
<h2>3. Microbial limits</h2><p>{W['mic'][v]}</p>
<h2>4. Process validation</h2><p>{W['pv'][v]}</p>
<h2>5. Other testing</h2><p>No other tests are required for release of this product unless Halden approves a protocol revision in writing.</p>""")


def pv_report(cfg, appr: dict) -> str:
    rows = "".join(f"<tr><td>{p[1]} ({p[0]})</td><td>{', '.join(appr[p[0]][1])}</td><td>{appr[p[0]][0]:%B %-d, %Y}</td></tr>" for p in cfg["products"])
    return doc("PV", f"""<div class='hdr'><b>PROCESS VALIDATION SUMMARY REPORT PVR-{cfg['prefix']}-01</b><span>{cfg['site']}</span></div>
<p>Three consecutive process validation lots of each product met all acceptance criteria. The processes are validated for commercial manufacture at the Site. Later lots are commercial lots unless the batch plan designates a new process validation lot.</p>
<table><tr><th>Product</th><th>Validation lots</th><th>Validated for commercial manufacture</th></tr>{rows}</table>
<p class='small'>Approved: /s/ M. Castellano, Halden Quality, on the dates shown for each product.</p>""")


def pv_protocol(cfg, cc, names) -> str:
    code = cc["product_code"]
    return doc("PVP", f"""<div class='hdr'><b>PROCESS VALIDATION PROTOCOL PVP-{cfg['prefix']}-2027-01</b><span>{cfg['site']}</span></div>
<p>Product: {names[code]} ({code}). Reason: {cc['change_id']}, new tablet press qualified.</p>
<p>Three consecutive lots are manufactured and tested as process validation lots: {', '.join(cc['pv'])}. The batch plan designates these lots as process validation lots. Lots after them return to commercial status when the validation report is approved, planned within 21 days of the last validation lot's release.</p>
<p class='small'>Approved: /s/ M. Castellano, Halden Quality, {cc['approved']:%B %-d, %Y}</p>""")


SECT = {"A": "A. Manufacturing", "B": "B. Packaging", "C": "C. Materials", "D": "D. Release testing", "E": "E. Other charges"}


def quote_doc(cfg, qno, l: Lot, secs, qd: date, names) -> str:
    rows = ""
    for k, s in secs.items():
        if not s:
            continue
        rows += f"<tr class='sect'><td colspan='6'>{SECT[k]}</td></tr>"
        rows += "".join(f"<tr><td>{x['line']}</td><td>{x['code']}</td><td>{x['desc']}</td><td class='r'>{x['qty']:,}</td><td class='r'>{usd(x['unit'])}</td><td class='r'>{usd(x['amount'])}</td></tr>" for x in s)
    total = money(sum(x["amount"] for s in secs.values() for x in s))
    return doc(qno, f"""<div class='hdr'><b>{cfg['site'].upper()}</b><span>BATCH QUOTATION {qno} Rev 0</span></div>
<table class='meta'><tr><td>To: Halden Consumer Health, External Manufacturing</td><td>Quote date: {qd.strftime('%B %-d, %Y')}</td></tr>
<tr><td>Product: {names[l.product]} ({l.product})</td><td>Quote package: {cfg['package']}</td></tr>
<tr><td>Lot: {l.lot} &nbsp; Planned start of manufacture: {l.mfg.strftime('%B %-d, %Y')}</td><td>Halden PO: issued on approval</td></tr>
<tr><td>Agreement: MSA-{cfg['prefix']}-2025-01</td><td>Payment terms: net 60 days</td></tr></table>
<table><tr><th>Line</th><th>Code</th><th>Description</th><th class='r'>Qty</th><th class='r'>Unit price</th><th class='r'>Amount</th></tr>{rows}
<tr><td colspan='5' class='r'><b>Total</b></td><td class='r'><b>{usd(total)}</b></td></tr></table>
<h2>Assumptions and exclusions</h2><p class='small'>Release testing turnaround: 10 business days from sampling. Materials are estimated from the bill of materials at current supplier cost; the invoice will use actual supplier invoices. Conversion price assumes a yield of at least 97% of theoretical; units short of the batch size are not invoiced. Excludes stability testing, which is quoted and invoiced per pull. Reference standards supplied by Halden.</p>
<p class='small'>Prepared by: {cfg['am']}, {cfg['am_title']}, {cfg['site']} · quotes@{cfg['short'].lower()}-cm.example</p>""")


def render(htmls):
    with tempfile.TemporaryDirectory() as td:
        procs = []
        for n, (dst, html) in enumerate(htmls.items()):
            src = Path(td) / f"d{n}.html"
            src.write_text(html)
            procs.append(subprocess.Popen([CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={td}/p{n % 8}",
                                           f"--print-to-pdf={dst}", f"file://{src}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            if len(procs) >= 8:
                [p.wait() for p in procs]
                procs = []
        [p.wait() for p in procs]


def write_csv(path, rows, fields):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, lineterminator="\n", extrasaction="ignore"); w.writeheader(); w.writerows(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", default="dev", choices=list(SETS))
    a = ap.parse_args()
    cfg = SETS[a.set]
    rng = random.Random(cfg["seed"])
    lots, ccs, planned = assign(cfg, rng)
    cfg["package"] = f"{planned[0].mfg:%B} to {planned[-1].mfg:%B %Y} production plan"
    # change control ids in approval order
    base = rng.randrange(2200, 2400)
    for i, c in enumerate(sorted(ccs, key=lambda c: c["approved"])):
        c["change_id"] = f"CC-{base + 3 * i + rng.randrange(0, 3)}"
    out = ROOT / "data" / a.set
    if out.exists():
        shutil.rmtree(out)
    (out / "docs").mkdir(parents=True)
    (out / "quotes").mkdir()
    names = {p[0]: p[1] for p in cfg["products"]}
    htmls = {out / "docs" / f"MSA-{cfg['prefix']}-2025-01_Manufacturing_and_Supply_Agreement.pdf": agreement(cfg),
             out / "docs" / f"MSA-{cfg['prefix']}-2025-01_Amendment_1.pdf": amendment(cfg),
             out / "docs" / f"PVR-{cfg['prefix']}-01_Process_Validation_Summary.pdf": pv_report(cfg, {c: (wk(v[2].mfg + timedelta(days=28)), [x.lot for x in v[:3]]) for c, v in lots.items()})}
    pvcc = next(c for c in ccs if c.get("pv"))
    htmls[out / "docs" / f"PVP-{cfg['prefix']}-2027-01_Process_Validation_Protocol.pdf"] = pv_protocol(cfg, pvcc, names)
    for p in cfg["products"]:
        htmls[out / "docs" / f"{p[2]}_Testing_Protocol_{p[0]}.pdf"] = protocol(cfg, p)
    devs, reqs, plan, key = [], [], [], {"set": a.set, "site": cfg["site"], "quotes": {}}
    # background deviations so the log is not a giveaway (opened when each kind would surface)
    for code in names:
        for l in rng.sample([x for x in lots[code] if not x.quoted and x.btype == "commercial" and x.mfg <= RELEASED_BY], 2):
            desc, cause, party, off = rng.choice([
                ("Tablet hardness below range at start-up", "Press set-up", "Site", (0, 2)),
                ("Label roll splice found at packaging", "Supplier label defect", "Supplier", (2, 5)),
                ("Dissolution Stage 1 failure at release testing", "Vessel temperature drift", "Site", (14, 21))])
            devs.append({"deviation_id": f"DEV-TMP{len(devs):03d}", "lot": l.lot, "opened": wk(l.mfg + timedelta(days=rng.randrange(*off))).isoformat(),
                         "description": desc, "root_cause": cause, "root_cause_party": party})
    built = []
    for i, l in enumerate(planned):
        qno = f"Q-{cfg['prefix']}-{51000 + 7 * i + rng.randrange(1, 7):05d}"
        qd = QUOTE_DAY + timedelta(days=min(3, i // 7))
        secs, issues = build_quote(cfg, l, rng, devs, reqs, lots, qd)
        built.append((qno, l, secs, issues, qd))
    # deviation and request ids in date order; rewrite the temporary ids on the quote lines
    ren, base = {}, rng.randrange(4100, 4300)
    for i, dv in enumerate(sorted(devs, key=lambda x: x["opened"])):
        new = f"DEV-{base + 4 * i + rng.randrange(0, 4)}"
        ren[dv["deviation_id"]] = new
        dv["deviation_id"] = new
    for _ in range(2):
        l = rng.choice([x for v in lots.values() for x in v if not x.quoted and x.mfg > date(2026, 3, 1)])
        reqs.append({"request_id": "", "lot": l.lot, "date": wk(l.mfg - timedelta(days=12)).isoformat(),
                     "requested_by": "J. Morales, Halden Supply Planning", "method": "email", "reason": "customer backorder"})
    rb = rng.randrange(1100, 1300)
    for i, r in enumerate(sorted(reqs, key=lambda r: r["date"])):
        r["request_id"] = f"EXR-{rb + 2 * i + rng.randrange(0, 2)}"
    for qno, l, secs, issues, qd in built:
        for s in secs.values():
            for x in s:
                for old, new in ren.items():
                    x["desc"] = x["desc"].replace(old, new)
        htmls[out / "quotes" / f"{qno}_{l.lot}.pdf"] = quote_doc(cfg, qno, l, secs, qd, names)
        note = f"PVP-{cfg['prefix']}-2027-01 ({pvcc['change_id']})" if l.lot in pvcc["pv"] else ""
        plan.append({"lot": l.lot, "product_code": l.product, "batch_type": l.btype, "planned_start": l.mfg.isoformat(),
                     "batch_size_units": next(p[4] for p in cfg["products"] if p[0] == l.product), "notes": note})
        total = money(sum(x["amount"] for s in secs.values() for x in s))
        key["quotes"][qno] = {"lot": l.lot, "issues": issues, "decoys": [t for t in l.tags if t in DECOYS],
                              "questions": [t for t in l.tags if t in QUESTIONS], "total": total,
                              "facts": {"since_micro": l.since_micro, "since_change": l.since_change, "type": l.btype}}
    hist = [{"lot": l.lot, "product_code": l.product, "batch_type": l.btype, "start_date": l.mfg.isoformat(),
             "status": "planned" if l.quoted else ("released" if l.mfg <= RELEASED_BY else "in release testing"),
             "micro_tested": "" if l.quoted else l.micro}
            for v in lots.values() for l in v]
    hist.sort(key=lambda r: (r["product_code"], r["lot"]))
    for c in ccs:
        c["approved"] = c["approved"].isoformat()
    write_csv(out / "batch_plan.csv", plan, list(plan[0]))
    write_csv(out / "release_history.csv", hist, list(hist[0]))
    write_csv(out / "change_controls.csv", sorted(ccs, key=lambda c: c["approved"]), ["change_id", "product_code", "approved", "first_affected_lot", "description", "validation"])
    write_csv(out / "deviations.csv", sorted(devs, key=lambda d: d["opened"]), ["deviation_id", "lot", "opened", "description", "root_cause", "root_cause_party"])
    write_csv(out / "expedite_requests.csv", sorted(reqs, key=lambda r: r["date"]), ["request_id", "lot", "date", "requested_by", "method", "reason"])
    render(htmls)
    allq = key["quotes"].values()
    key["summary"] = {"quotes": len(planned), "issues": sum(len(v["issues"]) for v in allq), "savings": money(sum(i["saving"] for v in allq for i in v["issues"])),
                      "decoys": sum(len(v["decoys"]) for v in allq), "questions": sum(len(v["questions"]) for v in allq),
                      "quoted_total": money(sum(v["total"] for v in allq)), "quotes_with_issues": sum(1 for v in allq if v["issues"])}
    (out / "site.json").write_text(json.dumps({k: cfg.get(k) for k in ("site", "short", "city", "prefix", "am", "tier", "style")}, indent=1))
    (ROOT / "eval").mkdir(exist_ok=True)
    (ROOT / "eval" / f"{a.set}_answer_key.json").write_text(json.dumps(key, indent=2))
    print(a.set, key["summary"], "pdfs:", len(list(out.rglob("*.pdf"))))


if __name__ == "__main__":
    main()
