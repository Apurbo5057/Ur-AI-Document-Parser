"""Normalization of Japanese financial-statement text.

Everything here is pure string logic, so every reader (PDF text layer, a VLM,
a human) goes through the same rules before checking or scoring.
"""
from __future__ import annotations

import re
import unicodedata

# After NFKC, the full-width dash "－" becomes "-". All of these mean "nil" (no amount).
NIL_TOKENS = {"-", "‐", "‒", "–", "—", "―", "−", "ー"}
NEG_PREFIXES = ("△", "▲", "▵", "▴", "∆", "Δ", "-", "−")  # Japanese filings write negatives as △ (sometimes ▲)
_AMOUNT = re.compile(r"^(?:\d{1,3}(?:,\d{3})+|\d+)$")
_DATE = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日")
_UNIT = re.compile(r"単位:?(百万円|千円|円)")
UNIT_SCALE = {"円": 1, "千円": 1_000, "百万円": 1_000_000}

STATEMENTS = [  # most specific first
    ("中間連結貸借対照表", "interim_consolidated_balance_sheet"),
    ("四半期連結貸借対照表", "quarterly_consolidated_balance_sheet"),
    ("連結貸借対照表", "consolidated_balance_sheet"),
    ("中間貸借対照表", "interim_balance_sheet"),
    ("四半期貸借対照表", "quarterly_balance_sheet"),
    ("貸借対照表", "balance_sheet"),
    ("連結財政状態計算書", "consolidated_statement_of_financial_position"),
    ("財政状態計算書", "statement_of_financial_position"),
]


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s)


def squeeze(s: str) -> str:
    """NFKC + drop all whitespace. Japanese labels never need inner spaces."""
    return re.sub(r"\s+", "", nfkc(s))


def parse_amount(text: str) -> dict | None:
    """Parse one displayed amount; return None if `text` is not an amount.

    '2,002,429' -> 2002429 | '△2,979' -> -2979 | '△0' -> 0 (negative=True)
    '－' -> nil (no amount, which is different from zero)
    """
    t = squeeze(text)
    if not t:
        return None
    if t in NIL_TOKENS:
        return {"text": text, "value": None, "nil": True, "negative": False}
    neg = False
    if t.startswith("(") and t.endswith(")"):
        neg, t = True, t[1:-1]
    elif t[0] in NEG_PREFIXES and len(t) > 1:
        neg, t = True, t[1:]
    if not _AMOUNT.match(t):
        return None
    v = int(t.replace(",", ""))
    return {"text": text, "value": -v if neg else v, "nil": False, "negative": neg}


def format_amount(value: int | None, negative: bool = False) -> str:
    """Inverse of parse_amount, in the filing's own style."""
    if value is None:
        return "－"
    sign = "△" if (value < 0 or negative) else ""
    return f"{sign}{abs(value):,}"


def parse_date(text: str) -> str | None:
    m = _DATE.search(squeeze(text))
    return f"{int(m[1]):04d}-{int(m[2]):02d}-{int(m[3]):02d}" if m else None


def parse_unit(text: str) -> str | None:
    m = _UNIT.search(squeeze(text))
    return m[1] if m else None


def parse_statement(text: str) -> str | None:
    t = squeeze(text)
    for pattern, kind in STATEMENTS:
        if pattern in t:
            return kind
    return None


def parse_amendment(text: str) -> str | None:
    t = squeeze(text)
    if "訂正後" in t:
        return "after_correction"
    if "訂正前" in t:
        return "before_correction"
    return None


def period_role(text: str) -> str | None:
    t = squeeze(text)
    if t.startswith("前") or "前連結" in t or "前事業" in t:
        return "prior"
    if t.startswith("当") or "当連結" in t or "当事業" in t or "当中間" in t:
        return "current"
    return None
