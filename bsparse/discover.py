"""Find a table's additive structure from its numbers alone: no labels, indentation,
language or statement-specific rules.

A relation "target = ±a ± b ± ..." over a contiguous block of lines is accepted only
if it holds in every other line at once (for a balance sheet: both periods), within
what rounding can produce. Innermost relations are found first and collapsed into
their target, so nested totals are found bottom-up. Small blocks may carry minus
signs (gross profit = sales - cost of sales), and the same search runs across
columns, because matrix tables such as the statement of changes in equity have
totals in both directions.
"""
from __future__ import annotations

from itertools import product

from .verify import gap_prob


def _cell(v):
    return {"value": 0 if v is None else v, "nil": v is None, "negative": v is not None and v < 0}


def _fits(target: list, block: list[list], signs: tuple, mode: str) -> bool:
    tested = 0
    for c in range(len(target)):
        t = target[c]
        terms = [None if b[c] is None else s * b[c] for b, s in zip(block, signs)]
        if t is None and all(x is None for x in terms):
            continue  # nothing printed in this line
        if t is None or all(x is None for x in terms):
            return False
        present = [x for x in terms if x is not None]
        if gap_prob(t - sum(present), _cell(t), [_cell(x) for x in present], mode) == 0:
            return False
        tested += 1
    return tested > 0


def discover_lines(values: list[list], mode: str = "unknown", max_block: int = 15,
                   max_signed: int = 4) -> list[tuple[int, list[tuple[int, int]]]]:
    """values[i][c] = number or None. Relations between lines i, holding in every position c."""
    active = [i for i, row in enumerate(values) if any(v is not None for v in row)]
    found = []
    k = 1
    while k < len(active):  # totals follow their parts, so inner totals are met before outer ones
        t, hit = active[k], None
        if any(v not in (None, 0) for v in values[t]):
            for size in range(1, min(max_block, k) + 1):
                block = active[k - size:k]
                patterns = ([(1,) + p for p in product((1, -1), repeat=size - 1)]
                            if size <= max_signed else [(1,) * size])
                for signs in patterns:
                    if _fits(values[t], [values[b] for b in block], signs, mode):
                        hit = (size, block, signs)
                        break
                if hit:
                    break
        if hit:
            size, block, signs = hit
            found.append((t, list(zip(block, signs))))
            active = active[:k - size] + active[k:]  # the block is now represented by its total
            k = k - size + 1
        else:
            k += 1
    return found


def discover(table: dict, mode: str = "unknown") -> dict:
    """Relations down the rows (one per total, holding in every column) and across the
    columns (holding in every row), in the same format verify() accepts."""
    cols = [c["id"] for c in table["columns"]]
    rows = table["rows"]
    grid = [[r["cells"][c]["value"] if c in r["cells"] and not r["cells"][c]["nil"] else None
             for c in cols] for r in rows]
    vertical = [{"type": "discovered", "target": rows[t]["id"], "terms": [rows[i]["id"] for i, _ in terms],
                 "signs": [s for _, s in terms],
                 "explain": f"{rows[t]['label'] or rows[t]['id']} = " + " ".join(
                     ("+ " if s > 0 else "- ") + (rows[i]["label"] or rows[i]["id"]) for i, s in terms)}
                for t, terms in discover_lines(grid, mode)]
    transposed = [list(col) for col in zip(*grid)] if grid else []
    horizontal = [{"type": "discovered_across", "target": cols[t], "terms": [cols[i] for i, _ in terms],
                   "signs": [s for _, s in terms]}
                  for t, terms in discover_lines(transposed, mode)]
    return {"vertical": vertical, "horizontal": horizontal}
