"""TEDS (Zhong et al., 2020): tree-edit-distance similarity between two HTML tables.

Included for comparability with OmniDocBench-style reporting, and to show what it
misses: one wrong digit in one cell costs about 1/N of the score. Needs `pip install apted`.
"""
from __future__ import annotations

from apted import APTED, Config

from .normalize import squeeze


class _Node:
    def __init__(self, tag: str, text: str = "", children: list | None = None):
        self.tag, self.text, self.children = tag, text, children or []


def _levenshtein(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


class _Cost(Config):
    def rename(self, n1, n2):
        if n1.tag != n2.tag:
            return 1.0
        if n1.tag == "td" and (n1.text or n2.text):
            return _levenshtein(n1.text, n2.text) / max(len(n1.text), len(n2.text))
        return 0.0

    def children(self, node):
        return node.children


def _tree(table: dict) -> tuple[_Node, int]:
    cols = table["columns"]
    trs = [_Node("tr", children=[_Node("td")] + [_Node("td", squeeze(c.get("header_raw") or "")) for c in cols])]
    for r in table["rows"]:
        tds = [_Node("td", squeeze(r["label"]))]
        tds += [_Node("td", squeeze(r["cells"][c["id"]]["text"]) if c["id"] in r["cells"] else "") for c in cols]
        trs.append(_Node("tr", children=tds))
    root = _Node("table", children=trs)
    return root, 1 + sum(1 + len(tr.children) for tr in trs)


def teds(pred: dict, gold: dict) -> float:
    tp, n_p = _tree(pred)
    tg, n_g = _tree(gold)
    return 1.0 - APTED(tp, tg, _Cost()).compute_edit_distance() / max(n_p, n_g)
