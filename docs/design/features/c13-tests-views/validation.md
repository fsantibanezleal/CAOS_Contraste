# Adversarial validation: the tests views of case C13

Status: planned. A gate written "planned (task T4)" names the test that task writes; it is in backticks once the file exists.

One row per requirement of [`requirements.md`](requirements.md): what is planted, and the test that plants it and asserts that
the clean state passes and the planted state fails. The web tests render the views on the server from the committed
documents; a plant is a changed copy of a document or of a prop, never an edit of a committed file.

| requirement | adversarial check | gate |
|---|---|---|
| CT-1321 | the `market.pla_test` row of a copy of a variant is removed: the Tests sub-view of the PLA group says that the variant carries no row for the view and prints no number | planned (task T4): `frontend/src/workbench/c13/tests-views.test.tsx` |
| CT-1322 | one of the two `market.desk_backtest` rows of a copy is removed: the sub-view prints one row, and the test that counts the rows against the document fails on the unplanted expectation | planned (task T4): `frontend/src/workbench/c13/tests-views.test.tsx` |
| CT-1323 | a row of another test id is added to a copy: neither sub-view prints it | planned (task T4): `frontend/src/workbench/c13/tests-views.test.tsx` |
| CT-1324 | the none-label is left at the credit cases' default: the test that refuses "whole portfolio" in a C13 view fails; a segment `alpha=0.05` that the selection does not know is printed as written and named by the test | planned (task T4): `frontend/src/workbench/c13/tests-views.test.tsx` |
| CT-1325 | the rail's level is set to each level in turn: exactly one row carries the focus mark each time; with a level no row holds, none does | planned (task T4): `frontend/src/workbench/c13/tests-views.test.tsx` |
| CT-1326 | a field the sub-views read is renamed in a copy of a document: the conformance test of the descriptor names the field | planned (task T4): `frontend/src/workbench/c13/c13.test.tsx` |
| CT-1327 | local-only: the measured gate needs a built site and a browser; the release run walks C13 and its record is the gate's report | planned (task T4): `frontend/scripts/gate.mjs` |
| CT-1328 | an English word is left in the Spanish label of a sub-view: the Spanish test names it | planned (task T4): `frontend/src/workbench/c13/spanish.test.tsx` |
| CT-1329 | The drawing of one sub-view is returned empty in a copy: the test that counts the bar charts of the two sub-views on the six variants names it (local-only: needs node and the installed frontend packages) | `tests/adversarial/test_adv_web.py::test_ct1329_a_tests_sub_view_without_its_chart_is_found` |
