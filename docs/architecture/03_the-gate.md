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

![Contraste end to end. Sources (public data, generators with a known truth, four licence classes) feed the offline pipeline: ingest, a leakage-safe split, the model ladder, the validation battery and the export of two contracts. The web replays the committed artifacts and recomputes the light parts live, held to the pipeline by parity tests.](../figures/architecture-lanes.svg)

*Figure: the lanes the gate chooses between. Read the offline box (the export step writes the artifact and its verdict),
the replay box (what a `precompute` artifact becomes in the web) and the live box (the arithmetic on committed records
described next). The drawing is the app's second architecture drawing (entry `architecture-lanes` of
`docs/figures/figures.json`); it does not draw the three tests of the gate in order, because the wiki's figure generator
draws only the app's architecture drawings and charts of committed data, and the app has no drawing of the gate.*

What the web recomputes live is not an engine run: it is arithmetic on committed records (adding a points table,
adding the EBM's term scores, comparing p-values with the reader's thresholds, interpolating a cut-off curve), held
to the pipeline by parity tests ([04](04_live-lane.md)).

The web has its own gate, measured on the built site: `npm run gate` (`caos-shell-gate`, see [07, deploy](07_deploy.md)).
