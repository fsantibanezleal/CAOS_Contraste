# Engine PD validation API contract: `engine-pd-validation-api` 1.0.1

Owner: E1-c1 (release 1.03.000, backlog BL-154: the engine packages built before the contract-first rule had no page). Implemented in `riskvalidation.engines` (the modules
`vasicek`, `pd_curve` and `low_default`) and in `riskvalidation.validation` (the modules `calibration`, `discrimination`, `rating_system` and `stability`) of the engine
repository CAOS_RiskValidation, release 1.5.1 (the release the product pins); called by the cases C01, C02, C03, C04, C05, C06, C10, C20 and C22 and by the shared
stages of the pipeline (`data-pipeline/pipeline/stages/evaluate.py`). The tests of this side are in `tests/contracts_w1/test_w1_pd_validation_contract.py`: every name below
has a section; every signature is the engine's (the signature guard `tests/contracts/test_engine_pages_signatures.py`); every golden recomputes through the pinned engine from the
inputs the test writes; every refusal an Invariants line states is raised with the text the code raises. Changing a signature, a unit or a golden value is a breaking change
(a new major version of this contract). The names below are the 48 the pipeline uses from these seven modules; the other public names of the modules are listed, with the reason
they have no section, in the last section of this page.

Sources: the engine's own code and docstrings at the pinned release (a module and a symbol are cited, never a line); the tests of the engine at that release for the published
reference of each function; ECB (2019), Instructions for reporting the validation results of internal models: IRB Pillar I models for credit risk (sections 2.5.3.1, 2.5.4.1,
2.5.5.1 to 2.5.5.3 and Annex 3.1); BCBS (2005), Studies on the validation of internal rating systems, Working Paper 14 (revised); Vasicek (2002), Loan portfolio value, Risk,
December 2002, 160-162; Gordy (2003), doi:10.1016/S1042-9573(03)00040-8; Tasche (2013), The art of probability-of-default curve calibration, Journal of Credit Risk 9(4),
doi:10.21314/jcr.2013.169 (arXiv 1212.3716); Pluto and Tasche (2005), Estimating probabilities of default for low default portfolios (arXiv cond-mat/0411699); Brown, Cai and
DasGupta (2001), doi:10.1214/ss/1009213286; Hosmer and Lemeshow (1980), doi:10.1080/03610928008827941; Spiegelhalter (1986), doi:10.1002/sim.4780050506; Brier (1950) and Murphy
(1973); Naeini, Cooper and Hauskrecht (2015) and Guo et al. (2017), arXiv:1706.04599; Hanley and McNeil (1982), doi:10.1148/radiology.143.1.7063747; DeLong, DeLong and
Clarke-Pearson (1988), doi:10.2307/2531595; Holm (1979); Miller (1991); Yurdakul and Naranjo (2020), doi:10.21314/JRMV.2020.227.

Where the mathematics is derived. The display equations of this page are transcribed, with the report's own symbols, from the technical report of this repository
(`manuscripts/contraste-technical-report/sections/`): the Vasicek formulas from `10-credit-capital.tex`, the subsection "The Vasicek loss distribution and the IRB capital requirement",
subsubsection "The single-factor model and the large homogeneous portfolio"; the most prudent bounds and the approaches of Tasche from `07-ratings.tex`, the subsections "The master
scale and the calibration of grade PDs" and "Carrying a PD curve to a new period: the approaches of Tasche"; the calibration, discrimination, stability and rating-structure tests
from `16-validation-tests.tex`, the subsection "The test catalogue for probability-of-default calibration, discrimination, stability and rating structure". Each equation stands in the
section of the function that implements it, introduced by what it computes and followed by the mapping from its symbols to the parameters and returns of that function. Where the
report states no equation for a function, the section states the formula the code implements, read in the module, and says the report has none. The report's macros are written out
(`\Pr` for its `\Prob`, `\mathrm{PD}` for its `\PD`). The equations add to the contract and change none of its lines.

The engine computes; it states no compliance claim. The ECB instructions define the tests and statistics and set no pass or fail threshold; the lights below are the lights of a
packaged policy, a policy choice and not a regulation. Every golden value is computed by calling the function on the inputs its line states and shown to the decimals its
tolerance allows; where a published worked example exists it is the golden and its table is named; a value this page could not verify by a call or by reading the code is marked
`[untested]` (none is).

## Conventions (all functions)

- Arrays and sequences are of `float64` (counts `int64`, flags `0` and `1`); a function takes a list or an `numpy.ndarray` and returns a new array or list, never mutating its input.
  Shapes: `K` grades (best first, unless a section says otherwise), `N` obligors, `T` years, `B` bins, `G` groups.
- Rates, probabilities, correlations and confidence levels are decimals (a PD of 1% is `0.01`, a level of 99% is `0.99`). A **PD** is open, `0 < pd < 1`, at every test site; a value
  outside it raises `ValueError`. Counts are non-negative integers and a default count cannot exceed its obligor count.
- Grades are listed **best first** in every function of this page; Tasche (2013) numbers them worst first, and `pd_curve` reverses the index before applying the paper's formulas.
- A function that draws takes an integer `seed` and uses `numpy.random.default_rng(seed)`: the same `seed`, inputs and `n_sim` give the same draw, and another seed another one. No
  function reads global state, the clock or the environment.
- A function returning a `dict` returns a new dictionary with the keys its section lists; a key `reference` carries the paper and the equations the function implements.
- A registered test returns one `TestResult` of `riskvalidation.core.result` (a frozen dataclass), serialised by `TestResult.to_dict()` into a row that validates against `common/test-result`
  (the schema `docs/contracts/schemas/common/test-result.schema.json`): `test_id`, `model_id`, `segment`, `statistic`, `p_value`, `metric`, `h0`, `alternative`, `policy_version`,
  `alpha_amber`, `alpha_red`, `light`, `n`, `n_events`, `inputs_hash`, `reference`, `notes`, `extras`. A non-finite number becomes `null` in the row.
- The light of a registered test is decided by the policy, never by the test: the packaged policy is `riskvalidation-default 2026.10.1` (`riskvalidation.core.policy.default_policy()`).
  Its rows for the tests of this page are of kind `p_value` with `alpha_amber` 0.05 and `alpha_red` 0.01: **red when p < 0.01, amber when p < 0.05, green otherwise; a small p-value is
  the bad direction** (the null hypothesis is rejected). The descriptive tests (`decision` `metric`) have no row in that policy: their light is `not_evaluated` with the reason in
  `notes`, and their metric is read by the case. A test whose statistic is undefined for the sample returns `light` `not_evaluated`, `statistic` NaN (`null` in the row) and the reason
  in `notes`; it never returns a placeholder number. The registered test id is also its policy key.
- Tolerance: every golden states its own decimals; a golden shown to six decimals holds to `5e-7`, a printed table value to half a unit of its printed decimal.
- A statement that depends on a data file under the data root says so: the S&P counts of Tasche (2013) Table 2 are read from `RISKVALIDATION_DATA/tasche2013/table2.json` (third-party
  data, never committed); the test that starts from them skips with that reason when the file is absent, and the goldens of this page that do not need them are computed on small inputs.
- Optional extras: none of the functions of this page needs an optional extra of the engine; they need `numpy` and `scipy` only.

## How the documents use the engine

| Case or stage (consumer) | Functions of this page it calls |
|---|---|
| C01 retail PD (`c01_retail_pd.py`), C20 operations (`c20/ops.py`) | `discrimination.auc_with_variance` |
| C02 scoring challengers (`c02/battery.py`), C03 (`c03/evaluate.py`), shared `stages/evaluate.py` | `calibration.pd_binomial`, `pd_brier`, `pd_ece`, `pd_hosmer_lemeshow`, `pd_jeffreys`; `discrimination.disc_auc`, `disc_delong`, `disc_ks`; `stability.bin_counts`, `quantile_edges`, `stability_psi` |
| C04 agency ratings (`c04_agency.py`) | `rating_system.rating_migration_ztests`, `rating_mwb` |
| C05 low-default calibration (`c05_ldp_calibration.py`) | `engines.pd_curve.*`, `engines.low_default.*`, `calibration.default_count_sf`, `pd_binomial`, `pd_binomial_vasicek`, `pd_chi2_grades`, `pd_default_profile`, `pd_jeffreys_grades` |
| C06 backtest (`c06/backtest.py`) | `discrimination.disc_auc` |
| C10 portfolio loss (`c10/documents.py`, `c10/ladder.py`, `c10/simulator.py`) | `engines.vasicek.conditional_pd`, `lhp_cdf`, `lhp_pdf`, `lhp_quantile` |
| C20 shift and fed portfolios (`c20/fed.py`, `c20/v_shift.py`, `c20/v_shock.py`) | `stability.bin_counts`, `quantile_edges`, `stability_chi2`, `stability_csi`, `stability_ks`, `stability_psi` |
| C22 validator (`c22_validator.py`) | the calibration, discrimination, rating-system and stability tests of this page |

## Module `riskvalidation/engines/vasicek.py`

The one-factor (Vasicek) model and its large homogeneous portfolio limit (Vasicek 2002; Gordy 2003). Obligor `i` defaults when its asset return
`A_i = sqrt(rho) Z + sqrt(1 - rho) e_i` falls below `G(PD)`, with `Z` and `e_i` independent standard normals and `G` the inverse standard normal distribution function. Every function
refuses a `pd` or a `rho` outside `(0, 1)` before computing: the model has no value at 0 or 1. The module is shown by the package `riskvalidation.engines`, which does not re-export these
names; the pipeline imports them from `riskvalidation.engines.vasicek`.

### `riskvalidation.engines.vasicek.conditional_pd`

```python
def conditional_pd(pd: float, rho: float, z: float | np.ndarray) -> float | np.ndarray: ...
```

The probability of default given the systematic factor `z` (a low `z` is a bad state of the economy), the first equation of the subsection of the report named above:

```math
p(z)=\Phi\!\left(\frac{\Phi^{-1}(\mathrm{PD})-\sqrt{\rho}\,z}{\sqrt{1-\rho}}\right)
```

where $`\Phi`$ is the standard normal distribution function. Symbols and their parameters: $`\mathrm{PD}`$ is `pd`, $`\rho`$ is `rho`, $`z`$ is `z` and $`p(z)`$ is the result.

- Units: `pd` and `rho` decimals in `(0, 1)`; `z` standard normal units, a scalar or an array; the result has the shape of `z`, a probability.
- Invariants: decreasing in `z`; `conditional_pd(pd, rho, 0)` is below `pd` for `pd < 0.5`; at `z = -G(q)` it equals `lhp_quantile(q, pd, rho)`; `ValueError` `pd must lie in (0, 1)` or `rho must lie in (0, 1)`.
- Golden: `conditional_pd(0.02, 0.15, 0.0) = 0.012953`; `conditional_pd(0.02, 0.15, -3.0) = 0.166684`; at `z = -G(0.999)` the result is `0.176329`, the 99.9% quantile of the next section.

### `riskvalidation.engines.vasicek.lhp_cdf`

```python
def lhp_cdf(x: float | np.ndarray, pd: float, rho: float) -> float | np.ndarray: ...
```

The distribution function of the default fraction `L` of the infinitely granular portfolio, which converges to `p(Z)` (the second equation of the subsection named above, first line):

```math
\Pr(L_\infty\le x)=\Phi\!\left(\frac{\sqrt{1-\rho}\,\Phi^{-1}(x)-\Phi^{-1}(\mathrm{PD})}{\sqrt{\rho}}\right)
```

Symbols and their parameters: $`x`$ is `x` (clipped to `[0, 1]` before the call to the inverse normal, so `lhp_cdf(0) = 0` and `lhp_cdf(1) = 1`), $`\mathrm{PD}`$ is `pd`, $`\rho`$ is `rho` and
$`\Pr(L_\infty\le x)`$ is the result.

- Units: `x` the default fraction in `[0, 1]`, a scalar or an array; the result a probability of the same shape.
- Invariants: nondecreasing in `x`; the inverse of `lhp_quantile` (`lhp_cdf(lhp_quantile(q, pd, rho), pd, rho) = q` to `1e-8`); `ValueError` `pd must lie in (0, 1)` or `rho must lie in (0, 1)`.
- Golden: `lhp_cdf(lhp_quantile(0.999, 0.02, 0.15), 0.02, 0.15) = 0.999000`; `lhp_cdf(0.1, 0.02, 0.15) = 0.987841`.

### `riskvalidation.engines.vasicek.lhp_pdf`

```python
def lhp_pdf(x: float | np.ndarray, pd: float, rho: float) -> float | np.ndarray: ...
```

The density of the default fraction on `(0, 1)`, the derivative of the distribution function (the third equation of the subsection named above):

```math
f(x;\mathrm{PD},\rho)=\sqrt{\frac{1-\rho}{\rho}}\;\frac{\varphi\big(u(x)\big)}{\varphi\big(\Phi^{-1}(x)\big)},\qquad
u(x)=\frac{\sqrt{1-\rho}\,\Phi^{-1}(x)-\Phi^{-1}(\mathrm{PD})}{\sqrt{\rho}}
```

where $`\varphi`$ is the standard normal density. Symbols and their parameters: $`x`$ is `x`, $`\mathrm{PD}`$ is `pd`, $`\rho`$ is `rho` and $`f`$ is the result; the code evaluates the same quantity
as `sqrt((1-rho)/rho) * exp(0.5 g^2 - (sqrt(1-rho) g - G(pd))^2 / (2 rho))` with `g = G(x)`.

- Units: `x` in `(0, 1)`; the result a density (per unit of default fraction), nonnegative.
- Invariants: integrates to 1 over `(0, 1)`; its mean `x f(x) dx` is `pd`; `ValueError` `pd must lie in (0, 1)` or `rho must lie in (0, 1)`; `x` at 0 or 1 is not refused and gives the limit of the formula (0 or `inf` by the sign of its exponent).
- Golden: `lhp_pdf(0.02, 0.02, 0.15) = 18.004184`; `lhp_pdf(0.05, 0.02, 0.15) = 3.517955`.

### `riskvalidation.engines.vasicek.lhp_quantile`

```python
def lhp_quantile(q: float | np.ndarray, pd: float, rho: float) -> float | np.ndarray: ...
```

The `q`-quantile of the default fraction of the large homogeneous portfolio, the value at risk of the infinitely granular portfolio per unit of exposure (the second line of the second equation
of the subsection named above):

```math
\mathrm{VaR}_q(L_\infty)=\Phi\!\left(\frac{\Phi^{-1}(\mathrm{PD})+\sqrt{\rho}\,\Phi^{-1}(q)}{\sqrt{1-\rho}}\right)
```

Symbols and their parameters: $`q`$ is `q`, $`\mathrm{PD}`$ is `pd`, $`\rho`$ is `rho` and $`\mathrm{VaR}_q(L_\infty)`$ is the result. The expected loss given the exposure and an expected LGD is
`pd` times that product, and the economic capital is the quantile minus the expected loss (the report's third equation of the subsection, not a function of this page).

- Units: `q` a confidence level in `[0, 1]` (a level of 0 or 1 gives 0 or 1 through the inverse normal); the result a default fraction in `[0, 1]`.
- Invariants: nondecreasing in `q`; at `q = 0.999` it is the conditional PD of the IRB retail formula (BCBS explanatory note, 2005); `ValueError` `pd must lie in (0, 1)` or `rho must lie in (0, 1)`.
- Golden: `lhp_quantile(0.999, 0.02, 0.15) = 0.176329`; `lhp_quantile(0.99, 0.02, 0.15) = 0.105587`.

## Module `riskvalidation/engines/pd_curve.py`

PD curve calibration of Tasche (2013): the model is the joint distribution of a borrower's grade `X` at the start of a period and its state at the end (default `D` or survival `N`).
The profile `Pr[X = x]` with the PD curve `Pr[D | X = x]` fixes it, and so do the unconditional PD `p` with the two conditional profiles `Pr[X = x | D]` and `Pr[X = x | N]` or with the
likelihood ratio `lambda(x) = Pr[X = x | N] / Pr[X = x | D]` (Proposition 3.1). Calibrating a curve to a forecast period (subscript 1) from an estimation period (subscript 0) means
choosing which of these stays invariant. Every function takes its profile and curve arrays best grade first and refuses an input that is not a proper joint distribution of grade and state
with `ValueError`, or with `ImproperModel` (a subclass of `ValueError` defined in this module) when the approach itself yields no proper model for the inputs. The package
`riskvalidation.engines` re-exports `pd_curve` as a submodule only.

The dictionaries the functions return carry a key `reference`: the paper and the equation numbers of the approach. The quantity `accuracy_ratio` is the AR of Tasche's equation (3.7), in `[0, 1]`
for a model that ranks defaulters worse than survivors, the Gini coefficient of the grade scale.

The model identities the functions below implement, with the report's symbols (`07-ratings.tex`, the subsection "Carrying a PD curve to a new period: the approaches of Tasche", paragraph "The model"):

```math
p=\sum_{x=1}^{k}\Pr[D\mid X=x]\,\Pr[X=x],\qquad
\Pr[D\mid X=x]=\frac{p}{p+(1-p)\,\lambda(x)}
```

### `riskvalidation.engines.pd_curve.model_from_counts`

```python
def model_from_counts(obligors: Sequence[int], defaults: Sequence[int]) -> dict: ...
```

The empirical model of one period from grade counts (best first): the rating profile, the grade default rates, the unconditional default rate, the two conditional profiles and the accuracy ratio
by (3.7). With $`n_x`$ the obligors and $`d_x`$ the defaults of grade $`x`$:

```math
\Pr[X=x]=\frac{n_x}{\sum_t n_t},\quad \Pr[D\mid X=x]=\frac{d_x}{n_x},\quad p=\frac{\sum_x d_x}{\sum_x n_x},\quad
\Pr[X=x\mid D]=\frac{d_x}{\sum_t d_t},\quad \Pr[X=x\mid N]=\frac{n_x-d_x}{\sum_t (n_t-d_t)}
```

The report states these as the empirical model of the estimation period (the paragraph "The model" above) without a numbered equation of their own. The accuracy ratio
(worst grade numbered 1, as in the paper, so grade 1 here is the last of the lists) is

```math
\mathrm{AR}=\sum_{x\ge 2}\Pr[X=x\mid N]\Pr[X\le x-1\mid D]-\sum_{x\le k-1}\Pr[X=x\mid N]\Pr[X\ge x+1\mid D]
```

Symbols and their parameters: $`n_x`$ is `obligors[x]`, $`d_x`$ is `defaults[x]`; the keys `profile`, `default_rate`, `pd`, `default_profile`, `survival_profile` and `accuracy_ratio` are the six
quantities in the order written, and `obligors` and `defaults` are the integer totals.

- Units: counts per grade (integers); every list the result carries has one value per grade, best first, summing to 1 for the three profiles; `pd` a decimal; `accuracy_ratio` in `[-1, 1]`.
- Invariants: `profile = pi`, `default_rate = c` and `pd = p` give back `unconditional_pd(c, pi) = p`; `ValueError` `obligors and defaults are one count per grade, at least two grades` for a list shorter
  than two or of unequal lengths, and `ValueError` `each grade needs obligors > 0 and 0 <= defaults <= obligors, with defaults and survivors` for a grade with no obligor, a negative count, more
  defaults than obligors, or a portfolio with no default or no survivor.
- Golden: obligors `[1000, 800, 500, 200]`, defaults `[2, 8, 15, 25]`: `pd = 0.020000`, `default_rate` of the worst grade `0.125000`, `accuracy_ratio = 0.660408`. Published (a data file): with the
  S&P counts of Tasche (2013) Table 2 for 2009 (`RISKVALIDATION_DATA/tasche2013/table2.json`) the unconditional PD is 3.99% and the accuracy ratio 82.7% (Table 4); the test skips with that reason
  when the file is absent.

### `riskvalidation.engines.pd_curve.unconditional_pd`

```python
def unconditional_pd(pd_curve: Sequence[float], profile: Sequence[float]) -> float: ...
```

The first identity of the model, Tasche's (3.5a), the law of total probability written above:

```math
p=\sum_x \Pr[D\mid X=x]\,\Pr[X=x]
```

Symbols and their parameters: $`\Pr[D\mid X=x]`$ is `pd_curve[x]`, $`\Pr[X=x]`$ is `profile[x]` (normalised to sum 1 before use) and $`p`$ is the result.

- Units: `pd_curve` PDs in `[0, 1]` (closed: a grade with PD 0 or 1 is allowed here), one per grade; `profile` nonnegative weights, one per grade, a positive sum; the result a decimal.
- Invariants: linear in the curve; `ValueError` `a PD curve needs one PD in [0, 1] per grade, at least two grades` for a PD outside `[0, 1]`, a non-finite value or fewer than two grades, `ValueError`
  `a profile needs at least two non-negative weights with a positive sum`, `ValueError` `every per-grade input needs one value per grade` for lists of unequal lengths.
- Golden: curve `[0.005, 0.02, 0.06, 0.2]`, profile `[0.4, 0.3, 0.2, 0.1]`: `unconditional_pd = 0.040000` (`0.4 * 0.005 + 0.3 * 0.02 + 0.2 * 0.06 + 0.1 * 0.2`). This pair is the four-grade example of the sections below.

### `riskvalidation.engines.pd_curve.implied_default_profile`

```python
def implied_default_profile(pd_curve: Sequence[float], profile: Sequence[float]) -> list[float]: ...
```

Tasche's (3.5b), Bayes' formula for the grade distribution of the defaulters (the report states it as the second form of the model in the paragraph "The model"):

```math
\Pr[X=x\mid D]=\frac{\Pr[D\mid X=x]\,\Pr[X=x]}{p}
```

Symbols and their parameters: $`\Pr[D\mid X=x]`$ is `pd_curve[x]`, $`\Pr[X=x]`$ is `profile[x]`, $`p`$ is the sum of their products (the code divides by it) and $`\Pr[X=x\mid D]`$ is the result.

- Units: as `unconditional_pd`; the result one probability per grade summing to 1, best first.
- Invariants: with `pi = profile`, `p = unconditional_pd(curve, profile)`, `pi * curve / p` is the result; `ValueError` `a PD curve needs one PD in [0, 1] per grade, at least two grades`, `ValueError` `a profile needs at least
  two non-negative weights with a positive sum`, `ValueError` `every per-grade input needs one value per grade`.
- Golden: curve `[0.005, 0.02, 0.06, 0.2]`, profile `[0.4, 0.3, 0.2, 0.1]`: `[0.050000, 0.150000, 0.300000, 0.500000]` (the first is `0.050000`, the last `0.500000`).

### `riskvalidation.engines.pd_curve.implied_survival_profile`

```python
def implied_survival_profile(pd_curve: Sequence[float], profile: Sequence[float]) -> list[float]: ...
```

Tasche's (3.5c), the grade distribution of the survivors:

```math
\Pr[X=x\mid N]=\frac{\bigl(1-\Pr[D\mid X=x]\bigr)\Pr[X=x]}{1-p}
```

Symbols and their parameters: $`\Pr[D\mid X=x]`$ is `pd_curve[x]`, $`\Pr[X=x]`$ is `profile[x]` and $`1-p`$ is the sum of `(1 - pd_curve) * profile` (the code divides by it); the result is
$`\Pr[X=x\mid N]`$.

- Units: as `unconditional_pd`; the result one probability per grade summing to 1, best first.
- Invariants: `profile = p * default_profile + (1 - p) * survival_profile` (3.4a) to `1e-15`; `ValueError` `a PD curve needs one PD in [0, 1] per grade, at least two grades`, `ValueError` `a profile needs at least two
  non-negative weights with a positive sum`, `ValueError` `every per-grade input needs one value per grade`.
- Golden: curve `[0.005, 0.02, 0.06, 0.2]`, profile `[0.4, 0.3, 0.2, 0.1]`: the first grade `0.414583`, the last `0.083333` (the list is `[0.414583, 0.306250, 0.195833, 0.083333]`).

### `riskvalidation.engines.pd_curve.accuracy_ratio_from_curve`

```python
def accuracy_ratio_from_curve(pd_curve: Sequence[float], profile: Sequence[float]) -> float: ...
```

Tasche's (A.11b), the accuracy ratio of a PD curve on a finite grade scale (grades numbered worst first, `x = 1` the worst):

```math
\mathrm{AR}=\frac{2\sum_{x}\bigl(1-c_x\bigr)\pi_x\sum_{t\lt x}c_t\pi_t+\sum_x c_x(1-c_x)\pi_x^2}{p(1-p)}-1
```

where $`c_x=\Pr[D\mid X=x]`$ and $`\pi_x=\Pr[X=x]`$. The report states the accuracy ratio only through (3.7) (the paragraph "The model" above) and names (A.11b) as the curve form the smoothing
equates to its target; the formula here is read in the module (`_ar_curve`). Symbols and their parameters: $`c_x`$ is `pd_curve` (reversed to worst first), $`\pi_x`$ is `profile`, $`p`$ is `unconditional_pd` and
$`\mathrm{AR}`$ is the result.

- Units: as `unconditional_pd`; the result in `[-1, 1]`.
- Invariants: equals the accuracy ratio of `implied_default_profile` and `implied_survival_profile` by (3.7) to `1e-12` (`pd_curve.accuracy_ratio`, not shown here); `ValueError` `the accuracy ratio needs an
  unconditional PD in (0, 1)` when the curve and profile give `p` of 0 or 1, and the refusals of `unconditional_pd` for a curve or a profile that is not proper.
- Golden: curve `[0.005, 0.02, 0.06, 0.2]`, profile `[0.4, 0.3, 0.2, 0.1]`: `accuracy_ratio_from_curve = 0.640625` (exactly `41/64`).

### `riskvalidation.engines.pd_curve.likelihood_ratio`

```python
def likelihood_ratio(pd_curve: Sequence[float], pd: float) -> list[float]: ...
```

Tasche's (3.9b), the likelihood ratio of a curve at the unconditional PD `p`, the inverse of the second equation of the model above:

```math
\lambda(x)=\frac{1-\Pr[D\mid X=x]}{\Pr[D\mid X=x]}\cdot\frac{p}{1-p}
```

Symbols and their parameters: $`\Pr[D\mid X=x]`$ is `pd_curve[x]`, $`p`$ is `pd` and $`\lambda(x)`$ is the result.

- Units: `pd_curve` PDs in the **open** interval `(0, 1)`, one per grade, at least two; `pd` the unconditional PD in `(0, 1)`; the result positive, one per grade, decreasing as the grade worsens.
- Invariants: `pd_curve_from_likelihood_ratio(result, pd)` gives the curve back (3.9a); `ValueError` `a PD curve needs one PD in (0, 1) per grade, at least two grades` for a PD of 0 or 1, `ValueError` `the
  unconditional PD must lie in (0, 1)`.
- Golden: curve `[0.005, 0.02, 0.06, 0.2]`, `pd = 0.04`: first grade `8.291667`, last grade `0.166667`.

### `riskvalidation.engines.pd_curve.qmm`

```python
def qmm(profile: Sequence[float], pd_target: float, ar_target: float, survival_profile: Sequence[float] | None = None) -> dict: ...
```

Quasi moment matching (Tasche 2013, appendix A): the robust logistic PD curve of the report's smoothing paragraph ("Smoothing by quasi moment matching"):

```math
\Pr[D\mid X=x]\approx\frac{1}{1+\exp\bigl(\alpha+\beta\,\Phi^{-1}(\tilde F_N(x))\bigr)},\qquad
\tilde F_N(x)=\tfrac12\bigl(\Pr[X\lt x\mid N]+\Pr[X\le x\mid N]\bigr)
```

with $`\alpha`$ and $`\beta`$ the solution of two equations, the unconditional PD of `unconditional_pd` equal to `pd_target` and the accuracy ratio of `accuracy_ratio_from_curve` equal to
`ar_target`. Symbols and their parameters: $`\Pr[X=x]`$ is `profile` (best first), $`\tilde F_N`$ is built from `survival_profile` (the unconditional profile stands in for it when it is `None`, as in
Tasche's section 4.2.2), $`p`$ is `pd_target`, the accuracy-ratio target is `ar_target`, and $`\alpha`$, $`\beta`$ are the keys `alpha` and `beta` of the result. The initial values come from the binormal
model (A.2c, A.2d, A.6) and the two equations are solved as nested bracketed roots. The result keys: `pd_curve` (best first), `alpha`, `beta`, `scores` (the `Phi^{-1}(F~_N)` per grade), `start`, `pd` and
`accuracy_ratio` (both recomputed from the curve) and `reference`.

- Units: `profile` and `survival_profile` nonnegative weights, best first; `pd_target` in `(0, 1)`; `ar_target` in `(0, 1)`; the curve is a probability per grade, increasing as the grade worsens.
- Invariants: the curve's `pd` equals `pd_target` and its `accuracy_ratio` equals `ar_target` to `1e-12`; the curve is monotone (A.8); `ValueError` `the target PD must lie in (0, 1)`, `ValueError` `the target accuracy
  ratio must lie in (0, 1)`, `ImproperModel` `quasi moment matching: an accuracy ratio of 0.999 is not attainable on this grade scale and profile` (the text of the message for a target of 0.999, with the target printed
  to four significant digits).
- Golden: profile `[0.4, 0.3, 0.2, 0.1]`, `pd_target = 0.04`, `ar_target = 0.5`: `pd_curve = [0.009927, 0.029254, 0.063717, 0.145097]`, `alpha = 3.645012`, `beta = 1.137744`, `pd = 0.040000`, `accuracy_ratio = 0.500000`.
  Published (a data file): from the 2009 S&P counts the curve of Table 5 to the printed third decimal (0.003% for the best grade to 48.355% for the worst); the test skips with that reason when the file is absent.

### `riskvalidation.engines.pd_curve.invariant_default_profile`

```python
def invariant_default_profile(default_profile_0: Sequence[float], profile_1: Sequence[float], pd_1: float) -> dict: ...
```

Approach (4.2), `Pr1[X = x | D] = Pr0[X = x | D]`, implemented as approach (ii) of section 4.2.1: the observed estimation default profile and the forecast profile give a raw survival profile, the two give a
forecast accuracy ratio by (3.7), and `qmm` fits the forecast curve to `pd_1` and to it. The model is proper if and only if, for every grade (the report's paragraph "The approaches"),

```math
p_1\Pr\nolimits_0[X=x\mid D]\le\Pr\nolimits_1[X=x]\quad\text{and}\quad p_1\bigl(1-\Pr\nolimits_0[X=x\mid D]\bigr)\le 1-\Pr\nolimits_1[X=x]
```

Symbols and their parameters: $`\Pr_0[X=x\mid D]`$ is `default_profile_0`, $`\Pr_1[X=x]`$ is `profile_1`, $`p_1`$ is `pd_1`; the result is the dictionary of `qmm` with the extra keys
`accuracy_ratio_target` (the forecast accuracy ratio implied by the two profiles), `raw_survival_profile` and a `reference` naming equations 4.2, 4.6a and 4.6b.

- Units: both profiles nonnegative weights best first, `pd_1` in `(0, 1)`; the curve a probability per grade.
- Invariants: the curve's `pd` is `pd_1`; the fitted curve's accuracy ratio is `accuracy_ratio_target`; `ImproperModel` `invariant default profile: condition (4.6a) fails at grade(s) 1` (the grades are counted best
  first and named in the message) and `ImproperModel` when the implied accuracy ratio is not in `(0, 1)`; the refusals of `qmm` and of the profile and rate checks (`ValueError`).
- Golden: default profile `[0.05, 0.15, 0.30, 0.50]`, forecast profile `[0.3, 0.3, 0.25, 0.15]`, `pd_1 = 0.05`: first grade `0.007824`, `accuracy_ratio_target = 0.536842`.

### `riskvalidation.engines.pd_curve.invariant_accuracy_ratio`

```python
def invariant_accuracy_ratio(profile_1: Sequence[float], pd_1: float, ar_0: float) -> dict: ...
```

Approach (4.3), `AR1 = AR0`: `qmm` to the forecast PD and the estimation accuracy ratio, the survival profile approximated by the forecast unconditional profile (Tasche's section 4.2.2). The report
states it in words (the paragraph "The approaches": the invariant accuracy ratio fits the smoothing to $`p_1`$ and $`\mathrm{AR}_0`$) and has no equation of its own for it. Symbols and their parameters: the
forecast profile is `profile_1`, $`p_1`$ is `pd_1`, $`\mathrm{AR}_0`$ is `ar_0`; the result is the dictionary of `qmm` with its `reference` naming equation 4.3.

- Units: `profile_1` best first; `pd_1` and `ar_0` in `(0, 1)`.
- Invariants: the curve's `pd` is `pd_1` and its `accuracy_ratio` is `ar_0` to `1e-12`; `ValueError` `the target accuracy ratio must lie in (0, 1)` and the other refusals of `qmm`.
- Golden: forecast profile `[0.3, 0.3, 0.25, 0.15]`, `pd_1 = 0.05`, `ar_0 = 0.5`: first grade `0.009710`, last grade `0.153279`. Published (a data file): the 2010 cells of Tasche (2013) Table 7 for grades 1, 9 and 17
  to the printed fourth decimal (0.0004%, 0.1145%, 14.5179%), from the 2009 and 2010 S&P counts; the test skips with that reason when the file is absent.

### `riskvalidation.engines.pd_curve.scaled_pds`

```python
def scaled_pds(pd_curve_0: Sequence[float], profile_1: Sequence[float], pd_1: float) -> dict: ...
```

Approach (4.4), the scaled PDs, `Pr1[D | X = x] = c_PD Pr0[D | X = x]`, with the constant of (4.7a) (the report's equation of the paragraph "The approaches"):

```math
c_{\mathrm{PD}}=\frac{p_1}{\sum_x\Pr\nolimits_0[D\mid X=x]\,\Pr\nolimits_1[X=x]}
```

It is improper when a scaled PD reaches one. Symbols and their parameters: $`\Pr_0[D\mid X=x]`$ is `pd_curve_0`, $`\Pr_1[X=x]`$ is `profile_1`, $`p_1`$ is `pd_1`, $`c_{\mathrm{PD}}`$ is the key `c_pd`; the
keys `pd_curve` (the scaled curve), `default_profile` (the implied profile of (4.7b)) and `reference` complete the result.

- Units: `pd_curve_0` PDs in `(0, 1)`, `profile_1` best first, `pd_1` in `(0, 1)`; `c_pd` a positive number.
- Invariants: the scaled curve's unconditional PD on `profile_1` is `pd_1`; `ImproperModel` `scaled PDs: c_PD =` followed by the constant and the largest scaled PD (the text names a PD that is not a probability);
  `ValueError` for a curve or profile that is not proper, `a PD curve needs one PD in (0, 1) per grade, at least two grades`, and `the forecast PD must lie in (0, 1)`.
- Golden: curve `[0.005, 0.02, 0.06, 0.2]`, forecast profile `[0.3, 0.3, 0.25, 0.15]`, `pd_1 = 0.05`: `c_pd = 0.952381` and the worst grade `0.190476`.

### `riskvalidation.engines.pd_curve.scaled_likelihood_ratio`

```python
def scaled_likelihood_ratio(pd_curve_0: Sequence[float], pd_0: float, profile_1: Sequence[float], pd_1: float) -> dict: ...
```

Approach (4.5), `lambda1 = c_LR lambda0`, with `c_LR` the root of the equation of the report's paragraph "The approaches":

```math
1=\sum_x\frac{\Pr\nolimits_1[X=x]}{p_1+(1-p_1)\,c_{\mathrm{LR}}\,\lambda_0(x)}
```

whose right-hand side falls strictly from `1 / p_1` to 0 as `c_LR` grows, so the root exists, is unique and lies in the bracket (4.8b): the model is always proper. Symbols and their parameters: $`\Pr_1[X=x]`$ is
`profile_1`, $`p_1`$ is `pd_1`, $`\lambda_0`$ is `likelihood_ratio(pd_curve_0, pd_0)`, $`c_{\mathrm{LR}}`$ is the key `c_lr`; the keys `pd_curve` ((4.8d), `p1 / (p1 + (1 - p1) c_LR lambda0)`), `bracket`,
`default_profile` ((4.8c)) and `reference` complete the result.

- Units: `pd_curve_0` PDs in `(0, 1)`, `pd_0` and `pd_1` in `(0, 1)`, `profile_1` best first; `c_lr` positive.
- Invariants: the curve's unconditional PD on `profile_1` is `pd_1`; `c_lr` lies inside `bracket`; never improper; `ValueError` `the forecast PD must lie in (0, 1)` and the refusals of `likelihood_ratio` and of the
  profile checks.
- Golden: curve `[0.005, 0.02, 0.06, 0.2]`, `pd_0 = 0.04`, forecast profile `[0.3, 0.3, 0.25, 0.15]`, `pd_1 = 0.05`: `c_lr = 1.336104`, worst grade `0.191168`.

### `riskvalidation.engines.pd_curve.invariant_likelihood_ratio`

```python
def invariant_likelihood_ratio(pd_curve_0: Sequence[float], pd_0: float, *, pd_1: float | None = None, profile_1: Sequence[float] | None = None) -> dict: ...
```

Assumption (4.10), `lambda1 = lambda0`. Give exactly one of `pd_1` (case 2, Elkan's change in base rate; the curve is the one of the report's paragraph "The approaches", $`\Pr_1[D\mid X=x]=p_1/(p_1+(1-p_1)\lambda_0(x))`$) or
`profile_1` (case 3: the forecast PD is the unique solution of the equation of theorem 3.3):

```math
1=\sum_x\frac{\Pr[X=x]}{p+(1-p)\,\lambda(x)}
```

which has a solution in `[0, 1)` for a non-constant `lambda` if and only if `sum Pr[X = x] / lambda(x) >= 1` and `sum Pr[X = x] lambda(x) > 1` (the report states the same conditions in the paragraph "The model"). Symbols and their
parameters: $`\Pr[X=x]`$ is `profile_1`, $`\lambda`$ is `likelihood_ratio(pd_curve_0, pd_0)` and $`p`$ is the key `pd` of the result, found by a bracketed root; the keys `pd_curve` and `reference` complete it.

- Units: `pd_curve_0` PDs in `(0, 1)`, `pd_0` in `(0, 1)`, `pd_1` in `(0, 1)`; the result's `pd` a decimal.
- Invariants: with `pd_1` equal to `pd_0` the curve is the old curve; the odds move by the ratio of the base-rate odds; `ValueError` `give exactly one of pd_1 (case 2) or profile_1 (case 3)`; for case 3, `ValueError` `a constant
  likelihood ratio does not determine the unconditional PD (theorem 3.3)` and `ImproperModel` `theorem 3.3: sum Pr[X = x] / lambda(x)` (the conditions of (3.11b) fail, the two sums are printed) and `ImproperModel` when the
  solution is a PD of zero (3.11c).
- Golden: curve `[0.005, 0.02, 0.06, 0.2]`, `pd_0 = 0.04`: with `pd_1 = 0.05` the first grade `0.006307` and the worst `0.240000`; with the forecast profile `[0.3, 0.3, 0.25, 0.15]` the forecast `pd = 0.203234`.

### `riskvalidation.engines.pd_curve.invariant_pd_curve`

```python
def invariant_pd_curve(pd_curve_0: Sequence[float], profile_1: Sequence[float]) -> dict: ...
```

Assumption (4.12), `Pr1[D | X = x] = Pr0[D | X = x]`; the forecast PD follows from the forecast profile by (4.13), the equation of `unconditional_pd` on the forecast profile (the report states it in words in the paragraph "The
approaches": the old curve is kept and the PD follows from it). Tasche's section 4.4.1 warns that this carries the estimation period's unconditional PD into the forecast. Symbols and their parameters: $`\Pr_0[D\mid X=x]`$ is
`pd_curve_0`, $`\Pr_1[X=x]`$ is `profile_1`; the result keys are `pd_curve` (the old curve), `pd` and `reference`.

- Units: `pd_curve_0` PDs in `(0, 1)`, `profile_1` best first; `pd` a decimal.
- Invariants: the curve is returned unchanged; `pd = unconditional_pd(pd_curve_0, profile_1)`; `ValueError` `a PD curve needs one PD in (0, 1) per grade, at least two grades` and the refusals of `unconditional_pd`.
- Golden: curve `[0.005, 0.02, 0.06, 0.2]`, forecast profile `[0.3, 0.3, 0.25, 0.15]`: `pd = 0.052500` (`0.3 * 0.005 + 0.3 * 0.02 + 0.25 * 0.06 + 0.15 * 0.2`).

### `riskvalidation.engines.pd_curve.invariant_conditional_profiles`

```python
def invariant_conditional_profiles(default_profile_0: Sequence[float], survival_profile_0: Sequence[float], profile_1: Sequence[float], *, fit: str = 'least_squares') -> dict: ...
```

Assumption (4.9), both conditional profiles invariant (case 3, Tasche's section 4.4.2). The constraint (3.4a), `Pr1[X = x] = p1 Pr0[X = x | D] + (1 - p1) Pr0[X = x | N]`, is overdetermined, so the forecast PD is fitted. The least-squares fit
`p1*` of (4.14b), read in the code (the report states the approach in words in the paragraph "The approaches", "or the old conditional profiles are kept and $`p_1`$ is fitted by least squares or by minimum chi-square"):

```math
p_1^{*}=\operatorname{clip}_{[0,1]}\frac{\sum_x\bigl(\pi_{1,x}-s_x\bigr)\bigl(d_x-s_x\bigr)}{\sum_x\bigl(d_x-s_x\bigr)^2}
```

and with `fit="least_chi2"` the value that minimises the Pearson distance $`\sum_x(\pi_{1,x}-e_x)^2/e_x`$ with $`e_x=p_1d_x+(1-p_1)s_x`$. Symbols and their parameters: $`d_x`$ is `default_profile_0`, $`s_x`$ is
`survival_profile_0`, $`\pi_{1,x}`$ is `profile_1`, `fit` selects the criterion; the keys `pd` (the fitted $`p_1`$), `profile` (the implied rating profile $`e_x`$ of (4.15)), `pd_curve` ((4.16), $`p_1d_x/e_x`$), `fit` and `reference` are returned.
Test the implied profile with `profile_chi2` before using the curve.

- Units: three profiles best first, nonnegative; `fit` one of two strings; `pd` in `(0, 1)`.
- Invariants: `ValueError` `identical conditional profiles do not determine a forecast PD`, `ValueError` `fit is "least_squares" or "least_chi2"`, and `ImproperModel` `invariant conditional profiles: the fitted forecast PD` when
  the fitted PD is 0 or 1 (it is clipped to the bounds) or the implied profile has a zero weight.
- Golden: default profile `[0.05, 0.15, 0.30, 0.50]`, survival profile of the four-grade example (`implied_survival_profile`), forecast profile `[0.3, 0.3, 0.25, 0.15]`: least squares `pd = 0.222857`, least chi-square `pd = 0.203501`.

### `riskvalidation.engines.pd_curve.profile_chi2`

```python
def profile_chi2(counts: Sequence[int], profile: Sequence[float]) -> dict: ...
```

Pearson's chi-square test of grade counts against a rating profile, with `k - 1` degrees of freedom: the check Tasche's section 4.4.2 asks for before a profile implied by (4.15) is used (Table 8 gives its p-values).
With $`n_x`$ the counts, $`N=\sum_x n_x`$ and $`\pi_x`$ the profile tested against (the report states the statistic for the default numbers in the paragraph "Goodness of fit"; this function applies it to the grade counts):

```math
T=\sum_x\frac{(n_x-N\pi_x)^2}{N\pi_x},\qquad p=\Pr\bigl(\chi^2_{k-1}\ge T\bigr)
```

Symbols and their parameters: $`n_x`$ is `counts`, $`\pi_x`$ is `profile` (normalised), `statistic` is $`T`$, `dof` is $`k-1`$ and `p_value` is $`p`$; the key `reference` cites Pearson (1900) and Tasche (2013) section 2.1.

- Units: `counts` nonnegative integers (a float is accepted), one per grade; `profile` positive weights; `statistic` and `p_value` as above, `dof` an integer.
- Invariants: `ValueError` `counts need non-negative values with a positive sum`, `ValueError` `the profile tested against needs a positive weight in every grade`, `ValueError` `every per-grade input needs one value per grade`.
- Golden: counts `[310, 290, 260, 140]` against the profile `[0.3, 0.3, 0.25, 0.15]`: `statistic = 1.733333`, `dof = 3`, `p_value = 0.629549`.

## Module `riskvalidation/engines/low_default.py`

Most prudent estimation of PDs for low-default portfolios (Pluto and Tasche 2005). Grades are ordered best first. The PD of grade `i` is estimated as an upper confidence bound at level `gamma` under the most
prudent assumption that every grade from `i` downward has the same PD, so the obligors and defaults of grades `i` to `K` are pooled: `pooled_obligors` and `pooled_defaults` are the reversed cumulative sums. The bounds are monotone
across grades by construction. The choice of `gamma` is the caller's (the paper notes that levels below 95% seem more appropriate). The package `riskvalidation.engines` does not re-export these names.

### `riskvalidation.engines.low_default.most_prudent_pd`

```python
def most_prudent_pd(obligors: Sequence[int], defaults: Sequence[int], gamma: float, rho: float = 0.0) -> dict: ...
```

With $`N`$ pooled obligors and $`D`$ pooled defaults and independent defaults the bound is the largest $`p`$ with the upper Clopper-Pearson relation (the equation of the report's paragraph "Grades without defaults: the most prudent estimate"):

```math
1-\gamma=\sum_{i=0}^{D}\binom{N}{i}p^{i}(1-p)^{N-i}
```

which is the $`\gamma`$-quantile of $`\mathrm{Beta}(D+1,N-D)`$ and, for $`D=0`$, $`p=1-(1-\gamma)^{1/N}`$. For asset correlation `rho` in the one-factor model, given the systematic factor $`Y=y`$ the defaults are independent with
probability $`p(y)=\Phi\bigl((\Phi^{-1}(p)-\sqrt{\rho}\,y)/\sqrt{1-\rho}\bigr)`$ and the bound solves (the next equation of the same paragraph; the engine integrates with Gauss-Hermite quadrature of 256 nodes):

```math
1-\gamma=\int_{-\infty}^{\infty}\varphi(y)\sum_{i=0}^{D}\binom{N}{i}\,p(y)^{i}\bigl(1-p(y)\bigr)^{N-i}\,\mathrm{d}y
```

Symbols and their parameters: $`\gamma`$ is `gamma`, $`\rho`$ is `rho` (0 selects the first equation), $`N`$ and $`D`$ are the `pooled_obligors` and `pooled_defaults` of each grade, and $`p`$ is the entry of `pd` for the grade; the keys
`gamma`, `rho` and `reference` (Pluto and Tasche) complete the result.

- Units: `obligors` and `defaults` integer counts per grade, best first, `0 <= defaults <= obligors`; `gamma` in `(0, 1)`; `rho` in `[0, 1)`; `pd` one bound per grade, nondecreasing towards the worst grade.
- Invariants: monotone; a pool with every obligor in default has the bound 1; `ValueError` `gamma must lie in (0, 1)`, `ValueError` `rho must lie in [0, 1)`, `ValueError` `obligors and defaults are one number per grade` for lists of unequal
  length or empty, `ValueError` `each grade needs obligors > 0 and 0 <= defaults <= obligors`. No draw is made: the function has no `seed`.
- Golden: published, Pluto and Tasche (2005) printed percent to two decimals, with `obligors = (100, 400, 300)` (grades A, B, C): grade A with no defaults at 50% is `0.09` (Table 1) and at 99.9% `0.86`; with defaults `(0, 2, 1)` at 50% `0.46` and at 99.9% `1.62`
  (Table 4; the printed 0.65 of Table 4 at 75% is a misprint, the exact bound is 0.64, and the page leaves that cell out); with asset correlation 12% and no defaults at 50% grade A is `0.15` (Table 7). Computed: defaults `(0, 2, 1)`, `gamma = 0.90`, grade A `0.008332`, grade C `0.012903`, `pooled_obligors = [800, 700, 300]`.

### `riskvalidation.engines.low_default.most_prudent_pd_scaled`

```python
def most_prudent_pd_scaled(obligors: Sequence[int], defaults: Sequence[int], gamma: float, rho: float = 0.0, *, target: str | float = 'upper_bound') -> dict: ...
```

The most prudent bounds scaled by Pluto and Tasche's section 5: one factor `K` for every grade such that the obligor-weighted mean of the scaled bounds meets a target (the report's equation of the paragraph "Grades without defaults: the most
prudent estimate", the scaling equation):

```math
K\,\frac{\sum_j n_j\,\hat p_j}{\sum_j n_j}=\mathrm{PD}_{\text{target}},\qquad \hat p_{j,\text{scaled}}=K\,\hat p_j
```

Symbols and their parameters: $`n_j`$ is `obligors[j]`, $`\hat p_j`$ is the unscaled bound (the key `unscaled`), $`K`$ is the key `k`, $`\mathrm{PD}_{\text{target}}`$ is the key `target` (a number), and $`\hat p_{j,\text{scaled}}`$ is
the entry of `pd`. The `target` argument selects the PD: `"central_tendency"` the observed portfolio default rate (Tables 9 and 10; at least one default is needed), `"upper_bound"` the bound of the whole portfolio at the same level, which
is the best grade's (Tables 11 and 12, the paper's proposal), or a number in `(0, 1)`; the key `target_kind` names the choice. Scaling keeps the order and the ratios of the bounds and gives up their reading as confidence bounds.

- Units: as `most_prudent_pd`; `k` positive and unitless; `pd` the scaled bounds.
- Invariants: the obligor-weighted mean of `pd` equals `target` to `1e-12`; `ValueError` `scaling to the central tendency needs at least one default (section 5)`, `ValueError` `target is "central_tendency", "upper_bound" or a PD in (0, 1)`,
  `ValueError` `the scaling target must lie in (0, 1)` for a number outside `(0, 1)`, and the refusals of `most_prudent_pd`.
- Golden: published, with `obligors = (100, 400, 300)`, defaults `(0, 2, 1)`, `gamma = 0.90`, `rho = 0`: to the central tendency `K = 0.35` and grade A `0.29` (Table 9); to the upper bound `K = 0.78` and grade A `0.65` (Table 11). Computed: the upper-bound factor `0.783083`.

### `riskvalidation.engines.low_default.most_prudent_pd_multiperiod`

```python
def most_prudent_pd_multiperiod(obligors: Sequence[int], defaults: Sequence[int], gamma: float, *, rho: float, theta: float, years: int, n_sim: int = 100000, seed: int = 0) -> dict: ...
```

Pluto and Tasche's section 6: the bound from a cohort observed for `years` years, with `defaults` the defaults of each grade over the whole period. The systematic factors of the years are standard normal with correlation
$`\mathrm{corr}(S_s,S_t)=\vartheta^{|s-t|}`$; an obligor defaults within the period with probability $`\pi=1-\prod_{t=1}^{T}\bigl(1-p(S_t)\bigr)`$ and the bound is the largest $`p`$ with (the report's closing sentence of the paragraph "Grades without
defaults: the most prudent estimate"):

```math
1-\gamma\le\sum_{\ell=0}^{D}\binom{N}{\ell}\,\mathbb{E}\bigl[\pi^{\ell}(1-\pi)^{N-\ell}\bigr]
```

Symbols and their parameters: $`\gamma`$ is `gamma`, $`\vartheta`$ is `theta`, $`T`$ is `years`, $`\rho`$ is `rho` (the asset correlation inside $`p(S_t)`$), $`N`$ and $`D`$ are the pooled counts of each grade; the expectation is a Monte Carlo average over
`n_sim` factor paths drawn with `seed`, the same paths for every $`p`$ (so the bound is a smooth function of $`p`$). The same `seed`, `n_sim` and inputs give the same draw and the same bounds, and another `seed` gives other bounds; the keys `theta`, `years`, `n_sim`, `seed`,
`gamma`, `rho`, `pd`, `pooled_obligors`, `pooled_defaults` and `reference` are returned.

- Units: as `most_prudent_pd`; `rho` in `(0, 1)` (0 is refused here), `theta` in `[0, 1)`, `years` a positive integer, `n_sim` at least 1000; `pd` one bound per grade.
- Invariants: the same `seed` gives the same draw; a pool whose defaults reach its obligors has the bound 1; `ValueError` `rho must lie in (0, 1)`, `ValueError` `theta must lie in [0, 1)`, `ValueError` `years >= 1 and n_sim >= 1000`, `ValueError` `gamma must lie in (0, 1)` and the refusals of `most_prudent_pd`.
- Golden: published, Pluto and Tasche (2005) Table 13 (no defaults, five years, `rho = 0.12`, `theta = 0.3`): the engine's bound is at most the printed value and at least 94% of it at the 99% and 99.9% levels (the table prints 0.55% for grade A at 99.9%). Computed, `seed = 5`,
  `n_sim = 100000`, `gamma = 0.999`: grade A `0.005355`, grade C `0.011880`.

## Module `riskvalidation/validation/calibration.py`

PD calibration tests: is the default rate the model predicted the one that occurred? BCBS Working Paper 14 (2005): "at present no really powerful tests of adequate calibration are currently available", so the tests come in families with different assumptions (one grade or all grades, one period or several, independent or
correlated defaults) and are read together, never one alone. Each registered test is built by `riskvalidation.core.build.make_result` from the statistic and the policy. The package `riskvalidation.validation` re-exports these names; this page documents each under the defining module, `riskvalidation.validation.calibration`.

### `riskvalidation.validation.calibration.default_count_sf`

```python
def default_count_sf(k: int, n: int, pd: float, rho: float = 0.0) -> float: ...
```

The survival function of the default count, `P(D >= k)` for `n` obligors with PD `pd` and asset correlation `rho` (binomial when `rho` is 0). Under the Vasicek one-factor model the count is a binomial mixture (the first equation of the report's paragraph "Calibration of the probability of default"):

```math
P(D\ge k)=\int_{-\infty}^{\infty}P\bigl(\mathrm{Bin}(N,\mathrm{PD}(x))\ge k\bigr)\,\varphi(x)\,\mathrm{d}x,\qquad
\mathrm{PD}(x)=\Phi\Bigl(\frac{\Phi^{-1}(\mathrm{PD})-\sqrt{\rho}\,x}{\sqrt{1-\rho}}\Bigr)
```

where the engine evaluates the integral with Gauss-Hermite quadrature of 256 nodes. Symbols and their parameters: $`k`$ is `k`, $`N`$ is `n`, $`\mathrm{PD}`$ is `pd`, $`\rho`$ is `rho` and $`P(D\ge k)`$ is the result.

- Units: `k` and `n` integers; `pd` in `(0, 1)`; `rho` in `[0, 1)`; the result a probability.
- Invariants: `1.0` for `k <= 0`; nonincreasing in `k`; equal to `scipy.stats.binom.sf(k - 1, n, pd)` for `rho = 0`; `ValueError` `asset correlation must lie in [0, 1)` for `rho` outside the interval (the check runs for `k > 0` and a nonzero `rho`).
- Golden: `default_count_sf(19, 1000, 0.01) = 0.006905` and `default_count_sf(18, 1000, 0.01) = 0.013833`; with `rho = 0.05`, `default_count_sf(35, 1000, 0.01, 0.05) = 0.009261` and `default_count_sf(34, 1000, 0.01, 0.05) = 0.010781`. The smallest `k` with `P(D >= k) <= 0.01` is the critical count of the next sections.

### `riskvalidation.validation.calibration.pd_binomial`

```python
def pd_binomial(n: int, d: int, pd: float, *, q: float = 0.99, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The exact one-sided binomial test, $`p=P(\mathrm{Bin}(N,\mathrm{PD})\ge D)`$ (the report's paragraph "Calibration of the probability of default": the binomial test has this p-value under independent defaults, and its size can be much larger than its level when defaults are correlated). Symbols and their parameters: $`N`$ is
`n`, $`D`$ is `d`, $`\mathrm{PD}`$ is `pd`; `statistic` is `D`, `p_value` is $`p`$, `n` and `n_events` are `N` and `D`; `extras` carries `critical_count` (the smallest `k` with `P(D >= k) <= 1 - q`), `confidence` (`q`) and `expected_defaults` (`N * PD`); `notes` states the independence assumption.

- Registry: test id `pd.binomial`; policy key `pd.binomial`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the true PD exceeds the PD applied).
- Units: `n` and `d` non-negative integers with `d <= n`; `pd` in `(0, 1)`; `q` the confidence level of the critical count; the result as above.
- Invariants: the test rejects at `d >= critical_count`; `ValueError` `default counts cannot exceed obligor counts`, `ValueError` `pd must lie strictly between 0 and 1`, `ValueError` `obligor and default counts must have the same shape`, `ValueError` `obligor counts must be non-negative integers`.
- Golden: published, BCBS WP14 (2005) appendix, PD 1%, N 1,000, confidence 99%: `critical_count` 19 (the test rejects at 19 defaults: `p_value = 0.006905` at `d = 19`). Computed: `pd_binomial(1000, 10, 0.01).p_value = 0.542699`.

### `riskvalidation.validation.calibration.pd_binomial_vasicek`

```python
def pd_binomial_vasicek(n: int, d: int, pd: float, rho: float, *, q: float = 0.99, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The binomial test under the Vasicek one-factor mixture of `default_count_sf` (the correction of the working paper; the asset correlation is an assumption to document). The test rejects when the default count is at least the critical count `k*` of the report's second equation of the paragraph "Calibration of the probability of default":

```math
k^{*}=\min\{k:\;P(D\ge k)\le 1-q\}
```

Symbols and their parameters: $`q`$ is `q`, $`P(D\ge k)`$ is `default_count_sf(k, n, pd, rho)`, $`k^{*}`$ is `extras["critical_count"]`; `p_value` is `default_count_sf(d, n, pd, rho)`, `statistic` is `d`; `extras` also carries `confidence`, `rho` and `large_n_critical_count` (the large-sample approximation `N Phi((Phi^{-1}(PD) + sqrt(rho) Phi^{-1}(q)) / sqrt(1 - rho))`); `notes` states that the asset correlation is a modelling assumption.

- Registry: test id `pd.binomial_vasicek`; policy key `pd.binomial_vasicek`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction.
- Units: as `pd_binomial` plus `rho` in `[0, 1)`.
- Invariants: at the critical count the p-value is at most `1 - q` and one default fewer it is above; `ValueError` `asset correlation must lie in [0, 1)`, and the refusals of `pd_binomial` for the counts and the PD.
- Golden: published, BCBS WP14 (2005) appendix, PD 1%, N 1,000, confidence 99%: `critical_count` 35 at `rho` = 0.05, `critical_count` 49 at 0.10, `critical_count` 63 at 0.15 and `critical_count` 77 at 0.20 (`critical_count` 19 at `rho` = 0, the listing of `pd_binomial`): the critical counts are 19, 35, 49, 63 and 77 for asset correlations of 0, 5, 10, 15 and 20 percent. At `d = 35`, `rho = 0.05`: `p_value = 0.009261`, red.

### `riskvalidation.validation.calibration.pd_jeffreys`

```python
def pd_jeffreys(n: int, d: int, pd: float, *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The one-sided Jeffreys test of the ECB (2019, section 2.5.3.1): the Beta(1/2, 1/2) prior gives the true probability the posterior Beta(D + 1/2, N - D + 1/2), and the p-value is the posterior probability that the true probability is below the one applied (equation of the report's paragraph "Calibration of the probability of default"; the interval logic is that of Brown, Cai and DasGupta 2001):

```math
p_{\mathrm{J}}=F_{\mathrm{Beta}(D+\frac12,\,N-D+\frac12)}(\mathrm{PD})
```

Symbols and their parameters: $`N`$ is `n`, $`D`$ is `d`, $`\mathrm{PD}`$ is `pd`, $`F`$ is the distribution function of the posterior and $`p_{\mathrm{J}}`$ is `p_value`; `statistic` is the default rate `D / N`; `extras` carries `pd_applied`, `default_rate`, `posterior_q025` and `posterior_q975` (the equal-tailed 95% posterior interval).

- Registry: test id `pd.jeffreys`; policy key `pd.jeffreys`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the PD is underestimated).
- Units: `n` and `d` non-negative integers with `d <= n`; `pd` in `(0, 1)`.
- Invariants: equals `scipy.special.betainc(d + 1/2, n - d + 1/2, pd)`; decreasing in `d` at a fixed `n` and `pd`; `ValueError` `the Jeffreys test needs at least one obligor` for `n = 0`, `ValueError` `default counts cannot exceed obligor counts`, `ValueError` `obligor counts must be non-negative integers`, `ValueError` `pd must lie strictly between 0 and 1`.
- Golden: `n = 1000`, `d = 12`, `pd = 0.01`: `p_value = 0.252381` (green), posterior interval `[0.006576, 0.020234]`.

### `riskvalidation.validation.calibration.pd_jeffreys_grades`

```python
def pd_jeffreys_grades(n: Sequence[int], d: Sequence[int], pd: Sequence[float], *, grades: Sequence[str] | None = None, policy: Policy | None = None, model_id: str | None = None) -> list[TestResult]: ...
```

`K + 1` Jeffreys tests: one per grade and one for the portfolio (ECB 2019, section 2.5.3.1). The portfolio PD is the obligor-weighted average of the grade PDs, $`\mathrm{PD}_{\mathrm{port}}=\sum_i n_i\,\mathrm{PD}_i/\sum_i n_i`$, the average PD across customers; the report states no equation for the list. A grade with no
obligors is skipped. The function is not registered: each element is the result of `pd_jeffreys` with its `segment` set to the label of the grade (`grade 1`, `grade 2`, ... unless `grades` gives the labels) or to `portfolio`.

- Registry: the elements carry test id `pd.jeffreys` and policy key `pd.jeffreys`, decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise; a small p-value is the bad direction (see `pd_jeffreys`).
- Units: `n`, `d`, `pd` of one length `K`; `grades` `K` labels or `None`; the result a list of `K` results and the portfolio result.
- Invariants: the last element is the portfolio test; `ValueError` `pd must have one value per grade` and `ValueError` `expected 3 labels, got 2` (the count in the message is the number of grades and of labels given), and the refusals of `pd_jeffreys`.
- Golden: `n = [100, 300, 600]`, `d = [1, 5, 20]`, `pd = [0.005, 0.02, 0.03]`, grades `A`, `B`, `C`: the grade A `p_value = 0.198747`; the portfolio `pd_applied = 0.024500` and its `p_value = 0.368405`.

### `riskvalidation.validation.calibration.pd_chi2_grades`

```python
def pd_chi2_grades(n: Sequence[int], d: Sequence[int], pd: Sequence[float], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The chi-square test over grades of the working paper (equation of the report's paragraph "Calibration of the probability of default"), asymptotically chi-square with as many degrees of freedom as populated grades under independent defaults within and between grades:

```math
T=\sum_{i}\frac{(n_i p_i-d_i)^2}{n_i p_i(1-p_i)}
```

Symbols and their parameters: $`n_i`$ is `n[i]`, $`d_i`$ is `d[i]`, $`p_i`$ is `pd[i]`; grades with no obligors are dropped; `statistic` is $`T`$, `p_value` is the chi-square upper tail at `extras["dof"]` (the number of populated grades), `n` and `n_events` are the sums of the kept `n` and `d`. `notes` states that the working paper expects the test to understate the true type I error under default dependence.

- Registry: test id `pd.chi2_grades`; policy key `pd.chi2_grades`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction.
- Units: `n`, `d` integer counts per grade, `pd` in `(0, 1)` per grade.
- Invariants: `dof` is the number of grades with `n > 0`; `ValueError` `pd must lie strictly between 0 and 1`, `ValueError` `default counts cannot exceed obligor counts`, `ValueError` `obligor and default counts must have the same shape`.
- Golden: `n = [100, 200]`, `d = [2, 10]`, `pd = [0.01, 0.04]`: `statistic = 1.530934` (`1 / 0.99 + 4 / 7.68`), `p_value = 0.465117`, `dof = 2`.

### `riskvalidation.validation.calibration.pd_default_profile`

```python
def pd_default_profile(n: Sequence[int], d: Sequence[int], pd: Sequence[float], *, n_sim: int = 100000, seed: int = 0, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The chi-square test of the default profile of Tasche (2013), sections 3.3 and 4.2.5: given the total $`D=\sum_i d_i`$ the default counts by grade are multinomial with the implied profile $`q_i=n_ip_i/\sum_j n_jp_j`$ (equation (3.5b), `implied_default_profile`), and Pearson's statistic (the report's paragraph "Goodness of fit" of the subsection on the
approaches of Tasche, which the test catalogue repeats):

```math
T=\sum_x\frac{(d_x-D\,q_x)^2}{D\,q_x},\qquad p_{\mathrm{MC}}=\frac{1+\#\{T^{*}\ge T\}}{n_{\mathrm{sim}}+1}
```

Symbols and their parameters: $`d_x`$ is `d[x]`, $`D`$ the sum of `d`, $`q_x`$ is `extras["implied_default_profile"]` (the populated grades), $`T`$ is `statistic`, $`n_{\mathrm{sim}}`$ is `n_sim`; $`T^{*}`$ are the statistics of `n_sim` multinomial samples drawn with `seed`; `p_value` is
$`p_{\mathrm{MC}}`$; `extras` also carries `n_sim`, `seed`, `mc_standard_error` (`sqrt(p (1 - p) / n_sim)`), `dof` (populated grades minus one) and `p_value_asymptotic` (the chi-square tail at `dof`, kept for reference). The test sees the shape of the curve and not its level; read it with a level test such as `pd_binomial`. The same `seed` gives the same draw,
the same p-value and the same standard error; another `seed` gives another p-value.

- Registry: test id `pd.default_profile`; policy key `pd.default_profile`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the defaults fall on the grades differently from the implied profile).
- Units: counts per grade (best first), `pd` in `(0, 1)`; `n_sim` an integer at least 1000; `seed` an integer; `p_value` in `(0, 1]` and never below `1 / (n_sim + 1)`.
- Invariants: grades with no obligors are dropped; `ValueError` `n_sim must be at least 1000`, `ValueError` `the default profile needs at least one default and two populated grades`, `ValueError` `pd needs one value per grade`, `ValueError` `pd must lie strictly between 0 and 1`.
- Golden: `n = [100, 400, 300]`, `d = [1, 2, 0]`, `pd = [0.003, 0.01, 0.02]`, `n_sim = 100000`: `statistic = 11.877778`; `seed = 0` gives `p_value = 0.015620` (amber) and `seed = 1` gives `p_value = 0.015880`; `p_value_asymptotic = 0.002635`. Published (a data file): with the 2009 S&P counts and the smoothed curve the test gives the 9% of Tasche (2013) section 3.3, within the Monte Carlo error of the paper's own run.

### `riskvalidation.validation.calibration.pd_hosmer_lemeshow`

```python
def pd_hosmer_lemeshow(defaults: Sequence[int], pd: Sequence[float], *, groups: int = 10, fitted: bool = False, dof: int | None = None, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The Hosmer-Lemeshow test (1980): the obligors are sorted by predicted PD (a stable sort) and split into `G` groups of equal size by `numpy.array_split`, with observed defaults $`O_g`$, expected defaults $`E_g=\sum_{j\in g}p_j`$ and size $`m_g`$ (the equation of the report's paragraph "Calibration of the probability of default"):

```math
\mathrm{HL}=\sum_{g=1}^{G}\frac{(O_g-E_g)^2}{E_g\,(1-E_g/m_g)}
```

referred to a chi-square law with `G` degrees of freedom for PDs given before the outcomes (validation: each standardised group difference is asymptotically an independent chi-square variable with one degree of freedom, BCBS WP14), `G - 2` when `fitted` is true (the PDs were estimated on these same observations, the original in-sample statistic), or `dof` when given; the choice is recorded in `extras["dof"]` and `extras["fitted"]`. Symbols
and their parameters: `defaults` is $`O`$ per obligor (0 or 1), `pd` is $`p_j`$, `groups` is $`G`$; `statistic` is $`\mathrm{HL}`$, `p_value` the chi-square upper tail.

- Registry: test id `pd.hosmer_lemeshow`; policy key `pd.hosmer_lemeshow`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the predicted probabilities are miscalibrated in at least one group).
- Units: `defaults` an array of 0 and 1; `pd` in `(0, 1)`, one per obligor; `groups` an integer from 3 to the sample size.
- Invariants: on independent samples with the true PDs, the `G - 2` choice rejects far more often than the nominal level (the engine's size harness); `ValueError` `groups must be at least 3 and at most the sample size`, `ValueError` `defaults and pd must have the same length`, `ValueError` `defaults must contain only 0 and 1, got values`, `ValueError` `pd must lie strictly between 0 and 1`.
- Golden: `defaults = [0,0,0,1,0,0,1,0,1,0,1,1]`, `pd = [0.02,0.03,0.05,0.08,0.1,0.12,0.15,0.2,0.25,0.3,0.4,0.5]`, `groups = 3`: `statistic = 6.888923`, `p_value = 0.075524` with 3 degrees of freedom and `p_value = 0.008673` with `fitted = True` (1 degree of freedom).

### `riskvalidation.validation.calibration.pd_spiegelhalter`

```python
def pd_spiegelhalter(defaults: Sequence[int], pd: Sequence[float], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The Spiegelhalter (1986) test on the forecasts $`f_j`$ and outcomes $`d_j`$ without binning (the equation of the report's paragraph "Calibration of the probability of default"):

```math
E(\mathrm{BS})=\frac1N\sum_j f_j(1-f_j),\qquad \mathrm{Var}(\mathrm{BS})=\frac1{N^2}\sum_j f_j(1-f_j)(1-2f_j)^2,\qquad Z=\frac{\mathrm{BS}-E(\mathrm{BS})}{\sqrt{\mathrm{Var}(\mathrm{BS})}}
```

with $`\mathrm{BS}`$ the observed Brier score and the p-value the upper normal tail. Symbols and their parameters: $`f_j`$ is `pd[j]`, $`d_j`$ is `defaults[j]`, $`N`$ is the sample size; `statistic` is $`Z`$, `p_value` is `1 - Phi(Z)`; `extras` carries `brier_observed`, `brier_expected` and `brier_variance`.

- Registry: test id `pd.spiegelhalter`; policy key `pd.spiegelhalter`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the forecasts are miscalibrated).
- Units: as `pd_hosmer_lemeshow` without `groups`; one-sided.
- Invariants: `ValueError` `defaults and pd must have the same length`, `ValueError` `defaults must contain only 0 and 1, got values`, `ValueError` `pd must lie strictly between 0 and 1`.
- Golden: `defaults` and `pd` of `pd_hosmer_lemeshow`: `statistic = 1.997684`, `p_value = 0.022875`, `brier_observed = 0.241633`, `brier_expected = 0.128367`.

### `riskvalidation.validation.calibration.pd_brier`

```python
def pd_brier(defaults: Sequence[int], pd: Sequence[float], *, groups: Sequence[str] | None = None, bins: int = 10, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The Brier score (1950) with the Murphy (1973) decomposition, exact when the forecasts are constant within each group. The report names the decomposition and states no equation for it (the paragraph "Calibration of the probability of default" says the Brier score decomposes exactly into reliability, resolution and uncertainty); the formula implemented, read in the module, is

```math
\mathrm{BS}=\frac1N\sum_j (f_j-d_j)^2=\underbrace{\frac1N\sum_k n_k(\bar f_k-\bar d_k)^2}_{\text{reliability}}-\underbrace{\frac1N\sum_k n_k(\bar d_k-\bar d)^2}_{\text{resolution}}+\underbrace{\bar d(1-\bar d)}_{\text{uncertainty}}
```

Symbols and their parameters: $`f_j`$ is `pd[j]`, $`d_j`$ is `defaults[j]`, $`k`$ indexes the groups (the labels of `groups`, or `bins` quantile bins of the forecast), $`n_k`$ the group size, $`\bar f_k`$ and $`\bar d_k`$ the group means and $`\bar d`$ the sample default rate; `metric` is $`\mathrm{BS}`$; `extras` carries `reliability`,
`resolution`, `uncertainty`, `brier_skill` (`1 - BS / uncertainty`, `null` when the uncertainty is 0) and `decomposition_exact`.

- Registry: test id `pd.brier`; policy key `pd.brier`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for this test: the light is `not_evaluated` with the reason in `notes`; the case reads the metric.
- Units: `defaults` 0 or 1, `pd` in `(0, 1)`; `groups` one label per obligor or `None`; `bins` an integer; `metric` in `[0, 1]`.
- Invariants: with forecasts constant within each group `metric = reliability - resolution + uncertainty` to `1e-12` and `decomposition_exact` is true; `ValueError` `groups must have one label per obligor`, `ValueError` `defaults and pd must have the same length`, `ValueError` `defaults must contain only 0 and 1, got values`, `ValueError` `pd must lie strictly between 0 and 1`.
- Golden: `defaults = [0,0,1,0,1,1]`, `pd = [0.1,0.1,0.1,0.6,0.6,0.6]`, `bins = 2`: `metric = 0.251667`, `reliability = 0.029444`, `resolution = 0.027778`, `uncertainty = 0.250000`.

### `riskvalidation.validation.calibration.pd_ece`

```python
def pd_ece(defaults: Sequence[int], pd: Sequence[float], *, bins: int = 10, binning: str = 'quantile', policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The expected calibration error (Naeini, Cooper and Hauskrecht 2015; Guo et al. 2017): the weighted mean absolute gap between the observed default rate and the mean forecast over bins. The report names it (the paragraph "Calibration of the probability of default": the error averages the absolute gap over `M` quantile bins) and states no equation; the formula implemented, read in the module, is

```math
\mathrm{ECE}=\sum_{m=1}^{M}\frac{|B_m|}{N}\,\bigl|\bar d_m-\bar f_m\bigr|
```

Symbols and their parameters: $`B_m`$ is bin `m` (`bins` bins by quantile of the forecast, or `bins` equal-width bins of `[0, 1]` when `binning = "uniform"`; an empty bin is skipped), $`\bar d_m`$ and $`\bar f_m`$ the observed rate and the mean `pd` in the bin, $`N`$ the sample size; `metric` is
$`\mathrm{ECE}`$ and `extras["bins"]` lists `n`, `mean_pd` and `default_rate` per bin.

- Registry: test id `pd.ece`; policy key `pd.ece`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for this test: the light is `not_evaluated` with the reason in `notes`; the case reads the metric.
- Units: as `pd_brier`; `binning` one of two strings; `metric` in `[0, 1]`.
- Invariants: 0 for a forecast equal to the observed rate in every bin; `ValueError` `binning must be 'quantile' or 'uniform'`, `ValueError` `defaults and pd must have the same length`, `ValueError` `pd must lie strictly between 0 and 1`.
- Golden: `defaults = [0,0,1,0,1,1]`, `pd = [0.1,0.1,0.1,0.6,0.6,0.6]`, `bins = 2`: `metric = 0.150000` (`0.5 * |1/3 - 0.1| + 0.5 * |2/3 - 0.6|`).

## Module `riskvalidation/validation/discrimination.py`

Discriminatory power: does the model rank defaulters as riskier than non-defaulters? Inputs are risk-oriented: a higher value means a riskier obligor (a PD, a score oriented to risk, or a rating grade number where higher is worse). Ties get half credit, as in the Mann-Whitney statistic. The package `riskvalidation.validation`
re-exports these names; this page documents each under `riskvalidation.validation.discrimination`.

### `riskvalidation.validation.discrimination.auc_with_variance`

```python
def auc_with_variance(risk: Sequence[float], defaults: Sequence[int]) -> tuple[float, float, int, int]: ...
```

The area under the ROC curve and the ECB variance. With $`A`$ the defaulters and $`B`$ the non-defaulters the area is the Mann-Whitney statistic with $`u_{a,b}`$ equal to 1, 1/2 or 0 as the risk of $`a`$ is above, equal to or below that of $`b`$ (Hanley and McNeil 1982); the structural components $`V_{10}(a)`$ and $`V_{01}(b)`$ give the variance (the first equation of the report's paragraph "Discriminatory power"):

```math
\mathrm{AUC}=\frac{1}{|A||B|}\sum_{a\in A}\sum_{b\in B}u_{a,b},\qquad
s^2=\frac{\widehat{\mathrm{var}}(V_{10})}{|A|}+\frac{\widehat{\mathrm{var}}(V_{01})}{|B|}
```

with $`V_{10}(a)=|B|^{-1}\sum_bu_{a,b}`$ and $`V_{01}(b)=|A|^{-1}\sum_au_{a,b}`$ and the unbiased sample variances (a class of one has variance 0). Symbols and their parameters: $`\mathrm{AUC}`$ is the first element of the returned tuple, $`s^2`$ the second, $`|A|`$ the third (defaulters) and $`|B|`$ the fourth (non-defaulters); `risk` is the score and `defaults` the 0 and 1 outcome.

- Units: `risk` finite floats, `defaults` 0 or 1, equal lengths; the AUC in `[0, 1]`, the variance nonnegative, the counts integers.
- Invariants: equals `scipy.stats.mannwhitneyu(defaulters, survivors).statistic / (|A| |B|)`; `ValueError` `discrimination needs at least one defaulter and one non-defaulter`, `ValueError` `risk and defaults must have the same length`, `ValueError` `risk contains non-finite values`, `ValueError` `defaults must contain only 0 and 1, got values`.
- Golden: `risk = [1,2,3,4,5,6]`, `defaults = [0,0,1,0,1,1]`: AUC `0.888889` and `s2 = 0.024691`, `|A| = |B| = 3`; with ties, `risk = [1,2,2,3]`, `defaults = [0,1,0,1]`: AUC `0.875000` and `s2 = 0.031250`.

### `riskvalidation.validation.discrimination.disc_auc`

```python
def disc_auc(risk: Sequence[float], defaults: Sequence[int], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The AUC with the ECB standard error, the Gini form (the accuracy ratio, which equals Somers' D) and a normal 95% interval. The AUC and its variance are the equations of `auc_with_variance`; the Gini form is $`2\,\mathrm{AUC}-1`$ (the report's paragraph "Discriminatory power"). Symbols and their parameters: `metric` is the AUC; `extras` carries `gini`, `s2`, `se`
(`sqrt(s2)`), `ci95_low` and `ci95_high` (`AUC -/+ 1.959964 se`, clipped to `[0, 1]`); `n` is `|A| + |B|` and `n_events` is `|A|`.

- Registry: test id `disc.auc`; policy key `disc.auc`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for this test: the light is `not_evaluated` with the reason in `notes`; the case reads the metric.
- Units: as `auc_with_variance`; `metric` in `[0, 1]`.
- Invariants: `gini = 2 metric - 1`; `ValueError` `discrimination needs at least one defaulter and one non-defaulter`, `ValueError` `risk and defaults must have the same length`, `ValueError` `risk contains non-finite values`.
- Golden: `risk = [1,2,3,4,5,6]`, `defaults = [0,0,1,0,1,1]`: `metric = 0.888889`, `gini = 0.777778`, `se = 0.157135`, `ci95_low = 0.580910` (the upper limit is clipped to 1).

### `riskvalidation.validation.discrimination.disc_auc_vs_initial`

```python
def disc_auc_vs_initial(auc_initial: float, risk: Sequence[float], defaults: Sequence[int], *, auc_initial_variance: float = 0.0, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The ECB test of the current AUC against the AUC at initial validation (ECB 2019, section 2.5.4.1 and Annex 3.1), with the extension of this engine that passes the variance of an estimated development area (the equation of the report's paragraph "Discriminatory power"):

```math
S=\frac{\mathrm{AUC}_{\mathrm{init}}-\mathrm{AUC}_{\mathrm{curr}}}{s},\qquad
S_{\mathrm{ext}}=\frac{\mathrm{AUC}_{\mathrm{init}}-\mathrm{AUC}_{\mathrm{curr}}}{\sqrt{s_{\mathrm{curr}}^2+s_{\mathrm{init}}^2}},\qquad p=1-\Phi(S)
```

the null being that the area at development is smaller than the current one. Symbols and their parameters: $`\mathrm{AUC}_{\mathrm{init}}`$ is `auc_initial`, $`\mathrm{AUC}_{\mathrm{curr}}`$ and $`s_{\mathrm{curr}}^2`$ are the AUC and the variance of `auc_with_variance(risk, defaults)`, $`s_{\mathrm{init}}^2`$ is
`auc_initial_variance` (0 gives the ECB statistic $`S`$; a positive value gives $`S_{\mathrm{ext}}`$ and `notes` says the formula is an extension of the ECB's); `statistic` is the statistic, `p_value` is $`p`$; `extras` carries `auc_initial`, `auc_current`, `s2`, `auc_initial_variance` and `s2_total`.

- Registry: test id `disc.auc_vs_initial`; policy key `disc.auc_vs_initial`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (discrimination deteriorated since development).
- Units: `auc_initial` in `[0, 1]`; `auc_initial_variance` a nonnegative number; the rest as `auc_with_variance`.
- Invariants: when the total variance is zero the result is the `not_evaluated` row (`light` `not_evaluated`, `statistic` NaN so `null` in the row, the reason in `notes`), never a number; `ValueError` `the initial AUC must lie in [0, 1]`, `ValueError` `the variance of the initial AUC must be a non-negative number`, and the refusals of `auc_with_variance`.
- Golden: `auc_initial = 0.95`, `risk = [1,2,3,4,5,6]`, `defaults = [0,0,1,0,1,1]`: `statistic = 0.388909`, `p_value = 0.348672`; with `auc_initial_variance = 0.02`: `statistic = 0.289074` and `s2_total = 0.044691`.

### `riskvalidation.validation.discrimination.disc_delong`

```python
def disc_delong(risk_1: Sequence[float], risk_2: Sequence[float], defaults: Sequence[int], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The nonparametric paired test of DeLong, DeLong and Clarke-Pearson (1988) of two correlated AUCs, for a champion and a challenger scored on the same obligors, two-sided (the equation of the report's paragraph "Discriminatory power"):

```math
z=\frac{\widehat{\mathrm{AUC}}_1-\widehat{\mathrm{AUC}}_2}{\sqrt{\mathbf S_{11}+\mathbf S_{22}-2\mathbf S_{12}}},\qquad \mathbf S=\frac{S_{10}}{|A|}+\frac{S_{01}}{|B|}
```

with $`S_{10}`$ and $`S_{01}`$ the covariance matrices of the placements $`V_{10}`$ and $`V_{01}`$ of the two models. Symbols and their parameters: $`\widehat{\mathrm{AUC}}_1`$ and $`\widehat{\mathrm{AUC}}_2`$ are the AUCs of `risk_1` and `risk_2` (`extras["auc_1"]`, `extras["auc_2"]`), $`|A|`$ and $`|B|`$ the defaulters and non-defaulters, `statistic` is $`z`$ and `p_value`
is `2 (1 - Phi(|z|))`; `extras` also carries `difference` and `variance`.

- Registry: test id `disc.delong`; policy key `disc.delong`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the AUCs differ).
- Units: three arrays of one length; `statistic` a standard normal quantity.
- Invariants: identical rankings give a zero variance and the `not_evaluated` row (`light` `not_evaluated`, `statistic` NaN so `null` in the row, the reason in `notes`); for nested models fitted on the compared sample the null distribution is not normal; `ValueError` `the DeLong test needs at least two defaulters and two non-defaulters`, `ValueError` `both risk vectors and defaults must have the same length`, `ValueError` `defaults must contain only 0 and 1, got values`.
- Golden: `risk_1 = [0.1,0.4,0.35,0.8,0.2,0.7,0.9,0.3,0.6,0.5,0.75,0.15]`, `risk_2 = [0.2,0.3,0.5,0.6,0.1,0.9,0.8,0.45,0.4,0.35,0.7,0.05]`, `defaults = [0,0,1,0,0,1,1,0,0,0,1,0]`: `statistic = -1.524142`, `p_value = 0.127473`, `auc_1 = 0.812500`, `auc_2 = 0.968750`.

### `riskvalidation.validation.discrimination.disc_ks`

```python
def disc_ks(risk: Sequence[float], defaults: Sequence[int], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The Kolmogorov-Smirnov separation, the maximum distance between the risk distributions of defaulters and non-defaulters. The report states no equation for it; the statistic implemented is the two-sample one,

```math
D=\sup_x\bigl|F_{A}(x)-F_{B}(x)\bigr|
```

computed by `scipy.stats.ks_2samp`. Symbols and their parameters: $`F_A`$ and $`F_B`$ are the empirical distribution functions of the risk of the defaulters and of the non-defaulters; `metric` is $`D`$ and `p_value` the `ks_2samp` p-value of identical distributions (rarely the question in validation: `notes` says so).

- Registry: test id `disc.ks`; policy key `disc.ks`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for this test: the light is `not_evaluated` with the reason in `notes`; the case reads the metric.
- Units: as `auc_with_variance`; `metric` in `[0, 1]`.
- Invariants: `ValueError` `discrimination needs at least one defaulter and one non-defaulter`, `ValueError` `risk and defaults must have the same length`, `ValueError` `risk contains non-finite values`.
- Golden: `risk = [1,2,3,4,5,6]`, `defaults = [0,0,1,0,1,1]`: `metric = 0.666667`, `p_value = 0.600000`.

## Module `riskvalidation/validation/rating_system.py`

Rating-system stability: migrations between grades and concentration in grades (ECB 2019, section 2.5.5). Grades are numbered 1 to `K` from best to worst quality (non-default grades only); a migration matrix holds the counts `N_ij` of obligors in grade `i` at the start of the period and in grade `j` at its end. The package `riskvalidation.validation`
re-exports these names; this page documents each under `riskvalidation.validation.rating_system`.

### `riskvalidation.validation.rating_system.rating_mwb`

```python
def rating_mwb(counts: Sequence[Sequence[float]], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The matrix weighted bandwidth (ECB 2019, section 2.5.5.1): the size of the migrations away from the diagonal, upper (downgrades) and lower (upgrades), 0 when nobody migrates and 1 at the extreme. The report names the test and states no equation for it; the formula implemented, read in the module (`matrix_weighted_bandwidth`), is, with $`N_i=\sum_jN_{ij}`$,
$`p_{ij}=N_{ij}/N_i`$ and $`\sigma_i=\max(|i-K|,|i-1|)`$ the largest distance of grade $`i`$ from the diagonal:

```math
\mathrm{MWB}_{\mathrm{upper}}=\frac{\sum_{j\gt i}|i-j|\,N_ip_{ij}}{\sum_{j\gt i}\sigma_i\,N_ip_{ij}},\qquad
\mathrm{MWB}_{\mathrm{lower}}=\frac{\sum_{j\lt i}|i-j|\,N_ip_{ij}}{\sum_{j\lt i}\sigma_i\,N_ip_{ij}}
```

a denominator of zero giving 0. Symbols and their parameters: $`N_{ij}`$ is `counts[i][j]` (grade 1 first); `metric` is the larger of the two and `extras` carries `mwb_upper` and `mwb_lower`; `n` is the total count.

- Registry: test id `rating.mwb`; policy key `rating.mwb`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for this test: the light is `not_evaluated` with the reason in `notes`; the case reads the metric.
- Units: `counts` a square matrix of non-negative finite counts over at least two grades; the result in `[0, 1]`.
- Invariants: a diagonal matrix gives `(0, 0)`; a matrix that moves every obligor to the extreme grade gives `(1, 1)`; `ValueError` `the migration matrix must be square with at least two grades`, `ValueError` `migration counts must be finite and non-negative`.
- Golden: `counts = [[80, 15, 5], [10, 70, 20], [2, 18, 80]]`: `mwb_upper = 0.750000` and `mwb_lower = 0.640000`; the extreme matrix `[[0, 0, 30], [0, 10, 0], [25, 0, 0]]` gives `metric = 1.000000`.

### `riskvalidation.validation.rating_system.rating_migration_ztests`

```python
def rating_migration_ztests(counts: Sequence[Sequence[float]], *, alpha: float = 0.05, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The migration z-tests of the ECB (2019, section 2.5.5.2): one test per off-diagonal cell against its neighbour closer to the diagonal. With $`p_{ij}=N_{ij}/N_i`$ (the report's paragraph "Stability and rating structure"; the formula below is the one below the diagonal, and the code takes the neighbour toward the diagonal on both sides):

```math
z_{ij}=\frac{p_{i,j+1}-p_{ij}}{\sqrt{p_{ij}(1-p_{ij})/N_i+p_{i,j+1}(1-p_{i,j+1})/N_i+2p_{ij}p_{i,j+1}/N_i}},\qquad p_{ij}^{\mathrm{raw}}=\Phi(z_{ij})
```

The ECB specifies no control over the many cells, so the engine adds the Holm (1979) step-down adjustment, labelled as its own. Symbols and their parameters: $`N_{ij}`$ is `counts[i][j]`; a cell with a zero variance is "missing" and skipped; `statistic` is the number of cells with raw p below `alpha`; `p_value` is the smallest Holm-adjusted p-value over the cells (family-wise); `extras["cells"]` lists
`from`, `to`, `z`, `p` and `p_holm` per cell (grades counted from 1) and `extras["alpha"]`.

- Registry: test id `rating.migration_ztests`; policy key `rating.migration_ztests`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (a cell farther from the diagonal is more populated than its closer neighbour).
- Units: as `rating_mwb`; `alpha` in `(0, 1)`.
- Invariants: when no off-diagonal cell has a defined statistic (a diagonal matrix) the result is the `not_evaluated` row (`light` `not_evaluated`, `statistic` NaN so `null` in the row, `notes` `no off-diagonal cell has a defined statistic`); the smallest adjusted p-value is `min(1, cells * smallest raw p)`; `ValueError` `the migration matrix must be square with at least two grades`, `ValueError` `migration counts must be finite and non-negative`.
- Golden: `counts = [[80, 15, 5], [10, 70, 20], [2, 18, 80]]`: the cell 1 to 3 has `z = 2.294157` and raw `p = 0.989109`; for `[[60, 5, 35], [10, 80, 10], [5, 15, 80]]` the `statistic` 1 (one cell below `alpha`) and the smallest adjusted p-value is below 1e-6.

### `riskvalidation.validation.rating_system.concentration`

```python
def concentration(freq: Sequence[float]) -> tuple[float, float]: ...
```

The coefficient of variation and the Herfindahl index of the grade frequencies (ECB 2019, section 2.5.5.3), the first equation of the report's paragraph "Stability and rating structure" and the index read in the module:

```math
CV=\sqrt{K\sum_{i=1}^{K}\Bigl(R_i-\frac1K\Bigr)^2},\qquad \mathrm{HI}=1+\frac{\ln\bigl((CV^2+1)/K\bigr)}{\ln K}
```

where $`R_i`$ is the relative frequency of grade $`i`$ and $`K`$ the number of grades; the index is 0 for a uniform distribution and 1 when all mass sits in one grade (the report states the coefficient and not the index as an equation). Symbols and their parameters: $`R_i`$ is `freq[i]` divided by their sum, $`K`$ is `len(freq)`; the result is `(CV, HI)`.

- Units: `freq` non-negative obligor counts or exposures over at least two grades, a positive sum; `CV` in `[0, sqrt(K - 1)]`, `HI` in `[0, 1]`.
- Invariants: `concentration([25, 25, 25, 25]) = (0, 0)`; `ValueError` `grade frequencies must be a non-negative vector over at least two grades`.
- Golden: `freq = [5, 15, 60, 20]`: `CV = 0.836660`, `HI = 0.382767`; `freq = [0, 100, 0, 0]`: `CV = 1.732051` and `HI = 1.000000`.

### `riskvalidation.validation.rating_system.rating_hhi`

```python
def rating_hhi(freq_current: Sequence[float], freq_initial: Sequence[float], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The concentration test of the ECB refers the coefficient of variation of the grade frequencies to a normal law (the equation of the report's paragraph "Stability and rating structure"; Miller 1991):

```math
S(c)=\frac{\sqrt{K-1}\,(c-CV_{\mathrm{init}})}{c\sqrt{0.5+c^2}},\qquad p=1-\Phi\bigl(S(CV_{\mathrm{curr}})\bigr)
```

with $`c`$ the current coefficient of variation. Symbols and their parameters: $`CV_{\mathrm{curr}}`$ is `concentration(freq_current)[0]`, $`CV_{\mathrm{init}}`$ is `concentration(freq_initial)[0]`, $`K`$ is `len(freq_current)`; `statistic` is $`S`$ and `p_value` is $`p`$; `extras` carries `cv_current`, `cv_initial`, `hi_current`, `hi_initial` and `grades`. The function $`S(c)`$ rises, peaks and falls back toward zero because the denominator grows as $`c^2`$, so a test of this form cannot reject however concentrated the grades become (the report's
discussion in the same paragraph).

- Registry: test id `rating.hhi`; policy key `rating.hhi`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (concentration in grades increased since development).
- Units: two frequency vectors over the same grades; `statistic` unitless.
- Invariants: a uniform current distribution (`CV = 0`) gives the `not_evaluated` row (`light` `not_evaluated`, `statistic` NaN so `null` in the row, `notes` says the statistic is undefined); `ValueError` `current and initial frequencies must cover the same grades`, and the refusals of `concentration`.
- Golden: `freq_current = [5, 15, 60, 20]`, `freq_initial = [20, 30, 30, 20]`: `statistic = 1.203174`, `p_value = 0.114454`, `cv_initial = 0.200000`.

## Module `riskvalidation/validation/stability.py`

Population and characteristic stability: has the population the model scores drifted from development? The PSI bands of 0.10 and 0.25 are an industry convention "used without reference to statistical type I or type II error rates"; Yurdakul and Naranjo (2020) show that `(1/n + 1/m)^-1` PSI is approximately chi-square with `B - 1` degrees of freedom for `B` fixed bins, which gives a
benchmark that holds the type I error at the chosen level. Both are reported; the light follows the benchmark's p-value. The package `riskvalidation.validation` re-exports these names; this page documents each under `riskvalidation.validation.stability`.

### `riskvalidation.validation.stability.quantile_edges`

```python
def quantile_edges(reference: Sequence[float], bins: int = 10) -> np.ndarray: ...
```

The bin edges at the reference sample's quantiles, fixed before the current sample is seen: the inner edges are the unique values of the quantiles at $`i/B`$ for $`i=1,\dots,B-1`$, and the outer edges are open, $`-\infty`$ and $`+\infty`$, so every current value falls in a bin. The report states no equation for the binning. Symbols and their parameters: the reference sample is
`reference`, $`B`$ is `bins`; the result has one more entry than the number of bins after the edges are made unique (ties in the reference reduce the number of bins).

- Units: `reference` finite floats, at least one; `bins` an integer of at least 2; the result a float array of increasing edges, the first `-inf` and the last `inf`.
- Invariants: edges are strictly increasing; `ValueError` `at least two bins are required`, `ValueError` `reference is empty`, `ValueError` `reference contains non-finite values`, `ValueError` `reference must be one-dimensional, got shape`.
- Golden: `quantile_edges(1..100, 4)` has the inner edges `25.75`, `50.5` and `75.25` (the quartiles) with `-inf` and `inf` around them; `quantile_edges(1..10, 2)` is `[-inf, 5.5, inf]`.

### `riskvalidation.validation.stability.bin_counts`

```python
def bin_counts(sample: Sequence[float], edges: np.ndarray) -> np.ndarray: ...
```

The count of the sample in each bin of `edges` (`numpy.searchsorted` to the right, minus 1, clipped to the first and last bin; the outer edges are infinite, so no value falls outside). Symbols and their parameters: the sample is `sample`, the edges are those of `quantile_edges`; the result `counts[b]` is the number of values in bin `b`.

- Units: `sample` finite floats, at least one; `edges` increasing; the result an integer array of `len(edges) - 1` counts summing to the sample size.
- Invariants: the counts sum to `len(sample)`; `ValueError` `sample contains non-finite values`, `ValueError` `sample is empty`.
- Golden: `edges = quantile_edges(1..100, 4)`, `sample = [1, 30, 60, 80, 100, 500, -9]`: counts `[2, 1, 1, 3]` (the values 500 and -9 fall in the outer bins).

### `riskvalidation.validation.stability.stability_psi`

```python
def stability_psi(expected_counts: Sequence[float], actual_counts: Sequence[float], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The population stability index of `B` fixed bins with development proportions $`e_i`$ and current proportions $`a_i`$, $`\mathrm{PSI}=\sum_i(a_i-e_i)\ln(a_i/e_i)`$, the symmetrised Kullback-Leibler divergence, with the benchmark of Yurdakul and Naranjo: for samples of $`n`$ and $`m`$ observations $`(1/n+1/m)^{-1}\mathrm{PSI}`$ is approximately chi-square with $`B-1`$ degrees of freedom (the
equation of the report's paragraph "Stability and rating structure"):

```math
\text{reject}\iff \mathrm{PSI}\gt \Bigl(\frac1n+\frac1m\Bigr)\chi^2_{1-\alpha,\,B-1},\qquad p=\Pr\Bigl(\chi^2_{B-1}\ge\frac{\mathrm{PSI}}{1/n+1/m}\Bigr)
```

An empty bin would make the logarithm infinite and is floored at half an observation of its sample (`extras["empty_bins_floored"]` counts them). Symbols and their parameters: $`e_i`$ is `expected_counts` over their sum $`n`$, $`a_i`$ is `actual_counts` over their sum $`m`$, $`B`$ is the number of bins; `statistic` and `metric` are the PSI, `p_value` is $`p`$, `n` is $`m`$; `extras` carries `n`, `m`, `bins`,
`benchmark_05` (`(1/n + 1/m) chi2_{0.95, B-1}`), `band` (`little change` below 0.10, `moderate change` below 0.25, else `significant change`, the conventional bands, kept in `notes` as a rule of thumb without error control), `contributions` and `empty_bins_floored`. The helper `psi_benchmark(n, m, bins, alpha)` of the module gives the critical PSI of the second form.

- Registry: test id `stability.psi`; policy key `stability.psi`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the binned distribution changed).
- Units: two nonnegative count vectors over the same bins (at least two), each with a positive sum; `p_value` in `[0, 1]`.
- Invariants: zero when the proportions are equal; `ValueError` `expected and actual counts must be vectors over the same bins (at least two)`, `ValueError` `counts must be non-negative`, `ValueError` `both samples must be non-empty`.
- Golden: `expected_counts = [100,120,90,110,80]`, `actual_counts = [90,140,70,100,100]`: PSI `0.029158`, `p_value = 0.121361`, `benchmark_05 = 0.037951`, band `little change`. Published, Yurdakul and Naranjo (2020) Table 2 (ten bins, `alpha` = 5%, `n = m` = 100, 200, 400, 1000): the benchmark 0.338, 0.169, 0.085 and 0.034; `psi_benchmark(100, 100) = 0.338380`.

### `riskvalidation.validation.stability.stability_csi`

```python
def stability_csi(expected_counts: Sequence[float], actual_counts: Sequence[float], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The characteristic stability index: the formula of `stability_psi` applied to the bins of one model input (scorecard practice); pass the characteristic name as `segment`. The result is that of `stability_psi` with `test_id` `stability.csi`; the report states the same formula for it in the paragraph "Stability and rating structure". Symbols and their parameters: those of `stability_psi`.

- Registry: test id `stability.csi`; policy key `stability.csi`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the distribution of the input changed).
- Units: as `stability_psi`.
- Invariants: the statistic and the p-value equal those of `stability_psi` on the same counts; `ValueError` `expected and actual counts must be vectors over the same bins (at least two)`, `ValueError` `counts must be non-negative`, `ValueError` `both samples must be non-empty`.
- Golden: `expected_counts = [100,120,90,110,80]`, `actual_counts = [90,140,70,100,100]`: `statistic = 0.029158` (the PSI of the same counts).

### `riskvalidation.validation.stability.stability_chi2`

```python
def stability_chi2(expected_counts: Sequence[float], actual_counts: Sequence[float], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

Pearson's chi-square test of homogeneity of the `2 x B` table of the two binned samples, without continuity correction (`scipy.stats.chi2_contingency`); bins empty in both samples are dropped. The report names the test in the paragraph "Stability and rating structure" and states no equation; the statistic implemented, read in the module, is

```math
X^2=\sum_{r=1}^{2}\sum_{b}\frac{(O_{rb}-E_{rb})^2}{E_{rb}},\qquad E_{rb}=\frac{O_{r\cdot}\,O_{\cdot b}}{O_{\cdot\cdot}},\qquad \mathrm{dof}=B'-1
```

where $`O_{1b}`$ and $`O_{2b}`$ are `expected_counts` and `actual_counts` and $`B'`$ the number of non-empty bins. Symbols and their parameters: `statistic` is $`X^2`$, `p_value` the chi-square upper tail, `extras["dof"]` the degrees of freedom, `n` the total of `actual_counts`.

- Registry: test id `stability.chi2`; policy key `stability.chi2`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the distributions differ).
- Units: two nonnegative count vectors of one length.
- Invariants: equals `scipy.stats.chi2_contingency(table, correction=False)`; `ValueError` `at least two non-empty bins are required`.
- Golden: `expected_counts = [100,120,90,110,80]`, `actual_counts = [90,140,70,100,100]`: `statistic = 7.263190`, `p_value = 0.122616`, `dof = 4`.

### `riskvalidation.validation.stability.stability_ks`

```python
def stability_ks(development: Sequence[float], current: Sequence[float], *, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The two-sample Kolmogorov-Smirnov test of development against current values on the raw values, not binned. The report names the test in the paragraph "Stability and rating structure" and states no equation; the statistic is

```math
D=\sup_x\bigl|F_{\mathrm{dev}}(x)-F_{\mathrm{cur}}(x)\bigr|
```

computed by `scipy.stats.ks_2samp`. Symbols and their parameters: $`F_{\mathrm{dev}}`$ and $`F_{\mathrm{cur}}`$ are the empirical distribution functions of `development` and `current`; `statistic` is $`D`$, `p_value` the `ks_2samp` p-value, `n` the size of `current`.

- Registry: test id `stability.ks`; policy key `stability.ks`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the distributions differ).
- Units: two finite float samples, each non-empty.
- Invariants: `ValueError` `development is empty`, `ValueError` `current is empty`, `ValueError` `development contains non-finite values`.
- Golden: `development = 1..10`, `current = 6..15`: `statistic = 0.500000`, `p_value = 0.167821`.

## Names of the modules this page does not show

The pipeline does not call these public names of the seven modules, so they have no section yet (a later version of this page adds one when a case calls it): `riskvalidation.engines.vasicek`: `implied_factor`; `riskvalidation.engines.pd_curve`: `ImproperModel` (named in the Invariants lines above),
`accuracy_ratio`, `pd_curve_from_likelihood_ratio`, `pd_from_likelihood_ratio`; `riskvalidation.engines.low_default`: `scale_bounds`; `riskvalidation.validation.calibration`: `critical_default_count`, `pd_normal_multiperiod`, `pd_traffic_lights`, `traffic_light_colours`, `traffic_profile_cdf`;
`riskvalidation.validation.discrimination`: `bootstrap_ci`, `cap_accuracy_ratio`, `structural_components`; `riskvalidation.validation.rating_system`: `matrix_weighted_bandwidth`; `riskvalidation.validation.stability`: `psi_benchmark`, `stability_wasserstein`.
The list is compared with the `__all__` of the modules by the contract test of this page. A name the pipeline starts to call is a new section and a minor version of this contract.
