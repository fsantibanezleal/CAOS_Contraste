# Framework card, `interpret` (the explainable boosting machine)

## What and why

The explainable boosting machine, a GA2M: g(E[y]) = beta_0 + sum_j f_j(x_j) + sum_(i,j) f_ij(x_i, x_j), with shape
functions learned by cyclic gradient boosting at a low learning rate and with bagging (Lou et al. 2013; Nori et al.
2019, arXiv 1909.09223). For credit it is a boosted scorecard: each shape function reads as a points table, so reason
codes are exact for the main effects, and monotone constraints are applied at fit time. It is the glass-box
challenger of the ladder (dossier 04 B.2).

## The method

The model form is a generalised additive model with pairwise interactions,

```math
g\big(\mathbb{E}[y\mid x]\big)=\beta_0+\sum_{j}f_j(x_j)+\sum_{(i,j)\in\mathcal{P}}f_{ij}(x_i,x_j),
```

where $`g`$ is the logit link, each $`f_j`$ is a shape function learned by cyclic gradient boosting (a very small step applied
to one term at a time, in turn, with bagging), and $`\mathcal{P}`$ is the set of detected pairs. After the fit the additive
logit is exported as data. With $`T`$ terms, $`b_t(x)`$ the bin of the record on the inputs of term $`t`$ and $`s_t`$ the score
array of that term,

```math
\eta(x)=\beta_0+\sum_{t=1}^{T}s_t\big[b_t(x)\big],\qquad p(x)=\hat g\!\Big(\frac{1}{1+e^{-\eta(x)}}\Big),
```

where $`\hat g`$ is the isotonic calibration map, fitted on the calibration slice as the nondecreasing function that
minimises $`\sum_i(y_i-g(\hat p_i))^2`$ over the calibration rows and clipped to $`[10^{-6},1-10^{-6}]`$ so that a PD stays
inside the open interval the data contracts require. A scorer outside Python needs only $`\beta_0`$, the bins and the arrays
$`s_t`$; that is the export the web's live scorer reads.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/06-credit-scoring.tex`
("Explainable boosting machine (GA2M)": equations `cs-ebm` and `cs-ebm-export`).

## Install (exact, verified)

`interpret-core[required,ebm]==0.7.8` in `data-pipeline/requirements.txt`; the core package without the dashboard.
Verified 2026-10-04 against the repository licence (the wheel's metadata carries no licence field).

## Usage

```python
import numpy as np
import pandas as pd
from interpret.glassbox import ExplainableBoostingClassifier

rng = np.random.default_rng(0)
X = pd.DataFrame({"a": rng.normal(size=4000), "b": rng.normal(size=4000)})
y = (rng.uniform(size=4000) < 1 / (1 + np.exp(1.0 - X.a))).astype(int)
ebm = ExplainableBoostingClassifier(max_bins=64, max_interaction_bins=16, interactions=5, outer_bags=8,
                                    monotone_constraints=[1, 0], random_state=0, n_jobs=1).fit(X, y)
print(ebm.term_names_, ebm.decision_function(X)[:3])
```

## Applying it here

`data-pipeline/pipeline/model/ebm.py` fits P3 with the declared monotone directions on the continuous inputs, five
pairwise terms, at most 64 bins per main term and 16 per pair (the library default is 1024; fewer bins keep the
exported shape functions small and readable), eight outer bags and a fixed seed. `export` writes the binning and the
term scores into the models artifact; `score_logit` evaluates that export without the library and is tested against
the library's own decision function, and the web's live scorer is tested against the exported scores to 1e-9
(CT-105).

![Observed default rate against predicted PD for ten bins of the C01 holdout, for the scorecard (P1) and the explainable boosting machine (P3), with the diagonal of perfect calibration. Both sets of points follow the diagonal from about 5 percent to about 70 percent; the highest bin of the scorecard predicts 71 percent and observes 68 percent.](../../figures/c01-reliability-holdout.svg)

*Figure: the calibrated EBM against the scorecard. Read each set of points against the diagonal: the exported score after
the isotonic map (P3) and the scorecard (P1) both follow the diagonal across the ten bins. The points
come from `data/derived/C01/holdout.json`, entry `c01-reliability-holdout` of `docs/figures/figures.json`. The figure
does not show the shape functions themselves.*

## Caveats and licence

MIT. `monotonize()` does not touch pairwise terms, so a monotone main effect does not make the whole score monotone
in that input when a pair includes it; the pairs are shown in the Model group.
