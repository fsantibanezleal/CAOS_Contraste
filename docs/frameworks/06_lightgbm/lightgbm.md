# Framework card, `lightgbm`

## What and why

Gradient-boosted trees with monotone constraints, the challenger the benchmark literature puts ahead of the logistic
scorecard on retail data (Lessmann et al. 2015; Gunnarsson et al. 2021: boosted trees best, deep networks no better).
A regulated PD challenger must keep the business direction of each input, and LightGBM's constraint methods
"intermediate" and "advanced" constrain less than "basic", which over-constrains predictions (its documentation,
dossier 04 B.1).

## The method

Gradient boosting fits an additive ensemble of trees, $`F(x)=\sum_{t=1}^{T}\nu\,f_t(x)`$, each tree correcting the residual
of the previous ones, with $`\nu`$ the learning rate; the predicted PD is $`\sigma(F(x))`$, with $`\sigma`$ the logistic
function. A monotone constraint restricts the ensemble to be non-decreasing, or non-increasing, in a chosen input. For an
input $`j`$ with declared direction $`c_j\in\{-1,+1\}`$,

```math
c_j\,\big[F(x+\delta e_j)-F(x)\big]\ \ge\ 0\qquad\text{for all }x\text{ and all }\delta\gt 0,
```

where $`e_j`$ is the $`j`$th unit vector. A constraint is verified rather than assumed: on the partial-dependence grid, for the
individual conditional expectation curves of $`n_r=200`$ training records and $`G`$ quantile levels $`g_1\lt \dots\lt g_G`$ of each
constrained input, the largest violation is

```math
v_j=\max\Big(0,\ -\min_{i,\,k}\ c_j\big[F(x_i^{(j\leftarrow g_{k+1})})-F(x_i^{(j\leftarrow g_{k})})\big]\Big),
```

where $`x^{(j\leftarrow g)}`$ is the record with input $`j`$ set to $`g`$, and the monotonicity is accepted when every $`v_j`$ is at
most $`10^{-12}`$.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/06-credit-scoring.tex`
("Monotone gradient boosting with explicit calibration": equations `cs-mono` and `cs-pdp`).

## Install (exact, verified)

`lightgbm==4.7.0` in `data-pipeline/requirements.txt` (Python 3.10 or newer). Verified 2026-10-05.

## Usage

```python
import lightgbm as lgb
import numpy as np

rng = np.random.default_rng(0)
M = rng.normal(size=(5000, 3))
y = (rng.uniform(size=5000) < 1 / (1 + np.exp(1.2 - M[:, 0]))).astype(int)
params = {"objective": "binary", "learning_rate": 0.05, "num_leaves": 15, "monotone_constraints": [1, 0, 0],
          "monotone_constraints_method": "advanced", "deterministic": True, "force_row_wise": True,
          "seed": 0, "verbose": -1}
cv = lgb.cv(params, lgb.Dataset(M, y), num_boost_round=2000, nfold=5, stratified=True,
            callbacks=[lgb.early_stopping(50, verbose=False)])
booster = lgb.train(params, lgb.Dataset(M, y), num_boost_round=len(next(iter(cv.values()))))
```

## Applying it here

`data-pipeline/pipeline/model/gbm.py` fits P4: the declared directions as constraints (categorical inputs as integer
codes learned on the training slice, unconstrained), the number of rounds by early stopping on the training folds,
`deterministic` set for a reproducible bake. The isotonic map is fitted on the calibration slice. Three checks ride
along and are written into the models artifact: the partial-dependence grid (individual conditional expectation
curves on 200 records and up to 30 quantiles of each constrained input never move against the declared direction,
CT-110), the SHAP reason codes and their bootstrap stability ([08_shap](../08_shap/shap.md)).

![Mean partial dependence of the monotone LightGBM rung (P4) on the raw log-odds scale, over 30 quantile levels of each input of the Taiwan fit, for the repayment status of September 2005, the latest month (PAY_0), and of August and July (PAY_2, PAY_3). All three inputs have the declared direction +1 and none of the curves moves against it (largest violation 0). PAY_0 rises from -1.73 to 0.38; PAY_2 and PAY_3 rise from about -1.5 to about -1.1.](../../figures/fw-lightgbm-partial-dependence.svg)

*Figure: the constraint at work. Read each curve left to right: the mean of the individual conditional expectation curves of
the 200 records never falls, which is what a violation of zero in the models artifact means, and PAY_0 carries by far the
largest effect. The values are the `monotonicity` entry of the P4 model in `data/derived/C01/models-taiwan.json`. The
figure shows three of the constrained inputs and the mean curve, not the individual curves nor the isotonic map.*

## Caveats and licence

MIT. The constraint holds on the raw score; the isotonic map is non-decreasing, so the calibrated PD keeps the
direction, with flat steps. The trees themselves are not exported; the web reads the scored sample and the
partial-dependence curves, not the model.
