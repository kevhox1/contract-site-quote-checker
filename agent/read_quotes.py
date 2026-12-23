"""Step 2: Claude reads each site quote into line items. Code checks every number against the quote's text."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import BaseModel, Field

from .common import BETAS, MODEL, as_pages, norm, num_in, pages

PROMPT_VERSION = "quotes-v3"


class QLine(BaseModel):
    line: int
    section: str = Field(description="Section heading the line sits under, e.g. D. Release testing")
    code: str = Field(description="Code as printed; empty string if none")
    description: str = Field(description="Description exactly as printed")
    qty: float
    unit_price: float
    amount: float


class QuoteDoc(BaseModel):
    quote_no: str
    revision: str
    lot: str
    product_code: str
    planned_start: str = Field(description="Planned start of manufacture, YYYY-MM-DD")
    quote_date: str = Field(description="YYYY-MM-DD")
    halden_po: str = Field(description="PO number or PO status as printed")
    agreement: str
    site_name: str = Field(description="The contract manufacturer issuing the quote")
    prepared_by: str = Field(description="Name of the person who prepared the quote")
    prepared_by_title: str
    lines: list[QLine] = Field(description="Every priced line, in printed order")
    total: float


SYSTEM = """You read one batch quotation from a contract manufacturer and return it as JSON exactly as printed.
- Copy every priced line in order, with the section heading it sits under. Copy quantities, unit prices and amounts as printed, even if they look wrong. Do not correct arithmetic.
- Copy the code and description as printed. If a line has no code, use an empty string.
- Dates as YYYY-MM-DD."""


def verify(q: QuoteDoc, text: str) -> tuple[dict, list[str]]:
    log = []
    t = norm(text)
    lines = []
    for ln in q.lines:
        row = norm(f"{ln.line} {ln.code} {ln.description} {ln.qty:,.0f} ${ln.unit_price:,.2f} ${ln.amount:,.2f}")
        ok = row in t and ln.qty == int(ln.qty)
        if not ok:
            log.append(f"line {ln.line}: row not found as printed")
        lines.append({**ln.model_dump(), "verified": ok})
    ok_hdr = all(norm(x) in t for x in (q.quote_no, q.lot, q.prepared_by)) and num_in(q.total, t)
    if not ok_hdr:
        log.append("quote number, lot, preparer or total not found in quote text")
    return {**q.model_dump(), "lines": lines, "header_verified": ok_hdr, "dropped": log}, log


def read_quote(cl, p: Path) -> tuple[dict, dict]:
    pgs = pages(p)
    resp = cl.beta.messages.parse(
        model=MODEL, max_tokens=4000, betas=BETAS, fallbacks="default",
        output_config={"effort": "low"}, system=SYSTEM,
        messages=[{"role": "user", "content": as_pages({p.name: pgs})}],
        output_format=QuoteDoc,
    )
    if resp.stop_reason == "refusal" or resp.parsed_output is None:
        raise RuntimeError(f"{p.name}: no usable output ({resp.stop_reason})")
    v, _ = verify(resp.parsed_output, " ".join(pgs))
    v["file"] = p.name
    return v, {"in": resp.usage.input_tokens, "out": resp.usage.output_tokens, "model": resp.model}


def read_all(cl, folder: Path) -> tuple[list[dict], list[dict]]:
    files = sorted(folder.glob("*.pdf"))
    with ThreadPoolExecutor(max_workers=8) as ex:
        res = list(ex.map(lambda p: read_quote(cl, p), files))
    return [r[0] for r in res], [r[1] for r in res]
