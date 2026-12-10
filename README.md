# bs-parser: balance-sheet pages to tables that check themselves

Turns a Japanese balance-sheet page (連結貸借対照表) into a structured table: rows, hierarchy, signed values, unit and periods.
It also checks the result **without an answer key**, using the page's own accounting identities and an exact model of
how the company rounded its figures. Wrong tables are flagged before anyone uses them, and the system points at the
cells to re-read.

What "correct" means and how it is measured: [`docs/correctness.md`](docs/correctness.md).
Short report (idea, design, benchmark, what I learned, next steps): [`docs/report/report.pdf`](docs/report/report.pdf).

**Contents:** [Quick start](#quick-start-cpu-only-any-laptop--colab--kaggle) ·
[Results on the sample page](#results-on-the-sample-page) ·
[Benchmark](#benchmark-58-balance-sheet-pages-answer-keys-from-the-filers-own-xbrl) ·
[Beyond balance sheets](#beyond-balance-sheets-one-representation-for-every-page-type) · [Design](#design) ·
[Compute budget](#compute-budget-free-gpus-only) · [Repository](#repository) ·
[Limits and next steps](#limits-and-next-steps)

## Quick start (CPU only, any laptop / Colab / Kaggle)

```bash
pip install -r requirements.txt
python -m bsparse parse data/sample/balance_sheet_after_correction.pdf --out out   # table + checks
python -m pytest -q                                                                # 26 tests
python experiments/inject_errors.py                                                # verifier stress test (~3 min)
```

Outputs per page: `*.json` (main output), `*.md`, `*.csv`, `*.checks.json`, `*.checks.md`.

## Results on the sample page

| | |
|---|---|
| Rows / value cells | 43 rows, 5 hierarchy levels, 72 numbers + 2 nil (`－`) cells |
| Reader A (PDF text layer) vs reviewed answer key | exact match (not an independent test: the key was built from the same text layer, then reviewed) |
| Rounding convention inferred from the page | truncation 千円未満切捨て (log-likelihood −20.1 vs −57.2 for rounding) |
| Accounting identities | 20 / 20 hold (6 section sums × 2 periods, 4 net-of-depreciation rows × 2) |
| Coverage | 72 / 72 numbers take part in at least one identity |
| Correction marks | 2 figures underlined as corrected (投資有価証券 and 関係会社株式, 2026-03-31); no total underlined |
| Speed (1 CPU core) | ~0.14 s to read a page, ~2 ms to verify it |

**Stress test of the verifier** (`results/inject_errors.md`). Every single realistic reading error was injected into the answer key, one at a time: 1,851 trials, all enumerated rather than sampled.

| error type | trials | caught (rounding model) | caught (naive \|gap\|≤n) | mean TEDS of the wrong table |
|---|---:|---:|---:|---:|
| one digit misread (not the units digit) | 899 | 100% | 99.4% | 0.9993 |
| units digit misread | 201 | 78.1% | 45.3% | 0.9992 |
| digit dropped / digits transposed | 664 | 100% | 99.8% | ≈0.998 |
| minus sign (△) lost | 9 | 100% | 100% | 0.9993 |
| prior/current columns swapped | 34 | 100% | 100% | 0.9917 |
| two lines of one group swapped | 40 | 40% | 40% | 0.9917 |
| my 4 real misreads of a low-res screenshot | 4 | 100% | 75% | 0.9992 |

Takeaways:
- **Single-character errors**: 97.5% are caught (93.5% with the usual ±n tolerance). In 93–100% of caught cases, the wrong cell is among the median 2 cells flagged for re-reading.
- **TEDS** cannot tell a wrong table from a right one: it scores them 0.998–0.999.
- **Blind spot**: a value on the wrong row inside one group leaves the sum unchanged. That is what reader B and arbitration are for.

## Benchmark: 58 balance-sheet pages, answer keys from the filers' own XBRL

A held-out test (`benchmark/`). From the 487 earnings releases (決算短信) that TDnet published with XBRL between
22 Sep and 22 Oct 2026, 30 were drawn at random with a fixed seed: 20 JP GAAP consolidated, 5 JP GAAP
non-consolidated and 5 IFRS, full-year, half-year and quarterly. Their balance sheets fill 58 PDF pages with 2,972
numbers. Each page's answer key comes from the company's own inline XBRL (`benchmark/xbrl_key.py`), so no reader
and no model made it. The 30 PDFs and their XBRL archives are in `data/tdnet/` (`benchmark/manifest.json` lists
them). The parser was not changed after the sample was drawn. Every reader ran on a free Kaggle T4
(`kaggle_run/kernel_benchmark/`); the per-page results are in `results/benchmark/`, and the raw Kaggle run (page
images, model output, log) is in `runs/kaggle/bench_v1/` with a clickable per-page index in
[`runs/kaggle/bench_v1/index.md`](runs/kaggle/bench_v1/index.md).

To rebuild the answer keys and re-score reader A on CPU (image readers are read from the Kaggle run's output):

```bash
python benchmark/xbrl_key.py data/tdnet results/benchmark/keys
python benchmark/score.py data/tdnet results/benchmark/keys runs/kaggle/bench_v1/bs-parser/vlm_out results/benchmark
```

| reader | exact pages | numbers right | marked `verified` | of those, exact | silent errors | time per page |
|---|---:|---:|---:|---:|---:|---:|
| A · PDF text layer (CPU) | 50/58 (86%) | 2,970/2,972 | 27 | 27 (100%) | **0** | 0.15 s |
| B · PaddleOCR-VL-1.6, official pipeline | 28/58 (48%) | 2,972/2,972 | 22 | 15 (68%) | 7 | 30 s |
| B · same model, whole page (transformers) | 0/58 | 913/2,972 | 2 | 0 | 2 | 27 s |

What it shows:
- **Text layer**: every page it marked `verified` was exact. All 23 exact pages it still flagged are the second
  page of a two-page balance sheet: the title, and sometimes half of an identity (負債合計 on page 1, 負債純資産合計
  on page 2), are on the page before. Its misses: IFRS layouts (a 注記 notes column, the unit printed above each
  column, a label on two lines) and one date bug: the fiscal-period label 「令和９年２月期」 in a running header was
  read as a date.
- **Image pipeline**: all 2,972 numbers right; what it gets wrong is characters in labels. Some are real look-alike
  misreads (繰延 read as 線延 eleven times, 勘定 as 期定), the rest are Chinese forms or other spellings of the same
  word (剰余金 → 剩余金, ソフトウエア → ソフトウェア). The checks verify numbers and structure, not spelling, so the 7
  pages whose only errors were in labels were marked `verified`.
- **Arbitration** added nothing here: it settles numbers, and the two readers agreed on every number.

## Beyond balance sheets: one representation for every page type

Tables are one case. Ur AI's showcase also covers charts, diagrams, forms and receipts. For those, the representation
(`bsparse/docgraph.py`) is a **grounded, typed graph**. It is a side branch today: tables convert into it
(`from_table`), but the table path above does not go through it, and the converters for other page types are planned.
- **Nodes** are page elements: text, a value if there is one, and provenance (page, box, reader).
- **Edges** are typed relations: `parent_of`, `in_row` / `in_column`, `flows_to` with branch labels, `oversees`, `member_of`, `covers`, `refers_to`.
- **Constraints** are what the page must satisfy: a `sum` judged with the rounding model, `count`, `tree`, labelled `exits`, `reach`.

Mermaid is generated from the graph. `tests/test_docgraph.py` covers five page types, using values from Nebula's public showcase (the graphs are typed in by hand):

| page type | constraints checked | showcase question answered from the graph | reading error caught |
|---|---|---|---|
| balance sheet | 20 sums + row tree | – | (see stress test) |
| waterfall chart | end = start + steps (gap −1, rounding); change = steps; bracket = covered steps; cost breakdown | which factor pulled profit down most | – |
| receipt | total = items; 8% = ※ items; 10% = others; total = buckets; change = paid − total; item count | what the reduced-rate items add up to | 972 read as 927 |
| flowchart | decisions have distinct labelled branches; every step reachable | first step if consciousness is abnormal | branch label dropped |
| org chart | one chain of command (tree); `oversees` vs `assists` edges | who is directly above デジタル審議官 | unit wired to two bosses |

**Structure from numbers alone** (`bsparse/discover.py`). The sum constraints don't have to be hand-written. With every
label and all indentation deleted from the sample page, discovery recovers all 10 relations (20 checks). It also finds
subtraction (income statements) and totals in both directions (matrix tables such as changes in equity).

Related work this follows:
- Document structure as a graph of layout elements with spatial and logical edges (GraphDoc / gDSA, ICLR 2025).
- Forms as entities plus links (FUNSD, XFUND including Japanese, SRFUND).
- Tables scored by cell adjacency relations or as grids (GriTS).
- Flowcharts as mermaid / Graphviz graphs scored by node and edge F1.
- Charts as data table plus encoding.
- XBRL calculation linkbases, whose weighted summation arcs are the same objects as the `sum` constraints here.

## Design

![Architecture](docs/architecture/architecture.png)

Source: [`docs/architecture/architecture.tex`](docs/architecture/architecture.tex) (TikZ), with a vector PDF next to it.
Solid boxes are implemented; dashed boxes are planned.

```
PDF page ──────┬─ reader A: PDF text layer (exact characters + positions, CPU)
               │
image only ────┴─ reader B: document VLM on the page image (PaddleOCR-VL-1.6 on a free T4, or Gemini, or Nebula)
(scan, screenshot)   │
                     ├─ normalize   △ → minus, － → nil, ① → note, NFKC + Chinese forms (单 → 単), unit, dates (eras too), statement
                     ├─ structure   from indentation, labels, or the numbers alone
                     ├─ identities  balance sheets: label rules; any other table: found from the numbers (rows and columns)
                     ├─ verify      every identity with the exact rounding model, signs, header, structure
                     ├─ arbitrate   reader disagreements settled jointly by the arithmetic; ties → human review
                     └─ output      JSON (canonical) + Markdown + CSV + check report + overlay image
offline:  scoring against the answer keys (exact match, TEDS); error-injection stress test;
          held-out benchmark: 30 TDnet filings, answer keys from the filers' own inline XBRL
side:     docgraph: any page as a typed graph (nodes, edges, constraints); tables convert into it (tested on 5 page types)
planned:  converters for charts, diagrams and forms into docgraph
```

Scanned pages have no reader A. There, two image readers play both roles.

### Keep the architecture diagram up to date

**Rule: any change to the overall architecture must update the diagram in the same commit.** Update all of these together:
- `docs/architecture/architecture.tex`
- the rebuilt `.pdf` and `.png` next to it
- the text sketch above

These count as architecture changes:
- adding, removing, renaming or merging a module, reader, check or output;
- changing what feeds what (the arrows);
- a part moving from planned (dashed) to implemented (solid), or back;
- changing where something runs (CPU or free T4 GPU).

How to update:
1. Edit `docs/architecture/architecture.tex`. Colors are defined at the top, and every box has explicit coordinates, so moving one box doesn't shift the others.
2. Rebuild:
   `cd docs/architecture && pdflatex architecture.tex && pdftoppm -png -r 300 -singlefile architecture.pdf architecture`
   On Overleaf, compile there and download the PDF instead.
3. Open the PNG and check that no labels or arrows overlap.
4. Update the text sketch above and the Repository list below to match.
5. Commit the `.tex`, `.pdf` and `.png` together with the code change.

## Compute budget: free GPUs only

Everything except reader B runs on CPU. [`notebooks/reader_b_free_t4.ipynb`](notebooks/reader_b_free_t4.ipynb) runs on a free
Colab or Kaggle **T4**:
- **PaddleOCR-VL-1.6** (0.9B parameters, Apache-2.0) through the official pipeline.
- A `transformers` fallback in **float32**, because the T4 has no bfloat16 (about 4 GB, fits easily).
- An optional **Gemini free-tier** cell as a frontier reference.

The notebook logs seconds per page and peak GPU memory, then scores each reader against the answer key and arbitrates it with reader A.

## Repository

```
bsparse/textlayer.py   reader A (pdfplumber; MIT; PyMuPDF avoided because it is AGPL)
bsparse/vlmread.py     reader B adapter: HTML / Markdown / OTSL table text -> table
bsparse/tree.py        hierarchy: sections, items, totals, depreciation and net rows
bsparse/verify.py      label-free checks + rounding model + suspect localization
bsparse/align.py       scoring vs an answer key, reader comparison, joint arbitration
bsparse/teds.py        TEDS, for comparison with published benchmarks
bsparse/overlay.py     draws check status on the page image (results/overlay_*.png)
bsparse/discover.py    sum structure from the numbers alone (down rows and across columns)
bsparse/generic.py     pages that are not balance sheets: identities found from the numbers, then checked
bsparse/docgraph.py    one representation for any page: typed graph + constraints, mermaid view
docs/architecture/     architecture figure (TikZ source, PDF, PNG): keep it current, see Design
docs/report/           short report: report.tex (XeLaTeX: xelatex report.tex, twice) and report.pdf;
                       make_figures.py builds its sample-page figures from results/ (nothing typed by hand)
data/sample/           the sample page (PDF)
data/gold/             answer keys with provenance: the sample page (reviewed) and the two image-only pages
data/extra/            image-only test pages: a segment table and a Meiji-era Bank of Japan ledger
data/tdnet/            benchmark inputs: 30 TDnet earnings-release PDFs (pdf/) and their inline XBRL (xbrl/)
results/extra_pages/   reader B's tables and check reports for those two pages (Kaggle run 6); raw/ holds the
                       model's own text
experiments/           error-injection study
notebooks/             free-T4 notebook for reader B
kaggle_run/            unattended Kaggle T4 run: tests, stress test, every reader on every page, scoring;
                       review_markdown.py turns a downloaded run into one Markdown file to read
benchmark/             held-out TDnet benchmark: collect.py (sample + manifest.json), xbrl_key.py (answer
                       keys from the filers' inline XBRL), score.py (every reader, every page);
                       reader_gemini.py runs a Gemini model on the same page images (needs an API key
                       that can generate; not run yet, the free-tier key tried was refused)
results/benchmark/     per-page benchmark scores, answer keys (keys/), summary.json and report.md
runs/kaggle/           downloaded Kaggle outputs, kept as evidence (results, page images, model output, logs;
                       the code copies each run carried were dropped, the code at the root is current):
                         v1, v3, v5, v6        sample-page runs (v6 is the latest; review.md shows every table)
                         bench_v1              the 58-page benchmark run (index.md links every page)
                         bench_v1_quick        a short smoke run of the benchmark kernel
```

## Limits and next steps

- **Labels from images** (the benchmark's only silent errors): on PDF pages, take labels from the text layer, since arbitration settles only numbers today; on image-only pages, check labels against the EDINET taxonomy's label list, which would flag 線延税金負債.
- **Multi-page sheets**: link the pages of one statement. On the benchmark this would remove all 23 false alarms and add the cross-page identity 資産合計 = 負債純資産合計. Within a page, grand totals already work.
- **Labels**: label rules cover JP-GAAP. IFRS pages (非流動資産, 資本合計, …) need their patterns added, and so do the 注記 column and per-column units (5 of the benchmark's 10 IFRS pages were exact). The English labels come from a small unofficial glossary; the EDINET taxonomy's English labels should replace it.
- **Dates**: a fiscal-period label such as 「令和９年２月期」 must not be read as a date (found by the benchmark).
- **Fresh test set**: after these fixes, draw a new sample (another seed, without these 30 filings) and measure once; this sample has now been looked at.
- **Research direction**: the verifier is a reward that needs no labels, and XBRL gives exact labels for free. Together they support SFT and RL (for example GRPO) of a small open VLM, which is feasible on free GPUs at the 1B scale.
