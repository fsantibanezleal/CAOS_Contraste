# Framework card, `statsmodels`

## What and why

The statistical models of the pipeline that need inference, not only prediction: maximum-likelihood logistic
regression with standard errors and p-values, which the scorecard's sign check reads. scikit-learn's logistic
regression is penalised by default and reports no p-values, so the unpenalised scorecard is fitted here.

## The method

The scorecard is a logistic regression on the weights of evidence of the $`k`$ retained inputs, fitted by maximum
likelihood. With $`\mathrm{WoE}_j(x_j)`$ the weight of evidence of the bin that input $`j`$ falls in, $`\beta_0`$ the intercept
and $`\beta_j`$ the coefficients,

```math
\eta(x)=\beta_0+\sum_{j=1}^{k}\beta_j\,\mathrm{WoE}_j(x_j),\qquad \mathrm{PD}(x)=\frac{1}{1+e^{-\eta(x)}},
```

and, with the sign convention of the weight of evidence (a higher value is a lower risk), every coefficient of a sound
scorecard is negative; that is the check the fit reads in the standard errors and p-values. The score is a linear function
of the log-odds scaled so that a fixed number of points doubles the odds,

```math
\begin{aligned}
\text{Factor}&=\frac{\text{PDO}}{\ln 2},\qquad
\text{Offset}=S_{\mathrm{ref}}-\text{Factor}\,\ln(\text{odds}_{\mathrm{ref}}),
\\ \text{Points}_{j,b}&=\frac{\text{Offset}}{k}-\Big(\beta_j\,\mathrm{WoE}_{j,b}+\frac{\beta_0}{k}\Big)\text{Factor},
\end{aligned}
```

rounded to integers, where PDO is the number of points that doubles the odds, $`S_{\mathrm{ref}}`$ the reference score and
$`\text{odds}_{\mathrm{ref}}`$ the odds at that score. The score of an applicant is the sum of the points of the bins its
inputs fall in, which equals $`\text{Offset}-\text{Factor}\,\eta(x)`$ before rounding.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/06-credit-scoring.tex`
("Weight-of-evidence monotone scorecard": equations `cs-logit` and `cs-points`).

## Install (exact, verified)

`statsmodels==0.15.0` in `data-pipeline/requirements.txt`; also one of the wheels the live lane may load
(`core/gate.py`). Verified 2026-10-05.

## Usage

```python
import numpy as np
import statsmodels.api as sm

rng = np.random.default_rng(0)
W = rng.normal(size=(2000, 3))
y = (rng.uniform(size=2000) < 1 / (1 + np.exp(1.2 + W @ [0.8, 0.5, 0.0]))).astype(int)
res = sm.Logit(y, sm.add_constant(W, has_constant="add")).fit(disp=0, method="newton", maxiter=100)
print(res.params, res.pvalues)
```

## Applying it here

`data-pipeline/pipeline/model/scorecard.py` fits the logistic regression of P1 on the WoE of the kept
characteristics, by Newton's method. With the WoE sign convention every sound coefficient is negative; while one is
positive, the wrong-signed characteristic with the largest p-value is dropped and the model refitted (dossier 04
A.6), and the reason is recorded in the models artifact (`dropped`).

![Receiver operating characteristic of the C01 holdout, the true positive rate against the false positive rate over 101 cut-offs, for the scorecard (P1) and the explainable boosting machine (P3). Both curves rise well above the diagonal of no discrimination; at a false positive rate of about 0.16 the true positive rate is about 0.56 for the scorecard and 0.57 for the EBM.](../../figures/c01-roc-holdout.svg)

*Figure: what the fitted logistic regression delivers out of sample. Read the scorecard's curve (P1, the model this
card fits) against the diagonal of no discrimination and against the boosted challenger (P3): the two stay close
(about 0.56 and 0.57 at a false positive rate of 0.16). The curves come from `data/derived/C01/holdout.json`, entry `c01-roc-holdout` of
`docs/figures/figures.json`. The figure does not show the coefficients, their standard errors or p-values, which the
models artifact holds.*

## Caveats and licence

BSD-3-Clause. Quasi-separation on a tiny segment makes Newton's method diverge; the IV screen and the 5% minimum bin
size keep the C01 fits away from it.
