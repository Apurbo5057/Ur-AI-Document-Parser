# bs-parser: balance-sheet pages to tables that check themselves

Turns a Japanese balance-sheet page (連結貸借対照表) into a structured table: rows, hierarchy, signed values, unit and periods.
It also checks the result **without an answer key**, using the page's own accounting identities and an exact model of
how the company rounded its figures. Wrong tables are flagged before anyone uses them, and the system points at the
cells to re-read.

What "correct" means and how it is measured: [`docs/correctness.md`](docs/correctness.md).

## Quick start (CPU only, any laptop / Colab / Kaggle)

```bash
pip install -r requirements.txt
python -m bsparse parse data/sample/balance_sheet_after_correction.pdf --out out   # table + checks
python -m pytest -q                                                                # 6 end-to-end tests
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

## Beyond balance sheets: one representation for every page type

Tables are one case. Ur AI's showcase also covers charts, diagrams, forms and receipts. So the core representation
(`bsparse/docgraph.py`) is a **grounded, typed graph**:
- **Nodes** are page elements: text, a value if there is one, and provenance (page, box, reader).
- **Edges** are typed relations: `parent_of`, `in_row` / `in_column`, `flows_to` with branch labels, `oversees`, `member_of`, `covers`, `refers_to`.
- **Constraints** are what the page must satisfy: a `sum` judged with the rounding model, `count`, `tree`, labelled `exits`, `reach`.

Markdown and mermaid are generated from the graph; the graph is the source of truth. `tests/test_docgraph.py` covers five page types, using values from Nebula's public showcase:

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
                     ├─ docgraph    typed graph: nodes, edges, constraints
                     ├─ identities  balance sheets: label rules; any other table: found from the numbers (rows and columns)
                     ├─ verify      every identity with the exact rounding model, signs, header, structure
                     ├─ arbitrate   reader disagreements settled jointly by the arithmetic; ties → human review
                     └─ output      JSON (canonical) + Markdown + CSV + check report + overlay image
offline:  scoring against the answer keys (exact match, TEDS); error-injection stress test;
          held-out benchmark: 30 TDnet filings, answer keys from the filers' own inline XBRL
planned:  converters for charts, diagrams and forms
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
data/gold/             answer keys with provenance: the sample page (reviewed) and the two image-only pages
data/extra/            image-only test pages: a segment table and a Meiji-era Bank of Japan ledger
experiments/           error-injection study
notebooks/             free-T4 notebook for reader B
kaggle_run/            unattended Kaggle T4 run: tests, stress test, every reader on every page, scoring;
                       review_markdown.py turns a downloaded run into one Markdown file to read
benchmark/             held-out TDnet benchmark: collect.py (sample + manifest.json), xbrl_key.py (answer
                       keys from the filers' inline XBRL), score.py (every reader, every page)
```

## Limits and next steps

- **Answer keys at scale**: pair 20–30 more balance-sheet pages with the filers' XBRL (EDINET `type=5` CSV or TDnet XBRL). This turns the one-page result into a benchmark with a silent-error rate.
- **Multi-page sheets**: the cross-page identity 資産合計 = 負債純資産合計 needs page linking. Within a page, grand totals already work.
- **Labels**: label rules cover JP-GAAP. IFRS pages (非流動資産, 資本合計, …) need their patterns added. The English labels come from a small unofficial glossary; the EDINET taxonomy's English labels should replace it.
- **Research direction**: the verifier is a reward that needs no labels, and XBRL gives exact labels for free. Together they support SFT and RL (for example GRPO) of a small open VLM, which is feasible on free GPUs at the 1B scale.
