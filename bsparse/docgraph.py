"""One representation for every page type: a grounded, typed graph with checkable constraints.

Node        an element on the page (heading, cell, row header, bar, box, form field, line item...)
            with its text, numeric value if any, and provenance (page, bbox, reader).
Edge        a typed relation, optionally labelled:
            parent_of, in_row, in_column, next, flows_to ("できる"), oversees, assists,
            key_value, member_of, covers, refers_to ...
Constraint  something the page must satisfy, checked without an answer key:
            sum     value(target) = Σ weight·value(term)  (tables, waterfalls, receipts; the same
                    shape as XBRL calculation arcs), judged with the exact rounding model
            count   value(target) = number of edges of a type into it ("2点")
            tree    edges of a type form a single-rooted tree (org charts, section hierarchy)
            exits   every node of a type has >= 2 outgoing edges of a type, all labelled, labels distinct
            reach   every node is reachable from the start node along edges of a type
Views (Markdown table, mermaid) are generated from the graph; the graph is the source of truth.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

from .verify import gap_prob


@dataclass
class Node:
    id: str
    type: str
    text: str = ""
    value: float | None = None
    page: int | None = None
    bbox: list | None = None
    reader: str | None = None
    attrs: dict = field(default_factory=dict)


@dataclass
class Edge:
    src: str
    dst: str
    type: str
    label: str | None = None


@dataclass
class Constraint:
    kind: str
    target: str | None = None
    terms: list = field(default_factory=list)
    weights: list = field(default_factory=list)
    node_type: str | None = None
    edge_type: str | None = None
    start: str | None = None
    rounding: str = "exact"
    note: str = ""


def _cell(v):
    return {"value": 0 if v is None else v, "nil": v is None, "negative": v is not None and v < 0}


class DocGraph:
    def __init__(self, kind: str):
        self.kind, self.nodes, self.edges, self.constraints = kind, {}, [], []

    def node(self, id: str, type: str, text: str = "", value=None, **kw) -> str:
        self.nodes[id] = Node(id, type, text, value, **kw)
        return id

    def edge(self, src: str, dst: str, type: str, label: str | None = None) -> None:
        self.edges.append(Edge(src, dst, type, label))

    def require(self, kind: str, **kw) -> None:
        self.constraints.append(Constraint(kind, **kw))

    def out(self, nid: str, etype: str | None = None) -> list[Edge]:
        return [e for e in self.edges if e.src == nid and (etype is None or e.type == etype)]

    def into(self, nid: str, etype: str | None = None) -> list[Edge]:
        return [e for e in self.edges if e.dst == nid and (etype is None or e.type == etype)]

    # ---- checks -------------------------------------------------------------------------
    def check(self) -> list[dict]:
        results = []
        for c in self.constraints:
            ok, detail = getattr(self, f"_check_{c.kind}")(c)
            results.append({"kind": c.kind, "target": c.target, "note": c.note, "ok": ok, "detail": detail})
        return results

    def _check_sum(self, c):
        t = self.nodes[c.target].value
        w = c.weights or [1] * len(c.terms)
        terms = [wi * self.nodes[x].value for wi, x in zip(w, c.terms) if self.nodes[x].value is not None]
        gap = t - sum(terms)
        return gap_prob(gap, _cell(t), [_cell(v) for v in terms], c.rounding) > 0, {"printed": t, "sum": sum(terms), "gap": gap}

    def _check_count(self, c):
        n = len(self.into(c.target, c.edge_type))
        printed = self.nodes[c.target].attrs.get("count", self.nodes[c.target].value)
        return printed == n, {"printed": printed, "edges": n}

    def _check_tree(self, c):
        es = [e for e in self.edges if e.type == c.edge_type]
        members = {e.src for e in es} | {e.dst for e in es}
        indeg = {m: sum(1 for e in es if e.dst == m) for m in members}
        roots = [m for m, d in indeg.items() if d == 0]
        multi = [m for m, d in indeg.items() if d > 1]
        seen, stack = set(), list(roots)
        while stack:
            m = stack.pop()
            if m not in seen:
                seen.add(m)
                stack += [e.dst for e in es if e.src == m]
        ok = len(roots) == 1 and not multi and seen == members
        return ok, {"roots": roots, "nodes_with_two_parents": multi}

    def _check_exits(self, c):
        bad = {}
        for n in (x for x in self.nodes.values() if x.type == c.node_type):
            labels = [e.label for e in self.out(n.id, c.edge_type)]
            if len(labels) < 2 or not all(labels) or len(set(labels)) != len(labels):
                bad[n.text] = labels
        return not bad, {"decisions_with_bad_exits": bad}

    def _check_reach(self, c):
        seen, stack = set(), [c.start]
        while stack:
            m = stack.pop()
            if m not in seen:
                seen.add(m)
                stack += [e.dst for e in self.out(m, c.edge_type)]
        flow_nodes = {e.src for e in self.edges if e.type == c.edge_type} | {e.dst for e in self.edges if e.type == c.edge_type}
        missing = sorted(self.nodes[m].text for m in flow_nodes - seen)
        return not missing, {"unreachable": missing}

    # ---- views --------------------------------------------------------------------------
    def to_mermaid(self, edge_types=("flows_to", "oversees", "assists")) -> str:
        arrow = {"flows_to": "-->", "oversees": "-->", "assists": "---"}
        shape = {"decision": ("{", "}"), "terminal": ("([", "])")}
        lines = ["flowchart TD"]
        for n in self.nodes.values():
            if any(e.src == n.id or e.dst == n.id for e in self.edges if e.type in edge_types):
                a, b = shape.get(n.type, ("[", "]"))
                lines.append(f'  {n.id}{a}"{n.text}"{b}')
        for e in self.edges:
            if e.type in edge_types:
                lines.append(f"  {e.src} {arrow[e.type]}{'|' + e.label + '|' if e.label else ''} {e.dst}")
        return "\n".join(lines)

    def to_json(self) -> dict:
        return {"kind": self.kind, "nodes": [asdict(n) for n in self.nodes.values()],
                "edges": [asdict(e) for e in self.edges], "constraints": [asdict(c) for c in self.constraints]}


def from_table(table: dict, rels: list[dict]) -> DocGraph:
    """A table is one special case: header, row-header and cell nodes; in_row / in_column /
    parent_of edges; one sum constraint per relation and column (the 20 balance-sheet identities)."""
    g = DocGraph("table")
    for c in table["columns"]:
        g.node(c["id"], "column_header", c.get("header_raw") or c["id"])
    for r in table["rows"]:
        g.node(r["id"], "row_header", r["label"], bbox=r.get("bbox"), reader=table.get("source", {}).get("reader"))
        if r.get("parent"):
            g.edge(r["parent"], r["id"], "parent_of")
        for col, cell in r["cells"].items():
            cid = f"{r['id']}:{col}"
            g.node(cid, "cell", cell["text"], None if cell["nil"] else cell["value"], bbox=cell.get("bbox"))
            g.edge(cid, r["id"], "in_row")
            g.edge(cid, col, "in_column")
    from .verify import verify
    rounding = verify(table, rels=rels)["rounding"]["mode_used"]
    for rel in rels:
        for c in table["columns"]:
            col = c["id"]
            if f"{rel['target']}:{col}" in g.nodes:
                g.require("sum", target=f"{rel['target']}:{col}", terms=[f"{t}:{col}" for t in rel["terms"]],
                          weights=rel.get("signs") or [], rounding=rounding, note=rel.get("explain", ""))
    g.require("tree", edge_type="parent_of", note="row hierarchy is a tree")
    return g
