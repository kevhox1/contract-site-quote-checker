"""Step 1: Claude reads the agreement, amendment, testing protocols and reports into rules.
Every rule carries a word-for-word quote with file and page. Code checks each quote on its page
and each number inside its quote; anything that fails is dropped and logged.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from .common import BETAS, MODEL, as_pages, norm, num_in, pages

PROMPT_VERSION = "rules-v3"


class Cite(BaseModel):
    quote: str = Field(description="Exact text copied word for word from one page")
    file: str
    page: int


class Num(Cite):
    value: float = Field(description="The number, which must appear inside the quote")


class Rate(BaseModel):
    code: str
    name: str
    unit: str = Field(description="Unit as printed, e.g. per lot")
    price: Num


class PriceChange(BaseModel):
    code: str
    price: Num
    effective: str = Field(description="YYYY-MM-DD")
    cite: Cite = Field(description="The sentence giving the effective date")


class ProductRules(BaseModel):
    product_code: str
    product_name: str
    protocol: str = Field(description="Protocol number, e.g. TP-0412")
    every_lot_codes: list[str] = Field(description="Schedule A codes of the tests the protocol requires on every lot")
    release_rule: Cite
    dissolution_routine_stages: Num = Field(description="Stages tested on every lot when Stage 1 passes")
    dissolution_rule: Cite
    cu_every_lot: bool = Field(description="True if the protocol requires content uniformity by HPLC on every lot")
    cu_first_n_after_change: Optional[Num] = Field(default=None, description="If content uniformity is conditional: how many commercial lots after an approved process change need it")
    cu_validation_required: bool
    cu_rule: Cite
    micro_every_nth: Num = Field(description="Skip-lot frequency for commercial lots")
    micro_after_change: bool = Field(description="True if the first commercial lot after an approved process change must be tested")
    micro_validation_required: bool
    micro_rule: Cite
    pv_only_designated_batches: bool
    pv_rule: Cite
    other_tests_rule: Cite = Field(description="What the protocol says about tests it does not list")


class Rules(BaseModel):
    rate_card: list[Rate] = Field(description="Schedule A as written")
    price_changes: list[PriceChange] = Field(default_factory=list)
    price_term: Cite = Field(description="How long prices are fixed and how they may change")
    price_fixed_through: str = Field(description="YYYY-MM-DD, the last day prices are fixed")
    price_date_rule: Cite = Field(description="Which date decides the price that applies to a lot")
    handling_pct: Num
    materials_rule: Cite
    expedite_pct: Num
    expedite_needs_written_request: bool
    expedite_rule: Cite
    retest_rule: Cite
    retest_free_when: list[str] = Field(description="Root-cause parties for which investigations and retests are free, as written")
    retest_chargeable_when: list[str] = Field(description="Root-cause parties for which the Schedule A rate may be charged, as written")
    review_days: Num = Field(description="Days Halden has to approve a quote or ask for a revised one")
    review_rule: Cite
    precedence_rule: Cite = Field(description="What governs when the agreement and a protocol conflict")
    pv_report_cite: Cite = Field(description="The line in the PV summary saying the process is validated")
    products: list[ProductRules]
    notes: list[str] = Field(default_factory=list, description="Conflicts or doubts, one sentence each")


SYSTEM = """You are an external manufacturing analyst for a consumer health company. You read a contract manufacturer's manufacturing and supply agreement, its amendments, the approved testing protocol for each product and the process validation summary. You return the rules that decide what the site may charge for each lot, as JSON.

Rules for reading:
- Use only signed documents for prices. A document is signed if its signature block shows "/s/".
- rate_card holds Schedule A as written. Price changes in an amendment go in price_changes with their effective date.
- Read numbers as written: "every 10th commercial lot" is 10; "the first 3 commercial lots" is 3; "Stage 1" means 1 routine stage; "5%" is 5.
- every_lot_codes: map each test the protocol requires on every lot to its Schedule A code. Do not include tests the protocol makes conditional. Weight variation is an in-process test with no Schedule A code; leave it out.
- A process validation protocol names lots and a change control; it sets no prices.
- Every quote is copied word for word from the stated file and page (pages start at 1). Never paraphrase or join text from different places. Quote one or two full sentences that state the rule. A quote that is not found exactly is thrown away.
- The number in a value field must appear inside its quote.
- Never infer a rule that is not written. Put conflicts or doubts in notes."""


HEAD = re.compile(r"(?:^|\s)(\d{1,2})\. ([A-Z][a-z]+(?:,? [a-z]+){0,5})(?= [A-Z])|((?:Exhibit|Schedule) [A-Z]): ([A-Z][a-z]+(?: [a-z]+){0,3})")


def section(page: str, quote: str) -> str | None:
    i = page.find(quote)
    best = None
    for m in HEAD.finditer(page[:i + 1 if i >= 0 else 0]):
        best = f"Section {m.group(1)} ({m.group(2)})" if m.group(1) else f"{m.group(3)} ({m.group(4)})"
    return best


def verify(r: Rules, texts: dict[str, list[str]]) -> tuple[dict, list[str]]:
    log: list[str] = []
    np = {fn: [norm(p) for p in pgs] for fn, pgs in texts.items()}

    def ok(c: Cite | None, label: str) -> dict | None:
        if c is None:
            return None
        pg = np.get(c.file)
        if not pg or not (1 <= c.page <= len(pg)) or norm(c.quote) not in pg[c.page - 1]:
            log.append(f"{label}: quote not found on {c.file} p.{c.page}")
            return None
        if isinstance(c, Num) and not num_in(c.value, c.quote):
            log.append(f"{label}: {c.value} not inside its quote")
            return None
        out = c.model_dump()
        out["section"] = section(pg[c.page - 1], norm(c.quote))
        return out

    out = {"prompt_version": PROMPT_VERSION, "notes": r.notes, "rate_card": {}, "price_changes": []}
    for x in r.rate_card:
        v = ok(x.price, f"rate {x.code}")
        if v:
            out["rate_card"][x.code] = {"name": x.name, "unit": x.unit, "price": v}
    for x in r.price_changes:
        v, c = ok(x.price, f"price change {x.code}"), ok(x.cite, f"price change {x.code} effective")
        signed = "/s/" in " ".join(texts.get(x.price.file, []))
        if v and c and signed:
            out["price_changes"].append({"code": x.code, "price": v, "effective": x.effective, "cite": c})
        elif v and c:
            log.append(f"price change {x.code} is in an unsigned document; ignored")
    for k in ["price_term", "price_date_rule", "materials_rule", "expedite_rule", "retest_rule", "review_rule", "precedence_rule", "pv_report_cite"]:
        out[k] = ok(getattr(r, k), k)
    for k in ["handling_pct", "expedite_pct", "review_days"]:
        out[k] = ok(getattr(r, k), k)
    yr = r.price_fixed_through[:4]
    out["price_fixed_through"] = r.price_fixed_through if out["price_term"] and yr in out["price_term"]["quote"] else None
    out["expedite_needs_written_request"] = r.expedite_needs_written_request if out["expedite_rule"] else None
    rq = out["retest_rule"]["quote"].lower() if out["retest_rule"] else ""
    out["retest_free_when"] = [x for x in r.retest_free_when if x.lower() in rq]
    out["retest_chargeable_when"] = [x for x in r.retest_chargeable_when if x.lower() in rq]
    out["products"] = {}
    for p in r.products:
        d = {"product_name": p.product_name, "protocol": p.protocol}
        for k in ["release_rule", "dissolution_routine_stages", "dissolution_rule", "cu_first_n_after_change", "cu_rule",
                  "micro_every_nth", "micro_rule", "pv_rule", "other_tests_rule"]:
            d[k] = ok(getattr(p, k), f"{p.product_code} {k}")
        d["every_lot_codes"] = [c for c in p.every_lot_codes if c in out["rate_card"]] if d["release_rule"] else []
        d["cu_validation_required"] = p.cu_validation_required if d["cu_rule"] else None
        d["cu_every_lot"] = p.cu_every_lot if d["cu_rule"] else None
        if d["cu_every_lot"] and "T-CU" in out["rate_card"] and "T-CU" not in d["every_lot_codes"]:
            d["every_lot_codes"].append("T-CU")
        d["micro_after_change"] = p.micro_after_change if d["micro_rule"] else None
        d["micro_validation_required"] = p.micro_validation_required if d["micro_rule"] else None
        d["pv_only_designated_batches"] = p.pv_only_designated_batches if d["pv_rule"] else None
        out["products"][p.product_code] = d
    out["dropped"] = log
    return out, log


def read_rules(cl, docs: Path) -> tuple[dict, dict]:
    texts = {p.name: pages(p) for p in sorted(docs.glob("*.pdf"))}
    resp = cl.beta.messages.parse(
        model=MODEL, max_tokens=16000, betas=BETAS, fallbacks="default",
        output_config={"effort": "high"}, system=SYSTEM,
        messages=[{"role": "user", "content": "Site documents:\n\n" + as_pages(texts)}],
        output_format=Rules,
    )
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise RuntimeError(f"rules: no usable output ({resp.stop_reason})")
    v, _ = verify(resp.parsed_output, texts)
    return v, {"usage": {"in": resp.usage.input_tokens, "out": resp.usage.output_tokens, "model": resp.model}}
