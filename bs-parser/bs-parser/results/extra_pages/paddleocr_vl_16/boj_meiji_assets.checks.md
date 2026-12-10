# Check report: boj_meiji_assets.md (page ?, reader vlm:paddleocr_vl_16_boj_meiji_assets)

Verdict: **flagged**  
Rounding mode: `exact` (inferred: `exact`, log-likelihood {'exact': -0.24, 'truncate': -5.21, 'round': -1.63})  
Coverage: 22/27 value cells take part in at least one arithmetic check  
Summary: {'arithmetic': {'pass': 12}, 'sign': {}, 'header': {'pass': 3, 'fail': 2}, 'structure': {'warn': 2}}

| check | column | printed | sum of lines | gap | possible gaps | status |
|---|---|---:|---:|---:|---|---|
| 3. 国庫金・官金 = (1)国 庫 貸 付 金 | c1 | 0 | 0 | 0 | [0, 0] | pass |
| 3. 国庫金・官金 = (1)国 庫 貸 付 金 | c2 | 3997 | 3997 | 0 | [0, 0] | pass |
| 3. 国庫金・官金 = (1)国 庫 貸 付 金 | c3 | 0 | 0 | 0 | [0, 0] | pass |
| 3. 国庫金・官金 = (1)国 庫 貸 付 金 | c4 | 11404 | 11404 | 0 | [0, 0] | pass |
| 4. 政 府 貸 出 = (1)政 府 貸 付 金 + (2)政 府 法 定 貸 上 金 | c1 | 0 | 0 | 0 | [0, 0] | pass |
| 4. 政 府 貸 出 = (1)政 府 貸 付 金 + (2)政 府 法 定 貸 上 金 | c2 | 1020 | 1020 | 0 | [0, 0] | pass |
| 4. 政 府 貸 出 = (1)政 府 貸 付 金 + (2)政 府 法 定 貸 上 金 | c3 | 0 | 0 | 0 | [0, 0] | pass |
| 4. 政 府 貸 出 = (1)政 府 貸 付 金 + (2)政 府 法 定 貸 上 金 | c4 | 1000 | 1000 | 0 | [0, 0] | pass |
| 5. 民 間 貸 出 = (1)定 期 貸 + (2)当 座 貸 + (3)割 引 手 形 | c1 | 477 | 477 | 0 | [0, 0] | pass |
| 5. 民 間 貸 出 = (1)定 期 貸 + (2)当 座 貸 + (3)割 引 手 形 | c2 | 1248 | 1248 | 0 | [0, 0] | pass |
| 5. 民 間 貸 出 = (1)定 期 貸 + (2)当 座 貸 + (3)割 引 手 形 | c3 | 3404 | 3404 | 0 | [0, 0] | pass |
| 5. 民 間 貸 出 = (1)定 期 貸 + (2)当 座 貸 + (3)割 引 手 形 | c4 | 3933 | 3933 | 0 | [0, 0] | pass |

Other findings:

- header:unit: fail unit = None
- header:statement: fail statement = None
- structure:open:r01: warn section (資 座) has no total on this page
- structure:hierarchy: warn 3 totals are printed above their parts, but the reader kept no indentation: the row hierarchy is not checked
