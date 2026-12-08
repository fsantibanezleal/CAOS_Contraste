# Requirements: the tests views of case C13 (unit E13-C13 of the 1.02.000 line)

Status: planned

EARS (Mavin et al., RE'09, doi:10.1109/RE.2009.9). Every requirement names the gate that fails when it is violated.
Design: [`design.md`](design.md). Tasks: [`tasks.md`](tasks.md). Validation: [`validation.md`](validation.md). The case is
[`../c13/`](../c13/requirements.md); nothing of its bake, its documents or its contracts changes.

| ID | Requirement | Gate |
|---|---|---|
| CT-1321 | WHEN the C13 instrument shows its PLA group, THE workbench SHALL offer a sub-view named Tests (Pruebas) that prints, through the shared tests table, every row of the variant's `tests` whose `test_id` is `market.pla_test`: the statistic and the p-value when the test ran, the reason when it did not, the light under the committed policy and its reference. | `frontend/src/workbench/c13/tests-views.test.tsx` |
| CT-1322 | WHEN the C13 instrument shows its Desk back-test group, THE workbench SHALL offer two sub-views, the back-test as it is today and one named Tests (Pruebas) that prints every row of the variant's `tests` whose `test_id` is `market.desk_backtest`, one row per level, in the document's order. | `frontend/src/workbench/c13/tests-views.test.tsx` |
| CT-1323 | THE two tests sub-views SHALL print exactly the rows of the document: as many rows as the document holds for the test, no row of another test, and no number that is not a field of the row at the precision the shared table gives every case. | `frontend/src/workbench/c13/tests-views.test.tsx` |
| CT-1324 | WHEN the shared tests table labels a row of C13, THE label SHALL read a row without a segment as the desk (la mesa), never as the whole portfolio, and a row whose segment is `alpha=<a>` as the level of the back-test (the 97.5 percent level, the 99 percent level) in the shell's number form of the language. | `frontend/src/workbench/c13/tests-views.test.tsx`, `frontend/src/workbench/c03/e13f1.test.tsx` |
| CT-1325 | WHEN the level chosen in the rail is one of the levels of the back-test rows, THE Tests sub-view of the Desk back-test group SHALL mark that row and only that row as the one in focus, with an attribute a test reads and with words, never with colour alone. | `frontend/src/workbench/c13/tests-views.test.tsx` |
| CT-1326 | THE C13 descriptor SHALL declare the fields of the `tests` rows the two sub-views read, so that the conformance test of the descriptors covers them on every committed variant. | `frontend/src/workbench/c13/c13.test.tsx` |
| CT-1327 | WHEN the measured gate walks C13 at five sizes, both themes and both languages with the two new sub-views, THE site SHALL pass every check. | `frontend/scripts/gate.mjs` (G1 to G14) |
| CT-1328 | THE Spanish text of the two sub-views SHALL hold no English word outside a marked source name, and both languages SHALL state the same content. | `frontend/src/workbench/c13/spanish.test.tsx` |
| CT-1329 | WHEN the Tests sub-view of the PLA group or of the Desk back-test group prints its rows, THE sub-view SHALL draw over them the replications the row was taken from (the zones of the statistic chosen in the rail, or the exceptions at the level chosen in the rail) as a bar chart, so that the card is a drawing over the rows and not one or two rows alone in a card of the instrument's size (G6, release 1.03.001). | `frontend/src/workbench/gate-1-03-001.test.tsx::F4: on every committed variant, in both languages, the PLA and the desk Tests views each draw one bar chart over the shared tests table` |
