from __future__ import annotations

import os
import re
from pathlib import Path

import anthropic
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
MODEL = os.environ.get("QC_MODEL", "claude-opus-5-5")
BETAS = ["server-side-fallback-2026-07-01"]
KEY_FILES = [ROOT / ".env", ROOT.parents[2] / "chassi-open-role" / "contract-to-cash-agent" / ".env"]


def client() -> anthropic.Anthropic:
    if not os.environ.get("ANTHROPIC_API_KEY"):
        for env in KEY_FILES:
            if env.exists():
                for line in env.read_text().splitlines():
                    if line.startswith("ANTHROPIC_API_KEY="):
                        os.environ["ANTHROPIC_API_KEY"] = line.split("=", 1)[1].strip()
                break
    return anthropic.Anthropic()


def pages(p: Path) -> list[str]:
    return [pg.extract_text() or "" for pg in PdfReader(p).pages]


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.replace("\u00a0", " ")).strip()


def nums(s: str) -> list[float]:
    return [float(x.replace(",", "")) for x in re.findall(r"\d[\d,]*\.?\d*", s)]


def num_in(v: float, s: str) -> bool:
    return any(abs(x - v) < 1e-6 for x in nums(s))


def money(x: float) -> float:
    return round(x + 1e-9, 2)


def as_pages(files: dict[str, list[str]]) -> str:
    parts = []
    for fn, pgs in files.items():
        for i, p in enumerate(pgs, start=1):
            parts.append(f'<page file="{fn}" page="{i}">\n{p}\n</page>')
    return "\n\n".join(parts)
