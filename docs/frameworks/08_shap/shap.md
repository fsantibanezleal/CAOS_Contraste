# Framework card, `shap`

## What and why

Shapley-value attributions, f(x) = phi_0 + sum_j phi_j(x) (Lundberg and Lee 2017), with the exact polynomial-time
algorithm for trees, TreeSHAP (Lundberg et al. 2020, DOI 10.1038/s42256-019-0138-9). A credit decision taken on a
machine-learning score still owes the applicant its principal reasons: Regulation B asks for the specific reasons and
its commentary says more than four are not likely to help (12 CFR 1002.9, comment 9(b)(2)-1; dossier 04 J.1). For a
scorecard the reasons are the point shortfalls; for a tree ensemble they are the largest risk-raising Shapley
contributions.

## The method

The attribution is additive: the raw score $`f(x)`$ of a record equals a base value $`\phi_0`$ plus one Shapley value
$`\phi_i(x)`$ per input $`i`$. The pipeline checks the additivity as the largest gap, over the $`R`$ records $`x_r`$ scored, between
the model's output and the sum of its attributions,

```math
f(x)=\phi_0+\sum_i\phi_i,\qquad \text{gap}=\max_r\Bigl|f(x_r)-\bigl(\phi_0+\sum_i\phi_{ri}\bigr)\Bigr|,
```

with $`\phi_i`$ the Shapley value of input $`i`$ and $`\phi_{ri}`$ its value for record $`r`$. The reasons of record $`i`$ are the four
inputs with the largest risk-raising contributions, $`T_i=\operatorname{top}_4\{\phi_{ij}\}`$, the practice the four-reason
limit of Regulation B fixes. Below, as in the report's boosting section, $`i`$ indexes a holdout record and $`j`$ an input.
Because correlated inputs split credit arbitrarily, the stability of the reasons is measured
by refitting on bootstrap resamples $`b=1,\dots,B_r`$ of the training slice and computing the mean overlap of the top-four
sets for the same holdout records,

```math
O_b=\frac1{n_r}\sum_{i=1}^{n_r}\frac{|T_i\cap T_i^{(b)}|}{4},\qquad B_r=10,\ n_r=200,
```

where $`T_i^{(b)}`$ is the set of four reasons of record $`i`$ under the model refitted on resample $`b`$.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/06-credit-scoring.tex`
("Monotone gradient boosting with explicit calibration": equation `cs-overlap`) and in `16-validation-tests.tex` (the
seeds, explanations and conformal coverage paragraph: equation `vt-additivity`).

## Install (exact, verified)

`shap==0.52.0` in `data-pipeline/requirements.txt`. Verified 2026-10-05.

## Usage

```python
import shap

phi = shap.TreeExplainer(booster).shap_values(M)   # booster: a LightGBM model; M: its input matrix
top4 = (-phi).argsort(axis=1)[:, :4]               # the four inputs that raise the risk most, per record
```

## Applying it here

`data-pipeline/pipeline/model/gbm.py` computes, for the LightGBM challenger, the four reason codes of 200 holdout
records on the log-odds scale, and their stability: the mean overlap of the top four between the model and ten models
refitted on bootstrap resamples of the training slice. Both go into the models artifact and the Model group.

![Mean partial dependence of the monotone LightGBM rung (P4) on the raw log-odds scale, over 30 quantile levels of each input of the Taiwan fit, for the repayment status of September 2005, the latest month (PAY_0), and of August and July (PAY_2, PAY_3). All three inputs have the declared direction +1 and none of the curves moves against it (largest violation 0). PAY_0 rises from -1.73 to 0.38; PAY_2 and PAY_3 rise from about -1.5 to about -1.1.](../../figures/fw-lightgbm-partial-dependence.svg)

*Figure: the raw score that the Shapley values split. Read the curves as the mean effect of each input on the raw score, the
quantity of the additive decomposition above: PAY_0 moves the score by about 2.1 log-odds over its grid, PAY_2 and PAY_3 by
about 0.4. The values are the `monotonicity` entry of the P4 model in `data/derived/C01/models-taiwan.json`
(figure `fw-lightgbm-partial-dependence`). The figure does not show the Shapley values, the reason codes or their
stability across the bootstrap resamples; that drawing is owed.*

## Caveats and licence

MIT. Correlated inputs share credit arbitrarily, which is why the stability is measured and shown rather than
assumed (dossier 04 J.2). The attributions are path-dependent TreeSHAP values (no background sample), not
shortfalls against the Regulation B reference population (all applicants, or those at or just above the cut-off);
that is why an applicant's reasons in the App come from the scorecard's points, and the GBM's reason codes are
reported as a stability measure.
