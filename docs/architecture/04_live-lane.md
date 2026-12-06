# The live lane

What the web recomputes in the reader's browser, from the committed artifacts alone, and what holds each to the
pipeline:

| Live computation | Code | Held by |
|---|---|---|
| An applicant's scorecard points, score and PD: the row of each characteristic's points table (numerical bins `[split_(i-1), split_i)`, category sets, the zero-WoE "Missing" row for anything else), the sum of the integer points, and the logistic of the intercept plus the coefficients times the WoE | `frontend/src/engine/scorer.ts` | `frontend/src/engine/parity.test.ts`: points and scores exactly, PDs within 1e-9, on the 50 sampled applicants of every variant that carries them |
| An applicant's EBM logit: the intercept plus each term's score at the applicant's bins (main terms at level 0, pairs at level 1) | `frontend/src/engine/scorer.ts` | the same test: logits within 1e-9 |
| Every light under the reader's policy: red if p < red, amber if p < amber, green otherwise, the rule of `riskvalidation`'s `Threshold.classify` for kind `p_value` | `frontend/src/lib/policy.ts` | the same test: under the committed alphas every committed light is reproduced |
| The decision at the reader's approval rate and LGD: the bad rate, the expected loss (LGD times the sum of PD times EAD) and the exposure of the approved, interpolated on the committed cut-off curves | `frontend/src/workbench/model.ts` (`atApproval`) | the swap-set table at 80% approval, computed applicant by applicant by the pipeline, shown beside it |
| C01's capital at the reader's approval rate and LGD: the pipeline commits each book's capital at unit LGD along its cut-off curve under each regime; retail capital is linear in the LGD, so the view multiplies and interpolates, exactly | `frontend/src/workbench/CapitalView.tsx` | `frontend/src/engine/credit.test.ts`: the retail risk weight equals `regulatory.irb` on the points C01 exports (CT-215) |
| C05's PD curve of each case 1 approach at a reader's forecast PD (Tasche 2013, quasi moment matching), the most prudent bounds at a reader's confidence and correlation (Pluto and Tasche 2005) and the IRB capital of each by regime | `frontend/src/engine/credit.ts` (`calibrate`, `qmm`, `mostPrudent`, `mostPrudentScaled`, `irbCapital`) | `frontend/src/engine/credit.test.ts`: `engines.pd_curve`, `engines.low_default` and `regulatory.irb` on the points C05 exports, 1e-9 relative (CT-209) |
| C22's exact size and power of the binomial, Vasicek-corrected binomial and Jeffreys tests for a reader's portfolio: the critical count under the PD applied and the tail of the count's true distribution there | `frontend/src/engine/sizepower.ts` | `frontend/src/engine/sizepower.test.ts`: `harness.exact.rejection_probability` and the tests' p-values on the points C22 exports, 1e-9 relative (CT-308) |
| C04's projection of a portfolio by grade under a one-year rating matrix with an origination mix (Engelmann 2024, the propagation (9)) and the TTC portfolio it drifts to (his Theorem 1); the Wald and Agresti-Coull intervals of a grade's PD at a reader's default correlation (Schuermann and Hanson 2004, (2.2), (3.3), (3.4)) and the Jeffreys interval; the IRB risk weight of a portfolio by grade under each default definition | `frontend/src/engine/transitions.ts` | `frontend/src/engine/transitions.test.ts`: `transitions.ttc`, `transitions.intervals` and `regulatory.irb` on the parity points of C04's models artifact, 1e-9 relative (CT-410, CT-411) |
| The regulatory calculators that belong to no case, on the regulatory-calculators document: the CRE20 risk-weight lookup with the LTV steps and the currency-mismatch adjustment, the output floor with its RBC90.1 phase-in, the sensitivities-based aggregation under the three correlation scenarios of MAR21.6 with the MAR21.4(5)(b) fallback, the liquidity-horizon cascade of MAR33.4, the standardised approach to CVA risk (the weighted sensitivities, the bucket charge with the hedging disallowance, the signed sum capped by the charge and the interest rate delta of one currency from MAR50.56 Tables 3 and 4), the default risk charge for non-securitisations (the maturity weight, the gross jump to default, the offsetting by seniority, the hedge benefit ratio and the bucket requirement) and the residual risk add-on (the weighted sum of gross notionals and the exclusions of MAR23.7). Every parameter is read from the document with its paragraph and in-force date; none is the web's own | `frontend/src/engine/regulatory.ts`, shown by the Methodology section on the regulation map (`frontend/src/pages/methodology/regulation.tsx`) | `frontend/src/engine/regulatory.test.ts`: the document's own examples and the other lookups, 1e-9 relative |
| C12's SA-CCR exposure at default of the interest rate class (CRE52) at a reader's collateral, on the case's netting set: replacement cost, multiplier, add-on, maturity factor and supervisory duration | `frontend/src/workbench/c12/saccr.ts` (`saCcr`) | `frontend/src/workbench/c12/c12.test.tsx`: the `sa_ccr` block of every C12 variant, every intermediate value, 1e-9 relative (the view lists a mismatch when a control moves the inputs away from the committed block) |
| C12's reduced BA-CVA capital (MAR50) by sector and rating class, chained from the live SA-CCR exposure | `frontend/src/workbench/c12/bacva.ts` (`baCva`) | `frontend/src/workbench/c12/c12.test.tsx`: the `ba_cva` block of every C12 variant, and all sixteen risk weights of MAR50.16 Table 1, 1e-9 relative. The full version (hedges) is not ported: C12 holds none |

Every threshold is labelled as policy, never as regulation, unless the row carries a regulatory reference
(`frontend/src/lib/labels.test.ts`, CT-104).

![Contraste end to end. Sources (public data, generators with a known truth, four licence classes) feed the offline pipeline: ingest, a leakage-safe split, the model ladder, the validation battery and the export of two contracts. The web replays the committed artifacts and recomputes the light parts live, held to the pipeline by parity tests.](../figures/architecture-lanes.svg)

*Figure: the live lane among the three. Read the web's two boxes: replay (the committed artifacts, as they are) and live
(an applicant's scores, every light under the reader's policy, the decision at any approval rate and LGD), the live box
held to the pipeline by parity tests. The drawing is the app's second architecture drawing (entry `architecture-lanes`
of `docs/figures/figures.json`).*

![How the web loads a case. The index lists the cases, a case manifest lists its variants, and each model or variant artifact is fetched once. The rail's selection is the key of every view, a view that has not caught up shows itself stale, parity tests hold the live computations to the pipeline, and a measured gate walks every route before a deploy.](../figures/architecture-web-flow.svg)

*Figure: the state every live computation reads. The selection (case, variant, challenger, policy thresholds, approval
rate, LGD and applicant) is the key of every view, and the live computations read only the committed artifacts, so they
are reproducible; the parity tests hold them to the pipeline (points and scores exactly, PDs and logits within 1e-9). The
drawing is the app's third architecture drawing (entry `architecture-web-flow` of `docs/figures/figures.json`).*

## The mathematics of the rows above

Each equation below is the one the technical report states for the method. Where the live lane computes it (the
scorecard's log-odds and PD, the EBM logit, the light of a p-value, the IRB capital, the C05 curve and bounds and the C22
rejection probabilities), the TypeScript port computes that equation and the parity test of its row compares the port to
the engine on points the pipeline exports; the weights of evidence, the information value, the points table, the EBM's
shape functions and its calibration map are fitted offline and read from the artifact. The full treatment of each is in
the report, named at the end of its paragraph.

**The scorecard.** For an input cut into bins $`i=1,\dots,n`$, let $`r_i^{E}`$ and $`r_i^{NE}`$ be the numbers of defaults
(events) and non-defaults in bin $`i`$, and $`r_T^{E}`$ and $`r_T^{NE}`$ their totals. The weight of evidence of the bin, and the
information value of the input, are

```math
\mathrm{WoE}_i=\log\frac{r_i^{NE}/r_T^{NE}}{r_i^{E}/r_T^{E}},\qquad
\mathrm{IV}=\sum_{i=1}^{n}(p_i-q_i)\log\frac{p_i}{q_i},\quad p_i=\frac{r_i^{NE}}{r_T^{NE}},\; q_i=\frac{r_i^{E}}{r_T^{E}},
```

so that a higher weight of evidence means a lower default rate. The scorecard is a logistic regression on the weights of
evidence of the $`k`$ retained inputs: the log-odds $`\eta`$ and the PD of an applicant with inputs $`x`$ are

```math
\eta(x)=\beta_0+\sum_{j=1}^{k}\beta_j\,\mathrm{WoE}_j(x_j),\qquad \mathrm{PD}(x)=\frac{1}{1+e^{-\eta(x)}},
```

which is the live row "intercept plus the coefficients times the WoE, then the logistic". The points table is a linear
rescaling of the log-odds in which a fixed number PDO of points doubles the odds; with $`S_{\mathrm{ref}}`$ the reference
score and $`\text{odds}_{\mathrm{ref}}`$ the odds at that score,

```math
\begin{aligned}
\text{Factor}&=\frac{\text{PDO}}{\ln 2},\qquad
\text{Offset}=S_{\mathrm{ref}}-\text{Factor}\,\ln(\text{odds}_{\mathrm{ref}}),
\\ \text{Points}_{j,b}&=\frac{\text{Offset}}{k}-\Big(\beta_j\,\mathrm{WoE}_{j,b}+\frac{\beta_0}{k}\Big)\text{Factor},
\end{aligned}
```

rounded to integers; the score of an applicant is the sum of the points of the bins its inputs fall in, which equals
$`\text{Offset}-\text{Factor}\,\eta(x)`$ before rounding, and it is why the live scorer sums integers and the parity test
compares the points exactly. Full treatment: the technical report, `06-credit-scoring.tex` (equations `cs-woe`,
`cs-logit` and `cs-points`).

**The explainable boosting machine.** The model is additive in shape functions and detected pairs,

```math
g\big(\mathbb{E}[y\mid x]\big)=\beta_0+\sum_{j}f_j(x_j)+\sum_{(i,j)\in\mathcal{P}}f_{ij}(x_i,x_j),
```

with $`g`$ the logit link and $`\mathcal{P}`$ the set of detected pairs, and it is exported as data: with $`T`$ terms,
$`b_t(x)`$ the bin of the record on the inputs of term $`t`$ and $`s_t`$ the score array of that term,

```math
\eta(x)=\beta_0+\sum_{t=1}^{T}s_t\big[b_t(x)\big],\qquad p(x)=\hat g\!\Big(\frac{1}{1+e^{-\eta(x)}}\Big),
```

where $`\hat g`$ is the isotonic calibration map fitted on the calibration slice. The live row reproduces $`\eta`$ (the
intercept plus each term's score at the applicant's bins); the map $`\hat g`$ stays in the artifact. Full treatment:
`06-credit-scoring.tex` (equations `cs-ebm` and `cs-ebm-export`).

**The lights.** The light of a p-value test and of a metric test under the policy are

```math
\text{light}=\begin{cases}\text{red}&p\lt \alpha_{\mathrm{red}}\\ \text{amber}&p\lt \alpha_{\mathrm{amber}}\\ \text{green}&\text{otherwise}\end{cases}
\qquad\text{and}\qquad
\text{light}=\begin{cases}\text{red}&m\ge m_{\mathrm{red}}\\ \text{amber}&m\ge m_{\mathrm{amber}}\\ \text{green}&\text{otherwise,}\end{cases}
```

with $`p`$ the p-value, $`m`$ the metric, and $`\alpha_{\mathrm{amber}}=0.05`$ and $`\alpha_{\mathrm{red}}=0.01`$ in the default
policy. The live lane applies the first form with the reader's thresholds in place of the policy's. Full treatment:
`16-validation-tests.tex` (equation `vt-light`).

**The IRB capital.** For a corporate exposure the capital requirement per unit of exposure is

```math
\begin{aligned}
K&=\left[\mathrm{LGD}\,\Phi\!\left(\frac{\Phi^{-1}(\mathrm{PD})}{\sqrt{1-R}}+\sqrt{\frac{R}{1-R}}\,\Phi^{-1}(0.999)\right)-\mathrm{PD}\cdot\mathrm{LGD}\right]
\frac{1+(M - 2.5)\,b}{1-1.5\,b},
\\ b&=\big(0.11852-0.05478\ln\mathrm{PD}\big)^2,
\end{aligned}
```

with $`R`$ the asset correlation of the class, $`M`$ the effective maturity in years, $`\Phi`$ the standard normal distribution
function and $`\mathrm{RWA}=12.5\,K\cdot\mathrm{EAD}`$. The retail classes carry no maturity adjustment, so for them the
factor $`(1+(M - 2.5)\,b)/(1-1.5\,b)`$ is absent, and the bracket is linear in the LGD, which is why the capital view multiplies
the capital at unit LGD by the reader's LGD. Full treatment: `10-credit-capital.tex` (equation `cc-irb`).

**Low-default portfolios (C05).** The PD curve of the approaches for a new period is smoothed by quasi moment matching,
with $`x`$ the grade (the worst grade first in this formula), $`D`$ default and $`N`$ survival,

```math
\mathbb{P}[D\mid X=x]\approx\frac{1}{1+\exp\bigl(\alpha+\beta\,\Phi^{-1}(\tilde F_N(x))\bigr)},\qquad
\tilde F_N(x)=\tfrac12\bigl(\mathbb{P}[X\lt x\mid N]+\mathbb{P}[X\le x\mid N]\bigr),
```

where the two constants make the unconditional PD and the accuracy ratio of the curve equal their targets. The most
prudent bound of a grade, at confidence $`\gamma`$ with $`N`$ pooled obligors and $`D`$ pooled defaults, is the largest $`p`$ with

```math
1-\gamma = \sum_{i=0}^{D}\binom{N}{i}p^{i}(1-p)^{N-i},
```

the upper Clopper-Pearson limit for independent defaults, and for correlated defaults, with $`\varphi`$ the standard normal
density and $`p(y)=\Phi\bigl((\Phi^{-1}(p)-\sqrt{\rho}\,y)/\sqrt{1-\rho}\bigr)`$ the default probability given the factor
$`Y=y`$ at asset correlation $`\rho`$, the largest $`p`$ with

```math
1-\gamma = \int_{-\infty}^{\infty}\varphi(y)\sum_{i=0}^{D}\binom{N}{i}\,p(y)^{i}\bigl(1-p(y)\bigr)^{N-i}\,\mathrm{d}y.
```

The bounds are then rescaled by one factor $`K`$ so that their obligor-weighted mean meets a target
$`\mathrm{PD}_{\text{target}}`$, with $`n_j`$ the obligors and $`\hat p_j`$ the bound of grade $`j`$,

```math
K\,\frac{\sum_j n_j\,\hat p_j}{\sum_j n_j} = \mathrm{PD}_{\text{target}},\qquad \hat p_{j,\text{scaled}} = K\,\hat p_j.
```

Full treatment: `07-ratings.tex` (equations `ratings-qmm`, `ratings-clopper`, `ratings-correlated` and `ratings-scaling`).

**Exact size and power (C22).** A count test of the binomial, Vasicek-corrected or Jeffreys kind depends on the data only
through the count $`D`$ and rejects at level $`\alpha`$ exactly when $`D\ge k^{*}`$, the smallest count whose p-value is below
$`\alpha`$ under the probability applied. With $`\bar F`$ the survival function of the binomial law (it appears in the equation below), under a true
probability $`\pi`$ and asset correlation $`\rho`$ the probability of rejection is

```math
P(\text{reject})=P_{\pi,\rho}(D\ge k^{*})=\int\bar F_{\mathrm{Bin}(N,\,p(x))}(k^{*}-1)\,\varphi(x)\,\mathrm{d}x,\qquad p(x)=\Phi\Bigl(\frac{\Phi^{-1}(\pi)-\sqrt{\rho}\,x}{\sqrt{1-\rho}}\Bigr),
```

and the binomial tail alone when $`\rho=0`$. The critical count of the Vasicek-corrected test comes from the mixture

```math
P(D\ge k)=\int_{-\infty}^{\infty}P\bigl(\mathrm{Bin}(N,\mathrm{PD}(x))\ge k\bigr)\,\varphi(x)\,\mathrm{d}x,\qquad
k^{*}=\min\{k:\;P(D\ge k)\le 1-q\},
```

with $`q`$ the confidence level and $`\mathrm{PD}(x)`$ the default probability given the factor value $`x`$. Full treatment:
`16-validation-tests.tex` (equations `vt-exact` and `vt-mixture`).

**Not transcribed here.** The expected loss at an approval rate (the LGD times the sum of the PD times the EAD of the
approved) has no labelled equation in the report, and stays in the table above in words. The propagation of C04's
portfolio by grade is not transcribed either: its equations are those of the web's case text
(`frontend/src/content/cases/C04.tsx`), which have no labelled equation in the technical report.

## What is replayed and not live

The table above is the whole live lane. Everything else the web draws is read from the committed artifacts, computed by the pipeline offline
and labelled replay: the fitted models (the scorecard and EBM fits, the GBM and TabPFN scores), the validation tests themselves (the web
re-lights their committed p-values under the reader's policy but never re-runs a test), the expected credit loss engine, the interest rate
risk in the banking book shocks, the loss-distribution and Vasicek simulations and the other cases' engines. No module of `frontend/src/`
draws a random number (a search for `Math.random` finds none), so no simulation runs in the browser.

## The live lane is TypeScript ports (decision D16-9)

The live lane stays what the table above lists: TypeScript ports of the engine's calculators in `frontend/src/engine/`, each held to the
engine by a parity test on points the pipeline exports. `riskvalidation` is published on PyPI (the release the pipeline pins), and its core
depends only on NumPy and SciPy, so Pyodide could install it. Pyodide is admitted only by measurement, feature by feature: when the gate
measures its cold start and run time in the browser and a parity test reproduces the committed value. No such measurement exists and none is
planned, so no Pyodide lane is wired and no wheel is committed to this repository.
