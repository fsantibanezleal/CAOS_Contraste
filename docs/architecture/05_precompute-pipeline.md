# The staged pipeline

`data-pipeline/run.py` (invoked by path; the product declares no package) exports the contract-1 declarations, bakes
every case of the registry and writes the index. A case module (`data-pipeline/pipeline/cases/`) composes the named
stages:

| Stage | Module | What it does for C01 |
|---|---|---|
| ingest | `stages/ingest.py` | checks that the case may read the source (the registry), that the file on disk is the one the licence manifest pins (its SHA-256), reads it (`io/readers.py`) and passes it through contract 1 with the case's features and rules |
| split | `stages/split.py` | a locked stratified holdout (30%), a calibration slice (20% of the rest), the training slice, and repeated stratified five-fold folds inside it |
| fit (preprocess, feature extraction, train) | `cases/c01_ladder.py`, `model/` | every rung on the training slice: binning and WoE, the penalised fits and PLTR's rules, the EBM, the monotone GBMs, TabPFN on the small case; the calibration maps on the calibration slice |
| infer and evaluate | `stages/evaluate.py` | each rung's PD on each variant's evaluation set; the battery of `riskvalidation`; the curves and tables the views draw |
| export | `stages/export.py`, `core/manifest.py`, `core/lineage.py` | the models and variant artifacts through contract 2, refused if the lineage is not publishable; the gate verdict on the bytes written |
| validate | `core/expect.py` | every named result against the range the case declared before the bake; the bake fails on one outside it |

![Contraste end to end. Sources (public data, generators with a known truth, four licence classes) feed the offline pipeline: ingest, a leakage-safe split, the model ladder, the validation battery and the export of two contracts. The web replays the committed artifacts and recomputes the light parts live, held to the pipeline by parity tests.](../figures/architecture-lanes.svg)

*Figure: the offline lane is the pipeline of this page. Read its box: ingest and contract 1, the leakage-safe split (a
locked holdout of 30%, a calibration slice disjoint from it, every fit on the training slice only), the ladder, the
battery of `riskvalidation` and the export through contract 2, which refuses a link-only or unusable input and checks
each case's expected ranges. The drawing is the app's second architecture drawing (entry `architecture-lanes` of
`docs/figures/figures.json`).*

## The split as a rule

The split stage enforces a protocol, not a method of its own. Let $`D`$ be the labelled sample and $`y`$ its binary outcome;
the split is a partition of $`D`$ into a training slice, a calibration slice and a locked test slice, stratified on the
outcome and disjoint:

```math
\frac{|D_{\mathrm{te}}|}{|D|}=0.30,\qquad \frac{\overline{y}_{\mathrm{te}}}{\overline{y}_{D}}=1,\qquad D_{\mathrm{cal}}\cap D_{\mathrm{te}}=\varnothing,
```

where $`D_{\mathrm{tr}}`$, $`D_{\mathrm{cal}}`$ and $`D_{\mathrm{te}}`$ are the training, calibration and test slices and
$`\overline{y}`$ is the default rate of a slice (equal in the test slice and in the sample up to the rounding of a
stratified draw). Every transform that learns from data (a binning, a scaler, a selection of features) is fitted on
$`D_{\mathrm{tr}}`$ only, and a calibration map on $`D_{\mathrm{cal}}`$. The leakage tests enforce it by perturbation: with
$`\hat\theta(D_{\mathrm{tr}};E)`$ a fitted parameter that may depend on a set $`E`$ of values outside the training
information set, the protocol requires

```math
\hat\theta(D_{\mathrm{tr}};E)=\hat\theta(D_{\mathrm{tr}};E+\delta)\quad\text{for the perturbations }\delta\text{ that the tests draw},
```

that is, every fitted parameter is unchanged, to the last bit, when a value of the test slice is perturbed; a transform
that read the test slice would move under the perturbation and its test would fail. The assumptions are that the rows
are exchangeable inside the single snapshot of C01, so that a random stratified split estimates the held-out
performance on the same population, and that the holdout fraction, the calibration fraction and the folds are
conventions fixed before any model is fitted.

**Where the full treatment is:** the technical report, subsection "Leakage-safe evaluation protocol of each case"
(`manuscripts/contraste-technical-report/sections/17-proposed.tex`): its two equations are the split and the invariance stated above.

## Running a bake

A bake of every C01 fit and variant takes about 12 minutes on a workstation (the Taiwan ladder about 3.5, PLTR's
cross-validation the longest part). Run a sandbox bake with `--output <dir>`; the canonical bake, which writes
`data/derived/`, is a release operation.
