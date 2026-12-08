# Engine aggregation API contract: `engine-aggregation-api` 1.2.0

Owner: U13-S (unit sizing `plans/contraste/units/U13-sizing.md`, CAOS_MANAGE). Implemented by U13-E1 in `riskvalidation.aggregation` and
`riskvalidation.validation.aggregation` (repository CAOS_RiskValidation, released with the one engine tag of batch 3, R1 of the sizing);
called by the C18 bake (U13-P1). The tests of every function are written by U13-E1 against this file: a function exists with exactly the
signature below, and each golden value or invariant is a test. Changing a signature, a unit or a golden value is a breaking change (a new
major version of this contract). Sources: dossier 05 (the market, counterparty, balance-sheet, liquidity, operational risk and stress methods dossier of 2026-10-04, in the coordination repository, G.1
the ladder, G.2 Rosenberg and Schuermann, G.3 the dependence pitfalls and the band, G.4 the Euler allocation, G.5 the validation tests),
dossier 06 B.12 (model risk aggregation), the U13 research addendum (`wip/contraste/u13-research-addendum-2026-10-18.md`, F5 the
rearrangement algorithm) and the unit sizing decisions Q5, Q12, Q13, E3. Scope: decision E1 (2026-10-19) keeps C19 planned; this contract
has nothing of it.

Where the mathematics is derived: the equations of this page are transcribed from the technical report of the product (`manuscripts/contraste-technical-report/sections/`). The subsection "Capital aggregation: the dependence band, the Euler allocation and model risk" of `15-aggregation-stress.tex` holds the capital basis, the simple sum and the square-root rule, the copula rows and their tail dependence, the rearrangement bounds, the Euler allocation, the model risk measures, the correlation matrices and the three statistics of the validation tests; the subsection "The dependence band shown with every aggregate capital figure" of `17-proposed.tex` restates the capital of a row, its diversification factor, the square-root rule and the Euler allocation. The case page already carries the same equations with their results; each function section below adds the mapping from the symbols of the equation to the parameters and the return of the function. A function with no labelled equation in the report (the correlation check, the hybrid quantile, the standard-deviation contributions, the two constructors of a marginal quantile function, the Clayton copula and its tail coefficient, the comonotonic value at risk, the dataclasses of the band and of the entropy result, and the validation tests other than the three whose statistic the report writes) carries none here.

The engine computes; it states no compliance claim. The headline capital of C18 is the simple sum (IAPE, 03 l.185-190; ECB, 01 l.846);
every other figure of this module is information, not capital (05 l.519). Every constant and golden value below is transcribed from the
source on its line, or computed from a formula stated on its line and labelled as computed. An item the source marks UNVERIFIED is marked
UNVERIFIED here and is not silently decided.

Version history: 1.0.0, the first contract; 1.1.0 after the U13-E1 review and fix round (U13 decisions Z1 to Z5): `dependence_band` gains the optional keyword `ec_consistency_tolerance` and checks every `ec_k` against its marginal; `worst_var_bounds` refuses a non-finite bound; `hybrid_quantile` refuses a negative quantile; the review's text amendments (the `D = 1` invariant removed, what the one horizon and level check, the entropy budget bound, the null metric of the worst-case bracket, the extra `not_evaluated` conditions). An additive optional keyword and the refusal of inputs that gave false results are minor. 1.2.0 (E1-c4, 2026-12-06) adds the sections of the engine names the C18 bake calls for its Clayton and vine rows and that no section showed: `copulas.clayton_theta_from_tau`, `copulas.clayton_aggregate` with its record `ClaytonAggregate`, and the module `vines.py` with `fit_vine`, `vine_aggregate` and the records `VineFit` and `VineAggregate`; no existing section changes. Each new section carries its signature, units, invariants with every refusal, a golden recomputed through the pinned engine (riskvalidation 1.5.1, pyvinecopulib 1.0.1) and its equation with its source.

## Conventions (all functions)

- Arrays are `numpy.ndarray` of `float64`. Shapes: `K` risks (4 in C18: credit, market, irrbb, operational, in that order), `S` draws, `N`
  rows of the rearrangement matrix, `D` marginals.
- Money is a float in one currency (CLP millions in C18); the currency is the caller's and never converted. Correlations and confidence
  levels are decimals (a level of 99.9 percent is `0.999`). One horizon (one year) and one confidence level (0.999) apply to every
  marginal and every aggregate (05 l.378); a function that takes a level checks `0 < level < 1`.
- Capital basis (dossier 04 l.652-653, BCBS 2005 explanatory note section 4.4: "Economic capital on an unexpected-loss basis is
  EC_q = VaR_q(L) - EL"): `EC = VaR_level(L) - EL`. The expected loss is additive, so the simple sum of the marginal EC equals the comonotonic
  EC of the total. Aggregates are returned as EC on the same basis.
- Infinite-mean marginal (W5; dossier 05 l.482 names xi of 1 or more, the infinite mean, as a failure mode): a marginal whose severity has an
  infinite mean has no expected loss. The document reports its expected loss as "undefined (infinite mean)" (`el_status`, with `el_clp_m`
  null) and its EC is the VaR alone, labelled (`ec_basis = "var-alone-infinite-mean"`, `ec_label`); EC is never computed with an infinite
  expected loss and no capped value stands in for it. A function of this module receives such a marginal as `ec = VaR` and `el = 0.0`, so
  every row of the band is built on the EC the document carries; the bake sets `el_status` from the C17 parameter set (`infinite_mean`, xi of 1
  or more).
- Level and horizon of a source measure (W4): a marginal read at another level or horizon is converted by the bake, never by the engine and
  never silently. C11's mixed-portfolio figures are at 99 percent over one day; they move to 99.9 percent by the normal quantile ratio
  z_0.999 / z_0.99 and to one year by sqrt(250), two named conventions (label "convention") that the models document states as
  `market_horizon_scaling` with both factors, the source level and the source horizon.
- `VaR`, `ES` and their Monte Carlo errors are those of the reused `portfolio` helpers (below), never restated.
- Randomness: a function that draws takes an integer `seed` and uses `numpy.random.Generator(numpy.random.PCG64(seed))`; the result is
  reproducible for the same `(seed, n, chunk_size)`; another chunk size gives a different but equally valid sample. No function reads
  global state, the clock or the environment; inputs are never mutated.
- Dataclasses are frozen. A function that cannot compute a value because an input is missing or invalid raises `ValueError` with the reason
  (a correlation matrix that is not symmetric with a unit diagonal and positive semi-definite, a level outside `(0, 1)`, a `nu` not above 2);
  a validation function returns a `not_evaluated` row instead, with its reason in `notes` and `statistic`, `p_value` and `metric` all null.
  Besides `mc_se > 0`, a validation function is `not_evaluated` when a ratio has a zero or empty denominator: the simple sum or the
  variance-covariance total is zero, the Gaussian capital is not positive or no pair exists, the base is not positive, an input is
  empty, or `vc_capital` is not positive (1.1.0, the U13-E1 review); the row may keep its computed anchors in `extras`.
  Nothing returns a placeholder number.
- A validation function returns one `TestResult` of `riskvalidation` (`core/result.py`), serialised by `TestResult.to_dict()` into a row that
  validates against `common/test-result` (`docs/contracts/schemas/common/test-result.schema.json`). The parameters of a light rule that are
  not alphas travel in `extras["thresholds"]`, a mapping from the parameter name to its value, beside `alpha_amber` and `alpha_red`
  (both null here: these tests are not hypothesis tests). The thresholds named here are policy parameters proposed by this contract
  (conventions of the case); none is a regulatory value.
- Cross-field checks of the documents the bake writes are `tests/contracts_u13/semantics.py` `violations(doc)` and `cross_violations(docs)`.

## Reused engine functions

Reused unchanged from the engine (R13 of the sizing); this contract names them and never restates them. A bake imports them from their own modules.

| Function | Used by |
|---|---|
| `riskvalidation.portfolio.portfolio.var_from_sample`, `riskvalidation.portfolio.portfolio.es_from_sample` | VaR and ES of every simulated aggregate and of the hybrid quantile |
| `riskvalidation.portfolio.portfolio.measures_from_sample`, `riskvalidation.portfolio.portfolio.LossMeasures` | `copula.copula_aggregate` (the level, EL, VaR, ES, EC and the Monte Carlo errors) |
| `riskvalidation.portfolio.copula.mc_standard_errors` | the batch-means standard errors of the VaR and ES of an aggregate |
| `riskvalidation.portfolio.euler.es_contributions`, `riskvalidation.portfolio.euler.var_contributions_kernel` | the Euler allocation of the aggregate (the Acerbi-Tasche ES contributions add up exactly) |
| `riskvalidation.validation.portfolio.euler_additivity` | the Euler additivity test of the band (`test_id = "portfolio.euler_additivity"`) |
| `riskvalidation.oprisk.aggregate`, `riskvalidation.oprisk.sma` | the operational marginal (decision Q5: recomputed from the C17 generator parameters) |
| `riskvalidation.irrbb.simulation.ear_evar` | the IRRBB marginal (decision Q5) |
| `riskvalidation.core.result.TestResult` | every validation function |

## Module `riskvalidation/aggregation/simple.py`

The first rungs of the ladder (05 G.1 items 1 and 2, item 4) and the closed-form allocation and diversification quantities (05 G.4).

### `riskvalidation.aggregation.simple.simple_sum`

```python
def simple_sum(ec: np.ndarray) -> float: ...
```

- Units: `ec` (K,) money, each `>= 0`; returns money. The headline capital of C18.
- Golden: `ec = (3, 4)` gives `7.0`.
- Invariants: equals `variance_covariance(ec, R)` with `R` all ones; `ValueError` for an empty array, a NaN or a negative element.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). The capital of a risk is the value at risk at level $`q`$ less the expected loss, and the simple sum adds the capitals of the $`K`$ risks; the expected loss is additive, so the simple sum equals the comonotonic capital of the total:

```math
\mathrm{EC}_k=\operatorname{VaR}_q(L_k)-\mathrm{EL}_k,\qquad
\mathrm{EC}^{\mathrm{sum}}=\sum_{k=1}^{K}\mathrm{EC}_k
```

Mapping to the signature: $`\mathrm{EC}_k`$ is `ec[k]` and $`\mathrm{EC}^{\mathrm{sum}}`$ is the result; the first expression is the capital basis of the Conventions section of this page, `EC = VaR_level(L) - EL`.

### `riskvalidation.aggregation.simple.check_correlation`

```python
def check_correlation(corr: np.ndarray, tol: float = 1e-9) -> None: ...
```

- Units: `corr` (K, K) dimensionless.
- Invariants: raises `ValueError` unless `corr` is square, symmetric to `tol`, has a unit diagonal to `tol`, every entry in `[-1, 1]` and the smallest eigenvalue is `>= -tol` (positive semi-definite); returns `None` otherwise.
- Golden: `[[1, 0.5], [0.5, 1]]` passes; `[[1, 0.9, -0.9], [0.9, 1, 0.9], [-0.9, 0.9, 1]]` raises (not positive semi-definite).

### `riskvalidation.aggregation.simple.variance_covariance`

```python
def variance_covariance(ec: np.ndarray, corr: np.ndarray) -> float: ...
```

- Units: `ec` (K,) money, `corr` (K, K) correlation; returns money. `EC_tot = sqrt(EC' R EC)` (05 G.1 item 2); exact for elliptical losses with a common quantile scaling, an approximation otherwise.
- Golden: `ec = (3, 4)`, `R = I`: `5.0`; `R` all ones: `7.0`; `R = [[1, 0.5], [0.5, 1]]`: `sqrt(37) = 6.0828` (computed, to `5e-5`).
- Invariants: calls `check_correlation` first; between `sqrt(sum ec_k^2)` (R the identity) and the simple sum (R all ones) for any `R` with nonnegative entries; symmetric under a joint permutation of `ec` and `R`; homogeneous of degree 1 in `ec`.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation; the same rule is in `17-proposed.tex`, subsection "The dependence band shown with every aggregate capital figure"). The square-root rule combines the capitals with an inter-risk correlation matrix $`R`$:

```math
\mathrm{EC}^{\mathrm{vc}}=\sqrt{\mathrm{EC}^{\top}R\,\mathrm{EC}}
```

where $`\mathrm{EC}`$ is the vector of the $`K`$ capitals and $`R`$ is symmetric positive semidefinite with a unit diagonal. The rule is exact for elliptical losses with a common quantile scaling and an approximation otherwise, and neither it nor the simple sum is a bound, because the value at risk is not subadditive. Mapping to the signature: $`\mathrm{EC}`$ is `ec`, $`R`$ is `corr` (checked by `check_correlation`, the conditions above), and $`\mathrm{EC}^{\mathrm{vc}}`$ is the result. The code-span formula `sqrt(EC' R EC)` is the same equation; the golden `ec = (3, 4)` with `R = I` gives $`\sqrt{9+16}=5`$.

### `riskvalidation.aggregation.simple.hybrid_quantile`

```python
def hybrid_quantile(samples: np.ndarray, q: float) -> float: ...
```

- Units: `samples` (S, K) money, one loss sample per risk with a common row index; `q` decimal. The hybrid approximation of Rosenberg and Schuermann (05 G.1 item 4, "H-VaR"): the quantile of each column combined with the empirical correlation of the columns, `sqrt(v' R_emp v)` with `v_k = var_from_sample(samples[:, k], q)`. The dossier names the approach and not the estimator: the Pearson correlation of the columns is this contract's definition (UNVERIFIED against the paper).
- Golden: columns `x` and `2 x` (correlation 1) give `q_x + q_2x = 3 q_x`; two columns with Pearson correlation 0 give `sqrt(v_1^2 + v_2^2)`.
- Invariants: `ValueError` for `S < 2` or a constant column (a correlation is undefined), or a negative column quantile (the square-root formula needs nonnegative quantiles; 1.1.0, U13 decision Z4); not above `sum v_k` (to rounding).

### `riskvalidation.aggregation.simple.diversification_factor`

```python
def diversification_factor(rho_total: float, rho_marginals: Sequence[float]) -> float: ...
```

- Units: money; returns a decimal. `DF = rho(L) / sum rho(L_i)` (05 G.4).
- Golden: `(6.0828, [3, 4])` gives `0.8690` (`6.0828 / 7`, computed, to `5e-5`).
- Invariants: `ValueError` for a zero or negative denominator; `DF <= 1` is not forced (VaR is not subadditive, 05 G.3): the sign of every benefit is reported by the validation test, never repaired here.

Mathematics (technical report, `17-proposed.tex`, subsection "The dependence band shown with every aggregate capital figure"; the same factor is in `15-aggregation-stress.tex`, paragraph "Theory"). The diversification factor of a row of the band is its capital against the simple sum:

```math
\mathrm{DF}_{\mathrm{row}}=\frac{\text{capital}_{\mathrm{row}}}{\sum_{k}\mathrm{EC}_{k}}
```

Mapping to the signature: $`\text{capital}_{\mathrm{row}}`$ is `rho_total`, $`\sum_k\mathrm{EC}_k`$ is the sum of `rho_marginals` and $`\mathrm{DF}_{\mathrm{row}}`$ is the result. The function takes any risk measure $`\rho`$ (the code-span formula `rho(L) / sum rho(L_i)`); the report states the factor for the capitals of the band rows. The report notes that a row above the headline is a true result, because the value at risk is not subadditive, which is why the function does not force $`\mathrm{DF}\le 1`$.

### `riskvalidation.aggregation.simple.euler_diversification_benefit`

```python
def euler_diversification_benefit(rho_contribution: float, rho_standalone: float) -> float: ...
```

- Units: money; returns a decimal. `1 - rho(L_i | L) / rho(L_i)` (05 G.4).
- Golden: `(6.0, 8.0)` gives `0.25`.
- Invariants: `ValueError` for `rho_standalone <= 0`; zero when the contribution equals the standalone measure.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). The product allocates the expected shortfall, whose Euler contributions are conditional expectations over the tail of the total, and reports the Euler diversification benefit of each risk:

```math
\operatorname{ES}_q(L_k\mid L)=\mathbb{E}\bigl[L_k\mid L\ge\operatorname{VaR}_q(L)\bigr],\qquad
\sum_{k=1}^{K}\operatorname{ES}_q(L_k\mid L)=\operatorname{ES}_q(L),\qquad
B_k=1-\frac{\operatorname{ES}_q(L_k\mid L)}{\operatorname{ES}_q(L_k)}
```

where $`\operatorname{ES}_q`$ is the expected shortfall at level $`q`$ and $`B_k`$ is the Euler benefit of risk $`k`$. Mapping to the signature: $`\operatorname{ES}_q(L_k\mid L)`$ is `rho_contribution`, $`\operatorname{ES}_q(L_k)`$ is `rho_standalone` and $`B_k`$ is the result. The first two expressions are computed by the reused `portfolio.euler.es_contributions`, whose contributions add up to the aggregate expected shortfall; the function itself implements the third, for any risk measure $`\rho`$ as the code-span formula `1 - rho(L_i | L) / rho(L_i)` states. The golden `(6.0, 8.0)` gives $`1-6/8=0.25`$.

### `riskvalidation.aggregation.simple.std_contributions`

```python
def std_contributions(cov: np.ndarray, c: float = 1.0) -> np.ndarray: ...
```

- Units: `cov` (K, K) the covariance matrix of `(L_1, ..., L_K)` in money squared, `c` a multiplier; returns (K,) money. The closed-form Euler contributions of the standard deviation measure, `c cov[L_i, L] / sqrt(var L)` (Tasche eq. 3.4, 05 G.4), so that the variance-covariance total allocates exactly.
- Golden: `cov = [[4, 2], [2, 9]]`, `c = 1`: `cov[L_1, L] = 6`, `cov[L_2, L] = 11`, `var L = 17`, contributions `(1.4552, 2.6679)`, sum `4.1231 = sqrt(17)` (computed, to `5e-5`).
- Invariants: the contributions sum to `c sqrt(var L)` to `1e-12 relative`; `ValueError` for a non-symmetric or non-positive-semi-definite `cov` or `var L = 0`.

## Module `riskvalidation/aggregation/copulas.py`

Rungs 3 and 4 of the ladder (05 G.1 item 3): Gaussian and Student t copula aggregation. The copula draw of `U` is restated here from the sources the engine's own `portfolio.copula` docstring cites (Frey and McNeil 2003; Demarta and McNeil 2005), because `portfolio.copula` keeps its sampler private (R13). The Clayton copula has its sampler and its aggregate here since 1.2.0 (`clayton_theta_from_tau`, `clayton_aggregate`), and the regular vine copulas have the module `vines.py` below (`fit_vine`, `vine_aggregate`), behind the optional extra `vine`.

### `riskvalidation.aggregation.copulas.marginal_ppf_sample`

```python
def marginal_ppf_sample(sorted_losses: np.ndarray) -> Callable[[np.ndarray], np.ndarray]: ...
```

- Units: `sorted_losses` (n,) money ascending; the returned function maps probabilities in `(0, 1)` to money. The interpolation rule (this contract's definition): `ppf(u) = numpy.interp(u, (i - 0.5) / n for i = 1..n, sorted_losses)`, linear between the Hazen positions and clamped at the ends.
- Golden: `sorted_losses = [0, 10]`: `ppf(0.5) = 5.0`, `ppf(0.1) = 0.0`, `ppf(0.9) = 10.0`.
- Invariants: nondecreasing; `ValueError` for an unsorted array, `n < 2` or a NaN; the result never leaves `[min, max]` of the sample.

### `riskvalidation.aggregation.copulas.marginal_ppf_pmf`

```python
def marginal_ppf_pmf(grid: np.ndarray, pmf: np.ndarray) -> Callable[[np.ndarray], np.ndarray]: ...
```

- Units: `grid` (m,) money ascending, `pmf` (m,) probabilities summing to 1 (to `1e-9`); the returned function maps probabilities to money. Rule: the smallest grid point whose cumulative probability is `>= u - 1e-12` (the rule of `oprisk.aggregate.quantile_from_pmf`).
- Golden: `grid = [0, 1, 2]`, `pmf = [0.5, 0.3, 0.2]`: `ppf(0.5) = 0`, `ppf(0.51) = 1`, `ppf(0.8) = 1`, `ppf(0.81) = 2`.
- Invariants: nondecreasing; `ValueError` for a pmf with a negative entry or a sum off 1.

### `riskvalidation.aggregation.copulas.simulate_copula_uniforms`

```python
def simulate_copula_uniforms(corr: np.ndarray, family: str, nu: float | None, n: int, seed: int) -> np.ndarray: ...
```

- Units: `corr` (K, K) correlation, `family` in `"gaussian"`, `"t"`, `nu` degrees of freedom (required above 2 for `"t"`, `None` for `"gaussian"`); returns (n, K) probabilities in `(0, 1)`. Gaussian: `Z = A e` with `A` a factor of `corr` (`A A' = corr`), `U = Phi(Z)`: `A` is the Cholesky factor of `corr` when it is positive definite and, **for a singular positive semi-definite `corr`** (the all-ones matrix of the comonotonic case, or any matrix of rank below `K`) for which the Cholesky decomposition fails, the eigen factor `V sqrt(w)` of the symmetrised matrix with the eigenvalues at or below `1e-12 K` set to zero and **every row rescaled to unit length**, so that every `Z_k` is exactly standard normal and a unit correlation is exactly comonotonic (`aggregation/copulas.py :: _factor`). Student t: `W = nu / chi2_nu`, `X = sqrt(W) Z`, `U = t_nu(X)` (Demarta and McNeil 2005).
- Invariants: the same `(seed, n)` gives the same array; each column is uniform (Kolmogorov distance below `3 / sqrt(n)` at `n = 1e5`); the Kendall rank correlation of a pair is `(2 / pi) arcsin(rho)` for both families (elliptical copulas), which for `rho = 0.5` is `0.3333` (computed); `ValueError` for a `corr` that fails `check_correlation`, `n < 1`, a `"t"` without `nu > 2`. The factor is exact for a singular `corr`: `A A' = corr` to machine precision and the rows of `A` have unit norm, so two components with correlation 1 get identical uniforms (the arrays are equal, not close). Source: `aggregation/copulas.py :: _factor`, `aggregation/copulas.py :: simulate_copula_uniforms`.
- Golden (singular case, recomputed by calling the engine): `corr = [[1, 1], [1, 1]]` (the Cholesky decomposition fails): the factor is `[[0, 1], [0, 1]]` (rows of norm 1, `A A' = corr`), and `simulate_copula_uniforms(corr, "gaussian", None, 1000, 5)` and the same with `"t"`, `nu = 5` have column 0 equal to column 1 exactly, with every value in `(0, 1)`; for the positive definite `[[1, 0.5], [0.5, 1]]` the factor equals `numpy.linalg.cholesky` (`[[1, 0], [0.5, 0.8660254]]`); for the rank-2 `[[1, 1, 0], [1, 1, 0], [0, 0, 1]]` the factor reproduces `corr` with unit-norm rows and columns 0 and 1 are equal.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). The Gaussian and the Student $`t`$ copulas share the Kendall rank correlation of a pair, and they differ in the tail:

```math
\tau=\frac{2}{\pi}\arcsin\rho
```

where $`\rho`$ is an off-diagonal entry of $`R`$. Mapping to the signature: $`\rho`$ is an off-diagonal entry of `corr`, and the equation is the invariant that the Kendall rank correlation of a pair is `(2 / pi) arcsin(rho)` for both `family` values, which at $`\rho=0.5`$ is $`\frac{2}{\pi}\cdot\frac{\pi}{6}=0.3333`$. The tail coefficient of the second family is in `t_tail_dependence`.

### `riskvalidation.aggregation.copulas.simulate_component_losses`

```python
def simulate_component_losses(ppfs: Sequence[Callable[[np.ndarray], np.ndarray]], corr: np.ndarray, family: str, nu: float | None,
                              n_draws: int, seed: int, chunk_size: int = 100_000) -> np.ndarray: ...
```

- Units: `ppfs` K marginal quantile functions (money), `n_draws` the number of scenarios; returns (S, K) money with `S = n_draws`, `L_k = ppf_k(U_k)` (05 G.1 item 3, Sklar). Drawn in chunks of `chunk_size`, so the working memory of the draw is `chunk_size * K * 8` bytes; the returned array is `n_draws * K * 8` bytes (320 MB at `1e7` draws of 4 risks, the known maximum of the sizing).
- Invariants: reproducible for the same `(seed, n_draws, chunk_size)`; with `corr` all ones every row is comonotonic (the columns are nondecreasing functions of one `U`); with `corr = I` the columns are independent (the sample correlation of two columns is within `4 / sqrt(S)` of 0); every column has the marginal of its `ppf`.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). By Sklar's theorem the aggregate is simulated by drawing $`U\sim C`$ from the copula, mapping each component through its marginal quantile function and summing:

```math
L_k=F_k^{-1}(U_k),\qquad L=\sum_{k=1}^{K}L_k
```

where $`F_k^{-1}`$ is the marginal quantile function in money. Mapping to the signature: $`F_k^{-1}`$ is `ppfs[k]`, $`U`$ is a draw of the copula of `corr`, `family` and `nu` under `seed`, by the same sampler as `simulate_copula_uniforms`, drawn in chunks of `chunk_size`, $`L_k`$ is column `k` of the (S, K) result with $`S`$ equal to `n_draws`, and the row sum of the result is a draw of $`L`$. The code-span statement `L_k = ppf_k(U_k)` is the same equation.

### `riskvalidation.aggregation.copulas.t_tail_dependence`

```python
def t_tail_dependence(rho: float, nu: float) -> float: ...
```

- Units: `rho` in `(-1, 1)`, `nu > 0`; returns the symmetric tail dependence coefficient of the bivariate t copula, `lambda = 2 t_(nu+1)(-sqrt((nu + 1)(1 - rho) / (1 + rho)))` (05 G.1 item 3, McNeil, Frey and Embrechts; the chapter number is UNVERIFIED there).
- Golden (computed by Simpson quadrature of the `t_(nu+1)` density, checked against `scipy.stats.t.cdf` to `5e-5`): `(rho = 0.5, nu = 4)`: `0.2532`; `(rho = 0, nu = 4)`: `0.0756`; `(rho = 0.5, nu = 8)`: `0.1173`; `(rho = 0.5, nu = 30)`: `0.0030`.
- Invariants: decreasing in `nu` for fixed `rho`; increasing in `rho`; tends to 0 as `nu` grows; `ValueError` for `|rho| >= 1`.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). The coefficient of tail dependence of the Student $`t`$ copula with $`\nu`$ degrees of freedom is:

```math
\lambda_{t}=2\,t_{\nu+1}\Big(-\sqrt{\frac{(\nu+1)(1-\rho)}{1+\rho}}\Big)
```

where $`t_{\nu+1}`$ is the $`t`$ distribution function with $`\nu+1`$ degrees of freedom; the Gaussian copula has $`\lambda=0`$ for $`\lvert\rho\rvert\lt 1`$. Mapping to the signature: $`\rho`$ is `rho`, $`\nu`$ is `nu` and $`\lambda_t`$ is the result. The code-span formula above is the same equation.

### `riskvalidation.aggregation.copulas.clayton_copula`

```python
def clayton_copula(u: float, v: float, theta: float) -> float: ...
```

- Units: `u`, `v` in `(0, 1]`, `theta > 0`; returns a probability. `C_theta(u, v) = (u^-theta + v^-theta - 1)^(-1/theta)` (05 G.1 item 3). Bivariate; the sampler and the aggregate are `clayton_aggregate` below (1.2.0).
- Golden: `(0.5, 0.5, 1.0)` gives `0.3333` (`1 / 3`); `C(u, 1) = u`.
- Invariants: bounded by the Frechet bounds `max(u + v - 1, 0) <= C <= min(u, v)`; symmetric in `(u, v)`.

### `riskvalidation.aggregation.copulas.clayton_lower_tail_dependence`

```python
def clayton_lower_tail_dependence(theta: float) -> float: ...
```

- Units: `theta > 0`; returns a decimal. `2^(-1 / theta)` (05 G.1 item 3).
- Golden: `theta = 1` gives `0.5`; `theta = 2` gives `0.7071` (computed).
- Invariants: increasing in `theta`; in `(0, 1)`.

### `riskvalidation.aggregation.copulas.CopulaAggregate`

```python
@dataclass(frozen=True)
class CopulaAggregate:
    family: str              # "gaussian" or "t"
    nu: float | None
    n_draws: int
    seed: int
    chunk_size: int
    level: float             # 0.999
    el: float                # the caller's sum of the marginal expected losses
    var: float               # VaR of the total
    es: float
    ec: float                # var - el
    var_se: float | None     # batch-means standard errors (portfolio.copula.mc_standard_errors)
    es_se: float | None
```

- Units: money for `el`, `var`, `es`, `ec`, `var_se`, `es_se`; `level` a decimal.
- Invariants: `ec = var - el` to `1e-9 * max(1, var)`; `es >= var - 1e-9`; `var_se` and `es_se` are both None or both set (None when `n_draws < 10 * 20`, never an error and never a number); they map onto the band row's `mc_se_clp_m` and the marginal-free fields of the C18 aggregation block.

### `riskvalidation.aggregation.copulas.copula_aggregate`

```python
def copula_aggregate(ppfs: Sequence[Callable[[np.ndarray], np.ndarray]], corr: np.ndarray, family: str, nu: float | None, el: float,
                     level: float = 0.999, n_draws: int = 1_000_000, seed: int = 0, chunk_size: int = 100_000) -> CopulaAggregate: ...
```

- Units: as `simulate_component_losses`; `el` money (the sum of the marginal expected losses); returns a `CopulaAggregate`. VaR, ES and the errors are computed by the reused `portfolio.measures_from_sample` on the row sums.
- Invariants: with `corr` all ones the VaR agrees with `sum ppf_k(level)` (the comonotonic total) within Monte Carlo error; with `corr = I` and two Uniform marginals the total has the triangular law (`VaR_0.5 = 1` for `U(0, 1) + U(0, 1)`) within `5 se`; with normal marginals and a Gaussian copula the VaR agrees with the variance-covariance quantile `mu + z_level sqrt(sum_ij R_ij sigma_i sigma_j)` within `5 se` (exact in the elliptical case for a common quantile scaling: 05 l.350); `ValueError` for the failures of `simulate_copula_uniforms` and a `level` outside `(0, 1)`.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). The capital of a simulated row of the band is the value at risk of the simulated total less the sum of the expected losses, and its diversification factor is taken against the simple sum:

```math
\mathrm{capital}_{\mathrm{row}}=\operatorname{VaR}_q(L)-\sum_{k=1}^{K}\mathrm{EL}_k,\qquad
\mathrm{DF}_{\mathrm{row}}=\frac{\mathrm{capital}_{\mathrm{row}}}{\sum_{k}\mathrm{EC}_k}
```

Mapping to the signature: $`q`$ is `level`, $`\sum_k\mathrm{EL}_k`$ is `el`, $`L`$ is the row sum of the draws of `simulate_component_losses`, $`\operatorname{VaR}_q(L)`$ is `var` of the `CopulaAggregate`, $`\mathrm{capital}_{\mathrm{row}}`$ is `ec` (the invariant `ec = var - el`), and the expected shortfall of the total is `es`. The factor $`\mathrm{DF}_{\mathrm{row}}`$ is not returned by this function: `dependence_band` forms it against the simple sum.

### `riskvalidation.aggregation.copulas.clayton_theta_from_tau`

```python
def clayton_theta_from_tau(tau: float) -> float: ...
```

- Units: `tau` a Kendall rank correlation, dimensionless, in `(0, 1)`; returns `theta`, the Clayton parameter, dimensionless and above 0. The inverse of the Kendall tau of the Clayton copula, `theta = 2 tau / (1 - tau)`.
- Invariants: `ValueError` `tau must lie in (0, 1), got 1.0` and `tau must lie in (0, 1), got 0.0` for `tau` outside the open interval (the text carries the value), and `tau must lie in (0, 1), got nan` for a `NaN`; strictly increasing in `tau`; `theta / (theta + 2)` returns `tau` (the round trip with `clayton_kendall_tau`, to `1e-12` relative).
- Golden (computed): `tau = 1/3` gives `1.000000`; `tau = 1/2` gives `2.000000`; `tau = 2/3` gives `4.000000`; `tau = 0.25` gives `0.666667`.

Mathematics. The source is Joe (2014, "Dependence Modeling with Copulas", p. 168), who gives the Kendall tau of the Clayton copula; the general Archimedean integral of Genest and MacKay (1986) gives the same value. The technical report has no equation for the Clayton copula, so the equation is cited to those two sources:

```math
C_\theta(u,v)=\bigl(u^{-\theta}+v^{-\theta}-1\bigr)^{-1/\theta},\qquad
\tau=\frac{\theta}{\theta+2},\qquad
\theta=\frac{2\tau}{1-\tau},\qquad
\lambda_L=2^{-1/\theta}
```

Mapping to the signature: $`\tau`$ is `tau`, $`\theta`$ is the result; $`C_\theta`$ is `clayton_copula` and $`\lambda_L`$ is `clayton_lower_tail_dependence`, both above. The golden `tau = 1/2` gives $`2\cdot\tfrac12/(1-\tfrac12)=2`$.

### `riskvalidation.aggregation.copulas.ClaytonAggregate`

```python
@dataclass(frozen=True)
class ClaytonAggregate:
    theta: float
    method: str              # "marshall_olkin" or "conditional"
    survival: bool
    n_draws: int
    seed: int
    chunk_size: int
    level: float
    el: float                # the caller's sum of the marginal expected losses
    var: float               # VaR of the total
    es: float
    ec: float                # var - el
    var_se: float | None     # batch-means standard errors (portfolio.copula.mc_standard_errors)
    es_se: float | None
```

- Units: money for `el`, `var`, `es`, `ec`, `var_se`, `es_se`; `level` a decimal; `theta` dimensionless.
- Invariants: the record is frozen; `ec = var - el` to `1e-9 * max(1, var)`; `es >= var - 1e-9`; `var_se` and `es_se` are both None or both set (None below 200 draws, never an error and never a number).
- Golden (computed): the call of `clayton_aggregate` below returns `es_se = 0.1599`.

### `riskvalidation.aggregation.copulas.clayton_aggregate`

```python
def clayton_aggregate(ppfs: Sequence[Callable[[np.ndarray], np.ndarray]], theta: float, el: float,
                      level: float = 0.999, n_draws: int = 1_000_000, seed: int = 0, chunk_size: int = 100_000,
                      method: str = "marshall_olkin", survival: bool = True) -> ClaytonAggregate: ...
```

- Units: `ppfs` one quantile function per risk, at least two, each mapping probabilities in `(0, 1)` to money; `theta` dimensionless above 0 (the one parameter of the exchangeable Clayton copula, so there is no correlation matrix); `el` money (the sum of the marginal expected losses); `level` decimal; returns a `ClaytonAggregate`. VaR, ES and the errors are computed by the reused `portfolio.measures_from_sample` on the row sums of the losses `L_k = ppf_k(U_k)`.
- Randomness: one `numpy.random.Generator(numpy.random.PCG64(seed))`, drawn in fixed blocks of rows, so the losses depend on `(theta, n_draws, seed, method, survival)` only and never on `chunk_size` (which sets the working memory of the quantile functions). The same seed gives the same draw, another seed another one. `survival = True` (the default) returns `1 - U`, the survival copula, whose dependence sits in the joint large-loss tail; the Kendall tau of a pair is the same either way.
- Invariants: `ValueError` `level must lie in (0, 1), got 1.5` for a level outside the interval; `el must be finite`; `ppfs must hold at least 2 quantile functions (one per risk), got 1`; `theta must be a finite number above 0, got 0.0`; `n must be a positive integer, got 0` for `n_draws`; `method must be 'marshall_olkin' or 'conditional', got 'gibbs'`; `the conditional method is the bivariate one (d = 2), got d = 3` (the conditional-inverse method is the two-risk one); `survival must be a bool, got 1`; `chunk_size must be a positive integer, got 0`; `ppfs[1] must return 20000 finite losses` (the general form `ppfs[j] must return m finite losses`) when a quantile function returns a wrong shape or a non-finite value. The VaR lies between the independent total (theta near 0) and the comonotonic total `sum ppf_k(level)` (theta large) and grows with `theta`; `ec = var - el` to `1e-9 * max(1, var)`.
- Golden (computed): two marginals `ppf_1(u) = 100 u` and `ppf_2(u) = 200 u`, `theta = 2`, `el = 150`, `level = 0.99`, `n_draws = 20000`, `seed = 7`: `var = 296.5898`, `es = 298.3503`, `ec = 146.5898`, `var_se = 0.2239`; the lower-tail form (`survival = False`) gives `var = 288.0594`; `method = "conditional"` gives `var = 296.6779`; `seed = 8` gives `var = 296.0956`; the comonotonic total is `297.000000` (`99 + 198`), which the VaR approaches from below. The values are the engine's own and are recomputed by the contract test; an independent Marshall-Olkin sampler written with another stream agrees with the engine within five standard errors at 400,000 draws.

Mathematics. The technical report has no equation for the Clayton aggregate. The construction is the frailty algorithm of Marshall and Olkin (1988) as stated by Hofert (2008, Algorithm 1 and Table 1); the conditional-inverse method for two risks is the h-inverse of Aas, Czado, Frigessi and Bakken (2009, Appendix B.3). A frailty `V` mixes independent uniforms into a Clayton draw, the survival transform moves the dependence to the large-loss tail, and the capital is the value at risk of the total less the expected loss, the basis of the Conventions section:

```math
V\sim\mathrm{Gamma}(1/\theta,1),\qquad
U_j=\Bigl(1-\frac{\ln X_j}{V}\Bigr)^{-1/\theta},\ X_j\sim\mathrm{U}(0,1)\ \text{independent},\qquad
\tilde U_j=1-U_j
```

```math
L=\sum_{j=1}^{K}F_j^{-1}(\tilde U_j),\qquad
\mathrm{EC}=\operatorname{VaR}_q(L)-\sum_{j}\mathrm{EL}_j
```

Mapping to the signature: $`\theta`$ is `theta` (from a Kendall tau by `clayton_theta_from_tau`), $`F_j^{-1}`$ is `ppfs[j]`, $`\tilde U_j`$ is the draw with `survival = True`, $`q`$ is `level`, $`\sum_j\mathrm{EL}_j`$ is `el`, $`\operatorname{VaR}_q(L)`$ is `var` and $`\mathrm{EC}`$ is `ec`. With `theta = 2` the pair has Kendall tau $`\theta/(\theta+2)=\tfrac12`$.

## Module `riskvalidation/aggregation/vines.py`

The regular vine copulas (backlog BL-078) behind the optional extra `vine`: the selection of a vine from pseudo-observations, and the aggregate of a vine-linked set of losses. The selection and the simulation are those of pyvinecopulib 1.0.1 (Nagler and Vatter, MIT licence, Python 3.11 or later), which the module imports inside its functions: the core of the engine stays importable with NumPy and SciPy alone, and a call that needs the package without it raises `ImportError` naming the extra (the text is in the Invariants of `fit_vine`). A vine decomposes a d-dimensional copula density into d (d - 1) / 2 pair-copula densities (Aas, Czado, Frigessi and Bakken 2009, equations (8) and (9)); a regular vine admits every tree structure with the proximity condition (Bedford and Cooke 2002). The margins stay with the caller: the inputs are pseudo-observations (the ranks over n + 1) and the quantile functions of the aggregate are the caller's.

The pipeline probes the extra by calling the private helper `riskvalidation.aggregation.vines._pv` (it returns the imported pyvinecopulib module or raises the `ImportError` above); the helper is not a contract name, the guard `tests/contracts/test_engine_pages_cover_pipeline_calls.py` lists it among the private names the pipeline calls, and the call moves to a public probe when the engine offers one. The other public names of the module (`simulate_vine`, `vine_fit_from_model`, `gaussian_h_function`, `gaussian_log_density`, `clayton_log_density`, `DEFAULT_FAMILIES`) are not called by the pipeline and have no section in this version.

### `riskvalidation.aggregation.vines.VineFit`

```python
@dataclass(frozen=True)
class VineFit:
    model: Any               # the pyvinecopulib Vinecop (not compared, not shown)
    dim: int
    n_obs: int | None        # rows of the data fitted on (None for a vine wrapped without data)
    loglik: float | None
    aic: float | None
    n_params: float          # the effective number of parameters
    description: dict[str, Any]
```

- Units: `loglik` and `aic` dimensionless (natural log-likelihood of the copula density on the pseudo-observations, and `-2 loglik + 2 n_params`); `description` a JSON-able dict with `dim`, `structure` (`"selected"`, `"d_vine"`, `"c_vine"` or `"given"`), `order` (the variable order of the vine), `trunc_lvl` and `trees`: per tree, per edge, the `conditioned` pair, the `conditioning` set, the `family`, the `rotation`, the `parameters` and the Kendall `tau` of the pair copula (variables are numbered from 1).
- Invariants: the record is frozen; `aic = -2 loglik + 2 n_params` to `1e-9` relative; `dim` is the number of columns of the data; `loglik` equals the sum of the log-densities of the pair copulas evaluated on the h-function transforms of the data (the contract test recomputes it with scipy, Aas et al. 2009, equations (15) and (17)).
- Golden (computed): the vine fitted below (`fit_vine`) has `n_obs = 400.000000`, `n_params = 3.000000` and `description["order"] = [3, 2, 1]`.

### `riskvalidation.aggregation.vines.fit_vine`

```python
def fit_vine(u: np.ndarray, family_set: Sequence[str] | None = None, trunc_lvl: int | None = None,
             tree_criterion: str = "tau", selection_criterion: str = "aic", structure: str | None = None,
             seed: int = 0) -> VineFit: ...
```

- Units: `u` an (n, d) array of pseudo-observations strictly inside `(0, 1)` (the ranks of the caller's data over n + 1), with `n` and `d` at least 2; `family_set` names of pyvinecopulib families (default: independence, Gaussian, Student t, Clayton, Gumbel, Frank, Joe, BB1, BB6, BB7, BB8 with the rotations); `trunc_lvl` the truncation level of the vine or None; `tree_criterion` one of `tau`, `rho`, `hoeffd`, `mcor`; `selection_criterion` one of `loglik`, `aic`, `bic`; `structure` None (selected), `"d_vine"` or `"c_vine"` (the order 1..d of that vine, only the pair copulas fitted); `seed` an integer; returns a `VineFit`. One thread and `seeds=[seed]` make a fit reproducible.
- Invariants: `ImportError` with the text the vine functions need pyvinecopulib, the optional extra `vine` (pip install riskvalidation[vine]; Python 3.11 or later), when the package is missing (the core of the engine stays importable); `ValueError` `family_set must name at least one family`; `family_set holds an unknown family 'nofam'`; `tree_criterion must be one of ('tau', 'rho', 'hoeffd', 'mcor'), got 'x'`; `selection_criterion must be one of ('loglik', 'aic', 'bic'), got 'x'`; `trunc_lvl must be an integer of at least 1 or None, got 0`; `structure must be None, 'd_vine' or 'c_vine', got 'r_vine'`; `u must be an (n, d) array with n and d of at least 2, got shape (1, 3)`; `u must hold pseudo-observations strictly inside (0, 1) (the ranks over n + 1)`. The same `u` and `seed` give the same fit; the input is never mutated.
- Golden (computed): 400 rows of three Gaussian-dependent variables (correlations 0.6, 0.3 and 0.5, `numpy.random.default_rng(11)`), taken as ranks over 401 and fitted with `seed = 3`: `loglik = 179.0608`, `aic = -352.1217`, structure `selected` with order `[3, 2, 1]`; the first tree holds a `gaussian` edge with parameter `0.5298` and a `gaussian` edge with parameter `0.6658`, and the second tree a `clayton` edge with parameter `0.0992`. The restricted fit `family_set = ["gaussian", "clayton"]`, `trunc_lvl = 1`, `structure = "d_vine"` gives structure `d_vine` and `aic = -351.2663`.

Mathematics. The technical report has no equation for the vine. The density factorisation is Aas et al. (2009, equations (8) and (9)); the sequential selection (the maximum spanning tree of the absolute Kendall tau per tree, then per edge the family of smallest AIC) is Dissmann, Brechmann, Czado and Kurowicka (2013, Algorithm 3.1), as pyvinecopulib implements it; the pair-copula terms are the Gaussian and Clayton densities of Aas et al. (2009, Appendix B):

```math
c(u_1,\dots,u_d)=\prod_{e\in E}c_{i_e j_e\mid D_e}\bigl(F(u_{i_e}\mid u_{D_e}),\,F(u_{j_e}\mid u_{D_e})\bigr),\qquad
\ell=\sum_{n=1}^{N}\ln c(u_{n1},\dots,u_{nd}),\qquad
\mathrm{AIC}=-2\ell+2k
```

```math
\ln c_{\mathrm{G}}(u_1,u_2;\rho)=-\tfrac12\ln(1-\rho^2)-\frac{\rho^2(z_1^2+z_2^2)-2\rho z_1z_2}{2(1-\rho^2)},\ z_i=\Phi^{-1}(u_i);\qquad
h_{\mathrm{G}}(u_1\mid u_2;\rho)=\Phi\Bigl(\frac{z_1-\rho z_2}{\sqrt{1-\rho^2}}\Bigr)
```

```math
\ln c_{\mathrm{C}}(u_1,u_2;\theta)=\ln(1+\theta)-(1+\theta)\ln(u_1u_2)-\Bigl(2+\frac1\theta\Bigr)\ln\bigl(u_1^{-\theta}+u_2^{-\theta}-1\bigr)
```

Mapping to the signature: $`E`$ is the edge set of the selected vine (`description["trees"]`, a tree per level and an edge per entry), $`i_e,j_e`$ the `conditioned` pair and $`D_e`$ the `conditioning` set of an edge, $`N`$ is `n_obs`, $`\ell`$ is `loglik`, $`k`$ is `n_params` and $`\mathrm{AIC}`$ is `aic`. The contract test recomputes the log-likelihood of the golden vine as the sum of the Gaussian and Clayton terms above on the h-function transforms of the data, with scipy.

### `riskvalidation.aggregation.vines.VineAggregate`

```python
@dataclass(frozen=True)
class VineAggregate:
    dim: int
    n_draws: int
    seed: int
    level: float
    el: float                # the caller's sum of the marginal expected losses
    var: float               # VaR of the total
    es: float
    ec: float                # var - el
    var_se: float | None     # batch-means standard errors (portfolio.copula.mc_standard_errors)
    es_se: float | None
```

- Units: money for `el`, `var`, `es`, `ec`, `var_se`, `es_se`; `level` a decimal.
- Invariants: the record is frozen; `ec = var - el` to `1e-9 * max(1, var)`; `es >= var - 1e-9`; `var_se` and `es_se` are both None or both set (None below 200 draws, never an error and never a number); `dim` equals the dimension of the vine.
- Golden (computed): the call of `vine_aggregate` below returns `es_se = 0.3232`.

### `riskvalidation.aggregation.vines.vine_aggregate`

```python
def vine_aggregate(ppfs: Sequence[Callable[[np.ndarray], np.ndarray]], fit: VineFit, el: float,
                   level: float = 0.999, n_draws: int = 1_000_000, seed: int = 0) -> VineAggregate: ...
```

- Units: `ppfs` one quantile function per variable of the vine, each mapping probabilities in `(0, 1)` to money; `fit` a `VineFit`; `el` money (the sum of the marginal expected losses); `level` decimal; returns a `VineAggregate`. The draw is one (n_draws, d) array of `n_draws * d * 8` bytes, from the inverse Rosenblatt transform of independent uniforms (Aas et al. 2009, Algorithms 1 and 2; Dissmann et al. 2013, Algorithm 2.2) by pyvinecopulib with `seeds=[seed]` and one thread: reproducible for a seed. VaR, ES and the errors are computed by the reused `portfolio.measures_from_sample` on the row sums.
- Invariants: `ImportError` as `fit_vine` when pyvinecopulib is missing; `ValueError` `level must lie in (0, 1), got 1.5`; `el must be finite`; `ppfs must hold one quantile function per variable: got 2 for a 3-dimensional vine`; `n must be a positive integer, got 0` for `n_draws`; `ppfs[0] must return 20000 finite losses` (the general form `ppfs[j] must return m finite losses`). The VaR lies between the independent total and the comonotonic total `sum ppf_k(level)`; the same `(fit, seed, n_draws)` gives the same aggregate and another seed another one.
- Golden (computed): three marginals `ppf_k(u) = 100 u`, the vine of `fit_vine` above, `el = 150`, `level = 0.99`, `n_draws = 20000`, `seed = 5`: `var = 287.8118`, `es = 292.9426`, `ec = 137.8118`, `var_se = 0.6294`; `seed = 6` gives `var = 287.2207`.

Mathematics. The technical report has no equation for the vine aggregate; the draw is the inverse Rosenblatt transform of the sources above and the capital is the value at risk of the total less the expected loss, the basis of the Conventions section:

```math
U=\bigl(U_1,\dots,U_d\bigr)\sim c,\qquad
L=\sum_{j=1}^{d}F_j^{-1}(U_j),\qquad
\mathrm{EC}=\operatorname{VaR}_q(L)-\sum_{j}\mathrm{EL}_j
```

Mapping to the signature: $`c`$ is the vine density of `fit`, $`F_j^{-1}`$ is `ppfs[j]`, $`q`$ is `level`, $`\sum_j\mathrm{EL}_j`$ is `el`, $`\operatorname{VaR}_q(L)`$ is `var` and $`\mathrm{EC}`$ is `ec`.

## Module `riskvalidation/aggregation/bounds.py`

Rung 6 of the ladder: worst-case (and best-case) VaR bounds for given marginals and unknown dependence, by the rearrangement algorithm of Embrechts, Puccetti and Ruschendorf, "Model uncertainty and VaR aggregation", Journal of Banking and Finance 37(8), 2750-2764, 2013 (accepted manuscript https://people.math.ethz.ch/~embrecht/ftp/MUVaR.pdf, section 2.2, pp.8-11; transcribed in F5 of the research addendum). VaR is not subadditive, so the comonotonic sum is not the worst case (05 l.366). Decision E3: the module implements the algorithm as F5 transcribes it, with Tables 1 and 4 of the authors' paper as golden values.

### `riskvalidation.aggregation.bounds.comonotonic_var`

```python
def comonotonic_var(ppfs: Sequence[Callable[[np.ndarray], np.ndarray]], q: float) -> float: ...
```

- Units: money; `q` decimal. The VaR of the comonotonic total, `sum_k F_k^-1(q)`.
- Golden: Pareto(2) marginals, `F(x) = 1 - (1 + x)^-2`, so `F^-1(q) = (1 - q)^(-1/2) - 1`: `d = 8` marginals at `q = 0.99` give `72.00`, at `0.995` `105.14`, at `0.999` `244.98`; `d = 56`: `504.00`, `735.96`, `1714.88`; `d = 648`: `5832.00`, `8516.10`, `19843.56` (Table 4, column "comonotonic (exact)", PDF p.14; recomputed from the formula).
- Invariants: equals `copula_aggregate(..., corr = all ones)` VaR within Monte Carlo error; `F^-1(0.99) = 9` for Pareto(2).

### `riskvalidation.aggregation.bounds.rearrangement_algorithm`

```python
def rearrangement_algorithm(matrix: np.ndarray, objective: str, epsilon: float, max_sweeps: int, seed: int) -> tuple[np.ndarray, float, int, bool]: ...
```

- Units: `matrix` (N, D) money; `objective` in `"max-min-row-sum"` (maximise the smallest row sum, the upper VaR bound, F5 steps 2 to 5 on `X-underline`) and `"min-max-row-sum"` (minimise the largest row sum, the lower VaR bound); `epsilon > 0` the accuracy; returns `(rearranged matrix, value, sweeps, converged)` with `value` the smallest (largest) row sum of the result. Steps (F5, p.10): permute each column randomly (seeded); then, in a sweep, rearrange column `j` to be oppositely ordered to the sum of the other columns, for `j = 1..D`; repeat sweeps until the value changes by less than `epsilon` between two successive full sweeps, or `max_sweeps` is reached (`converged = False`; the paper's remark 6, p.11, says there is no analytic proof of convergence for all starting configurations: UNVERIFIED as a theorem, the random permutation of step 3 is the paper's mitigation).
- Golden (Table 1, PDF p.12): `d = 3`, Pareto(2), `alpha = 0.99`, `N = 50`, `X-underline` with `x_(i,j) = F^-1(0.99 + 0.01 (i - 1) / 50)`: the first row is `(9.00000, 9.00000, 9.00000)` with row sum `27.0000`, the last row `(69.71068, 69.71068, 69.71068)` with row sum `209.1320`, every column sums to `851.72901`. After the algorithm every column still sums to `851.72901` (a column-wise permutation of the input), the smallest row sum is `44.7671` and the largest `87.8122` of the printed matrix `X*`; rows 1 to 3 of the printed result are `(13.43376, 15.66667, 15.66667)`, `(12.86750, 14.81139, 17.25742)`, `(15.66667, 13.14214, 16.14986)`. The random start moves the last digits: the test asserts the column sums to `5e-5` and the smallest and largest row sums within `0.5` of the printed values (a tolerance proposed by this contract).
- Invariants: the output is a permutation of each input column; `ValueError` for `epsilon <= 0`, `N < 2`, `D < 2` (the algorithm rearranges a column against the others, so one column has nothing to rearrange against; 1.1.0).

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). The algorithm rearranges every column of a matrix of cell values to be oppositely ordered to the sum of the others until the smallest row sum stops increasing; the objective is:

```math
s(X)=\min_i\sum_{j}x_{ij}
```

Mapping to the signature: $`X`$ is `matrix` with $`x_{ij}`$ its entries (N rows, D columns), $`s(X)`$ is the `value` of the result for the objective `max-min-row-sum` (the objective `min-max-row-sum` takes the largest row sum and minimises it, as the report states for the best value at risk), the accuracy at which two successive values are taken as equal is `epsilon`, and the permutation of each column at the start is seeded by `seed`.

### `riskvalidation.aggregation.bounds.VarBounds`

```python
@dataclass(frozen=True)
class VarBounds:
    alpha: float
    n: int
    epsilon: float
    lower_range: tuple[float, float]    # (t_N, t-bar_N): the best VaR, F5 (21)
    upper_range: tuple[float, float]    # (s_N, s-bar_N): the worst VaR, F5 (19)
    sweeps: tuple[int, int, int, int]
    converged: bool
```

- Units: money for the ranges; `alpha` decimal. The interval of each range is the "rearrangement range" of remark 6.
- Invariants: `lower_range[0] <= lower_range[1] <= comonotonic <= upper_range[0] <= upper_range[1]` in the cases of the golden below.

### `riskvalidation.aggregation.bounds.worst_var_bounds`

```python
def worst_var_bounds(ppfs: Sequence[Callable[[np.ndarray], np.ndarray]], alpha: float, n: int = 100_000, epsilon: float = 1e-3,
                     max_sweeps: int = 1_000, seed: int = 0) -> VarBounds: ...
```

- Units: money; returns both bounds. The upper bound uses the matrices of F5 (18) over `[alpha, 1]` (cell edges `F_j^-1(alpha + (1 - alpha)(i - 1) / N)` and `F_j^-1(alpha + (1 - alpha) i / N)`), the lower bound those of F5 (20) over `[0, alpha]`. No distribution function is inverted: the quantile functions are evaluated on the grid.
- Golden (Table 4, Pareto(2), `N = 1e5`, `epsilon = 1e-3`, `d = 8`; PDF p.14, columns lower RA range, upper exact, upper RA range): `alpha = 0.99`: lower `9.00 - 9.00`, upper exact `141.67`, upper RA `141.66 - 141.67`; `alpha = 0.995`: lower `13.13 - 13.14`, upper exact `203.66`, upper RA `203.65 - 203.66`; `alpha = 0.999`: lower `30.47 - 30.62`, upper exact `465.29`, upper RA `465.28 - 465.30`. The test asserts the ranges within `0.05` of the printed ranges for `alpha = 0.99` and `0.995` and within `0.5` for `0.999` (tolerances proposed by this contract). The exact upper value comes from the paper's Proposition 4 for homogeneous Pareto marginals, which F5 does not transcribe (UNVERIFIED as a transcription: the table values are the golden numbers).
- Invariants: `lower_range[1] < comonotonic_var < upper_range[0]` for `d >= 3` Pareto(2); `ValueError` for `alpha` outside `(0, 1)` or `n < 2`, and for a non-finite bound ("n is too small for the unbounded upper tail: s-bar is infinite; use n > the number of marginals"; 1.1.0, U13 decision Z3).

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). For marginal quantile functions $`F_j^{-1}`$, a level $`\alpha`$ and $`N`$ cells, two $`N\times K`$ matrices of lower and upper cell values are built on the tail beyond $`\alpha`$:

```math
\underline{x}_{ij}=F_j^{-1}\Big(\alpha+(1-\alpha)\frac{i-1}{N}\Big),\qquad
\overline{x}_{ij}=F_j^{-1}\Big(\alpha+(1-\alpha)\frac{i}{N}\Big),\qquad
s(X)=\min_i\sum_{j}x_{ij}
```

and the values $`s(\underline{X}^{*})\le s(\overline{X}^{*})`$ of the rearranged matrices bracket the worst value at risk and converge to it as $`N`$ grows. Mapping to the signature: $`F_j^{-1}`$ is `ppfs[j]`, $`\alpha`$ is `alpha`, $`N`$ is `n`, the two matrices are the cell edges of the Units line above, and the two values are `upper_range` of `VarBounds`. The best value at risk is obtained in the same way on $`[0,\alpha]`$ by minimising the largest row sum, which gives `lower_range`. No distribution function is inverted, because the quantile functions are evaluated on the grid.

## Module `riskvalidation/aggregation/band.py`

The dependence-uncertainty band every aggregate is shown with (SDD l.331; 05 G.3, l.366). The band is returned whole, never one diversified number. Decision Q12: the lower bound is added to the SDD's five rows.

### `riskvalidation.aggregation.band.BandRow`

```python
@dataclass(frozen=True)
class BandRow:
    method: str              # lower-bound, simple-sum, variance-covariance, gaussian-copula, t-copula, worst-case
    nu: float | None         # set for t-copula, None otherwise
    capital: float           # EC on the capital basis, money
    diversification_factor: float   # capital / simple sum
    status: str              # "headline-capital" for the simple sum, "information-not-capital" for every other row
    mc_se: float | None      # Monte Carlo standard error where the row is simulated
```

- Units: money for `capital` and `mc_se`; the factor a decimal.
- Invariants: `status` follows `method` exactly; `nu` is set exactly for `t-copula`; maps one to one onto the document row `outputs.aggregation.band[*]` (`method`, `nu`, `capital_clp_m`, `diversification_factor`, `status`, `mc_se_clp_m`).

### `riskvalidation.aggregation.band.Band`

```python
@dataclass(frozen=True)
class Band:
    rows: tuple[BandRow, ...]
    headline: float          # the simple sum
    horizon_years: int       # 1
    confidence_level: float  # 0.999
    capital_basis: str       # "economic-capital-var-less-el"
```

- Units: money for `headline`.
- Invariants: `headline` is the `capital` of the single `simple-sum` row; the rows are the lower bound, the simple sum, variance-covariance, Gaussian, one t row per `nu` of the set, the worst case; `lower-bound <= every other row <= worst-case`; the variance-covariance, Gaussian and t rows are expected at or below `headline`, and the worst case is above it by construction (VaR is not subadditive: 05 l.366). A row above the headline is a true result, reported by `validation.aggregation.diversification_sign` (red or amber), never repaired and never refused by the document check: reported, not enforced.

### `riskvalidation.aggregation.band.dependence_band`

```python
def dependence_band(ppfs: Sequence[Callable[[np.ndarray], np.ndarray]], ec: np.ndarray, el: np.ndarray, corr: np.ndarray,
                    nu_set: Sequence[float], level: float = 0.999, horizon_years: int = 1, n_draws: int = 1_000_000, seed: int = 0,
                    chunk_size: int = 100_000, bounds_n: int = 100_000, bounds_epsilon: float = 1e-3,
                    ec_consistency_tolerance: float = 0.01) -> Band: ...
```

- Units: `ec`, `el` (K,) money; `nu_set` degrees of freedom above 2, ascending and distinct; returns a `Band`. The rows run over the same marginals: `simple_sum`, `variance_covariance`, `copula_aggregate` for the Gaussian copula and for each `nu`, and `worst_var_bounds` (its `lower_range[0]` and `upper_range[1]` less `sum el`) for the lower and the worst case. The lower-bound row is a signed capital: the best VaR less the sum of the expected losses may be negative (Table 4, d = 56: best VaR 45.82 against an EL of 56) and is reported as computed, signed, with its diversification factor; every other row is not below zero.
- Golden: `ec = (3, 4)`, `el = (0, 0)`, `R = [[1, 0.5], [0.5, 1]]`: the simple-sum row is `7.0`, the variance-covariance row `6.0828`, and `lower <= 6.0828 <= worst`.
- Invariants: the signature carries one horizon and one level, so every row shares them: `level` in `(0, 1)` and `horizon_years` a positive integer (`ValueError` otherwise; the marginals' own levels are checked by `horizon_confidence_consistency`); every `ec_k` matches its marginal, `abs(ec_k - (ppf_k(level) - el_k)) <= tol * max(1, abs(ec_k))` with `tol` = `ec_consistency_tolerance` (default 0.01, a named convention: `marginal_ppf_sample` interpolates while `var_from_sample` takes the order statistic), `ValueError` naming the marginal and both values otherwise (1.1.0, U13 decision Z5); `ValueError` for a `nu_set` that is empty, unsorted or has a value `<= 2`; the same `seed` gives the same band.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation, and `17-proposed.tex`, subsection "The dependence band shown with every aggregate capital figure"). The capital of a risk, and the capital of a row of the band with its diversification factor, are:

```math
\mathrm{EC}_k=\operatorname{VaR}_q(L_k)-\mathrm{EL}_k,\qquad
\text{capital}_{\mathrm{row}}=\operatorname{VaR}_{\mathrm{row}}-\sum_{k}\mathrm{EL}_{k},\qquad
\mathrm{DF}_{\mathrm{row}}=\frac{\text{capital}_{\mathrm{row}}}{\sum_{k}\mathrm{EC}_{k}}
```

where $`\operatorname{VaR}_{\mathrm{row}}`$ is the value at risk of the total under the dependence of the row, $`\mathrm{EL}_k`$ the expected loss of marginal $`k`$ and $`\mathrm{EC}_k`$ its economic capital. Mapping to the signature: $`q`$ is `level`, $`\mathrm{EC}_k`$ is `ec[k]`, $`\mathrm{EL}_k`$ is `el[k]`, $`\operatorname{VaR}_q(L_k)`$ is `ppfs[k]` evaluated at `level` (the consistency check of the Invariants line, `abs(ec_k - (ppf_k(level) - el_k))` within `ec_consistency_tolerance`), $`\text{capital}_{\mathrm{row}}`$ is `capital` of a `BandRow`, $`\mathrm{DF}_{\mathrm{row}}`$ is its `diversification_factor`, and $`\sum_k\mathrm{EC}_k`$ is the simple-sum row, the `headline`. The simple-sum and variance-covariance rows are `simple_sum` and `variance_covariance`; the Gaussian and $`t`$ rows take $`\operatorname{VaR}_{\mathrm{row}}`$ from `copula_aggregate`; the lower and worst-case rows take it from `worst_var_bounds`.

## Module `riskvalidation/aggregation/model_risk.py`

The model risk measures of dossier 06 B.12 over the set of aggregation models of the band: sensitivity information, never a regulatory capital figure (06 l.699-704). Built and shown beside the band (decisions Q12, Q13).

### `riskvalidation.aggregation.model_risk.ModelRisk`

```python
@dataclass(frozen=True)
class ModelRisk:
    rho_x0: float     # the risk measure under the reference model
    rho_max: float
    rho_min: float
    am: float         # rho_max / rho_x0 - 1
    rm: float         # (rho_max - rho_x0) / (rho_max - rho_min), in [0, 1]
```

- Units: money for the `rho`s; `am` and `rm` decimals.
- Invariants: `am = rho_max / rho_x0 - 1`; `0 <= rm <= 1`; `rm = 0` when `rho_max = rho_min` (this contract's convention for the undefined `0 / 0`; UNVERIFIED in the paper).

### `riskvalidation.aggregation.model_risk.barrieu_scandolo`

```python
def barrieu_scandolo(rhos: Sequence[float], reference_index: int) -> ModelRisk: ...
```

- Units: `rhos` money, the risk measure under each model of the set (the band rows); `reference_index` the position of the reference model `X0`. Barrieu and Scandolo (2015), "Assessing financial model risk", EJOR 242(2):546-556: `AM = max rho / rho(X0) - 1` ("generalizes the Basel multiplier") and `RM = (max rho - rho(X0)) / (max rho - min rho)` (06 l.692-698).
- Golden: `rhos = (100, 130, 90)`, `reference_index = 0`: `am = 0.3`, `rm = 0.75` (computed).
- Invariants: `rho_x0 > 0` else `ValueError`; `reference_index` in range; `am >= 0` and `0 <= rm <= 1` when the reference model is one of the models of the set (the maximum is taken over a set that contains it).

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). With a reference model $`X_0`$ and a set of models whose largest and smallest value of the risk measure are $`\overline{\rho}`$ and $`\underline{\rho}`$, the add-on and the relative measure are:

```math
\mathrm{AM}=\frac{\overline{\rho}}{\rho(X_0)}-1,\qquad
\mathrm{RM}=\frac{\overline{\rho}-\rho(X_0)}{\overline{\rho}-\underline{\rho}}\in[0,1]
```

where $`\mathrm{AM}+1`$ is the multiplier that brings the reference to the worst case and the capitals of the band rows are the risk measures. Mapping to the signature: the set of `rhos` is the capital of each band row, $`\overline{\rho}`$ is `rho_max`, $`\underline{\rho}`$ is `rho_min`, $`\rho(X_0)`$ is `rho_x0` (the element `reference_index`), and $`\mathrm{AM}`$ and $`\mathrm{RM}`$ are `am` and `rm`. The golden `rhos = (100, 130, 90)` gives $`\mathrm{AM}=130/100-1=0.3`$ and $`\mathrm{RM}=(130-100)/(130-90)=0.75`$. Both quantities are sensitivity information and never a capital requirement.

### `riskvalidation.aggregation.model_risk.GlassermanXu`

```python
@dataclass(frozen=True)
class GlassermanXu:
    theta: float
    relative_entropy: float   # E[m log m] at theta
    baseline: float           # E[V]
    worst_case: float         # E[m V]
```

- Units: `baseline` and `worst_case` in the units of `V`; `theta` and the entropy dimensionless.
- Invariants: `worst_case >= baseline`; `relative_entropy` equals the budget to `tol`.

### `riskvalidation.aggregation.model_risk.glasserman_xu_worst_case`

```python
def glasserman_xu_worst_case(v: np.ndarray, budget: float, tol: float = 1e-10) -> GlassermanXu: ...
```

- Units: `v` (S,) the loss function evaluated on the baseline sample, `budget > 0` the relative entropy budget `eta`. Glasserman and Xu (2014), Quantitative Finance 14(1):29-58: `sup_{m: E[m log m] <= eta} E[m V]` is attained at `m_theta = exp(theta V) / E[exp(theta V)]` with `theta > 0` set (by bisection) so that the entropy constraint binds (06 l.684-691); the worst case is computed by reweighting the baseline sample.
- Golden: `v = [0, 1]` (equally likely), `theta = 1`: `m = (0.5379, 1.4621)`, relative entropy `0.1109`, `worst_case = 0.7311` against `baseline = 0.5`; calling with `budget = 0.1109` recovers `theta = 1` to `1e-3` (computed).
- Invariants: `ValueError` when `budget` is at or above `log(S / k)`, `k` the number of sample points at the maximum of `v` (at most `log S`): the tilt's entropy rises strictly to that limit and never reaches it (1.1.0), or when `v` is constant; `worst_case` is increasing in `budget`.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Theory" of the subsection on capital aggregation). The worst expected loss over likelihood ratios $`m`$ within a relative-entropy budget $`\eta`$ for a loss function $`V`$ is solved by an exponential tilt:

```math
\sup_{m\ge 0,\ \mathbb{E}[m]=1,\ \mathbb{E}[m\log m]\le\eta}\mathbb{E}[mV],\qquad m_\theta=\frac{e^{\theta V}}{\mathbb{E}[e^{\theta V}]}
```

with $`\theta\gt 0`$ chosen so that the entropy equals $`\eta`$. Mapping to the signature: $`V`$ is `v` (the loss function on the baseline sample), $`\eta`$ is `budget`, $`\theta`$ is `theta` of the result (found by bisection to `tol`), $`\mathbb{E}[m\log m]`$ is `relative_entropy`, $`\mathbb{E}[V]`$ is `baseline` and the supremum is `worst_case`.

## Module `riskvalidation/validation/aggregation.py`

The tests of G.5 (05 l.378), each a `TestResult` with `reference`, `h0` and a policy version. The Euler additivity test is the reused `riskvalidation.validation.portfolio.euler_additivity`. All take `model_id: str | None = None, segment: str | None = None` last.

### `riskvalidation.validation.aggregation.simple_sum_and_variance_covariance`

```python
def simple_sum_and_variance_covariance(ec: np.ndarray, corr: np.ndarray, aggregate: float, amber: float = 0.10, tolerance: float = 1e-9,
                                       model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

- Units: `ec` money, `aggregate` money (a copula aggregate), `amber` a relative decimal; `test_id = "aggregation.simple_sum_and_variance_covariance"`. `h0`: the aggregate is not above the simple sum and agrees with the variance-covariance formula (05 G.5: "benchmark the aggregation against the simple sum and the variance-covariance formula").
- Invariants: `statistic = aggregate / variance_covariance(ec, corr)`, `metric = aggregate / simple_sum(ec)`; `p_value` null; `extras` carries `simple_sum`, `variance_covariance` and `thresholds = {"amber": amber, "tolerance": tolerance}`.
- Light: red when `aggregate > simple_sum (1 + tolerance)` (a diversified figure above the sum); amber when `|statistic - 1| > amber`; green otherwise.
- Golden: `ec = (3, 4)`, `R = I`, `aggregate = 5.0`: `statistic = 1.0`, `metric = 0.7143`, green; `aggregate = 8.0`: red; `aggregate = 5.6`: `statistic = 1.12`, amber.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Comparison and acceptance" of the subsection on capital aggregation). The first statistic that the engine's tests attach a light to is the capital of the aggregate against the square-root rule:

```math
\frac{\mathrm{capital}}{\mathrm{EC}^{\mathrm{vc}}}
```

with the light red when the aggregate exceeds the simple sum. Mapping to the signature: $`\mathrm{capital}`$ is `aggregate`, $`\mathrm{EC}^{\mathrm{vc}}`$ is `variance_covariance(ec, corr)` and the ratio is `statistic`. The thresholds are Contraste internal thresholds, not regulatory ones.

### `riskvalidation.validation.aggregation.copula_choice_sensitivity`

```python
def copula_choice_sensitivity(gaussian: float, t_capitals: Sequence[tuple[float, float]], amber: float = 0.05, red: float = 0.15,
                              model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

- Units: money; `t_capitals` pairs `(nu, capital)`; `test_id = "aggregation.copula_choice_sensitivity"`. `h0`: the choice between the Gaussian and the t copula over the stated nu set moves the capital by less than the thresholds (05 G.5; Rosenberg and Schuermann find the choice has "a more modest effect on risk", 05 G.2).
- Invariants: `statistic = max over nu of |t / gaussian - 1|`; `metric` the signed value at the smallest `nu`; `extras` carries the per-`nu` differences and `thresholds = {"amber": amber, "red": red}`.
- Light: green when `statistic <= amber`; amber when `<= red`; red above.
- Golden: `gaussian = 100`, `t_capitals = ((4, 107), (8, 103.5), (30, 101))`: `statistic = 0.07`, amber.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Comparison and acceptance" of the subsection on capital aggregation). The second statistic is the largest relative difference between a $`t`$ row and the Gaussian row:

```math
\max_{\nu}\Bigl\lvert\frac{\mathrm{capital}_{t,\nu}}{\mathrm{capital}_{\mathrm{Ga}}}-1\Bigr\rvert
```

with the light green up to 0.05 and amber up to 0.15, where $`\mathrm{capital}_{t,\nu}`$ and $`\mathrm{capital}_{\mathrm{Ga}}`$ are the capitals of the $`t`$ and Gaussian rows. Mapping to the signature: $`\mathrm{capital}_{\mathrm{Ga}}`$ is `gaussian`, the pairs $`(\nu,\mathrm{capital}_{t,\nu})`$ are `t_capitals`, the maximum is `statistic`, and the thresholds are `amber` and `red`.

### `riskvalidation.validation.aggregation.worst_case_bracket`

```python
def worst_case_bracket(lower: float, rows: Sequence[float], worst: float, tolerance: float = 1e-9,
                       model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

- Units: money; `test_id = "aggregation.worst_case_bracket"`. `h0`: every row of the band lies between the lower bound and the worst case (05 G.3, G.5: report worst-case bounds).
- Invariants: `statistic = worst - lower`, `metric = (worst - lower) / max(rows)`, null when `max(rows) <= 0` (the ratio is undefined; 1.1.0); `extras` carries `thresholds = {"tolerance": tolerance}`.
- Light: red when any row is outside `[lower - tolerance, worst + tolerance]` or `lower > worst`; green otherwise (no amber: a bracket holds or it does not).
- Golden: `lower = 4.0`, `rows = (5.0, 6.0828, 7.0)`, `worst = 8.0`: `statistic = 4.0`, green; `worst = 6.5`: red.

### `riskvalidation.validation.aggregation.correlation_stress`

```python
def correlation_stress(base: float, stressed: float, amber: float = 0.10, tolerance: float = 1e-9,
                       model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

- Units: money; `test_id = "aggregation.correlation_stress"`. `h0`: raising the market-credit correlation to 0.8 (05 G.5) does not lower the capital and raises it by less than `amber`.
- Invariants: `statistic = stressed / base - 1`; `metric` equals `statistic`; `extras` carries `thresholds = {"amber": amber, "tolerance": tolerance}`.
- Light: red when `statistic < -tolerance` (capital falls when a correlation rises); amber when `statistic > amber`; green otherwise.
- Golden: `base = 100`, `stressed = 105`: `statistic = 0.05`, green; `stressed = 112`: amber; `stressed = 95`: red.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Parameters" of the subsection on capital aggregation). The correlation matrix of the case, ordered as credit, market, IRRBB and operational risk, and its stressed version with the market-credit entry raised to 0.8 (the entries are the C18 input that the bake passes, not a parameter of the function: the committed document `data/derived/C18/models-banco-andino.json`, keys `correlation_matrix_base.matrix` and `correlation_matrix_stress.matrix`):

```math
R=\begin{pmatrix} 1.0 & 0.5 & 0.5 & 0.2 \\ 0.5 & 1.0 & 0.5 & 0.2 \\ 0.5 & 0.5 & 1.0 & 0.2 \\ 0.2 & 0.2 & 0.2 & 1.0 \end{pmatrix},\qquad
R^{\mathrm{stress}}=\begin{pmatrix} 1.0 & 0.8 & 0.5 & 0.2 \\ 0.8 & 1.0 & 0.5 & 0.2 \\ 0.5 & 0.5 & 1.0 & 0.2 \\ 0.2 & 0.2 & 0.2 & 1.0 \end{pmatrix}
```

The entries are the benchmark of Rosenberg and Schuermann (market-credit 0.5, market and credit with operational 0.2), IRRBB is treated as a market-type risk as a convention of the case, and 0.8 is an upper value for a high market-credit correlation, not a published one. Mapping to the signature: `base` is the capital under $`R`$ and `stressed` is the capital under $`R^{\mathrm{stress}}`$; the function itself takes the two capitals, and the statistic `stressed / base - 1` is formed by the function.

### `riskvalidation.validation.aggregation.diversification_sign`

```python
def diversification_sign(factors: Sequence[float], tolerance: float = 1e-9, model_id: str | None = None,
                         segment: str | None = None) -> TestResult: ...
```

- Units: decimals (the `DF` of each diversified row); `test_id = "aggregation.diversification_sign"`. `h0`: every diversification benefit has the right sign, `DF <= 1` (05 G.5: "the sign of every diversification benefit").
- Invariants: `statistic = max(factors)`, `metric = 1 - min(factors)`; `extras` carries the count of rows above 1 and `thresholds = {"tolerance": tolerance}`.
- Light: red when `max(factors) > 1 + tolerance`; green otherwise.
- Golden: `factors = (0.87, 0.9, 0.93)`: green; `(0.87, 1.02)`: red.

### `riskvalidation.validation.aggregation.horizon_confidence_consistency`

```python
def horizon_confidence_consistency(horizons: Sequence[float], levels: Sequence[float], expected_horizon: float = 1.0,
                                   expected_level: float = 0.999, model_id: str | None = None,
                                   segment: str | None = None) -> TestResult: ...
```

- Units: years and decimals; `test_id = "aggregation.horizon_confidence_consistency"`. `h0`: one risk horizon and one confidence level across the marginals (05 G.5; 01 l.837-839).
- Invariants: `statistic` is the number of marginals that differ from the expected horizon or level; `metric` null; `extras` carries the offending indices and `thresholds = {"expected_horizon": expected_horizon, "expected_level": expected_level}`.
- Light: red when `statistic > 0`; green otherwise.
- Golden: `((1, 1, 1, 1), (0.999, 0.999, 0.999, 0.999))`: `statistic = 0`, green; one level `0.99`: `statistic = 1`, red.

### `riskvalidation.validation.aggregation.elliptical_mc_agreement`

```python
def elliptical_mc_agreement(mc_capital: float, mc_se: float, vc_capital: float, z: float = 3.0, model_id: str | None = None,
                            segment: str | None = None) -> TestResult: ...
```

- Units: money; `test_id = "aggregation.elliptical_mc_agreement"`. `h0`: in the elliptical case (normal marginals, Gaussian copula) the Monte Carlo capital agrees with the variance-covariance anchor within `z` standard errors (exact there for a common quantile scaling: 05 l.350).
- Invariants: `statistic = (mc_capital - vc_capital) / mc_se`, `metric = mc_capital / vc_capital - 1`; `mc_se > 0` else `not_evaluated`; `extras` carries `thresholds = {"z": z}`.
- Light: green when `|statistic| <= z`; red above.
- Golden: `mc = 100.4`, `se = 0.2`, `vc = 100.0`: `statistic = 2.0`, green; `mc = 101.0`: `statistic = 5.0`, red.

Mathematics (technical report, `15-aggregation-stress.tex`, paragraph "Comparison and acceptance" of the subsection on capital aggregation). The third statistic is the distance, in Monte Carlo standard errors, between the simulated capital and the square-root rule, which is exact for normal marginals and a Gaussian copula:

```math
\frac{\mathrm{capital}_{\mathrm{MC}}-\mathrm{EC}^{\mathrm{vc}}}{\mathrm{se}_{\mathrm{MC}}}
```

with the light green when the absolute statistic is at most 3, where $`\mathrm{se}_{\mathrm{MC}}`$ is the Monte Carlo standard error. Mapping to the signature: $`\mathrm{capital}_{\mathrm{MC}}`$ is `mc_capital`, $`\mathrm{EC}^{\mathrm{vc}}`$ is `vc_capital`, $`\mathrm{se}_{\mathrm{MC}}`$ is `mc_se`, the bound 3 is `z`, and the ratio is `statistic`.

### `riskvalidation.validation.aggregation.rosenberg_schuermann_reference`

```python
def rosenberg_schuermann_reference(simple_sum: float, gaussian: float, low: float = 0.30, high: float = 0.40,
                                   model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

- Units: money; `test_id = "aggregation.rosenberg_schuermann_reference"`. `h0`: none to reject: the additive approximation typically overestimates risk by about 30 to 40 percent (Rosenberg and Schuermann 2006; 05 l.360, l.484), reported beside the result as a reference, never a gate.
- Invariants: `statistic = simple_sum / gaussian - 1`; `metric` equals `statistic`; the light is always `green` (a reference, never a gate: the row exists to be shown) and `notes` states whether the figure lies inside or outside `[low, high]`; `extras` carries `role = "reference-not-a-gate"` and `thresholds = {"low": low, "high": high}`.
- Light: always green (a reference, never a gate); the row carries the figure and says whether it lies inside the published range.
- Golden: the benchmark parameters of 05 l.360 (risk weights market 4.1, credit 26.4, operational 69.5 percent; correlations market-credit 0.5, market and credit with operational 0.2) give `sqrt(w' R w) = 0.80624` and an additive overestimate of `1 / 0.80624 - 1 = 0.2403`: outside the published 30 to 40 percent, which is the point of the reference: the benchmark weights are the weights of simulated return components, not capital (computed; the published range itself is UNVERIFIED in its original, 05 l.542).

## Golden values: the published benchmark and the derived identities

- The one published benchmark of the unit is the Rosenberg and Schuermann reference run (05 l.360), a labelled reference, never a gate: weights `(4.1, 26.4, 69.5)` percent, correlations `0.5` and `0.2` under a normal copula. The inter-risk correlation ranges of Kuritzkes, Schuermann and Weiner (05 l.360, l.542), the Joint Forum wording (05 l.362) and the fallacy wording of Embrechts, McNeil and Straumann (05 l.366) are UNVERIFIED in the dossier and are not used as values.
- The rearrangement golden values are the printed Tables 1 and 4 of Embrechts, Puccetti and Ruschendorf (2013), above.
- Derived identities (SDD Oracles, item 4: not published values): Gaussian copula at `rho = 1` equals the comonotonic sum and at `rho = 0` the independent convolution; variance-covariance with `R = I` equals `sqrt(sum ec^2)` and with `R` all ones equals the sum; Gaussian copula with normal marginals equals the variance-covariance quantile within Monte Carlo error; the t tail dependence formula against `scipy.stats.t`; ES contributions add up exactly (the golden of the reused `es_contributions`: `S = 10`, group losses `[0, ..., 9]` and `[0, 2, ..., 18]`, `q = 0.9`: `es_from_sample = 27.0` and contributions `(9.0, 18.0)`); the AM and RM identities.
- Information, not capital: every figure of the band except the simple sum, the model risk measures, the Euler allocation and the diversification are information for the validator and never a capital claim (05 l.519); the document labels carry it (`status = "information-not-capital"`).

## Document mapping

| C18 block | Functions |
|---|---|
| `outputs.aggregation.marginals` | `oprisk.aggregate`, `oprisk.sma`, `irrbb.simulation.ear_evar`, `portfolio.portfolio.portfolio_from_groups` (reused), the C11 outputs scaled |
| `outputs.aggregation.band`, `headline` | `simple.simple_sum`, `simple.variance_covariance`, `copulas.copula_aggregate`, `bounds.worst_var_bounds`, `band.dependence_band` |
| the extension rows `clayton-copula` and `vine-copula` of the C18 aggregation (1.2.0) | `copulas.clayton_theta_from_tau`, `copulas.clayton_aggregate`, `vines.fit_vine`, `vines.vine_aggregate` |
| `outputs.aggregation.model_risk` | `model_risk.barrieu_scandolo`, `model_risk.glasserman_xu_worst_case` |
| `outputs.aggregation.euler`, `diversification` | `portfolio.euler.es_contributions` (reused), `simple.diversification_factor`, `simple.euler_diversification_benefit` |
| `outputs.copula_sensitivity`, `rosenberg_schuermann`, `correlation_stress` | `validation.aggregation.copula_choice_sensitivity`, `rosenberg_schuermann_reference`, `correlation_stress` |
| `tests` | the eight functions of `riskvalidation/validation/aggregation.py` and `portfolio.euler_additivity` |
