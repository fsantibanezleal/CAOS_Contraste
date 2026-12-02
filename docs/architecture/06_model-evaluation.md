# The validation and evaluation design

`stages/evaluate.py` runs, for each rung and each variant, the tests of `riskvalidation` (dossier 06, section C)
under its versioned policy; nothing in the pipeline re-implements a statistic. What the stage decides is the design:

- **Which sample each test reads.** Discrimination, calibration and stability are measured on the variant's
  evaluation set, never on the training or calibration slices. The "initial validation" AUC of the ECB comparison is
  the AUC on the calibration slice, the development's first out-of-sample measurement.
- **The master scale.** Twelve geometric grades (upper bounds 1% x 1.5^k, then 100%); a grade's PD in the grade-level
  tests is the mean PD of the obligors the rung maps to it.
- **The references of the stability tests.** PSI of each rung's PD against the training slice, on ten bins of its
  quantiles, with the chi-square benchmark of Yurdakul and Naranjo beside the conventional bands; CSI of every input
  against the training slice; the grade concentration against the calibration slice.
- **The asset correlation** of the Vasicek-adjusted binomial test: the QRRE value of the Basel framework, R = 0.04
  (CRE31.15).
- **What is not run, and why.** Migration matrices and their tests, the multi-period normal test and the traffic
  lights need several periods; C01 is one snapshot, so the page says so instead of showing them.

![The validation. A ladder of models P0 to P5 is fitted on a training slice, calibrated on a disjoint slice and tested on a locked holdout. The battery of the riskvalidation engine covers discrimination, calibration level, calibration fit, stability and concentration. Its results become findings S2 to S4, each citing its evidence, and an impact view compares champion and challenger.](../figures/architecture-validation.svg)

*Figure: from the ladder to the findings. Read the ladder fitted on the training slice, calibrated on a disjoint slice and
tested on the locked holdout, then the battery (discrimination, calibration level, calibration fit, stability and
concentration) that the next section writes as equations, then the findings with their severities, and the impact view
that sets champion and challenger side by side. It is the app's fourth architecture drawing
(`frontend/src/architecture/04-the-validation.svg`), entry `architecture-validation` of `docs/figures/figures.json`.*

## The statistics the stage calls

The stage re-implements none of the tests; they are the formulas of `riskvalidation`, as the technical report states them,
beside the master scale, which is a convention of the pipeline, and the design above fixes the sample, the references and
the correlation each one reads.

**The master scale.** The grade of a PD is the index of the first band of the scale that contains it, with the upper
bounds

```math
u_k = 0.01\cdot 1.5^{k},\quad k = 0,\dots,10,\qquad u_{11} = 1,
```

so that there are twelve grades, the bound of each being 1.5 times the one below it; the first bound of 1 percent, the
ratio of 1.5 and the number of grades are conventions fixed before any model is fitted, none estimated from data.

**Calibration of the level.** For a grade with $`N`$ obligors, $`D`$ defaults and a probability of default $`\mathrm{PD}`$
applied, the Jeffreys test gives the true probability the prior $`\mathrm{Beta}(1/2,1/2)`$ and its p-value is the posterior
probability that the true probability is below the one applied,

```math
p_{\mathrm{J}}=F_{\mathrm{Beta}(D+\frac12,\,N-D+\frac12)}(\mathrm{PD}),
```

with $`F`$ the distribution function of the posterior. The Vasicek-adjusted binomial test lets the defaults share one
systematic factor; with $`\varphi`$ the standard normal density, $`\mathrm{PD}(x)`$ the default probability given the factor
value $`x`$ at the asset correlation $`\rho`$ (the QRRE value 0.04 above) and $`q`$ the confidence level, the count is a
binomial mixture,

```math
P(D\ge k)=\int_{-\infty}^{\infty}P\bigl(\mathrm{Bin}(N,\mathrm{PD}(x))\ge k\bigr)\,\varphi(x)\,\mathrm{d}x,\qquad
k^{*}=\min\{k:\;P(D\ge k)\le 1-q\},
```

and the test rejects when $`D\ge k^{*}`$.

**Calibration of the fit across the range.** Over several grades the chi-square test sums the standardised differences,
with $`n_i`$, $`d_i`$ and $`p_i`$ the obligors, the defaults and the probability applied in grade $`i`$,

```math
T=\sum_{i}\frac{(n_i p_i-d_i)^2}{n_i p_i(1-p_i)},
```

asymptotically chi-square with as many degrees of freedom as grades under independence. The Hosmer-Lemeshow statistic
groups the obligors into $`G`$ groups of equal size by predicted probability, with observed defaults $`O_g`$, expected
defaults $`E_g=\sum_{j\in g}p_j`$ and size $`m_g`$,

```math
\mathrm{HL}=\sum_{g=1}^{G}\frac{(O_g-E_g)^2}{E_g\,(1-E_g/m_g)},
```

referred to a chi-square law with $`G`$ degrees of freedom for probabilities set before the outcomes, and with $`G-2`$ only
for a model fitted on the sample. The Spiegelhalter test works on the forecasts $`f_j`$ and the outcomes without binning,
with $`\mathrm{BS}`$ the observed Brier score and $`N`$ the number of forecasts,

```math
E(\mathrm{BS})=\frac1N\sum_j f_j(1-f_j),\qquad \mathrm{Var}(\mathrm{BS})=\frac1{N^2}\sum_j f_j(1-f_j)(1-2f_j)^2,\qquad Z=\frac{\mathrm{BS}-E(\mathrm{BS})}{\sqrt{\mathrm{Var}(\mathrm{BS})}},
```

and its p-value is the upper normal tail of $`Z`$.

**Discrimination.** With $`A`$ the defaulters and $`B`$ the non-defaulters, the structural components $`V_{10}(a)=|B|^{-1}\sum_b u_{a,b}`$
and $`V_{01}(b)=|A|^{-1}\sum_a u_{a,b}`$ (with $`u_{a,b}`$ equal to 1, one half or 0 as the risk of $`a`$ is above, equal to or
below that of $`b`$) give the variance used by the ECB, and the test against the area at development is

```math
s^2=\frac{\widehat{\mathrm{var}}(V_{10})}{|A|}+\frac{\widehat{\mathrm{var}}(V_{01})}{|B|},\qquad
S=\frac{\mathrm{AUC}_{\mathrm{init}}-\mathrm{AUC}_{\mathrm{curr}}}{s},\qquad
S_{\mathrm{ext}}=\frac{\mathrm{AUC}_{\mathrm{init}}-\mathrm{AUC}_{\mathrm{curr}}}{\sqrt{s_{\mathrm{curr}}^2+s_{\mathrm{init}}^2}},
```

with the p-value $`1-\Phi(S)`$; $`S_{\mathrm{ext}}`$ is the engine's extension that passes the variance of an area at
development that was itself estimated.

**Stability and concentration.** For $`B`$ fixed bins with development proportions $`e_i`$ and current proportions $`a_i`$, the
population stability index is $`\mathrm{PSI}=\sum_i(a_i-e_i)\ln(a_i/e_i)`$, and for samples of $`n`$ and $`m`$ observations the
chi-square benchmark of Yurdakul and Naranjo rejects when

```math
\text{reject}\iff \mathrm{PSI}\gt \Bigl(\frac1n+\frac1m\Bigr)\chi^2_{1-\alpha,\,B-1},
```

the conventional bands being reported beside it as a note. The concentration test of the ECB refers the coefficient of
variation of the grade frequencies to a normal law; with $`R_i`$ the relative frequency of grade $`i`$, $`K`$ the number of
grades and $`c`$ the current coefficient of variation,

```math
CV=\sqrt{K\sum_{i=1}^{K}\Bigl(R_i-\frac1K\Bigr)^2},\qquad S(c)=\frac{\sqrt{K-1}\,(c-CV_{\mathrm{init}})}{c\sqrt{0.5+c^2}}.
```

**The light.** A result carries one light, the only place where a convention enters. For a p-value $`p`$ and a metric $`m`$,
with the cut points of the versioned policy ($`\alpha_{\mathrm{amber}}=0.05`$ and $`\alpha_{\mathrm{red}}=0.01`$ in the
default policy),

```math
\text{light}=\begin{cases}\text{red}&p\lt \alpha_{\mathrm{red}}\\ \text{amber}&p\lt \alpha_{\mathrm{amber}}\\ \text{green}&\text{otherwise}\end{cases}
\qquad\text{and}\qquad
\text{light}=\begin{cases}\text{red}&m\ge m_{\mathrm{red}}\\ \text{amber}&m\ge m_{\mathrm{amber}}\\ \text{green}&\text{otherwise,}\end{cases}
```

and a test that cannot be evaluated (one class missing, a variance of zero) returns the light "not evaluated" with its
reason and no number; it is never coloured. Neither the ECB instructions nor the Basel working paper set a threshold, so
the 5 and 1 percent levels are conventions that the policy names as such.

**A test C01 does not run.** The traffic-lights test needs several years: it colours the standardised default rate
$`R_t=(D_t-N_tp_t)/\sqrt{N_tp_t(1-p_t)}`$ of each year and orders the colour counts $`(A_g,A_y,A_o,A_r)`$ over the years by

```math
V=1000A_g+100A_y+10A_o+A_r,
```

its p-value being $`P[V\le V_{\mathrm{obs}}]`$ under the multinomial null; with one snapshot there is no such count, which
is why the page above says so.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/16-validation-tests.tex`
(the test catalogue: equations `vt-light`, `vt-jeffreys`, `vt-mixture`, `vt-chi2`, `vt-hl`, `vt-spiegelhalter`, `vt-auc`,
`vt-psi`, `vt-hhi` and `vt-traffic`) and in `07-ratings.tex` (the master scale, equation `ratings-scale`).

## Segments, findings and known truth

**Segments.** A test on the whole evaluation set is reported for the segment `portfolio`, a grade-level Jeffreys
test for its grade, a CSI row for `characteristic:<name>`.

**Findings** follow the case's severity policy: a red test of the PD's level (Jeffreys, binomial, Vasicek-adjusted
binomial) of the champion or the challenger is S2 and an amber one S3; a red test of the fit across the range
(chi-square over grades, Hosmer-Lemeshow, Spiegelhalter) is S3 and an amber one S4, because at thousands of obligors
these reject deviations too small to matter; stability and discrimination tests are S2 when red and S3 when amber; the
design limits (no out-of-time sample) are S3 and the data-quality flags S4, both accepted.

**Known truth.** The perturbed variants say what each test should do: under covariate drift with P(default | x)
unchanged, a calibrated model stays calibrated and the PSI flags the shift; under a prior shift every level test
rejects; under label noise discrimination falls. The C01 bake checks the strongest of these as expected ranges.
