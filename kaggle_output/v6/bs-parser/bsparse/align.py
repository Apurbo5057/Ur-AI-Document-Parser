"""Align two tables; score against an answer key; compare and arbitrate between readers."""
from __future__ import annotations

import copy
from difflib import SequenceMatcher

from .normalize import squeeze
from .verify import relations, verify


def map_columns(a: dict, b: dict) -> dict:
    """a's column id -> b's column id, matched by period end date, else by position."""
    by_date = {c.get("period_end"): c["id"] for c in b["columns"] if c.get("period_end")}
    out = {}
    for i, c in enumerate(a["columns"]):
        if c.get("period_end") in by_date:
            out[c["id"]] = by_date[c["period_end"]]
        elif i < len(b["columns"]):
            out[c["id"]] = b["columns"][i]["id"]
    return out


def align_rows(a: dict, b: dict) -> list[tuple[int, int]]:
    la = [squeeze(r["label"]) for r in a["rows"]]
    lb = [squeeze(r["label"]) for r in b["rows"]]
    pairs = []
    for tag, i1, i2, j1, j2 in SequenceMatcher(a=la, b=lb, autojunk=False).get_opcodes():
        if tag == "equal" or (tag == "replace" and i2 - i1 == j2 - j1):
            pairs += list(zip(range(i1, i2), range(j1, j2)))
    return pairs


def same_cell(c1: dict | None, c2: dict | None) -> bool:
    if c1 is None or c2 is None:
        return c1 is None and c2 is None
    if c1["nil"] or c2["nil"]:
        return c1["nil"] and c2["nil"]
    return c1["value"] == c2["value"] and (c1["value"] != 0 or c1["negative"] == c2["negative"])


def score(pred: dict, gold: dict) -> dict:
    """Strict scoring. A page is exactly right only if every row, parent, value and header matches."""
    P, G = pred["rows"], gold["rows"]
    pairs = align_rows(pred, gold)
    g2p = {gi: pi for pi, gi in pairs}
    p2g_id = {P[pi]["id"]: G[gi]["id"] for pi, gi in pairs}
    cmap = map_columns(gold, pred)
    labels_ok = sum(squeeze(P[pi]["label"]) == squeeze(G[gi]["label"]) for pi, gi in pairs)
    parents_ok = sum(p2g_id.get(P[pi]["parent"]) == G[gi]["parent"] for pi, gi in pairs)
    kinds_ok = sum(P[pi]["kind"] == G[gi]["kind"] for pi, gi in pairs)
    n_cells = n_ok = 0
    errors = []
    for gi, g in enumerate(G):
        for gcol, gcell in g["cells"].items():
            n_cells += 1
            pi = g2p.get(gi)
            pcell = P[pi]["cells"].get(cmap.get(gcol)) if pi is not None else None
            if same_cell(pcell, gcell):
                n_ok += 1
            else:
                errors.append({"label": g["label"], "path": g["path"], "column": gcol,
                               "gold": gcell["text"], "pred": pcell["text"] if pcell else None})
    p2g, gcol_of = dict(pairs), {v: k for k, v in cmap.items()}
    extra = sum(1 for pi, p in enumerate(P) for pcol in p["cells"]
                if p2g.get(pi) is None or gcol_of.get(pcol) not in G[p2g[pi]]["cells"])
    gm, pm = gold["meta"], pred["meta"]
    header = {
        "unit": gm.get("unit_scale") == pm.get("unit_scale"),
        "statement": gm.get("statement") == pm.get("statement"),
        "periods": [c.get("period_end") for c in gold["columns"]] == [c.get("period_end") for c in pred["columns"]],
    }
    if gm.get("period_end"):  # a page whose columns are not periods (segment table): the period from its title
        header["period"] = gm["period_end"] == pm.get("period_end")
    exact = (len(pairs) == len(G) == len(P) and labels_ok == len(G) and parents_ok == len(G)
             and n_ok == n_cells and extra == 0 and all(header.values()))
    return {
        "page_exact_match": exact,
        "rows": {"gold": len(G), "pred": len(P), "aligned": len(pairs)},
        "label_accuracy": round(labels_ok / len(G), 4),
        "parent_accuracy": round(parents_ok / len(G), 4),
        "kind_accuracy": round(kinds_ok / len(G), 4),
        "cell_accuracy": round(n_ok / n_cells, 4) if n_cells else None,
        "cells": {"gold": n_cells, "correct": n_ok, "extra_in_pred": extra},
        "header": header,
        "cell_errors": errors,
    }


def compare(a: dict, b: dict) -> dict:
    """Cell-by-cell agreement between two readings of the same page."""
    pairs = align_rows(a, b)
    cmap = map_columns(a, b)
    agree, disagree = 0, []
    for ia, ib in pairs:
        ra, rb = a["rows"][ia], b["rows"][ib]
        for ca in set(ra["cells"]) | {k for k, v in cmap.items() if v in rb["cells"]}:
            cell_a, cell_b = ra["cells"].get(ca), rb["cells"].get(cmap.get(ca))
            if same_cell(cell_a, cell_b):
                agree += 1
            else:
                disagree.append({"row_a": ra["id"], "row_b": rb["id"], "label": ra["label"], "col_a": ca,
                                 "col_b": cmap.get(ca), "a": cell_a["text"] if cell_a else None,
                                 "b": cell_b["text"] if cell_b else None})
    matched_a, matched_b = {i for i, _ in pairs}, {j for _, j in pairs}
    return {"agree": agree, "disagree": disagree,
            "rows_only_in_a": [r["label"] for i, r in enumerate(a["rows"]) if i not in matched_a],
            "rows_only_in_b": [r["label"] for j, r in enumerate(b["rows"]) if j not in matched_b]}


def _n_fail(report: dict) -> int:
    return sum(1 for c in report["checks"] if c["status"] in ("fail", "skip")
               and c.get("type") in ("sum", "net", "grand", "discovered", "discovered_across", "sign"))


def _components(disagreements: list[dict], table: dict) -> list[list[int]]:
    """Group disagreements that sit in the same arithmetic check (they must be decided together)."""
    parent = list(range(len(disagreements)))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    where = {(d["row_a"], d["col_a"]): i for i, d in enumerate(disagreements)}
    for rel in relations(table):
        for col in {d["col_a"] for d in disagreements}:
            idx = [where[(rid, col)] for rid in [rel["target"]] + rel["terms"] if (rid, col) in where]
            for i in idx[1:]:
                parent[find(i)] = find(idx[0])
    groups: dict[int, list[int]] = {}
    for i in range(len(disagreements)):
        groups.setdefault(find(i), []).append(i)
    return list(groups.values())


def arbitrate(a: dict, b: dict, max_group: int = 10) -> tuple[dict, dict]:
    """Merge two readings of a page. Linked disagreements are decided jointly: every A/B
    combination is checked against the page's arithmetic. A unique best combination is
    applied; ties (e.g. two values swapped within a group) go to a human."""
    merged = copy.deepcopy(a)
    mode = verify(merged)["rounding"]["mode_used"]
    cmp = compare(a, b)
    rows_b = {r["id"]: r for r in b["rows"]}
    decisions = []
    pending = []
    for d in cmp["disagree"]:
        cell_b = rows_b[d["row_b"]]["cells"].get(d["col_b"]) if d["col_b"] else None
        if cell_b is None:
            decisions.append({**d, "decision": "keep_a", "why": "b has no value"})
        else:
            pending.append({**d, "_cell_b": cell_b})

    def apply(table, items):
        t = copy.deepcopy(table)
        rows = {r["id"]: r for r in t["rows"]}
        for d in items:
            old = rows[d["row_a"]]["cells"].get(d["col_a"]) or {}
            rows[d["row_a"]]["cells"][d["col_a"]] = {**d["_cell_b"], "bbox": old.get("bbox")}
        return t

    for group in _components(pending, merged):
        items = [pending[i] for i in group]
        if len(items) > max_group:
            decisions += [{**d, "decision": "unresolved", "why": "too many linked disagreements"} for d in items]
            continue
        results = []
        for mask in range(2 ** len(items)):
            chosen = [d for k, d in enumerate(items) if mask >> k & 1]
            results.append((_n_fail(verify(apply(merged, chosen), mode)), mask))
        best = min(f for f, _ in results)
        winners = [m for f, m in results if f == best]
        resolved = []
        for k, d in enumerate(items):
            bits = {m >> k & 1 for m in winners}
            if len(bits) == 1:
                decision = "take_b" if bits.pop() else "keep_a"
                if decision == "take_b":
                    resolved.append(d)
            else:
                decision = "unresolved"
            decisions.append({**d, "decision": decision, "failed_checks_at_best": best,
                              "equally_good_combinations": len(winners)})
        merged = apply(merged, resolved)
    for d in decisions:
        d.pop("_cell_b", None)
    final = verify(merged, mode)
    return merged, {"agreed_cells": cmp["agree"], "decisions": decisions, "final_verdict": final["verdict"],
                    "needs_human": [d for d in decisions if d["decision"] == "unresolved"]}
