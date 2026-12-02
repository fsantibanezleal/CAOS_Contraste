# The lane gate

`data-pipeline/pipeline/core/gate.py :: classify_lane()` decides, per artifact and by measurement, whether a
computation is light enough to be rerun live in the browser:

- its engine is pure Python with its wheels in the live set (`numpy`, `scipy`, `statsmodels` and the pure
  `riskvalidation` wheel: the set a Pyodide runtime could host, which makes the gate an offline proxy for a lane that is not wired,
  see [04](04_live-lane.md)), and
- one run finishes within `RUN_MS_GATE` (1500 ms), and
- the artifact is within `TRACE_BYTES_GATE` (256 KiB).

Otherwise the artifact is `precompute`: the pipeline bakes it and the web replays it. Every C01 artifact is
`precompute`: its rungs need LightGBM, XGBoost, InterpretML and optbinning, and a fit takes seconds to minutes. The
verdict and its reasons are written into the artifact's `lane` block and into its manifest entry (`gate`), and
`scripts/check_artifacts.py` fails when the two disagree.

![The lane gate, classify_lane in data-pipeline/pipeline/core/gate.py. It receives four measures of an artifact and always runs four tests in this order: the engine is pure Python, its wheels are in the live set, a run takes at most 1500 ms, the trace is at most 256 KiB. A failed test records a reason. With any reason the lane is precompute, otherwise live. The verdict dictionary becomes the lane block of the artifact and the lane and gate of its manifest entry, and check_artifacts.py fails when the gate's lane differs from the entry's lane.](../figures/lane-gate-decision.svg)

*Figure: the decision of `classify_lane()`, in the order of the code. The first bullet above is two tests, the engine and its
wheels, so the gate runs four tests, not three, and it always runs all four (there is no early return): every failed test
appends its reason, so an artifact that is both too slow and too large carries both reasons. The lane is `live` only when
no reason was recorded. The dictionary the gate returns holds the lane, the engine flag, the wheels, the trace size, the two
budgets and the reasons; the measured run time decides the verdict but is deliberately not stored, so that a re-run does not
dirty git. The artifact's `lane` block takes the lane and the reasons, and the manifest entry takes the lane and the whole
dictionary (`gate`). The drawing is entry `lane-gate-decision` of `docs/figures/figures.json`.*

The export stage calls the gate with the engine flag false for every artifact it writes (`data-pipeline/pipeline/stages/export.py`),
because every bake runs on the pipeline's engines: each committed artifact therefore carries the lane `precompute` with that
reason, and none carries `live`. What the reader's browser recomputes is not a re-run of an artifact: it is the arithmetic of
the TypeScript ports on committed records, described on [the live lane page](04_live-lane.md).

![Contraste end to end. Sources (public data, generators with a known truth, four licence classes) feed the offline pipeline: ingest, a leakage-safe split, the model ladder, the validation battery and the export of two contracts. The web replays the committed artifacts and recomputes the light parts live, held to the pipeline by parity tests.](../figures/architecture-lanes.svg)

*Figure: the lanes the gate chooses between. Read the offline box (the export step writes the artifact and its verdict),
the replay box (what a `precompute` artifact becomes in the web) and the live box (the arithmetic on committed records
described next). The drawing is the app's second architecture drawing (entry `architecture-lanes` of
`docs/figures/figures.json`); the tests of the gate are in the figure above.*

What the web recomputes live is not an engine run: it is arithmetic on committed records (adding a points table,
adding the EBM's term scores, comparing p-values with the reader's thresholds, interpolating a cut-off curve), held
to the pipeline by parity tests ([04](04_live-lane.md)).

The web has its own gate, measured on the built site: `npm run gate` (`caos-shell-gate`, see [07, deploy](07_deploy.md)).
