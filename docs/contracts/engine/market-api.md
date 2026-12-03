# Engine market API contract: `engine-market-api` 1.1.2

Owner: U8-S (unit sizing `plans/contraste/units/U8-sizing.md`, CAOS_MANAGE). Implemented by U8-E in `riskvalidation.market` and
`riskvalidation.validation.market` (repository CAOS_RiskValidation); called by the C11 and C13 bakes (U8-P1, U8-P2). The tests of
every function are written by U8-E against this file: a function exists with exactly the signature below, and each golden value or
invariant is a test. Changing a signature, a unit or a golden value is a breaking change (a new major version of this contract).
Sources: dossier 05 (the market, counterparty, balance-sheet, liquidity, operational risk and stress methods dossier of 2026-10-04, in the coordination repository, sections A.0 to A.2 for the estimators
and B.1 to B.6 for the back-tests and the comparison, and "Implications for Contraste" for the ladder, the champion rule and the
leakage-safe windows), dossier 01 (`wip/contraste/01-basel-pillar1-pillar2-framework-2026-10-04.md`, section D.4 for MAR32.9 Table 1,
the desk limits of MAR32.18 to MAR32.19 and the PLA test of MAR32.36 to MAR32.42) and dossier 08 (`wip/contraste/08-data-and-scenario-sources-2026-10-04.md`,
C.2, C.5 and C.8 for the public series); the product SDD section 5 gives the cases C11 and C13 and their variants.

**Where the mathematics is derived.** The equations added to the function sections below are transcribed, with the symbols of the source, from the technical report of the product (`manuscripts/contraste-technical-report/sections/11-market.tex`, section "Methods: market risk: value at risk, expected shortfall and their back-tests"). Its subsection "Value-at-risk and expected shortfall estimators" holds the definition of the pair, the historical, parametric, volatility-model and extreme-value estimators and the joint scoring rule; the subsection "CAViaR and the score-driven models" holds the quantile-autoregression and score-driven recursions; the subsection "Back-tests of value at risk and expected shortfall" holds the coverage, independence, duration, dynamic-quantile, traffic-light, expected-shortfall, comparison and desk tests. Each equation carries the title of its subsection, and a line after it maps each symbol to the parameter or return name of the function; the contract of the function (signature, units, invariants, golden values) is the text above it and is unchanged. A function whose formula the report states neither as a labelled equation, nor in an algorithm, nor in its running text gets none here; an equation taken from an algorithm line or from the running text says so in its paragraph. The sections for the modules `conformal.py` and `pla_complement.py` take theirs from `sections/17-proposed.tex`, the subsections "Adaptive conformal recalibration of the value at risk" and "A scale-and-level complement to the profit-and-loss attribution test", cited in the same form.

The engine computes; it states no compliance claim. Nothing here is a Basel requirement beyond what the dossier lines cite; policy
parameters (alphas of a light, thresholds, replication counts) are supplied by the caller or stated by the function. Every constant and
golden value below is transcribed from, or recomputed from a formula of, the dossier line named on it; an item the dossier marks
UNVERIFIED, or that the dossier does not give, is marked UNVERIFIED here and is not silently decided. Three kinds of mark are used:
**UNVERIFIED** (the dossier says so, or does not give the detail: U8-E reads the primary source before transcription), **D-n** (a
contract decision this unit takes where the dossier leaves a choice open, with its reason; the integrator may amend it before U8-E
starts) and **Golden** (a number recomputed by `tests/contracts_u8/market_math.py` from the formula the line names).

## Conventions (all functions)

- Arrays are `numpy.ndarray` of `float64` (integers `int64`, flags `bool`, dates `datetime64[D]`). Shapes: `T` observations (days), `M`
  models, `K` the size of a window.
- **Return convention in the engine, positive loss numbers in the documents** (dossier 05 A.0). A return `y` is a decimal of the
  portfolio value; at a tail level `alpha` (0.01 or 0.025) the engine stores `VaR = v = F^-1(alpha)` and `ES = e = (1/alpha) integral
  of F^-1(u) du over (0, alpha)`, both negative in practice, with `e <= v`. The case documents store positive loss numbers
  (`loss = -y`, `VaR_loss = -v`, `ES_loss = -e`) and carry a required `sign_convention` field (`engine_convention =
  "return-negative"`, `document_convention = "positive-loss"`, a bilingual definition); the conversion is made once, at the reporting
  layer, with `conventions.to_loss_numbers`. Functions named `*_loss` or taking `loss` arguments are the exceptions and say so.
- **Exceedance**: day `t` is an exceedance when `loss_t > VaR_loss_t`, equivalently `y_t < v_t` (dossier 05 B: `I_t = 1{loss_t > VaR_t}`).
  The FZ0 indicator is `1{y <= v}` (A.1); the two differ only at equality, which the documents treat as no exceedance.
- **Leakage**: every forecast function receives only data dated before the forecast day and returns the forecast for the next day (the
  rolling scheme of dossier 05 "Candidate cases and leakage-safe evaluation windows"); no function receives the realised value of the
  day it forecasts. The case documents record, per forecast day, the end of its estimation window, which is strictly before the day
  (a producer check, since a date comparison is not a JSON Schema rule); the hyperparameters (window length, lambda, EVT threshold
  fraction, the CAViaR and GAS starts and the seed) are fixed once, for every window, on 1995-01-01 to 2003-12-31 (decision D1 of the U8
  sizing: the span ends before the earliest test window, calm 2004-06, and a span reaching into the 2004 to 2006 calm window would tune on it); the six
  windows have the dates of decision D2 (calm 2004-01-02 to 2006-12-29; equity 2007-09 2007-07-02 to 2009-06-30; FX 2008 2008-07-01 to
  2009-06-30; equity 2020 2020-02-03 to 2020-06-30; rates 2022 2022-01-03 to 2022-12-30; mixed 2023 2023-03-01 to 2023-05-31), which the
  schemas bind to the window ids. No lead-in: a window with fewer than 250 forecast days carries the Basel traffic light as
  `not_evaluated` with its reason (decision D3; MAR32.9 is defined on 250 observations) and every other back-test runs on the days it has.
- **Missing days**: a day missing from a public series (a holiday, a gap) is skipped in the rolling window and counted in the document
  (`data_status.missing_days`), never filled; a function never receives a NaN return (`ValueError`); the caller removes the day.
- Every function is pure and deterministic (no hidden state, no I/O, inputs never mutated); a function that simulates or bootstraps takes
  a `seed: int` and gives the same result for the same seed. A fit is deterministic for the same inputs (the optimiser, its starts and
  its tolerance are fixed by the implementation and reported in the fit).
- Dataclasses are frozen. A function that cannot compute a value because data is missing raises `ValueError` with the reason, or (a
  validation function) returns the `not_evaluated` light with its reason in `notes` and `statistic`, `p_value` and `metric` all null; it
  never returns a placeholder number. Two cases the dossier names: a duration test with no completed spell, and the ES of a conditional
  EVT with a fitted shape `xi` at or above 1 (the formula of A.2 row 10 is valid for `xi < 1`).
- A validation function returns one `TestResult` of `riskvalidation`, serialised by `TestResult.to_dict()` into a row that validates against
  `common/test-result` (the schema `docs/contracts/schemas/common/test-result.schema.json`): `test_id`, `model_id`, `segment`, `statistic`,
  `p_value`, `metric`, `h0`, `alternative`, `policy_version`, `alpha_amber`, `alpha_red`, `light`, `n`, `n_events`, `inputs_hash`,
  `reference`, `notes`, `extras`. The `test_id` is `market.<function name>`; the `segment` is `alpha=<alpha>` for a test at a tail level
  (null for a test with none); a row never carries a number when `light` is `not_evaluated`.
- The parameters of a light rule that are not alphas travel in the row's `extras["thresholds"]`, a mapping from the parameter name to
  its value, beside `alpha_amber` and `alpha_red`; a view reads them from there to explain a light.
- Tolerance: every golden value states its own tolerance or is exact; a golden stated to six decimals holds to `5e-7`.

## How the documents use the engine

| Document block (schema) | Produced by |
|---|---|
| C11 `outputs.grid`, `models[].by_level[].var`, `es`, `es_status`, `es_undefined_days` | `historical.*`, `parametric.*`, `garch.*`, `evt.*`, `caviar.*`, `gas_fz.*`, converted by `conventions.to_loss_numbers` |
| C11 `outputs.models[].by_level[].fz0_mean`, `n_fz0`, `tick_loss_mean` | `scoring.mean_scores` |
| C11 `outputs.models[].by_level[].traffic_light` (alpha 0.01 only) | `frtb.traffic_light_zone`, `frtb.binomial_cumulative_probability`; C11 models `fit.traffic_light` rows: `frtb.mar32_multiplier` |
| C11 `outputs.comparison.dm`, `mcs`, `champions` | `scoring.diebold_mariano`, `scoring.model_confidence_set` |
| C11 `outputs.es_backtests` and the `tests` rows | `validation.market.acerbi_szekely` and the other back-tests |
| C11 `outputs.hyperparameters`, models `fit.ladder` (`window_fits`, `evt` diagnostics) | `evt.threshold_stability`, the fits of `garch`, `caviar`, `gas_fz` |
| C13 `outputs.example`, `pla`, `detection` | `frtb.pla_spearman`, `pla_ks`, `pla_zone`, `validation.market.pla_test` |
| C13 `outputs.desk_backtest` | `frtb.desk_exceptions`, `desk_exception_limit`, `validation.market.desk_backtest` |
| C11 and C13 `tests` | `riskvalidation.validation.market.*` (rows of `common/test-result`) |

The Kenneth French returns are **derived-only** (dossier 08 C.5): a C11 window with a derived-only component commits forecasts, scores
and test statistics but not the realised loss series (`grid.realised_loss.status = "withheld-derived-only"` with its reason); the
Treasury par curve and the H.10 rates are mirror-allowed (dossier 08 C.2, C.8) and a window built only on them may carry the realised
series, so a view can draw the P&L bars and a test can recompute the exceedances.

## Module `riskvalidation/market/conventions.py`

The sign convention of dossier 05 A.0, and VaR and ES at a tail level from a sample or a distribution.

### `riskvalidation.market.conventions.to_loss_numbers`

```python
def to_loss_numbers(values: np.ndarray) -> np.ndarray: ...
```

- Units: any array of returns, VaR or ES in the return convention (decimals); the result has the same shape, positive loss numbers.
- Invariants: the result is `-values`; it is the inverse of `from_loss_numbers`; a NaN is kept as NaN (the caller reports an undefined
  ES as null in the document, never as a number); the function is the only place the sign is flipped.
- Golden: `[-0.023263, -0.026652]` gives `[0.023263, 0.026652]`.

### `riskvalidation.market.conventions.from_loss_numbers`

```python
def from_loss_numbers(values: np.ndarray) -> np.ndarray: ...
```

- Units: positive loss numbers (decimals); the result is in the return convention.
- Invariants: `from_loss_numbers(to_loss_numbers(x))` equals `x` exactly.
- Golden: `[0.02, 0.03]` gives `[-0.02, -0.03]`.

### `riskvalidation.market.conventions.var_es_from_sample`

```python
def var_es_from_sample(returns: np.ndarray, alpha: float) -> tuple[float, float]: ...
```

- Units: `returns` (N,) decimals; `alpha` in (0, 0.5] (widened from the open interval so that the median-level golden of `volatility_updated_hs_var_es` runs; the other functions of this contract keep the open (0, 0.5)); the result `(var, es)` in the return convention.
- Invariants: with `k = ceil(alpha * N)` and the returns `r(1) <= ... <= r(N)` sorted ascending, `var = r(k)` (D-3: the left-continuous
  inverse `F^-1(alpha) = inf{y : F(y) >= alpha}` of A.0) and `es = (sum_{i<k} r(i) + (alpha N - (k - 1)) r(k)) / (alpha N)`, the
  tail integral `(1/alpha) integral_0^alpha F^-1(u) du` of the empirical quantile function of A.0: the k-th return carries the fractional
  weight `alpha N - (k - 1)` when `alpha N` is not an integer (review F4: the mean of the k smallest overstates the tail count, and `alpha N` is
  2.5 and 6.25 for the 250-day rung at 0.01 and 0.025); `es <= var`; `ValueError` for `alpha` outside (0, 0.5], `N = 0` or a NaN; the
  result is invariant to the order of `returns`.
- Golden: `returns = [-0.001 * i for i in 1..100]`: `alpha = 0.05` gives `var = -0.096` and `es = -0.098` (`k = 5`, an integer
  `alpha N`); `alpha = 0.025` gives `var = -0.098` and `es = -0.0992` (`k = 3`, `alpha N = 2.5`: `(-0.100 - 0.099 + 0.5 * -0.098) / 2.5`).

The empirical pair of a sample is the order statistic and the empirical tail integral of the technical report (`11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Historical simulation, age-weighted and filtered").

```math
\widehat v=r_{(k)},\qquad \widehat e=\frac{\sum_{i\lt k}r_{(i)}+(\alpha N-(k-1))\,r_{(k)}}{\alpha N},\qquad k=\lceil\alpha N\rceil.
```

Here $`r_{(1)}\le\dots\le r_{(N)}`$ are the sorted returns and $`k=\lceil\alpha N\rceil`$; when $`\alpha N`$ is not an integer the $`k`$-th return carries the fractional weight $`\alpha N-(k-1)`$. Mapping to the signature: $`N`$ is `len(returns)`, $`\alpha`$ is `alpha`, $`r_{(i)}`$ is the $`i`$-th element of `returns` sorted ascending, $`\widehat v`$ is `var` and $`\widehat e`$ is `es`. The equation is the invariant `var = r(k)`, `es = (sum_{i<k} r(i) + (alpha N - (k - 1)) r(k)) / (alpha N)` of the function, written as a display; `historical_var_es` applies it to `returns[-window:]`.

### `riskvalidation.market.conventions.var_es_from_distribution`

```python
def var_es_from_distribution(ppf: Callable[[np.ndarray], np.ndarray], alpha: float, n_nodes: int = 200) -> tuple[float, float]: ...
```

- Units: `ppf` the quantile function of the return distribution (vectorised); `alpha` in (0, 0.5); the result `(var, es)` in the return convention.
- Invariants: `var = ppf(alpha)` and `es = (1/alpha) integral_0^alpha ppf(u) du` by Gauss-Legendre quadrature with `n_nodes` nodes (the
  definition of A.0); `es <= var`; for a location-scale family the result is affine in the location and scale.
- Golden: (formula of A.2 row 4, `es = mu - sigma phi(z)/alpha` with `z = Phi^-1(alpha)`) the standard normal at `alpha = 0.01` gives
  `var = -2.326348` and `es = -2.665214`; at `alpha = 0.025` it gives `var = -1.959964` and `es = -2.337803` (tolerance `1e-5`).

The pair that the function computes is the definition of value at risk and expected shortfall of the technical report (section "Methods: market risk: value at risk, expected shortfall and their back-tests", file `11-market.tex`, the opening definition): the left-continuous inverse of the distribution function at the tail level and its tail integral.

```math
v_t=F_t^{-1}(\alpha),\qquad e_t=\frac1\alpha\int_0^\alpha F_t^{-1}(u)\,\mathrm{d}u\;\le\;v_t.
```

Here $`F_t`$ is the distribution function of the return $`y_t`$ given everything observed before day $`t`$, $`\alpha`$ the tail level, $`v_t`$ the value at risk and $`e_t`$ the expected shortfall, both negative in practice. Mapping to the signature: $`F_t^{-1}`$ is `ppf`, $`\alpha`$ is `alpha`, $`v_t`$ is the first element `var` of the result and $`e_t`$ the second, `es`; the integral over $`u`$ is the Gauss-Legendre quadrature with `n_nodes` nodes. The invariant `es = (1/alpha) integral_0^alpha ppf(u) du` above is the second member of the equation.

## Module `riskvalidation/market/historical.py`

The historical-simulation family of dossier 05 A.2 rows 1 to 3. Every function takes the returns dated before the forecast day, most
recent last, and returns the one-step forecast in the return convention.

### `riskvalidation.market.historical.age_weights`

```python
def age_weights(lam: float, k: int) -> np.ndarray: ...
```

- Units: `lam` in (0, 1), `k >= 1` a count of days; the result (k,) weights, index 0 the return observed one day ago.
- Invariants: `w_i = (1 - lam) / (1 - lam^k) * lam^(i-1)` for `i = 1..k` (A.2 row 2); the weights sum to 1 and decrease in `i`.
- Golden: `lam = 0.98`, `k = 100` (the worked example of Boudoukh, Richardson and Whitelaw 1998 in A.2 row 2) gives `w_1 = 0.023058`
  and a sum of 1.

The weights of the age-weighted historical simulation are the geometrically decaying, normalised weights of the technical report (`11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Historical simulation, age-weighted and filtered").

```math
w_i=\frac{1-\lambda}{1-\lambda^{K}}\,\lambda^{\,i-1},\qquad i=1,\dots,K,\qquad\sum_{i=1}^{K}w_i=1.
```

Here $`w_i`$ is the weight of the return observed $`i`$ days ago, $`\lambda`$ the decay and $`K`$ the number of weights. Mapping to the signature: $`\lambda`$ is `lam`, $`K`$ is `k`, and $`w_i`$ is element `i-1` of the result (index 0 is the return observed one day ago). The form agrees with the invariant `w_i = (1 - lam) / (1 - lam^k) * lam^(i-1)` of the page; the sum of the weights is the invariant "the weights sum to 1".

### `riskvalidation.market.historical.historical_var_es`

```python
def historical_var_es(returns: np.ndarray, alpha: float, window: int) -> tuple[float, float]: ...
```

- Units: `returns` (N,) decimals with `N >= window`; `window` in days (250 or 500 for rung 1); the result in the return convention.
- Invariants: equal to `var_es_from_sample(returns[-window:], alpha)`; `ValueError` if `N < window`; a crisis return that leaves the window
  moves the result (the "ghost" effect of A.2 row 1 is a property to display, not to hide).
- Golden: `returns = [-0.001 * i for i in 1..100]`, `window = 100`, `alpha = 0.05` gives `(-0.096, -0.098)`.

### `riskvalidation.market.historical.age_weighted_var_es`

```python
def age_weighted_var_es(returns: np.ndarray, alpha: float, lam: float, window: int) -> tuple[float, float]: ...
```

- Units: `returns` (N,) decimals with `N >= window`; `lam` in (0, 1) (0.98 and 0.99 for rung 2); the result in the return convention.
- Invariants (Boudoukh, Richardson and Whitelaw 1998, pages 6 and 7; review of the engine, finding B1): the weight of the return observed `i` days ago is `age_weights(lam, window)[i-1]`; the returns are sorted
  ascending with weights `w_j` and cumulated weights `C_j`. Half of each weight lies on each side of its return, up to the point halfway to the neighbour, so the quantile function `Q` has two knots per return: `(C_j - w_j/2, r_j)`
  and, at the cumulated weight, `(C_j, (r_j + r_(j+1))/2)` (a knot halfway between neighbouring returns; the last return has only the first), linear between knots, constant at `r_1` below the first and at `r_N` above the last.
  `var = Q(alpha)`. Interpolating only between the first knots of each return is wrong: it gives 2.647 percent where the paper gives 2.63. Decision D-9 (the paper gives no ES rule): `es` is the tail integral
  `(1/alpha) integral_0^alpha Q(u) du` of that same `Q` (the definition of A.0 applied to the distribution the VaR is read from), exact by trapezoids; `es <= var` because `Q` is nondecreasing. As `lam` tends to 1 the
  result is the equal-weight interpolation of the paper (its historical simulation, 2.35 percent, halfway between 2.40 and 2.30), within one return spacing of `historical_var_es`, not equal to it.
- Golden: the table of page 6, `lam = 0.98`, `window = 100`, `alpha = 0.05`, with the returns -3.3, -2.9, -2.7, -2.5, -2.4 and -2.3 percent observed 3, 2, 65, 45, 5 and 30 days ago and every other return of the window above -2.3 percent:
  the cumulated weights give the knots `(0.0478, -2.70 percent)` and `(0.0511, -2.60 percent)` (the paper: `2.70 - 0.10 (0.05 - 0.0478)/(0.0511 - 0.0478)`), so `var = -0.026338` (the paper: 2.63 percent) and `es = -0.030471`;
  the same six returns observed 25 days later (28, 27, 90, 70, 30 and 55 days ago) give `var = -0.023419` (the paper: 2.34 percent) and `es = -0.028055`.

### `riskvalidation.market.historical.filtered_hs_var_es`

```python
def filtered_hs_var_es(std_residuals: np.ndarray, mu_next: float, sigma_next: float, alpha: float) -> tuple[float, float]: ...
```

- Units: `std_residuals` (N,) standardised residuals `z_t = (r_t - mu_t) / sigma_t` (the conditional mean removed, so the mean is not counted twice) of a GARCH or EWMA filter fitted on data before the forecast day;
  `mu_next` and `sigma_next` the one-step conditional mean and volatility (decimals); the result in the return convention.
- Invariants: the scenarios are `r*_{T+1} = mu_next + sigma_next * z_s` for every residual `z_s` (A.2 row 3; D-4: all residuals are used,
  not a random bootstrap, so the forecast is deterministic) and the result is `var_es_from_sample(scenarios, alpha)`; with `mu_next = 0` the
  result scales linearly with `sigma_next`; `ValueError` for `sigma_next <= 0`.
- Golden: `std_residuals = [-2, -1, 0, 1, 2]`, `mu_next = 0`, `sigma_next = 0.01`, `alpha = 0.2` gives `(-0.02, -0.02)` (`k = 1`).

The scenarios of filtered historical simulation rescale each standardised residual to the forecast conditional mean and scale (technical report, `11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Historical simulation, age-weighted and filtered").

```math
r^{*}_{T+1,s}=\mu_{T+1}+\sigma_{T+1}\,z_s,\qquad z_t=\frac{r_t-\mu_t}{\sigma_t}.
```

Here $`z_t`$ is the standardised residual of day $`t`$ (the conditional mean $`\mu_t`$ removed, so the mean is not counted twice), $`\mu_{T+1}`$ and $`\sigma_{T+1}`$ are the one-step conditional mean and scale, and $`r^{*}_{T+1,s}`$ is scenario $`s`$; the pair is read from the scenarios by the empirical estimator of `var_es_from_sample`. Mapping to the signature: $`z_s`$ is element `s` of `std_residuals` (the second member defines what the caller supplies), $`\mu_{T+1}`$ is `mu_next`, $`\sigma_{T+1}`$ is `sigma_next`, and the scenarios are the array passed to `var_es_from_sample(scenarios, alpha)`. Every residual is used once, without a random bootstrap (decision D-4).

### `riskvalidation.market.historical.volatility_updated_hs_var_es`

```python
def volatility_updated_hs_var_es(returns: np.ndarray, sigma_hist: np.ndarray, sigma_next: float, alpha: float) -> tuple[float, float]: ...
```

- Units: `returns` (N,) decimals; `sigma_hist` (N,) the conditional volatility estimated on each of those days; `sigma_next` the volatility
  for the forecast day; `alpha` in (0, 0.5] (as `var_es_from_sample`, which it calls); the result in the return convention.
- Invariants: the scenarios are `r*_i = r_i * sigma_next / sigma_hist_i` (Hull and White 1998, A.2 row 3) and the result is
  `var_es_from_sample(scenarios, alpha)`; with `sigma_hist` constant and equal to `sigma_next` the result equals `historical_var_es` on the whole input.
- Golden: `returns = [-0.02, 0.01]`, `sigma_hist = [0.01, 0.02]`, `sigma_next = 0.015`, `alpha = 0.5` gives scenarios `[-0.03, 0.0075]` and `(-0.03, -0.03)`.

## Module `riskvalidation/market/parametric.py`

Rungs 3 and 4: delta-normal, Cornish-Fisher, EWMA (dossier 05 A.2 rows 4 to 6).

### `riskvalidation.market.parametric.delta_normal_var_es`

```python
def delta_normal_var_es(mu: float, sigma: float, alpha: float) -> tuple[float, float]: ...
```

- Units: `mu` and `sigma` the portfolio mean and volatility over the horizon (decimals), `sigma > 0`; the result in the return convention.
- Invariants: `var = mu + Phi^-1(alpha) * sigma` and `es = mu - sigma * phi(Phi^-1(alpha)) / alpha` (A.2 row 4 in the return convention);
  `es <= var`; affine in `mu` and linear in `sigma`.
- Golden: `(mu, sigma, alpha) = (0, 1, 0.01)` gives `(-2.326348, -2.665214)`; `(0, 1, 0.025)` gives `(-1.959964, -2.337803)`.

The delta-normal pair is the normal quantile and the normal tail integral, obtained from the definition by the substitution $`z=\Phi^{-1}(u)`$ (technical report, `11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Parametric estimators: delta-normal, Cornish-Fisher and the exponentially weighted average").

```math
\widehat v=\mu+\Phi^{-1}(\alpha)\,\sigma,\qquad
\widehat e=\mu+\frac{\sigma}{\alpha}\int_{-\infty}^{\Phi^{-1}(\alpha)}z\,\varphi(z)\,\mathrm{d}z=\mu-\sigma\,\frac{\varphi\!\left(\Phi^{-1}(\alpha)\right)}{\alpha}.
```

Here $`\Phi`$ and $`\varphi`$ are the standard normal distribution function and density; the second equality holds because $`z\varphi(z)=-\varphi'(z)`$. Mapping to the signature: $`\mu`$ is `mu`, $`\sigma`$ is `sigma`, $`\alpha`$ is `alpha`, $`\widehat v`$ is `var` and $`\widehat e`$ is `es`. The last member is the invariant `es = mu - sigma * phi(Phi^-1(alpha)) / alpha` of the page.

### `riskvalidation.market.parametric.cornish_fisher_var`

```python
@dataclass(frozen=True)
class CornishFisher:
    var: float      # return convention
    z_cf: float     # the adjusted quantile
    valid: bool     # the validity domain holds

def cornish_fisher_var(mu: float, sigma: float, skew: float, excess_kurtosis: float, alpha: float) -> CornishFisher: ...
```

- Units: `mu`, `sigma` decimals; `skew` and `excess_kurtosis` dimensionless; `alpha` in (0, 0.5).
- Invariants: with `z = Phi^-1(alpha)`, `z_cf = z + (z^2-1) S/6 + (z^3-3z) Ke/24 - (2 z^3 - 5 z) S^2/36` and `var = mu + z_cf * sigma` (A.2 row 5);
  with `S = Ke = 0` the result equals the delta-normal VaR. The expansion is non-monotone for large `S` and `Ke` and the dossier requires the
  validity domain to be reported; D-6: `valid` is true when the derivative of the map `z -> z_cf(z)`, `1 + 2zS/6 + (3z^2-3)Ke/24 - (6z^2-5)S^2/36`,
  is positive at every point of `[Phi^-1(alpha), 0]` (checked on a grid of 201 points); the dossier does not define the domain. The origin of Cornish-Fisher VaR
  (Zangari, RiskMetrics Monitor 1996) is UNVERIFIED in the dossier. A document reports `valid = false` rather than hiding the forecast.
- Golden: (formula of A.2 row 5) `alpha = 0.01`, `S = -0.5`, `Ke = 1.0` gives `z_cf = -2.833709` and `valid = True`; `S = -3`, `Ke = 20` gives `z_cf = -5.821010` and
  `valid = False`.

The Cornish-Fisher quantile corrects the normal quantile for the skewness and the excess kurtosis, and the derivative of the map decides the validity flag (technical report, `11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Parametric estimators: delta-normal, Cornish-Fisher and the exponentially weighted average").

```math
z_{CF}=z+\frac{(z^2-1)S}{6}+\frac{(z^3-3z)K_e}{24}-\frac{(2z^3-5z)S^2}{36},\qquad z=\Phi^{-1}(\alpha),\qquad\widehat v=\mu+z_{CF}\,\sigma,
```

```math
\frac{\mathrm{d} z_{CF}}{\mathrm{d} z}=1+\frac{2zS}{6}+\frac{(3z^2-3)K_e}{24}-\frac{(6z^2-5)S^2}{36}.
```

Here $`S`$ is the skewness and $`K_e`$ the excess kurtosis of the window. Mapping to the signature: $`S`$ is `skew`, $`K_e`$ is `excess_kurtosis`, $`\mu`$ and $`\sigma`$ are `mu` and `sigma`, $`\alpha`$ is `alpha`, $`z_{CF}`$ is the field `z_cf` and $`\widehat v`$ is the field `var` of `CornishFisher`. The derivative must be positive at every point of $`[\Phi^{-1}(\alpha),0]`$, checked on a grid of 201 points; that check is the field `valid` (decision D-6). Both equations are the formulas the invariants above state in code spans.

### `riskvalidation.market.parametric.ewma_variance`

```python
def ewma_variance(returns: np.ndarray, lam: float, initial_variance: float) -> np.ndarray: ...
```

- Units: `returns` (T,) decimals; `lam` in (0, 1) (0.94 daily, 0.97 monthly, A.2 row 6); `initial_variance` the variance before the first return; the result (T+1,)
  one-step variances, element 0 the initial variance and element `t+1` the forecast for day `t+1` after observing `r_t`.
- Invariants: `sigma2_{t+1|t} = lam * sigma2_{t|t-1} + (1 - lam) * r_t^2` (the zero-mean assumption is part of the method, A.2 row 6); every element is
  positive when `initial_variance > 0`; `ValueError` for `initial_variance <= 0`.
- Golden: `returns = [0.02]`, `lam = 0.94`, `initial_variance = 0.0001` gives `[0.0001, 0.000118]`.

The exponentially weighted moving average updates the variance recursively with the decay $`\lambda`$, and the effective memory is the number of days after which an observation keeps a share $`\epsilon`$ of its weight (technical report, `11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Parametric estimators: delta-normal, Cornish-Fisher and the exponentially weighted average").

```math
\sigma^2_{t+1\mid t}=\lambda\,\sigma^2_{t\mid t-1}+(1-\lambda)\,r_t^2,\qquad K=\frac{\ln\epsilon}{\ln\lambda}.
```

Here $`\sigma^2_{t+1\mid t}`$ is the variance forecast for day $`t+1`$ after observing $`r_t`$; the mean is assumed to be zero, which is part of the method. Mapping to the signature of `ewma_variance`: $`\lambda`$ is `lam`, $`r_t`$ is an element of `returns`, $`\sigma^2_{t\mid t-1}`$ at the start of the recursion is `initial_variance` (element 0 of the result), and $`\sigma^2_{t+1\mid t}`$ is element `t+1` of the result. Mapping for `ewma_effective_days`: $`\epsilon`$ is `tolerance`, $`\lambda`$ is `lam` and $`K`$ is the returned number of days (the second member, see that function).

### `riskvalidation.market.parametric.ewma_effective_days`

```python
def ewma_effective_days(lam: float, tolerance: float) -> float: ...
```

- Units: `lam` in (0, 1), `tolerance` in (0, 1); the result a number of days (a float).
- Invariants: `K = ln(tolerance) / ln(lam)` (A.2 row 6); increasing in `lam`.
- Golden: `(0.94, 0.01)` gives `74.4` and `(0.97, 0.01)` gives `151.2` (74.427 and 151.191); the dossier states 74 days and 151 days at 1 percent, the integer parts.

The effective memory $`K=\ln\epsilon/\ln\lambda`$ is the second member of the equation displayed under `ewma_variance` (technical report, `11-market.tex`, same paragraph), with $`\epsilon`$ the share of its initial weight that an observation keeps, `tolerance`, and $`\lambda`$ the decay, `lam`; the result is $`K`$ as a float.

### `riskvalidation.market.parametric.ewma_var_es`

```python
def ewma_var_es(returns: np.ndarray, lam: float, alpha: float, initial_variance: float) -> tuple[float, float]: ...
```

- Units: `returns` (T,) decimals before the forecast day; the result in the return convention.
- Invariants: the one-step variance is `ewma_variance(returns, lam, initial_variance)[-1]` and the result is `delta_normal_var_es(0, sqrt(variance), alpha)` (rung 4: the quantile is
  normal and the mean is zero).
- Golden: `returns = [0.02]`, `lam = 0.94`, `alpha = 0.01`, `initial_variance = 0.0001` gives `(-0.025271, -0.028952)` (`sigma = 0.010863`).

## Module `riskvalidation/market/garch.py`

Rung 5: GARCH(1,1), GJR-GARCH and EGARCH with Student-t innovations, through `arch` (dossier 05 A.2 rows 7 to 9 and the library mapping).

### `riskvalidation.market.garch.GarchFit`

```python
@dataclass(frozen=True)
class GarchFit:
    kind: str                       # "garch", "gjr" or "egarch"
    innovation: str                 # "student-t", "skew-t" or "normal"
    params: dict[str, float]        # omega, alpha[1], gamma[1] (gjr), beta[1], nu, mu
    log_likelihood: float
    converged: bool
    n_obs: int
```

- Units: parameters as returned by `arch` for returns scaled to percent (the engine rescales: `omega` is reported in decimals squared); `nu` degrees of freedom; counts.
- Invariants: for `kind = "garch"` the fit satisfies `omega > 0`, `alpha >= 0`, `beta >= 0` and `alpha + beta < 1` (A.2 row 7) or `converged` is false; for `"gjr"` the
  recursion is `sigma2_t = omega + (alpha + gamma * 1{eps_{t-1} < 0}) eps_{t-1}^2 + beta sigma2_{t-1}` (row 8); for `"egarch"` it is `ln sigma2_t = omega + beta ln sigma2_{t-1} + theta z_{t-1} + gamma (|z_{t-1}| - E|z_{t-1}|)` (row 9); `nu > 2` for Student-t
  innovations (unit variance).

The three conditional-variance recursions that `kind` selects are the GARCH(1,1), the GJR extension and the exponential model of the technical report (`11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Volatility models and extreme value theory").

```math
\begin{aligned}
\sigma_t^2&=\omega+\alpha_1\varepsilon_{t-1}^2+\beta_1\sigma_{t-1}^2,
\\ \sigma_t^2&=\omega+\left(\alpha_1+\gamma\,\mathbf{1}\lbrace\varepsilon_{t-1}\lt 0\rbrace\right)\varepsilon_{t-1}^2+\beta_1\sigma_{t-1}^2,
\\ \ln\sigma_t^2&=\omega+\beta\ln\sigma_{t-1}^2+\theta z_{t-1}+\gamma\left(|z_{t-1}|-\mathbb{E}|z_{t-1}|\right).
\end{aligned}
```

Here $`\varepsilon_t=r_t-\mu`$ is the shock of day $`t`$ and $`z_t=\varepsilon_t/\sigma_t`$ the standardised shock; the first line is `kind = "garch"`, the second `"gjr"` and the third `"egarch"`. Mapping to the fields of `GarchFit`: $`\omega`$ is `params["omega"]`, $`\alpha_1`$ is `params["alpha[1]"]`, $`\beta_1`$ and $`\beta`$ are `params["beta[1]"]`, $`\mu`$ is `params["mu"]` and the Student-$`t`$ degrees of freedom $`\nu`$ is `params["nu"]`; in the GJR line $`\gamma`$ is `params["gamma[1]"]`. For the exponential model the keys follow the `arch` package: the magnitude coefficient $`\gamma`$ of the third line is `params["alpha[1]"]` and the sign coefficient $`\theta`$ is `params["gamma[1]"]` (the module docstring of `riskvalidation/market/garch.py`; the keys of the exponential model are not listed on this page). The second and third lines are the recursions of rows 8 and 9 that the invariant above writes in code spans; the first is the recursion whose domain (`omega > 0`, `alpha >= 0`, `beta >= 0`, `alpha + beta < 1`) the invariant states. In the third line the engine takes $`\mathbb{E}|z_{t-1}|`$ as the constant $`\sqrt{2/\pi}`$, its value under the normal law, for every innovation of the fit (the convention of the `arch` package that runs the recursion), where the report writes the expectation: a filter that takes the expectation under a Student-$`t`$ innovation is another filter, with other volatilities.

### `riskvalidation.market.garch.fit_garch`

```python
def fit_garch(returns: np.ndarray, kind: str = "garch", innovation: str = "student-t", mean: str = "constant") -> GarchFit: ...
```

- Units: `returns` (N,) decimals before the forecast day, `N >= 250` (`ValueError` otherwise); `mean` in `{"zero", "constant"}`.
- Invariants: quasi-maximum-likelihood through `arch.arch_model`; deterministic (a fixed optimiser start and tolerance); a failed optimisation returns `converged = False`, never a made-up parameter;
  the fit never reads beyond the last element of `returns` (leakage).

### `riskvalidation.market.garch.garch_var_es_forecast`

```python
def garch_var_es_forecast(fit: GarchFit, returns: np.ndarray, alpha: float) -> tuple[float, float]: ...
```

- Units: `returns` the same series the fit used (the filter is run through it to the last day); the result `(var, es)` for the next day, in the return convention.
- Invariants: `var = mu + sigma_{t+1} q_alpha` and `es = mu + sigma_{t+1} * (1/alpha) integral_0^alpha q_u du` with `q` the quantile function of the unit-variance innovation (A.0); `es <= var`; for
  `innovation = "normal"` the result equals `delta_normal_var_es(mu, sigma_{t+1}, alpha)`.
- Golden: `innovation = "normal"`, `mu = 0`, `sigma_{t+1} = 0.01`, `alpha = 0.01` gives `(-0.023263, -0.026652)` (the A.2 row 4 formula).

The forecast of the pair scales the quantile and the tail integral of the unit-variance innovation by the one-step volatility, and for the Student-$`t`$ innovation the tail integral has a closed form (technical report, `11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Volatility models and extreme value theory").

```math
\widehat v=\mu+\sigma_{t+1}\,q_\alpha,\qquad\widehat e=\mu+\sigma_{t+1}\,\frac1\alpha\int_0^\alpha q_u\,\mathrm{d}u,
```

```math
\frac1\alpha\int_0^\alpha q_u\,\mathrm{d}u=-\frac{f_\nu(t_\alpha)}{\alpha}\,\frac{\nu+t_\alpha^{2}}{\nu-1}\sqrt{\frac{\nu-2}{\nu}},\qquad t_\alpha=t_\nu^{-1}(\alpha).
```

Here $`q`$ is the quantile function of the unit-variance innovation (for the Student-$`t`$ innovation $`q_\alpha=t_\nu^{-1}(\alpha)\sqrt{(\nu-2)/\nu}`$), $`f_\nu`$ is the Student-$`t`$ density with $`\nu`$ degrees of freedom and $`t_\nu^{-1}`$ its quantile function. Mapping to the signature: $`\mu`$ is the filter's one-step mean: `fit.params["mu"]` when the fit has a constant mean, 0 when `mean = "zero"`, $`\sigma_{t+1}`$ is the one-step volatility read off the filter run through `returns`, $`\alpha`$ is `alpha`, $`\nu`$ is `fit.params["nu"]`, $`\widehat v`$ is `var` and $`\widehat e`$ is `es` of the result. The first equation is the invariant `var = mu + sigma_{t+1} q_alpha`, `es = mu + sigma_{t+1} * (1/alpha) integral_0^alpha q_u du`; for `innovation = "normal"` the integral reduces to the normal tail integral of `delta_normal_var_es`, which is the stated invariant.

### `riskvalidation.market.garch.garch_filter`

```python
@dataclass(frozen=True)
class GarchFilter:
    mu: np.ndarray             # (N,) conditional mean of each day
    sigma: np.ndarray          # (N,) conditional volatility of each day, decimals
    std_residuals: np.ndarray  # (N,) z_t = (r_t - mu_t) / sigma_t
    mu_next: float             # the one-step mean forecast
    sigma_next: float          # the one-step volatility forecast

def garch_filter(fit: GarchFit, returns: np.ndarray) -> GarchFilter: ...
```

- Units: `returns` (N,) decimals, the series the fit used; every output is in decimals (the engine rescales to percent for `arch` and back). The mean is `"constant"` when `fit.params` holds `"mu"` and `"zero"` otherwise.
- Invariants: the fitted parameters are fixed (`arch` `fix`), nothing is re-estimated: the filter is run through `returns` and the next day is forecast one step ahead; `mu`, `sigma` and `std_residuals` have the length of `returns`; `std_residuals = (returns - mu) / sigma` exactly; `sigma_next` is the square root of the one-step variance forecast; a non-finite `returns` raises `ValueError`. It reads nothing beyond `returns[-1]`. The engine functions that run it are `garch_var_es_forecast` and `conditional_evt_forecast` (`market/evt.py`); the filtered historical simulation runs no filter: its caller passes it the `std_residuals`, `mu_next` and `sigma_next` of this one. Source: `market/garch.py :: garch_filter`, `market/garch.py :: GarchFilter`.
- Golden (recomputed by calling the engine): `returns = 0.01 * numpy.random.default_rng(7).standard_normal(600)`, `fit = fit_garch(returns)` (`converged`, `mu = -0.0013493142`): `mu_next = -0.0013493142` (the constant mean), `sigma_next = 0.0092800340` (riskvalidation 1.5.1 with `arch` 8.0.0; the fit is a numerical optimisation, so the digits printed are the ones a second run on the same machine repeats, and another `arch` release may move the last ones), and `std_residuals` equals `(returns - mu) / sigma` to machine precision (`numpy.allclose` true).

The filter runs the conditional-variance recursion that `fit.kind` selects through `returns` with the fitted parameters held fixed, standardises each shock and reads the one-step variance off (technical report, `11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Volatility models and extreme value theory").

```math
\begin{aligned}
\sigma_t^2&=\omega+\alpha_1\varepsilon_{t-1}^2+\beta_1\sigma_{t-1}^2,
\\ \sigma_t^2&=\omega+\left(\alpha_1+\gamma\,\mathbf{1}\lbrace\varepsilon_{t-1}\lt 0\rbrace\right)\varepsilon_{t-1}^2+\beta_1\sigma_{t-1}^2,
\\ \ln\sigma_t^2&=\omega+\beta\ln\sigma_{t-1}^2+\theta z_{t-1}+\gamma\left(|z_{t-1}|-\mathbb{E}|z_{t-1}|\right),
\end{aligned}
```

```math
\varepsilon_t=r_t-\mu,\qquad z_t=\frac{\varepsilon_t}{\sigma_t}.
```

Here the first line is `fit.kind = "garch"`, the second `"gjr"` and the third `"egarch"`, $`\varepsilon_t`$ is the shock of day $`t`$ and $`z_t`$ the standardised shock; the variance $`\sigma_{t+1}^2`$ of the day after the last return is the one-step forecast of the same recursion. Mapping to the signature and the record: the coefficients $`\omega,\alpha_1,\beta_1,\gamma,\theta`$ are entries of `fit.params`, keyed as in the `GarchFit` section (with the exchange of `alpha[1]` and `gamma[1]` for the exponential model) and held fixed, nothing is re-estimated; $`r_t`$ is `returns[t]`; $`\mu`$ is `fit.params["mu"]` for a constant mean and 0 otherwise, and every entry of `mu` holds it; $`\sigma_t`$ is `sigma[t]`; $`z_t`$ is `std_residuals[t]`, so the second equation is the invariant `std_residuals = (returns - mu) / sigma` that the golden checks to machine precision; $`\mu`$ and $`\sigma_{t+1}`$ for the next day are `mu_next` and `sigma_next` (the square root of the variance forecast). In the third line the engine takes $`\mathbb{E}|z_{t-1}|`$ as the constant $`\sqrt{2/\pi}`$, its value under the normal law, for every innovation of the fit (the convention of the `arch` package that runs the recursion), where the report writes the expectation: a filter that takes the expectation under a Student-$`t`$ innovation is another filter, with other volatilities. The report does not state the starting variance of the recursion: the engine leaves it to `arch`, which also bounds each variance of the recursion, so the filter is the recursion above while those bounds do not bind (they bind on no regular fit).

### `riskvalidation.market.garch.innovation_var_es`

```python
def innovation_var_es(fit: GarchFit, alpha: float) -> tuple[float, float]: ...
```

- Units: `alpha` the tail level in (0, 0.5) (`ValueError("alpha must lie in (0, 0.5), got ...")` otherwise); the result `(q_alpha, (1 / alpha) integral_0^alpha q_u du)` of the **unit-variance** innovation of `fit.innovation`, in standard-deviation units (negative numbers for a lower tail): the factors that `garch_var_es_forecast` scales by `sigma_{t+1}` and shifts by `mu`.
- Invariants: `"normal"` returns `delta_normal_var_es(0, 1, alpha)`; `"student-t"` the closed form of `garch_var_es_forecast` with `nu = fit.params["nu"]`; any other innovation (`"skew-t"`) integrates the quantile function of the `arch` skew Student distribution with `nu` and `lambda` from `fit.params` over 400 nodes (`var_es_from_distribution`), so a skew-t with `lambda = 0` equals the Student-t to about 1e-12; `es <= var`. Source: `market/garch.py :: innovation_var_es`.
- Golden (recomputed by calling the engine): `alpha = 0.01`; normal: `(-2.3263479, -2.6652142)`; Student-t with `nu = 5`: `(-2.6064636, -3.4488368)`, which equals the closed form `t_a sqrt((nu - 2) / nu)` and `-f_nu(t_a) / alpha * (nu + t_a^2) / (nu - 1) * sqrt((nu - 2) / nu)` with `t_a = t_nu^{-1}(alpha)` computed independently with `scipy.stats.t` to 1e-12; skew-t with `nu = 5`, `lambda = 0`: `(-2.6064636, -3.4488368)` (the ES differs from the Student-t at the 1e-13 level).

The two numbers returned are the quantile of the unit-variance innovation and its tail mean, which `garch_var_es_forecast` scales by the one-step volatility; for the Student-$`t`$ innovation the tail integral has a closed form (technical report, `11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Volatility models and extreme value theory").

```math
q_\alpha=t_\nu^{-1}(\alpha)\sqrt{\frac{\nu-2}{\nu}},\qquad\frac1\alpha\int_0^\alpha q_u\,\mathrm{d}u=-\frac{f_\nu(t_\alpha)}{\alpha}\,\frac{\nu+t_\alpha^{2}}{\nu-1}\sqrt{\frac{\nu-2}{\nu}},\qquad t_\alpha=t_\nu^{-1}(\alpha).
```

Here $`q`$ is the quantile function of the unit-variance innovation, $`f_\nu`$ the Student-$`t`$ density with $`\nu`$ degrees of freedom and $`t_\nu^{-1}`$ its quantile function. Mapping to the signature: $`\alpha`$ is `alpha`, $`\nu`$ is `fit.params["nu"]`, and the first and second elements of the result are $`q_\alpha`$ and the tail integral $`\frac1\alpha\int_0^\alpha q_u\,\mathrm{d}u`$. The report states the closed form for the Student-$`t`$ innovation only, so the equation is the `"student-t"` branch; the `"normal"` branch is `delta_normal_var_es(0, 1, alpha)` and the `"skew-t"` branch is the numerical integral of the invariant above, neither written in the report. The golden for the Student-$`t`$ innovation with `nu = 5` is this equation at the stated inputs (the golden line computes both expressions independently with `scipy.stats.t`).

## Module `riskvalidation/market/evt.py`

Rung 7: conditional EVT of McNeil and Frey (2000) (dossier 05 A.2 row 10). The formulas of row 10 are in the loss convention for the standardised residuals of
the filter, `z_loss = -z`, with `q` near 1; the functions of this module take and return the loss convention where they say so and convert at the boundary.

### `riskvalidation.market.evt.GpdFit`

```python
@dataclass(frozen=True)
class GpdFit:
    threshold: float     # u, the loss-residual threshold
    xi: float            # shape
    beta: float          # scale, > 0
    n: int               # residuals used
    n_exceed: int        # N_u, residuals above the threshold
    converged: bool
```

- Units: `threshold`, `beta` in standardised-residual units, `xi` dimensionless, counts.
- Invariants: `n_exceed <= n`; `beta > 0` when `converged`; a fit with `xi >= 1` is a valid fit whose ES is undefined (see `evt_var_es`).

### `riskvalidation.market.evt.fit_gpd`

```python
def fit_gpd(z_loss: np.ndarray, threshold_fraction: float) -> GpdFit: ...
```

- Units: `z_loss` (N,) standardised loss residuals; `threshold_fraction` in (0, 0.5), the share of residuals above the threshold (the original paper uses about the top 10 percent: UNVERIFIED in dossier 05 A.2 row 10).
- Invariants: `u` is the empirical `(1 - threshold_fraction)` quantile of `z_loss`; `N_u` counts the residuals strictly above `u`; the excesses `z - u` are fitted by maximum likelihood with
  `scipy.stats.genpareto` (location fixed at 0); `ValueError` if `N_u < 10`.

### `riskvalidation.market.evt.evt_var_es`

```python
def evt_var_es(fit: GpdFit, q: float) -> tuple[float, float | None]: ...
```

- Units: `q` the confidence level near 1 (`q = 1 - alpha`); the result `(z_q, es_q)` in standardised loss units; `es_q` is `None` when `xi >= 1`.
- Invariants: `z_q = u + (beta/xi) * ((n/N_u (1-q))^(-xi) - 1)` and `es_q = z_q/(1-xi) + (beta - xi u)/(1-xi)` for `xi < 1` (A.2 row 10); `es_q >= z_q` for `xi in [0, 1)`;
  `xi >= 1` gives `es_q = None` and the caller records the day in `es_undefined_days`, never a number.
- Golden: (formula of A.2 row 10) `u = 1`, `beta = 1`, `xi = 0.5`, `n = 1000`, `N_u = 100`, `q = 0.99` gives `z_q = 5.324555` and `es_q = 11.649111`.

The conditional extreme-value quantile and expected shortfall of the standardised loss residuals follow from the generalised Pareto tail above a threshold (technical report, `11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "Volatility models and extreme value theory").

```math
\widehat z_q=u+\frac{\widehat\beta}{\widehat\xi}\left[\left(\frac n{N_u}(1-q)\right)^{-\widehat\xi}-1\right],\qquad
\widehat{\operatorname{ES}}_q=\frac{\widehat z_q}{1-\widehat\xi}+\frac{\widehat\beta-\widehat\xi u}{1-\widehat\xi}\quad(\widehat\xi\lt 1).
```

Here $`n`$ is the number of residuals, $`N_u`$ the number above the threshold $`u`$, and $`\widehat\beta`$ and $`\widehat\xi`$ the fitted scale and shape. Mapping to the signature: $`u`$ is `fit.threshold`, $`\widehat\beta`$ is `fit.beta`, $`\widehat\xi`$ is `fit.xi`, $`n`$ is `fit.n`, $`N_u`$ is `fit.n_exceed`, $`q`$ is `q`, $`\widehat z_q`$ is `z_q` (the first element of the result) and $`\widehat{\operatorname{ES}}_q`$ is `es_q` (the second). When $`\widehat\xi\ge1`$ the tail mean is infinite and `es_q` is `None`. The equation is the invariant `z_q = u + (beta/xi) * ((n/N_u (1-q))^(-xi) - 1)`, `es_q = z_q/(1-xi) + (beta - xi u)/(1-xi)` of the function.

### `riskvalidation.market.evt.conditional_evt_forecast`

```python
@dataclass(frozen=True)
class EvtForecast:
    var: float                 # return convention
    es: float | None           # None when xi >= 1
    xi: float
    n_exceed: int

def conditional_evt_forecast(returns: np.ndarray, alpha: float, threshold_fraction: float, kind: str = "garch") -> EvtForecast: ...
```

- Units: `returns` (N,) decimals before the forecast day; the result in the return convention.
- Invariants: a constant-mean GARCH(1,1) filter (no AR term: the mean is a constant, the daily returns of the cases carry negligible autocorrelation, and the GPD sees the standardised residuals; McNeil and Frey's own use of an AR(1) term is UNVERIFIED) is fitted by normal QML, the standardised residuals are tail-fitted by `fit_gpd`, and `VaR_{t+1} = mu_{t+1} + sigma_{t+1} z_q` in the loss convention (A.2 row 10),
  returned in the return convention; deterministic; `es = None` exactly when `xi >= 1`; the forecast never reads a return dated on or after the forecast day.

### `riskvalidation.market.evt.threshold_stability`

```python
def threshold_stability(z_loss: np.ndarray, fractions: np.ndarray) -> list[tuple[float, float, int]]: ...
```

- Units: `fractions` in (0, 0.5); the result one `(fraction, xi, n_exceed)` per fraction, ascending in `fraction`.
- Invariants: each `xi` is `fit_gpd(z_loss, fraction).xi`; `n_exceed` is nondecreasing in `fraction`; the threshold choice is the main model risk of the method (A.2 row 10), so the
  C11 models document keeps this table per window.

## Module `riskvalidation/market/caviar.py`

Rung 8: CAViaR (Engle and Manganelli 2004) and the ALD extension for ES (Taylor 2019) (dossier 05 A.2 row 11).

### `riskvalidation.market.caviar.CaviarFit`

```python
@dataclass(frozen=True)
class CaviarFit:
    spec: str                    # "sav" or "as"
    alpha: float
    params: np.ndarray           # (3,) for "sav", (4,) for "as"
    tick_loss: float             # the minimised sum of tick losses
    n_starts: int
    converged: bool
```

- Units: parameters in return units; `tick_loss` the sum over the estimation sample.
- Invariants: `sav`: `f_t = b1 + b2 f_{t-1} + b3 |y_{t-1}|`; `as`: `f_t = b1 + b2 f_{t-1} + b3 (y_{t-1})^+ + b4 (y_{t-1})^-` (A.2 row 11); `(y)^- = -min(y, 0)`, Engle and Manganelli's convention, which the engine implements (`caviar._regressors`) and the technical report states; the dossier does not define it.
  `n_starts >= 2` (the objective is non-convex: multiple starts are needed, A.2 rung 8).

The two CAViaR specifications `sav` and `as` model the value at risk $`f_t`$ directly as an autoregression on its own past and on the last return (technical report, `11-market.tex`, subsection "CAViaR and the score-driven models").

```math
\begin{aligned}
f_t&=b_1+b_2f_{t-1}+b_3|y_{t-1}|,
\\ f_t&=b_1+b_2f_{t-1}+b_3\,(y_{t-1})^{+}+b_4\,(y_{t-1})^{-},
\end{aligned}
```

with $`(y)^+=\max(y,0)`$ and $`(y)^-=-\min(y,0)`$ (the report states the convention that the invariant above marks UNVERIFIED in the dossier). Mapping to the fields: the first line is `spec = "sav"` and the second `spec = "as"`, the coefficients $`b_1,\dots,b_3`$ (and $`b_4`$ for `as`) are the entries of `params` (a vector of 3 or of 4 entries, numbered as the coefficients), $`f_t`$ is the VaR path in the return convention and $`y_t`$ is the return series passed to the fit.

### `riskvalidation.market.caviar.fit_caviar`

```python
def fit_caviar(y: np.ndarray, alpha: float, spec: str = "sav", n_starts: int = 20, seed: int = 0) -> CaviarFit: ...
```

- Units: `y` (N,) returns before the forecast day, `N >= 500`; `spec` in `{"sav", "as"}`.
- Invariants: the parameters minimise the tick loss `sum_t (alpha - 1{y_t < f_t})(y_t - f_t)` (A.2 row 11) over `n_starts` random starts; the reported `tick_loss` is the best found and does not
  exceed the tick loss of the constant empirical-quantile benchmark; same inputs and seed give the same fit.

The coefficients minimise the tick loss, whose expected value is minimised by the true quantile (technical report, `11-market.tex`, subsection "CAViaR and the score-driven models").

```math
\sum_t\left(\alpha-\mathbf{1}\lbrace y_t\lt f_t\rbrace\right)(y_t-f_t).
```

Here $`f_t`$ is the specification of `spec` evaluated at the coefficients and $`y_t`$ the return of day $`t`$. Mapping to the signature: $`\alpha`$ is `alpha`, $`y_t`$ is `y`, the sum runs over the estimation sample and its minimum is the field `tick_loss` of the result; the minimisation uses `n_starts` starts, the first of them the constant empirical-quantile benchmark, which is why the reported loss never exceeds that of a constant. The summand is the function `scoring.tick_loss`.

### `riskvalidation.market.caviar.caviar_var_forecast`

```python
def caviar_var_forecast(fit: CaviarFit, y: np.ndarray) -> float: ...
```

- Units: `y` the estimation series; the result the next-day VaR in the return convention.
- Invariants: the recursion is run through `y` from the fit's initial value to the last day; the result is the `f_{T+1}` of the specification; it never reads beyond `y[-1]`; the model forecasts VaR only (A.2 row 11).

### `riskvalidation.market.caviar.caviar_es_forecast`

```python
def caviar_es_forecast(fit: CaviarFit, y: np.ndarray) -> float: ...
```

- Units: as `caviar_var_forecast`; the result the next-day ES in the return convention.
- Invariants: `es <= caviar_var_forecast(fit, y)`. The ES-CAViaR of Taylor (2019, JBES 37(1):121-133), in the autoregressive form restated in arXiv 2603.02357 section 3.2: `ES_t = VaR_t - x_t`, with
  `x_t = g0 + g1 (VaR_{t-1} - r_{t-1}) + g2 x_{t-1}` if `r_{t-1} <= VaR_{t-1}` and `x_t = x_{t-1}` otherwise, and `x_1` the sample gap `VaR - ES` of the estimation series. The parameters are estimated by maximising the asymmetric Laplace
  pseudo-likelihood `f(r) = ((alpha - 1) / ES_t) exp((r - VaR_t)(alpha - 1{r <= VaR_t}) / (alpha ES_t))`; the restatement states no sign constraints, and the contract keeps `g0, g1 >= 0` and `0 <= g2 < 1` so that `x_t >= 0` and `es <= var`.
  Decision D-10: Taylor's own estimator is joint (VaR and ES parameters together); the engine at the reviewed head (task/u8-market 76f557e) estimates in two steps, the VaR path fixed from the tick-loss fit of `fit_caviar` and only
  `(g0, g1, g2)` maximised. A document produced by the two-step estimator says so (`window_fits` of the rung names the estimator); a joint estimator, started from the tick-loss fit, replaces D-10 by an amendment of this clause.
  The equations are confirmed against the restatement only (the primary text was not retrieved: UNVERIFIED).
- Golden: none (a fit has no closed form); the test is the invariant above, with the recursion re-run by explicit loops.

The expected-shortfall extension of Taylor writes the expected shortfall as the value at risk minus a nonnegative gap that is updated only after an exceedance, and estimates it by maximising an asymmetric Laplace likelihood (technical report, `11-market.tex`, subsection "CAViaR and the score-driven models").

```math
x_t=\begin{cases}\gamma_0+\gamma_1\left(\mathrm{VaR}_{t-1}-r_{t-1}\right)+\gamma_2\,x_{t-1}&r_{t-1}\le\mathrm{VaR}_{t-1},\\x_{t-1}&\text{otherwise},\end{cases}
```

```math
f(r)=\frac{\alpha-1}{\operatorname{ES}_t}\exp\!\left(\frac{(r-\mathrm{VaR}_t)\left(\alpha-\mathbf{1}\lbrace r\le\mathrm{VaR}_t\rbrace\right)}{\alpha\,\operatorname{ES}_t}\right),\qquad \operatorname{ES}_t=\mathrm{VaR}_t-x_t.
```

Here $`x_t`$ is the gap between the value at risk and the expected shortfall and $`f`$ the asymmetric Laplace density that is maximised. Mapping to the signature and the invariant above: $`\gamma_0,\gamma_1,\gamma_2`$ are `g0`, `g1`, `g2`, $`\mathrm{VaR}_t`$ is the VaR path of the `CaviarFit` passed in, $`r_t`$ is the series `y`, $`\alpha`$ is `fit.alpha`, and the result is $`\operatorname{ES}_{T+1}=\mathrm{VaR}_{T+1}-x_{T+1}`$ in the return convention. The report states that the estimation is two-step, the value-at-risk path of the tick-loss fit fixed and the likelihood maximised over $`(\gamma_0,\gamma_1,\gamma_2)`$ with $`\gamma_0,\gamma_1\ge0`$ and $`0\le\gamma_2\lt 1`$, which is decision D-10 of the invariant.

### `riskvalidation.market.caviar.caviar_es_fit`

```python
@dataclass(frozen=True)
class CaviarEsFit:
    var: float                 # next-day VaR of the tick-loss fit (return convention)
    es: float                  # next-day ES (return convention), at most var
    gamma: np.ndarray          # (g0, g1, g2) of the x recursion
    log_likelihood: float      # the asymmetric Laplace log-likelihood at the estimate
    estimator: str             # "two-step"

def caviar_es_fit(fit: CaviarFit, y: np.ndarray) -> CaviarEsFit: ...
```

- Units: `fit` the VaR fit of `fit_caviar` (so `fit.alpha` is the tail level), `y` the estimation series in decimals; `var` and `es` the next-day forecasts in the return convention.
- Invariants: the autoregressive ES-CAViaR of Taylor (2019, JBES 37(1):121-133), estimated in two steps (engine decision D-10), `ES_t = VaR_t - x_t` with `x_t = g0 + g1 (VaR_{t-1} - r_{t-1}) + g2 x_{t-1}` after a hit (`r_{t-1} <= VaR_{t-1}`) and `x_t = x_{t-1}` otherwise: step one is `fit_caviar` (the VaR path), step two fixes that path and estimates `g0, g1 >= 0` and `0 <= g2 < 1` (so `x_t >= 0` and `es <= var`) by maximising the asymmetric Laplace likelihood from three starts with Nelder-Mead; `x_1` is the sample gap `VaR - ES` of `y`. Taylor maximises the likelihood jointly over both parameter sets; the two-step estimator is the declared deviation, kept so that `es` is consistent with `caviar_var_forecast`, and `estimator == "two-step"` says so. `var` equals `caviar_var_forecast(fit, y)`. Deterministic; reads nothing beyond `y[-1]`. Source: `market/caviar.py :: caviar_es_fit`, `market/caviar.py :: CaviarEsFit`.
- Golden (recomputed by calling the engine): `y = 0.01 * numpy.random.default_rng(7).standard_normal(600)`, `fit = fit_caviar(y, 0.05)`: `var = -0.0160216423`, `es = -0.0185685232` (so `es < var`), `gamma = (8.73e-04, 2.6e-67, 0.657)`, `log_likelihood = 1751.716`, `estimator = "two-step"`, and `var == caviar_var_forecast(fit, y)`.

The expected shortfall is the value at risk minus a nonnegative gap that is updated only after an exceedance, and its parameters are estimated by maximising an asymmetric Laplace likelihood with the value-at-risk path of `fit` fixed (technical report, `11-market.tex`, subsection "CAViaR and the score-driven models").

```math
x_t=\begin{cases}\gamma_0+\gamma_1\left(\mathrm{VaR}_{t-1}-r_{t-1}\right)+\gamma_2\,x_{t-1}&r_{t-1}\le\mathrm{VaR}_{t-1},\\x_{t-1}&\text{otherwise},\end{cases}
```

```math
f(r)=\frac{\alpha-1}{\operatorname{ES}_t}\exp\!\left(\frac{(r-\mathrm{VaR}_t)\left(\alpha-\mathbf{1}\lbrace r\le\mathrm{VaR}_t\rbrace\right)}{\alpha\,\operatorname{ES}_t}\right),\qquad \operatorname{ES}_t=\mathrm{VaR}_t-x_t.
```

Here $`x_t`$ is the gap between the value at risk and the expected shortfall and $`f`$ the asymmetric Laplace density that is maximised. Mapping to the signature and the record: $`\mathrm{VaR}_t`$ is the path of the tick-loss fit `fit` (step one), $`r_t`$ is `y[t]`, $`\alpha`$ is `fit.alpha`, $`(\gamma_0,\gamma_1,\gamma_2)`$ is the field `gamma` of the result, constrained to $`\gamma_0,\gamma_1\ge0`$ and $`0\le\gamma_2\lt 1`$ (the engine parametrises the first two as positive and the third inside $`(0,1)`$, so it reaches the report's bounds only in the limit) so that $`x_t\ge0`$ and $`\operatorname{ES}_t\le\mathrm{VaR}_t`$ (the two-step estimator, which the report states as a declared deviation and the field `estimator = "two-step"` records), $`\mathrm{VaR}_{T+1}`$ is `var`, $`\operatorname{ES}_{T+1}=\mathrm{VaR}_{T+1}-x_{T+1}`$ is `es`, and the sum over the estimation sample of $`\ln f(r_t)`$ at the estimate is `log_likelihood`. The report does not state the starting gap $`x_1`$; the Invariants line gives the engine's, the sample gap `VaR - ES` of `y`.

### `riskvalidation.market.caviar.dynamic_quantile_statistic`

```python
def dynamic_quantile_statistic(hits: np.ndarray, var: np.ndarray, alpha: float, lags: int = 4) -> tuple[float, float]: ...
```

- Units: `hits` (T,) the exceedance indicators `1{y_t < VaR_t}`; `var` (T,) the VaR forecasts; the result `(statistic, p_value)` of the dynamic quantile (DQ) test of Engle and Manganelli (2004), asymptotically chi-square.
- Invariants: `p_value` in [0, 1]; the statistic is the Wald-type quadratic form of the regression of `hits - alpha` on a constant, `lags` lagged hits and the contemporaneous VaR, `Hit' X (X'X)^+ X' Hit / (alpha (1 - alpha))`, with chi-square degrees of freedom equal to the
  rank of `X` (`lags + 2` in general; confirmed on secondary sources only, the primary text of Engle and Manganelli is UNVERIFIED). The asymptotic p-value is oversized at the production configurations (about 0.099 at alpha 0.01 and
  T = 250, 0.082 at alpha 0.025 and T = 250, 0.143 at alpha 0.01 and T = 750, on correct i.i.d. hits at the 5 percent level), so the row of the test (`validation.market.dynamic_quantile_test`) does not use it for its light.

The dynamic quantile statistic is the quadratic form of the regression of the hits on a constant, their lags and the value at risk (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "Coverage, independence and duration").

```math
DQ=\frac{\mathrm{Hit}'X\,(X'X)^{+}X'\,\mathrm{Hit}}{\alpha(1-\alpha)}.
```

Here $`\mathrm{Hit}_t=\mathcal{I}_t-\alpha`$ with $`\mathcal{I}_t`$ the exceedance indicator, $`X_t=(1,\mathrm{Hit}_{t-1},\dots,\mathrm{Hit}_{t-4},\mathrm{VaR}_t)`$ the row of regressors of day $`t`$ and $`(X'X)^{+}`$ the pseudo-inverse; the statistic is asymptotically chi-square with the rank of $`X`$ as degrees of freedom. Mapping to the signature: $`\mathcal{I}_t`$ is `hits[t]`, $`\mathrm{VaR}_t`$ is `var[t]`, $`\alpha`$ is `alpha`, the number of lagged hits (four in the report) is `lags`, and $`DQ`$ is the first element `statistic` of the result. The form agrees with the invariant `Hit' X (X'X)^+ X' Hit / (alpha (1 - alpha))`, where `Hit` is `hits - alpha`.

## Module `riskvalidation/market/gas_fz.py`

Rung 9: the dynamic semiparametric models of Patton, Ziegel and Chen (2019), estimated by minimising the average FZ0 loss (dossier 05 A.1 and A.2 row 12).

### `riskvalidation.market.gas_fz.GasFzFit`

```python
@dataclass(frozen=True)
class GasFzFit:
    spec: str                    # "one-factor", "two-factor" or "hybrid"
    alpha: float
    params: np.ndarray
    mean_fz0: float              # the minimised average FZ0 loss on the estimation sample
    n_starts: int
    converged: bool
```

- Units: parameters in the units of the recursion; `mean_fz0` the average FZ0 loss of A.1.
- Invariants: the objective is the average FZ0 loss (A.1, arXiv 1707.05108 eq. 6); every fitted path has `e_t <= v_t < 0`. The recursions are transcribed from Patton, Ziegel and Chen (2019, arXiv 1707.05108) in the engine module
  `riskvalidation/market/gas_fz.py`: one-factor eqs 17 to 20 (`params = [beta, gamma, a, b]`), two-factor eqs 9 to 16 (`params = [w_v, w_e, B_vv, B_ee, A_vv, A_ve, A_ev, A_ee]`), hybrid eq 27.

The one-factor recursion ties the pair to one dynamic factor $`\kappa_t`$ driven by the score of the FZ0 loss, and the hybrid recursion adds the logarithm of the absolute return (technical report, `11-market.tex`, subsection "CAViaR and the score-driven models").

```math
\begin{aligned}
&v_t=a\,e^{\kappa_t},\quad e_t=b\,e^{\kappa_t},\quad b\lt a\lt 0,\qquad
\kappa_{t+1}=\beta\kappa_t+\gamma\,\frac{-1}{e_t}\left(\frac1\alpha\mathbf{1}\lbrace y_t\le v_t\rbrace\,y_t-e_t\right),
\\ &\kappa_{t+1}=\beta\kappa_t+\gamma\,\frac{-1}{e_t}\left(\frac1\alpha\mathbf{1}\lbrace y_t\le v_t\rbrace\,y_t-e_t\right)+\delta\ln|y_t|.
\end{aligned}
```

The first line is `spec = "one-factor"` and the second, with the term $`\delta\ln|y_t|`$, is `spec = "hybrid"`; the intercept of both recursions is not identified under this loss and is fixed at zero. Mapping to the fields: $`\alpha`$ is `alpha`, $`y_t`$ is the estimation series, the coefficients are `params = [beta, gamma, a, b]` for the one-factor model and `[beta, gamma, delta, a, b]` for the hybrid, the order of the engine module `riskvalidation/market/gas_fz.py`, and $`v_t`$, $`e_t`$ are the VaR and ES path with $`e_t\le v_t\lt 0`$. The objective is `mean_fz0`, the average FZ0 loss of `scoring.fz0_loss`. The two-factor specification has no labelled equation in the report (it is described in prose), so none is given here.

### `riskvalidation.market.gas_fz.fit_gas_fz`

```python
def fit_gas_fz(y: np.ndarray, alpha: float, spec: str = "one-factor", n_starts: int = 20, seed: int = 0) -> GasFzFit: ...
```

- Units: `y` (N,) returns before the forecast day, `N >= 500`; `spec` in `{"one-factor", "two-factor"}`.
- Invariants: the best of `n_starts` starts; `mean_fz0` does not exceed the average FZ0 of the constant (unconditional empirical VaR and ES) benchmark on the same sample, since the benchmark is nested; the estimation is unstable for small `alpha`
  (A.2 rung 9), so `converged = False` is a result, not an error; same inputs and seed give the same fit.

### `riskvalidation.market.gas_fz.gas_fz_forecast`

```python
def gas_fz_forecast(fit: GasFzFit, y: np.ndarray) -> tuple[float, float]: ...
```

- Units: `y` the estimation series; the result `(var, es)` for the next day in the return convention.
- Invariants: `es <= var < 0`; the recursion is run through `y` and never reads beyond `y[-1]`.

### `riskvalidation.market.gas_fz.fit_hybrid_garch_fz`

```python
def fit_hybrid_garch_fz(y: np.ndarray, alpha: float, n_starts: int = 20, seed: int = 0) -> GasFzFit: ...
```

- Units: as `fit_gas_fz`; the fit has `spec = "hybrid"`.
- Invariants: the one-factor recursion of `GasFzFit` plus the term `delta ln|y_t|` drives the (VaR, ES) pair (the hybrid GAS/GARCH model of Patton, Ziegel and Chen 2019, eq. 27; A.1: "a hybrid GARCH-FZ"); no separate GARCH filter is fitted; `params = [beta, gamma, delta, a, b]`; the parameters minimise the average FZ0 loss; `es <= var < 0` on every day of the fitted path.

The recursion of a fit with `spec = "hybrid"` is the second line of the equation displayed under `GasFzFit`: the one-factor recursion plus $`\delta\ln|y_t|`$ (technical report, `11-market.tex`, subsection "CAViaR and the score-driven models"), with the coefficient $`\delta`$ an additional entry of `params`.
## Module `riskvalidation/market/conformal.py`

Adaptive conformal recalibration of VaR and ES forecasts. A model forecasts the one-day VaR and ES at a tail level; the wrapper keeps a working level `a_t`, asks the model for its forecast at that level and moves the level after each day with the adaptive conformal inference rule of Gibbs and Candes (2021), "Adaptive Conformal Inference Under Distribution Shift", NeurIPS 34 (arXiv 2106.00170): `a_{t+1} = a_t + gamma (alpha - err_t)` with `err_t = 1{y_t < VaR_t(a_t)}`, so a hit lowers the level by `gamma (1 - alpha)` and a quiet day raises it by `gamma alpha`. The guarantee of the paper concerns the long-run hit frequency and says nothing about the independence of the hits; the independence and conditional-coverage tests are therefore reported beside the unconditional one (`forecast_scores`). Differences from the paper that the engine states: the working level is clipped to `[level_min, level_max]` after every update (defaults `0.001` and `0.25`; decision D-1), the guarantee holds only while the level stays inside the band and `AciResult.n_clipped` counts the days it did not; the ES is the model's own tail mean at the working level and no conformal guarantee is claimed for it (decision D-2). Everything is in the return convention (negative decimals, `es <= var`), one-day horizon, deterministic. The model is any callable `forecaster(t, level) -> (var, es)` that uses only the information before day `t`; the wrapper cannot check that, so the contract is tested on the caller's side.

### `riskvalidation.market.conformal.AciResult`

```python
@dataclass(frozen=True)
class AciResult:
    alpha: float            # the target tail level
    gamma: float            # the ACI step
    start: int              # index of the first forecast day in the series
    level_min: float
    level_max: float
    levels: np.ndarray      # working level used on each day (decimal in (0, 0.5))
    var: np.ndarray         # wrapped VaR, return convention (negative decimal)
    es: np.ndarray          # wrapped ES, return convention, es <= var
    hits: np.ndarray        # bool: y_t < var_t
    clipped: np.ndarray     # bool: the update after this day was cut by the band
    n_clipped: int
```

- Units: the arrays have `T - start` entries, one per forecast day `start..T-1`; levels and forecasts are decimals.
- Invariants: frozen; `es <= var` on every day; `hits[k] = returns[start + k] < var[k]`; `n_clipped = clipped.sum()`. Constructed only by `aci_var_es`. Source: `market/conformal.py :: AciResult`.

### `riskvalidation.market.conformal.aci_var_es`

```python
def aci_var_es(returns: np.ndarray, forecaster: Forecaster, alpha: float, gamma: float = 0.005, start: int = 1,
               level_min: float = LEVEL_MIN, level_max: float = LEVEL_MAX) -> AciResult: ...
```

- Units: `returns` the realised one-day returns (decimals, finite); `forecaster(t, level)` returns `(var, es)` for day `t`; `alpha` the target level; `gamma >= 0` the step; `start >= 1` the first forecast day; `LEVEL_MIN = 0.001` and `LEVEL_MAX = 0.25`.
- Invariants: on day `t` the model is asked at the working level (the first is `alpha`), the day is a hit when `returns[t] < var`, and the next level is `aci_update(level, hit, alpha, gamma, level_min, level_max) = clip(level + gamma (alpha - 1{hit}), level_min, level_max)`. `gamma = 0` gives the unwrapped model at `alpha` (levels all equal `alpha`). `ValueError("gamma must be a finite non-negative number, got ...")` for a `gamma` that is not, `ValueError("need 0 < level_min < alpha < level_max <= 0.5, got ...")` unless that order holds, and a `ValueError` for `start` not an integer of at least 1, for `start >= len(returns)` (`"no forecast day: ..."`), for a non-finite return, for a non-finite forecast and for `es > var + 1e-12 max(1, |var|)` (an excess within that tolerance is repaired to `es == var`); the wrapper never fills a missing forecast. Source: `market/conformal.py :: aci_var_es`, `market/conformal.py :: aci_update`.
- Golden (recomputed by calling the engine): `aci_update(0.05, True, 0.05, 0.005) = 0.04525` and `aci_update(0.05, False, 0.05, 0.005) = 0.05025`; with `returns = 0.01 * numpy.random.default_rng(7).standard_normal(600)`, `forecaster = historical_forecaster(returns, 100)`, `alpha = 0.05`, `start = 100`: `gamma = 0.005` gives 500 forecast days, the first levels `0.05, 0.05025, 0.0505`, 25 hits and `n_clipped = 0`; `gamma = 0.0` gives `var` equal to the forecaster's own at 0.05 on every day.

The wrapper keeps a working level, asks the model for its forecast at that level and moves the level after each day by the coverage error it just made; for the unclipped recursion and any order of the data the long-run frequency of misses is bounded (technical report, `17-proposed.tex`, subsection "Adaptive conformal recalibration of the value at risk").

```math
a_{t+1}=\operatorname{clip}\Big(a_t+\gamma\,(\alpha-\mathrm{err}_t),\ a_{\min},a_{\max}\Big),\qquad \mathrm{err}_t=\mathbf{1}\lbrace y_t\lt\mathrm{VaR}_t(a_t)\rbrace,
```

```math
\Big|\tfrac1T\textstyle\sum_{t=1}^{T}\mathrm{err}_t-\alpha\Big|\le\frac{\max(a_1,1-a_1)+\gamma}{\gamma\,T}.
```

Here $`a_t`$ is the working level of day $`t`$, $`\mathrm{err}_t`$ the miss indicator and $`\mathrm{VaR}_t(a_t)`$ the value at risk the model gives at the working level; a miss lowers the level by $`\gamma(1-\alpha)`$ and a quiet day raises it by $`\gamma\alpha`$. The wrapped expected shortfall is the model's own tail mean at $`a_t`$ and no conformal guarantee is claimed for it, and the bound says nothing about the independence of the misses. Mapping to the signature and the record: $`\alpha`$ is `alpha`, $`\gamma`$ is `gamma`, $`a_{\min}`$ and $`a_{\max}`$ are `level_min` and `level_max`, $`a_1`$ is `alpha` (the first working level), $`y_t`$ is `returns[t]`, $`a_t`$ is `levels[k]` for the day $`t`$ equal to `start + k`, $`\mathrm{VaR}_t(a_t)`$ is `var[k]` (and the model's expected shortfall at $`a_t`$ is `es[k]`), $`\mathrm{err}_t`$ is `hits[k]`, the clip is the expression of `aci_update`, which `aci_var_es` writes inline, and the days it cuts are `clipped` and `n_clipped`, and $`T`$ is the number of forecast days, `len(returns) - start`. The bound holds for the unclipped recursion, that is while `n_clipped` is 0 (the report: the guarantee applies only while the level stays inside the band, which is why the clips are counted). The two goldens of `aci_update` are the first equation at the stated inputs: $`0.05+0.005\,(0.05-1)=0.04525`$ after a hit and $`0.05+0.005\,(0.05-0)=0.05025`$ after a quiet day.

### `riskvalidation.market.conformal.historical_forecaster`

```python
def historical_forecaster(returns: np.ndarray, window: int) -> Forecaster: ...
```

- Units: `returns` decimals, `window` a positive integer (days); the result is the callable `forecast(t, level) -> (var, es)` of the historical simulation: `historical_var_es(returns[t - window:t], level, window)`, never day `t` or later.
- Invariants: `ValueError("window must be a positive integer, got ...")` for a window below 1 or not an integer; the callable raises `ValueError` when `t < window` or `t > len(returns)` (`"day t needs window earlier returns and a series of N days"`). Source: `market/conformal.py :: historical_forecaster`.
- Golden (recomputed by calling the engine, the series of `aci_var_es`, `window = 100`): `forecast(100, 0.05) = (-0.0184173504, -0.0205749324)`, `forecast(599, 0.05) = (-0.0155767860, -0.0194477607)`; `forecast(99, 0.05)` and `forecast(601, 0.05)` raise `ValueError`.

### `riskvalidation.market.conformal.forecast_scores`

```python
@dataclass(frozen=True)
class ConformalScores:
    n: int
    n_hits: int
    hit_rate: float
    kupiec_p: float | None
    independence_p: float | None
    cc_p: float | None
    fz0_mean: float | None
    z2: float | None
    reasons: tuple[str, ...]

def forecast_scores(returns: np.ndarray, var: np.ndarray, es: np.ndarray, alpha: float) -> ConformalScores: ...
```

- Units: `returns`, `var` and `es` aligned decimals in the return convention, one per forecast day (`ValueError("returns, var and es must have the same length")` otherwise); `kupiec_p`, `independence_p` and `cc_p` the asymptotic p-values of `validation.market.kupiec_pof`, `christoffersen_independence` and `christoffersen_conditional_coverage` on the hits `returns < var`; `fz0_mean` the mean of `market.scoring.fz0_loss`; `z2 = 1 - sum(y_t 1{hit_t} / es_t) / (T alpha)` (Acerbi and Szekely 2014 Z2 in the return convention: zero in expectation under a correct ES, negative when the ES is understated).
- Invariants: a p-value the tests cannot evaluate (for example the independence test with no hit) is `None` and `reasons` says why; a non-finite ES gives `None` for `fz0_mean` and `z2` with a reason; `hit_rate = n_hits / n`. Source: `market/conformal.py :: forecast_scores`, `market/conformal.py :: ConformalScores`.
- Golden (recomputed by calling the engine, `returns[100:]` of the series above against the `gamma = 0.005` result at `alpha = 0.05`): `n = 500`, `n_hits = 25`, `hit_rate = 0.05`, `kupiec_p = 1.0`, `independence_p = 0.155616`, `cc_p = 0.364890`, `fz0_mean = -3.852440`, `z2 = -0.050771`, `reasons = ()`; the unwrapped forecaster at `0.05` (the `gamma = 0` run) gives `n_hits = 23`, `kupiec_p = 0.677587`, `z2 = 0.011715`.

The three p-values are the asymptotic tails of the likelihood-ratio statistics of the proportion-of-failures, independence and conditional-coverage tests on the hits, the mean loss is the average of the FZ0 loss, and `z2` is the second Acerbi and Szekely statistic (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", paragraphs "Coverage, independence and duration" and "Expected shortfall tests", and subsection "Value-at-risk and expected shortfall estimators", subsubsection "The joint scoring rule"; the statistic in the return convention is written in `17-proposed.tex`, subsection "Adaptive conformal recalibration of the value at risk").

```math
LR_{POF}=-2\ln\frac{(1-\alpha)^{T-x}\alpha^{x}}{(1-\widehat\pi)^{T-x}\widehat\pi^{x}}\;\overset{d}{\longrightarrow}\;\chi^2_1,\qquad\widehat\pi=\frac xT,
```

```math
LR_{ind}=-2\ln\frac{(1-\pi)^{n_{00}+n_{10}}\pi^{n_{01}+n_{11}}}{(1-\pi_{01})^{n_{00}}\pi_{01}^{n_{01}}(1-\pi_{11})^{n_{10}}\pi_{11}^{n_{11}}}\;\overset{d}{\longrightarrow}\;\chi^2_1,\qquad LR_{cc}=LR_{POF}+LR_{ind}\;\overset{d}{\longrightarrow}\;\chi^2_2,
```

```math
L_{FZ0}(Y,v,e;\alpha)=-\frac1{\alpha e}\,\mathbf{1}\lbrace Y\le v\rbrace\,(v-Y)+\frac ve+\ln(-e)-1,
```

```math
Z_2=1-\sum_{t=1}^{T}\frac{y_t\,\mathbf{1}\lbrace\text{hit}_t\rbrace}{\mathrm{ES}_t\,T\alpha}.
```

Here $`n_{ij}`$ is the number of transitions of the hit sequence from state $`i`$ to state $`j`$, $`\pi_{01}=n_{01}/(n_{00}+n_{01})`$, $`\pi_{11}=n_{11}/(n_{10}+n_{11})`$ and $`\pi=(n_{01}+n_{11})/\sum n_{ij}`$. Mapping to the signature and the record: $`T`$ is `n` (the length of `returns`), $`x`$ is `n_hits`, $`\alpha`$ is `alpha`, the hit of day $`t`$ is `returns[t] < var[t]` (the sequence of the three tests), $`\mathrm{hit}_t`$ in $`Z_2`$ is the same indicator, $`y_t`$ is `returns[t]`, $`\mathrm{ES}_t`$ is `es[t]`, $`(Y,v,e)`$ of the loss is `(returns[t], var[t], es[t])` and `fz0_mean` is the average of $`L_{FZ0}`$ over the days (the function `market.scoring.fz0_loss`), `kupiec_p` is $`\Pr[\chi^2_1\gt LR_{POF}]`$, `independence_p` is $`\Pr[\chi^2_1\gt LR_{ind}]`$, `cc_p` is $`\Pr[\chi^2_2\gt LR_{cc}]`$, and `z2` is $`Z_2`$. The report writes the second Acerbi and Szekely statistic in the loss convention, $`Z_2=\sum_t X_t\mathcal{I}_t/(T\alpha\,\mathrm{ES}_t)+1`$ with $`X_t=-\ell_t`$ the profit and loss and $`\mathrm{ES}_t\gt0`$ a loss number; with $`X_t=y_t`$ and $`\mathrm{ES}_t`$ negative as the return convention has it, the two forms are the same number. The golden `kupiec_p = 1.0` is $`LR_{POF}=0`$ at the stated inputs (25 hits in 500 days, so $`\widehat\pi=0.05=\alpha`$).

## Module `riskvalidation/market/scoring.py`

The FZ0 and tick losses and the comparison tests (dossier 05 A.1, B.6).

### `riskvalidation.market.scoring.fz0_loss`

```python
def fz0_loss(y: np.ndarray, v: np.ndarray, e: np.ndarray, alpha: float) -> np.ndarray: ...
```

- Units: `y` realised returns, `v` VaR forecasts and `e` ES forecasts in the return convention (decimals), same shape; the result the per-day FZ0 loss (dimensionless; it can be negative; only differences between models are meaningful).
- Invariants: `L = -(1/(alpha e)) 1{y <= v} (v - y) + v/e + log(-e) - 1` (A.1, arXiv 1707.05108 eq. 6); `ValueError` unless `v < 0`, `e < 0` and `e <= v` elementwise; it is the FZ loss of eq. 4 with `G1 = 0`,
  `G2(x) = -1/x` and `calG2(x) = -log(-x)` (the reduction of A.1, checked by the test); with `e = v` and `y > v` the value is `1 + log(-v) - 1 = log(-v)`.
- Golden: `(y, v, e, alpha) = (-0.03, -0.02, -0.025, 0.01)` gives `36.111121`; `(0.01, -0.02, -0.03, 0.025)` gives `-3.839891`; `(0.0, -0.02, -0.02, 0.01)` gives `-3.912023` (`log 0.02`). Reduction: the general FZ loss with `G1 = 0`,
  `G2 = -1/x`, `calG2 = -log(-x)` equals `fz0_loss` at every point (tolerance `1e-12`).

The FZ0 loss is the member of the Fissler-Ziegel class of strictly consistent losses for the pair with $`G_1=0`$, $`G_2(x)=-1/x`$ and $`\mathcal{G}_2(x)=-\ln(-x)`$ (technical report, `11-market.tex`, subsection "Value-at-risk and expected shortfall estimators", subsubsection "The joint scoring rule").

```math
L_{FZ}(Y,v,e;\alpha)=\left(\mathbf{1}\lbrace Y\le v\rbrace-\alpha\right)\left(G_1(v)-G_1(Y)\right)+G_2(e)\Big(e-v+\frac1\alpha\mathbf{1}\lbrace Y\le v\rbrace(v-Y)\Big)-\mathcal{G}_2(e),
```

```math
L_{FZ0}(Y,v,e;\alpha)=-\frac1{\alpha e}\,\mathbf{1}\lbrace Y\le v\rbrace\,(v-Y)+\frac ve+\ln(-e)-1.
```

Here $`G_1`$ is weakly increasing, $`G_2`$ strictly increasing and positive, and $`\mathcal{G}_2'=G_2`$; the choice above is the only one for which the differences of the loss between two forecasts are homogeneous of degree zero in the scale of the data, which gives the second equation. Mapping to the signature: $`Y`$ is `y`, $`v`$ is `v`, $`e`$ is `e`, $`\alpha`$ is `alpha`, and $`L_{FZ0}`$ is the element of the result for the same day. The second equation is the invariant `L = -(1/(alpha e)) 1{y <= v} (v - y) + v/e + log(-e) - 1`, and the first is the general loss that the invariant calls the FZ loss of eq. 4, against which the reduction golden is checked.

### `riskvalidation.market.scoring.tick_loss`

```python
def tick_loss(y: np.ndarray, v: np.ndarray, alpha: float) -> np.ndarray: ...
```

- Units: return convention, same shape; the result the per-day tick loss (decimals, nonnegative).
- Invariants: `(alpha - 1{y < v})(y - v)` (A.2 row 11); nonnegative; zero at `y = v`.
- Golden: `(y, v, alpha) = (-0.03, -0.02, 0.01)` gives `0.0099`; `(-0.01, -0.02, 0.01)` gives `0.0001`.

The per-day value is the summand of the tick-loss objective displayed under `fit_caviar` (technical report, `11-market.tex`, subsection "CAViaR and the score-driven models"): $`\left(\alpha-\mathbf{1}\lbrace y_t\lt f_t\rbrace\right)(y_t-f_t)`$ with $`y_t`$ the argument `y`, $`f_t`$ the argument `v` and $`\alpha`$ the argument `alpha`.

### `riskvalidation.market.scoring.mean_scores`

```python
@dataclass(frozen=True)
class Scores:
    n: int                       # days scored for the tick loss
    n_fz0: int                   # days with both VaR and ES defined
    fz0_mean: float | None       # None when n_fz0 = 0
    tick_mean: float

def mean_scores(y: np.ndarray, v: np.ndarray, e: np.ndarray, alpha: float) -> Scores: ...
```

- Units: return convention; `e` may hold NaN on days the ES is undefined; the result maps onto the document fields `n_scored`, `n_fz0`, `fz0_mean` (null when `n_fz0 = 0`, with `fz0_reason`) and `tick_loss_mean`.
- Invariants: `fz0_mean` averages `fz0_loss` over the days with a finite `e`; `tick_mean` averages `tick_loss` over all `n` days; `n_fz0 <= n`; a model that forecasts no ES has `n_fz0 = 0` and `fz0_mean = None`, never a number.

### `riskvalidation.market.scoring.diebold_mariano`

```python
@dataclass(frozen=True)
class DmResult:
    mean_diff: float             # mean of loss_a - loss_b
    statistic: float
    p_value: float               # two-sided, normal
    n: int
    lags: int

def diebold_mariano(loss_a: np.ndarray, loss_b: np.ndarray, lags: int) -> DmResult: ...
```

- Units: per-day losses (FZ0 for the pair (VaR, ES), the tick loss for the VaR, B.6) on the common sample; `lags >= 0`. The lag rule (review F11): the forecasts of this
  contract are one-step ahead, so `lags = 0` (h - 1 lags for an h-step forecast, after Diebold and Mariano 1995; UNVERIFIED: the primary text was not read in this session); the
  documents record the value used in `comparison.hac_lags` and every `dm` row repeats it.
- Invariants: `d_t = loss_a_t - loss_b_t`, `DM = mean(d) / sqrt(LRV / T)` with the Newey-West long-run variance `LRV = g0 + 2 sum_{j=1}^{lags} (1 - j/(lags+1)) g_j`, `g_j = (1/T) sum_t (d_t - mean)(d_{t-j} - mean)` (D-2: the dossier says only
  "a HAC long-run variance"; the Bartlett kernel is the contract choice and the documents name it, `comparison.hac_kernel = "bartlett"`); `p_value = 2 (1 - Phi(|DM|))` (the dossier: `DM -> N(0, 1)`); a negative `mean_diff` means model A has the lower loss;
  `ValueError` if `d` has zero spread (the statistic is undefined) or `T <= lags + 1`; the two series must be defined on the same days.
- Golden: `d = [0.1, -0.05, 0.2, 0.1, 0.0, 0.15]`, `lags = 0` gives `DM = 2.401922` and `p_value = 0.016309` (the document test recomputes every `dm` row of the fixture from its stated series this way).

The comparison statistic divides the mean loss difference by the Bartlett long-run variance with $`h`$ lags (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "Comparison, eligibility and the champion").

```math
DM=\frac{\bar d}{\sqrt{\widehat{LRV}/T}},\qquad
\widehat{LRV}=g_0+2\sum_{j=1}^{h}\Big(1-\frac j{h+1}\Big)g_j,\qquad g_j=\frac1T\sum_t(d_t-\bar d)(d_{t-j}-\bar d),
```

with $`d_t=L_t^{A}-L_t^{B}`$ the difference of the losses of the two models and the $`p`$-value $`p=2(1-\Phi(|DM|))`$. Mapping to the signature: $`L^{A}`$ is `loss_a`, $`L^{B}`$ is `loss_b`, $`h`$ is `lags`, $`T`$ is `n`, $`\bar d`$ is `mean_diff`, $`DM`$ is `statistic` and $`p`$ is `p_value`; a negative `mean_diff` means model $`A`$ has the lower loss, and with $`h=0`$ the long-run variance is the sample variance of $`d_t`$. The equation is the invariant `DM = mean(d) / sqrt(LRV / T)` with `LRV = g0 + 2 sum_{j=1}^{lags} (1 - j/(lags+1)) g_j`.

### `riskvalidation.market.scoring.model_confidence_set`

```python
@dataclass(frozen=True)
class McsResult:
    members: list[int]           # indices of the models in the set
    p_values: np.ndarray         # (M,) MCS p-values
    confidence: float
    statistic: str               # "Tmax" or "TR"

def model_confidence_set(losses: np.ndarray, confidence: float = 0.90, statistic: str = "TR", n_bootstrap: int = 1000, block_length: int = 10, seed: int = 0) -> McsResult: ...
```

- Units: `losses` (T, M) per-day losses (FZ0) on the common sample; `confidence` in (0, 1).
- Invariants: through `arch.bootstrap.MCS` (Hansen, Lunde and Nason 2011, B.6); a model is in the set iff its MCS p-value is at least `1 - confidence`; the set is never empty; `M = 1` gives that model with p-value 1;
  same inputs and seed give the same result.

## Module `riskvalidation/market/frtb.py`

The FRTB statistics of dossier 01 D.4 (MAR32.4 to MAR32.9, MAR32.18 to MAR32.19, MAR32.36 to MAR32.42).

### `riskvalidation.market.frtb.binomial_cumulative_probability`

```python
def binomial_cumulative_probability(k: int, n: int, p: float) -> float: ...
```

- Units: counts and a probability; the result `P(X <= k)`, `X ~ Bin(n, p)`, in [0, 1].
- Invariants: `sum_{i=0}^{k} C(n,i) p^i (1-p)^(n-i)` (D.4); nondecreasing in `k`; 1 at `k = n`.
- Golden: (MAR32.9 Table 1, dossier 01 D.4; `n = 250`, `p = 0.01`, in percent to two decimals) `k = 0..10` gives 8.11, 28.58, 54.32, 75.81, 89.22, 95.88, 98.63, 99.60, 99.89, 99.97, 99.99.

The Basel zones are the cumulative binomial law of the exception count at true coverage (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "The traffic light").

```math
P(X\le x)=\sum_{i=0}^{x}\binom{n}{i}\,0.01^{\,i}\,0.99^{\,n-i},\qquad X\sim\mathrm{Bin}(250,0.01).
```

The report writes the equation for 250 days at 99 percent coverage; the function is the same sum with the count, the number of days and the probability as arguments. Mapping to the signature: $`x`$ is `k`, $`n`$ is `n`, the exceedance probability $`0.01`$ is `p`, and $`P(X\le x)`$ is the result; the invariant `sum_{i=0}^{k} C(n,i) p^i (1-p)^(n-i)` is the general form. The amber zone starts where this probability first reaches 95 percent and the red zone where it reaches 99.99 percent.

### `riskvalidation.market.frtb.traffic_light_zone`

```python
def traffic_light_zone(exceptions: int, n: int = 250, coverage: float = 0.99) -> str: ...
```

- Units: a count in 250 days (or `n`); the result in `{"green", "amber", "red"}`.
- Invariants: amber starts where the binomial cumulative probability at true coverage first reaches 95 percent and red where it reaches 99.99 percent (MAR99.17 notes, D.4); for `n = 250` and `coverage = 0.99` green is 0 to 4, amber 5 to 9, red 10 or more (MAR32.9 Table 1); monotone in `exceptions`.
- Golden: `4 -> green`, `5 -> amber`, `9 -> amber`, `10 -> red`.

### `riskvalidation.market.frtb.mar32_multiplier`

```python
def mar32_multiplier(exceptions: int) -> float: ...
```

- Units: a count; the result the backtesting-dependent multiplier `m_c` (dimensionless).
- Invariants: nondecreasing in `exceptions`; 1.50 for 0 to 4, then 1.70, 1.76, 1.83, 1.88, 1.92 for 5 to 9, and 2.00 for 10 or more (MAR32.9 Table 1, D.4). The US multiplication factors of 12 CFR 217.204 Table 1 (dossier 05 B.4: 3.00 for 0 to 4, 3.40, 3.50, 3.65, 3.75, 3.85 for 5 to 9, 4.00 for 10 or more)
  are reference values in the C11 models document, not a function of the engine.
- Golden: `mar32_multiplier(4) = 1.50`, `mar32_multiplier(5) = 1.70`, `mar32_multiplier(9) = 1.92`, `mar32_multiplier(10) = 2.00`.

### `riskvalidation.market.frtb.desk_exception_limit`

```python
def desk_exception_limit(alpha: float) -> int: ...
```

- Units: `alpha` in `{0.01, 0.025}`; the result the maximum tolerated exceptions in the last 12 months.
- Invariants: 12 at 0.01 (99 percent VaR) and 30 at 0.025 (97.5 percent VaR) (MAR32.18 to MAR32.19, D.4: a desk with more than 12 exceptions at 99 percent or 30 at 97.5 percent in the last 12 months moves to the standardised approach); `ValueError` for another `alpha`.
- Golden: `desk_exception_limit(0.01) = 12`; `desk_exception_limit(0.025) = 30`.

### `riskvalidation.market.frtb.desk_exceptions`

```python
def desk_exceptions(loss: np.ndarray, var: np.ndarray, missing_as_exception: bool = True) -> int: ...
```

- Units: `loss` and `var` (T,) positive loss numbers, T the days of the window (250); the result a count.
- Invariants: the count of days with `loss > var`; with `missing_as_exception` a NaN in either input counts as an exception (MAR32.4 to MAR32.9 states "missing P&L or VaR counts as an outlier" for the bank-wide test; for a desk the dossier
  does not say, UNVERIFIED, and the flag is explicit); the count is at most `T`.
- Golden: `loss = [0.01, 0.03, nan, 0.02]`, `var = [0.02, 0.02, 0.02, 0.02]` gives 1 with `missing_as_exception = False` and 2 with `True`.

### `riskvalidation.market.frtb.pla_spearman`

```python
def pla_spearman(hpl: np.ndarray, rtpl: np.ndarray) -> float: ...
```

- Units: `hpl` and `rtpl` (250,) daily P&L as decimals of the desk notional; the result in [-1, 1].
- Invariants: the Pearson correlation of the rank series (average ranks for ties), `cov(R_HPL, R_RTPL) / (sigma_R_HPL sigma_R_RTPL)` (MAR32.36 to MAR32.38, D.4); `ValueError` unless both have exactly 250 finite observations
  (MAR32.20: the most recent 250 trading days) or either has zero spread; invariant to any strictly increasing transform of either series.
- Golden: `hpl = [0, 1, ..., 249]` and `rtpl` equal to `hpl` gives `1.0`; `rtpl` the reverse gives `-1.0`; `rtpl` equal to `hpl` with its first two values swapped gives `1 - 6 * 2 / (250 * (250^2 - 1)) = 0.999999` (the rank formula without ties).

The Spearman statistic of the profit-and-loss attribution test is the Pearson correlation of the ranks of the two series (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "The desk tests of the framework and the desk generator").

```math
r_S=\frac{\operatorname{cov}(\operatorname{rk}R_{HPL},\operatorname{rk}R_{RTPL})}{\sigma_{\operatorname{rk}R_{HPL}}\,\sigma_{\operatorname{rk}R_{RTPL}}}.
```

Here $`R_{HPL}`$ is the hypothetical and $`R_{RTPL}`$ the risk-theoretical profit and loss over the same 250 days, and $`\operatorname{rk}`$ the rank with the average rank for ties. Mapping to the signature: $`R_{HPL}`$ is `hpl`, $`R_{RTPL}`$ is `rtpl` and $`r_S`$ is the returned float. The equation is the invariant `cov(R_HPL, R_RTPL) / (sigma_R_HPL sigma_R_RTPL)` of the function.

### `riskvalidation.market.frtb.pla_ks`

```python
def pla_ks(hpl: np.ndarray, rtpl: np.ndarray) -> float: ...
```

- Units: as `pla_spearman`; the result in [0, 1].
- Invariants: `KS = sup_x |F_RTPL(x) - F_HPL(x)|` with `F(x) = 0.004 * #{observations <= x}` (MAR32.39 to MAR32.41, D.4: the ECDF step is 0.004 for 250 observations). The gap is computed as an exact integer
  count of steps, `gap = max_x |#{rtpl <= x} - #{hpl <= x}|`, and `KS = gap / 250`: the literal product `0.004 * a - 0.004 * b` gives `0.12000000000000002` for an exact 30-step gap, which would put a desk that MAR32.42
  classes as amber (KS not above 0.12) in red (review F5); `30 / 250` is exactly the float `0.12`. The supremum is taken over the union of the observations; symmetric in the two series; 0 for identical series; `ValueError` unless both have 250 finite observations.
- Golden: `hpl = [0, 1, ..., 249]` and `rtpl = hpl + 0.5` give `0.004` (every ECDF step is shifted by one observation); `rtpl = hpl + 29.5` (a 30-step gap) gives exactly `0.12` and, with Spearman 1.0, the `pla_zone` amber; `rtpl = hpl + 30.5` (31 steps) gives `0.124`, red.

The Kolmogorov-Smirnov distance of the attribution test compares the empirical distribution functions of the two series, whose step is $`0.004`$ for 250 observations (technical report, `11-market.tex`, same paragraph).

```math
KS=\sup_x\big|F_{RTPL}(x)-F_{HPL}(x)\big|,\qquad F(x)=0.004\,\#\lbrace\text{observations}\le x\rbrace.
```

Mapping to the signature: $`F_{HPL}`$ and $`F_{RTPL}`$ are the empirical distribution functions of `hpl` and `rtpl`, and $`KS`$ is the returned float. The report computes the distance as an exact integer count of steps, $`KS=\text{gap}/250`$, so that a value on a boundary is never moved by a floating-point quotient; this is the invariant `gap = max_x |#{rtpl <= x} - #{hpl <= x}|`, `KS = gap / 250` of the page, which agrees with the supremum above because $`F(x)=\#\lbrace\text{observations}\le x\rbrace/250`$.

### `riskvalidation.market.frtb.pla_zone`

```python
def pla_zone(spearman: float, ks: float) -> str: ...
```

- Units: the two statistics; the result in `{"green", "amber", "red"}`.
- Invariants (MAR32.42, D.4): green when Spearman is above 0.80 and KS is below 0.09; red when Spearman is below 0.70 or KS is above 0.12; amber otherwise; the boundaries belong to amber; red takes precedence over green only through
  the stated conditions (they are exclusive).
- Golden: `(0.81, 0.08) -> green`, `(0.80, 0.05) -> amber`, `(0.85, 0.09) -> amber`, `(0.69, 0.05) -> red`, `(0.70, 0.05) -> amber`, `(0.95, 0.121) -> red`, `(0.95, 0.12) -> amber`. The single-statistic zones used by the C13 `pla.zones.spearman` and `ks` counts are
  green above 0.80 / below 0.09, red below 0.70 / above 0.12, amber between.

## Module `riskvalidation/market/pla_complement.py`

A scale-and-level complement to the FRTB profit-and-loss attribution test, with no regulatory standing: it is added to the regulatory zone of `market.frtb`, never substituted for it. The regulatory test (MAR32.36 to MAR32.42, section `market/frtb.py` above) reads two statistics on the 250-day pair of hypothetical P&L (HPL) and risk-theoretical P&L (RTPL), the Spearman correlation of the levels and the Kolmogorov-Smirnov distance, and both are blind to a model whose volatility input is stale (and, for Spearman, to a wrong correlation). The module adds three statistics on the same pair and a decision calibrated to a stated type I error: the Mincer-Zarnowitz regression `HPL_t = a + b RTPL_t + e_t` with the joint Wald test of `(a, b) = (0, 1)` under the HC3 covariance of MacKinnon and White (1985) (Mincer and Zarnowitz 1969, "The evaluation of economic forecasts", in Mincer (ed.), Economic Forecasts and Expectations, NBER; the engine's docstring cites no DOI or arXiv id for either), the Spearman correlation of `|HPL|` and `|RTPL|`, and the Spearman correlation of their `window`-day rolling means (default 20). The Wald statistic flags above its critical value and the two Spearman statistics below theirs; the critical values come from `pla_complement_calibrate` on null pairs simulated from the user's own generator. With `correction = "bonferroni"` each statistic is calibrated at `size / 3` and the union of the flags has a size of at most `size`. Inputs are 250 finite daily P&L figures in the same unit (a decimal of the desk notional); missing or degenerate input raises `ValueError`; no random number is drawn.

### `riskvalidation.market.pla_complement.PLAComplementStatistics`

```python
@dataclass(frozen=True)
class PLAComplementStatistics:
    wald: float
    p_value: float
    intercept: float
    slope: float
    spearman_abs: float
    spearman_roll: float
    window: int
    n: int
```

- Units: `wald` the joint Wald statistic of `(intercept, slope) = (0, 1)`, `p_value` its asymptotic chi-square (2 degrees of freedom) p-value, a reference only (the decision uses the simulated null); `spearman_abs` and `spearman_roll` in [-1, 1]; `window` in days; `n` the number of observations (250).
- Invariants: frozen; constructed only by `pla_complement_statistics`. Source: `market/pla_complement.py :: PLAComplementStatistics`.

### `riskvalidation.market.pla_complement.PLAComplementThresholds`

```python
@dataclass(frozen=True)
class PLAComplementThresholds:
    wald: float
    spearman_abs: float
    spearman_roll: float
    size: float
    per_statistic_size: float
    n_null: int
    window: int
    correction: str
```

- Units: the critical values: flag when `wald` of the statistics is above `wald`, when `spearman_abs` is below `spearman_abs`, when `spearman_roll` is below `spearman_roll`; `size` the stated type I error (of the union under `"bonferroni"`, of each statistic under `"none"`), `per_statistic_size` the size each statistic was calibrated at, `n_null` the number of null desk-years, `window` in days.
- Invariants: frozen; constructed only by `pla_complement_calibrate`. Source: `market/pla_complement.py :: PLAComplementThresholds`.

### `riskvalidation.market.pla_complement.pla_complement_statistics`

```python
def pla_complement_statistics(hpl: np.ndarray, rtpl: np.ndarray, window: int = 20) -> PLAComplementStatistics: ...
```

- Units: `hpl` and `rtpl` (250,) finite decimals of the desk notional, in the same unit; `window` an integer from 2 to 247 days (default 20).
- Invariants: the Wald statistic and the two Spearman statistics on the pair; `ValueError("window must be an integer from 2 to 247 days, got ...")` outside the range, and the refusals of the functions it calls (`pla_mz_wald`, `pla_abs_spearman`, `pla_rolling_abs_spearman`, a series that is not exactly 250 observations (MAR32.20), holds a non-finite value (`hpl contains non-finite values`) or has zero spread (`a PLA series has zero spread: the statistics are undefined`)). Deterministic. Source: `market/pla_complement.py :: pla_complement_statistics`.
- Golden (recomputed by calling the engine): `g = numpy.random.default_rng(11)`, `rtpl = 0.01 * g.standard_normal(250)` and then `hpl = rtpl + 0.002 * g.standard_normal(250)`: `wald = 1.7632036`, `p_value = 0.4141190`, `intercept = 1.0931e-04`, `slope = 1.0140171`, `spearman_abs = 0.9107416`, `spearman_roll = 0.9430635`, `window = 20`, `n = 250`; `window = 10` gives `window = 10`; `window = 1` raises `ValueError`.

The three statistics regress the hypothetical profit and loss on the risk-theoretical one and test that the intercept is 0 and the slope 1 jointly, and read the Spearman correlation of the absolute values and of their rolling means (technical report, `17-proposed.tex`, subsection "A scale-and-level complement to the profit-and-loss attribution test").

```math
\mathrm{HPL}_t=a+b\,\mathrm{RTPL}_t+e_t,\qquad W=(\hat\beta-(0,1))^{\top}\hat V_{\mathrm{HC3}}^{-1}(\hat\beta-(0,1)),\quad \hat\beta=(\hat a,\hat b),
```

```math
\rho_{\mathrm{roll}}=\rho_{S}\Big(\overline{|\mathrm{HPL}|}_{t}^{(\ell)},\ \overline{|\mathrm{RTPL}|}_{t}^{(\ell)}\Big),\qquad \overline{|x|}_{t}^{(\ell)}=\frac1\ell\sum_{s=t-\ell+1}^{t}|x_s|.
```

Here $`\hat V_{\mathrm{HC3}}`$ is the HC3 covariance estimator of the regression, $`\rho_S`$ the Spearman correlation and $`\rho_{|\cdot|}`$ the Spearman correlation of $`|\mathrm{HPL}_t|`$ and $`|\mathrm{RTPL}_t|`$, which the report states in words; the daily shock is shared by the two series, so the rolling mean removes it and leaves the two scales. Mapping to the signature and the record: $`\mathrm{HPL}_t`$ is `hpl[t]`, $`\mathrm{RTPL}_t`$ is `rtpl[t]`, $`\hat a`$ and $`\hat b`$ are `intercept` and `slope`, $`W`$ is `wald` (with `p_value` its asymptotic chi-square tail with 2 degrees of freedom, a reference only), $`\rho_{|\cdot|}`$ is `spearman_abs`, $`\rho_{\mathrm{roll}}`$ is `spearman_roll`, $`\ell`$ is `window` and the 250 days are `n`. The report names the HC3 estimator without writing it; the engine computes $`\hat V_{\mathrm{HC3}}=(X'X)^{-1}X'\,\mathrm{diag}\big(e_t^2/(1-h_t)^2\big)\,X(X'X)^{-1}`$ with $`X`$ the matrix of a constant and `rtpl`, $`e_t`$ the residual and $`h_t`$ the leverage (the docstring of `pla_mz_wald`, not the report).

### `riskvalidation.market.pla_complement.pla_complement_calibrate`

```python
def pla_complement_calibrate(null: Sequence[PLAComplementStatistics], size: float = 0.01,
                             correction: str = "bonferroni") -> PLAComplementThresholds: ...
```

- Units: `null` the statistics of `N` desk-years of a model with nothing planted; `size` in (0, 1); `correction` in `{"none", "bonferroni"}`.
- Invariants: each statistic is calibrated at `p = size` (`"none"`) or `p = size / 3` (`"bonferroni"`); with `k = floor(p N)` the Wald critical value is the `(k+1)`-th largest null Wald and the Spearman critical values the `(k+1)`-th smallest, so at most `k <= p N` null desk-years are flagged by each statistic (conservative by construction). `ValueError` for `size` outside (0, 1), an unknown `correction`, an empty null, null statistics of different windows or not computed on 250 days, non-finite null statistics, and a null too small to resolve `p` (`k < 1`: `N >= 1 / p` is needed, `"N null desk-years cannot resolve a per-statistic size of p (need at least M)"`). Source: `market/pla_complement.py :: pla_complement_calibrate`.
- Golden (recomputed by calling the engine): 200 null desk-years, desk-year `i` drawn from `default_rng(1000 + i)` as `a = 0.01 * standard_normal(250)` and `b = a + 0.002 * standard_normal(250)`, statistics of `(b, a)`: `size = 0.05` with the default correction gives `wald = 11.5465550`, `spearman_abs = 0.9035385`, `spearman_roll = 0.8560661`, `per_statistic_size = 0.0166667`; `correction = "none"` gives `wald = 5.6222805`, `spearman_abs = 0.9068762`, `spearman_roll = 0.8755165`; 10 null desk-years at `size = 0.01` raise `ValueError` (need at least 300).

The critical values are order statistics of the null, so that at most a share of the null desk-years equal to the size allowed to a statistic is flagged (technical report, `17-proposed.tex`, subsection "A scale-and-level complement to the profit-and-loss attribution test", algorithm "Calibration and decision of the scale-and-level complement").

```math
p=\alpha/3,\qquad k=\lfloor pN\rfloor,\qquad c_{W}=(k{+}1)\text{-th largest of }W^{(n)},\quad c_{|\cdot|}=(k{+}1)\text{-th smallest of }\rho_{|\cdot|}^{(n)},\quad c_{\mathrm{roll}}=(k{+}1)\text{-th smallest of }\rho_{\mathrm{roll}}^{(n)}.
```

Here $`W^{(n)}`$, $`\rho_{|\cdot|}^{(n)}`$ and $`\rho_{\mathrm{roll}}^{(n)}`$ are the three statistics of null desk-year $`n`$ and the calibration is refused when $`N\lt 1/p`$. Mapping to the signature and the record: $`\alpha`$ is `size`, $`N`$ is `len(null)` and the field `n_null`, $`W^{(n)}`$ is `null[n].wald`, $`\rho_{|\cdot|}^{(n)}`$ is `null[n].spearman_abs`, $`\rho_{\mathrm{roll}}^{(n)}`$ is `null[n].spearman_roll`, $`p`$ is the field `per_statistic_size`, and $`c_W`$, $`c_{|\cdot|}`$ and $`c_{\mathrm{roll}}`$ are the fields `wald`, `spearman_abs` and `spearman_roll` of the result. The report writes $`p=\alpha/3`$ for the Bonferroni correction, the default of `correction`; for `correction = "none"` the engine takes $`p=\alpha`$ (the Invariants line), a case the report does not write out. The engine adds $`10^{-9}`$ inside the floor against rounding in floating point, and refuses a null that is empty, non-finite, of mixed windows, not computed on 250 days or too small (`k < 1`), as the Invariants line states.

### `riskvalidation.market.pla_complement.pla_complement_decide`

```python
@dataclass(frozen=True)
class PLAComplementDecision:
    flag_wald: bool
    flag_spearman_abs: bool
    flag_spearman_roll: bool
    flagged: bool

def pla_complement_decide(statistics: PLAComplementStatistics, thresholds: PLAComplementThresholds) -> PLAComplementDecision: ...
```

- Units: a statistic flags when it is beyond its critical value (the Wald above, the two Spearman statistics below); `flagged` is true when any does.
- Invariants: `ValueError("the statistics use a N-day window and the thresholds M")` when the windows differ; frozen. Source: `market/pla_complement.py :: pla_complement_decide`.
- Golden (recomputed by calling the engine, the thresholds above at `size = 0.05` with the Bonferroni correction): the statistics of the golden pair give no flag; the statistics of `(2 * hpl, rtpl)` (a mis-scaled model) give `flag_wald = True`, the two Spearman flags `False`, `flagged = True`; statistics computed with `window = 10` against these thresholds raise `ValueError`.

A desk-year is flagged when the Wald statistic is above its critical value or either Spearman statistic is below its own (technical report, `17-proposed.tex`, subsection "A scale-and-level complement to the profit-and-loss attribution test", algorithm "Calibration and decision of the scale-and-level complement").

```math
\text{flag}\iff W\gt c_W\ \text{or}\ \rho_{|\cdot|}\lt c_{|\cdot|}\ \text{or}\ \rho_{\mathrm{roll}}\lt c_{\mathrm{roll}}.
```

Mapping to the signature and the record: $`W`$, $`\rho_{|\cdot|}`$ and $`\rho_{\mathrm{roll}}`$ are the fields `wald`, `spearman_abs` and `spearman_roll` of `statistics`, $`c_W`$, $`c_{|\cdot|}`$ and $`c_{\mathrm{roll}}`$ are the fields of the same names of `thresholds`, the three comparisons are `flag_wald`, `flag_spearman_abs` and `flag_spearman_roll` (strict inequalities), and the flag is `flagged`. The report states the rule inside its algorithm and not as a numbered equation.

## Module `riskvalidation/validation/market.py`

The back-tests as `TestResult`s. Common arguments: `model_id: str | None`. A light rule compares the p-value (or the stated statistic) to `alpha_amber` and `alpha_red` supplied by the caller (policy parameters; the dossier fixes the 5 percent level
for the Kupiec and Christoffersen tests in "Implications for Contraste", rung 1: `alpha_red = 0.05`; the fixtures use `alpha_amber = 0.10`): red when `p < alpha_red`, amber when `p < alpha_amber`, otherwise green.

### `riskvalidation.validation.market.kupiec_pof`

```python
def kupiec_pof(exceedances: np.ndarray, alpha: float, model_id: str | None = None, alpha_amber: float = 0.10, alpha_red: float = 0.05) -> TestResult: ...
```

- Test: test_id = "market.kupiec_pof"; `exceedances` (T,) bool; `segment = "alpha=<alpha>"`.
- Units: `statistic = LR_POF`; `p_value` the asymptotic chi-square(1) p-value; `metric` the exact binomial p-value; `n = T`; `n_events = x`; `extras = {"p_value_exact_basis": "binomial-minlike", "expected_events": alpha * T}`.
- Light: by the asymptotic `p_value` against `alpha_amber` and `alpha_red`; `not_evaluated` if `T = 0`.
- Invariants: `LR_POF = -2 ln[(1-p)^(T-x) p^x / ((1-pi)^(T-x) pi^x)]`, `pi = x/T`, with `0 ln 0 = 0` (B.1); asymptotically chi-square(1), critical value 3.841 at 5 percent; D-1: the exact binomial p-value is the total probability of the outcomes at most as likely as `x`
  under `Bin(T, alpha)` (the dossier asks for "the exact binomial p-value" next to the asymptotic one and does not define the two-sided form); with `T = 250`, `p = 0.01` the expected count is 2.5 and the power is low (B.1), which the row's `notes` states.
- Golden: `T = 250`, `x = 5`, `alpha = 0.01` gives `statistic = 1.956810`, `p_value = 0.161855`, `metric = 0.107812`, light green; `T = 250`, `x = 0` gives `statistic = 5.025168`, `p_value = 0.024982`; the critical value `chi2.ppf(0.95, 1) = 3.841`.

Every coverage test of the module is a test of the statement that the exceedance indicators are independent Bernoulli variables with probability $`\alpha`$ given the past, or of one of its consequences (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "What a back-test asks"); the proportion-of-failures statistic compares the observed frequency with $`\alpha`$ by a likelihood ratio (same subsection, subsubsection "Coverage, independence and duration").

```math
\mathcal{I}_t\mid\mathcal{F}_{t-1}\;\sim\;\mathrm{Bernoulli}(\alpha)\quad\text{independently},\qquad x=\sum_{t=1}^T\mathcal{I}_t,
```

```math
LR_{POF}=-2\ln\frac{(1-\alpha)^{T-x}\alpha^{x}}{(1-\widehat\pi)^{T-x}\widehat\pi^{x}}\;\overset{d}{\longrightarrow}\;\chi^2_1.
```

Here $`\mathcal{I}_t=\mathbf{1}\lbrace\ell_t\gt \mathrm{VaR}_t\rbrace`$ is the exceedance indicator of day $`t`$ (the loss $`\ell_t=-y_t`$ and the value at risk as a positive loss number), $`\mathcal{F}_{t-1}`$ the information before day $`t`$, $`x`$ the number of exceedances and $`\widehat\pi=x/T`$ the observed frequency. Mapping to the signature: $`\mathcal{I}_t`$ is `exceedances[t]`, $`T`$ is `n` of the row and `len(exceedances)`, $`x`$ is `n_events`, $`\alpha`$ is `alpha`, $`\widehat\pi`$ is `x/T`, and $`LR_{POF}`$ is `statistic`. The second equation is the invariant `LR_POF = -2 ln[(1-p)^(T-x) p^x / ((1-pi)^(T-x) pi^x)]` with `p` the argument `alpha` and `pi = x/T`.

### `riskvalidation.validation.market.christoffersen_independence`

```python
def christoffersen_independence(exceedances: np.ndarray, alpha: float, model_id: str | None = None, alpha_amber: float = 0.10, alpha_red: float = 0.05) -> TestResult: ...
```

- Test: test_id = "market.christoffersen_independence"; `segment = "alpha=<alpha>"`.
- Units: `statistic = LR_ind`; `p_value` chi-square(1); `n = T`; `n_events = x`; `extras = {"transitions": [n00, n01, n10, n11]}`.
- Light: by `p_value`; `not_evaluated` when `x = 0` or `x = T` (D-7: no exceedance, or all, leaves nothing to test for clustering; the convention `0^0 = 1` of B.2 would otherwise return the number 0 for a test that did not run).
- Invariants: `LR_ind = -2 ln[(1-pi)^(n00+n10) pi^(n01+n11) / ((1-pi01)^n00 pi01^n01 (1-pi11)^n10 pi11^n11)]` with `pi01 = n01/(n00+n01)`, `pi11 = n11/(n10+n11)`, `pi = (n01+n11)/(n00+n01+n10+n11)` and `0^0 = 1` when `n11 = 0` (B.2); clustered exceedances raise the statistic.
- Golden: `exceedances = [0]*10 + [1, 1] + [0]*8` (transitions `n00=16, n01=1, n10=1, n11=1`) gives `statistic = 2.407835` and `p_value = 0.120729`.

The independence statistic models the exceedance sequence as a first-order Markov chain and compares it with the chain of a single probability (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "Coverage, independence and duration").

```math
LR_{ind}=-2\ln\frac{(1-\pi)^{n_{00}+n_{10}}\pi^{n_{01}+n_{11}}}{(1-\pi_{01})^{n_{00}}\pi_{01}^{n_{01}}(1-\pi_{11})^{n_{10}}\pi_{11}^{n_{11}}}\;\overset{d}{\longrightarrow}\;\chi^2_1.
```

Here $`n_{ij}`$ is the number of transitions from state $`i`$ to state $`j`$ of the exceedance indicator, $`\pi_{01}=n_{01}/(n_{00}+n_{01})`$, $`\pi_{11}=n_{11}/(n_{10}+n_{11})`$ and $`\pi=(n_{01}+n_{11})/\sum n_{ij}`$. Mapping to the signature: the indicator sequence is `exceedances`, $`(n_{00},n_{01},n_{10},n_{11})`$ is `extras["transitions"]` and $`LR_{ind}`$ is `statistic`. The test is not evaluated when there is no exceedance or every day is an exceedance (decision D-7); the equation is the invariant `LR_ind = ...` of the function.

### `riskvalidation.validation.market.christoffersen_conditional_coverage`

```python
def christoffersen_conditional_coverage(exceedances: np.ndarray, alpha: float, model_id: str | None = None, alpha_amber: float = 0.10, alpha_red: float = 0.05) -> TestResult: ...
```

- Test: test_id = "market.christoffersen_conditional_coverage"; `segment = "alpha=<alpha>"`.
- Units: `statistic = LR_cc = LR_POF + LR_ind`; `p_value` chi-square(2); `n = T`; `n_events = x`.
- Light: by `p_value`; `not_evaluated` exactly when `christoffersen_independence` is.
- Invariants: `LR_cc = LR_POF + LR_ind`, asymptotically chi-square(2), critical value 5.991 at 5 percent (B.2); never below `LR_POF`.
- Golden: the sequence of the independence golden (`T = 20`, `x = 2`) at `alpha = 0.01` has `LR_POF = 5.779174`, so `statistic = 8.187009` and `p_value = 0.016681`; the critical value `chi2.ppf(0.95, 2) = 5.991`; `statistic` equals the Kupiec statistic plus the independence statistic to `1e-12`.

The conditional coverage statistic tests the frequency and the independence together (technical report, `11-market.tex`, same paragraph).

```math
LR_{cc}=LR_{POF}+LR_{ind}\;\overset{d}{\longrightarrow}\;\chi^2_2.
```

Mapping to the signature: $`LR_{POF}`$ is the statistic of `kupiec_pof` and $`LR_{ind}`$ that of `christoffersen_independence` on the same `exceedances` and `alpha`, and $`LR_{cc}`$ is `statistic`; the equation is the invariant `LR_cc = LR_POF + LR_ind`.

### `riskvalidation.validation.market.duration_test`

```python
def duration_test(exceedances: np.ndarray, alpha: float, model_id: str | None = None, n_mc: int = 10000, seed: int = 0, alpha_amber: float = 0.10, alpha_red: float = 0.05) -> TestResult: ...
```

- Test: test_id = "market.duration_test"; `segment = "alpha=<alpha>"`.
- Units: `statistic` the likelihood-ratio statistic of `b = 1` against a Weibull hazard; `p_value` by Monte Carlo with `n_mc` draws (small-sample p-values are recommended, B.3); `n = T`; `n_events = x`.
- Light: by `p_value`; `not_evaluated` with fewer than 2 exceedances (D-8: no completed no-hit duration; the dossier says the test treats the censored first and last spells explicitly and does not give a minimum, so the minimum is for U8-E to confirm against the paper).
- Invariants: under correct conditional coverage the durations are memoryless (exponential, Weibull `b = 1`), asymptotically chi-square(1); same inputs and seed give the same p-value. UNVERIFIED: the Weibull hazard parameterisation `lambda(d) = a^b b d^(b-1)` is the standard one used in later
  literature; the exact form in Christoffersen and Pelletier (2004) was not read in full text (dossier 05 B.3): re-check before transcription.
- Golden: none (a Monte Carlo p-value); the likelihood is the profiled Weibull likelihood with the first and last spells censored, as the engine's `_weibull_lr` computes it; the invariant above is the test.

The duration statistic compares the Weibull likelihood of the spells between exceedances with its restriction $`b=1`$ (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "Coverage, independence and duration"); the hazard is $`\lambda(d)=a^bb\,d^{b-1}`$ and under correct conditional coverage the durations are memoryless, $`b=1`$.

```math
LR=2\left[\ell(\widehat a,\widehat b)-\ell(\widetilde a,1)\right],\qquad
\ell(b)=d_c\ln\frac{d_c}{\sum_{i\in\mathcal{C}\cup\mathcal{K}}D_i^{\,b}}+d_c\ln b+(b-1)\sum_{i\in\mathcal{C}}\ln D_i-d_c,
```

where $`a^b=d_c/\sum_{i\in\mathcal{C}\cup\mathcal{K}}D_i^b`$ is profiled out, $`\mathcal{C}`$ is the set of the $`d_c`$ completed spells $`D_i`$ between consecutive exceedances and $`\mathcal{K}`$ the set of the censored spells, the first and the last; a censored spell enters through its survival term only, so it adds to the denominator and not to the sums of logarithms or to the count $`d_c`$. Mapping to the signature: the spells are the gaps between the true entries of `exceedances`, $`LR`$ is `statistic`, and the $`p`$-value is by Monte Carlo from `n_mc` simulated Bernoulli($`\alpha`$) sequences, $`p=(1+\#\lbrace LR_{sim}\ge LR\rbrace)/(n_{mc}+1)`$, with $`n_{mc}`$ the argument `n_mc` and `seed` fixing the draws. Fewer than two exceedances make the test not evaluated (decision D-8).

### `riskvalidation.validation.market.basel_traffic_light`

```python
def basel_traffic_light(exceedances: np.ndarray, model_id: str | None = None, coverage: float = 0.99, window: int = 250) -> TestResult: ...
```

- Test: test_id = "market.basel_traffic_light"; `segment = "alpha=0.01"`.
- Units: `statistic` the number of exceptions in the last `window` days; `metric` the cumulative probability `P(X <= k)` in percent; `p_value` null; `n = window`; `n_events = k`; `extras = {"mar32_multiplier": m_c, "zone": zone}`.
- Light: the zone of `traffic_light_zone` (green, amber, red); `not_evaluated` with fewer than `window` days.
- Invariants: counts only the last `window` days; consistent with `binomial_cumulative_probability` and `mar32_multiplier`; the zone is monotone in the count.
- Golden: (MAR32.9 Table 1) `k = 4` gives `metric = 89.22`, green, multiplier 1.50; `k = 5` gives 95.88, amber, 1.70; `k = 9` gives 99.97, amber, 1.92; `k = 10` gives 99.99, red, 2.00.

### `riskvalidation.validation.market.acerbi_szekely`

```python
def acerbi_szekely(loss: np.ndarray, var: np.ndarray, es: np.ndarray, alpha: float, simulate_null: Callable[[np.random.Generator], np.ndarray], model_id: str | None = None, statistic: str = "Z2", n_sim: int = 10000, seed: int = 0, alpha_amber: float = 0.05, alpha_red: float = 0.0001) -> TestResult: ...
```

- Test: test_id = "market.acerbi_szekely"; `segment = "alpha=<alpha>"`.
- Units: `loss`, `var`, `es` (T,) positive loss numbers; `simulate_null(rng)` returns one simulated loss path (T,) from the model's own predictive distributions; `statistic` the realised `Z1` or `Z2`; `p_value` the left-tail share of the `n_sim` simulated statistics (with the +1 correction);
  `extras = {"statistic_name": "Z2", "critical_5pct": ..., "critical_0_01pct": ..., "reference": {"yellow": -0.70, "red": -1.8}, "n_draws": n_sim}`.
- Light: by the simulated `p_value` against `alpha_amber` (5 percent) and `alpha_red` (0.01 percent, which needs at least 10,000 draws to resolve); `not_evaluated` when any `es` is NaN (the ES is undefined that day, for example a conditional EVT with `xi >= 1`) or the model forecasts no ES.
- Invariants: `Z1 = (1/N_T) sum X_t I_t / ES_t + 1`, `Z2 = sum X_t I_t / (T alpha ES_t) + 1`, `X_t = -loss_t`, `I_t = 1{loss_t > VaR_t}` (B.5); both have expectation 0 under H0 and are negative when risk is underestimated; the critical values are simulated per model (B.5: they
  are model dependent in principle); the values -0.70 (5 percent, yellow) and -1.8 (0.01 percent, red) for `T = 250`, `alpha = 2.5%` are a published reference point verified only through Moldenhauer and Pitera (arXiv 1709.01337, section 6) and are never a regulatory threshold
  (dossier 05 "What NOT to claim"). UNVERIFIED: the primary Acerbi and Szekely text (Risk, December 2014, gated) was not retrieved.
- Golden: (formula of B.5) `loss = [0, 0, 0, 0, 0.05]`, `var = 0.02` everywhere, `es = 0.03` everywhere, `alpha = 0.025`, `T = 5` gives `Z2 = -12.333333`.

The two statistics compare the loss beyond the value at risk with the forecast expected shortfall, and the critical values are simulated from a null law that the caller passes as `simulate_null` (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "Expected shortfall tests").

```math
Z_1=\frac1{N_T}\sum_{t=1}^{T}\frac{X_t\,\mathcal{I}_t}{\operatorname{ES}_t}+1,\qquad
Z_2=\sum_{t=1}^{T}\frac{X_t\,\mathcal{I}_t}{T\alpha\,\operatorname{ES}_t}+1.
```

Here $`X_t=-\ell_t`$ is the profit and loss, $`\mathcal{I}_t=\mathbf{1}\lbrace\ell_t\gt \mathrm{VaR}_t\rbrace`$ the exceedance indicator, $`N_T=\sum_t\mathcal{I}_t`$ the number of exceedances and $`\operatorname{ES}_t\gt 0`$ the forecast as a positive loss number; both statistics have expectation zero under the null and are negative when risk is underestimated. Mapping to the signature: $`\ell_t`$ is `loss[t]`, $`\mathrm{VaR}_t`$ is `var[t]`, $`\operatorname{ES}_t`$ is `es[t]`, $`\alpha`$ is `alpha`, $`T`$ is the common length, and $`Z_1`$ or $`Z_2`$ is the realised `statistic` chosen by the argument `statistic`. The null that the case C11 passes as `simulate_null` draws, on each day, a loss that exceeds the value at risk with probability $`\alpha`$ by an exponential excess whose mean is the gap between the expected shortfall and the value at risk:

```math
\ell^{sim}_t=\mathrm{VaR}_t+\mathcal{E}_t\,(\operatorname{ES}_t-\mathrm{VaR}_t)\ \text{ with probability }\alpha,\qquad\ell^{sim}_t=0\ \text{ otherwise},\qquad\mathcal{E}_t\sim\mathrm{Exp}(1).
```

Mapping: $`\ell^{sim}_t`$ is element `t` of the array returned by `simulate_null(rng)`, and the $`p`$-value is $`(1+\#\lbrace Z_{sim}\le Z\rbrace)/(n_{sim}+1)`$ with $`n_{sim}`$ the argument `n_sim`. The report states that the exponential shape (the generalised Pareto with shape zero) is an assumption and that a heavier true tail makes the critical values too narrow. The function itself accepts any callable; this null is the one the pipeline of the case supplies.

### `riskvalidation.validation.market.du_escanciano_unconditional`

```python
def du_escanciano_unconditional(pit: np.ndarray, alpha: float, model_id: str | None = None, alpha_amber: float = 0.10, alpha_red: float = 0.05) -> TestResult: ...
```

- Test: test_id = "market.du_escanciano_unconditional"; `segment = "alpha=<alpha>"`.
- Units: `pit` (T,) probability integral transforms `u_t = F_t(Y_t)` in [0, 1] from the forecast distributions; `statistic = U_ES`; `p_value` one-sided upper tail of N(0, 1); `n = T`.
- Light: by `p_value`; `not_evaluated` if the model gives no predictive distribution (`pit` all NaN) or `T < 2`.
- Invariants: `H_t = (1/alpha)(alpha - u_t) 1{u_t <= alpha}`, `E[H_t] = alpha/2`, `Var(H_t) = alpha (1/3 - alpha/4)` (derived in dossier 05 B.5 from `u ~ U(0, 1)`), `U_ES = sqrt(T)(mean(H) - alpha/2) / sqrt(alpha (1/3 - alpha/4))`, asymptotically N(0, 1)
  (Du and Escanciano 2017); D-5: a large positive `U_ES` means underestimated risk, so the p-value is one-sided (the dossier does not state the side); the plain asymptotic version ignores parameter estimation uncertainty, which the row's `notes` states (B.5).
- Golden: `alpha = 0.025`: `E[H] = 0.0125` and `Var(H) = 0.0081770833`; `pit = 0.5` for `T = 100` days gives `H = 0` and `statistic = -1.382327`.

The unconditional statistic standardises the mean of the cumulative violation $`H_t`$ by its mean and variance under a uniform probability integral transform (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "Expected shortfall tests").

```math
U_{ES}=\frac{\sqrt T\left(\bar H-\alpha/2\right)}{\sqrt{\alpha\left(1/3-\alpha/4\right)}}\;\overset{d}{\longrightarrow}\;N(0,1).
```

Here $`H_t=\frac1\alpha(\alpha-u_t)\mathbf{1}\lbrace u_t\le\alpha\rbrace`$ with $`u_t=F_t(Y_t)`$ the probability integral transform, and $`\bar H`$ the mean of $`H_t`$ over the $`T`$ days; under the null $`H_t`$ has mean $`\alpha/2`$ and variance $`\alpha(1/3-\alpha/4)`$. Mapping to the signature: $`u_t`$ is `pit[t]`, $`\alpha`$ is `alpha`, $`T`$ is `n` and `len(pit)`, and $`U_{ES}`$ is `statistic`. A large positive $`U_{ES}`$ means underestimated risk, so the $`p`$-value is the one-sided upper tail of $`N(0,1)`$ (decision D-5). The equation is the invariant `U_ES = sqrt(T)(mean(H) - alpha/2) / sqrt(alpha (1/3 - alpha/4))`.

### `riskvalidation.validation.market.du_escanciano_conditional`

```python
def du_escanciano_conditional(pit: np.ndarray, alpha: float, lags: int = 5, model_id: str | None = None, alpha_amber: float = 0.10, alpha_red: float = 0.05) -> TestResult: ...
```

- Test: test_id = "market.du_escanciano_conditional"; `segment = "alpha=<alpha>"`.
- Units: `pit` as above; `statistic = C_ES(m)`; `p_value` chi-square(`lags`); `n = T`; `extras = {"lags": lags}`.
- Light: by `p_value`; `not_evaluated` as the unconditional test, or `T <= lags`, or when `H - alpha/2` has zero spread.
- Invariants: `C_ES(m) = T sum_{j=1}^m rho_j^2`, the Box-Pierce statistic of the first `m` autocorrelations of `H_t - alpha/2` (B.5); nonnegative; asymptotically chi-square(`m`).
- Golden: a constant `H` series has zero spread and is `not_evaluated`; the 5 percent critical value is `chi2.ppf(0.95, m)` (3.841 for `m = 1`, 5.991 for `m = 2`).

The conditional statistic is the Box-Pierce sum of the squared sample autocorrelations of the cumulative violation (technical report, `11-market.tex`, same paragraph).

```math
C_{ES}(m)=T\sum_{j=1}^{m}\widehat\rho_j^{\,2}\;\overset{d}{\longrightarrow}\;\chi^2_m.
```

Here $`\widehat\rho_j`$ is the sample autocorrelation of $`H_t`$ at lag $`j`$. The page states it as the autocorrelation of $`H_t-\alpha/2`$, which is the same number because an autocorrelation is invariant to a shift of the series. Mapping to the signature: $`m`$ is `lags`, $`T`$ is `n`, $`H_t`$ is built from `pit` and `alpha` as for the unconditional test, and $`C_{ES}(m)`$ is `statistic` with the $`p`$-value from the chi-square law with `lags` degrees of freedom.

### `riskvalidation.validation.market.mcneil_frey_residual_test`

```python
def mcneil_frey_residual_test(loss: np.ndarray, var: np.ndarray, es: np.ndarray, sigma: np.ndarray, alpha: float, model_id: str | None = None, n_boot: int = 10000, seed: int = 0, alpha_amber: float = 0.10, alpha_red: float = 0.05) -> TestResult: ...
```

- Test: test_id = "market.mcneil_frey_residual_test"; `segment = "alpha=<alpha>"`.
- Units: positive loss numbers (T,), `sigma` (T,) the conditional volatility forecasts; `statistic` the mean of the exceedance residuals; `p_value` the one-sided bootstrap p-value of a zero mean; `n_events` the exceedance count.
- Light: by `p_value`; `not_evaluated` with fewer than 2 exceedances (D-8 reasoning: a bootstrap needs spread) or any NaN `es`.
- Invariants: on exceedance days `r_t = (L_t - ES_t) / sigma_t` should be i.i.d. with mean zero (B.5, McNeil and Frey 2000); same inputs and seed give the same p-value.
- Golden: the bootstrap resamples the exceedance residuals centred at their mean, with a +1 correction, and the p-value is the share of resampled means at or above the observed mean (a positive mean means the loss exceeds the ES, risk underestimated).
  Exceedance residuals `[1.0, 2.0, 3.0]` give `statistic = 2.0`; every centred resample mean is at most 1.0, so `p_value = 1/(n_boot + 1) = 0.00009999` for `n_boot = 10000`, any seed.

### `riskvalidation.validation.market.dynamic_quantile_test`

```python
def dynamic_quantile_test(hits: np.ndarray, var: np.ndarray, alpha: float, lags: int = 4, model_id: str | None = None, n_mc: int = 10000, seed: int = 0, alpha_amber: float = 0.10, alpha_red: float = 0.05) -> TestResult: ...
```

- Test: test_id = "market.dynamic_quantile_test"; `segment = "alpha=<alpha>"`.
- Units: as `caviar.dynamic_quantile_statistic`; `statistic` the DQ statistic; `p_value` a Monte Carlo p-value (Dufour form, as `duration_test`): `n_mc` simulated Bernoulli(`alpha`) hit series with the same `var` column, the share of simulated statistics at or above the observed one with the +1 correction; `extras["p_value_asymptotic"]` the chi-square p-value; `n = T`.
- Light: by `p_value`; `not_evaluated` when `T <= lags + 2`.
- Invariants: the statistic is that of `caviar.dynamic_quantile_statistic`; the light uses the Monte Carlo `p_value`. Size requirement: on correct forecasts (i.i.d. Bernoulli(`alpha`) hits and a random VaR column) the rejection rate of the
  light's red threshold at 5 percent must be near nominal, between 0.03 and 0.07 with at least 2000 replications, at (0.01, T = 250), (0.025, T = 250) and (0.01, T = 750); the engine's size tests cover those three configurations. Same inputs and seed give the same p-value.
- Golden: none (a Monte Carlo p-value); the size requirement above is the test.

The statistic is the quadratic form displayed under `riskvalidation.market.caviar.dynamic_quantile_statistic` (technical report, `11-market.tex`, subsection "Back-tests of value at risk and expected shortfall", subsubsection "Coverage, independence and duration"), with the same symbols and the same mapping to `hits`, `var`, `alpha` and `lags`; the report reads the light from a Monte Carlo $`p`$-value of the same form as the duration test, because the asymptotic law is poor with sparse hits.

### `riskvalidation.validation.market.pla_test`

```python
def pla_test(hpl: np.ndarray, rtpl: np.ndarray, model_id: str | None = None) -> TestResult: ...
```

- Test: test_id = "market.pla_test"; `segment = null`.
- Units: 250 daily values as decimals of the desk notional; `statistic` the Spearman correlation; `metric` the KS statistic; `p_value` null (MAR32.42 zones are defined on the statistics); `n = 250`; `extras = {"zone": zone, "thresholds": {"spearman_green": 0.80, "spearman_red": 0.70, "ks_green": 0.09, "ks_red": 0.12}}`.
- Light: the zone of `pla_zone` (green, amber, red); `not_evaluated` unless both series have exactly 250 finite observations and nonzero spread. `alpha_amber` and `alpha_red` are null.
- Invariants: `statistic = pla_spearman(hpl, rtpl)`, `metric = pla_ks(hpl, rtpl)`, `light = pla_zone(statistic, metric)` (MAR32.36 to MAR32.42); red means the desk is ineligible for the IMA and amber triggers the capital surcharge (MAR32.43, MAR32.44).
- Golden: the zone boundaries 0.80 and 0.70 for Spearman and 0.09 and 0.12 for KS of `pla_zone`; identical series give `statistic = 1.0`, `metric = 0.0`, green.

### `riskvalidation.validation.market.desk_backtest`

```python
def desk_backtest(loss: np.ndarray, var: np.ndarray, alpha: float, model_id: str | None = None, basis: str = "HPL") -> TestResult: ...
```

- Test: test_id = "market.desk_backtest"; `segment = "alpha=<alpha>"`.
- Units: positive loss numbers (250,) of the desk on `basis` in `{"HPL", "APL"}` against the desk VaR at 99 or 97.5 percent; `statistic` the exception count; `metric` the limit (`desk_exception_limit`); `p_value` null; `n = 250`; `n_events` the count; `extras = {"basis": basis}`.
- Light: red when the count exceeds the limit (more than 12 at 0.01, more than 30 at 0.025; MAR32.18 to MAR32.19), otherwise green; there is no amber (the dossier states one limit); `not_evaluated` with fewer than 250 days.
- Invariants: `statistic = desk_exceptions(loss, var)`; `metric = desk_exception_limit(alpha)`; the light is monotone in the count. A C13 aggregate over replications is built by the bake from per-replication rows and is not a function of the engine.
- Golden: 12 exceptions at `alpha = 0.01` is green and 13 is red; 30 at `alpha = 0.025` is green and 31 is red.

## Open items for U8-E and the integrator

- UNVERIFIED details to read at the primary source before transcription: the age-weighted HS interpolation and ES rule (Boudoukh et al. 1998), the `(y)^-` convention and the Taylor (2019) ALD ES extension of CAViaR, the DQ regressor set, the GAS-FZ recursions (Patton, Ziegel and Chen 2019),
  the Weibull form of the duration test (Christoffersen and Pelletier 2004), the McNeil-Frey threshold fraction, the Zangari origin of Cornish-Fisher VaR, the primary Acerbi and Szekely text, and whether the desk test counts a missing value as an exception.
- Contract decisions D-1 to D-10 above (D-1 the exact two-sided p-value, D-2 the Bartlett HAC kernel, D-3 the empirical VaR and ES of a sample, D-4 FHS without resampling, D-5 the one-sided Du-Escanciano p-value, D-6 the Cornish-Fisher validity domain, D-7 the independence test at no exceedance, D-8 the minimum exceedances of the duration and McNeil-Frey tests, D-9 the ES of the age-weighted HS as the tail integral of the corrected quantile function, D-10 the two-step estimation of the Taylor ES-CAViaR as implemented at the reviewed engine head) are the integrator's to amend before U8-E starts.
- Acceptance check of U8-P1 and U8-P2 (review F14): CI runs no pytest (ADR-0074), so the producer checks of `tests/contracts_u8/producer_checks.py` (leakage, span, window dates, counts, recomputed statistics, the variant id) run only in a local
  pytest run; `pytest tests/contracts_u8` green on the committed documents of `data/derived/C11` and `C13` is an acceptance check of those two units.
- The calm 2004-06 window is the control window (decision D4): its asset class is `mixed`, with the same portfolio composition as the mixed 2023 window (equity, rates and FX), and the schemas bind it as they bind the other five.
