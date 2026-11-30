# Framework card, `scikit-learn`

## What and why

The general machine-learning toolkit: stratified splitting and repeated folds, penalised logistic regression,
decision trees and isotonic regression. Each use is a standard estimator with a fixed seed, so the bake stays a pure
function of the inputs and the seed.

## The method

The penalised logistic regression keeps the structure of the scorecard, a logistic model on the weights of evidence, and
replaces the sign-check procedure by a continuous shrinkage: the lasso applied to the logistic log-likelihood. With $`z_i`$
the vector of weights of evidence of applicant $`i`$, $`y_i`$ its outcome and $`\ell`$ the logistic loss, the estimate is

```math
(\hat\beta_0,\hat\beta)=\arg\min_{\beta_0,\beta}\ \|\beta\|_1+C\sum_{i=1}^{N}\ell\big(y_i,\ \beta_0+z_i^{\top}\beta\big),\qquad
\ell(y,\eta)=\log\!\big(1+e^{\eta}\big)-y\,\eta,
```

where $`C\gt 0`$ is the inverse of the penalty strength, as the library defines it: a small $`C`$ sets coefficients exactly to
zero, so the penalty both shrinks and selects. The strength is chosen on the training slice only, by the mean log loss
over the $`|\mathcal{F}|=10`$ validation folds (five folds, two repeats) of a grid $`\mathcal{G}`$,

```math
\hat C=\arg\min_{C\in\mathcal{G}}\ \frac{1}{|\mathcal{F}|}\sum_{(\mathrm{tr},\mathrm{va})\in\mathcal{F}}
\mathrm{LL}\big(y_{\mathrm{va}},\ \hat p_{C}^{\,\mathrm{tr}}(z_{\mathrm{va}})\big),\qquad
\mathcal{G}=\{0.003,\,0.01,\,0.03,\,0.1,\,0.3,\,1\},
```

where $`\mathrm{LL}`$ is the mean logistic log loss and $`\hat p_C^{\mathrm{tr}}`$ the model fitted on the training part of a
fold with strength $`C`$. The penalised logistic tree regression adds non-linear and interaction effects without giving up
the interpretation: a rule is a conjunction of at most two threshold conditions read from a short decision tree,

```math
r_m(x)=\prod_{(j,\,\circ,\,t)\in\mathcal{C}_m}\mathbf 1\big[x_j\ \circ\ t\big],\qquad \circ\in\{\le,\gt \},
```

where $`\mathcal{C}_m`$ is the set of conditions along the path to a leaf; the rule indicators enter, beside the original
variables, the L1 logistic regression above.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/06-credit-scoring.tex`
("Penalised logistic regression": equations `cs-l1` and `cs-cv`; "Penalised logistic tree regression (PLTR)": equation
`cs-rule`).

## Install (exact, verified)

`scikit-learn==1.9.1` in `data-pipeline/requirements.txt`. Verified 2026-10-05.

## Usage

```python
import numpy as np
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

rng = np.random.default_rng(0)
Z = rng.normal(size=(3000, 4))
y = (rng.uniform(size=3000) < 1 / (1 + np.exp(1.3 - Z[:, 0]))).astype(int)
m = LogisticRegression(l1_ratio=1.0, solver="liblinear", C=0.1, max_iter=2000, random_state=0).fit(Z, y)
iso = IsotonicRegression(y_min=1e-6, y_max=1 - 1e-6, increasing=True, out_of_bounds="clip")
calibrated = iso.fit(m.predict_proba(Z)[:, 1], y).predict(m.predict_proba(Z)[:, 1])
```

## Applying it here

- `stages/split.py`: the locked stratified holdout (30%), the calibration slice (20% of the rest) and five stratified
  folds repeated twice inside the training slice (`train_test_split`, `RepeatedStratifiedKFold`).
- `model/penalised.py`: P2a, L1 logistic regression on the WoE inputs, the strength chosen by cross-validated log
  loss over a grid of six values; P2b, PLTR, whose threshold rules come from depth-one and depth-two
  `DecisionTreeClassifier` fits (each leaf at least 5% of the records) and enter an L1 logistic regression.
- `core/calibration.py`: the isotonic map of every machine-learning rung, fitted on the calibration slice only and
  exported as thresholds so the web interpolates the same map.

![The isotonic map that turns the raw probability of a machine-learning rung into the PD, exported as thresholds, for the explainable boosting machine (P3, 58 thresholds, raw scores from 0.011 to 0.982) and for LightGBM (P4, 56 thresholds, raw scores from 0.021 to 0.849), both fitted on the calibration slice of the Taiwan fit. Both are non-decreasing steps that run from the floor of 0.000001 to the ceiling of 0.999999.](../../figures/fw-isotonic-maps.svg)

*Figure: the map `core/calibration.py` exports. Read each curve as a lookup: the raw probability of the rung on the
horizontal axis, the calibrated PD on the vertical one; the flat steps are the ties that make the calibrated PD alone an
unstable ranking, which is why the approval rule breaks ties by the raw score. The thresholds are the `calibration`
entries of the P3 and P4 models in `data/derived/C01/models-taiwan.json`. The figure does not show the L1 penalty path or
the cross-validation grid.*

## Caveats and licence

BSD-3-Clause. scikit-learn 1.9 deprecates `penalty`; the L1 penalty is set with `l1_ratio=1.0`, and the models artifact
lists the coefficients the penalty kept (`selected`). Isotonic regression produces ties (flat steps), so ranking by the
calibrated PD alone is unstable; the approval rule breaks ties by the raw score.
