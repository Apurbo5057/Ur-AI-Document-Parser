"""python -m bsparse <command> ...

  parse     PDF [--page N] [--out DIR]       PDF text layer -> table + checks (CPU, seconds)
  read-vlm  FILE [--out DIR] [--name NAME]   VLM output (.md/.html/.json/.txt) -> table + checks
  verify    TABLE.json [--mode M]            re-run the checks on any canonical table
  compare   A.json B.json                    cell-by-cell agreement between two readers
  arbitrate A.json B.json [--out DIR]        merge two readers, settling disagreements by the checks
  score     PRED.json GOLD.json              strict scoring against an answer key
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import parse_pdf, write_outputs
from .align import arbitrate, compare, score
from .generic import check
from .tree import build
from .verify import verify


def _load(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _summary(report: dict) -> str:
    s = report["summary"]["arithmetic"]
    return (f"verdict={report['verdict']}  arithmetic pass={s.get('pass', 0)} fail={s.get('fail', 0)} "
            f"skip={s.get('skip', 0)}  rounding={report['rounding']['mode_used']}  "
            f"coverage={report['coverage']['in_some_check']}/{report['coverage']['value_cells']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="bsparse", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("parse"); p.add_argument("pdf"); p.add_argument("--page", type=int, default=1); p.add_argument("--out", default="out")
    p = sub.add_parser("read-vlm"); p.add_argument("file"); p.add_argument("--out", default="out"); p.add_argument("--name", default=None)
    p = sub.add_parser("verify"); p.add_argument("table"); p.add_argument("--mode", default=None)
    p = sub.add_parser("compare"); p.add_argument("a"); p.add_argument("b")
    p = sub.add_parser("arbitrate"); p.add_argument("a"); p.add_argument("b"); p.add_argument("--out", default="out")
    p = sub.add_parser("score"); p.add_argument("pred"); p.add_argument("gold")
    args = ap.parse_args(argv)

    if args.cmd == "parse":
        table, report = parse_pdf(args.pdf, args.page)
        stem = f"{Path(args.pdf).stem}_p{args.page}"
        for f in write_outputs(table, report, args.out, stem):
            print("wrote", f)
        print(_summary(report))
    elif args.cmd == "read-vlm":
        from .vlmread import read_vlm_text
        name = args.name or Path(args.file).stem
        table = build(read_vlm_text(Path(args.file).read_text(encoding="utf-8"), reader=f"vlm:{name}"))
        table["source"]["file"] = Path(args.file).name
        report = check(table)
        for f in write_outputs(table, report, args.out, name):
            print("wrote", f)
        print(f"structure from {table['structure_from']};", _summary(report))
    elif args.cmd == "verify":
        report = check(_load(args.table), args.mode)
        print(_summary(report))
        for c in report["checks"]:
            if c["status"] in ("fail", "skip"):
                print(" ", c["status"], c["id"], c.get("explain", ""), c.get("gap", ""))
    elif args.cmd == "compare":
        print(json.dumps(compare(_load(args.a), _load(args.b)), ensure_ascii=False, indent=1))
    elif args.cmd == "arbitrate":
        merged, log = arbitrate(_load(args.a), _load(args.b))
        out = Path(args.out); out.mkdir(parents=True, exist_ok=True)
        (out / "merged.json").write_text(json.dumps(merged, ensure_ascii=False, indent=1), encoding="utf-8")
        (out / "arbitration.json").write_text(json.dumps(log, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in log.items() if k != "decisions"}, ensure_ascii=False))
        for d in log["decisions"]:
            print(" ", d["decision"], d["label"], d["col_a"], "a=", d["a"], "b=", d["b"])
    elif args.cmd == "score":
        print(json.dumps(score(_load(args.pred), _load(args.gold)), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
