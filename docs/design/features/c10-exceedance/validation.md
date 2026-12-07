# Validation: the exceedance curve of case C10

Status: live

Each requirement of [`requirements.md`](requirements.md) with the defect a gate must catch. A gate that passes on the
planted defect is not a gate. The plants live in `tests/product_plants/` when they need the pipeline (the name starts
`test_adversarial_`) and in the frontend test file otherwise.

| requirement | adversarial check | gate |
|---|---|---|
| CT-1121 | a rung that ran written without the list; a list of twelve entries; the probabilities out of order; a list built from the money grid (the first grid loss at which the distribution function reaches the level) instead of the rung's own quantile | `tests/c10/test_adversarial_c10_exceedance.py::test_adversarial_a_rung_without_its_list_twelve_entries_and_probabilities_out_of_order_are_found`; `tests/c10/test_adversarial_c10_exceedance.py::test_adversarial_a_list_built_from_the_money_grid_is_found` |
| CT-1122 | the loss at 0.001 replaced by a second estimate that differs from the VaR in the sixth digit; two entries swapped; the losses at 0.01 or 0.001 null on the granularity or the importance-sampled rung | `tests/c10/test_adversarial_c10_exceedance.py::test_adversarial_a_second_estimate_of_the_var_swapped_entries_and_a_missing_var_level_are_found` |
| CT-1123 | a null between two losses; a leading null without its reason; a trailing null whose reason names no count; a clamped loss (zero) on the granularity rung where its adjusted loss is negative; a list with no loss at all; a reduced bake whose last entries carry the largest scenario loss instead of null | `tests/c10/test_adversarial_c10_exceedance.py::test_adversarial_a_null_between_losses_a_null_without_reason_a_clamped_loss_and_a_list_without_a_loss_are_found` |
| CT-1124 | a document whose entry holds a probability of 0 or of 1, a negative loss, or a null loss without a reason; after the major step, a document without the field | `tests/c10/test_adversarial_c10_exceedance.py::test_adversarial_a_document_without_the_list_fails_the_contract_at_the_major_step` |
| CT-1125 | the view draws one minus the distribution function of the money grid; the reference line drawn at the level instead of one minus the level; the overlay drawn on the large homogeneous portfolio's own rung | `frontend/src/workbench/c10/exceedance.test.tsx::adversarial: a curve drawn from one minus the distribution function of the money grid, a line drawn at the level and an overlay on the first rung are each found by the entry-by-entry reading` |
| CT-1126 | a curve continued past a null loss with the previous value; a point interpolated between two entries | `frontend/src/workbench/c10/exceedance.test.tsx::adversarial: a planted trailing null ends the curve at it, a value carried past it is found, and the note says at which probability and why` |
| CT-1127 | the density's axis cut read from the grid; a mark beyond the range still drawn; the note silent on a rung with 53 percent of its probability at the first loss | `frontend/src/workbench/c10/exceedance.test.tsx::adversarial: a planted list whose loss at 0.05 sits between two grid points ends the axis there exactly, so a cut read from the money grid is found`; `frontend/src/workbench/c10/exceedance.test.tsx::adversarial: a mark beyond the cut that is still drawn is found, and the note names each one left out with its value and the sub-view that shows it` |
| CT-1128 | the long mark labels kept at 390 px | `frontend/src/workbench/c10/exceedance.test.tsx::adversarial: the long mark labels kept under 760 px are found by the narrow-label check`; `frontend/scripts/gate.mjs` |
| CT-1129 | a field the views read missing from the descriptor | `frontend/src/workbench/c10/c10.test.tsx::adversarial: a loss curve without its list, with an undeclared entry key or without a probability is a departure the descriptor reports` |
| CT-1130 | an English word in the Spanish note; a number with the English separators in Spanish | `frontend/src/workbench/c10/spanish.test.tsx::adversarial: an English word or an English separator in the Spanish note is found` |
| CT-1131 | a drawing under its stage's floor at 1280 by 800; a row of sub-views wider than a phone without a scroll | `frontend/src/workbench/c10/c10.test.tsx::adversarial: the capital group opens on the exceedance sub-view with the density second, and an order with the density first is found`; `frontend/scripts/gate.mjs` |
| CT-1132 | the figure's entry pointing to a field the document does not hold; a caption that names a rung the figure does not draw | `tests/c10/test_adversarial_c10_exceedance.py::test_adversarial_a_figure_pointing_to_a_field_the_document_does_not_hold_is_refused`; `scripts/make_doc_figures.py` |

What no gate can read, and who reads it: whether the two drawings say the same thing to a reader as the measures table
under them, on every variant and rung, at both sizes. The main session reads the captures of task T6 before the feature is
live.
