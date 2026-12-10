# What "correct" means

A balance-sheet page is a set of facts: *(row, period) → value*, plus a header (statement, unit, periods).
A parse is useful only if every fact is right, so the definition is strict.

## Definition

A parsed page is **correct** if and only if:

1. **Rows**: every printed row appears exactly once, in order, with its label (compared after Unicode NFKC and whitespace removal).
2. **Hierarchy**: every row has the right parent. For example, 減価償却累計額 (accumulated depreciation) sits under the gross item it reduces, and 流動資産合計 (total current assets) closes 流動資産 (current assets).
3. **Values**: every cell is the exact signed integer in the stated unit. `－` (nil) is not zero, and `△0` (a negative amount below one unit) is not `0`.
4. **Header**: statement type, unit and period end dates are right.

Anything less is wrong, however similar it looks. One wrong digit makes a balance sheet unusable for analysis.

## How it is measured

**With an answer key (offline evaluation)**
- *Page exact-match*: the headline number.
- *Cell, label and parent accuracy*: diagnostics that show where pages fail.
- *TEDS*: reported only for comparison with published results. In our experiment, a table with one wrong number still scores about 0.999.

**Without an answer key (every page in production)**
- *Accounting identities* (sums, net = gross + adjustments, grand totals), each judged with an **exact rounding model**. Every printed figure is the yen amount cut (切捨て) or rounded (四捨五入) to the unit. So the gap between a printed total and the sum of its printed lines has a known range. Under truncation with *p* positive and *q* negative lines, that range is [−q, p−1]. The page's own gaps show which convention the company uses.
- *Sign rules*: contra accounts (減価償却累計額, 貸倒引当金) are never positive, and other assets are never negative.
- *Header and structure checks*.
- *Coverage*: the share of numbers that take part in at least one identity. A number outside every identity cannot be checked by arithmetic.
- *Verdict* (`verified` / `flagged`) plus *suspects*: the cells to re-read first.

**Business metric**
- *Silent-error rate*: pages marked `verified` that are actually wrong, measured on pages with an answer key, against the share of pages accepted without review. A wrong page that reaches a customer unflagged costs more than a flagged one.

**Cost**
- Seconds per page, peak GPU memory and cost per 1,000 pages for each reader.

## Where answer keys come from

- **Sample page**: PDF text layer, plus all 20 identities, plus a visual review of every row. Provenance is recorded in the gold file. Because it comes from reader A's own source, it is used to score image readers, not reader A.
- **At scale**: the filer's own XBRL (EDINET API `type=5` CSV, or TDnet XBRL), which carries the same numbers as the PDF. No VLM is involved in making the answer key.

## What the checks cannot see (measured, see `results/inject_errors.md`)

- **Units-digit misreads** that stay inside the rounding gap: 22% slip through (55% with a naive ±n tolerance).
- **Values on the wrong row** within one group: 60% slip through, because the sum is unchanged. This page's own correction notice looks like this kind of error: two figures are underlined as corrected, and no total is.

That is why the design has a **second, independent reader** and **arbitration**. Linked disagreements are decided jointly by the arithmetic, and ties go to a human.
