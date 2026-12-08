# Tasks: the tests views of case C13

Order for the 1.02.000 line. One implementer brief from the main session, test first; no bake. It has no dependency on the
engine adoption and can run beside it, since it touches only `frontend/src/workbench/c13/`, the shared table's label
function and this feature's folder.

| Task | What | Depends on | Size |
|---|---|---|---|
| T1 | Bring this folder into the product as `docs/design/features/c13-tests-views/` with its line in `.status-allow` (`c13-tests-views: planned in 1.02.000 (E13-C13); its gates are written by tasks T2 to T4 and the folder is live by the 1.02.000 release run`); `scripts/check_sdd.py` exits 0 | - | S |
| T2 | The test file `frontend/src/workbench/c13/tests-views.test.tsx`, red first: the two sub-views on the six committed variants in both languages (CT-1321, CT-1322, CT-1323), the labels (CT-1324), the row in focus (CT-1325) | T1 | M |
| T3 | The code: the label parameter of the shared table and C13's labels; the Tests sub-view of the PLA group; the two sub-views of the Desk back-test group; the descriptor's fields (CT-1326); the Spanish test (CT-1328); the tests of C03, C08, C09 and C20 unchanged and green | T2 | M |
| T4 | The measured gate over C13 with the new sub-views at five sizes, both themes and both languages (CT-1327), the captures of the two sub-views at 1280 by 800 and 390 by 844 read by the main session, the adversarial test of `validation.md`, the changelog fragment; then `Status: live` in the four files and the line removed from `.status-allow` | T3, a quiet machine | M |
