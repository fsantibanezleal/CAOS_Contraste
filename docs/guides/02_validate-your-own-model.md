# Guide: validate your own model

Contraste's battery applies to any PD model, not only to its baked cases. The door is
`data-pipeline/validate.py`: give it your model's scored sample, and optionally the development sample, and it
returns the same `TestResult` rows the cases carry. It runs offline, on your machine; nothing is uploaded.

## The input

A CSV in the `scored_sample` family of contract 1 (`data-pipeline/pipeline/io/contract.py`), one row per obligor:

| Column | Required | Meaning |
|---|---|---|
| `id` | yes | obligor or account identifier, unique per observation date |
| `observation_date` | yes | `YYYY-MM-DD`, the date the inputs were observed |
| `target` | yes | 1 if the obligor defaulted over the horizon, else 0 |
| `pd` | for the battery | the PD your model assigned, strictly between 0 and 1 |
| `score`, `grade`, `segment`, `protected_attr` | no | carried and reported; `protected_attr` is never a model input |

Contract 1 parses every value by its declared kind and never coerces one: a PD of `1.2` or a target of `yes` is
rejected with the field, the value and the expected range; a duplicate identifier on the same date is rejected; any
column the family does not declare is listed as ignored and never used.

## Run it

Two synthetic samples with a known truth ship in `data/examples/` (`pipeline/io/examples.py`): a development sample
calibrated by construction, and a current sample from a riskier population whose defaults arrive at 1.5 times the PD.

```bash
.venv-pipeline/bin/python data-pipeline/validate.py data/examples/scored_sample_current.csv \
    --reference data/examples/scored_sample_development.csv --model-id my-model --output <a folder outside the repository>
```

The tool prints one line per test and writes `my-model-validation.json` (schema `contraste.own-validation/v1`) into
`--output`, which must be outside the repository (CT-014). The report holds the engine versions, the contract-1
report of each file, the light counts and every `TestResult`.

## What the example shows

| Test | Light | Why |
|---|---|---|
| `stability.psi` | red | PSI 0.063: inside the conventional 0.10 band, yet the Yurdakul-Naranjo benchmark at n = 2,000 per sample says the population moved |
| `disc.auc_vs_initial` | green | the ranking is intact: defaults still rise with the PD |
| `pd.jeffreys`, `pd.binomial` (portfolio) | red | 207 defaults where the PDs expect about 138: the level is under-estimated |
| `pd.binomial_vasicek` | green | with an asset correlation of 0.04 one period's excess can be a systematic shock; one period cannot tell the two apart |
| `pd.chi2_grades`, `pd.hosmer_lemeshow`, `pd.spiegelhalter` | red | the fit across grades fails with the level |

Run the development sample alone and every level test is green: that is the calibrated truth. Without
`--reference`, the PSI, the AUC against the initial validation and the grade concentration are not run, since each
compares against the development. The master scale is the case's twelve geometric grades; the thresholds are the
engine's default policy, policy and not regulation ([guide 03](03_read-a-validation-report.md)).

## The statistics behind the rows

The rows of the table, and the grade concentration test run with `--reference`, use the formulas below (the plain
binomial test is $`P(\mathrm{Bin}(N,\mathrm{PD})\ge D)`$, the p-value under independent defaults), as the engine computes
them and the technical report states them.

**The master scale.** The grade of a PD is the index of the first band that contains it, with the upper bounds

```math
u_k = 0.01\cdot 1.5^{k},\quad k = 0,\dots,10,\qquad u_{11} = 1,
```

so that there are twelve grades and each bound is 1.5 times the one below it; the parameters are conventions fixed before
any model is fitted. Every grade-level test below reads this scale.

**Calibration of the level.** For a grade with $`N`$ obligors, $`D`$ defaults and a probability of default $`\mathrm{PD}`$
applied, the Jeffreys test gives the true probability the prior $`\mathrm{Beta}(1/2,1/2)`$; its p-value is the posterior probability
that the true probability is below the one applied,

```math
p_{\mathrm{J}}=F_{\mathrm{Beta}(D+\frac12,\,N-D+\frac12)}(\mathrm{PD}),
```

with $`F`$ the distribution function of the posterior. The Vasicek-adjusted binomial test lets the defaults share one
systematic factor; with $`\varphi`$ the standard normal density, $`\mathrm{PD}(x)`$ the default probability given the factor
value $`x`$ at the asset correlation $`\rho`$ (0.04 in the table above) and $`q`$ the confidence level, the count of defaults is a
binomial mixture,

```math
P(D\ge k)=\int_{-\infty}^{\infty}P\bigl(\mathrm{Bin}(N,\mathrm{PD}(x))\ge k\bigr)\,\varphi(x)\,\mathrm{d}x,\qquad
k^{*}=\min\{k:\;P(D\ge k)\le 1-q\},
```

and the test rejects when $`D\ge k^{*}`$.

**Calibration of the fit.** Over several grades the chi-square test sums the standardised differences, with $`n_i`$, $`d_i`$
and $`p_i`$ the obligors, the defaults and the probability applied in grade $`i`$,

```math
T=\sum_{i}\frac{(n_i p_i-d_i)^2}{n_i p_i(1-p_i)},
```

asymptotically chi-square with as many degrees of freedom as grades under independence. The Hosmer-Lemeshow statistic
groups the obligors into $`G`$ groups of equal size by predicted probability, with observed defaults $`O_g`$, expected defaults
$`E_g=\sum_{j\in g}p_j`$ and size $`m_g`$,

```math
\mathrm{HL}=\sum_{g=1}^{G}\frac{(O_g-E_g)^2}{E_g\,(1-E_g/m_g)},
```

referred to a chi-square law with $`G`$ degrees of freedom by default (the probabilities were set before the outcomes) and
$`G-2`$ only for a model fitted on the sample. The Spiegelhalter test works on the forecasts $`f_j`$ and the outcomes without
binning, with $`\mathrm{BS}`$ the observed Brier score and the p-value the upper normal tail of $`Z`$,

```math
\begin{aligned}
E(\mathrm{BS})&=\frac1N\sum_j f_j(1-f_j), & \mathrm{Var}(\mathrm{BS})&=\frac1{N^2}\sum_j f_j(1-f_j)(1-2f_j)^2, & Z&=\frac{\mathrm{BS}-E(\mathrm{BS})}{\sqrt{\mathrm{Var}(\mathrm{BS})}}.
\end{aligned}
```

**Discrimination.** With $`A`$ the defaulters and $`B`$ the non-defaulters, the area under the curve is the probability that a
defaulter is ranked riskier than a non-defaulter, and its structural components $`V_{10}(a)=|B|^{-1}\sum_b u_{a,b}`$ and
$`V_{01}(b)=|A|^{-1}\sum_a u_{a,b}`$ (with $`u_{a,b}`$ equal to 1, $`\tfrac12`$ or 0 as the risk of $`a`$ is above, equal to or
below that of $`b`$) give the variance that the ECB comparison uses against the area at development,

```math
s^2=\frac{\widehat{\mathrm{var}}(V_{10})}{|A|}+\frac{\widehat{\mathrm{var}}(V_{01})}{|B|},\qquad
S=\frac{\mathrm{AUC}_{\mathrm{init}}-\mathrm{AUC}_{\mathrm{curr}}}{s},\qquad
S_{\mathrm{ext}}=\frac{\mathrm{AUC}_{\mathrm{init}}-\mathrm{AUC}_{\mathrm{curr}}}{\sqrt{s_{\mathrm{curr}}^2+s_{\mathrm{init}}^2}},
```

with the p-value $`1-\Phi(S)`$ and the null that the area at development is smaller than the current one. The extension
$`S_{\mathrm{ext}}`$ passes the variance of an estimated development area.

**Stability and concentration.** The population stability index of $`B`$ fixed bins with development proportions $`e_i`$ and
current proportions $`a_i`$ is $`\mathrm{PSI}=\sum_i(a_i-e_i)\ln(a_i/e_i)`$. For samples of $`n`$ and $`m`$ observations,
$`(1/n+1/m)^{-1}\mathrm{PSI}`$ is approximately chi-square with $`B-1`$ degrees of freedom, so the benchmark of Yurdakul and
Naranjo that the table cites rejects when

```math
\text{reject}\iff \mathrm{PSI}\gt \Bigl(\frac1n+\frac1m\Bigr)\chi^2_{1-\alpha,\,B-1},
```

and the conventional 0.10 and 0.25 bands are reported beside it as a note. The concentration test of the ECB refers the
coefficient of variation of the grade frequencies to a normal law, with $`R_i`$ the relative frequency of grade $`i`$, $`K`$ the
number of grades and $`c`$ the current coefficient of variation,

```math
CV=\sqrt{K\sum_{i=1}^{K}\Bigl(R_i-\frac1K\Bigr)^2},\qquad S(c)=\frac{\sqrt{K-1}\,(c-CV_{\mathrm{init}})}{c\sqrt{0.5+c^2}}.
```

The function $`S(c)`$ rises, peaks and falls back towards zero, so its largest value over every possible current
distribution can stay below the 5 percent critical value 1.645: a test of this form cannot reject however concentrated the
grades become, a property the technical report reads in its table of the structure tests.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/16-validation-tests.tex`
("The test catalogue": equations `vt-jeffreys`, `vt-mixture`, `vt-chi2`, `vt-hl`, `vt-spiegelhalter`, `vt-auc`, `vt-psi`
and `vt-hhi`) and in `07-ratings.tex` (the master scale, equation `ratings-scale`).

## In Python

```python
from pipeline.own_sample import validate_own, write_report   # with data-pipeline/ on sys.path

report = validate_own("scored.csv", reference="development.csv", model_id="retail-pd-v3")
print(report["lights"])
write_report(report, "/path/outside/the/repository")
```

The web has no upload: the battery runs on your machine through `data-pipeline/validate.py` or the engine's PyPI package, and the web
only re-lights its committed results under your policy ([the live lane](../architecture/04_live-lane.md)).
