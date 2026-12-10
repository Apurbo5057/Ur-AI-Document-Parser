# Benchmark: 58 balance-sheet pages from 30 TDnet earnings releases

Answer keys: the filers' own inline XBRL (benchmark/xbrl_key.py), made by no reader and no model. Exact = every row, label, parent, number and printed header fact right. Silent error = marked `verified` but not exact.

## All pages

| reader | pages | exact pages | numbers right | marked verified | verified and exact | silent errors | could not read |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · PDF text layer | 58 | 50/58 (86%) | 2970/2972 (100%) | 27/58 (47%) | 27/27 (100%) | 0 | 0 |
| B · PaddleOCR-VL-1.6 pipeline (3A) | 58 | 28/58 (48%) | 2972/2972 (100%) | 22/58 (38%) | 15/22 (68%) | 7 | 0 |
| B · PaddleOCR-VL-1.6 whole page (3B) | 58 | 0/58 (0%) | 913/2972 (31%) | 2/58 (3%) | 0/2 (0%) | 2 | 12 |
| A + 3A arbitrated | 58 | 28/58 (48%) | 2972/2972 (100%) | 22/58 (38%) | 15/22 (68%) | 7 | 0 |

## JP GAAP, consolidated

| reader | pages | exact pages | numbers right | marked verified | verified and exact | silent errors | could not read |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · PDF text layer | 38 | 35/38 (92%) | 2068/2068 (100%) | 19/38 (50%) | 19/19 (100%) | 0 | 0 |
| B · PaddleOCR-VL-1.6 pipeline (3A) | 38 | 24/38 (63%) | 2068/2068 (100%) | 19/38 (50%) | 14/19 (74%) | 5 | 0 |
| B · PaddleOCR-VL-1.6 whole page (3B) | 38 | 0/38 (0%) | 560/2068 (27%) | 2/38 (5%) | 0/2 (0%) | 2 | 10 |
| A + 3A arbitrated | 38 | 24/38 (63%) | 2068/2068 (100%) | 19/38 (50%) | 14/19 (74%) | 5 | 0 |

## JP GAAP, non-consolidated

| reader | pages | exact pages | numbers right | marked verified | verified and exact | silent errors | could not read |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · PDF text layer | 10 | 10/10 (100%) | 476/476 (100%) | 5/10 (50%) | 5/5 (100%) | 0 | 0 |
| B · PaddleOCR-VL-1.6 pipeline (3A) | 10 | 4/10 (40%) | 476/476 (100%) | 3/10 (30%) | 1/3 (33%) | 2 | 0 |
| B · PaddleOCR-VL-1.6 whole page (3B) | 10 | 0/10 (0%) | 83/476 (17%) | 0/10 (0%) | - | 0 | 2 |
| A + 3A arbitrated | 10 | 4/10 (40%) | 476/476 (100%) | 3/10 (30%) | 1/3 (33%) | 2 | 0 |

## IFRS, consolidated

| reader | pages | exact pages | numbers right | marked verified | verified and exact | silent errors | could not read |
|---|---:|---:|---:|---:|---:|---:|---:|
| A · PDF text layer | 10 | 5/10 (50%) | 426/428 (100%) | 3/10 (30%) | 3/3 (100%) | 0 | 0 |
| B · PaddleOCR-VL-1.6 pipeline (3A) | 10 | 0/10 (0%) | 428/428 (100%) | 0/10 (0%) | - | 0 | 0 |
| B · PaddleOCR-VL-1.6 whole page (3B) | 10 | 0/10 (0%) | 270/428 (63%) | 0/10 (0%) | - | 0 | 0 |
| A + 3A arbitrated | 10 | 0/10 (0%) | 428/428 (100%) | 0/10 (0%) | - | 0 | 0 |

## Pages that were not exact

- 20260826526557_p10 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 38 numbers, labels 0.4615, parents 0.1538 (e.g. 現金及び預金 c1 11,303,492→None; 現金及び預金 c2 9,762,820→None)
- 20260826526557_p11 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9706
- 20260826526557_p11 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 56 numbers, labels 0.0, parents 0.0 (e.g. 支払手形及び買掛金 c1 3,623,087→None; 支払手形及び買掛金 c2 3,251,276→None)
- 20260826526557_p11 · A + 3A arbitrated · flagged: labels 0.9706
- 20260903531293_p8 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: header unit, header statement
- 20260903531293_p8 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 4 numbers, labels 0.7619, parents 0.0476 (e.g. 現金及び現金同等物 c1 360,981→None; 現金及び現金同等物 c2 355,780→None)
- 20260903531293_p8 · A + 3A arbitrated · flagged: header unit, header statement
- 20260903531293_p9 · A · PDF text layer · flagged: 2 numbers, labels 0.9688, parents 0.9688 (e.g. 親会社の所有者に帰属する 持分合計 c1 610,601→None; 親会社の所有者に帰属する 持分合計 c2 658,819→None)
- 20260903531293_p9 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9688, parents 0.875
- 20260903531293_p9 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 52 numbers, labels 0.125, parents 0.0 (e.g. 営業債務及びその他の債務 c1 380,590→None; 営業債務及びその他の債務 c2 330,010→None)
- 20260903531293_p9 · A + 3A arbitrated · flagged: labels 0.9688, parents 0.875
- 20260925540585_p6 · A · PDF text layer · flagged: header periods
- 20260925540585_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 26 numbers, labels 0.8571, parents 0.381 (e.g. 現金及び預金 c1 23,467→276,797; 現金及び預金 c2 20,045→None)
- 20260925540585_p7 · A · PDF text layer · flagged: header periods
- 20260925540585_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9697
- 20260925540585_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 16 numbers, labels 0.5758, parents 0.0303 (e.g. 支払手形及び買掛金 c1 135,772→None; 支払手形及び買掛金 c2 137,560→None)
- 20260925540585_p7 · A + 3A arbitrated · flagged: labels 0.9697
- 20260928540923_p6 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20260928540923_p7 · A · PDF text layer · flagged: header periods
- 20260928540923_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 2 numbers, labels 0.7333, parents 0.4 (e.g. 資本金 c1 3,566,800→None; 資本金 c2 3,566,800→None)
- 20260930543478_p40 · A · PDF text layer · flagged: header unit, header periods
- 20260930543478_p40 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.95
- 20260930543478_p40 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header statement, 2 numbers, labels 0.75, parents 0.45 (e.g. 現金及び現金同等物 c1 246,254→None; 現金及び現金同等物 c2 852,204→None)
- 20260930543478_p40 · A + 3A arbitrated · flagged: labels 0.95
- 20260930543478_p41 · A · PDF text layer · flagged: header unit, header periods
- 20260930543478_p41 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: parents 0.9333
- 20260930543478_p41 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 52 numbers, labels 0.0, parents 0.0 (e.g. 短期借入金 c1 93,710→None; 短期借入金 c2 587,026→None)
- 20260930543478_p41 · A + 3A arbitrated · flagged: parents 0.9333
- 20261001544135_p6 · B · PaddleOCR-VL-1.6 pipeline (3A) · verified: labels 0.9744
- 20261001544135_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 62 numbers, labels 0.0, parents 0.0 (e.g. 現金及び預金 c1 14,169→None; 現金及び預金 c2 13,298→None)
- 20261001544135_p6 · A + 3A arbitrated · verified: labels 0.9744
- 20261001544135_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 2 numbers, labels 0.8, parents 0.3333 (e.g. 資本金 c1 500→None; 資本金 c2 500→None)
- 20261002545200_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 36 numbers, labels 0.7692, parents 0.4872 (e.g. 現金及び預金 c1 12,218,467→None; 現金及び預金 c2 13,280,703→None)
- 20261002545200_p8 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 36 numbers, labels 0.0, parents 0.0 (e.g. 買掛金 c1 1,587,676→None; 買掛金 c2 1,787,272→None)
- 20261002545339_p5 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: header statement
- 20261002545339_p5 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 52 numbers, labels 0.0, parents 0.0 (e.g. 現金及び預金 c1 11,103→None; 現金及び預金 c2 10,381→None)
- 20261002545339_p5 · A + 3A arbitrated · flagged: header statement
- 20261002545339_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 11 numbers, labels 0.5833, parents 0.0833 (e.g. 資本金 c1 2,220→None; 資本金 c2 2,220→None)
- 20261002545556_p7 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261002545556_p8 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.973
- 20261002545556_p8 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 60 numbers, labels 0.0811, parents 0.027 (e.g. 短期借入金 c1 13,612→None; 短期借入金 c2 8,059→None)
- 20261002545556_p8 · A + 3A arbitrated · flagged: labels 0.973
- 20261005546139_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 30 numbers, labels 0.4595, parents 0.1081 (e.g. 現金及び預金 c1 65,598→None; 現金及び預金 c2 57,390→None)
- 20261005546139_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9706
- 20261005546139_p7 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261005546139_p7 · A + 3A arbitrated · flagged: labels 0.9706
- 20261005546285_p7 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261005546285_p8 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261006546313_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: header unit, header statement, labels 0.8947
- 20261006546313_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 2 numbers, labels 0.8421, parents 0.4737 (e.g. 現金及び現金同等物 c1 17,497→None; 現金及び現金同等物 c2 17,425→None)
- 20261006546313_p7 · A + 3A arbitrated · flagged: header unit, header statement, labels 0.8947
- 20261006546313_p8 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9655, parents 0.8966
- 20261006546313_p8 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 14 numbers, labels 0.8966, parents 0.4483 (e.g. 営業債務及びその他の債務 c1 4,949→5,837; 営業債務及びその他の債務 c2 6,001→6,520)
- 20261006546313_p8 · A + 3A arbitrated · flagged: labels 0.9655, parents 0.8966
- 20261006546736_p6 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: header statement, labels 0.9429
- 20261006546736_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · checks_pass_partial_coverage: 14 numbers, labels 0.6, parents 0.0571 (e.g. 現金及び預金 c1 1,591→None; 現金及び預金 c2 982→None)
- 20261006546736_p6 · A + 3A arbitrated · flagged: header statement, labels 0.9429
- 20261006546736_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9429
- 20261006546736_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 58 numbers, labels 0.1143, parents 0.0286 (e.g. 買掛金 c1 65→None; 買掛金 c2 21→None)
- 20261006546736_p7 · A + 3A arbitrated · flagged: labels 0.9429
- 20261006546861_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 48 numbers, labels 0.5, parents 0.125 (e.g. 現金及び預金 c1 10,378→None; 現金及び預金 c2 6,737→None)
- 20261006546861_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9706
- 20261006546861_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 44 numbers, labels 0.5294, parents 0.0294 (e.g. 支払手形及び買掛金 c1 10,489→None; 支払手形及び買掛金 c2 12,299→None)
- 20261006546861_p7 · A + 3A arbitrated · flagged: labels 0.9706
- 20261007547084_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · verified: labels 0.9318
- 20261007547084_p7 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261007547248_p7 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261007547248_p8 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 44 numbers, labels 0.0, parents 0.0 (e.g. 買掛金 c1 923,513→None; 買掛金 c2 933,236→None)
- 20261008547781_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 46 numbers, labels 0.0, parents 0.0 (e.g. 現金及び預金 c1 21,638→None; 現金及び預金 c2 26,550→None)
- 20261008547781_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 36 numbers, labels 0.7027, parents 0.1351 (e.g. 支払手形及び買掛金 c1 6,331→None; 支払手形及び買掛金 c2 7,946→None)
- 20261008547906_p6 · B · PaddleOCR-VL-1.6 pipeline (3A) · verified: labels 0.9459
- 20261008547906_p6 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261008547906_p6 · A + 3A arbitrated · verified: labels 0.9459
- 20261008547906_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.825
- 20261008547906_p7 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261008547906_p7 · A + 3A arbitrated · flagged: labels 0.825
- 20261008548118_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 48 numbers, labels 0.2222, parents 0.0 (e.g. 現金及び預金 c1 1,639,195→None; 現金及び預金 c2 3,035,544→None)
- 20261008548118_p8 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 42 numbers, labels 0.0, parents 0.0 (e.g. 買掛金 c1 3,056→None; 買掛金 c2 36,952→None)
- 20261009548564_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · checks_pass_partial_coverage: 8 numbers, labels 0.7273, parents 0.1364 (e.g. 現金及び預金 c1 16,637,579→None; 現金及び預金 c2 15,870,735→None)
- 20261009548564_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9744
- 20261009548564_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 66 numbers, labels 0.0, parents 0.0 (e.g. 買掛金 c1 2,419,632→None; 買掛金 c2 2,034,444→None)
- 20261009548564_p7 · A + 3A arbitrated · flagged: labels 0.9744
- 20261013549760_p10 · A · PDF text layer · flagged: header unit, header periods
- 20261013549760_p10 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: header unit, header statement, labels 0.9545, parents 0.8182
- 20261013549760_p10 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header unit, 2 numbers, labels 0.8182, parents 0.4545 (e.g. 現金及び現金同等物 c1 36,099→None; 現金及び現金同等物 c2 26,212→None)
- 20261013549760_p10 · A + 3A arbitrated · flagged: header unit, header statement, labels 0.9545, parents 0.8182
- 20261013549760_p11 · A · PDF text layer · flagged: header unit, header periods
- 20261013549760_p11 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: header unit, parents 0.9032
- 20261013549760_p11 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header unit, 2 numbers, labels 0.8387, parents 0.4516 (e.g. 社債及び借入金 c1 45,220→None; 社債及び借入金 c2 82,209→None)
- 20261013549760_p11 · A + 3A arbitrated · flagged: header unit, parents 0.9032
- 20261014550423_p11 · B · PaddleOCR-VL-1.6 pipeline (3A) · verified: labels 0.9756
- 20261014550423_p11 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 46 numbers, labels 0.3659, parents 0.0488 (e.g. 現金及び預金 c1 3,059,019→None; 現金及び預金 c2 3,319,769→None)
- 20261014550423_p11 · A + 3A arbitrated · verified: labels 0.9756
- 20261014550423_p12 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9189
- 20261014550423_p12 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 62 numbers, labels 0.0, parents 0.0 (e.g. 支払手形・工事未払金等 c1 2,415,917→None; 支払手形・工事未払金等 c2 1,957,975→None)
- 20261014550423_p12 · A + 3A arbitrated · flagged: labels 0.9189
- 20261014550474_p6 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: header statement
- 20261014550474_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · checks_pass_partial_coverage: 6 numbers, labels 0.7, parents 0.05 (e.g. 現金及び現金同等物 c1 3,063,874→None; 現金及び現金同等物 c2 3,867,007→None)
- 20261014550474_p6 · A + 3A arbitrated · flagged: header statement
- 20261014550474_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: parents 0.8966
- 20261014550474_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 22 numbers, labels 0.4138, parents 0.0 (e.g. 営業債務及びその他の債務 c1 1,669,564→None; 営業債務及びその他の債務 c2 1,785,174→None)
- 20261014550474_p7 · A + 3A arbitrated · flagged: parents 0.8966
- 20261014550668_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · verified: labels 0.9697
- 20261014550668_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · checks_pass_partial_coverage: header periods, 54 numbers, labels 0.0, parents 0.0 (e.g. 現金及び預金 c1 2,912,067→None; 現金及び預金 c2 2,951,352→None)
- 20261014550668_p7 · A + 3A arbitrated · verified: labels 0.9697
- 20261014550668_p8 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 49 numbers, labels 0.1562, parents 0.0312 (e.g. 買掛金 c1 1,104,621→None; 買掛金 c2 667,266→None)
- 20261015551081_p6 · B · PaddleOCR-VL-1.6 pipeline (3A) · verified: labels 0.9412
- 20261015551081_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 26 numbers, labels 0.0, parents 0.0 (e.g. 現金及び預金 c1 855,904→None; 現金及び預金 c2 951,957→None)
- 20261015551081_p6 · A + 3A arbitrated · verified: labels 0.9412
- 20261015551081_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 36 numbers, labels 0.0, parents 0.0 (e.g. 買掛金 c1 84,674→None; 買掛金 c2 89,529→None)
- 20261015551188_p17 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: header unit, labels 0.9608
- 20261015551188_p17 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, labels 0.902, parents 0.8039
- 20261015551188_p17 · A + 3A arbitrated · flagged: header unit, labels 0.9608
- 20261015551188_p18 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261015551308_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · verified: labels 0.907
- 20261015551308_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 68 numbers, labels 0.0, parents 0.0 (e.g. 現金及び預金 c1 4,987,515→None; 現金及び預金 c2 4,674,487→None)
- 20261015551308_p7 · A + 3A arbitrated · verified: labels 0.907
- 20261015551443_p6 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261015551443_p7 · B · PaddleOCR-VL-1.6 pipeline (3A) · flagged: labels 0.9375
- 20261015551443_p7 · B · PaddleOCR-VL-1.6 whole page (3B): could not read (ValueError: no column of numbers in VLM table)
- 20261015551443_p7 · A + 3A arbitrated · flagged: labels 0.9375
- 20261015551610_p8 · B · PaddleOCR-VL-1.6 pipeline (3A) · verified: labels 0.9623
- 20261015551610_p8 · B · PaddleOCR-VL-1.6 whole page (3B) · verified: labels 0.9057
- 20261015551610_p8 · A + 3A arbitrated · verified: labels 0.9623
- 20261015551701_p6 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: 36 numbers, labels 0.0, parents 0.0 (e.g. 現金及び預金 c1 5,054,462→None; 現金及び預金 c2 4,061,556→None)
- 20261015551701_p7 · B · PaddleOCR-VL-1.6 whole page (3B) · flagged: header periods, 35 numbers, labels 0.697, parents 0.0303 (e.g. 支払手形及び買掛金 c1 2,013,419→None; 支払手形及び買掛金 c2 1,740,300→None)
