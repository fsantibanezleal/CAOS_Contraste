# Tasks: the exceedance curve of case C10

Order for the 1.02.000 line. Two implementer briefs from the main session, test first. The producer unit (E13-C10a) is
committed BEFORE the one re-bake of every case (unit E11), beside the producer-text units, and declares the path it adds
(`outputs.rungs[*].distribution.exceedance`) so the classification of the re-bake reads it as this unit's and not the
engine's. The frontend unit (E13-C10b) follows the re-bake.

| Task | What | Depends on | Size |
|---|---|---|---|
| T1 | Bring this folder into the product as `docs/design/features/c10-exceedance/` with its line in `.status-allow` (`c10-exceedance: planned in 1.02.000 (E13-C10a, E13-C10b); its gates are written by tasks T2 to T6 and the folder is live by the 1.02.000 release run`); `scripts/check_sdd.py` exits 0 | - | S |
| T2 | The producer's tests, red first: `tests/c10/test_c10_exceedance.py` bakes one loan type at the reduced scale of the case's tests and holds CT-1121 (thirteen entries in order, on every rung that ran), CT-1122 (losses never decreasing, the two VaR levels equal to `measures`), CT-1123 (the null rule, reached by the reduced bake), the determinism of two bakes | T1 | M |
| T3 | The producer: the list of probabilities in `params.py`, one function per source of a rung's quantile in `ladder.py` (closed form, closed form plus adjustment, order statistic, weighted order statistic, lattice), the field in `documents.py`; the schema and the catalog row of `c10-outputs` at the minor step with its History row, `scripts/check_contract_versions.py --update`; the case's document tests still green on the committed documents (the field is optional); no committed document re-baked by this unit | T2 | M |
| T4 | After the re-bake: the views' tests, red first, `exceedance.test.tsx` (planned, in `frontend/src/workbench/c10/`) on the five committed loan-type variants (the two correlation-grid variants carry no ladder and keep their views) and every rung that ran, in both languages (CT-1125 to CT-1128), the descriptor (CT-1129), the Spanish test (CT-1130); the tests of ruling 7 in `e13f3.test.tsx` restated for the density's new cut | T3, E11 | M |
| T5 | The views: the exceedance sub-view first in the Capital group, the density second with its new cut and note, the short mark labels under 760 px; the contract's major step that makes the field required, with the test that a document without it fails; `tsc --noEmit` and every test file of the folder green | T4 | M |
| T6 | The measured gate over C10 with the two sub-views at five sizes, both themes and both languages on every variant (CT-1131); the captures of the two sub-views for every variant and rung at 1280 by 800 and 390 by 844 read by the main session; the figure of the case page through the wiki's generator (CT-1132); the adversarial tests of `validation.md`; the changelog fragment; then `Status: live` in the four files and the line removed from `.status-allow` | T5, a quiet machine | M |

Not in these tasks, recorded where they belong: a notebook on reading a tail from the exceedance curve (the notebooks unit
of the line, with the coverage map); the report's C10 section, which may show the same curves (the report unit of the
line).

## Convergence verdict

The verdict of this feature is generated, never written by hand. Every requirement of [`requirements.md`](requirements.md) has its row, with its gate and the gate's result in the release run, in [`../release-1-0/verdict.md`](../release-1-0/verdict.md) (filter the `feature` column by `c10-exceedance`). `scripts/convergence_verdict.py` writes that document from the result files of the release run; the procedure is in [`../release-1-0/design.md`](../release-1-0/design.md).
