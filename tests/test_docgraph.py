"""One representation for different page types. Values are from Nebula's public showcase
(as transcribed in their output) and from the sample balance sheet."""
from __future__ import annotations

import json
from pathlib import Path

from bsparse.docgraph import DocGraph, from_table
from bsparse.verify import relations

ROOT = Path(__file__).resolve().parents[1]
GOLD = json.loads((ROOT / "data/gold/balance_sheet_after_correction_p1.gold.json").read_text(encoding="utf-8"))


def ok(g: DocGraph) -> bool:
    return all(r["ok"] for r in g.check())


def test_balance_sheet_is_a_graph_with_20_sum_constraints():
    g = from_table(GOLD, relations(GOLD))
    res = g.check()
    assert sum(r["kind"] == "sum" for r in res) == 20 and all(r["ok"] for r in res)


def waterfall() -> DocGraph:  # operating profit bridge, 億円
    g = DocGraph("chart:waterfall")
    g.node("start", "bar", "2025.4-6", 11661, attrs={"fx": "145円/米ドル 164円/ユーロ"})
    steps = [("fx", "為替変動の影響", 3450), ("cost", "原価改善の努力", -850), ("sales", "営業面の努力", 700),
             ("exp", "諸経費の増減・低減努力", -1900), ("other", "その他", -2426)]
    prev = "start"
    for sid, text, v in steps:
        g.node(sid, "step", text, v)
        g.edge(prev, sid, "next")
        prev = sid
    g.node("end", "bar", "2026.4-6", 10634, attrs={"fx": "160円/米ドル 185円/ユーロ"})
    g.edge(prev, "end", "next")
    g.node("change", "annotation", "営業利益(△1,026)", -1026)
    g.node("bracket", "annotation", "為替・スワップ等の影響除き △2,050", -2050)
    for s in ("cost", "sales", "exp"):
        g.edge("bracket", s, "covers")
    g.node("cost_a", "detail", "資材価格/仕入先基盤強化", -1400)
    g.node("cost_b", "detail", "原価改善", 550)
    g.node("cost_me", "detail", "中東影響(含む)", -250)
    g.edge("cost_me", "cost_a", "part_of")
    ids = [s[0] for s in steps]
    g.require("sum", target="end", terms=["start"] + ids, rounding="unknown", note="end = start + steps")
    g.require("sum", target="change", terms=ids, rounding="unknown", note="change = sum of steps")
    g.require("sum", target="bracket", terms=["cost", "sales", "exp"], rounding="unknown", note="bracket = covered steps")
    g.require("sum", target="cost", terms=["cost_a", "cost_b"], rounding="unknown", note="breakdown of cost step")
    return g


def test_waterfall_chart_constraints_and_question():
    g = waterfall()
    res = {r["note"]: r for r in g.check()}
    assert all(r["ok"] for r in res.values())
    assert res["end = start + steps"]["detail"]["gap"] == -1          # rounding to 億円, allowed
    worst = min((n for n in g.nodes.values() if n.type == "step"), key=lambda n: n.value)
    assert worst.text == "その他"                                    # "Which factor pulled profit down the most?"


def receipt() -> DocGraph:
    g = DocGraph("receipt")
    for k, v in [("store", "スーパー〇〇"), ("reg", "T1234567890123"), ("date", "XX年11月1日")]:
        g.node(k, "field", v)
    items = [("cola", "コーラ※", 108, True), ("beef", "ギュウニク※", 972, True), ("paste", "ハミガキコ", 330, False)]
    g.node("b10", "tax_bucket", "10%対象", 330, attrs={"count": 1})
    g.node("b8", "tax_bucket", "8%対象", 1080, attrs={"count": 2})
    for iid, text, v, reduced in items:
        g.node(iid, "line_item", text, v, attrs={"qty": 1})
        g.edge(iid, "b8" if reduced else "b10", "member_of")  # ※ = 軽減税率対象商品
    g.node("total", "total", "合計", 1410)
    g.node("paid", "field", "お預り", 1500)
    g.node("chg", "field", "お釣", 90)
    g.require("sum", target="total", terms=[i[0] for i in items], note="total = items")
    g.require("sum", target="b8", terms=[i[0] for i in items if i[3]], note="8% bucket = ※ items")
    g.require("sum", target="b10", terms=[i[0] for i in items if not i[3]], note="10% bucket = other items")
    g.require("sum", target="total", terms=["b10", "b8"], note="total = buckets")
    g.require("sum", target="chg", terms=["paid", "total"], weights=[1, -1], note="change = paid - total")
    g.require("count", target="b8", edge_type="member_of", note="8% bucket item count")
    return g


def test_receipt_constraints_and_question():
    g = receipt()
    assert ok(g)
    members = [g.nodes[e.src].value for e in g.into("b8", "member_of")]
    assert sum(members) == g.nodes["b8"].value == 1080             # "What do the reduced-rate (※) items add up to?"
    g.nodes["beef"].value = 927                                      # a transposition a reader could make
    assert not ok(g)


def heatstroke_flow() -> DocGraph:
    g = DocGraph("diagram:flowchart")
    for nid, typ, text in [("s", "terminal", "熱中症のおそれのある者を発見"), ("cool", "action", "作業離脱、身体冷却"),
                           ("d1", "decision", "意識の異常等"), ("ems", "action", "救急隊要請"),
                           ("d2", "decision", "自力での水分摂取"), ("hosp", "action", "医療機関への搬送"),
                           ("watch", "action", "経過観察"), ("ok", "terminal", "回復"),
                           ("note", "note", "熱中症が疑われる症状例")]:
        g.node(nid, typ, text)
    for a, b, lab in [("s", "cool", None), ("cool", "d1", None), ("d1", "ems", "異常等あり"), ("d1", "d2", "異常等なし"),
                      ("d2", "hosp", "できない"), ("d2", "watch", "できる"), ("ems", "hosp", None),
                      ("watch", "hosp", "回復しない、症状悪化"), ("hosp", "ok", None), ("watch", "ok", None)]:
        g.edge(a, b, "flows_to", lab)
    g.edge("note", "s", "refers_to")
    g.require("exits", node_type="decision", edge_type="flows_to", note="decisions have labelled branches")
    g.require("reach", start="s", edge_type="flows_to", note="every step reachable from the start")
    return g


def test_flowchart_constraints_question_and_a_broken_reading():
    g = heatstroke_flow()
    assert ok(g)
    first = next(e.dst for e in g.out("d1", "flows_to") if e.label == "異常等あり")
    assert g.nodes[first].text == "救急隊要請"            # "If something is wrong with their consciousness, first step?"
    next(e for e in g.edges if e.label == "できない").label = None   # reader dropped a branch label
    assert not ok(g)


def test_org_chart_is_a_tree_and_typed_edges_matter():
    g = DocGraph("diagram:org_chart")
    for nid, text in [("A", "内閣総理大臣"), ("B", "デジタル大臣"), ("C", "デジタル監"), ("D", "副大臣／大臣政務官"),
                      ("E", "デジタル審議官"), ("F", "顧問・参与"), ("G", "民間専門人材ユニット"), ("H", "戦略・組織グループ")]:
        g.node(nid, "unit", text)
    for a, b in [("A", "B"), ("B", "C"), ("C", "E"), ("E", "G"), ("E", "H")]:
        g.edge(a, b, "oversees")
    g.edge("B", "D", "assists")   # drawn with a plain line (---), not an arrow
    g.edge("E", "F", "assists")
    g.require("tree", edge_type="oversees", note="one chain of command")
    assert ok(g)
    above = g.into("E", "oversees")[0].src
    assert g.nodes[above].text == "デジタル監"            # "Who is directly above the Digital Councillor?"
    assert "B --- D" in g.to_mermaid() and "C --> E" in g.to_mermaid()
    g.edge("B", "E", "oversees")                          # a reader that wires E to two bosses
    assert not ok(g)
