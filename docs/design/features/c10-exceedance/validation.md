# Validation: the exceedance curve of case C10

Status: planned

Each requirement of [`requirements.md`](requirements.md) with the defect a gate must catch. A gate that passes on the
planted defect is not a gate. The plants live in `tests/product_plants/` when they need the pipeline (the name starts
`test_adversarial_`) and in the frontend test file otherwise.

| Requirement | Planted defect | The gate that must fail |
|---|---|---|
| CT-1121 | a rung that ran written without the list; a list of twelve entries; the probabilities out of order; a list built from the money grid (the first grid loss at which the distribution function reaches the level) instead of the rung's own quantile | `tests/c10/test_c10_exceedance.py` (the count, the order, and on a Gaussian rung of the reduced bake the loss at 0.01 strictly inside two grid points) |
| CT-1122 | the loss at 0.001 replaced by a second estimate that differs from the VaR in the sixth digit; two entries swapped; the losses at 0.01 or 0.001 null on the granularity or the importance-sampled rung | the same file (equality with `measures`, not a tolerance wider than the bake's own; monotone) |
| CT-1123 | a null between two losses; a leading null without its reason; a trailing null whose reason names no count; a clamped loss (zero) on the granularity rung where its adjusted loss is negative; a list with no loss at all; a reduced bake whose last entries carry the largest scenario loss instead of null | the same file |
| CT-1124 | a document whose entry holds a probability of 0 or of 1, a negative loss, or a null loss without a reason; after the major step, a document without the field | `tests/c10/test_c10_documents.py` (schema validation of planted documents) |
| CT-1125 | the view draws one minus the distribution function of the money grid; the reference line drawn at the level instead of one minus the level; the overlay drawn on the large homogeneous portfolio's own rung | `exceedance.test.tsx` (planned, in `frontend/src/workbench/c10/`) (the drawn series compared entry by entry with the document's list; the line's value; no overlay on the first rung) |
| CT-1126 | a curve continued past a null loss with the previous value; a point interpolated between two entries | the same file (the count of drawn points equals the count of entries with a loss) |
| CT-1127 | the density's axis cut read from the grid; a mark beyond the range still drawn; the note silent on a rung with 53 percent of its probability at the first loss | the same file and `e13f3.test.tsx` (the cut equals the list's loss at 0.05; the marks drawn are those inside; the share printed on the commercial and industrial Student-t rung) |
| CT-1128 | the long mark labels kept at 390 px | the same file (the labels at a narrow width hold no unit and no error), and the measured gate at 390 by 844 |
| CT-1129 | a field the views read missing from the descriptor | `frontend/src/workbench/c10/c10.test.tsx` (the conformance test reads every declared field on the five loan-type variants) |
| CT-1130 | an English word in the Spanish note; a number with the English separators in Spanish | `frontend/src/workbench/c10/spanish.test.tsx` |
| CT-1131 | a drawing under its stage's floor at 1280 by 800; a row of sub-views wider than a phone without a scroll | `frontend/scripts/gate.mjs` on the built site, every variant |
| CT-1132 | the figure's entry pointing to a field the document does not hold; a caption that names a rung the figure does not draw | `scripts/make_doc_figures.py --check` and the reader of the page |

What no gate can read, and who reads it: whether the two drawings say the same thing to a reader as the measures table
under them, on every variant and rung, at both sizes. The main session reads the captures of task T6 before the feature is
live.
