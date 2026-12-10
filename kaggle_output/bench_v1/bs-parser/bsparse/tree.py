"""Turn flat rows into a typed hierarchy.

Row kinds
  section      header row without values (資産の部, 流動資産, ...)
  item         ordinary line item
  total        closes a section (流動資産合計 closes 流動資産)
  adjustment   sits under a gross item (減価償却累計額 under 建物及び構築物)
  net          X（純額）= gross X + adjustments
  grand_total  sums top-level sections (負債純資産合計)

Parents come from indentation when the reader kept it (PDF text layer, Nebula-style
Markdown) and from the labels themselves when it did not (many VLM HTML tables).
"""
from __future__ import annotations

import re

from .glossary import label_en
from .normalize import squeeze

TOTAL_RE = re.compile(r"(合計|小計)$")
NET_RE = re.compile(r"^(.+)\(純額\)$")  # labels are NFKC-squeezed first, so （） -> ()
CONTRA_RE = re.compile(r"(減価償却累計額|減損損失累計額|償却累計額|貸倒引当金)")


def section_base(label: str) -> str:
    return re.sub(r"の部$", "", squeeze(label))


def _parents_from_levels(rows: list[dict]) -> None:
    stack: list[dict] = []
    byid = {}
    for r in rows:
        while stack and stack[-1]["level"] >= r["level"]:
            stack.pop()
        r["parent"] = stack[-1]["id"] if stack else None
        stack.append(r)
        byid[r["id"]] = r
        p, lbl = byid.get(r["parent"]), squeeze(r["label"])
        if not r["cells"]:
            r["kind"] = "section"
        elif TOTAL_RE.search(lbl):
            r["kind"] = "total"
        elif p is not None and p["kind"] == "item":
            r["kind"] = "net" if NET_RE.match(lbl) else "adjustment"
        else:
            r["kind"] = "item"


def _parents_from_labels(rows: list[dict]) -> None:
    open_sections: list[dict] = []
    for r in rows:
        lbl = squeeze(r["label"])
        if not r["cells"]:
            r["kind"], r["parent"] = "section", (open_sections[-1]["id"] if open_sections else None)
            open_sections.append(r)
        elif TOTAL_RE.search(lbl):
            base = TOTAL_RE.sub("", lbl)
            target = next((s for s in reversed(open_sections) if section_base(s["label"]) == base), None)
            if target is None and open_sections and base != "負債純資産":
                target = open_sections[-1]
            if target is not None:
                while open_sections and open_sections[-1] is not target:
                    open_sections.pop()
                open_sections.pop()
            r["kind"], r["parent"] = "total", (target["id"] if target else None)
        else:
            r["kind"], r["parent"] = "item", (open_sections[-1]["id"] if open_sections else None)


def _attach_nets(rows: list[dict], warnings: list[str]) -> None:
    byid = {r["id"]: r for r in rows}
    for i, r in enumerate(rows):
        m = NET_RE.match(squeeze(r["label"]))
        if not m or r["kind"] in ("section", "total"):
            continue
        p = byid.get(r["parent"])
        if p is not None and p["kind"] == "item":  # already indented under its gross row
            r["kind"], r["net_of"] = "net", p["id"]
            if squeeze(p["label"]) != m[1]:
                warnings.append(f"net row '{r['label']}' sits under '{p['label']}'")
            continue
        for j in range(i - 1, -1, -1):  # same-level layout: look back for gross row X
            g = rows[j]
            if g["kind"] in ("section", "total"):
                break
            if g["parent"] == r["parent"] and squeeze(g["label"]) == m[1]:
                for k in range(j + 1, i):
                    rows[k]["parent"], rows[k]["kind"] = g["id"], "adjustment"
                r["parent"], r["kind"], r["net_of"] = g["id"], "net", g["id"]
                break
    for r in rows:
        if r["kind"] == "adjustment":
            r["adjusts"] = r["parent"]


def _link_totals(rows: list[dict], warnings: list[str]) -> None:
    byid = {r["id"]: r for r in rows}
    top_totals: list[str] = []
    for r in rows:
        if r["kind"] != "total":
            continue
        p = byid.get(r["parent"])
        if p is not None and p["kind"] == "section":
            r["total_of"] = p["id"]
            if section_base(p["label"]) + "合計" != squeeze(r["label"]):
                warnings.append(f"total '{r['label']}' closes section '{p['label']}'")
            if p["parent"] is None and section_base(p["label"]) != "資産":
                top_totals.append(r["id"])
        else:
            r["kind"], r["sum_of"] = "grand_total", top_totals
            top_totals = []


def build(table: dict, use_levels: bool | None = None) -> dict:
    """Add id, parent, kind, relations (total_of / net_of / adjusts / sum_of), path, label_en."""
    rows, warnings = table["rows"], table.setdefault("warnings", [])
    if use_levels is None:
        use_levels = all(r.get("level") is not None for r in rows)
    for i, r in enumerate(rows, 1):
        r["id"] = f"r{i:02d}"
        for key in ("parent", "kind", "total_of", "net_of", "adjusts", "sum_of"):
            r.pop(key, None)
    (_parents_from_levels if use_levels else _parents_from_labels)(rows)
    _attach_nets(rows, warnings)
    _link_totals(rows, warnings)
    byid = {r["id"]: r for r in rows}
    for r in rows:
        chain, p = [r["label"]], r["parent"]
        while p:
            chain.append(byid[p]["label"])
            p = byid[p]["parent"]
        r["path"] = "/".join(squeeze(x) for x in reversed(chain))
        r["label_en"] = label_en(r["label"])
    table["structure_from"] = "indentation" if use_levels else "labels"
    return table
