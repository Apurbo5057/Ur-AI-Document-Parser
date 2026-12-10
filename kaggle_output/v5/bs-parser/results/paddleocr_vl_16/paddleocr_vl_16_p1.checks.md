# Check report: p1.md (page ?, reader vlm:paddleocr_vl_16_p1)

Verdict: **flagged**  
Rounding mode: `truncate` (inferred: `truncate`, log-likelihood {'exact': -230.6, 'truncate': -20.11, 'round': -57.18})  
Coverage: 72/72 value cells take part in at least one arithmetic check  
Summary: {'arithmetic': {'pass': 20}, 'sign': {'pass': 72}, 'header': {'pass': 3, 'fail': 2}, 'structure': {}}

| check | column | printed | sum of lines | gap | possible gaps | status |
|---|---|---:|---:|---:|---|---|
| sum: 資産合計 | c1 | 7534110 | 7534110 | 0 | [0, 1] | pass |
| sum: 資産合計 | c2 | 5135249 | 5135248 | 1 | [0, 1] | pass |
| sum: 流動資産合計 | c1 | 5863684 | 5863681 | 3 | [-1, 8] | pass |
| sum: 流動資産合計 | c2 | 3377407 | 3377405 | 2 | [-1, 8] | pass |
| sum: 固定資産合計 | c1 | 1670426 | 1670424 | 2 | [0, 2] | pass |
| sum: 固定資産合計 | c2 | 1757841 | 1757841 | 0 | [0, 2] | pass |
| sum: 有形固定資産合計 | c1 | 1429094 | 1429093 | 1 | [0, 4] | pass |
| sum: 有形固定資産合計 | c2 | 1352610 | 1352607 | 3 | [0, 5] | pass |
| sum: 無形固定資産合計 | c1 | 44261 | 44260 | 1 | [0, 1] | pass |
| sum: 無形固定資産合計 | c2 | 35869 | 35868 | 1 | [0, 1] | pass |
| sum: 投資その他の資産合計 | c1 | 197069 | 197068 | 1 | [0, 3] | pass |
| sum: 投資その他の資産合計 | c2 | 369362 | 369361 | 1 | [0, 4] | pass |
| net: 建物及び構築物（純額） | c1 | 197775 | 197775 | 0 | [-1, 0] | pass |
| net: 建物及び構築物（純額） | c2 | 239828 | 239829 | -1 | [-1, 0] | pass |
| net: 機械装置及び運搬具（純額） | c1 | 390757 | 390757 | 0 | [-1, 0] | pass |
| net: 機械装置及び運搬具（純額） | c2 | 336708 | 336708 | 0 | [-1, 0] | pass |
| net: リース資産（純額） | c1 | 63146 | 63147 | -1 | [-1, 0] | pass |
| net: リース資産（純額） | c2 | 41872 | 41873 | -1 | [-1, 0] | pass |
| net: その他（純額） | c1 | 8439 | 8439 | 0 | [-1, 0] | pass |
| net: その他（純額） | c2 | 24243 | 24243 | 0 | [-1, 0] | pass |

Other findings:

- header:unit: fail unit = None
- header:statement: fail statement = None
