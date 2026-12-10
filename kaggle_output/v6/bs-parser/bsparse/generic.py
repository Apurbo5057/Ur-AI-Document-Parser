"""Pages that are not balance sheets: identities found from the numbers, then checked.

A segment table or a historical ledger has no 合計 rows under value-less headings, so the label rules
in tree.py find nothing to check. Here the identities come from the numbers alone, in both directions:
  down the rows   a line equal to the block of lines right after it (totals printed first, as in
                  連結業務粗利益 / 単体 / 子会社等) or right before it, small blocks with signs allowed
  across columns  a 合計 column, or a segment and its businesses
A relation is accepted only if it holds wherever it can be tested (at least twice when the table has two
or more lines on the other axis), within what rounding can produce, or everywhere but one place when it
holds in three others: a misread breaks the very identity that would catch it, so the relation must still
be found for verify() to flag the place where it fails. The smallest relation wins, pure sums
before signed ones, then the largest total; its block is then represented by that total, so nested
totals are found from the inside out (as in discover.py, but in both reading directions). verify()
then checks every identity with the rounding model the page itself implies.
"""
from __future__ import annotations

from itertools import product

from .normalize import BALANCE_SHEETS
from .verify import gap_prob, relations, verify


def _cell(v):
    return {"value": 0 if v is None else v, "nil": v is None, "negative": v is not None and v < 0}


def _fit(target: list, block: list[list], signs: tuple, mode: str) -> tuple[int, int]:
    """(positions where target = sum(sign * block) holds, positions where it fails); stops at 2 failures."""
    ok = bad = 0
    for c, t in enumerate(target):
        terms = [None if b[c] is None else s * b[c] for b, s in zip(block, signs)]
        if t is None and all(x is None for x in terms):
            continue  # nothing printed here
        present = [x for x in terms if x is not None]
        if t is None or not present or gap_prob(t - sum(present), _cell(t), [_cell(x) for x in present], mode) == 0:
            bad += 1
            if bad > 1:
                break
        else:
            ok += 1
    return ok, bad


def find_lines(values: list[list], mode: str = "unknown", max_block: int = 15,
               max_signed: int = 4) -> list[tuple[int, list[tuple[int, int]]]]:
    """values[i][c] = number or None (nil). Relations between lines i that hold at every position c."""
    need = min(2, max((len(v) for v in values), default=0))
    size_of = [sum(abs(v) for v in row if v) for row in values]
    active = [i for i, row in enumerate(values) if any(v is not None for v in row)]
    found = []
    while True:
        best = None
        for size in range(1, max_block + 1):
            cands = []
            for k, t in enumerate(active):
                if not size_of[t]:
                    continue
                for block in (active[k + 1:k + 1 + size], active[max(0, k - size):k]):   # parts after / before
                    if len(block) != size:
                        continue
                    patterns = [(1,) * size] + ([p for p in product((1, -1), repeat=size) if -1 in p]
                                                if size <= max_signed else [])
                    for signs in patterns:
                        ok, bad = _fit(values[t], [values[b] for b in block], signs, mode)
                        # one misread breaks the very identity that would catch it: accept a relation that
                        # fails in one place when it holds in 3 others; verify() then flags that place
                        if (bad == 0 and ok >= need) or (bad == 1 and ok >= 3):
                            cands.append((bad == 0, all(s > 0 for s in signs), size_of[t], -k, t, block, signs))
                            break
            if cands:
                best = max(cands)   # exact fits, pure sums, the largest total, the earliest line
                break
        if best is None:
            return found
        *_, t, block, signs = best
        found.append((t, list(zip(block, signs))))
        active = [i for i in active if i not in block]   # the block is now represented by its total


def _explain(target: str, terms: list[tuple[str, int]]) -> str:
    parts = [("" if n == 0 and s > 0 else "- " if s < 0 else "+ ") + name for n, (name, s) in enumerate(terms)]
    return f"{target} = " + " ".join(parts)


def find(table: dict, mode: str = "unknown") -> dict:
    """Relations down the rows and across the columns, in the format verify() accepts."""
    cols, rows = table["columns"], table["rows"]
    grid = [[r["cells"][c["id"]]["value"] if c["id"] in r["cells"] and not r["cells"][c["id"]]["nil"] else None
             for c in cols] for r in rows]
    name = {r["id"]: r["label"] for r in rows} | {c["id"]: c.get("header_raw") or c["id"] for c in cols}

    def rel(kind, target, terms):
        return {"type": kind, "target": target, "terms": [t for t, _ in terms], "signs": [s for _, s in terms],
                "explain": _explain(name[target], [(name[t], s) for t, s in terms])}
    down = [rel("discovered", rows[t]["id"], [(rows[i]["id"], s) for i, s in terms])
            for t, terms in find_lines(grid, mode)]
    across = [rel("discovered_across", cols[t]["id"], [(cols[i]["id"], s) for i, s in terms])
              for t, terms in find_lines([list(c) for c in zip(*grid)], mode)] if grid else []
    return {"rows": down, "columns": across}


def check(table: dict, mode: str | None = None) -> dict:
    """Balance sheets keep the label rules of tree.py; any other page is checked with identities
    found from its own numbers."""
    statement = table["meta"].get("statement")
    if statement in BALANCE_SHEETS or (statement is None and relations(table)):
        return verify(table, mode)
    found = find(table)
    report = verify(table, mode, rels=found["rows"], across=found["columns"])
    # totals printed above their parts mean the rows are nested; the numbers cannot tell which lines are
    # children (単体, 子会社等) and which are siblings that also add up (経費 + 純益), so without indentation
    # from the reader the hierarchy is unchecked and the page cannot be called verified (Kaggle run 5)
    order = {r["id"]: i for i, r in enumerate(table["rows"])}
    above = [x for x in found["rows"] if all(order[t] > order[x["target"]] for t in x["terms"])]
    if above and table.get("structure_from") != "indentation":
        report["checks"].append({"id": "structure:hierarchy", "status": "warn",
                                 "explain": f"{len(above)} totals are printed above their parts, but the reader "
                                            "kept no indentation: the row hierarchy is not checked"})
        counts = report["summary"]["structure"]
        counts["warn"] = counts.get("warn", 0) + 1
        if report["verdict"] == "verified":
            report["verdict"] = "checks_pass_hierarchy_unknown"
    return report
