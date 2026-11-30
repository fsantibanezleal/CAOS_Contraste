# Framework card, `xgboost`

## What and why

The second gradient-boosting engine, kept as a cross-check of the first: when two independent implementations with
the same constraints agree on the discrimination, the gain of the challenger is a property of the data, not of one
library. XGBoost was the best method in Gunnarsson et al. (2021).

## The method

The engine fits the same additive ensemble of trees as [06_lightgbm](../06_lightgbm/lightgbm.md),
$`F(x)=\sum_{t=1}^{T}\nu\,f_t(x)`$, with the predicted PD $`\sigma(F(x))`$, and enforces the same monotone constraint. For an
input $`j`$ with declared direction $`c_j\in\{-1,+1\}`$ and $`e_j`$ the $`j`$th unit vector,

```math
c_j\,\big[F(x+\delta e_j)-F(x)\big]\ \ge\ 0\qquad\text{for all }x\text{ and all }\delta\gt 0.
```

With histogram binning the constraints can remove split candidates, which is why the number of bins is raised (see the
caveats below). Because both engines carry the same constraints, codes and folds, a gap between their discrimination
would point at the implementation, not at the data.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/06-credit-scoring.tex`
("Monotone gradient boosting with explicit calibration": equation `cs-mono`).

## Install (exact, verified)

`xgboost==3.4.1` in `data-pipeline/requirements.txt`. Verified 2026-10-05.

## Usage

```python
import numpy as np
import xgboost as xgb

rng = np.random.default_rng(0)
M = rng.normal(size=(5000, 3))
y = (rng.uniform(size=5000) < 1 / (1 + np.exp(1.2 - M[:, 0]))).astype(int)
params = {"objective": "binary:logistic", "eta": 0.05, "max_depth": 4, "tree_method": "hist", "max_bin": 512,
          "monotone_constraints": "(1,0,0)", "seed": 0, "eval_metric": "logloss", "nthread": 1}
cv = xgb.cv(params, xgb.DMatrix(M, label=y), num_boost_round=2000, nfold=5, early_stopping_rounds=50)
booster = xgb.train(params, xgb.DMatrix(M, label=y), num_boost_round=len(cv))
```

## Applying it here

`data-pipeline/pipeline/model/gbm.py` fits the XGBoost rung on the Taiwan fit only, with the same constraints, codes
and folds as LightGBM; it goes through the same calibration map, battery and partial-dependence check. It is one of
the challengers the reader can select, so its battery shows in the Validation group, and its AUC sits beside
LightGBM's in the Model group.

![Receiver operating characteristic of the two gradient-boosting rungs of C01 on the locked holdout of the Taiwan fit, the true positive rate against the false positive rate over 101 cut-offs, for LightGBM (P4) and XGBoost, both with the same monotone constraints, with the diagonal of no discrimination. The two curves nearly coincide: at a false positive rate of about 0.21 both reach a true positive rate of about 0.63.](../../figures/fw-xgboost-roc-vs-lightgbm.svg)

*Figure: the cross-check. Read the two curves against each other: where they lie on top of one another, the gain of the
boosted challengers over the diagonal is a property of the data and not of one library. The curves come from the `roc`
entries of the P4 rungs in `data/derived/C01/holdout.json`. The figure does not show the interval around each AUC that the
Model group gives, nor the calibration.*

## Caveats and licence

Apache 2.0. With `tree_method` hist or approx the constraints can remove split candidates and leave shallow trees;
the documentation's remedy is a larger `max_bin`, here 512 (dossier 04 B.1). `nthread` is 1 so the bake is
reproducible.
