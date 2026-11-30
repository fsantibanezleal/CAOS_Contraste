# Guide: calibrate a PD curve, and estimate low-default PDs

Case C05 runs these on published data; this guide is the same work on your own rating system, with riskvalidation
0.2.0 in Python (nothing here needs the web). Grades are always passed best first.

## 1. Your rating system as a model

From one period's counts by grade you get the whole model the calibration needs: the rating profile, the grade
default rates, the unconditional PD, the two conditional profiles and the accuracy ratio.

```python
from riskvalidation.engines import pd_curve as pc

m0 = pc.model_from_counts(obligors_2025, defaults_2025)           # one count per grade, best grade first
print(m0["pd"], m0["accuracy_ratio"])
```

The model is the joint distribution of a borrower's grade $`X`$ at the start and its state at the end, default $`D`$ or
survival $`N`$. In the formulas of this guide, as in the paper, grades are $`x=1,\dots,k`$ with $`x=1`$ the worst and $`x=k`$ the
best; the engine lists grades best first and reverses the index before applying them. A rating profile $`\mathbb{P}[X=x]`$
with the PD curve $`\mathbb{P}[D\mid X=x]`$ is one description of the model; the unconditional PD $`p`$ with the likelihood
ratio $`\lambda(x)=\mathbb{P}[X=x\mid N]/\mathbb{P}[X=x\mid D]`$ is an equivalent one. By the law of total probability and
Bayes' formula

```math
p=\sum_{x=1}^{k}\mathbb{P}[D\mid X=x]\,\mathbb{P}[X=x],\qquad
\mathbb{P}[D\mid X=x]=\frac{p}{p+(1-p)\,\lambda(x)},
```

and a profile and a PD curve always make a proper model, whereas a profile and a likelihood ratio do not.

Observed default rates are noisy and often zero in good grades; smooth them first. Quasi moment matching fits a robust
logistic curve whose unconditional PD and accuracy ratio equal the targets you give (here the observed ones):

```math
\mathbb{P}[D\mid X=x]\approx\frac{1}{1+\exp\bigl(\alpha+\beta\,\Phi^{-1}(\tilde F_N(x))\bigr)},\qquad
\tilde F_N(x)=\tfrac12\bigl(\mathbb{P}[X\lt x\mid N]+\mathbb{P}[X\le x\mid N]\bigr),
```

where $`\Phi^{-1}`$ is the standard normal quantile function and the average of the distribution function and its
left-continuous version keeps $`\tilde F_N(x)\lt 1`$ in the best grade, which would otherwise force a PD of zero. The two
constants $`\alpha`$ and $`\beta`$ solve two equations: the unconditional PD above equals its target, and the accuracy ratio of
the curve equals its target.

```python
q0 = pc.qmm(m0["profile"], m0["pd"], m0["accuracy_ratio"], survival_profile=m0["survival_profile"])
curve0, pd0 = q0["pd_curve"], q0["pd"]
```

## 2. Carry it to the next period

What you know at the start of the forecast period picks the approach (Tasche 2013, section 4):

| You know | Approaches | Call |
|---|---|---|
| the new profile and a PD for it (a forecast, a TTC target or a stress PD) | invariant default profile; invariant accuracy ratio; scaled PDs; scaled likelihood ratio | `invariant_default_profile(m0["default_profile"], profile_1, pd_1)`; `invariant_accuracy_ratio(profile_1, pd_1, m0["accuracy_ratio"])`; `scaled_pds(curve0, profile_1, pd_1)`; `scaled_likelihood_ratio(curve0, pd0, profile_1, pd_1)` |
| only the PD | invariant likelihood ratio | `invariant_likelihood_ratio(curve0, pd0, pd_1=pd_1)` |
| only the profile | invariant PD curve; invariant conditional profiles; invariant likelihood ratio | `invariant_pd_curve(curve0, profile_1)`; `invariant_conditional_profiles(dp0, sp0, profile_1, fit="least_squares")`; `invariant_likelihood_ratio(curve0, pd0, profile_1=profile_1)` |

Two of the approaches are scalings. With the subscript 0 for the estimation period and 1 for the forecast period, the
scaled PDs approach sets $`\mathbb{P}_1[D\mid X=x]=c_{\mathrm{PD}}\,\mathbb{P}_0[D\mid X=x]`$ with

```math
c_{\mathrm{PD}}=\frac{p_1}{\sum_x\mathbb{P}_0[D\mid X=x]\,\mathbb{P}_1[X=x]},
```

and is improper when a scaled PD exceeds one. The scaled likelihood ratio sets $`\lambda_1(x)=c_{\mathrm{LR}}\lambda_0(x)`$,
with $`c_{\mathrm{LR}}`$ the root of

```math
1=\sum_x\frac{\mathbb{P}_1[X=x]}{p_1+(1-p_1)\,c_{\mathrm{LR}}\,\lambda_0(x)},
```

which exists and is unique, because the right-hand side falls from $`1/p_1`$ to zero as $`c_{\mathrm{LR}}`$ grows, so the model
is always proper, which the scaled PDs approach cannot promise.

Every result carries the curve, its constants and the equations it used; an approach that cannot give a proper model
raises `pd_curve.ImproperModel` instead of returning one (for example scaled PDs that lift a grade above one). The
evidence of the paper's own example and its backtest favours the scaled likelihood ratio and warns against scaled PDs,
which carry the estimation period's PD into the forecast; C05 shows the same on 2010.

## 3. Test it when the period closes

The paper's test is the chi-square of the implied default profile against the defaults by grade, given their number:
it sees the curve's shape, not its level. Given $`D`$ defaults, the default numbers by grade are multinomial with the
implied profile $`q_x=n_x\,\mathbb{P}[D\mid X=x]/\sum_t n_t\,\mathbb{P}[D\mid X=t]`$, where $`n_x`$ is the number of obligors
of grade $`x`$, and Pearson's statistic is

```math
T=\sum_x\frac{(d_x-D\,q_x)^2}{D\,q_x},
```

with $`d_x`$ the observed defaults of grade $`x`$. The p-value is a Monte Carlo one, because good grades expect a fraction of a
default: $`(1+\#\{T^{*}\ge T\})/(B+1)`$ over $`B`$ multinomial samples $`T^{*}`$, with its standard error recorded.

```python
from riskvalidation.validation.calibration import pd_default_profile, pd_jeffreys_grades

r = pd_default_profile(obligors_2026, defaults_2026, forecast["pd_curve"], n_sim=100_000, seed=2013)
print(r.p_value, r.extras["mc_standard_error"], r.light)
for t in pd_jeffreys_grades(obligors_2026, defaults_2026, forecast["pd_curve"]):  # the level, grade by grade
    print(t.segment, t.p_value, t.light)
```

## 4. A portfolio with almost no defaults

Bound each grade's PD by pooling it with every worse grade (Pluto and Tasche 2005), independent or with an asset
correlation, scaled to the portfolio's own bound (their proposal), or over several years:

```python
from riskvalidation.engines import low_default as ldp

b = ldp.most_prudent_pd((100, 400, 300), (0, 2, 1), gamma=0.75)                       # independent
c = ldp.most_prudent_pd((100, 400, 300), (0, 2, 1), gamma=0.75, rho=0.12)             # correlated
s = ldp.most_prudent_pd_scaled((100, 400, 300), (0, 2, 1), 0.75, target="upper_bound") # section 5
y = ldp.most_prudent_pd_multiperiod((100, 400, 300), (0, 2, 1), 0.75, rho=0.12, theta=0.3, years=5)
```

With grades ordered best first and $`p_A\le p_B\le p_C`$, the most prudent assumption for grade $`A`$ is that it is as risky as
every grade below it, so the obligors and defaults of $`A`$, $`B`$ and $`C`$ are pooled; for $`B`$ the pool is $`B`$ and $`C`$, for $`C`$
it is $`C`$ alone. With $`N`$ pooled obligors and $`D`$ pooled defaults, the bound at confidence level $`\gamma`$ for independent
defaults is the largest $`p`$ with

```math
1-\gamma = \sum_{i=0}^{D}\binom{N}{i}p^{i}(1-p)^{N-i},
```

the upper Clopper-Pearson limit, equal to the $`\gamma`$-quantile of $`\mathrm{Beta}(D+1,N-D)`$; for $`D=0`$ it reduces to
$`1-(1-\gamma)^{1/N}`$. For correlated defaults the obligors follow the one-factor model: given the systematic factor
$`Y=y`$ defaults are independent with probability $`p(y)=\Phi\bigl((\Phi^{-1}(p)-\sqrt{\rho}\,y)/\sqrt{1-\rho}\bigr)`$ at the
asset correlation $`\rho`$, and the bound solves

```math
1-\gamma = \int_{-\infty}^{\infty}\varphi(y)\sum_{i=0}^{D}\binom{N}{i}\,p(y)^{i}\bigl(1-p(y)\bigr)^{N-i}\,\mathrm{d}y,
```

with $`\varphi`$ the standard normal density. Correlation widens the bound, because a year without defaults is weaker
evidence when defaults cluster. With a few defaults every bound lies above the average default rate of the portfolio, so
the scaled form rescales the bounds by one factor $`K`$ chosen so that their obligor-weighted mean meets a target
$`\mathrm{PD}_{\text{target}}`$, with $`n_j`$ the obligors and $`\hat p_j`$ the bound of grade $`j`$,

```math
K\,\frac{\sum_j n_j\,\hat p_j}{\sum_j n_j} = \mathrm{PD}_{\text{target}},\qquad \hat p_{j,\text{scaled}} = K\,\hat p_j.
```

The scaled values keep the order and the ratios of the bounds and give up their reading as confidence bounds.

![Upper confidence bound on the PD of grade A of the simulated low-default portfolio ldp-sim-3, whose true PDs are known (no default in grade A; the bound pools it with the two grades below, 800 obligors and 3 defaults) at six confidence levels from 0.5 to 0.999, for independent defaults and for defaults correlated at an asset correlation of 0.12. The independent bound rises from 0.0046 to 0.016; the correlated bound rises from 0.0071 to 0.10 and is always the higher.](../figures/c05-ldp-bounds-grade-a.svg)

*Figure: what correlation does to the most prudent bound. Read the two curves from the lowest confidence level to the
highest: both rise, and the correlated bound (asset correlation 0.12) is always above the independent one, by a factor
that grows with the level. The bounds come from `data/derived/C05/ldp-sim-3.json`, entry `c05-ldp-bounds-grade-a` of
`docs/figures/figures.json`. The figure does not show the scaled bounds, the multi-year bound or the other two grades.*

Choose a moderate level: the paper argues that averages of historical default rates, the usual alternative, carry a
comparable probability of underestimating the PD. And read the tests with care. C05's generated years show the
binomial and Jeffreys tests rejecting true PDs too often when defaults are correlated, while the Vasicek binomial,
which keeps its size, rarely catches a model at half the truth. In a low-default portfolio the bound informs a
calibration; it does not prove one.

## 5. What it costs

```python
from riskvalidation.regulatory import capital_requirement

rw = [capital_requirement("corporate", p, 0.45, maturity=2.5, regime="basel3").risk_weight for p in forecast["pd_curve"]]
```

The regime is data (`basel3`, `crr3`, `basel2`, `cl_ran21_6`), with its floors, scaling and references in the result;
C05's Impact group shows that the calibration choice moves capital by double digits.

## 6. The observed rate, and its interval

The observed rate of a grade is the quantity every approach above starts from. Let $`n_i(t)`$ be the ratings of grade $`i`$
alive at the start of cohort year $`t`$ and $`d_i(t)`$ those that defaulted within the year, for the $`T_i`$ cohorts in which the
grade has ratings, and $`\hat p_i(t)=d_i(t)/n_i(t)`$ the yearly rate. The long-run average of EBA/GL/2017/16 (paragraph 84, a simple
average of the yearly rates counted by obligors) and the pooled, count-weighted rate are

```math
\overline{\mathrm{PD}}_i = \frac{1}{T_i}\sum_{t=1}^{T_i}\hat p_i(t),
\qquad
\tilde p_i = \frac{\sum_{t} d_i(t)}{\sum_{t} n_i(t)}.
```

The two differ when cohort sizes differ; only the pooled rate is a binomial proportion, so only it carries an interval. The
equal-tailed Jeffreys interval is the posterior interval under the prior $`\mathrm{Beta}(\tfrac12,\tfrac12)`$,

```math
\Bigl[\,B_{\alpha/2}\bigl(D+\tfrac12,\,N-D+\tfrac12\bigr),\; B_{1-\alpha/2}\bigl(D+\tfrac12,\,N-D+\tfrac12\bigr)\Bigr],
```

with $`D=\sum_t d_i(t)`$, $`N=\sum_t n_i(t)`$ and $`B_q`$ the $`q`$-quantile of the Beta distribution, the lower bound set to $`0`$
when $`D=0`$ and the upper bound to $`1`$ when $`D=N`$. It replaces the Wald interval, whose coverage is poor for a rare event.

**Where the full treatment is:** the technical report, in `manuscripts/contraste-technical-report/sections/07-ratings.tex`
("The master scale and the calibration of grade PDs": equations `ratings-lra`, `ratings-jeffreys`, `ratings-clopper`,
`ratings-correlated` and `ratings-scaling`; "Carrying a PD curve to a new period: the approaches of Tasche": equations
`ratings-bayes`, `ratings-qmm`, `ratings-cpd`, `ratings-clr` and `ratings-chi2`).
