# Tasks: the regulatory calculators of SA-CVA, DRC and RRAO (unit E8a)

| Task | What | Depends on | Status |
|---|---|---|---|
| T1 | The numbers: run the three calculators on the design's inputs; the transcriptions and derived cases in `inputs.json` (CT-2601, CT-2602) | none | done |
| T2 | `bake.py`: the case builders, the date check, the seven tables; the producer tests of `tests/regulatory/test_e8a_calculators.py` (CT-2601 to CT-2605) | T1 | done |
| T3 | The contract: schema and fixture generators, the independent checker, `regulatory-calculators` 2.0.0 and its History entry (CT-2604, CT-2611) | T2 | done |
| T4 | The ports and their tests, red then green, at 1e-9 (CT-2606 to CT-2608) | T3 | done |
| T5 | The page: the sub-tab, the three cards, the tables, the case list, the prose in both languages (CT-2609, CT-2610) | T4 | done |
| T6 | The architecture row of the live lane and the changelog fragment | T5 | done |

## Convergence verdict

The verdict of this feature is generated, never written by hand. Every requirement of [`requirements.md`](requirements.md) has its row, with its gate and the gate's result in the release run, in [`../release-1-0/verdict.md`](../release-1-0/verdict.md) (filter the `feature` column by `regulatory-calculators`). `scripts/convergence_verdict.py` writes that document from the result files of the release run; the procedure is in [`../release-1-0/design.md`](../release-1-0/design.md).
