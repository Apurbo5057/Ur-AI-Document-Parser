"""Normalization of Japanese financial-statement text.

Everything here is pure string logic, so every reader (PDF text layer, a VLM,
a human) goes through the same rules before checking or scoring.
"""
from __future__ import annotations

import calendar
import re
import unicodedata

# After NFKC, the full-width dash "－" becomes "-". All of these mean "nil" (no amount).
NIL_TOKENS = {"-", "‐", "‒", "–", "—", "―", "−", "ー"}
NEG_PREFIXES = ("△", "▲", "▵", "▴", "∆", "Δ", "-", "−")  # Japanese filings write negatives as △ (sometimes ▲)
_AMOUNT = re.compile(r"^(?:\d{1,3}(?:,\d{3})+|\d+)$")
# Footnote markers printed next to amounts (①…⑳, ㉑…, ⑴…⒇, ※1). NFKC turns ① into "1", so "① 715"
# would silently become 1,715: they are taken out first and kept as notes.
_NOTE = re.compile(r"[①-⒇⓪㉑-㉟㊱-㊿]|※\d*")
_DATE = re.compile(r"(\d{4})年(\d{1,2})月(\d{1,2})日")
# Chinese forms a document VLM trained mostly on Chinese writes for Japanese characters (Kaggle runs 3 and 5:
# 連結貸借對照表, 单位); folded only for comparison and parsing, the reader's text is kept as it was.
_VARIANTS = str.maketrans({"单": "単", "對": "対", "对": "対", "·": "・"})
ERAS = {"明治": 1868, "大正": 1912, "昭和": 1926, "平成": 1989, "令和": 2019}
_ERA_DATE = re.compile(r"(明治|大正|昭和|平成|令和)?(?<!\d)(元|\d{1,2})年(\d{1,2})月(?:(\d{1,2})日)?")
_MONTH = re.compile(r"(?<!\d)(\d{4})年(\d{1,2})月(?!\d)")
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
    ("セグメント", "segment_information"),
]
BALANCE_SHEETS = {kind for _, kind in STATEMENTS if "balance_sheet" in kind or "financial_position" in kind}


def nfkc(s: str) -> str:
    return unicodedata.normalize("NFKC", s)


def squeeze(s: str) -> str:
    """NFKC + drop all whitespace (Japanese labels never need inner spaces) + fold Chinese variant forms."""
    return re.sub(r"\s+", "", nfkc(s)).translate(_VARIANTS)


def parse_amount(text: str) -> dict | None:
    """Parse one displayed amount; return None if `text` is not an amount.

    '2,002,429' -> 2002429 | '△2,979' -> -2979 | '△0' -> 0 (negative=True)
    '－' -> nil (no amount, which is different from zero) | '① 715' -> 715 with notes ['①']
    """
    body, notes = split_notes(text)
    t = squeeze(body)
    if not t:
        return None
    extra = {"notes": notes} if notes else {}
    if t in NIL_TOKENS:
        return {"text": text, "value": None, "nil": True, "negative": False, **extra}
    neg = False
    if t.startswith("(") and t.endswith(")"):
        neg, t = True, t[1:-1]
    elif t[0] in NEG_PREFIXES and len(t) > 1:
        neg, t = True, t[1:]
    if not _AMOUNT.match(t):
        return None
    v = int(t.replace(",", ""))
    return {"text": text, "value": -v if neg else v, "nil": False, "negative": neg, **extra}


def split_notes(text: str) -> tuple[str, list[str]]:
    """'① 715' -> ('715', ['①']): footnote markers are not digits."""
    return _NOTE.sub("", text), _NOTE.findall(text)


def format_amount(value: int | None, negative: bool = False) -> str:
    """Inverse of parse_amount, in the filing's own style."""
    if value is None:
        return "－"
    sign = "△" if (value < 0 or negative) else ""
    return f"{sign}{abs(value):,}"


def parse_date(text: str, era: str | None = None) -> str | None:
    """'2025年3月31日' -> '2025-03-31'. Also: era years ('明治15年12月', or '16年12月' with era='明治'),
    month-only headings (-> the month end, as in 年月末) and periods ('自 … 至 2023年3月31日' -> the end)."""
    t = squeeze(text)
    if "至" in t:
        t = t[t.index("至") + 1:]
    if m := _DATE.search(t):
        return _ymd(int(m[1]), int(m[2]), int(m[3]))
    if (m := _ERA_DATE.search(t)) and (m[1] or era):
        year = ERAS[m[1] or era] + (1 if m[2] == "元" else int(m[2])) - 1
        return _ymd(year, int(m[3]), int(m[4]) if m[4] else None)
    if m := _MONTH.search(t):
        return _ymd(int(m[1]), int(m[2]), None)
    return None


def _ymd(year: int, month: int, day: int | None) -> str | None:
    if not 1 <= month <= 12:
        return None
    return f"{year:04d}-{month:02d}-{day or calendar.monthrange(year, month)[1]:02d}"


def era_of(text: str) -> str | None:
    """'明治15年12月' -> '明治', so that the next heading '16年12月' can inherit it."""
    m = re.search("|".join(ERAS), squeeze(text))
    return m[0] if m else None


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
