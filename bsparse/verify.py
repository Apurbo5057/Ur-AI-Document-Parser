"""Checks that need no answer key: the page's own arithmetic, signs, headers and structure.

Rounding model. Every printed figure (including each total) is the exact yen amount
cut ('truncate', 千円未満切捨て) or rounded half-up ('round', 四捨五入) to the display
unit, independently. So `printed total - sum(printed terms)` is a small integer whose
exact distribution follows from the Irwin-Hall distribution (sum of uniform
fractions). With n_pos positive and n_neg negative terms under truncation, the gap is
always in [-n_neg, n_pos - 1]. The page's own gaps tell us which mode it uses; after
that, any gap the mode cannot produce is an error.
"""
from __future__ import annotations

from collections import defaultdict
from fractions import Fraction
from functools import lru_cache
from math import comb, factorial, floor, log

from .normalize import BALANCE_SHEETS, squeeze
from .tree import CONTRA_RE

MODES = ("exact", "truncate", "round")


@lru_cache(maxsize=None)
def _irwin_hall_cdf(x: Fraction, n: int) -> Fraction:
    if x <= 0:
        return Fraction(0)
    if x >= n:
        return Fraction(1)
    s = sum(Fraction((-1) ** k * comb(n, k)) * (x - k) ** n for k in range(floor(x) + 1))
    return s / factorial(n)


@lru_cache(maxsize=None)
def gap_pmf(k: int, n_pos: int, n_neg: int, mode: str) -> float:
    """P(printed total - sum(printed terms) == k) for a positive total."""
    n = n_pos + n_neg
    if mode == "exact" or n == 0:
        return 1.0 if k == 0 else 0.0
    if mode == "truncate":
        lo, hi = Fraction(k + n_neg), Fraction(k + n_neg + 1)
    elif mode == "round":
        lo, hi = Fraction(2 * k + n - 1, 2), Fraction(2 * k + n + 1, 2)
    else:
        raise ValueError(mode)
    return float(_irwin_hall_cdf(hi, n) - _irwin_hall_cdf(lo, n))


def _sign_counts(cells: list[dict]) -> tuple[int, int]:
    pos = neg = 0
    for c in cells:
        if c["nil"]:
            continue
        if c["value"] < 0 or (c["value"] == 0 and c["negative"]):
            neg += 1
        else:
            pos += 1
    return pos, neg


def gap_prob(gap: int, total: dict, terms: list[dict], mode: str) -> float:
    pos, neg = _sign_counts(terms)
    tv = 0 if total["nil"] else total["value"]
    if tv < 0 or (tv == 0 and total["negative"]):  # mirror a negative total
        gap, pos, neg = -gap, neg, pos
    if mode in MODES:
        return gap_pmf(gap, pos, neg, mode)
    if mode == "naive_tolerance":  # common shortcut: |gap| <= number of terms
        return 1.0 if abs(gap) <= pos + neg else 0.0
    if mode == "unknown":
        return max(gap_pmf(gap, pos, neg, "truncate"), gap_pmf(gap, pos, neg, "round"))
    raise ValueError(mode)


def relations(table: dict) -> list[dict]:
    """Every arithmetic identity the page implies: section sums, nets, grand totals."""
    rows = table["rows"]
    byid = {r["id"]: r for r in rows}
    children = defaultdict(list)
    for r in rows:
        if r["parent"]:
            children[r["parent"]].append(r)
    total_of = {r["total_of"]: r for r in rows if r.get("total_of")}
    net_of = {r["net_of"]: r for r in rows if r.get("net_of")}
    rels = []
    for s in rows:
        if s["kind"] == "section" and s["id"] in total_of:
            T, terms = total_of[s["id"]], []
            for c in children[s["id"]]:
                if c["kind"] == "section" and c["id"] in total_of:
                    terms.append(total_of[c["id"]])
                elif c["kind"] == "item":
                    terms.append(net_of.get(c["id"], c))
            rels.append({"type": "sum", "target": T["id"], "terms": [t["id"] for t in terms],
                         "explain": f"{T['label']} = sum of {s['label']} lines"})
    for g in rows:
        if g["id"] in net_of:
            N = net_of[g["id"]]
            adj = [c for c in children[g["id"]] if c["kind"] == "adjustment"]
            rels.append({"type": "net", "target": N["id"], "terms": [g["id"]] + [a["id"] for a in adj],
                         "explain": f"{N['label']} = {g['label']} + " + " + ".join(a["label"] for a in adj)})
    for G in rows:
        if G["kind"] == "grand_total" and G.get("sum_of"):
            rels.append({"type": "grand", "target": G["id"], "terms": list(G["sum_of"]),
                         "explain": f"{G['label']} = " + " + ".join(byid[i]["label"] for i in G["sum_of"])})
    return rels


def infer_mode(stats: list[tuple[int, int, int]]) -> tuple[str, dict]:
    """Pick the rounding mode that best explains the observed gaps (robust to a few errors)."""
    informative = [s for s in stats if s[1] + s[2] >= 2]
    if len(informative) < 3:
        return "unknown", {}
    eps, floor_p = 0.02, 1e-6
    ll = {m: sum(log((1 - eps) * gap_pmf(k, a, b, m) + eps * floor_p) for k, a, b in stats) for m in MODES}
    return max(ll, key=ll.get), {m: round(v, 2) for m, v in ll.items()}


def _allowed(total: dict, terms: list[dict], mode: str) -> list[int]:
    n = len(terms) + 2
    ok = [k for k in range(-n, n + 1) if gap_prob(k, total, terms, mode) > 0]
    return [min(ok), max(ok)] if ok else []


def _signed(cell: dict | None, sign: int) -> dict | None:
    if cell is None or sign == 1 or cell["nil"]:
        return cell
    v = -cell["value"]
    return {**cell, "value": v, "negative": (not cell["negative"]) if v == 0 else v < 0}


def verify(table: dict, mode: str | None = None, rels: list[dict] | None = None,
           across: list[dict] | None = None) -> dict:
    """Run every check. mode=None infers the rounding mode from the page itself.
    rels=None uses label/indentation relations; pass discover(table)["vertical"] to check
    a table of any type using structure found from its numbers alone. `across` holds
    relations between columns (a 合計 column = sum of segments), checked in every row."""
    rows = table["rows"]
    byid = {r["id"]: r for r in rows}
    cols = [c["id"] for c in table["columns"]]
    rels = relations(table) if rels is None else rels

    # evaluate arithmetic gaps: row relations in every column, column relations in every row
    arith = []

    def evaluate(rel: dict, keys: list[tuple[str, str]], **where) -> None:
        """keys: (row, column) of the total, then of each term."""
        signs = rel.get("signs") or [1] * len(rel["terms"])
        total = byid[keys[0][0]]["cells"].get(keys[0][1])
        terms = [_signed(byid[r]["cells"].get(c), s) for (r, c), s in zip(keys[1:], signs)]
        if total is None and all(t is None for t in terms):
            return  # nothing printed on this line
        check = {"id": f"{rel['type']}:{rel['target']}:{where.get('row') or where['column']}", "type": rel["type"],
                 **where, "target": rel["target"], "terms": rel["terms"], "explain": rel["explain"],
                 "cells": [list(k) for k in keys]}
        if total is None or any(t is None for t in terms):
            check.update(status="skip", reason="missing cell")
        else:
            printed = 0 if total["nil"] else total["value"]
            summed = sum(0 if t["nil"] else t["value"] for t in terms)
            check.update(printed=printed, sum=summed, gap=printed - summed)
            check["_cells"] = (total, terms)
        arith.append(check)

    for rel in rels:
        for col in cols:
            evaluate(rel, [(rel["target"], col)] + [(t, col) for t in rel["terms"]], column=col)
    for rel in across or []:
        for r in rows:
            evaluate(rel, [(r["id"], rel["target"])] + [(r["id"], t) for t in rel["terms"]],
                     column=rel["target"], row=r["id"])

    stats = []
    for c in arith:
        if "gap" in c:
            total, terms = c["_cells"]
            pos, neg = _sign_counts(terms)
            g = c["gap"]
            tv = 0 if total["nil"] else total["value"]
            if tv < 0 or (tv == 0 and total["negative"]):
                g, pos, neg = -g, neg, pos
            stats.append((g, pos, neg))
    inferred, loglik = infer_mode(stats)
    used = mode or inferred
    for c in arith:
        if "gap" in c:
            total, terms = c.pop("_cells")
            p = gap_prob(c["gap"], total, terms, used)
            c.update(p=round(p, 4), allowed=_allowed(total, terms, used), status="pass" if p > 0 else "fail")

    # signs: contra accounts never positive; other assets never negative
    sign = []
    for r in rows:
        lbl = squeeze(r["label"])
        rule = "<=0" if (CONTRA_RE.search(lbl) or "自己株式" in lbl) else (">=0" if r["path"].startswith("資産") else None)
        if rule is None or not r["cells"]:
            continue
        for col, cell in r["cells"].items():
            if cell["nil"]:
                continue
            v = cell["value"]
            bad = v > 0 if rule == "<=0" else (v < 0 or (v == 0 and cell["negative"]))
            sign.append({"id": f"sign:{r['id']}:{col}", "type": "sign", "target": r["id"], "column": col,
                         "rule": rule, "status": "fail" if bad else "pass"})

    # headers: a balance sheet has one period per column; other pages (segment tables) may have
    # their period in the title instead
    meta, columns = table["meta"], table["columns"]
    dates = [c.get("period_end") for c in columns]
    header = [
        {"id": "header:unit", "status": "pass" if meta.get("unit_scale") else "fail", "explain": f"unit = {meta.get('unit_raw')}"},
        {"id": "header:statement", "status": "pass" if meta.get("statement") else "fail", "explain": f"statement = {meta.get('statement')}"},
    ]
    if meta.get("statement") in BALANCE_SHEETS or any(dates):
        header += [
            {"id": "header:period_dates", "status": "pass" if all(dates) else "fail", "explain": f"periods = {dates}"},
            {"id": "header:period_order", "status": "pass" if all(dates) and dates == sorted(dates) and len(set(dates)) == len(dates) else "fail",
             "explain": "columns run oldest to newest"},
        ]
    else:
        header.append({"id": "header:period", "status": "pass" if meta.get("period_end") else "fail",
                       "explain": f"period = {meta.get('period_end')} (from the title: the columns are not periods)"})
    if meta.get("statement") not in BALANCE_SHEETS:
        header.append({"id": "header:columns", "status": "pass" if all(c.get("header_raw") for c in columns) else "fail",
                       "explain": "every number column has a heading"})

    # structure
    structure = []
    for r in rows:
        if r["cells"] and not squeeze(r["label"]):
            structure.append({"id": f"structure:label:{r['id']}", "status": "fail", "target": r["id"],
                              "explain": "a row of numbers without a label"})
        if r["kind"] != "section":
            missing = [c for c in cols if c not in r["cells"]]
            if missing:
                structure.append({"id": f"structure:cells:{r['id']}", "status": "fail", "target": r["id"],
                                  "explain": f"{r['label']}: no value or '－' in {missing}"})
        elif not any(x.get("total_of") == r["id"] for x in rows):
            structure.append({"id": f"structure:open:{r['id']}", "status": "warn", "target": r["id"],
                              "explain": f"section {r['label']} has no total on this page"})

    # coverage: how many arithmetic checks each value cell takes part in
    seen = defaultdict(int)
    for c in arith:
        if c["status"] != "skip":
            for rid, col in c["cells"]:
                seen[(rid, col)] += 1
    value_cells = [(r["id"], col) for r in rows for col, cell in r["cells"].items() if not cell["nil"]]
    covered = sum(1 for vc in value_cells if seen[vc] > 0)

    # localization: cells shared by all failing checks and absent from passing ones
    failing = [c for c in arith if c["status"] == "fail"] + [s for s in sign if s["status"] == "fail"]
    passing = [c for c in arith if c["status"] == "pass"]

    def cells_of(c):
        return {tuple(x) for x in c["cells"]} if "cells" in c else {(c["target"], c["column"])}

    suspects: set = set()
    if failing:
        trusted = set().union(*(cells_of(c) for c in passing)) if passing else set()
        common = set.intersection(*(cells_of(c) for c in failing)) - trusted
        suspects = common or set().union(*(cells_of(c) for c in failing)) - trusted

    def count(xs, status):
        return sum(1 for x in xs if x["status"] == status)

    summary = {name: {s: count(xs, s) for s in ("pass", "fail", "skip", "warn") if count(xs, s)}
               for name, xs in (("arithmetic", arith), ("sign", sign), ("header", header), ("structure", structure))}
    ok = not failing and all(h["status"] == "pass" for h in header) and not any(s["status"] == "fail" for s in structure) \
        and not any(c["status"] == "skip" for c in arith)
    return {
        "rounding": {"mode_used": used, "inferred": inferred, "log_likelihood": loglik},
        "summary": summary,
        "coverage": {"value_cells": len(value_cells), "in_some_check": covered,
                     "ratio": round(covered / len(value_cells), 3) if value_cells else None,
                     "uncovered": [{"row": rid, "column": col, "label": byid[rid]["label"]}
                                   for rid, col in value_cells if seen[(rid, col)] == 0][:30]},
        "verdict": "verified" if ok and covered == len(value_cells) else ("checks_pass_partial_coverage" if ok else "flagged"),
        "suspects": [{"row": rid, "column": col, "label": byid[rid]["label"], "text": byid[rid]["cells"][col]["text"]}
                     for rid, col in sorted(suspects)],
        "checks": arith + sign + header + structure,
    }
