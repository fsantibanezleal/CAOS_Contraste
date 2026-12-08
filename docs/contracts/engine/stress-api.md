# Engine stress API contract: `engine-stress-api` 2.2.0

Owner: U13-S (unit sizing `plans/contraste/units/U13-sizing.md`, CAOS_MANAGE). Implemented by U13-E2 in `riskvalidation.stress` and
`riskvalidation.validation.stress` (repository CAOS_RiskValidation, released with the one engine tag of batch 3, R1 of the sizing); called
by the C18 bake (U13-P1). The tests of every function are written by U13-E2 against this file: a function exists with exactly the
signature below, and each golden value or invariant is a test. Changing a signature, a unit or a golden value is a breaking change (a new
major version of this contract). Sources: dossier 05 (the market, counterparty, balance-sheet, liquidity, operational risk and stress methods dossier of 2026-10-04, in the coordination repository, H.1
the three-layer architecture, H.2 scenario generation, H.4 the EBA 2025 test, H.5 reverse stress, H.7 what validators test), dossier 04 (I.1
to I.2, the satellites and the conditional PD), dossier 03 (B.2, B.4, the Annex 3 rows, G.4 the Chilean capital stack, H.2 the P2G proxy, M the
Santander Chile capital figures), dossier 01 (J.4 the reverse stress formulation), the U13 research addendum
(`wip/contraste/u13-research-addendum-2026-10-18.md`, F6 the EBA note, F7 the Annex 3 form, F8 the NGFS variables) and the unit sizing
decisions Q5 to Q13, E2 to E5.

Where the mathematics is derived: the equations of this page are transcribed from the technical report of the product (`manuscripts/contraste-technical-report/sections/`). The subsection "Macro satellites and the scenario chain to capital" of `15-aggregation-stress.tex` holds the satellite, its probit link, the least squares estimates, the transposition of a published path, the capital path and the back-cast statistics; the subsection "Vector autoregression conditional forecasts and growth-at-risk quantile satellites" of the same file holds the vector autoregression, its conditional forecast and the growth-at-risk quantile regressions and skewed Student $`t`$ density. The subsection "Replication of the Federal Reserve supervisory credit-loss models" of the same file states that the replication is not part of the engine, which agrees with the Scope paragraph above: this page has no supervisory function, so the three equations of that subsection (the expected loss with its default probability regression and loss rate, the loss given default with the exposure at default, and the acceptance tolerance) are not owed here. The case page already carries the same equations with their results; each function section below adds the mapping from the symbols of the equation to the parameters and the return of the function. A function with no labelled equation in the report (the link inverse, the conversion of a deviation to a level, the reversion to the baseline, the vintage check, the plan of the capital years, the pre-provision net revenue row, the internal capital target, the Chilean stack, the proxy of the Pillar 2 guidance, the Annex 3 summary, the static balance sheet, the reverse stress and its plausibility, the fit of the skewed density, and the validation tests other than the back-cast) carries none here.

Scope. Decision E1 of the sizing (2026-10-19) keeps C19 (supervisory stress model replication) planned: no Federal Reserve portfolio type is
replicable from the public record, so `riskvalidation/stress/supervisory.py` is void, this contract has no supervisory function and no
supervisory replication test, and BL-081 revisits it. The engine computes; it states no compliance claim. The formal statement of the
reverse stress and the P2G proxy are Contraste's, not regulatory text. Every constant and golden value is transcribed from the source on its
line or computed from a formula stated on its line and labelled as computed; an item a source marks UNVERIFIED is marked UNVERIFIED here.

Version history: 1.0.0, the first contract; 2.0.0 after the U13-E2 review and fix round (U13 decisions Z6 to Z9): `InternalTarget` carries `p2r` and the Annex 3 rows 7, 7.2 and 8 read it; `annex3_summary` refuses an RWA that differs from the plan's; the `not_evaluated` rows carry `model_id` and `segment`; the goldens of `satellite_backcast` and `bottom_up_vs_top_down` corrected to agree with their own light rules (a changed golden is breaking by this contract's rule); AT1 and T2 constant in every case of `capital_plan`. 2.1.0 (E1-c4, 2026-12-06) adds the sections of the Minnesota Bayesian vector autoregression the C18 stress rungs call, `scenario_models.bvar_posterior` and its record `BvarPosterior`, with signature, units, invariants with every refusal, a golden recomputed through the pinned engine (riskvalidation 1.5.1) and its equation with its source; no existing section changes. 2.2.0 (1.03.001, 2026-12-08) adds the module `stress.panel_quantile` the C18 Chilean document calls: `fit_panel_quantile`, `panel_quantile_bootstrap`, `project_panel_quantiles` and their three records `PanelQuantileFit`, `PanelQuantileBootstrap` and `PanelQuantileProjection`, each with signature or fields, units, invariants with every refusal and a golden recomputed through the pinned engine (riskvalidation 1.5.1); no existing section changes.

## Conventions (all functions)

- Arrays are `numpy.ndarray` of `float64`. Shapes: `T` quarters of history, `H` projected quarters (12 in C18), `P` regressors, `K` factors,
  `Y` years (3 in C18). Money is a float in one currency (CLP millions in C18) and never converted by the engine. Rates, ratios and
  probabilities are decimals; a path keeps the unit of its source (percent for the Federal Reserve and EBA paths) and says so.
- Quarters are ISO dates of the quarter end (`"2019-12-31"`); a window is explicit (`start`, `end`), never implied by the data. The engine
  hard-codes no sample end: the product's contract refuses a fit window that reaches 2020 (C18 schemas) and the back-cast test refuses a
  window that overlaps the episode it predicts.
- Randomness: a function that draws or starts a search takes an integer `seed` and uses `numpy.random.Generator(numpy.random.PCG64(seed))`.
  No function reads global state, the clock or the environment; inputs are never mutated.
- Dataclasses are frozen. A function that cannot compute a value raises `ValueError` with the reason; a validation function returns a
  `not_evaluated` row with its reason in `notes` and `statistic`, `p_value` and `metric` all null, carrying `model_id` and `segment` as the evaluated rows do (2.0.0). Nothing returns a placeholder number.
- A validation function returns one `TestResult` of `riskvalidation` (`core/result.py`), serialised by `TestResult.to_dict()` into a row that
  validates against `common/test-result` (`docs/contracts/schemas/common/test-result.schema.json`); the parameters of a light rule that are not
  alphas travel in `extras["thresholds"]` beside `alpha_amber` and `alpha_red` (null here). The thresholds are policy parameters proposed by
  this contract (conventions of the case, none regulatory). All take `model_id` and `segment` last.
- Static balance sheet (decision E4; EBA Methodological Note 2025-01-20, F6 of the addendum): para 33 (p.18) assets and liabilities that mature or
  amortise within the horizon are replaced with similar instruments, no workout or cure of S3 assets, no capital measures taken after the
  reference date; para 34 (p.18) the same business mix and model; para 90 (p.36) S3 exposures are not replaced, new S3 exposures move into the
  stock of S3 keeping the total constant, no cures, charge-offs or write-offs within the three years; para 91 (p.36) the initial residual maturity
  is kept; para 92 (p.37) a constant balance sheet for impairments; para 24 (p.16) year-end starting figures and a three-year horizon. Para 133 (reversion of the
  adverse parameters linearly over six years after the horizon; the paragraph number 132 is UNVERIFIED in the record) matters only if a bake extends
  beyond three years; C18 does not.

## Reused engine functions

Reused unchanged from the engine (R13 of the sizing); this contract names them and never restates them.

| Function | Used by |
|---|---|
| `riskvalidation.engines.vasicek.conditional_pd`, `riskvalidation.engines.vasicek.implied_factor` | the conditional PD under a scenario and the implied systematic factor (04 l.819-827); the probit link of a satellite is the Vasicek-consistent choice (04 l.785-795) |
| `riskvalidation.provisions.term_structure.ttc_to_pit`, `riskvalidation.provisions.term_structure.implied_z` | the through-the-cycle to point-in-time map of a rate path |
| `riskvalidation.irrbb.eve_nii` | the IRRBB side of the capital engine (the C15 dynamic NII behind the PPNR row) |
| `riskvalidation.core.result.TestResult` | every validation function |

## Module `riskvalidation/stress/satellites.py`

The satellite of a default or loss rate, `g(DR_t) = alpha + sum_k phi_k g(DR_(t-k)) + sum_l beta_l' X_(t-l) + eps`, with `g` the probit
(Vasicek-consistent) or the logit, fitted by OLS in NumPy with standard errors and an explicit sample window (04 l.785-795). Regressors are the
agency series only (decision Q7).

### `riskvalidation.stress.satellites.link`

```python
def link(name: str, p: np.ndarray) -> np.ndarray: ...
```

- Units: `name` in `"probit"`, `"logit"`, `"identity"`; `p` rates; returns the link value. `probit`: `Phi^-1(p)`; `logit`: `ln(p / (1 - p))`; `identity`: `p`, the linear form of the Federal Reserve's own PD regression (05 l.399), for the segments whose rate is zero or negative in some quarters (net recoveries: commercial and residential real estate in the Board's table).
- Golden: `link("probit", 0.5) = 0.0`; `link("logit", 0.2) = -1.3863` (computed, `ln 0.25`); `link("identity", -0.0003) = -0.0003`.
- Invariants: strictly increasing; `ValueError` for a probit or logit `p` outside `(0, 1)` (a non-positive rate: use the identity link) and for an unknown name; the identity link takes any finite `p`.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on macro satellites). The probit link is the choice consistent with the one-factor asymptotic model: with asset correlation $`\rho`$, a through-the-cycle default probability $`\bar p`$ and a systematic factor $`Z_t`$, the default rate of a large portfolio equals the conditional default probability of a name, so that:

```math
\Phi^{-1}(\mathrm{DR}_t)=\frac{\Phi^{-1}(\bar p)-\sqrt{\rho}\,Z_t}{\sqrt{1-\rho}}
```

which is a linear function of the latent credit cycle $`Z_t`$; regressing the probit of the rate on macroeconomic variables is therefore a regression of the cycle on them. Mapping to the signature: $`\mathrm{DR}_t`$ is `p`, $`\Phi^{-1}`$ is `link("probit", p)`, and the left side is the result. The parameters $`\rho`$ and $`\bar p`$ and the factor $`Z_t`$ are not parameters of `link`: they are those of the reused `engines.vasicek.conditional_pd` and `implied_factor` (the probit round trip DR to Z to DR of the Invariants of `inverse_link`). The identity link is the linear form of the Federal Reserve's own default probability regression, used for the segments whose rate is zero or negative in some quarters.

### `riskvalidation.stress.satellites.inverse_link`

```python
def inverse_link(name: str, x: np.ndarray) -> np.ndarray: ...
```

- Units: link values; returns rates in `(0, 1)` for the probit and logit, and the value itself (signed) for the identity.
- Golden: `inverse_link("probit", 1.6449) = 0.9500` (to `5e-5`); `inverse_link("logit", -1.3863) = 0.2000`; `inverse_link("identity", -0.0003) = -0.0003`.
- Invariants: `inverse_link(name, link(name, p)) = p` to `1e-12` (the probit round trip DR to Z to DR of 04 l.791-793).

### `riskvalidation.stress.satellites.SatelliteFit`

```python
@dataclass(frozen=True)
class SatelliteFit:
    link: str
    window_start: str            # ISO quarter end
    window_end: str
    n_obs: int
    ar_order: int
    regressor_names: tuple[str, ...]
    lags: tuple[int, ...]
    coefficient_names: tuple[str, ...]   # "intercept", "ar_1".., "<regressor>_lag<k>"
    estimates: tuple[float, ...]
    std_errors: tuple[float, ...]
    r_squared: float
    residual_sd: float
```

- Units: dimensionless on the link scale; the window as ISO dates. `link` is the link the segment was fitted with: `identity` for commercial and residential real estate, whose windows start at 1991Q1 (the Board's table is missing both series from 1985Q1 to 1990Q4) and hold non-positive quarters (13 and 6 in 1991Q1 to 2019Q4); `probit` for the others, whose windows start 1985Q1. The document records `non_positive_quarters_in_window` beside the link.
- Invariants: maps onto the models document `fit.satellites[*]` (`link`, `sample_window`, `ar_order`, `n_obs`, `regressors`, `coefficients` with `name`, `estimate`, `std_error`, `fit_statistics`); `n_obs` is the number of quarters of the window less the largest lag (`max(ar_order, lags)`), the check of `semantics.py`.

### `riskvalidation.stress.satellites.fit_satellite`

```python
def fit_satellite(rates: np.ndarray, regressors: np.ndarray, regressor_names: Sequence[str], lags: Sequence[int], ar_order: int, link_name: str,
                  quarters: Sequence[str], window_start: str, window_end: str) -> SatelliteFit: ...
```

- Units: `rates` (T,) signed decimals (in `(0, 1)` for the probit and logit; net recoveries make a rate zero or negative and need the identity link), `regressors` (T, P) in the unit of each series, `quarters` (T,) ISO quarter ends, ascending and contiguous. OLS by `numpy.linalg.lstsq` on the observations of the window, with classical standard errors `sqrt(diag(s^2 (X'X)^-1))`.
- Golden (identity): `link_name = "identity"`, `rates = (-0.002, 0.0, 0.002, 0.004)`, `ar_order = 0`, one regressor `x = (0, 1, 2, 3)`: estimates `(-0.002, 0.002)`, `r_squared = 1.0`; the same rates with `link_name = "probit"` raise `ValueError` (net recoveries, non-positive).
- Golden: an exact line, `link(rate) = 1 + 2 x` with `ar_order = 0` and one regressor at lag 0 over four quarters `x = (0, 1, 2, 3)`: estimates `(1.0, 2.0)`, standard errors `(0.0, 0.0)`, `r_squared = 1.0`; the estimates equal `numpy.linalg.lstsq` to `1e-10`.
- Invariants: only quarters inside `[window_start, window_end]` enter; `ValueError` for a window outside the data, a gap in `quarters` (a missing quarter inside the window is never filled; one outside it is out of the window), a probit or logit fit on a non-positive rate (the reason reads "a probit or logit fit on a non-positive rate: the link needs a rate in (0, 1); use the identity link"), a probit or logit rate of 1 or more, a regressor name outside the agency list (`real_gdp_growth`, `unemployment_rate`, `cpi_inflation`, `treasury_3m`, `treasury_5y`, `treasury_10y`, `mortgage_rate`, `prime_rate`: the BBB corporate yield and the third-party index levels are not read, decision Q7), fewer observations than coefficients; `r_squared` in `[0, 1]`.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on macro satellites). The satellite of a segment default or loss rate $`\mathrm{DR}_t`$ is the autoregressive distributed-lag form, estimated by ordinary least squares on an explicit window with the ordinary (non-robust) least-squares standard errors:

```math
g(\mathrm{DR}_{t})=\alpha+\sum_{k=1}^{p}\phi_k\,g(\mathrm{DR}_{t-k})+\sum_{l=0}^{q}\beta_l^{\top}X_{t-l}+\varepsilon_t
```

```math
\hat\beta=\arg\min_{\beta}\Vert y-X\beta\Vert^{2},\qquad
s^{2}=\frac{\Vert y-X\hat\beta\Vert^{2}}{n-k},\qquad
\widehat{\mathrm{se}}(\hat\beta_j)=\sqrt{s^{2}\bigl[(X^{\top}X)^{-1}\bigr]_{jj}}
```

where $`g`$ is a link function (probit $`\Phi^{-1}`$, logit or identity), $`\alpha`$ is the intercept, $`\phi_k`$ are the autoregressive coefficients of order $`p`$, $`X_t`$ is the vector of macroeconomic regressors with distributed-lag coefficients $`\beta_l`$ up to lag $`q`$, $`\varepsilon_t`$ is the error, $`y`$ is the vector of link values, $`X`$ the design matrix with an intercept, the lags and the regressors, $`n`$ the number of observations of the window after the largest lag and $`k`$ the number of coefficients. The report states that the form is generic in the family of macroeconomic credit risk models and is not an equation of either paper it cites. Mapping to the signature: $`g`$ is `link_name`, $`\mathrm{DR}_t`$ is `rates` (taken through the link), $`p`$ is `ar_order`, the regressors $`X_t`$ are `regressors` with the names `regressor_names` and the lags `lags`, $`\alpha`$ is the coefficient `intercept`, $`\phi_k`$ are `ar_1` and following, $`\beta_l`$ are `<regressor>_lag<l>`, $`\hat\beta`$ is `estimates`, $`\widehat{\mathrm{se}}`$ is `std_errors`, $`n`$ is `n_obs`, $`k`$ is the length of `coefficient_names`, and the window is `window_start` to `window_end`. The code-span formula `sqrt(diag(s^2 (X'X)^-1))` is the same estimator. `residual_sd` is $`s`$ of the equation, with the divisor $`n-k`$.

### `riskvalidation.stress.satellites.SatelliteProjection`

```python
@dataclass(frozen=True)
class SatelliteProjection:
    link_values: np.ndarray    # (H,)
    rates: np.ndarray          # (H,) in (0, 1)
```

- Units: link scale and decimal rates; `rates` are signed on the identity link and may be non-positive, read as net recoveries.
- Invariants: `rates = inverse_link(link, link_values)`; maps onto the variant block `outputs.satellites.fed_loan_types[*].quarters[*]` (`rate`, `link_value`).

### `riskvalidation.stress.satellites.project_scenario`

```python
def project_scenario(fit: SatelliteFit, last_link_values: np.ndarray, regressor_history: np.ndarray, regressor_path: np.ndarray) -> SatelliteProjection: ...
```

- Units: `last_link_values` (ar_order,) the last observed link values, most recent last; `regressor_history` (max lag, P) the last observed regressors; `regressor_path` (H, P) the transposed scenario path. The recursion plugs the path and recovers `DR_t` (04 l.785-795).
- Golden (computed): `alpha = 0`, `phi_1 = 0.5`, one regressor at lag 0 with `beta = 0.1`, last link value `1.0`, path `(2.0, 2.0)`: link values `(0.7, 0.55)` and probit rates `(0.758036, 0.708840)`.
- Invariants: monotone in the path: a regressor path that is weakly higher everywhere gives weakly higher link values when every `beta >= 0`; `ValueError` for shapes that do not match the fit; the conditional PD under a scenario and the implied factor are the reused `engines.vasicek` functions, not rewritten here.

Mathematics (the same equation as `fit_satellite`, run forward). The projection plugs the transposed scenario path into the fitted equation, quarter by quarter, with the fitted coefficients and no error term, and recovers the rate through the inverse link. Mapping to the signature: $`g(\mathrm{DR}_{t-k})`$ of the first quarters are `last_link_values`, $`X_{t-l}`$ before the jump-off are `regressor_history` and the later ones are `regressor_path`, the coefficients are those of `fit`, and $`g^{-1}`$ of the projected link value is the `rates` of the result. The golden above is this recursion: $`0.5\cdot1.0+0.1\cdot2.0=0.7`$, then $`0.5\cdot0.7+0.1\cdot2.0=0.55`$.

## Module `riskvalidation/stress/paths.py`

Scenario path handling: the shape of a published path (its change from its jump-off) transposed onto the last observed value, reversion to the baseline after the published horizon, annual to quarterly conversion, deviation paths, and the check that a path's vintage does not postdate the observation date (SDD l.169). The engine form of the rule `cases/c06/macro.py` applies in the product (R14); its migration to this function is BL-079, and the engine test compares the two on C06's committed history.

### `riskvalidation.stress.paths.transpose_path`

```python
def transpose_path(levels: np.ndarray, source_jump_off: float, target_value: float, n: int) -> np.ndarray: ...
```

- Units: any unit of the path (percent for Federal Reserve paths); `n` the number of periods returned. `target_value + (levels - source_jump_off)` for the first `n` periods, periods aligned by their distance from the jump-off (decision Q6).
- Golden: `levels = (6, 8, 10)`, `source_jump_off = 5`, `target_value = 3`, `n = 3`: `[4.0, 6.0, 8.0]`.
- Invariants: the first difference of the result equals that of the source; `ValueError` for `n` above the length of `levels` (extend with `revert_to_baseline`).
- A level path of a growth regressor (the NGFS GDP level, `baseline-times-percent-deviation`): the transposed quarters of year `y` all carry that year's growth in percent, `(level_y / level_(y-1) - 1) * 100`, with `level_0` the source jump-off level; `semantics.py` `violations` checks it.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on macro satellites). A scenario published after the model's reporting date cannot be used as if it were known then, so the shape of the published path, its change from its own jump-off, is transposed onto the last observed value of the same series, with the periods aligned by their distance from the jump-off:

```math
x^{\mathrm{target}}_{k}=x^{\mathrm{target}}_{0}+\bigl(L_{k}-L_{0}\bigr)
```

where $`L_k`$ is the published level in period $`k`$ after the jump-off $`L_0`$ and $`x^{\mathrm{target}}_{0}`$ is the last observed value. Mapping to the signature: $`L_k`$ is `levels`, $`L_0`$ is `source_jump_off`, $`x^{\mathrm{target}}_{0}`$ is `target_value` and the first `n` values of $`x^{\mathrm{target}}_{k}`$ are the result. The golden above is this equation: $`3+(6-5)`$, $`3+(8-5)`$, $`3+(10-5)`$.

### `riskvalidation.stress.paths.revert_to_baseline`

```python
def revert_to_baseline(path: np.ndarray, baseline_tail: float, n: int, reversion_quarters: int) -> np.ndarray: ...
```

- Units: as the path; `n >= len(path)`. Past the published horizon the path reverts linearly to the baseline tail: for `k > len(path)`, `w = min(1, (k - len(path)) / reversion_quarters)` and `value = path[-1] + w (baseline_tail - path[-1])`. `REVERSION_QUARTERS = 12` is the product convention of `cases/c06/macro.py` (a convention, not a source value); it is the models field `capital_engine.reversion_quarters`. The EBA note reverts the adverse parameters over six years after the horizon (para 133, UNVERIFIED paragraph number), a different rule that C18 does not need within three years.
- Golden: `path = (8.0,)`, `baseline_tail = 5.0`, `n = 14`, `reversion_quarters = 12`: the values at `k - len(path) = 1, 6, 12, 13` are `[7.75, 6.5, 5.0, 5.0]`.
- Invariants: the first `len(path)` values are unchanged; reaches the baseline tail at `k - len(path) = reversion_quarters` and stays; `ValueError` for `reversion_quarters < 1`.

### `riskvalidation.stress.paths.annual_to_quarterly`

```python
def annual_to_quarterly(year_end_levels: np.ndarray, jump_off_level: float) -> np.ndarray: ...
```

- Units: any; returns `4 * len(year_end_levels)` values. Quarter `k` (1 to 4) of year `y` is `prev + (cur - prev) k / 4`, the year-end levels joined linearly from the jump-off level; the fourth quarter equals the year-end level. Whether the EBA workbook values are year averages or year-end values is UNVERIFIED in the research record (F6); this contract treats them as year-end levels and the bake states it.
- Golden: `year_end_levels = (6, 8)`, `jump_off_level = 4`: `[4.5, 5.0, 5.5, 6.0, 6.5, 7.0, 7.5, 8.0]`.
- Invariants: every year-end value is reproduced exactly; the result is piecewise linear.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on macro satellites). An annual path is joined linearly to quarterly values:

```math
x_{y,k}=x_{y-1}+(x_{y}-x_{y-1})\frac{k}{4}
```

where $`x_{y,k}`$ is quarter $`k`$ of year $`y`$ from the year-end levels $`x_{y-1}`$ and $`x_y`$. Mapping to the signature: $`x_y`$ is `year_end_levels[y - 1]`, $`x_0`$ is `jump_off_level`, $`k`$ runs from 1 to 4 and $`x_{y,k}`$ is the element `4 (y - 1) + k - 1` of the result. The code-span rule `prev + (cur - prev) k / 4` is the same equation.

### `riskvalidation.stress.paths.level_from_deviation`

```python
def level_from_deviation(baseline: np.ndarray, deviation: np.ndarray, kind: str) -> np.ndarray: ...
```

- Units: `kind` in `"plus"` (a level in the unit of the baseline plus an absolute deviation) and `"percent"` (the baseline times `1 + deviation / 100`). NGFS scenario runs hold deviations from the Baseline run (F8), so a level is the baseline plus the deviation (rates, unemployment) or the baseline times the percent difference (GDP).
- Golden: NGFS Delayed transition, United States, 2031 unemployment: baseline `4.442` plus deviation `0.106` is `4.548`; a GDP baseline `26000.0` with a percent difference of `-4.239` is `24897.86` (computed; the 2031 baseline GDP level is a fixture value, the record gives 25481.079 for 2030 only).
- Invariants: shapes must match; `ValueError` for an unknown `kind`.

### `riskvalidation.stress.paths.check_vintage`

```python
def check_vintage(vintage_date: str, observation_date: str) -> None: ...
```

- Units: ISO dates. Rejects a path whose vintage postdates the model's observation date (SDD l.169, the `macro_path` family rule).
- Golden: `("2026-02-04", "2026-08-31")` returns `None`; `("2027-01-01", "2026-08-31")` raises `ValueError`.
- Invariants: equal dates pass.

## Module `riskvalidation/stress/capital.py`

The capital engine of H.1 layer 3 on a static balance sheet under the EBA rules of the conventions (05 l.384, l.408, l.422); the three-year IAPE projection for the base, the stress without mitigation and the stress with mitigation, and the deficit (03 l.197-206); the internal capital target `OI >= 8% + c_DSIB + c_P2 + c_CCoB + c_CCyB + c_d` of RWA (03 l.152-169) with its headroom; the Chilean capital stack (03 l.911-920); the P2G proxy, a Contraste approximation (03 l.1001-1005); the rows of the Annex 3 summary (03 l.232-241; F7). The revenue side (decision Q10): the headline CET1 path is loss-only depletion (CET1 at the jump-off less the cumulative stressed losses, no invented revenue) and a labelled row adds PPNR from the C15 dynamic NII plus a stated constant fee and cost ratio.

### `riskvalidation.stress.capital.cet1_path_loss_only`

```python
def cet1_path_loss_only(cet1_0: float, losses: Sequence[float]) -> np.ndarray: ...
```

- Units: money; `losses` (Y,) the losses of each year, not negative; returns (Y,) CET1 at each year end.
- Golden: RWA 100, `cet1_0 = 11.0` (11 percent), `losses = (1.0, 2.0, 1.5)`: `[10.0, 8.0, 6.5]`, ratios `(0.10, 0.08, 0.065)` (hand-computed).
- Invariants: nonincreasing; the last value is `cet1_0 - sum(losses)`; `ValueError` for a negative loss.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on macro satellites). The projected losses are turned into the capital path and the capital ratio on a static balance sheet:

```math
\mathrm{CET1}_y=\mathrm{CET1}_0-\sum_{j\le y}\ell_j,\qquad
\frac{\mathrm{CET1}_y}{\mathrm{RWA}}
```

where $`\mathrm{RWA}`$ is constant on the static balance sheet. The loss-only path credits no revenue: it is a depletion, not a forecast of capital. Mapping to the signature: $`\mathrm{CET1}_0`$ is `cet1_0`, $`\ell_j`$ is `losses[j - 1]`, $`\mathrm{CET1}_y`$ is the element `y - 1` of the result, and the ratio is formed by the caller, with the same RWA in every year. The loss $`\ell_y=\sum_{c}E_c\,\bar r_{c,y}+\mathrm{EL}^{\mathrm{mkt}}+\mathrm{EL}^{\mathrm{op}}`$ of the same equation in the report is built by the caller from the projected rates of `project_scenario` and the class map of the case, and is no function of this page.

### `riskvalidation.stress.capital.PpnrRow`

```python
@dataclass(frozen=True)
class PpnrRow:
    nii: float
    fee_income: float
    operating_cost: float
    ppnr: float
```

- Units: money.
- Invariants: `fee_income = fee_ratio * nii`; `operating_cost = cost_ratio * (nii + fee_income)`; `ppnr = nii + fee_income - operating_cost`; maps onto the document row `headline_cet1.ppnr.rows[*]`.

### `riskvalidation.stress.capital.ppnr_row`

```python
def ppnr_row(nii: float, fee_ratio: float, cost_ratio: float) -> PpnrRow: ...
```

- Units: `nii` money; `fee_ratio` fee income over NII, `cost_ratio` operating cost over (NII + fee income), both decimals in `[0, 1]`, named parameters labelled assumptions of the case (decision Q10); the definitions of the two ratios are this contract's proposal (the Federal Reserve's efficiency-ratio element of the 2026 PPNR suite, 05 H.3, is the precedent for a cost ratio; the dossiers give no model for PPNR, 05 l.402).
- Golden (computed): `nii = 660000`, `fee_ratio = 0.25`, `cost_ratio = 0.55`: `fee_income = 165000`, `operating_cost = 453750`, `ppnr = 371250`.
- Invariants: `ValueError` for a ratio outside `[0, 1]`; PPNR is a labelled row and never the headline.

### `riskvalidation.stress.capital.InternalTarget`

```python
@dataclass(frozen=True)
class InternalTarget:
    min_pe: float      # 0.08
    c_dsib: float
    c_p2: float
    c_ccob: float
    c_ccyb: float
    c_d: float
    oi: float
    p2r: float = 0.0   # the art. 66 quinquies requirement (2.0.0)
```

- Units: shares of RWA (decimals).
- Invariants: `oi = min_pe + c_dsib + c_p2 + c_ccob + c_ccyb + c_d`; maps onto the document block `internal_capital_target`. `p2r` is the CMF's art. 66 quinquies requirement, the field the 4 percent cap binds (decision W3), stored by `internal_capital_target`; the Annex 3 rows 7, 7.2 and 8 read it, never `c_p2` (2.0.0, U13 decision Z7).

### `riskvalidation.stress.capital.internal_capital_target`

```python
def internal_capital_target(c_dsib: float, c_p2: float, c_ccob: float, c_ccyb: float, c_d: float, p2r: float = 0.0) -> InternalTarget: ...
```

- Units: shares of RWA; `p2r` the art. 66 quinquies requirement (the floor of `c_p2`: `c_P2,bank >= c_66 quinquies`, 03 l.152-169). `c_p2` and `c_d` are labelled assumptions of the case (decision Q4); `c_d` may be zero (03 B.2: "podria ser nula").
- Golden (Santander Chile 2025-12-31 ratios, dossier 03 l.1324-1328, Ch\$ million: CET1 `4,601,923` of RWA `41,715,467`, effective equity `7,047,321`; Pillar 2 `52,144`, so `0.125` percent of RWA, countercyclical `0.50`, systemic `1.50`, conservation `2.50` percent; computed, Contraste arithmetic and not a reported figure): `c_dsib = 0.015`, `c_p2 = 0.00125`, `c_ccob = 0.025`, `c_ccyb = 0.005`, `c_d = 0.0` give `oi = 0.12625`; the effective-equity ratio is `0.168938`, so the headroom (Annex 3 row 12, `1.1 - 5`) is `0.042688`.
- Invariants: `ValueError` for a negative component, `c_p2 < p2r`, or `p2r` above the 4 percent cap of RWA (03 l.52, l.253-254: the cap bounds the CMF's art. 66 quinquies requirement): the cap is `0.04 * 41,715,467 = 1,668,618.68` in the Santander figures, above the `52,144` Pillar 2 requirement. `c_p2` is the bank's own estimate, at least `p2r` (03 l.156-163), and `c_p2` has no cap.

### `riskvalidation.stress.capital.chilean_cet1_stack`

```python
def chilean_cet1_stack(c_ccyb: float, c_dsib: float, p2_cet1: float) -> float: ...
```

- Units: shares of RWA; returns the minimum CET1/RWA of the Chilean legal stack, `4.5% + 2.5% + RCC + c_DSIB + the CET1 share of c_P2` (03 G.4, l.911-920; RAN 21-13). The failure point of the reverse stress (decision Q11).
- Golden (computed): `c_ccyb = 0.005`, `c_dsib = 0.015`, `p2_cet1 = 0.0` give `0.090000`, so the Santander Chile CET1 ratio `0.110317` (`4,601,923 / 41,715,467`) stands `0.020317` above it; with the whole Pillar 2 requirement in CET1 (`p2_cet1 = 0.00125`) the stack is `0.09125`.
- Invariants: increasing in each argument; `ValueError` for a negative argument or `c_ccyb` above `0.025`.

### `riskvalidation.stress.capital.PlanYear`

```python
@dataclass(frozen=True)
class PlanYear:
    year: int                  # 1 to 3
    rwa: float
    cet1: float
    at1: float
    t2: float
    pe: float                  # cet1 + at1 + t2
    requirement_pct: float
    pe_pct: float
    headroom_pct: float        # pe_pct - requirement_pct
    deficit: float             # max(0, requirement_pct * rwa - pe)
```

- Units: money and shares of RWA.
- Invariants: `rwa` is the same every year (a static balance sheet, para 33); maps onto the document rows `capital_plan.cases[*].years[*]`.

### `riskvalidation.stress.capital.capital_plan`

```python
def capital_plan(rwa: float, cet1_0: float, at1: float, t2: float, base_cet1: Sequence[float], stress_losses: Sequence[float],
                 mitigation_effects: Sequence[float], oi: float, legal_minimum: float) -> dict[str, tuple[PlanYear, ...]]: ...
```

- Units: money; `base_cet1` (Y,) the base-case CET1 at each year end (the baseline scenario's `cet1_0 + cumulated (PPNR - losses)`, computed by the caller), `stress_losses` (Y,), `mitigation_effects` (Y,) the effect of the mitigation actions on CET1 of each year, not cumulated; `oi` and `legal_minimum` shares of RWA. Returns the keys `"base"` (requirement `oi`), `"stress-without-mitigation"` (CET1 from `cet1_path_loss_only`, requirement `legal_minimum`) and `"stress-with-mitigation"` (the loss-only path plus the cumulated mitigation effects, requirement `legal_minimum`). AT1 and T2 stay at their jump-off values in every case: no capital measure after the reference date (para 33).
- Golden (hand-computed): `rwa = 100`, `cet1_0 = 11`, `at1 = 2`, `t2 = 3`, `stress_losses = (1, 2, 1.5)`, `mitigation_effects = (0, 1, 1)`, `legal_minimum = 0.09625`: stress without mitigation CET1 `(10, 8, 6.5)`, PE `(15, 13, 11.5)`, `pe_pct = (0.15, 0.13, 0.115)`, headroom `(0.05375, 0.03375, 0.01875)`, deficit `(0, 0, 0)`; with mitigation CET1 `(10, 9, 8.5)`.
- Invariants: the mitigated PE is not below the unmitigated PE in any year; `ValueError` for series of unequal length.

### `riskvalidation.stress.capital.p2g_proxy`

```python
def p2g_proxy(cet1_ratio_0: float, cet1_ratios_severe: Sequence[float], usable_buffers_and_mitigation: float) -> float: ...
```

- Units: shares of RWA; returns `max(0, max_t [(CET1/RWA)_0 - (CET1/RWA)_t severe] - usable)` (03 l.1001-1005, FAQ 24: "the maximum deterioration inside the three-year projection horizon", referenced to CET1/RWA). A Contraste approximation: the CMF calibration grid is not public and the value is not a P2G requirement; the document block carries the label `contraste-approximation`.
- Golden (hand-computed): `cet1_ratio_0 = 0.11`, severe ratios `(0.10, 0.08, 0.065)`, usable `0.02`: the peak depletion is `0.045` and the proxy `0.025`.
- Invariants: never negative; nonincreasing in `usable`; zero when the severe ratios never fall below the start.

### `riskvalidation.stress.capital.annex3_summary`

```python
def annex3_summary(capital: Mapping[str, float], target: InternalTarget, rwa_by_risk: Mapping[str, float], internal_capital: Mapping[str, float],
                   plan: Mapping[str, tuple[PlanYear, ...]], mitigation_applies: bool) -> tuple[dict, ...]: ...
```

- Units: money in CLP millions (the form states thousand pesos; the document states millions, `money_unit`); shares of RWA. Returns the 34 rows of the CMF summary with the labels as printed (F7: Circular 2.365 of 2025-07-08, Resolution 6801; URL https://www.cmfchile.cl/portal/principal/623/articles-29808_doc_pdf.pdf, Annex 3 from pdf p.29): rows `1`, `1.1`, `1.2`, `1.3`, `2`, `2.T2`, `2.AT1`, `2.CET1`, `3`, `4`, `4.1`, `4.1.1`, `4.1.2`, `4.2`, `4.3`, `4.4`, `4.4.1`, `4.4.2`, `4.4.3`, `4.5`, `4.6`, `4.7`, `4.8`, `5`, `6`, `7`, `7.1`, `7.2`, `8`, `9`, `10.1`, `10.2`, `11`, `12`, each with the four columns A (percent of RWA), B (amount), C (legal requirement), D (internal measurement) as cells of status `value`, `RI` (an immaterial risk), `not-to-be-filled` (market and operational risk under the standardised method) or `not-applicable`. The row ids `2.T2`, `2.AT1`, `2.CET1` are this contract's ids for the three unnumbered components of row 2.
- Golden (computed): capital start CET1 `0.11`, AT1 `0.0125`, T2 `0.025` of RWA and OI `0.145`: row 1.1 is `0.1475`, row 12 is `0.0025`; row 7 is `0.08 + row 7.1 + row 7.2` (`0.09625` for `0.015` and `0.00125`); row 9 is `c_CCoB + c_CCyB`; row 10.1 is the largest CET1/RWA fall of the stress without mitigation and row 10.2 is `not-applicable` when `mitigation_applies` is false (the form: "N/A if the stress leads to no mitigation actions").
- Invariants: the row ids and labels equal the transcribed table (a test); row 3 column B is the RWA; row 5 is `oi`; row 12 is row 1.1 less row 5; row 8 is row 6 less row 7.2; row 7.2 is `target.p2r` (2.0.0); an RWA that differs from the capital plan's beyond 1e-9 relative raises `ValueError` naming both values (2.0.0, U13 decision Z9).

### `riskvalidation.stress.capital.eba_static_balance_sheet`

```python
def eba_static_balance_sheet(stage_balances: np.ndarray, new_s3_flows: np.ndarray) -> np.ndarray: ...
```

- Units: `stage_balances` (3,) money in stages 1, 2, 3; `new_s3_flows` (H,) money moving into stage 3 each period; returns (H, 3) the balances after each period. Para 90: new S3 exposures move into the stock of S3 and reduce S1 and S2 (pro rata to their balances), the total exposure is constant, nothing leaves S3 (no cures, charge-offs or write-offs), nothing is replaced.
- Golden (hand-computed): `stage_balances = (80, 15, 5)`, `new_s3_flows = (2, 3)`: stage 3 is `(7, 10)` and the total `(100, 100)`; stage 1 plus stage 2 is `(93, 90)`.
- Invariants: the total is constant; stage 3 is nondecreasing; no balance is negative (`ValueError` for a flow larger than S1 plus S2); the input is not mutated.

## Module `riskvalidation/stress/reverse.py`

Reverse stress: the most plausible scenario that reaches a pre-defined failure point, `z* = argmin x' Sigma^-1 x subject to L(x) >= l` (the minimum Mahalanobis distance scenario), closed form for a linear loss and `scipy.optimize` otherwise, with the plausibility of the solution. EBA/GL/2018/04 defines a reverse stress test as one that starts from the identification of a pre-defined outcome (01 l.884-889); the formal statement is Contraste's, not regulatory text (01 l.891-894; 05 H.5). In C18 the failure point is CET1 at the Chilean legal minimum stack (decision Q11). Empirical likelihood (Glasserman, Kang and Kang) is out: only its abstract is in the dossier (05 l.412, l.545).

### `riskvalidation.stress.reverse.ReverseSolution`

```python
@dataclass(frozen=True)
class ReverseSolution:
    method: str                 # "closed-form-linear" or "scipy-optimize"
    x_star: np.ndarray          # (K,) deviation of the factors from the baseline, natural units
    z_star: np.ndarray          # (K,) x_star over the factor sd
    distance: float             # sqrt(x' Sigma^-1 x)
    loss_at_x: float
    threshold: float
    converged: bool
```

- Units: factors in their natural units; loss and threshold in money.
- Invariants: maps onto the document block `solution` (`method`, `x_star`, `z_star`, `mahalanobis_distance`, `loss_at_z_star_clp_m`, `loss_threshold_clp_m`).

### `riskvalidation.stress.reverse.reverse_stress_linear`

```python
def reverse_stress_linear(gradient: np.ndarray, cov: np.ndarray, threshold: float) -> ReverseSolution: ...
```

- Units: `gradient` (K,) loss per unit of each factor (money per unit), `cov` (K, K) the factor covariance, `threshold` money. Closed form for `L(x) = g'x`: `x* = Sigma g l / (g' Sigma g)`, `distance = l / sqrt(g' Sigma g)`.
- Golden (computed): `Sigma = diag(1, 4)`, `g = (1, 1)`, `l = 5`: `g' Sigma g = 5`, `x* = (1, 4)`, `distance = 5 / sqrt(5) = 2.2361`, `loss = g'x* = 5`.
- Invariants: `loss_at_x = threshold` to `1e-9` relative; no point with `L(x) >= l` is closer (the distance is the minimum); `ValueError` for a non-positive-definite `cov`, `g' Sigma g = 0` or a negative threshold.

### `riskvalidation.stress.reverse.reverse_stress`

```python
def reverse_stress(loss_fn: Callable[[np.ndarray], float], cov: np.ndarray, threshold: float, starts: Sequence[np.ndarray], tolerance: float = 1e-6) -> tuple[ReverseSolution, tuple[ReverseSolution, ...]]: ...
```

- Units: as `reverse_stress_linear`; `loss_fn` maps the factor deviation to money. Minimises `x' Sigma^-1 x` subject to `L(x) >= threshold` with `scipy.optimize` (SLSQP) from each start; returns the best converged solution and the per-start results.
- Golden: for the linear loss of the golden above the best solution equals the closed form to `1e-6` from every start; for a quadratic loss `L(x) = x_1^2 + x_2^2` with `Sigma = I` and `l = 4` the distance is `2.0` and the solution lies on the circle `|x| = 2`.
- Invariants: at least three starts (else `ValueError`); `|loss_at_x - threshold| / threshold <= tolerance` for a converged start; the best distance is the minimum of the converged distances; `ValueError` when no start converges.

### `riskvalidation.stress.reverse.plausibility`

```python
def plausibility(distance: float, df: int) -> float: ...
```

- Units: `distance` the Mahalanobis distance, `df` the number of factors; returns `P(chi2_df >= distance^2)`, the tail probability of a scenario at least as far.
- Golden (computed): `distance = sqrt(5) = 2.2361`: `df = 2` gives `0.0821` (`exp(-2.5)`), `df = 3` gives `0.1718`.
- Invariants: decreasing in `distance`; `1.0` at distance 0; `ValueError` for `df < 1`.

## Module `riskvalidation/stress/scenario_models.py`

Rungs 2 and 3 of the macro stress ladder (05 H.2, l.388, l.390), optional extra `stress` (`statsmodels`): engine functions with their own acceptance tests that no C18 variant bakes (decision Q13). The Minnesota BVAR has its section since 2.1.0 (`bvar_posterior` and its record `BvarPosterior`, which the C18 stress rungs call); the panel quantile satellite has its own module section since 2.2.0 (`stress.panel_quantile`, BL-078).

### `riskvalidation.stress.scenario_models.VarFit`

```python
@dataclass(frozen=True)
class VarFit:
    intercept: np.ndarray        # (n,)
    coefficients: tuple[np.ndarray, ...]   # A_1 .. A_p, each (n, n)
    sigma: np.ndarray            # (n, n) residual covariance
```

- Units: the units of the variables.
- Invariants: `sigma` symmetric positive semi-definite.

### `riskvalidation.stress.scenario_models.fit_var`

```python
def fit_var(y: np.ndarray, lags: int) -> VarFit: ...
```

- Units: `y` (T, n). OLS equation by equation of `y_t = c + sum_l A_l y_(t-l) + u_t` (05 H.2).
- Golden: data generated by `y_t = A y_(t-1)` exactly, with `A = [[0.5, 0], [0.2, 0.8]]`, recovers `A` to `1e-10` and `intercept = 0`.
- Invariants: the residual covariance is `sigma = U'U / (T - p - (n p + 1))` (`p = lags`, `U` the residuals of the equation-by-equation fit, symmetrised as `0.5 (sigma + sigma')`): the divisor counts the `n p + 1` coefficients of each equation, not `T - p`. `ValueError` for `T <= lags * n + 1` (`"T = t is not above lags * n + 1 = ..."`), **and for a fit that leaves no residual degree of freedom**, `T - p - (n p + 1) < 1`, that is `T < p (n + 1) + 2` (`"T = t leaves no residual degree of freedom for n p + 1 coefficients per equation"`): the second refusal is the stricter one, so a `T` just above `lags * n + 1` is still refused; `y` not a finite `(T, n)` array and `lags` not an integer of at least 1 raise `ValueError`. Source: `stress/scenario_models.py :: fit_var`.
- Golden (divisor and refusals, recomputed by calling the engine): `y` of shape `(5, 2)` drawn as `numpy.random.default_rng(2).standard_normal((5, 2))` and `lags = 1` leave exactly one residual degree of freedom (`5 - 1 - 3 = 1`) and `sigma` equals `U'U / 1` to machine precision (`[[1.05717109, 2.62733494], [2.62733494, 6.52958538]]`); for `y` of shape `(6, 2)` the divisor is `2`, not `5`; `y` of shape `(4, 2)` with `lags = 1` raises `ValueError` for no residual degree of freedom although `4 > 1 * 2 + 1`, `(3, 2)` raises the `lags * n + 1` refusal, and `(10, 2)` with `lags = 3` raises for no residual degree of freedom (`T = 11` is the least that does not).

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on the vector autoregression and growth-at-risk). A vector autoregression of order $`p`$ for $`n`$ variables is:

```math
y_t=c+\sum_{l=1}^{p}A_l\,y_{t-l}+u_t,\qquad u_t\sim(0,\Sigma),\qquad
\hat\Sigma=\frac{U^{\top}U}{T-p-(np+1)}
```

where $`y_t`$ is the vector of the variables, $`c`$ the intercept, $`A_l`$ the coefficient matrices, $`u_t`$ the shock with covariance $`\Sigma`$, $`U`$ the matrix of the residuals of the equation-by-equation least squares fit, and $`T`$ the number of observations. Mapping to the signature: $`y`$ is `y` ((T, n)), $`p`$ is `lags`, $`c`$ is `intercept`, $`A_l`$ are `coefficients[l - 1]`, and $`\hat\Sigma`$ is `sigma`. The engine uses this divisor and refuses a fit that leaves no residual degree of freedom ($`T-p-(np+1)\lt 1`$) as well as `T <= lags * n + 1`; the Invariants line above states the divisor and both refusals.

### `riskvalidation.stress.scenario_models.var_conditional_forecast`

```python
def var_conditional_forecast(fit: VarFit, y_history: np.ndarray, path: np.ndarray, conditioned: Sequence[int]) -> np.ndarray: ...
```

- Units: `y_history` (lags, n) the last observations, `path` (H, m) the given path of the `m` conditioned variables; returns (H, n). A stress scenario as a conditional forecast given a path for a subset of variables (05 l.388): the conditioned variables follow the path exactly.
- Golden (hand-computed, diagonal `sigma`): `A = [[0.5, 0], [0.2, 0.8]]`, `y_0 = (1, 1)`, the first variable conditioned on `(2.0, 3.0)`: the second variable is `(1.0, 1.2)` (`0.2 * 1 + 0.8 * 1`, then `0.2 * 2.0 + 0.8 * 1.0`); with no conditioning the forecast is `A^h y_0 = ((0.5, 1.0), (0.25, 0.9))`.
- Invariants: the conditioned columns equal `path` exactly; with a diagonal `sigma` the other variables follow their own equations with the conditioned path substituted; with correlated shocks the conditional mean uses the regression of the free shocks on the conditioned ones (Waggoner and Zha form, UNVERIFIED against the paper: the dossier names the method only).

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on the vector autoregression and growth-at-risk). A stress scenario is a conditional forecast: the variables in a set $`c`$ follow a given path and the free variables $`f`$ respond. With $`\hat y_t=c+\sum_l A_ly_{t-l}`$ the unconditional one-step prediction, the conditional mean of period $`t`$ is:

```math
y_{c,t}=\mathrm{path}_t,\qquad
u_{c,t}=y_{c,t}-\hat y_{c,t},\qquad
y_{f,t}=\hat y_{f,t}+\Sigma_{fc}\,\Sigma_{cc}^{-1}\,u_{c,t}
```

where $`\Sigma_{fc}`$ and $`\Sigma_{cc}`$ are the blocks of $`\Sigma`$ for the free and the conditioned variables; with a diagonal $`\Sigma`$ the free variables follow their own equations with the conditioned path substituted. Mapping to the signature: $`\mathrm{path}_t`$ is `path[t - 1]`, the subscript $`c`$ (the conditioned set) is `conditioned`; the intercept $`c`$ of $`\hat y_t`$ is `fit.intercept`; $`A_l`$ and $`\Sigma`$ are `fit.coefficients` and `fit.sigma`; the last $`p`$ observations are `y_history`, and $`y_t`$ is the row `t - 1` of the result; the columns of `conditioned` equal `path` exactly, as the first equation states. The period-by-period form is a conditional mean and states no forecast density. The golden above is the diagonal case: the second variable follows $`0.2\cdot y_{1,t-1}+0.8\cdot y_{2,t-1}`$ with the conditioned first variable substituted.

### `riskvalidation.stress.scenario_models.BvarPosterior`

```python
@dataclass(frozen=True, eq=False)
class BvarPosterior:
    lags: int
    n_vars: int
    n_rows: int              # T - p regression rows
    n_dummy: int             # T_d dummy rows
    lam: float
    eps: float
    sum_coef_tau: float | None
    sigma_scale: np.ndarray  # (n,)
    delta: np.ndarray        # (n,)
    mu: np.ndarray | None    # (n,) the sample means, set with sum_coef_tau
    b_mean: np.ndarray       # (k, n), rows (A_1', ..., A_p', c')
    xtx_inv: np.ndarray      # (k, k)
    scale: np.ndarray        # (n, n) Sigma_tilde
    dof: float
```

- Units: the units of the variables for `sigma_scale`, `mu`, `b_mean`'s intercept row and `scale` (squared); `lam`, `eps`, `sum_coef_tau` and `delta` dimensionless; `k = n p + 1`. The posterior is B given Psi matricvariate normal with mean `b_mean`, row covariance `xtx_inv` and column covariance Psi, and Psi inverse Wishart with scale `scale` and `dof` degrees of freedom in the convention of `scipy.stats.invwishart` (density proportional to `|Psi|^(-(v + n + 1)/2) exp(-tr(S Psi^-1)/2)`, mean `S / (v - n - 1)`). The record is frozen and compares by identity (`eq=False`, it holds arrays).
- Method `var_fit() -> VarFit`: the point fit, the coefficients the posterior mean (`coefficients[l - 1]` is `b_mean[(l - 1) n : l n].T`, `intercept` is `b_mean[-1]`) and `sigma = scale / (dof - n - 1)` symmetrised as `0.5 (sigma + sigma')`, the mean of Psi; it feeds `var_conditional_forecast` unchanged.
- Invariants: `dof = n_rows + n_dummy + 2 - k` with `n_dummy = n p + n + 1`, plus `n` when `sum_coef_tau` is set; `scale` symmetric positive semi-definite; `xtx_inv` symmetric; `mu` is None unless `sum_coef_tau` is set.
- Golden (computed): the posterior of the call of `bvar_posterior` below gives `var_fit().sigma[0, 0] = 0.008599` (`0.343965 / 40`); the point fit at `lam = 1e9` has `coefficients[0][0, 0] = 0.699282`, the OLS value of `fit_var` on the same data, and at `lam = 1e-6` with `delta = [0.3, 0.9]` it has `0.300000`, the prior mean of the first own lag.

### `riskvalidation.stress.scenario_models.bvar_posterior`

```python
def bvar_posterior(y: np.ndarray, lags: int, lam: float, delta: Sequence[float] | None = None, sum_coef_tau: float | None = None,
                   eps: float = 1e-6, sigma_scale: Sequence[float] | None = None) -> BvarPosterior: ...
```

- Units: `y` (T, n) finite, in the units of the variables; `lags` the order `p`, an integer of at least 1; `lam` the overall tightness of the Minnesota prior, finite and above 0 (0 would give the prior, infinity the OLS fit); `delta` (n,) the prior mean of the first own lag per variable (ones, a random walk, by default; 0 for a mean-reverting variable); `sum_coef_tau` the tightness of the sum-of-coefficients dummies, finite and above 0, or None for none (Banbura, Giannone and Reichlin use 10 `lam`); `eps` the near-uninformative prior on the intercept, finite and above 0; `sigma_scale` (n,) the scales of the variables, positive, by default the residual standard deviation of a univariate autoregression of order `p` with an intercept per variable, `sqrt(RSS / (T - p - (p + 1)))` (`RSS / (T - p)` when no degree of freedom is left). The cross-variable tightness is fixed at 1, which this form needs: a single tightness for all coefficients, so the equation-by-equation variant and a cross-variable tightness other than 1 are not available. Returns a `BvarPosterior`. No random number is drawn.
- Invariants: `ValueError` `y must be a finite (T, n) array, got shape (40,)` for a vector and `y must be a finite (T, n) array, got shape (40, 2)` for a NaN or an infinity (the text carries the shape); `lags must be an integer of at least 1, got 0`; `y has T = 2 observations, fewer than lags + 2 = 3`; `lam must be a finite number above 0, got 0.0` and `lam must be a finite number above 0, got nan`; `delta must be a finite vector of length 2, got [1.0]` for a `delta` of the wrong length or a non-finite entry; `sum_coef_tau must be a finite number above 0, got 0.0`; `eps must be a finite number above 0, got 0.0`; `sigma_scale must be a finite positive vector of length 2, got [1.0, 0.0]`; and, for the default scales, `sigma_scale: the univariate AR(p) residual scale of a variable is zero (too few observations or a constant variable); pass sigma_scale`. The input is never mutated; the same inputs give the same posterior. As `lam` grows the point fit tends to the OLS fit of `fit_var` (the coefficients and the intercept), as it falls the first own lag tends to `delta` and the other coefficients to 0.
- Golden (computed): `y` of 40 rows of the two-variable system `y_t = A y_(t-1) + u_t` with `A = [[0.5, 0], [0.2, 0.8]]`, `u_t` normal with standard deviation 0.1, from `y_0 = 0` (`numpy.random.default_rng(5)`), `lags = 1`, `lam = 0.2`: `n_rows = 39.000000`, `n_dummy = 5.000000`, `dof = 43.000000`, `sigma_scale[0] = 0.094071`, `b_mean[0, 0] = 0.780015`, `b_mean[1, 1] = 0.778872`, `b_mean[2, 0] = -0.016171`, `scale[0, 0] = 0.343965`. With `delta = [0.0, 1.0]` and `sum_coef_tau = 2.0` the posterior has `n_dummy = 7.000000`, `dof = 45.000000`, `b_mean[0, 0] = 0.494458` and `mu[0] = -0.008227`; with `lags = 2` and `lam = 0.5` it has `dof = 42.000000`. The contract test also solves the stacked system of the data and the dummy rows written from the paper with `numpy.linalg.lstsq` and recovers `b_mean`, `scale` and `xtx_inv`.

Mathematics. The technical report has no equation for the Minnesota prior. The prior in its dummy-observation form, the posterior and the sum-of-coefficients rows are Banbura, Giannone and Reichlin (2008, equations (5) to (7) and (9)); the degrees of freedom and the proper-prior comparison are Karlsson (2012, "Forecasting with Bayesian Vector Autoregression", Handbook of Economic Forecasting, volume 2B); the prior is that of Litterman (1986). The dummy observations stand for the prior on the coefficients, on the covariance and on the intercept, with $`J_p=\operatorname{diag}(1,\dots,p)`$:

```math
Y_d=\begin{bmatrix}\operatorname{diag}(\delta_i\sigma_i)/\lambda\\ 0_{n(p-1)\times n}\\ \operatorname{diag}(\sigma_i)\\ 0_{1\times n}\end{bmatrix},\qquad
X_d=\begin{bmatrix}J_p\otimes\operatorname{diag}(\sigma_i)/\lambda&0\\ 0&0\\ 0&\epsilon\end{bmatrix},\qquad
T_d=np+n+1
```

```math
Y_d^{\mathrm{sc}}=\operatorname{diag}(\delta_i\mu_i)/\tau,\qquad
X_d^{\mathrm{sc}}=\bigl[\,\mathbf 1_p^{\top}\otimes\operatorname{diag}(\delta_i\mu_i)/\tau\;\;0\,\bigr]
```

```math
\tilde B=(X_*^{\top}X_*)^{-1}X_*^{\top}Y_*,\qquad
\tilde\Sigma=(Y_*-X_*\tilde B)^{\top}(Y_*-X_*\tilde B),\qquad
\Psi\mid Y\sim\mathrm{iW}\bigl(\tilde\Sigma,\;T-p+T_d+2-k\bigr),\qquad
\mathbb E[\Psi\mid Y]=\frac{\tilde\Sigma}{\nu-n-1}
```

where $`Y_*`$ and $`X_*`$ stack the dummy rows under the $`T-p`$ regression rows, $`k=np+1`$ and $`\nu`$ is the degrees of freedom. Mapping to the signature: $`\lambda`$ is `lam`, $`\delta_i`$ is `delta`, $`\sigma_i`$ is `sigma_scale`, $`\epsilon`$ is `eps`, $`\tau`$ is `sum_coef_tau`, $`\mu_i`$ is `mu` (the sample means of `y`), $`T_d`$ is `n_dummy`, $`\tilde B`$ is `b_mean`, $`\tilde\Sigma`$ is `scale`, $`(X_*^{\top}X_*)^{-1}`$ is `xtx_inv`, $`\nu`$ is `dof` and $`\mathbb E[\Psi\mid Y]`$ is the `sigma` of `var_fit()`. The improper prior $`|\Psi|^{-(n+3)/2}`$ added for the mean to exist makes the degrees of freedom two more than the proper-prior form of Karlsson (2012); the coefficients are the same in both.

### `riskvalidation.stress.scenario_models.skewed_t_pdf`

```python
def skewed_t_pdf(y: np.ndarray, mu: float, sigma: float, alpha: float, nu: float) -> np.ndarray: ...
```

- Units: `y` in the unit of the growth rate; `sigma > 0`, `nu > 0`. The Azzalini-Capitanio skewed t density `f(y) = (2 / sigma) t((y - mu) / sigma; nu) T(alpha (y - mu) / sigma sqrt((nu + 1) / (nu + ((y - mu) / sigma)^2)); nu + 1)` (05 l.390; Adrian, Boyarchenko and Giannone 2019).
- Golden (computed): `alpha = 0` reduces to the Student t: `skewed_t_pdf(0, 0, 1, 0, 5) = 0.379607` (`t_5` density at 0); the density integrates to `1` to `1e-6` for `(mu, sigma, alpha, nu) = (0, 1, 2, 5)`.
- Invariants: nonnegative; the mode shifts to the sign of `alpha`; `ValueError` for `sigma <= 0` or `nu <= 0`.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on the vector autoregression and growth-at-risk). The second step of growth-at-risk fits a skewed Student $`t`$ density to the estimated quantiles; the density is:

```math
f(y;\mu,\sigma,\alpha,\nu)=\frac{2}{\sigma}\,t\Big(\frac{y-\mu}{\sigma};\nu\Big)T\Bigg(\alpha\,\frac{y-\mu}{\sigma}\sqrt{\frac{\nu+1}{\nu+\Big(\frac{y-\mu}{\sigma}\Big)^{2}}};\ \nu+1\Bigg)
```

where $`\mu,\sigma`$ are the location and scale, $`\alpha`$ the skewness and $`\nu`$ the degrees of freedom of the skewed $`t`$ density, and $`t(\cdot;\nu)`$ and $`T(\cdot;\nu)`$ the Student $`t`$ density and distribution function. Mapping to the signature: $`y`$ is `y`, $`\mu`$ is `mu`, $`\sigma`$ is `sigma`, $`\alpha`$ is `alpha`, $`\nu`$ is `nu` and $`f`$ is the result. The code-span formula above is the same equation; at $`\alpha=0`$ the second factor is $`T(0;\nu+1)=\frac12`$ and the density reduces to the Student $`t`$ density, the golden $`0.379607`$.

### `riskvalidation.stress.scenario_models.SkewedTFit`

```python
@dataclass(frozen=True)
class SkewedTFit:
    mu: float
    sigma: float
    alpha: float
    nu: float
    distance: float      # the squared distance to the four target quantiles
```

- Units: of the growth rate.
- Invariants: `distance >= 0`.

### `riskvalidation.stress.scenario_models.gar_quantile_regressions`

```python
def gar_quantile_regressions(y: np.ndarray, x: np.ndarray, taus: Sequence[float] = (0.05, 0.25, 0.75, 0.95)) -> np.ndarray: ...
```

- Units: `y` (T,) the average annualised growth, `x` (T, k) with a constant column; returns (len(taus), k) coefficients. Step 1 of growth-at-risk: quantile regressions of the growth on the constant, current growth and the Chicago Fed NFCI (05 l.390; the NFCI is in no dossier 08 row, so a bake that needs it must register it first).
- Golden: an exact line `y = 1 + 2 x` gives `(1.0, 2.0)` at every tau to `1e-6`.
- Invariants: the fitted quantiles are weakly increasing in tau at the sample mean of `x` for the golden-like data; `ValueError` for a tau outside `(0, 1)`.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on the vector autoregression and growth-at-risk). Step one of growth-at-risk is a set of quantile regressions of the growth over the next $`h`$ quarters on a vector of current conditions, where the target is the average of the quarterly annualised growth rates:

```math
y_{t+h}=\frac1h\sum_{j=1}^{h}g_{t+j}
```

```math
\hat\beta_\tau=\arg\min_{\beta}\sum_t\bigl[\tau\,\mathbb{1}(y_{t+h}\ge x_t\beta)+(1-\tau)\,\mathbb{1}(y_{t+h}\lt x_t\beta)\bigr]\lvert y_{t+h}-x_t\beta\rvert,\qquad
\hat Q_{y_{t+h}\mid x_t}(\tau)=x_t\hat\beta_\tau
```

where $`g_t`$ is the annualised growth rate of real GDP of quarter $`t`$, $`\tau`$ is the quantile level, $`\beta`$ the regression coefficient vector and $`\hat Q`$ the conditional quantile. Mapping to the signature: $`y_{t+h}`$ is `y` (the average annualised growth, (T,)), $`x_t`$ is the row `t` of `x` (with a constant column), $`\tau`$ is an element of `taus`, $`\hat\beta_\tau`$ is the row of the result for that level, and $`x_t\hat\beta_\tau`$ is the fitted quantile. The page names the Chicago Fed financial conditions index as a regressor of the step; the report states that the case substitutes real GDP growth and the spread of the ten-year Treasury yield over the prime rate, because that index is not a series of the agencies the case reads, and calls the substitution named and not the paper's variable. The function takes any `x`, so the two statements agree.

### `riskvalidation.stress.scenario_models.fit_skewed_t_to_quantiles`

```python
def fit_skewed_t_to_quantiles(quantiles: np.ndarray, taus: Sequence[float] = (0.05, 0.25, 0.75, 0.95)) -> SkewedTFit: ...
```

- Units: `quantiles` (4,) in the unit of the growth rate. Step 2: fit the skewed t by minimising the squared distance to the estimated 5, 25, 75 and 95 percent quantiles (05 l.390).
- Golden: the quantiles of a standard Student t with `nu = 5` at the four taus are recovered with `alpha` within `1e-3` of 0 and `distance <= 1e-8`.
- Invariants: `distance` is the minimum found over the starts; `ValueError` for decreasing quantiles.

## Module `riskvalidation/stress/panel_quantile.py`

The panel quantile satellite (BL-078, engine 1.5.1): a quantile regression with an individual location effect per entity (a bank), by Canay's two-step estimator or Koenker's penalized estimator, bootstrap intervals for the slopes and the projection of a quantile grid per entity and period under a scenario path (Covas, Rump and Zakrajsek 2014). The C18 Chilean document calls `fit_panel_quantile` (two-step), `panel_quantile_bootstrap` (entity scheme) and `project_panel_quantiles`. The engine states no analytic standard error, by decision (Besstremyannaya and Golovan 2019 find an $`O(1/T)`$ bias of the two-step slopes that does not fall with $`n`$; Chen and Huo 2021 find a first-step term missing from Canay's covariance): the only intervals are the bootstrap's, always labelled conjecture-based and heuristic in a wide panel.

### `riskvalidation.stress.panel_quantile.PanelQuantileFit`

```python
@dataclass(frozen=True, eq=False)
class PanelQuantileFit:
    taus: np.ndarray             # (q,) ascending
    coef: np.ndarray             # (q, p) the slopes beta(tau)
    alpha: np.ndarray            # (n,) the entity effects, in the order of entities
    entities: np.ndarray         # (n,) the entity labels
    method: str
    n: int
    T: float
    n_obs: int
    converged: bool
    n_over_t: float
    n2_over_t: float
    wide_panel: bool
    gamma: np.ndarray | None     # (p,) the within slopes of step 1
    lam: float | None
    weights: np.ndarray | None   # (q,)
```

- Units: `taus` dimensionless in (0, 1); `coef` and `alpha` in the units of `y` per unit of the covariate (the slopes) and in the units of `y` (the effects); `n` entities, `T` the mean periods per entity (`n_obs / n`), `n_obs` rows; `n_over_t = n / T`, `n2_over_t = n^2 / T`.
- Invariants: frozen, compares by identity (`eq=False`, it holds arrays); there is no standard error field; `converged` is True when every linear program solved to optimality and every coefficient is finite; `wide_panel` is True at `n / T` of 1 or more, the regime in which the two-step theory (`n / T^s` tending to 0) is doubtful; `gamma` is NaN on a column with no within variation (the constant) and None for the penalized method; `lam` and `weights` are None for the two-step method. For the two-step method the effects are centred to a zero mean over the entities.
- Check: constructed only by `fit_panel_quantile`.

### `riskvalidation.stress.panel_quantile.fit_panel_quantile`

```python
def fit_panel_quantile(y: np.ndarray, x: np.ndarray, entity: np.ndarray, taus: Sequence[float], method: str = "two_step", lam: float = 1.0,
                       weights: Sequence[float] | None = None) -> PanelQuantileFit: ...
```

- Units: `y` (N,) and `x` (N, p) finite, a constant column allowed (not with `method="penalized"` and `lam = 0`, the effects absorb it); `entity` (N,) the entity label of each row; `taus` the quantiles, each in (0, 1) and distinct, sorted ascending in the fit; `method` `"two_step"` (Canay 2011) or `"penalized"` (Koenker 2004, equation (2.4)); `lam` the penalty on the sum of the absolute effects, finite and 0 or more (Covas et al. use 1); `weights` (q,) positive quantile weights of the penalized method, 1 / q each by default. Returns a `PanelQuantileFit`. No random number is drawn.
- Invariants: `ValueError` `taus must be a non-empty vector with each tau in (0, 1), got [...]` and `taus must be distinct`; `y (N,), x (N, p) and entity (N,) must agree, got (..), (..) and (..)`; `y or x contains non-finite values`; `N = <N> observations are not above the <p> regressors`; `x does not have full column rank`; `method must be one of ('two_step', 'penalized'), got '<method>'`; `lam must be a finite number of 0 or more, got <lam>`; `weights must be <q> positive numbers, one per tau, got [...]`; `the two-step estimator needs at least 2 periods for every entity`. The input is never mutated; the same inputs give the same fit.
- Golden (computed): `default_rng(11)`, 6 entities of 12 periods, `x` a constant and `x1` standard normal, entity effects `linspace(-0.5, 0.5, 6)`, `y = alpha_i + 0.8 x1 + 0.3 u` with `u` standard normal drawn after `x1`, `taus = (0.25, 0.5, 0.75)`, `two_step`: `n = 6`, `T = 12.000000`, `n_obs = 72`, `n_over_t = 0.500000`, `n2_over_t = 3.000000`, `wide_panel` False, `converged` True, the effects sum to `0.000000`, `alpha[0] = -0.448630`, `gamma[1] = 0.775890` with `gamma[0]` NaN, and the slope on `x1` is `0.788748` at tau 0.25, `0.760382` at 0.5 and `0.744502` at 0.75.

Mathematics. The model is $`Q_{Y_{it}}(\tau\mid x_{it})=\alpha_i+x_{it}^{\top}\beta(\tau)`$ with the entity effect a pure location shift common to every quantile (Koenker 2004, equation (2.2); Canay 2011, equation (2.3)). The two-step estimator takes the within slopes, then the effects, then one pooled quantile regression per quantile (Canay 2011, equations (4.1) and (4.2)); the penalized estimator solves one linear program over all quantiles (Koenker 2004, equation (2.4)):

```math
\hat\gamma=\arg\min_\gamma\sum_{i,t}\bigl(Y_{it}-\bar Y_i-(x_{it}-\bar x_i)^{\top}\gamma\bigr)^2,\qquad
\hat\alpha_i=\bar Y_i-\bar x_i^{\top}\hat\gamma,\qquad
\hat\beta(\tau)=\arg\min_\beta\sum_{i,t}\rho_\tau\bigl(Y_{it}-\hat\alpha_i-x_{it}^{\top}\beta\bigr)
```

```math
\min_{\alpha,\beta}\;\sum_{k=1}^{q}w_k\sum_{i,t}\rho_{\tau_k}\bigl(Y_{it}-\alpha_i-x_{it}^{\top}\beta(\tau_k)\bigr)+\lambda\sum_{i=1}^{n}|\alpha_i|,\qquad
\rho_\tau(u)=u\,(\tau-\mathbb 1\{u\lt 0\})
```

Mapping to the signature: $`Y_{it}`$ is `y`, $`x_{it}`$ is a row of `x`, $`i`$ is the label in `entity`, $`\tau_k`$ is `taus`, $`w_k`$ is `weights`, $`\lambda`$ is `lam`, $`\hat\beta(\tau)`$ is `coef`, $`\hat\alpha_i`$ is `alpha` and $`\hat\gamma`$ is `gamma`. A column of $`x`$ with no within variation has no within estimate: it is left out of step 1 and kept in step 2.

### `riskvalidation.stress.panel_quantile.PanelQuantileBootstrap`

```python
@dataclass(frozen=True, eq=False)
class PanelQuantileBootstrap:
    taus: np.ndarray                  # (q,)
    scheme: str
    n_boot: int
    mean_block: float
    level: float
    seed: int
    coef_draws: np.ndarray            # (B, q, p)
    alpha_draws: np.ndarray | None    # (B, n)
    lower: np.ndarray                 # (q, p)
    upper: np.ndarray                 # (q, p)
    heuristic: bool
    label: str
```

- Units: `coef_draws` the slopes of each replicate in the units of `coef`; `lower` and `upper` the percentile limits of the slopes at `level`; `mean_block` in periods; `seed` the integer that started the generator.
- Invariants: frozen, compares by identity; `alpha_draws` is None for the entity scheme (a replicate holds other entities) and (B, n) for the stationary scheme; `heuristic` is True in a wide panel (`n / T` of 1 or more); `label` states that the interval is conjecture-based (the validity of the bootstrap for the panel quantile estimators is not proved) and, when `heuristic`, that the panel is wide.
- Check: constructed only by `panel_quantile_bootstrap`.

### `riskvalidation.stress.panel_quantile.panel_quantile_bootstrap`

```python
def panel_quantile_bootstrap(y: np.ndarray, x: np.ndarray, entity: np.ndarray, taus: Sequence[float], method: str = "two_step", lam: float = 1.0,
                             weights: Sequence[float] | None = None, scheme: str = "entity", n_boot: int = 200, mean_block: float = 4.0, seed: int = 0,
                             level: float = 0.95, time: np.ndarray | None = None) -> PanelQuantileBootstrap: ...
```

- Units: `y`, `x`, `entity`, `taus`, `method`, `lam` and `weights` as in `fit_panel_quantile`; `scheme` `"entity"` (whole entities resampled with replacement, Canay 2011, appendix B.5 and B.6) or `"stationary"` (the periods resampled with the stationary bootstrap of Politis and Romano 1994, geometric blocks of mean `mean_block` periods, every entity's row kept at a resampled period; it needs a balanced panel); `n_boot` the number of replicates, a positive integer (Covas et al. use 5,000); `mean_block` finite and 1 or more (Covas et al. use 4); `seed` an integer; `level` the coverage in (0, 1); `time` (N,) the period of each row for the stationary scheme (the order of the rows within an entity by default). Returns a `PanelQuantileBootstrap`.
- Invariants: randomness is `numpy.random.Generator(numpy.random.PCG64(seed))` and the same inputs and seed give the same replicates; `ValueError` for every refusal of `fit_panel_quantile` (the same texts) and `scheme must be one of ('entity', 'stationary'), got '<scheme>'`, `n_boot must be a positive integer, got <n_boot>`, `mean_block must be a number of 1 or more, got <mean_block>`, `level must lie in (0, 1), got <level>`, `the two-step estimator needs at least 2 periods for every entity`, `time must have one period per row`, `the stationary bootstrap needs a balanced panel (the same periods for every entity)`; `lower` and `upper` are the `(1 - level) / 2` and `1 - (1 - level) / 2` percentiles of the replicates' slopes (`nanquantile`). The entity-scheme intervals carry no theory of validity; the label says so.
- Golden (computed): the panel of `fit_panel_quantile`, `taus = (0.25, 0.5, 0.75)`, `scheme = "entity"`, `n_boot = 20`, `seed = 3`: `coef_draws` has shape `(20, 3, 2)`, `alpha_draws` is None, `heuristic` is False, the limits of the slope on `x1` at tau 0.5 are `lower = 0.639488` and `upper = 0.842949`, and `label` reads `95% percentile entity bootstrap interval, conjecture-based (the bootstrap's validity for the panel quantile estimators is not proved)`.

### `riskvalidation.stress.panel_quantile.PanelQuantileProjection`

```python
@dataclass(frozen=True, eq=False)
class PanelQuantileProjection:
    taus: np.ndarray             # (q,)
    quantiles: np.ndarray        # (n, H, q)
    crossings: int
    lower: np.ndarray | None     # (n, H, q)
    upper: np.ndarray | None     # (n, H, q)
    label: str | None
```

- Units: `quantiles`, `lower` and `upper` in the units of `y`, per entity (the order of `fit.entities`), projected period and quantile; `crossings` a count of (entity, period) cells.
- Invariants: frozen, compares by identity; `quantiles` is ascending in tau along its last axis (rearranged by sorting); `crossings` counts the cells whose quantiles crossed before the rearrangement; `lower`, `upper` and `label` are None without a bootstrap, and with one they are the percentile limits of the rearranged grids of the replicates and the bootstrap's label.
- Check: constructed only by `project_panel_quantiles`.

### `riskvalidation.stress.panel_quantile.project_panel_quantiles`

```python
def project_panel_quantiles(fit: PanelQuantileFit, x_future: np.ndarray, bootstrap: PanelQuantileBootstrap | None = None) -> PanelQuantileProjection: ...
```

- Units: `x_future` (H, p) the same covariates for every entity (a scenario path) or (n, H, p) per entity, with `p` the fit's covariate count; `bootstrap` a `PanelQuantileBootstrap` of the same fit, or None. Returns the quantile grid $`\alpha_i+x_{it}^{\top}\beta(\tau_k)`$ per entity, period and quantile, rearranged by sorting along tau when quantiles cross (Chernozhukov, Fernandez-Val and Galichon 2010; Covas et al. 2014).
- Invariants: `ValueError` `x_future must have <p> columns (the fit's covariates) as (H, <p>) or (n, H, <p>), got shape (..)`, `x_future must hold one path per entity (<n>), got <m>`, `x_future contains non-finite values`, and `bootstrap does not belong to this fit (taus or coefficient shape differ)`; with a bootstrap the entity effects of the fit are used for the entity scheme and the replicate's own for the stationary scheme; there is no analytic interval.
- Golden (computed): the fit and the bootstrap of the goldens above, `x_future = [[1, 0], [1, 1]]` (two periods): `quantiles` has shape `(6, 2, 3)`; for the first entity and period the grid is `-0.631767`, `-0.400620`, `-0.234950` at taus 0.25, 0.5 and 0.75, `crossings = 0`, and the limits at tau 0.5 are `-0.530204` and `-0.268422`.

## Module `riskvalidation/validation/stress.py`

The tests of H.7 (05 l.422), each a `TestResult` with `reference`, `h0` and a policy version. The supervisory replication test of the sizing is void with decision E1.

### `riskvalidation.validation.stress.satellite_backcast`

```python
def satellite_backcast(predicted: np.ndarray, realised: np.ndarray, quarters: Sequence[str], fit_end: str, peak_amber: float = 0.35,
                       peak_red: float = 0.60, timing_quarters: int = 2, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

- Units: rates as decimals, `quarters` ISO quarter ends, `fit_end` the last quarter of the fit window; `test_id = "stress.satellite_backcast"`. `h0`: satellites estimated before the episode back-cast it: the predicted loss-rate peak is within the thresholds of the realised peak, in size and timing (05 l.422).
- Invariants: `statistic` is the RMSE; `metric` is the peak timing error in quarters (predicted peak quarter less realised peak quarter); the size ratio `peak_predicted / peak_realised` is in `extras["peak_ratio"]` with `thresholds = {"peak_amber": peak_amber, "peak_red": peak_red, "timing_quarters": timing_quarters}`; the test returns `error` (light) with its reason when `fit_end` is not before the first quarter of the episode (leakage).
- Light: green when `|1 - peak_ratio| <= peak_amber` and `|timing| <= timing_quarters`; amber when `|1 - peak_ratio| <= peak_red`; red otherwise.
- Golden: predicted peak `1.0`, realised peak `1.2` (ratio `0.8333`, deviation `0.1667`) one quarter apart: green; predicted peak `0.4` against `1.2` (deviation `0.6667`): red (2.0.0: the 1.0.0 golden `0.5` gives `0.5833`, inside `peak_red` 0.60, which the light rule makes amber; U13 decision Z8).

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Comparison and acceptance" of the subsection on macro satellites). For an episode with predicted rates $`\hat y_t`$ and realised rates $`y_t`$ the engine returns the size and timing statistics of the back-cast:

```math
\mathrm{RMSE}=\sqrt{\frac1n\sum_t(\hat y_t-y_t)^{2}},\qquad
\rho_{\mathrm{peak}}=\frac{\max_t\hat y_t}{\max_t y_t},\qquad
\Delta=\arg\max_t\hat y_t-\arg\max_t y_t
```

where $`\rho_{\mathrm{peak}}`$ is the ratio of the predicted to the realised peak and $`\Delta`$ is the timing error of the peak in quarters. Mapping to the signature: $`\hat y_t`$ is `predicted`, $`y_t`$ is `realised`, $`\mathrm{RMSE}`$ is `statistic`, $`\rho_{\mathrm{peak}}`$ is `extras["peak_ratio"]`, $`\Delta`$ is `metric` (the predicted peak quarter less the realised peak quarter), and the report's light rule is the page's: green when $`\lvert\rho_{\mathrm{peak}}-1\rvert`$ is at most `peak_amber` and the timing error at most `timing_quarters`, amber up to `peak_red`, red otherwise. The report states that the test refuses a fit window that reaches the episode, which is the `error` light of the Invariants line when `fit_end` is not before the episode.

### `riskvalidation.validation.stress.sensitivity_monotonicity`

```python
def sensitivity_monotonicity(estimates: Sequence[float], expected_signs: Sequence[str], model_id: str | None = None,
                             segment: str | None = None) -> TestResult: ...
```

- Units: coefficients and signs in `positive`, `negative`, `none`; `test_id = "stress.sensitivity_monotonicity"`. `h0`: every macro sensitivity has its expected sign, so the projected loss rate is monotone in the severity of the path (05 l.422).
- Invariants: `statistic` is the number of coefficients with the wrong sign (`none` is never wrong); `metric` null; `extras` lists the offending indices.
- Light: red when `statistic > 0`; green otherwise.
- Golden: `((0.82, -0.045, 0.06), ("positive", "negative", "positive"))`: `statistic = 0`, green; flipping the second estimate: `statistic = 1`, red.

### `riskvalidation.validation.stress.static_balance_sheet_rules`

```python
def static_balance_sheet_rules(balances: np.ndarray, tolerance: float = 1e-9, model_id: str | None = None,
                               segment: str | None = None) -> TestResult: ...
```

- Units: `balances` (H, 3) the stage balances after each period; `test_id = "stress.static_balance_sheet_rules"`. `h0`: the static balance sheet rules are applied: the total is constant, stage 3 never falls (no cure), no balance is negative (EBA paras 33 and 90).
- Invariants: `statistic` is the number of violated rules among the three; `extras` names them and `thresholds = {"tolerance": tolerance}`.
- Light: red when `statistic > 0`; green otherwise.
- Golden: the output of `eba_static_balance_sheet((80, 15, 5), (2, 3))`: green; the same rows with stage 3 `(7, 6)`: red.

### `riskvalidation.validation.stress.bottom_up_vs_top_down`

```python
def bottom_up_vs_top_down(bottom_up: float, top_down: float, amber: float = 0.25, red: float = 0.50, model_id: str | None = None,
                          segment: str | None = None) -> TestResult: ...
```

- Units: money (the stressed loss of the bottom-up result and of a top-down challenger); `test_id = "stress.bottom_up_vs_top_down"`. `h0`: the bottom-up result agrees with a top-down challenger within the thresholds (05 l.422).
- Invariants: `statistic = bottom_up / top_down - 1`; `metric` equals `statistic`; `top_down <= 0` gives `not_evaluated`; `thresholds = {"amber": amber, "red": red}`.
- Light: green when `|statistic| <= amber`; amber when `<= red`; red above.
- Golden: `bottom_up = 120`, `top_down = 100`: `statistic = 0.2`, green; `140`: amber (`0.4`); `200`: red (2.0.0: the 1.0.0 golden `160` gives `0.6`, above the red gate 0.50; U13 decision Z8).

### `riskvalidation.validation.stress.scenario_severity`

```python
def scenario_severity(path_peak: float, history_peak: float, is_stress: bool = True, minimum: float = 0.75,
                      model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

- Units: the peak deviation from the jump-off of a scenario variable (unemployment in percentage points, GDP in percentage points) and the same deviation in the global financial crisis; `test_id = "stress.scenario_severity"`. `h0`: a stress path is at least as severe as history (the EBA documents severity against the GFC: 05 l.422). It maps onto the document block `outputs.severity` (one row per path variable: `path_peak_deviation`, `history_peak_deviation`, `ratio`, `is_stress`; the reference episode 2008 to 2009 with its quarters and source).
- Invariants: `statistic = path_peak / history_peak`; `is_stress = False` (the baseline) gives `not_evaluated` with the reason "not a stress path"; `history_peak <= 0` gives `not_evaluated`; `thresholds = {"minimum": minimum}`.
- Light: green when `statistic >= minimum`; amber below (no red: a mild stress is a finding about the scenario, not a failure).
- Golden: unemployment peak `+5.5` points against a GFC peak `+5.5`: `statistic = 1.0`, green; `+3.0` against `+5.5`: `0.5455`, amber.

### `riskvalidation.validation.stress.reverse_solution_check`

```python
def reverse_solution_check(loss_at_x: float, threshold: float, distance: float, start_distances: Sequence[float], tolerance: float = 1e-6,
                           model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

- Units: money and the Mahalanobis distance; `test_id = "stress.reverse_solution_check"`. `h0`: the loss at `z*` equals the threshold and no start finds a closer point (05 l.422; the reverse stress check of H.7).
- Invariants: `statistic = |loss_at_x - threshold| / threshold`; `metric = min(start_distances) / distance - 1` (zero or positive when no start is closer); `thresholds = {"tolerance": tolerance}`; fewer than three starts gives `not_evaluated`.
- Light: red when `statistic > tolerance` or any start distance `< distance (1 - 1e-6)`; green otherwise.
- Golden: `loss = 5.0`, `threshold = 5.0`, `distance = 2.2361`, starts `(2.2361, 2.2361, 2.2362)`: green; a start at `1.5`: red.

## Golden values: the published figures and the derived identities

- Published figures (dossier 03 l.1324-1328, Banco Santander-Chile Form 20-F 2025, Ch\$ million, derived-only: ratios only enter the documents): RWA `41,715,467` (credit `29,551,588`, market `7,143,966`, operational `5,019,913`), CET1 `4,601,923` (`0.110317` of RWA), effective equity `7,047,321`, Pillar 2 `52,144` (`0.125` percent), countercyclical `0.50`, systemic `1.50`, conservation `2.50` percent; the 4 percent cap of RWA on the additional requirement (03 l.253), `1,668,618.68` on these figures. The Santander Chile full phase-in Pillar 2 percentage is UNVERIFIED (03 l.278).
- Derived identities (SDD Oracles, item 4): the probit round trip DR to Z to DR through the reused `implied_factor` (04 l.791-793; at `pd = 0.02`, `rho = 0.12`, `z = 0` the conditional PD is `0.014287`, the golden of `implied_z`; at `z = -2` it is `0.073424`); the OLS fit against `numpy.linalg.lstsq`; the closed-form Mahalanobis scenario for a linear loss; a hand-computed three-quarter capital path (`[10.0, 8.0, 6.5]`); the skewed t density integrates to one.
- Independent references (SDD Oracles, item 5): the engine path rule against C06's committed output (R14, BL-079).

## Document mapping

| C18 block | Functions |
|---|---|
| `outputs.scenario.paths` | `paths.check_vintage`, `paths.level_from_deviation`, `paths.annual_to_quarterly`, `paths.transpose_path`, `paths.revert_to_baseline` |
| `outputs.satellites`, `fit.satellites` | `satellites.fit_satellite`, `satellites.project_scenario`, `satellites.link`, reused `engines.vasicek.conditional_pd` |
| `outputs.headline_cet1`, `capital_plan`, `internal_capital_target`, `p2g_proxy`, `annex3` | `capital.cet1_path_loss_only`, `ppnr_row`, `capital_plan`, `internal_capital_target`, `chilean_cet1_stack`, `p2g_proxy`, `annex3_summary`, `eba_static_balance_sheet` |
| `outputs.backcast` | `validation.stress.satellite_backcast` |
| the Minnesota BVAR rung of the C18 stress rungs (2.1.0) | `scenario_models.bvar_posterior` (its `BvarPosterior.var_fit()` feeds `scenario_models.var_conditional_forecast`) |
| the Chilean panel quantile satellite, `outputs.panel_quantile` of the C18 Chilean document (2.2.0) | `panel_quantile.fit_panel_quantile`, `panel_quantile.panel_quantile_bootstrap`, `panel_quantile.project_panel_quantiles` and their records `PanelQuantileFit`, `PanelQuantileBootstrap`, `PanelQuantileProjection` |
| the reverse variant | `reverse.reverse_stress_linear`, `reverse.reverse_stress`, `reverse.plausibility`, `validation.stress.reverse_solution_check` |
| `tests` | the six functions of `riskvalidation/validation/stress.py` |
