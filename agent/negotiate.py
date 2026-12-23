"""Step 4: Claude drafts, from the findings only:
- a 3-sentence summary for the site manager
- one consolidated note to the site's account manager that leads with the pattern behind the errors
- talking points for each quote with findings or questions
The itemized table in the note is built by code, not by the model. Code rejects any dollar amount,
document, section, lot, line number, finding id or count that does not match the findings."""
from __future__ import annotations

import re
from datetime import date, timedelta

from pydantic import BaseModel, Field

from .check import bdays_before, business_day
from .common import BETAS, MODEL, money, nums

PROMPT_VERSION = "negotiate-v4"


class Point(BaseModel):
    finding_ids: list[str] = Field(description="Finding ids (F01) or question ids (Q01) this point covers")
    text: str = Field(description="One or two sentences the site manager can say on the call")


class QuotePoints(BaseModel):
    quote_no: str
    points: list[Point]


class Pattern(BaseModel):
    text: str = Field(description="One sentence on a likely cause in the site's quoting, without finding ids")
    finding_ids: list[str] = Field(description="Finding ids (F01) and question ids (Q01) this cause explains")


class Pack(BaseModel):
    summary: list[str] = Field(description="Exactly 3 short bullets for the site manager: what was checked; what can be challenged and the biggest items; what needs a question. No finding ids.")
    patterns: list[Pattern] = Field(description="2 to 4 likely causes behind the findings, for the site manager's own use")
    note_subject: str
    note_opening: str = Field(description="Opening of the note to the account manager, before the itemized table. Under 120 words.")
    note_asks: str = Field(description="Closing asks after the table, under 90 words")
    quotes: list[QuotePoints]


TIMES = re.compile(r"(\d) x (\$?\d)")

SYSTEM = """You support an external manufacturing site manager at a consumer health company. The contract manufacturer has sent its quote package for the coming production plan, one Rev 0 quote per planned lot. Purchase orders are issued only for approved quotes. A rules engine has already checked every quote against the manufacturing and supply agreement, Schedule A pricing, Amendment 1 and the approved testing protocols. You write from its findings only.

Write:
- summary: 3 short bullets for the site manager, in plain words a site manager uses. No finding ids, no mention of models, code or software.
- patterns: what in the site's quoting most likely causes the findings (for example tests added without checking lot status), each with the finding ids it explains in finding_ids, not in the text. Say "likely". These stay internal; they are not sent to the site.
- one note to the site's account manager, named in the brief. note_opening greets them by first name, says the quote package was reviewed against the agreement and protocols, says how many quotes can be approved as written and how many need a revised quote before the POs go out, and names the 2 or 3 kinds of correction that repeat. Do not tell the site why its own process failed; ask them to confirm the cause. An itemized table of every line is inserted after your opening by code, so do not list lines yourself. note_asks says this note is Halden's written request for revised quotes under the review clause in the brief (cite its section), asks for Rev 1 quotes for the listed lines and answers to the questions by the dates in the table (say the earliest is the first REV 1 DUE date and the latest is the last one; do not say all others are due on the latest date), asks the site to confirm the cause of the repeated corrections and how they will prevent them in future packages, and offers a call to walk through it.
- talking points for each quote with findings or questions.
note_subject: say how many quotes are approved and how many need a Rev 1 or an answer, for example "Quote package review: 10 approved, 14 need a Rev 1 or an answer". Keep the body of note_opening under 90 words.
Layout of the note: note_opening starts with the greeting alone on its first line ("Hi <first name>,"), then a blank line, then the body. note_asks ends with a blank line, then "Best regards," on its own line, then the signature on the next line.

Tone: professional, specific and collaborative. The site is a long-term partner. Cite sources by document number and section (for example "TP-0412, Section 3 (Microbial limits)"), never by page or file name. For an expedite fee with no request on file, ask whether they received a written request, since someone at Halden may have asked informally. No accusations, no threats, no exclamation points, no em dashes.
Use only facts in the brief. Every dollar amount you write must appear in the brief. Never write finding or question ids (F01, Q01) in any text. Write amounts exactly, never "about" or "roughly". Refer to quote lines as "line N" next to their quote number. Do not invent requests, dates or people. Sign as "[Your name], External Manufacturing, Halden Consumer Health"."""


def doc_label(file: str) -> str:
    parts = file[:-4].split("_")
    return f"{parts[0]} Amendment {parts[2]}" if len(parts) > 2 and parts[1] == "Amendment" else parts[0]


def src(c: dict) -> str:
    doc = doc_label(c["file"])
    return f"{doc}{', ' + c['section'] if c.get('section') else ''}"


def brief(results: list[dict], site: dict, rules: dict) -> str:
    flagged = [r for r in results if r["findings"] or r["questions"]]
    days = rules.get("review_days")
    out = [f"SITE: {site['name']}. Account manager: {site['am']}, {site['am_title']}.",
           f"PORTFOLIO: {len(results)} quotes checked, {len(flagged)} with findings or questions, {len(results) - len(flagged)} clean. "
           f"{sum(len(r['findings']) for r in results)} findings, {sum(len(r['questions']) for r in results)} questions. "
           f"Quoted ${sum(r['total'] for r in results):,.2f}; challengeable ${sum(r['saving'] for r in results):,.2f}."]
    if days:
        rb = min((r["respond_by"] for r in results if r.get("respond_by")), default=None)
        out.append(f"REVIEW WINDOW: Halden must approve each quote or request a revision in writing within {days['value']:g} days of the quote date ({src(rules['review_rule'])}: \"{rules['review_rule']['quote']}\"). "
                   f"Halden's deadline for this package: {date.fromisoformat(rb):%B %-d, %Y}. This note is that written request.")
        d1, d2 = rev1_dates(results)
        if d1:
            out.append(f"REV 1 DUE: the table gives each line its date. Lots starting first: by {d1:%B %-d, %Y}"
                       + (f"; all other lots: by {d2:%B %-d, %Y}." if d2 else "."))
        appr = [r["quote_no"] for r in results if not r["findings"] and not r["questions"]]
        out.append(f"APPROVED AS WRITTEN: {len(appr)} quotes; code lists them in the note after the table, with POs to follow.")
        out.append("Quotes that can be approved as written: " + str(len(results) - sum(1 for r in results if r['findings'] or r['questions'])) + "; quotes that need a revision or an answer first: " + str(len(flagged)) + ".")
    out.append("")
    for r in flagged:
        out.append(f"QUOTE {r['quote_no']} for lot {r['lot']} ({r['product_code']}), quote date {r['quote_date']}, total ${r['total']:,.2f}, "
                   f"revised total if all findings are accepted ${money(r['total'] - r['saving']):,.2f}")
        for f in r["findings"]:
            s = "; ".join(f"{src(c)}: \"{c['quote']}\"" for c in f["cites"])
            out.append(f"  {f['id']} line {f['line']} {f['code']}: {f['label']}. Amount to challenge ${f['saving']:,.2f}. {f['why']} Source: {s or 'the quote itself'}")
        for q in r["questions"]:
            s = "; ".join(f"{src(c)}: \"{c['quote']}\"" for c in q["cites"])
            out.append(f"  {q['id']} {'line ' + str(q['line']) if q['line'] else 'whole quote'}: {q['label']}. {q['text']}{' Source: ' + s if s else ''}")
    return "\n".join(out)


def rev1_due(r: dict) -> date:
    """Rev 1 is due 3 business days before the lot starts, and no later than 30 days after the quote."""
    start = date.fromisoformat(r["planned_start"])
    return min(bdays_before(start, 3), business_day(date.fromisoformat(r["quote_date"]) + timedelta(days=30)))


def rev1_dates(results: list[dict]) -> tuple[date | None, date | None]:
    ds = sorted({rev1_due(r) for r in results if r["findings"] or r["questions"]})
    return (ds[0] if ds else None), (ds[-1] if len(ds) > 1 else None)


def allowed_amounts(results: list[dict], rules: dict) -> set[float]:
    a = set()
    for r in results:
        a |= {money(r["total"]), money(r["total"] - r["saving"]), money(r["saving"])}
        for f in r["findings"]:
            a.add(f["saving"])
            a |= {money(x) for x in nums(f["why"])}
        for v in r["lines"]:
            a |= {money(v["amount"]), money(v["unit_price"])}
        for q in r["questions"]:
            if q.get("amount"):
                a.add(money(q["amount"]))
    for x in rules["rate_card"].values():
        a.add(money(x["price"]["value"]))
    for c in rules["price_changes"]:
        a.add(money(c["price"]["value"]))
    a.add(money(sum(r["saving"] for r in results)))
    a.add(money(sum(r["total"] for r in results)))
    return a


DOC_ID = re.compile(r"\b(?:TP-\d{4}|MSA-[A-Z]{2}-\d{4}-\d{2}|PVR-[A-Z]{2}-\d{4}|DEV-\d{5}|CC-\d{4}|EXR-\d{4}|Q-[A-Z]{2}-\d{5}|[A-Z]{2,4}\d{2,3}-\d{4})\b")


def known_ids(results: list[dict], rules: dict) -> set[str]:
    k = set()
    for r in results:
        k |= {r["quote_no"], r["lot"]}
        fx = r.get("facts") or {}
        k |= {x for x in (fx.get("last_micro_lot"), fx.get("change"), fx.get("change_lot")) if x}
        for f in r["findings"] + r["questions"]:
            k |= set(DOC_ID.findall(f.get("why", "") + " " + f.get("text", "")))
            for c in f["cites"]:
                k.add(c["file"].split("_")[0])
        for v in r["lines"]:
            k |= set(DOC_ID.findall(v["description"] + " " + " ".join(v["notes"])))
    for p in rules["products"].values():
        k.add(p["protocol"])
    for key in ("price_term", "review_rule", "materials_rule", "expedite_rule", "retest_rule", "pv_report_cite", "price_date_rule"):
        if rules.get(key):
            k.add(rules[key]["file"].split("_")[0])
    for c in rules["price_changes"]:
        k.add(c["cite"]["file"].split("_")[0])
    return k


def check_text(text: str, ok: set[float], ids: set[str], docs: set[str], sections: set[str], lines: set[int] | None) -> list[str]:
    errs = []
    for m in re.findall(r"\$\s?\d[\d,]*(?:\.\d+)?", text):
        v = nums(m)[0]
        if not any(abs(v - x) < 0.005 for x in ok):
            errs.append(f"amount {m} is not in the findings")
    for m in DOC_ID.findall(text):
        if m not in docs and not m.startswith("MSA-"):
            errs.append(f"{m} is not a document, lot or quote in the findings")
        if m.startswith("MSA-") and m not in docs:
            errs.append(f"{m} is not the agreement number")
    for m in re.findall(r"\bSection (\d+)", text):
        if m not in sections:
            errs.append(f"Section {m} is not cited by any finding")
    if lines is not None:
        for m in re.findall(r"\blines? (\d+)", text, flags=re.I):
            if int(m) not in lines:
                errs.append(f"line {m} does not exist on this quote")
    for m in re.findall(r"\b[FQ]\d{2}\b", text):
        errs.append(f"{m}: do not write finding or question ids in the text")
    if "\u2014" in text or "!" in text:
        errs.append("em dash or exclamation point")
    return errs


def table(results: list[dict]) -> list[dict]:
    rows = []
    for r in results:
        for f in r["findings"]:
            rows.append({"quote_no": r["quote_no"], "lot": r["lot"], "line": f["line"], "code": f["code"], "issue": f["label"],
                         "source": "; ".join(src(c) for c in f["cites"]) or ("Same quote, line " + m.group(1) if (m := re.search(r"repeats line (\d+)", f["why"])) else "Quantity × unit price on the quote"),
                         "amount": f["saving"], "kind": "challenge", "id": f["id"],
                         "rev1_by": rev1_due(r).isoformat()})
        for q in r["questions"]:
            rows.append({"quote_no": r["quote_no"], "lot": r["lot"], "line": q["line"], "code": "", "issue": q["label"],
                         "source": "; ".join(src(c) for c in q["cites"]), "amount": None, "at_stake": q.get("amount"), "kind": "question", "id": q["id"],
                         "rev1_by": rev1_due(r).isoformat()})
    return rows


def negotiate(cl, results: list[dict], rules: dict, site: dict) -> tuple[dict, dict]:
    b = brief(results, site, rules)
    usage = {"in": 0, "out": 0}
    feedback = ""
    ok = allowed_amounts(results, rules)
    docs = known_ids(results, rules)
    ids = {x["id"] for r in results for x in r["findings"] + r["questions"]}
    sections = {m for r in results for x in r["findings"] + r["questions"] for c in x["cites"] if c.get("section")
                for m in re.findall(r"Section (\d+)", c["section"])}
    for k in ("review_rule", "price_term", "materials_rule", "expedite_rule", "retest_rule"):
        if rules.get(k) and rules[k].get("section"):
            sections |= set(re.findall(r"Section (\d+)", rules[k]["section"]))
    by = {r["quote_no"]: r for r in results}
    counts = {len(results), sum(1 for r in results if r["findings"] or r["questions"]), sum(1 for r in results if not r["findings"] and not r["questions"]),
              sum(len(r["findings"]) for r in results), sum(len(r["questions"]) for r in results)}
    if rules.get("review_days"):
        counts.add(int(rules["review_days"]["value"]))
    for attempt in range(3):
        resp = cl.beta.messages.parse(
            model=MODEL, max_tokens=12000, betas=BETAS, fallbacks="default",
            output_config={"effort": "medium"}, system=SYSTEM,
            messages=[{"role": "user", "content": b + feedback}], output_format=Pack)
        usage["in"] += resp.usage.input_tokens
        usage["out"] += resp.usage.output_tokens
        usage["model"] = resp.model
        if resp.stop_reason == "refusal" or resp.parsed_output is None:
            raise RuntimeError(f"negotiate: no usable output ({resp.stop_reason})")
        pk = resp.parsed_output
        pk.summary = [TIMES.sub(r"\1 × \2", s) for s in pk.summary]
        pk.note_opening, pk.note_asks = TIMES.sub(r"\1 × \2", pk.note_opening), TIMES.sub(r"\1 × \2", pk.note_asks)
        for qp in pk.quotes:
            for p in qp.points:
                p.text = TIMES.sub(r"\1 × \2", p.text)
        out = {"summary": pk.summary, "patterns": [p.model_dump() for p in pk.patterns], "note": {"to": site["am"], "subject": pk.note_subject, "opening": pk.note_opening,
               "table": table(results), "asks": pk.note_asks,
               "approved": [r["quote_no"] for r in results if not r["findings"] and not r["questions"]]}, "points": {}, "rejected": []}
        rej = []

        def chk(label, text, lines=None):
            e = check_text(text, ok, ids, docs, sections, lines)
            for m in re.finditer(r"(?<!Rev )(?<!Revision )\b(\d+) (quotes?|findings?|questions?|lines?|days?)\b", text):
                if int(m.group(1)) not in counts and m.group(2).startswith(("quote", "finding", "question", "day")):
                    e.append(f"count '{m.group(0)}' does not match the portfolio")
            if e:
                rej.append({"part": label, "errors": e})
            return not e

        if not all(chk("summary", s) for s in pk.summary) or len(pk.summary) != 3:
            out["summary"] = None
            if len(pk.summary) != 3:
                rej.append({"part": "summary", "errors": ["write exactly 3 bullets"]})
        if not all(chk("patterns", p.text) and all(i in ids for i in p.finding_ids) for p in pk.patterns):
            out["patterns"] = []
        if not (chk("note", pk.note_subject + "\n" + pk.note_opening + "\n" + pk.note_asks)):
            out["note"] = None
        for qp in pk.quotes:
            r = by.get(qp.quote_no)
            if not r:
                rej.append({"part": qp.quote_no, "errors": ["unknown quote"]})
                continue
            qids = {x["id"] for x in r["findings"] + r["questions"]}
            lines = {v["line"] for v in r["lines"]}
            e = []
            for p in qp.points:
                e += check_text(p.text, ok, qids, docs, sections, lines)
                e += [f"point cites {i}, which is not on this quote" for i in p.finding_ids if i not in qids]
            if e:
                rej.append({"part": qp.quote_no, "errors": e})
            else:
                out["points"][qp.quote_no] = [p.model_dump() for p in qp.points]
        out["rejected"] = rej
        missing = [r["quote_no"] for r in results if (r["findings"] or r["questions"]) and r["quote_no"] not in out["points"]]
        if not missing and not rej:
            break
        feedback = "\n\nYour previous answer was rejected for these reasons. Fix them and return the full answer again:\n" + "\n".join(
            f"{x['part']}: {'; '.join(x['errors'])}" for x in rej) + (f"\nMissing talking points for: {', '.join(missing)}" if missing else "")
    out["attempts"] = attempt + 1
    return out, usage
