# Extra test pages (images only, no PDF text layer)

| file | what it is | why it is harder than the sample page |
|---|---|---|
| `segment_profit.png` | Segment table from a Japanese trust bank's filing: 連結業務粗利益, 連結実質業務純益 and 固定資産 by reporting segment, 前連結会計年度 (2022-04-01 to 2023-03-31), 百万円 | columns are segments, not periods; two-level column header (法人マーケット部門 and its three businesses); totals come before their parts; a subtraction (純益 = 粗利益 − 経費); a 合計 column |
| `boj_meiji_assets.png` | Bank of Japan historical balance sheet, assets side, end of December Meiji 15–18 (1882–1885); no unit printed on this crop | era dates (明治); circled footnote markers ①–⑦ inside number cells (Unicode NFKC turns ① into 1); many nil (—) cells; totals before their parts |

Both are screenshots supplied by the user, taken from public documents. Answer keys: `data/gold/<name>.gold.json`.
