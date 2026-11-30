# Framework card, `tabpfn` (optional extra)

## What and why

A tabular foundation model: a transformer pre-trained on synthetic data that predicts by in-context learning, with
no per-dataset training (TabPFN v2, Hollmann et al. 2025, Nature 637:319-326, DOI 10.1038/s41586-024-08328-6). It is
the open frontier for small samples, which is where credit has the low-default and SME portfolios; the only
credit-specific evidence so far is a conference abstract with preliminary results (De Vos et al. 2025, UNVERIFIED
beyond the abstract). Contraste measures it on the 1,000-record German twin rather than claiming it.

## The method

The training rows and labels are given to the network as context, and the prediction for a test row is one forward pass.
With $`E`$ ensemble members whose predictions the package averages, the raw PD of a record $`x`$ given the training sample
$`\mathcal{D}`$ is $`\bar q(x\mid\mathcal{D})=\frac1E\sum_{e=1}^{E}q_e(x\mid\mathcal{D})`$ and, after the isotonic map
$`\hat g`$ fitted on the calibration slice,

```math
\hat p(x)=\hat g\big(\bar q(x\mid\mathcal{D}_{\mathrm{train}})\big),\qquad E=8.
```

Because no weights are learned from the data, the estimate has no coefficient to inspect and no monotone constraint, so the
rung is a challenger judged on the same tests as the boosted models. Its result is read through the Brier score and the
partition of Murphy into reliability, resolution and uncertainty, and through the skill against the trivial forecast,

```math
\mathrm{BS}=\frac1N\sum_{i=1}^{N}(\hat p_i-y_i)^2=\mathrm{REL}-\mathrm{RES}+\mathrm{UNC},\qquad
\mathrm{UNC}=\bar y(1-\bar y),\qquad \mathrm{BSS}=1-\frac{\mathrm{BS}}{\mathrm{UNC}},
```

with $`\bar y`$ the default rate of the sample; the partition is exact when the forecast is constant within each group.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/06-credit-scoring.tex`
("TabPFN tabular foundation model": equations `cs-tabpfn` and `cs-brier`).

## Install (exact, verified)

The optional extra `data-pipeline/requirements-tabpfn.txt`, not part of the default install:

```bash
.venv-pipeline/bin/pip install --index-url https://download.pytorch.org/whl/cpu torch==2.14.1
.venv-pipeline/bin/pip install -r data-pipeline/requirements-tabpfn.txt   # tabpfn==9.1.0
```

The v2 weights download once into the device models root: `TABPFN_MODEL_CACHE_DIR`, or `<CONTRASTE_MODELS>/tabpfn`.
With neither set, the rung refuses to run rather than write to a user cache. Verified 2026-10-05.

## Usage

```python
from tabpfn import TabPFNClassifier
from tabpfn.constants import ModelVersion

clf = TabPFNClassifier.create_default_for_version(ModelVersion.V2, n_estimators=8, random_state=0, device="cpu")
clf.fit(X_train, y_train)
pd_hat = clf.predict_proba(X_test)[:, 1]
```

## Applying it here

`data-pipeline/pipeline/model/tabpfn_rung.py` is P5, on the German twin only: categorical inputs as integer codes
learned on the training slice and declared as categorical, eight estimators, CPU, a fixed seed. It is calibrated and
tested like every other rung. A bake without the extra skips P5, and the German twin's artifacts then carry no P5 rung.

![Observed default rate against predicted PD for ten bins of 30 records of the 300-record holdout of the German twin, for the scorecard (P1) and TabPFN (P5), with the diagonal of perfect calibration. The scorecard's points scatter about the diagonal; TabPFN's two lowest bins sit above it, with predicted PDs of 0.000001 and 0.006 and one and three defaults of 30 observed. The highest bin of TabPFN predicts 0.718 and observes 0.667, that of the scorecard predicts 0.741 and observes 0.700.](../../figures/fw-tabpfn-german-reliability.svg)

*Figure: P5 beside the scorecard on the one fit that carries it. Read both sets of points against the diagonal: with 30
records per bin a single default moves a point by 0.033, so a scatter of that size is expected; TabPFN's two lowest bins are not that
scatter, since one and three defaults of 30 are observed where its PDs (0.000001 and 0.006) expect almost none. The points come from `data/derived/C01/german-twin.json`. The figure does not show the Brier score or its
partition, and it is the German twin only: the technical report's reliability figures are on the Taiwan fit.*

## Caveats and licence

The code is Apache 2.0. The package's default weights (TabPFN-3.5, and versions 2.5 to 3) are under non-commercial
licences, so the rung selects the v2 weights, under the Prior Labs License v1.1 (Apache 2.0 plus an attribution
clause); the TabPFN view shows that licence and "Built with PriorLabs-TabPFN", and the Context group lists it with
every engine. torch (Apache 2.0 and permissive components) is only
in the extra.
