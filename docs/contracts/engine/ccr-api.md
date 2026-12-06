# Engine CCR API contract: `engine-ccr-api` 2.1.3

Owner: U9-S (unit sizing `plans/contraste/units/U9-sizing.md`, CAOS_MANAGE). Implemented by U9-E2 in `riskvalidation.ccr` (`hw1f.py`,
`swaps.py`, `exposure.py`, `collateral.py`, `cva.py`) and `riskvalidation.validation.ccr` (repository CAOS_RiskValidation); called by the C12
bake (U9-P1). The tests of every function are written by U9-E2 against this file: a function exists with exactly the signature below, and each
golden value or invariant is a test. Changing a signature, a unit or a golden value is a breaking change (a new major version of this contract).

Version history: 1.0.0, the first contract; 2.0.0 after the U9-E2 review and fix round (U9 decisions H6 to H10): `path_convergence` takes the per-count Monte Carlo standard errors (required keywords, the breaking change), `bank_account` integrates phi exactly, `swaption_jamshidian` gains `nominal` and a Brent tolerance of 1e-12, `calibrate_ar1`'s residual spread uses ddof 1, `grid` is the simulation grid, the corrected `pfe` invariant, even `n_paths`.
Sources: the U9 research addendum (`wip/contraste/u9-research-addendum-2026-10-17.md`: R1 wrong-way risk, R2 initial margin, R3 MPoR and CSA, R4
Hull-White closed forms, R5 backtest, R6 estimators, R9 IMM measures), dossier 05 (the market, counterparty, balance-sheet, liquidity, operational risk and stress methods dossier of 2026-10-04, in the coordination repository,
section C and the counterparty ladder at line 476), dossier 08 (row 27, line 832) and the sizing decisions D3 to D8 and B1 to B10. The documents this
contract feeds are `c12-outputs` and `c12-models` (`docs/contracts/schemas/c12/`).

Where the mathematics is derived: the equations below are transcribed, with the report's own symbols, from the technical report of the
product, file `manuscripts/contraste-technical-report/sections/12-ccr.tex`, chapter "Methods: counterparty credit risk, CVA and the
standardised approaches", subsection "Exposure and CVA by one-factor Hull-White simulation, with collateral, initial margin and wrong-way
risk", and, for the reconciliation criterion, from `17-proposed.tex`, subsection "Reconciliation against reference engines and printed
answers". Each equation stands in the section of the function that implements it, introduced by one sentence and followed by the meaning of
its symbols and the mapping from each symbol to a parameter or a return of that function; where one numbered equation of the report serves
several functions it is shown in the parts each function implements. A function whose formula the report does not state as a numbered
equation carries none; the list is in the last section of this page. The equations add to the contract and change none of its lines.

The engine computes; it states no compliance claim. It is pure NumPy and SciPy: ORE and QuantLib never enter the engine (ADR-0069); the
reconciliation against ORE 1.8.17.0 and the QuantLib 1.44 check of the closed forms are the C12 bake's. Every constant is transcribed from the
record named on its line; an item the record marks UNVERIFIED is marked so here and is not silently decided (list at the end).

## Conventions (all functions)

- Arrays are `numpy.ndarray` of `float64`. Shapes: `P` paths, `K` grid points. Money is a float in the currency of the netting set (USD for C12; the
  currency code travels in the document, never in a function). Rates are decimals compounded continuously; times are years from the valuation date;
  the margin period of risk is in business days with 250 to the year.
- **Sign convention (required field `sign_convention` of every document):** EE is the positive exposure to the counterparty; ENE is the bank's own,
  reported positive; CVA is a positive cost and DVA a positive benefit.
- Every function is pure and deterministic; a function with randomness takes a `seed` and uses `numpy.random.default_rng(seed)`. Dataclasses are
  frozen. Inputs are never mutated.
- The ladder of dossier 05 line 476: rung 1 current exposure plus add-on is SA-CCR's RC plus PFE (decision D3, `riskvalidation.regulatory.sa_ccr`, not
  re-implemented here); rung 2 the analytical EE of a single swap (`hw1f` and `exposure.analytic_ee_single_swap`); rung 3 the Monte Carlo netting set;
  rung 4 collateral with the MPoR and initial margin; rung 5 wrong-way risk.
- A validation function returns one `TestResult` of `riskvalidation`, serialised by `TestResult.to_dict()` into a row that validates against
  `common/test-result`. Its `test_id` is prefixed `ccr.`. A function that cannot compute because data is missing returns the `not_evaluated` light with
  its reason in `notes` and `statistic`, `p_value` and `metric` all null; it never returns a placeholder number.
- Tolerance: every golden value states its own tolerance or is exact; a golden stated to six decimals holds to `5e-7`.

## Module `riskvalidation/ccr/hw1f.py`

The Hull-White one-factor model on any time grid (the close-out grid needs days, the IRRBB scenarios are monthly): `r_t = phi(t) + x_t`, `x_t` an
Ornstein-Uhlenbeck process `dx = -a x dt + sigma dW` (addendum R4, QuantLib 1.44 `hullwhite.hpp`). The curve and forward functions of
`irrbb.curves` and `irrbb.simulation` are reused, never copied; `irrbb.simulation.hw1f_scenarios` is unchanged (contract `engine-irrbb-api`).

### `riskvalidation.ccr.hw1f.phi`

```python
def phi(t: np.ndarray, a: float, sigma: float, forward: Callable[[np.ndarray], np.ndarray]) -> np.ndarray: ...
```

- Units: `t` years, `a` per year (positive), `sigma` per square-root year, `forward` the instantaneous forward rate of today's curve `f(0, t)` (decimal); the result a decimal.
- Invariants: `phi(t) = f(0, t) + (sigma (1 - exp(-a t)) / a)^2 / 2` (R4, QuantLib `FittingParameter`); `phi(0) = f(0, 0)`; for `a` below `sqrt(eps)` the bracket is `sigma t`; with `sigma = 0` it equals `f(0, t)`.
- Golden: flat `f = 0.03`, `a = 0.1`, `sigma = 0.01`, `t = 2` gives `0.030164` (recomputed from the formula).

Equation (technical report, `12-ccr.tex`, subsubsection "The short-rate model and its fit to today's curve"). The short rate is the sum of a
deterministic fitting function and an Ornstein-Uhlenbeck state:

```math
r_t=\varphi(t)+x_t,\qquad \mathrm{d}x_t=-a\,x_t\,\mathrm{d}t+\sigma\,\mathrm{d}W_t,\quad x_0=0,\qquad
\varphi(t)=f(0,t)+\frac{1}{2}\left[\frac{\sigma\,(1-e^{-at})}{a}\right]^{2}
```

where $`a\gt 0`$ is the speed of mean reversion in units of 1/year, $`\sigma\gt 0`$ is the volatility of the short rate in units of 1/$`\sqrt{\text{year}}`$, $`W`$
is a standard Brownian motion under the risk-neutral measure and $`f(0,t)`$ is the instantaneous forward rate of today's curve. The choice of
$`\varphi`$ makes the model reprice every discount factor $`P(0,t)`$ of the curve exactly. Mapping: $`\varphi(t)`$ is the return of `phi`, $`t`$ is `t`, $`a`$ is
`a`, $`\sigma`$ is `sigma` and $`f(0,t)`$ is `forward(t)`; the state $`x_t`$ is simulated by `simulate_state` and $`r_t=\varphi(t)+x_t`$ by
`simulate_short_rate`. The page's `phi(t) = f(0, t) + (sigma (1 - exp(-a t)) / a)^2 / 2` is the last expression.

### `riskvalidation.ccr.hw1f.bond_b`

```python
def bond_b(t: np.ndarray, big_t: np.ndarray, a: float) -> np.ndarray: ...
```

- Units: times in years, `a` per year; the result in years.
- Invariants: `B(t, T) = (1 - exp(-a (T - t))) / a` (R4); `B(t, t) = 0`; for `a` below `sqrt(eps)` it is `T - t`.
- Golden: `a = 0.1`, `t = 0`, `T = 5` gives `3.934693`.

Equation (technical report, `12-ccr.tex`, subsubsection "The short-rate model and its fit to today's curve"; the first expression of the numbered
equation of the bond price). The factor of the affine bond price is

```math
B(t,T)=\frac{1-e^{-a(T-t)}}{a}
```

with $`B(t,t)=0`$; for $`a`$ below the square root of machine precision the code uses $`B=T-t`$, so the limit $`a\to0`$ needs no division. Mapping: $`t`$ is
`t`, $`T`$ is `big_t`, $`a`$ is `a` and $`B(t,T)`$ is the return.

### `riskvalidation.ccr.hw1f.bond_a`

```python
def bond_a(t: np.ndarray, big_t: np.ndarray, a: float, sigma: float, p0: Callable[[np.ndarray], np.ndarray], forward: Callable[[np.ndarray], np.ndarray]) -> np.ndarray: ...
```

- Units: `p0` today's discount factor `P(0, T)`; the result unitless.
- Invariants: `A(t, T) = P(0, T) / P(0, t) exp(B f(0, t) - sigma^2 / (4 a) (1 - exp(-2 a t)) B^2)` (R4, `HullWhite::A`); `A(t, t) = 1`; at `t = 0` it equals `P(0, T) exp(B(0, T) f(0, 0))`, NOT `P(0, T)` (the repricing identity is `bond_price` at `t = 0` with `r = phi(0)`, where the factor `exp(-B r)` with `r = f(0, 0)` cancels it).
- Golden: at `t = 0` and any `a`, `sigma`: `A(0, T) = P(0, T) exp(B(0, T) f(0, 0))`; flat `f = 0.03`, `a = 0.1`, `T = 5` gives `A = exp(-0.15) exp(3.934693 x 0.03) = 0.968546` against `P(0, 5) = 0.860708` (recomputed).

Equation (technical report, `12-ccr.tex`, subsubsection "The short-rate model and its fit to today's curve"; the second expression of the numbered
equation of the bond price). The level factor of the affine bond price is

```math
A(t,T)=\frac{P(0,T)}{P(0,t)}\exp\!\Big[B\,f(0,t)-\frac{\sigma^2}{4a}\big(1-e^{-2at}\big)B^2\Big]
```

with $`B=B(t,T)`$ and $`A(t,t)=1`$. Mapping: $`P(0,T)`$ is `p0(big_t)`, $`P(0,t)`$ is `p0(t)`, $`f(0,t)`$ is `forward(t)`, $`a`$ is `a`, $`\sigma`$ is `sigma`, $`B`$ is
`bond_b(t, big_t, a)` and $`A(t,T)`$ is the return. At $`t=0`$ the factor $`P(0,0)=1`$ gives the page's `A(0, T) = P(0, T) exp(B(0, T) f(0, 0))`.

### `riskvalidation.ccr.hw1f.bond_price`

```python
def bond_price(r: np.ndarray, t: float, big_t: float, a: float, sigma: float, p0: Callable, forward: Callable) -> np.ndarray: ...
```

- Units: `r` (P,) the short rate at `t` (decimal); the result (P,) a discount factor.
- Invariants: `P(t, T) = A(t, T) exp(-B(t, T) r)` (R4); the theta fit reprices today's curve: with `t = 0` and `r = phi(0)` the price equals `P(0, T)` to `1e-12` for every `T` of the curve; decreasing in `r`.
- Golden: a flat curve `P(0, T) = exp(-0.03 T)` and any `a`, `sigma` give `P(0, T)` to `1e-12` at `t = 0`.

Equation (technical report, `12-ccr.tex`, subsubsection "The short-rate model and its fit to today's curve"; the first expression of the numbered
equation of the bond price). The discount factor of a zero-coupon bond maturing at $`T`$, seen at $`t`$, is affine in the short rate:

```math
P(t,T)=A(t,T)\,e^{-B(t,T)\,r_t}
```

Mapping: $`r_t`$ is `r` (one value per path), $`t`$ is `t`, $`T`$ is `big_t`, $`A`$ and $`B`$ are `bond_a` and `bond_b`, and $`P(t,T)`$ is the return (one discount
factor per path). The repricing identity of the invariants above is the first of the two identities that guard the transcription: at $`t=0`$ and
$`r=\varphi(0)=f(0,0)`$ the factor $`e^{-Br}`$ cancels the forward term of $`A`$ and the price equals $`P(0,T)`$ for every $`T`$ of the curve and every pair
$`(a,\sigma)`$; the second, the martingale property of the discounted bond prices, is the test of `simulate_short_rate`.

### `riskvalidation.ccr.hw1f.simulate_state`

```python
def simulate_state(grid: np.ndarray, a: float, sigma: float, n_paths: int, seed: int, antithetic: bool = True) -> np.ndarray: ...
```

- Units: `grid` (K,) years starting at 0, strictly increasing (otherwise `ValueError`); the result (P, K) the state `x` with `x(0) = 0`.
- Invariants: exact discretisation `x(t_i) = x(t_{i-1}) e^{-a dt} + sigma sqrt((1 - e^{-2 a dt}) / (2 a)) z` (R6 equations 49 to 52), so the result does not depend on the step size in law; the same `seed` gives the same array; with `antithetic` the sample mean of `x` is 0 to `1e-12`; `Var(x(t)) = sigma^2 (1 - e^{-2 a t}) / (2 a)` to the Monte Carlo error.
- Golden: `a = 0.1`, `sigma = 0.01`, `t = 5`: `Var = 0.00031606` (`1e-4 (1 - e^{-1}) / 0.2`, recomputed); the sample variance of 20,000 antithetic paths lies within 3 standard errors.

Equation (technical report, `12-ccr.tex`, subsubsection "The short-rate model and its fit to today's curve"). The state is simulated by its exact
transition rather than by an Euler step. On a grid $`0=t_0\lt t_1\lt \dots\lt t_K`$ with steps $`\Delta_i=t_i-t_{i-1}`$,

```math
x_{t_i}=x_{t_{i-1}}\,e^{-a\Delta_i}+\sigma\sqrt{\frac{1-e^{-2a\Delta_i}}{2a}}\;z_i,\qquad z_i\sim N(0,1)
```

so that the law of the path does not depend on the step. The antithetic pairing sets path $`i+P/2`$ equal to minus path $`i`$, which fixes the sample mean
of the state at zero. Mapping: $`t_i`$ is `grid[i]`, the report's $`K+1`$ grid points are the contract's `K = len(grid)` columns, $`a`$ is `a`, $`\sigma`$ is `sigma`, $`z_i`$ is the standard normal draw of the seeded
generator (`seed`; paired when `antithetic`), and $`x_{t_i}`$ is the column `i` of the `(P, K)` return, with $`P`$ equal to `n_paths`. The page's
`x(t_i) = x(t_{i-1}) e^{-a dt} + sigma sqrt((1 - e^{-2 a dt}) / (2 a)) z` is this equation with `dt` for $`\Delta_i`$.

### `riskvalidation.ccr.hw1f.simulate_short_rate`

```python
def simulate_short_rate(grid: np.ndarray, a: float, sigma: float, forward: Callable, n_paths: int, seed: int) -> np.ndarray: ...
```

- Units: the result (P, K) short rates, decimals, `r = phi(t) + x`; `n_paths` is even (the draws are antithetic pairs; an odd count raises `ValueError`).
- Invariants: the martingale check: the sample mean of `exp(-integral r) P(t, T; r_t)` equals `P(0, T)` within the Monte Carlo error at every grid point (test `ccr.martingale_discounted_bonds`); the mean of `r(t)` is `phi(t)` to the Monte Carlo error.
- Golden: none beyond the invariants.

### `riskvalidation.ccr.hw1f.bank_account` (added in 2.0.0)

```python
def bank_account(grid: np.ndarray, short_rate: np.ndarray, a: float, sigma: float, p0: Callable, forward: Callable) -> np.ndarray: ...
```

- Units: `grid` starts at 0; the result (P, K) is the numeraire `N(t) = exp(integral_0^t r)`.
- Invariants: the deterministic part is integrated exactly, `integral_0^t phi = -ln P(0, t) + sigma^2 / (2 a^2) [t - 2 (1 - e^{-a t}) / a + (1 - e^{-2 a t}) / (2 a)]`, with a power series in `a t` below `a t = 0.5` (limit `sigma^2 t^3 / 6`), and only the state `x` by the trapezoid rule (U9 decision H6: the trapezoid on phi biased `1 / N(t)` by 0.2 percent at five years on a semiannual grid).
- Golden: with `sigma = 0`, `1 / N(t)` equals `P(0, t)` to 1e-12 on any grid; `ccr.martingale_discounted_bonds` is green at 100,000 paths on the semiannual grid.

### `riskvalidation.ccr.hw1f.bond_option`

```python
def bond_option(is_call: bool, strike: float, expiry: float, bond_maturity: float, a: float, sigma: float, p0: Callable) -> float: ...
```

- Units: `strike` a bond price (unitless), times in years; the result a price per unit nominal.
- Invariants: `sigma_p = sigma B(T, S) sqrt((1 - e^{-2 a T}) / (2 a))` and `ZBC = P(0, S) N(h) - K P(0, T) N(h - sigma_p)` with `h = ln(P(0, S) / (K P(0, T))) / sigma_p + sigma_p / 2` (R4, `HullWhite::discountBondOption`; for `a` below `sqrt(eps)` use `sigma B sqrt(T)`); put-call parity `ZBC - ZBP = P(0, S) - K P(0, T)` to `1e-12`; the price is non-negative and agrees with the Monte Carlo of `bond_price` within the Monte Carlo error.
- Golden: `a = 0.1`, `sigma = 0.01`, `T = 2`, `S = 5`: `sigma_p = 0.033276` (recomputed from the formula, tolerance 5e-7).

Equation (technical report, `12-ccr.tex`, subsubsection "Closed forms: the bond option and the Jamshidian swaption"). For an option expiring at $`T`$
on a zero-coupon bond maturing at $`S`$ with strike $`K`$ quoted as a bond price,

```math
\begin{aligned}
\sigma_p&=\sigma\,B(T,S)\sqrt{\frac{1-e^{-2aT}}{2a}},\qquad h=\frac{\ln\frac{P(0,S)}{K\,P(0,T)}}{\sigma_p}+\frac{\sigma_p}{2},
\\ \mathrm{ZBC}&=P(0,S)\,N(h)-K\,P(0,T)\,N(h-\sigma_p),
\end{aligned}
```

where $`N`$ is the standard normal distribution function and $`\sigma_p`$ is the standard deviation of the log bond price at the expiry; the put follows from
put-call parity, $`\mathrm{ZBC}-\mathrm{ZBP}=P(0,S)-K\,P(0,T)`$. Mapping: $`K`$ is `strike`, $`T`$ is `expiry`, $`S`$ is `bond_maturity`, $`a`$ is `a`, $`\sigma`$ is `sigma`,
$`P(0,\cdot)`$ is `p0`, $`B(T,S)`$ is `bond_b(expiry, bond_maturity, a)`, and the return is $`\mathrm{ZBC}`$ when `is_call` is true and $`\mathrm{ZBP}`$ otherwise.
The page's invariant states the same $`\sigma_p`$, $`h`$ and $`\mathrm{ZBC}`$.

### `riskvalidation.ccr.hw1f.swaption_jamshidian`

```python
def swaption_jamshidian(is_payer: bool, expiry: float, fixed_times: np.ndarray, fixed_amounts: np.ndarray, a: float, sigma: float, p0: Callable, forward: Callable, nominal: float | None = None) -> float: ...
```

- Units: `fixed_times` (n,) the fixed payment times after the expiry in years, `fixed_amounts` (n,) the coupon amounts with the nominal added to the last (money); the result in the money of the nominal. `nominal` is inferred for constant coupons and required otherwise (`ValueError`).
- Invariants: the Jamshidian decomposition of R4 (QuantLib `jamshidianswaptionengine.cpp`): find `r*` with `N - sum c_i R_i(r*) = 0` by Brent on `[-10, 10]` with tolerance `1e-12` (2.0.0: an error of 1e-8 in `r*` moves the value by about the duration times 1e-8, which the parity check at 1e-9 cannot hold), the legs' strikes `K_i = R_i(r*)`, value `sum c_i ZBO(K_i)`; the type is a put for a payer swaption and a call for a receiver; payer minus receiver swaption of the same fixed rate equals the forward swap value (parity) to `1e-9`; non-negative; zero when `sigma` tends to zero and the swaption is out of the money.
- Golden: none numeric in the addendum; the C12 bake reconciles the engine against QuantLib 1.44 numerically (sizing B4), and the unit test checks parity and the Monte Carlo agreement.

Equation (technical report, `12-ccr.tex`, subsubsection "Closed forms: the bond option and the Jamshidian swaption"). A European swaption on the swap
that remains after the expiry $`T_e`$, with fixed payment times $`T_i`$, coupon amounts $`c_i`$ and the nominal $`N`$ added to the last coupon, is a portfolio of
bond options by the decomposition of Jamshidian: every bond price is decreasing in the short rate, so the payoff is exercised exactly when the short rate
is above a critical rate $`r^\ast`$ for a payer swaption and below it for a receiver swaption, where $`r^\ast`$ solves

```math
N-\sum_i c_i\,P(T_e,T_i;r^\ast)=0,\qquad \text{Swaption}=\sum_i c_i\,\mathrm{ZBO}\big(K_i=P(T_e,T_i;r^\ast)\big)
```

a put on each coupon bond for a payer swaption and a call for a receiver swaption. Mapping: $`T_e`$ is `expiry`, $`T_i`$ is `fixed_times[i]`, $`c_i`$ is
`fixed_amounts[i]`, $`N`$ is `nominal` (inferred for constant coupons, required otherwise), $`P(T_e,T_i;r)`$ is the bond price of `bond_price` (written `R_i(r)`
in the invariant above), $`K_i`$ is the strike of each bond option, $`\mathrm{ZBO}`$ is `bond_option`, the root $`r^\ast`$ is found by Brent's method on
$`[-10,10]`$ to $`10^{-12}`$, and the return is the Swaption in the money of the nominal.

### `riskvalidation.ccr.hw1f.curve_functions`

```python
def curve_functions(zero_rates: np.ndarray, tenors: np.ndarray) -> tuple[Curve, Curve]: ...
```

- Units: `zero_rates` (K,) continuously compounded zero rates (decimals per year) at `tenors` (K,) in years (strictly increasing and positive); the result `(p0, forward)` is a pair of callables of a time `t` in years (an array or a scalar; the output has the shape of `t`): `p0(t) = P(0, t) = exp(-R(t) t)` the discount factor and `forward(t) = f(0, t) = R(t) + t R'(t)` the instantaneous forward rate.
- Invariants: `R` is linear in the tenor with flat extrapolation beyond the first and last tenor (`irrbb.curves.zero_rates_at`), `f` is the forward of the same curve (`irrbb.simulation._forward_curve`), so `p0` and `forward` are those that `bond_price`, `swap_value` and `swaption_jamshidian` take as the initial curve. `ValueError("tenors must be strictly increasing and positive")` for tenors that do not increase or start at or below 0, and `ValueError` for `zero_rates` and `tenors` of different lengths. Source: `ccr/hw1f.py :: curve_functions`.
- Golden (recomputed by calling the engine): `zero_rates = [0.02, 0.03]`, `tenors = [1, 5]`: `p0(1) = 0.9801987` (`exp(-0.02)`), `p0(3) = 0.9277435` (`R(3) = 0.025`), `p0(5) = 0.8607080` (`exp(-0.15)`), `p0(10) = 0.7408182` (flat extrapolation at 0.03); `forward(1) = 0.0225`, `forward(3) = 0.0325`, `forward(5) = 0.03`, `forward(10) = 0.03`; `p0(numpy.array([1.0, 3.0]))` is `[0.9801987, 0.9277435]`.

### `riskvalidation.ccr.hw1f.calibrate_ar1`

```python
@dataclass(frozen=True)
class Ar1Fit:
    a: float; sigma: float; theta: float; a_se: float; sigma_se: float; n_obs: int; sample_start: str; sample_end: str

def calibrate_ar1(dates: list[str], short_rate: np.ndarray, before: str, min_years: float = 3.0, dt: float | None = None) -> Ar1Fit: ...
```

- Units: `dates` ISO dates, `short_rate` (N,) the shortest Treasury zero rate (decimal) on those dates; `before` an ISO date: only observations strictly before it are used; `dt` the step in years (default the median spacing); `a` per year, `sigma` per square-root year.
- Invariants: OLS of `x(t_i)` on `x(t_{i-1})` gives `c`, `b`, `delta` (the residual standard deviation with ddof 1, as the R6 listing; the OLS variance of `b` and the standard error of `delta` keep `m - 2`); `a = -ln b / dt`, `theta = c / (1 - b)`, `sigma = delta / sqrt((b^2 - 1) dt / (2 ln b))` (R6 equations 55 to 57, Brigo et al. arXiv 0812.4210); the sample window ends before `before` (the result's `sample_end < before`, the document check "no look-ahead"); fewer than `min_years` of history raises `ValueError` (CRE53.51); a series with `b >= 1` or `b <= 0` raises `ValueError` (not mean-reverting); the standard errors are those of the OLS coefficients propagated to `a` and `sigma` by the delta method (they drive the sensitivity block of B6).
- Golden: `b = 0.99`, `delta = 0.002`, `dt = 1/12` map to `a = 0.120604` and `sigma = 0.006963` (recomputed from R6 equations 55 to 57, tolerance 5e-7); a series simulated from `simulate_state` with known `a`, `sigma` is recovered within three standard errors.

Equation (technical report, `12-ccr.tex`, subsubsection "Calibration of the mean reversion and the volatility"). Writing
$`x_{t_i}=c+b\,x_{t_{i-1}}+\delta\,\epsilon_i`$ with $`\epsilon_i`$ standard normal and $`\Delta`$ the sampling step in years, the least-squares estimates
$`(\hat c,\hat b,\hat\delta)`$ map to the model by

```math
a=-\frac{\ln b}{\Delta},\qquad \theta=\frac{c}{1-b},\qquad
\sigma=\frac{\delta}{\sqrt{\dfrac{(b^{2}-1)\,\Delta}{2\ln b}}}
```

which is the discretisation of the Ornstein-Uhlenbeck process. The standard errors of $`a`$ and $`\sigma`$ follow by the delta method from the ordinary least
squares standard error of $`b`$ and the normal-theory error $`\delta/\sqrt{2(m-2)}`$ of the residual spread, with $`m`$ pairs. Mapping: $`x_{t_i}`$ is the
`short_rate` series (the observations strictly before `before`), $`\Delta`$ is `dt` (default: the median spacing of `dates`, in years), $`\hat c`$, $`\hat b`$,
$`\hat\delta`$ are the OLS intercept, slope and residual standard deviation (with ddof 1, as the invariant says), $`a`$ is `Ar1Fit.a`, $`\theta`$ is
`Ar1Fit.theta`, $`\sigma`$ is `Ar1Fit.sigma`, and the standard errors are `a_se` and `sigma_se`. A regression with $`b\notin(0,1)`$ is not mean-reverting and
raises `ValueError`, as the invariant says. The page's `a = -ln b / dt`, `theta = c / (1 - b)` and `sigma = delta / sqrt((b^2 - 1) dt / (2 ln b))`
are this equation.

## Module `riskvalidation/ccr/swaps.py`

### `riskvalidation.ccr.swaps.Swap`

```python
@dataclass(frozen=True)
class Swap:
    trade_id: str
    notional: float          # money
    fixed_rate: float        # decimal, annual-equivalent coupon rate paid per fixed period
    is_payer: bool           # the bank pays the fixed rate
    start: float             # years
    maturity: float          # years
    fixed_frequency: int     # fixed payments per year
```

- Units: as the comments; the floating leg resets on the single curve of the case (no spread).
- Invariants: `maturity > start >= 0`, `notional > 0` (otherwise `ValueError`); frozen.

### `riskvalidation.ccr.swaps.cash_flow_times`

```python
def cash_flow_times(swap: Swap) -> np.ndarray: ...
```

- Units: the result (n,) fixed payment times in years, `start + k / fixed_frequency` up to `maturity`.
- Invariants: the last time is `maturity`; cash flows are by date so a close-out window sees the flows it contains (sizing, modules table).
- Golden: `start = 0`, `maturity = 2`, frequency 2 gives `[0.5, 1.0, 1.5, 2.0]`.

### `riskvalidation.ccr.swaps.swap_value`

```python
def swap_value(swap: Swap, t: float, r: np.ndarray, a: float, sigma: float, p0: Callable, forward: Callable, last_fixing: np.ndarray | None = None) -> np.ndarray: ...
```

- Units: `t` years, `r` (P,) the short rate at `t`; `last_fixing` (P,) the simple rate fixed at the last reset date on or before `t` on each path (decimal per year); the result (P,) money, to the bank (positive is an asset); only flows after `t` are valued (sticky date, R3).
- Invariants: the fixed leg is `sum c_i P(t, T_i)` over the fixed payments after `t`. The floating leg resets on the fixed schedule: at a reset date `T_j` the coupon `N tau L_j` with `L_j = (1 / P(T_j, T_{j+1}) - 1) / tau` is fixed and paid at `T_{j+1}`. With `t` ON a reset date (or before the first one) the floating leg is `N (P(t, T_0') - P(t, T_n))` with `T_0' = t` (the next reset at or after `t`) from the affine bond prices and `last_fixing` is not used. With `t` STRICTLY BETWEEN two resets `T_j < t < T_{j+1}` the current coupon is already fixed at `T_j` and the floating leg is `N tau L_j P(t, T_{j+1}) + N (P(t, T_{j+1}) - P(t, T_n))`, which needs the path's fixing: `last_fixing` is required there and its absence raises `ValueError` (the valuation is never silently approximated). A payer value is minus the receiver value of the same terms; at `t = 0` on today's curve with the par fixed rate the value is 0 to `1e-12`; no flows after `t` gives value 0.
- Golden: a flat curve `P(0, T) = exp(-0.03 T)`, a receiver swap at its par rate has value 0 at `t = 0` for any `a`, `sigma`. With `sigma = 0` and a one-period swap `[0, 0.5]`, at `t = 0.25` (between resets) the floating coupon is `N (e^{0.015} - 1)` paid at 0.5 and the floating leg is `N (e^{0.0075} - e^{-0.0075}) = 0.01500014 N` (recomputed, tolerance 5e-9).

Equation (technical report, `12-ccr.tex`, subsubsection "The value of a swap along a path"). A swap has notional $`N`$, a fixed rate $`K`$, fixed payment
times $`T_i`$ with accrual fractions $`\tau_i`$ and fixed coupons $`c_i=N K\tau_i`$. At a reset date $`T_j`$ the floating coupon $`N\tau L_j`$ with
$`L_j=\big(1/P(T_j,T_{j+1})-1\big)/\tau`$ is fixed and paid at $`T_{j+1}`$. Only the flows after the valuation date $`t`$ are valued (the sticky-date convention
of the close-out), and the floating leg is

```math
\begin{aligned}
V^{\mathrm{float}}(t)&=N\big(P(t,T_{0}')-P(t,T_n)\big),\quad t\text{ on or before a reset, }T_0'\text{ the next reset},
\\ V^{\mathrm{float}}(t)&=N\tau L_j\,P(t,T_{j+1})+N\big(P(t,T_{j+1})-P(t,T_n)\big),\quad T_j\lt t\lt T_{j+1},
\end{aligned}
```

where the second case needs the fixing $`L_j`$ of the same path; its absence is an error and is never approximated. The value to the bank of a payer swap
is $`V^{\mathrm{float}}-\sum_i c_i P(t,T_i)`$ over the remaining payments, and a receiver swap has the opposite sign. Mapping: $`N`$ is `swap.notional`, $`K`$ is
`swap.fixed_rate`, $`\tau_i`$ (and the $`\tau`$ of the floating coupon of period $`j`$) is the accrual of the period, the entry of `cash_flow_times(swap)` minus the reset date before it
(`1 / swap.fixed_frequency` except for a short last period that ends at the maturity), $`T_i`$ are the `cash_flow_times(swap)`, $`t`$ is `t`, $`P(t,T;r_t)`$ is the `bond_price` at the path's
short rate `r`, $`L_j`$ is `last_fixing` (decimal per year, one per path), and the return is the value of the swap per path, a payer when `swap.is_payer` and
minus it for a receiver. The page's two cases of the floating leg are these two lines.

### `riskvalidation.ccr.swaps.par_fixed_rate`

```python
def par_fixed_rate(maturity: float, frequency: int, p0: Callable, start: float = 0.0) -> float: ...
```

- Units: the result a decimal per year.
- Invariants: `(P(0, start) - P(0, maturity)) / (sum (1 / frequency) P(0, T_i))`; the value of a swap at that rate is 0.
- Golden: flat continuous `0.03`, `start = 0`, `maturity = 1`, `frequency = 1` gives `(1 - e^{-0.03}) / e^{-0.03} = 0.030455` (recomputed).

### `riskvalidation.ccr.swaps.reset_times`

```python
def reset_times(swap: Swap) -> np.ndarray: ...
```

- Units: the result (n,) the reset dates of the floating leg in years: the start and every fixed payment time but the last (`cash_flow_times(swap)[:-1]`), so a swap has as many resets as fixed payments.
- Invariants: strictly increasing, the first is `swap.start`, all are before `swap.maturity`. Source: `ccr/swaps.py :: reset_times`.
- Golden (recomputed by calling the engine): `start = 0`, `maturity = 2`, frequency 2 gives `[0.0, 0.5, 1.0, 1.5]` (payments `[0.5, 1.0, 1.5, 2.0]`); `start = 0.25`, `maturity = 1`, frequency 1 gives `[0.25]` (one payment, at 1.0).

### `riskvalidation.ccr.swaps.simulation_grid`

```python
def simulation_grid(grid: np.ndarray, swaps: list[Swap]) -> np.ndarray: ...
```

- Units: `grid` (G,) exposure dates in years, nonnegative and strictly increasing; the result (G',) the union of `grid` and every reset date of every swap that is not after the last grid point (within `TIME_TOL = 1e-9`), sorted, with dates closer than `TIME_TOL` merged: the grid to simulate on, so that the fixing at the last reset is read from the same path that `swap_values_on_grid` values.
- Invariants: contains every date of `grid` to within `TIME_TOL` (`1e-9` years: of two dates closer than that the merge keeps the first); strictly increasing; adds no date after `grid[-1]`; `ValueError("grid must be nonnegative and strictly increasing")` otherwise. Source: `ccr/swaps.py :: simulation_grid`.
- Golden (recomputed by calling the engine): `grid = [0, 0.5, 1, 1.5, 2]` with the two swaps above gives `[0, 0.25, 0.5, 1, 1.5, 2]` (the reset `0.25` of the second swap is the only new date); `grid = [0, 1]` with the first swap gives `[0, 0.5, 1]`; `grid = [0.5, 0.5]` and `grid = [-0.1, 1]` raise `ValueError`.

### `riskvalidation.ccr.swaps.swap_values_on_grid`

```python
def swap_values_on_grid(swaps: list[Swap], grid: np.ndarray, short_rate: np.ndarray, a: float, sigma: float, p0: Callable, forward: Callable) -> np.ndarray: ...
```

- Units: `short_rate` (P, K) from `simulate_short_rate`; the result (S, P, K) money per swap, path and grid point.
- Invariants: equals `swap_value` at each grid point; the sum over swaps is the netting-set value (netting is on the sum, not the sum of positive parts). The simulation grid is the union of `grid` and every reset date of every swap, so the fixing at the last reset is read from the same path (`last_fixing`) and the value between resets is exact on the path. `grid` is that simulation grid: it contains every reset date (`simulation_grid` builds it, a `ValueError` names `grid` otherwise), and the caller extracts the report dates from the result.
- Golden: a single swap at its par rate has mean value 0 at the first grid point within the Monte Carlo error of `sigma sqrt(t)` scale.

## Module `riskvalidation/ccr/exposure.py`

### `riskvalidation.ccr.exposure.expected_exposure`

```python
def expected_exposure(values: np.ndarray, numeraire: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]: ...
```

- Units: `values` (P, K) netting-set values (money); `numeraire` (P, K) the numeraire `N(t)` for the discounted measure, `None` for the undiscounted Basel style; the result `(ee, mc_se)` each (K,) in money, `ee = mean(max(values, 0) / N)`, `mc_se` its Monte Carlo standard error `std / sqrt(P)`.
- Invariants: `EE >= 0`; ENE is `expected_exposure(-values)`; `EE - ENE` equals the mean of the value (to `1e-9`); the discounted EE is at most the undiscounted one for positive rates.
- Golden: values `[[-1, 2], [3, -4]]` give `EE = [1.5, 1.0]` and `ENE = [0.5, 2.0]` (arithmetic).

Equations (technical report, `12-ccr.tex`, subsubsection "Exposure measures"; and `17-proposed.tex`, subsection "Reconciliation against reference engines and
printed answers"). For a netting set of value $`V(t)`$ and numeraire $`N(t)`$, the expected exposure and the expected negative exposure are

```math
\mathrm{EE}(t)=E\!\left[\frac{\max(V(t),0)}{N(t)}\right],\qquad \mathrm{ENE}(t)=E\!\left[\frac{\max(-V(t),0)}{N(t)}\right]
```

the first the exposure to the counterparty and the second the bank's own, reported as a positive number. The Basel style measure is undiscounted,
$`\mathrm{EE}_B(t)=E[\max(V(t),0)]`$, and in the simulation measure $`\mathrm{EE}_B(t)=\mathrm{EE}(t)/P(0,t)`$. With $`V_i(t)`$ the value on path $`i`$ and $`P`$ the number of
paths, the expected exposure and its Monte Carlo standard error are

```math
\mathrm{EE}(t)=\mathbb E\!\left[\frac{\max(V(t),0)}{N(t)}\right],\qquad
\widehat{\mathrm{se}}(t)=\frac{1}{\sqrt{P}}\,\mathrm{sd}_i\!\left(\frac{\max(V_i(t),0)}{N_i(t)}\right)
```

Mapping: $`V_i(t_k)`$ is `values[i, k]`, $`N_i(t_k)`$ is `numeraire[i, k]` (with `numeraire = None` the denominator is 1, the undiscounted Basel style
$`\mathrm{EE}_B`$), $`P`$ is `values.shape[0]`, $`\mathrm{EE}(t_k)`$ is `ee[k]` and $`\widehat{\mathrm{se}}(t_k)`$ is `mc_se[k]` (the page's `std / sqrt(P)`);
$`\mathrm{ENE}`$ is the `ee` of `expected_exposure(-values, numeraire)`, as the invariant above states.

### `riskvalidation.ccr.exposure.effective_ee`

```python
def effective_ee(ee: np.ndarray, current_exposure: float = 0.0) -> np.ndarray: ...
```

- Units: `ee` (K,) money; the result (K,) money.
- Invariants: `Effective EE_{t_k} = max(Effective EE_{t_{k-1}}, EE_{t_k})` with `Effective EE_{t_0}` the current exposure (CRE53.12 equation 2, R9); non-decreasing; at least `ee`.
- Golden: `[1, 3, 2]` gives `[1, 3, 3]`.

Equation (technical report, `12-ccr.tex`, subsubsection "Exposure measures"; the first expression of the numbered equation of the effective measures).
The regulatory measure of the internal model method is the running maximum of the expected exposure:

```math
\mathrm{EEE}_{t_k}=\max(\mathrm{EEE}_{t_{k-1}},\mathrm{EE}_{t_k})
```

with $`\mathrm{EEE}_{t_0}`$ the current exposure. Mapping: $`\mathrm{EE}_{t_k}`$ is `ee[k]`, $`\mathrm{EEE}_{t_k}`$ is the entry `k` of the return, and
$`\mathrm{EEE}_{t_0}`$ is `current_exposure` (the report adds that in Contraste the effective EE starts from zero and the current exposure is the
replacement cost of the SA-CCR block).

### `riskvalidation.ccr.exposure.effective_epe`

```python
def effective_epe(grid: np.ndarray, eff_ee: np.ndarray, horizon: float = 1.0) -> float: ...
```

- Units: `grid` (K,) years, strictly increasing; the result in money (the EEPE).
- Invariants: `sum_{t_k <= min(1, maturity)} EffectiveEE_k dt_k` over the covered time (CRE53.13 equation 3, R9, weights `dt_k = t_k - t_{k-1}`, `t_0 = 0`), normalised by the covered time so that a constant profile returns its value; at most the maximum of the EE the profile came from; EEPE recomputed from EE equals the document value (test `ccr.eepe_recomputed`).
- Golden: grid `[0.25, 0.5, 1.0]`, effective EE `[1, 3, 3]` gives `(1 x 0.25 + 3 x 0.25 + 3 x 0.5) / 1 = 2.5`.

Equation (technical report, `12-ccr.tex`, subsubsection "Exposure measures"; the first expression of the second line of the numbered equation of the
effective measures). The effective expected positive exposure is the time average of the running maximum over the first year:

```math
\mathrm{EEPE}=\frac{\sum_{t_k\le T_h}\mathrm{EEE}_{t_k}\,\Delta t_k}{\sum_{t_k\le T_h}\Delta t_k},\qquad \Delta t_k=t_k-t_{k-1},\ t_0=0
```

with $`T_h`$ the horizon of the average; it is the weighted average of CRE53.13, whose denominator is the time the profile covers, and it equals the plain
sum when the profile covers one year. Mapping: $`t_k`$ is `grid[k]`, $`\mathrm{EEE}_{t_k}`$ is `eff_ee[k]`, $`T_h`$ is `horizon` (default 1), the
denominator is the last grid point at or before the horizon (the covered time of the invariant above), and the return is $`\mathrm{EEPE}`$. The function
has no cap at the longest maturity of the netting set: a grid that runs past the maturity of a set that matures within the horizon is averaged over the
whole horizon, with the effective EE held at its running maximum.

### `riskvalidation.ccr.exposure.epe`

```python
def epe(grid: np.ndarray, ee: np.ndarray, horizon: float = 1.0) -> float: ...
```

- Units: as `effective_epe`.
- Invariants: the plain time-weighted average of EE over the first year (dossier 05 C.1 `EPE_B`); at most `effective_epe` of the same EE.
- Golden: grid `[0.25, 0.5, 1.0]`, EE `[1, 3, 2]` gives `(0.25 + 0.75 + 1.0) = 2.0`.

### `riskvalidation.ccr.exposure.pfe`

```python
def pfe(values: np.ndarray, quantile: float, seed: int = 0, n_bootstrap: int = 200) -> tuple[np.ndarray, np.ndarray]: ...
```

- Units: `values` (P, K) money, `quantile` in (0, 1); `seed` the seed of the bootstrap resampling (`numpy.random.default_rng(seed)`, so the same inputs and the same `seed` give the same `mc_se`) and `n_bootstrap` its resamples; the result `(pfe, mc_se)` each (K,) in money, `pfe = max(quantile of the value, 0)`.
- Invariants: dossier 05 C.1 `PFE_alpha(t) = (inf {x : F_t(x) >= alpha})^+`; non-negative; non-decreasing in the quantile; at least EE for a quantile `q` with `Phi^-1(q) >= phi(0)` (about 0.655) on a symmetric zero-mean normal value (at 0.5 the median is 0 while EE is 0.3989); the standard error is the order-statistic one (`sqrt(q (1 - q) / P) / density`, estimated by the bootstrap of the sample, seeded).
- Golden: the values `1, 2, ..., 100` at quantile 0.95 give 95 (the inverse empirical distribution).

Equation (technical report, `12-ccr.tex`, subsubsection "Exposure measures"). The potential future exposure at level $`q`$ is the positive part of the
$`q`$-quantile of the value, and netting is stated on the sum of the values:

```math
\mathrm{PFE}_q(t)=\Big(\inf\{x:F_t(x)\ge q\}\Big)^{+},\qquad \max\Big(\sum_s v_s,0\Big)\le\sum_s\max(v_s,0)
```

where $`F_t`$ is the distribution function of the value; the standard error of the quantile is estimated by the bootstrap of the paths with a fixed seed.
Mapping: $`q`$ is `quantile`, $`F_t`$ is the empirical distribution of column `k` of `values`, $`\mathrm{PFE}_q(t_k)`$ is `pfe[k]`, the standard error is `mc_se`
(bootstrapped with `n_bootstrap` resamples of the generator `seed`). The second expression is the netting inequality that `net_values` and
`netting_benefit` rest on: $`v_s`$ is the value of trade `s`, the left side is the netted exposure of `net_values` and the right side is the sum of the
single-trade exposures, so `netting_benefit` is non-negative.

### `riskvalidation.ccr.exposure.net_values`

```python
def net_values(values_by_trade: np.ndarray) -> np.ndarray: ...
```

- Units: `values_by_trade` (S, P, K) money; the result (P, K).
- Invariants: the sum over trades; the netted EE is at most the sum of the single-trade EE for any input (`max(sum v, 0) <= sum max(v, 0)`), the difference being the netting benefit.
- Golden: trades `+1` and `-1` on one path give 0 and the netted EE is 0 while the sum of single-trade EE is 1.

### `riskvalidation.ccr.exposure.netting_benefit`

```python
def netting_benefit(ee_by_trade: np.ndarray, ee_netted: np.ndarray) -> np.ndarray: ...
```

- Units: `ee_by_trade` (S, K), `ee_netted` (K,) money; the result (K,) money.
- Invariants: `sum_s EE_s - EE_netted`; non-negative when the EEs come from the same paths.
- Golden: `[[1, 2], [1, 2]]` and `[1.5, 3.0]` give `[0.5, 1.0]`.

### `riskvalidation.ccr.exposure.effective_maturity`

```python
def effective_maturity(grid: np.ndarray, ee: np.ndarray, eff_ee: np.ndarray, df: np.ndarray, cap: float = 5.0) -> float: ...
```

- Units: `df` (K,) discount factors; the result in years.
- Invariants: CRE53.20 `M = (sum_{t_k <= 1} EffEE dt df + sum_{t_k > 1} EE dt df) / (sum_{t_k <= 1} EffEE dt df)`, capped at `cap` (5 years); when every contract matures within one year the second sum is empty and `M = 1`; at least 1.
- Golden: a profile whose grid ends at or before one year gives `M = 1` exactly.

Equation (technical report, `12-ccr.tex`, subsubsection "Exposure measures"; the second expression of the second line of the numbered equation of
the effective measures). The effective maturity is

```math
M=\min\!\left(5,\ \frac{\sum_{t_k\le1}\mathrm{EEE}_k\Delta t_kdf_k+\sum_{t_k\gt 1}\mathrm{EE}_k\Delta t_kdf_k}{\sum_{t_k\le1}\mathrm{EEE}_k\Delta t_kdf_k}\right)
```

with $`df_k`$ the discount factors; when every contract matures within the year the effective maturity is 1, and the cap is five years. Mapping: $`t_k`$ is
`grid[k]`, $`\Delta t_k=t_k-t_{k-1}`$, $`\mathrm{EE}_k`$ is `ee[k]`, $`\mathrm{EEE}_k`$ is `eff_ee[k]`, $`df_k`$ is `df[k]`, the cap 5 is `cap`, and the return is $`M`$ in
years. The page's `M = (sum_{t_k <= 1} EffEE dt df + sum_{t_k > 1} EE dt df) / (sum_{t_k <= 1} EffEE dt df)` is the fraction.

### `riskvalidation.ccr.exposure.analytic_ee_single_swap`

```python
def analytic_ee_single_swap(swap: Swap, grid: np.ndarray, a: float, sigma: float, p0: Callable, forward: Callable) -> np.ndarray: ...
```

- Units: the result (K,) the undiscounted EE in money.
- Invariants: rung 2 (R4, derived statement): `EE_B(t) = Swaption(0; t) / P(0, t)` where the swaption is the payer one (payer swap) or the receiver one (receiver swap) expiring at `t` on the remaining swap, from `swaption_jamshidian`; flows at or before `t` are excluded (sticky date). The identity holds on the swap's RESET dates only: between resets the remaining swap has a fixed current coupon and is not a forward-starting swap, so a grid point that is neither a reset date nor at or after the maturity raises `ValueError`; the comparison with the Monte Carlo `expected_exposure` (test `ccr.ee_analytic_vs_simulated`) is made at the reset dates, within the Monte Carlo error, on the simulation grid of `swap_values_on_grid`; valid for the risk-neutral measure only (a check of the engine's EE, not a real-world measure).
- Golden: at the last grid point at or after the maturity the EE is 0.

Equation (technical report, `12-ccr.tex`, subsubsection "The analytic profile of one swap"). Without collateral, $`E[\max(V(t),0)/N(t)]`$ is by
risk-neutral pricing the price today of a European option that pays $`\max(V(t),0)`$ at $`t`$, that is a swaption expiring at $`t`$ on the remaining swap, a payer
swaption for a payer swap and a receiver swaption for a receiver swap. Dividing by the discount factor to the expiry moves the expectation to the
$`t`$-forward measure:

```math
\mathrm{EE}_B(t)=\frac{\mathrm{Swaption}(0;t)}{P(0,t)}
```

with the swaption of the Jamshidian equation under `swaption_jamshidian` and the flows at or before $`t`$ excluded. Mapping: $`t`$ is the entry of `grid`,
$`P(0,t)`$ is `p0(t)`, $`\mathrm{Swaption}(0;t)`$ is `swaption_jamshidian` of the remaining swap (payer or receiver by `swap.is_payer`), and
$`\mathrm{EE}_B(t)`$ is the entry of the return. The identity holds on the reset dates of the swap only, which is why the function refuses a grid point that is
neither a reset nor at or after the maturity; the report presents it as a derivation from the definition of exposure and not as a result transcribed from a
paper, valid in the risk-neutral measure of the model.

### `riskvalidation.ccr.exposure.rung1_ead`

```python
def rung1_ead(v: float, c: float, addon_aggregate: float, margined: bool = False, th: float = 0.0, mta: float = 0.0, nica: float = 0.0) -> float: ...
```

- Units: money in one currency.
- Invariants: decision D3: ladder rung 1 is SA-CCR's `1.4 (RC + PFE)`; the function is a thin wrapper of `riskvalidation.regulatory.sa_ccr.netting_set_ead` (it only ties the ladder numbering to a public name) and equals its `netting_set_ead(...).ead` exactly.
- Golden: the CRE99 netting set 5 inputs of `engine-regulatory-api` give 1,878.9 (printed 1,879), to one unit.

## Module `riskvalidation/ccr/collateral.py`

ORE credit support amount and delivery amount equations with the close-out grid approach and a sticky-date close-out (addendum R3, ORE `xva.tex` at tag 1.8.17.0). The Andersen, Pykhtin and Sokol timelines are not modelled; that limit is stated in the document.

### `riskvalidation.ccr.collateral.credit_support_amount`

```python
def credit_support_amount(npv: np.ndarray, independent_amount: float, threshold_receive: float, threshold_pay: float) -> np.ndarray: ...
```

- Units: money; the result as `npv`.
- Invariants: with `x = NPV + IA`: `max(0, x - Th_rec)` if `x >= 0`, `min(0, x + Th_pay)` if `x < 0` (R3); with `NPV = 0`, `Th_rec = 0` and `IA > 0` the amount equals `IA` (the independent amount is an offset to the threshold).
- Golden: `NPV = 100`, `IA = 0`, `Th_rec = 0` gives 100; `NPV = 100`, `Th_rec = 30` gives 70; `NPV = -50`, `Th_pay = 20` gives -30; `NPV = 0`, `IA = 5` gives 5.

Equation (technical report, `12-ccr.tex`, subsubsection "Collateral, the margin period of risk and initial margin"; the first line of the numbered
equation of the credit support amount and the delivery amount). With a credit support annex the bank holds collateral against the value. At a margin date
the credit support amount depends on the netting-set value $`\mathrm{NPV}`$, the independent amount $`IA`$ (positive when received) and the thresholds
$`Th_{rec}`$ and $`Th_{pay}`$:

```math
\mathrm{CSA}=\begin{cases}\max(0,\mathrm{NPV}+IA-Th_{rec}), & \mathrm{NPV}+IA\ge0\\ \min(0,\mathrm{NPV}+IA+Th_{pay}), & \mathrm{NPV}+IA\lt 0\end{cases}
```

Mapping: $`\mathrm{NPV}`$ is `npv`, $`IA`$ is `independent_amount`, $`Th_{rec}`$ is `threshold_receive`, $`Th_{pay}`$ is `threshold_pay`, and $`\mathrm{CSA}`$ is the
return; the page's `x = NPV + IA` is the test variable of the two cases.

### `riskvalidation.ccr.collateral.delivery_amount`

```python
def delivery_amount(csa: np.ndarray, collateral: np.ndarray, outstanding_calls: np.ndarray, mta: float) -> np.ndarray: ...
```

- Units: money.
- Invariants: `Delta = CSA - C - M`; `D = Delta` if `|Delta| >= MTA`, else 0 (R3); with `MTA = 0` it is `Delta`.
- Golden: `CSA = 100`, `C = 90`, `M = 0`, `MTA = 10` gives 10; `C = 92` gives 0 (the shortfall 8 is below the MTA).

Equation (technical report, `12-ccr.tex`, subsubsection "Collateral, the margin period of risk and initial margin"; the second line of the numbered
equation of the credit support amount and the delivery amount). The delivery amount is the shortfall of the held collateral $`C`$ and the outstanding calls
$`M`$ against the credit support amount, if it exceeds the minimum transfer amount $`MTA`$:

```math
\Delta=\mathrm{CSA}-C-M,\qquad D=\begin{cases}\Delta,&|\Delta|\ge MTA\\0,&|\Delta|\lt MTA\end{cases}
```

Mapping: $`\mathrm{CSA}`$ is `csa`, $`C`$ is `collateral`, $`M`$ is `outstanding_calls`, $`MTA`$ is `mta`, and $`D`$ is the return.

### `riskvalidation.ccr.collateral.mpor_floor`

```python
def mpor_floor(repo_only: bool = False, n_trades: int = 0, illiquid: bool = False, disputes_over_two: bool = False) -> int: ...
```

- Units: the result in business days.
- Invariants: CRE53.24: 5 for repo-style netting sets, 10 otherwise; 20 when the number of trades exceeds 5000 or the collateral is illiquid or an OTC derivative cannot be easily replaced; CRE53.25: more than two disputes longer than the MPoR over two quarters double the floor.
- Golden: `mpor_floor()` = 10; `mpor_floor(repo_only=True)` = 5; `mpor_floor(n_trades=5001)` = 20; `mpor_floor(disputes_over_two=True)` = 20.

### `riskvalidation.ccr.collateral.mpor_with_remargining`

```python
def mpor_with_remargining(floor: int, remargining_days: int) -> int: ...
```

- Units: business days.
- Invariants: CRE53.26 `F + N - 1`; `N = 1` gives `F`.
- Golden: `(10, 1)` gives 10; `(10, 5)` gives 14 (R3).

### `riskvalidation.ccr.collateral.collateralised_exposure`

```python
def collateralised_exposure(value_closeout: np.ndarray, collateral: np.ndarray) -> np.ndarray: ...
```

- Units: `value_closeout` (P, K) the netting-set value on the close-out grid, `collateral` (P, K) the balance determined at the default date minus the MPoR; money.
- Invariants: the residual `max(V(t) - C(t), 0)` (R3, Hull-White equation 4); positive "even if minimum transfer amounts and thresholds are zero" (because of the lag); with zero threshold and an MPoR tending to zero the exposure tends to zero (the close-out value tends to the collateral); never above the uncollateralised exposure plus the maximum collateral posted by the bank.
- Golden: the ORE lagged toy example of R3: value 10, collateral 8 gives residual 2.

Equation (technical report, `12-ccr.tex`, subsubsection "Collateral, the margin period of risk and initial margin"). Collateral does not remove the
exposure, because after a default the bank closes out the netting set only after a margin period of risk $`\tau`$ during which no margin is received. The
residual exposure at the default time $`t`$ is the close-out value $`V(t)`$ against the collateral that could last be received, $`C(t-\tau)`$, and it is
positive even with zero thresholds and zero minimum transfer amount:

```math
E_C(t)=\max\big(V(t)-C(t-\tau),\,0\big)
```

Mapping: $`V(t)`$ is `value_closeout` (on the close-out grid, the grid offset by $`\tau`$), $`C(t-\tau)`$ is `collateral` (the balance determined at the default
date minus the margin period of risk), and $`E_C(t)`$ is the return, per path and grid point. The page's `max(V(t) - C(t), 0)` is this equation with the
lag carried by the two grids.

### `riskvalidation.ccr.collateral.variation_margin_exposure`

```python
def variation_margin_exposure(values_main: np.ndarray, values_closeout: np.ndarray, independent_amount: float, threshold_receive: float, threshold_pay: float, mta: float) -> tuple[np.ndarray, np.ndarray]: ...
```

- Units: `values_main` and `values_closeout` (P, K) money on the default grid and on the grid offset by the MPoR; the result `(exposure, collateral_balance)` each (P, K).
- Invariants: the balance follows `credit_support_amount` and `delivery_amount` on the main grid; the exposure is `collateralised_exposure(values_closeout, balance)`; the cash flows of the close-out window are those of the sticky-date approach (a swap with no flows in the window needs no spike); an uncollateralised netting set takes the main grid value (ORE).
- Golden: threshold and MTA zero, a path whose value is constant gives exposure 0.

### `riskvalidation.ccr.collateral.dynamic_initial_margin`

```python
def dynamic_initial_margin(values_now: np.ndarray, values_mpor: np.ndarray, flows: np.ndarray, quantile: float, horizon_calendar_days: int, mpor_calendar_days: int, order: int = 2, regressor: np.ndarray | None = None) -> np.ndarray: ...
```

- Units: `values_now` and `values_mpor` (P,) the netting-set value at `t` and at `t + MPoR`, `flows` (P,) the cash flows in the window, all in money; `regressor` (P,) a market variable (default `values_now`); the result (P,) the DIM per path in money.
- Invariants: R2 (ORE `xva.tex`, `dimregressioncalculator.cpp`): `X = V(t + MPoR) + F - V(t)`; `E[X^2]` by regression of `X^2` on a polynomial of the regressor of the given order (order 0 is the sample variance); `S = sqrt(max(E[X^2] - E[X]^2, 0))` with `E[X]` the sample mean; `DIM = Phi^{-1}(quantile) S sqrt(horizon_calendar_days / mpor_calendar_days)`, both in CALENDAR days as ORE computes `horizonCalendarDays / mporCalendarDays` (10 business days are 14 calendar days, 20 are 28); zero where `S` is zero; non-negative; labelled a regression proxy, never SIMM (SIMM is not used: its public notice restricts use to a market participant's own transactions).
- Golden: order 0, `X` samples `[-2, -1, 1, 2]` (zero flows, `values_now = 0`), quantile 0.99, `horizon_calendar_days = mpor_calendar_days`: `S = sqrt(2.5) = 1.581139` and `DIM = 2.326348 x 1.581139 = 3.678279` (recomputed; the guide's rounded factor 2.33 gives 3.684053).

Equation (technical report, `12-ccr.tex`, subsubsection "Collateral, the margin period of risk and initial margin"). With the netting-set value
$`\mathrm{NPV}`$, the margin period $`\Delta_m`$ in calendar days and the cash flows $`F`$ of the period, the change in value over the period is
$`X(t)=\mathrm{NPV}(t+\Delta_m)+F(t,t+\Delta_m)-\mathrm{NPV}(t)`$ and the dynamic initial margin is

```math
\mathrm{DIM}(t)=\Phi^{-1}(q)\,\sqrt{E_t[X^2]-E_t^2[X]}\;\sqrt{\frac{H}{\Delta_m}},\qquad E_t[X^2]\approx c_0+c_1v+\dots+c_nv^n
```

where $`\Phi^{-1}(q)`$ is the normal quantile of the confidence level, $`H`$ the horizon of the margin in calendar days, and the conditional second moment is
regressed over the Monte Carlo paths on a polynomial of the netting-set value $`v`$. It is a regression proxy and never the ISDA SIMM. Mapping:
$`\mathrm{NPV}(t)`$ is `values_now`, $`\mathrm{NPV}(t+\Delta_m)`$ is `values_mpor`, $`F`$ is `flows`, $`q`$ is `quantile`, $`H`$ is `horizon_calendar_days`,
$`\Delta_m`$ is `mpor_calendar_days`, the polynomial degree $`n`$ is `order` and the variable $`v`$ is `regressor` (default `values_now`); $`\mathrm{DIM}(t)`$ is the
return, per path. The page's invariant fixes $`E_t[X]`$ as the sample mean and floors the radicand at 0 (`S = sqrt(max(E[X^2] - E[X]^2, 0))`), which the
report's equation leaves to the estimator.

### `riskvalidation.ccr.collateral.apply_initial_margin`

```python
def apply_initial_margin(exposure_before_im: np.ndarray, dim: np.ndarray) -> np.ndarray: ...
```

- Units: money.
- Invariants: `max(exposure - DIM, 0)` (R2, `nettedexposurecalculator.cpp`); at most `exposure_before_im`; with `dim = 0` it is unchanged; IM applies only with variation margin ("don't apply initial margin without VM"): the caller passes the VM exposure.
- Golden: exposure 5, DIM 2 gives 3; exposure 1, DIM 2 gives 0.

## Module `riskvalidation/ccr/cva.py`

### `riskvalidation.ccr.cva.survival_from_spread`

```python
def survival_from_spread(spread: np.ndarray, t: np.ndarray, lgd: float) -> np.ndarray: ...
```

- Units: `spread` per year (decimal), `t` years, `lgd` in (0, 1]; the result in (0, 1].
- Invariants: the credit triangle `lambda = s / LGD`, `S(t) = exp(-s t / LGD)` (dossier 05 C.2, Hull-White equation 6 and page 13); `S(0) = 1`; non-increasing in `t`; a zero spread gives 1.
- Golden: `s = 0.012`, `LGD = 0.6`, `t = 5` gives `exp(-0.1) = 0.904837` (recomputed).

Equation (technical report, `12-ccr.tex`, subsubsection "CVA, DVA and wrong-way risk"; the survival expression of the first line of the numbered equation
of the unilateral CVA and DVA). With a spread $`s`$ per year and a loss given default $`LGD`$ the credit triangle gives the survival probability

```math
S(t)=\exp\!\Big[-\frac{s\,t}{LGD}\Big]
```

Mapping: $`s`$ is `spread`, $`t`$ is `t`, $`LGD`$ is `lgd`, and $`S(t)`$ is the return.

### `riskvalidation.ccr.cva.default_probabilities`

```python
def default_probabilities(survival: np.ndarray) -> np.ndarray: ...
```

- Units: `survival` (K+1,) at `t_0 = 0, ..., t_K`; the result (K,).
- Invariants: `PD(t_{i-1}, t_i) = S(t_{i-1}) - S(t_i)`; non-negative; sums to `S(0) - S(t_K)`.
- Golden: `[1, 0.9, 0.8]` gives `[0.1, 0.1]` (arithmetic).

Equation (technical report, `12-ccr.tex`, subsubsection "CVA, DVA and wrong-way risk"; the default-probability expression of the first line of the numbered
equation of the unilateral CVA and DVA). The default probability of a bucket is

```math
\mathrm{PD}(t_{i-1},t_i)=S(t_{i-1})-S(t_i)
```

Mapping: $`S(t_i)`$ is `survival[i]` (with `survival[0]` at $`t_0=0`$), and $`\mathrm{PD}(t_{i-1},t_i)`$ is the entry `i - 1` of the return.

### `riskvalidation.ccr.cva.cva`

```python
def cva(epe_discounted: np.ndarray, pd: np.ndarray, lgd: float) -> tuple[float, np.ndarray]: ...
```

- Units: `epe_discounted` (K,) money (the discounted EE at `t_i`), `pd` (K,), `lgd` in (0, 1]; the result `(cva, terms)` with `terms` (K,) the bucket terms in money.
- Invariants: dossier 05 C.2 `CVA = sum PD(t_{i-1}, t_i) LGD EPE(t_i)` (the advanced discretisation); CVA is a positive cost; with a zero spread (`pd = 0`) CVA is exactly 0; linear in `lgd` and in the EE; the document's `cva_dva.buckets` are `terms`, so CVA recomputed from EE equals the document value (test `ccr.cva_recomputed`).
- Golden: `epe = [10, 20]`, `pd = [0.1, 0.1]`, `lgd = 0.6` gives `0.6 + 1.2 = 1.8` (arithmetic).

Equation (technical report, `12-ccr.tex`, subsubsection "CVA, DVA and wrong-way risk"; the CVA line of the numbered equation of the unilateral CVA and
DVA). The unilateral, discretised CVA with independence between exposure and default is

```math
\mathrm{CVA}=LGD\sum_i\mathrm{PD}(t_{i-1},t_i)\,\mathrm{EE}(t_i)
```

with the discounted expectation $`\mathrm{EE}`$ of the exposure equation under `expected_exposure`. This is the advanced discretisation of ORE; CVA is a cost
and is exactly zero at a zero spread, and for given default probabilities it is linear in the loss given default and in the exposure. Mapping: $`LGD`$ is `lgd`,
$`\mathrm{PD}(t_{i-1},t_i)`$ is `pd[i - 1]`, $`\mathrm{EE}(t_i)`$ is `epe_discounted[i - 1]` (for $`i`$ counted from 1 as in the report), and $`\mathrm{CVA}`$ is the first return; the terms of the sum are the second
return `terms`. The page's `CVA = sum PD(t_{i-1}, t_i) LGD EPE(t_i)` is this equation.

### `riskvalidation.ccr.cva.dva`

```python
def dva(ene_discounted: np.ndarray, pd_bank: np.ndarray, lgd_bank: float) -> tuple[float, np.ndarray]: ...
```

- Units: as `cva` with the bank's own default probabilities and the discounted ENE.
- Invariants: `DVA = sum PD_Bank LGD_Bank ENE(t_i)` (dossier 05 C.2); a positive benefit; zero with a zero bank spread; the simple form `BCVA = CVA - DVA` (the first-to-default form is not implemented, stated).
- Golden: the `cva` golden with the ENE in place of the EPE gives 1.8.

Equation (technical report, `12-ccr.tex`, subsubsection "CVA, DVA and wrong-way risk"; the DVA line of the numbered equation of the unilateral CVA and
DVA). The unilateral DVA is

```math
\mathrm{DVA}=LGD_B\sum_i\mathrm{PD}_B(t_{i-1},t_i)\,\mathrm{ENE}(t_i)
```

with the subscript $`B`$ for the bank's own curve and loss given default; DVA is a benefit, and the simple bilateral value is $`\mathrm{CVA}-\mathrm{DVA}`$ (the
first-to-default form is not implemented). Mapping: $`LGD_B`$ is `lgd_bank`, $`\mathrm{PD}_B(t_{i-1},t_i)`$ is `pd_bank[i - 1]`, $`\mathrm{ENE}(t_i)`$ is
`ene_discounted[i - 1]` (for $`i`$ counted from 1 as in the report), and $`\mathrm{DVA}`$ is the first return.

### `riskvalidation.ccr.cva.b_from_two_points`

```python
def b_from_two_points(w1: float, hazard1: float, w2: float, hazard2: float) -> float: ...
```

- Units: `w` in USD million of portfolio value, hazards per year; the result per USD million.
- Invariants: `b = (ln h2 - ln h1) / (w2 - w1)` for a flat hazard term structure (Hull-White 2012 page 16); `h1 = h2` gives 0.
- Golden: `w = 3` and `20` USD million, hazards `0.05` and `0.10` give `b = 0.040773` (printed 0.0408 in the paper, tolerance 5e-5).

### `riskvalidation.ccr.cva.wwr_calibrate_a`

```python
def wwr_calibrate_a(w: np.ndarray, survival_target: np.ndarray, dt: np.ndarray, b: float, sigma_noise: float = 0.0, eps: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]: ...
```

- Units: `w` (P, K) the simulated portfolio value in the unit `b` is stated in; `survival_target` (K,) the spread-implied survival `exp(-s_k t_k / (1 - R))`; `dt` (K,) years; the result `(a, h)` with `a` (K,) and the hazards `h` (P, K) per year.
- Invariants: hazard `h_ij = exp(a_i + b w_ij + sigma eps_ij)`; sequential calibration (Hull-White Appendix, page 22): for each `k` the average over paths of `exp(-sum_{i <= k} h_ij dt_i)` equals `survival_target[k]` (the largest error is reported in `a_calibration_max_error` of the document, at most `1e-10`); `k = 1` by a root search from `w_1j`, then `k = 2` from `w_2j` and the `h_1j`, and so on; with `b = 0` every path has the same hazard.
- Golden: the Appendix three-path example, copied inputs: `sigma = 0`, `m = 3`, spread 1 percent at every maturity, recovery 0, `dt = 0.5`, `b = 0.01`, `w` at step 1 `[100, 200, 300]`, at step 2 `[100, 300, 400]`: `a_1 = -6.9128`, `h_1 = [0.00270, 0.00735, 0.01998]`, `a_2 = -7.8509`, `h_2 = [0.00106, 0.00782, 0.02126]` (the paper's printed digits). The engine is held to the values recomputed on the printed equations: `a_1 = -6.91283`, `a_2 = -7.85077`, `h_1 = [0.002705, 0.007352, 0.019984]`, `h_2 = [0.001059, 0.007822, 0.021263]` at a tolerance of `5e-6` for `a` and `5e-7` for `h`; against the paper's printed digits the tolerance is `2e-4` for `a` (the printed `a_2` is 1.3e-4 from the recomputed one) and one unit of the last printed digit for `h`.

Equations (technical report, `12-ccr.tex`, subsubsection "CVA, DVA and wrong-way risk"; the hazard and calibration lines of the numbered equation of the
wrong-way risk model). Wrong-way risk is the dependence of the default intensity on the exposure; the hazard rate is an exponential function of the
portfolio value $`w`$, and the deterministic part $`a(t)`$ is calibrated step by step so that the average survival over the paths equals the survival implied
by the spread:

```math
h(t)=\exp\big[a(t)+b\,w(t)\big],\qquad \frac{1}{m}\sum_{j=1}^{m}\exp\Big(-\sum_{i=1}^{k}h_{ij}\Delta t_i\Big)=\exp\Big(-\frac{s_kt_k}{LGD}\Big)\ \ (k=1,2,\dots)
```

where $`b`$ in units of 1/USD million measures the wrong-way ($`b\gt 0`$) or right-way ($`b\lt 0`$) dependence, $`h_{ij}`$ is the hazard on path $`j`$ at step $`i`$, $`m`$ the
number of paths and $`s_k`$ the spread to maturity $`t_k`$. This keeps the unconditional default probability of the counterparty unchanged and moves only its
dependence on the value. Mapping: $`w_{ij}`$ is `w[j - 1, i - 1]` (paths by grid points), $`m`$ is `w.shape[0]`, $`\Delta t_i`$ is `dt[i - 1]`, $`b`$ is `b`, $`a_k`$ is the entry
`k - 1` of the first return `a`, $`h_{ij}`$ is the second return `h`, with $`i`$, $`j`$, $`k`$ counted from 1 as in the report, and the right side $`\exp(-s_kt_k/LGD)`$ is `survival_target[k - 1]` (the page writes it
`exp(-s_k t_k / (1 - R))`, with $`LGD=1-R`$). The report adds that the noise term of the original paper's model makes little difference unless it is large
relative to $`w`$ and that its working model is the form above; the function carries the noise as the optional `sigma_noise` and `eps`, which at their default
(`sigma_noise = 0.0`) give the equation exactly. With $`b=0`$ the hazard does not depend on the path.

### `riskvalidation.ccr.cva.wwr_cva`

```python
def wwr_cva(w: np.ndarray, exposure_discounted: np.ndarray, survival_target: np.ndarray, dt: np.ndarray, lgd: float, b: float) -> tuple[float, float]: ...
```

- Units: `exposure_discounted` (P, K) the discounted positive exposure per path and grid point (money); the result `(cva, mc_se)`.
- Invariants: the Hull-White model (B1): `CVA = LGD sum_i mean_j [PD_ij E_ij]` with `PD_ij` the path-wise default probability in the bucket from the calibrated hazards; with `b = 0` it equals the independent `cva` on the same paths exactly (bit for bit: the same arithmetic is used); non-decreasing in `b` for a positively correlated exposure (wrong-way risk raises CVA); the sweep over the named grid of `b` is the document's `wrong_way_risk.sweep`; ORE's wrong-way example is a different model (a correlated credit LGM), so no ORE golden applies.
- Golden: `b = 0` equals the independent CVA exactly (invariant); the Hull-White 2012 Tables 1 and 2 (CVA at `b = 0` of 0.048, 0.036, 0.011, 0.002 and the percentage impacts at `b = 0.03`) are an FX forward and are not reproduced here (UNVERIFIED as a swap check).

Equation (technical report, `12-ccr.tex`, subsubsection "CVA, DVA and wrong-way risk"; the CVA line of the numbered equation of the wrong-way risk
model). With the calibrated hazards the CVA with dependence is

```math
\mathrm{CVA}=LGD\sum_i\frac{1}{m}\sum_j\mathrm{PD}_{ij}E_{ij}
```

where $`\mathrm{PD}_{ij}`$ is the path-wise default probability of the bucket and $`E_{ij}`$ the discounted positive exposure. Mapping: $`LGD`$ is `lgd`, $`m`$ is
`w.shape[0]`, $`E_{ij}`$ is `exposure_discounted[j, i]`, $`\mathrm{PD}_{ij}`$ is the bucket default probability computed from the hazards of
`wwr_calibrate_a` with `w`, `survival_target`, `dt` and `b`, and $`\mathrm{CVA}`$ is the first return, its Monte Carlo error `mc_se` the second. The page's
`LGD sum_i mean_j [PD_ij E_ij]` is this equation, and with $`b=0`$ it equals the independent `cva` on the same paths.

## Module `riskvalidation/validation/ccr.py`

Each function returns a `TestResult` whose `test_id` is prefixed `ccr.` and whose rows validate against `common/test-result`.

### `riskvalidation.validation.ccr.ee_analytic_vs_simulated`

```python
def ee_analytic_vs_simulated(ee_analytic: np.ndarray, ee_simulated: np.ndarray, mc_se: np.ndarray, k_se: float = 3.0) -> TestResult: ...
```

- Units: money (K,) each.
- Test id: `test_id = "ccr.ee_analytic_vs_simulated"`. `statistic` is the largest `|analytic - simulated| / mc_se`; `metric` the largest absolute difference.
- Light: green when every grid point is within `k_se` standard errors, red otherwise; `extras["thresholds"] = {"k_se": ...}`.
- Golden: identical arrays give green with `statistic` 0; a difference of `4 mc_se` at one point gives red.

### `riskvalidation.validation.ccr.martingale_discounted_bonds`

```python
def martingale_discounted_bonds(discounted_bond_means: np.ndarray, p0: np.ndarray, mc_se: np.ndarray, k_se: float = 3.0) -> TestResult: ...
```

- Units: unitless (K,).
- Test id: `test_id = "ccr.martingale_discounted_bonds"`. `statistic` is the largest `|mean - P(0, T)| / mc_se`.
- Light: green within `k_se`, red otherwise.
- Golden: means equal to `p0` give green; the theta fit that reprices `P(0, T)` to `1e-12` is the exact version (a unit test of `bond_price`).

### `riskvalidation.validation.ccr.eepe_recomputed`

```python
def eepe_recomputed(grid: np.ndarray, ee: np.ndarray, eepe_reported: float, rel_tol: float = 1e-9) -> TestResult: ...
```

- Units: money.
- Test id: `test_id = "ccr.eepe_recomputed"`. `statistic` is the absolute residual; `metric` the relative residual.
- Light: green when the relative residual is at most `rel_tol`, red otherwise.
- Golden: grid `[0.25, 0.5, 1.0]`, EE `[1, 3, 2]` and a reported 2.5 gives green; a reported 2.0 gives red (2.0 is the plain EPE, not the effective one).

### `riskvalidation.validation.ccr.cva_recomputed`

```python
def cva_recomputed(epe_discounted: np.ndarray, pd: np.ndarray, lgd: float, cva_reported: float, rel_tol: float = 1e-9) -> TestResult: ...
```

- Units: money.
- Test id: `test_id = "ccr.cva_recomputed"`. `statistic` the absolute residual; `metric` the relative one.
- Light: green when the relative residual is at most `rel_tol`.
- Golden: the `cva` golden (1.8) reported as 1.8 gives green; 1.9 gives red.

### `riskvalidation.validation.ccr.path_convergence`

```python
def path_convergence(ee_by_path_count: dict[int, np.ndarray], cva_by_path_count: dict[int, float], *, ee_se_by_path_count: dict[int, np.ndarray], cva_se_by_path_count: dict[int, float], k_se: float = 3.0) -> TestResult: ...
```

- Units: money; the keys are increasing path counts.
- Test id: `test_id = "ccr.path_convergence"`. `statistic` is the largest relative change of the EE profile between the two largest path counts; `metric` the relative change of CVA.
- Light: green when the change is within `k_se` times the standard error the caller passes for the smaller count, amber within `2 k_se`, red beyond (2.0.0, U9 decision H10: the unit coefficient of variation of 1.0.0 lit on noise, the EE of an at-the-money swap having a coefficient of variation above 1); `extras["thresholds"] = {"k_se": ..., "smaller_count": ..., "larger_count": ...}`.
- Golden: identical profiles at every count give green with `statistic` 0; fewer than two path counts gives `not_evaluated` with its reason.

### `riskvalidation.validation.ccr.reconcile_ee_profile`

```python
def reconcile_ee_profile(ee: np.ndarray, mc_se: np.ndarray, reference_ee: np.ndarray, reference_se: np.ndarray, k_se: float = 2.0) -> TestResult: ...
```

- Units: money (K,) each; the reference profile (ORE's, passed in as arrays) and its Monte Carlo error.
- Test id: `test_id = "ccr.reconcile_ee_profile"`. `statistic` is the largest `|ee - reference| / sqrt(mc_se^2 + reference_se^2)`; `extras["agreement"]` lists the per-point difference and combined error (the document's `ore_reconciliation.agreement`).
- Light: green when every point is within `k_se` combined standard errors, red otherwise.
- Golden: identical profiles give green; a point at `3` combined standard errors gives red under the default `k_se = 2`.

Equation (technical report, `17-proposed.tex`, subsection "Reconciliation against reference engines and printed answers"). The engine and the reference
agree at the report date $`t`$ when

```math
\big|\mathrm{EE}_{\mathrm{eng}}(t)-\mathrm{EE}_{\mathrm{ORE}}(t)\big|\le 2\sqrt{\widehat{\mathrm{se}}_{\mathrm{eng}}(t)^{2}+\widehat{\mathrm{se}}_{\mathrm{ORE}}(t)^{2}}
```

with $`\widehat{\mathrm{se}}`$ the standard error of the equation under `expected_exposure`; the factor 2 is a convention (for independent Gaussian errors a two-sided
5 percent rule at one date). Mapping: $`\mathrm{EE}_{\mathrm{eng}}(t)`$ is `ee`, $`\widehat{\mathrm{se}}_{\mathrm{eng}}(t)`$ is `mc_se`, $`\mathrm{EE}_{\mathrm{ORE}}(t)`$ is
`reference_ee`, $`\widehat{\mathrm{se}}_{\mathrm{ORE}}(t)`$ is `reference_se`, and the factor 2 is the default of `k_se`. The statistic of the function,
`max |ee - reference| / sqrt(mc_se^2 + reference_se^2)`, is the largest value over the grid of the left side divided by the root, and the light is green when it is
at most `k_se`; the same criterion applies to the effective expected positive exposure and to the CVA computed from the profile.

### `riskvalidation.validation.ccr.pfe_exceedance_backtest`

```python
def pfe_exceedance_backtest(realised: np.ndarray, pfe_forecast: np.ndarray, quantile: float) -> TestResult: ...
```

- Units: `realised` (N,) the realised mark-to-market of the revalued book, `pfe_forecast` (N,) the forecast PFE at `quantile`, money.
- Test id: `test_id = "ccr.pfe_exceedance_backtest"`. `n_events` the number of exceedances; `statistic` the Kupiec likelihood ratio; `p_value` its chi-square(1) value. A secondary row (BCBS 185 paragraph 27: exception counts assume independence, and the data may overlap).
- Light: green when `p_value` is at least 0.05, amber below 0.05, red below 0.01; `extras["thresholds"]`.
- Golden: `N = 100`, `quantile = 0.95` and 5 exceedances give `statistic` 0 and green; 0 exceedances give a likelihood ratio of `-2 N ln(quantile)` = 10.2587 (recomputed) and red.

Equation (technical report, `12-ccr.tex`, subsection "Exposure and CVA by one-factor Hull-White simulation, with collateral, initial margin and wrong-way risk", subsubsection "The exposure backtest"). The count of exceedances of the PFE forecast by the realised value is
tested by the Kupiec likelihood ratio of unconditional coverage, for $`N`$ dates, $`x`$ exceedances and expected rate $`p=1-q`$:

```math
LR=-2\ln\!\big[(1-p)^{N-x}p^{x}\big]+2\ln\!\Big[\big(1-\tfrac{x}{N}\big)^{N-x}\big(\tfrac{x}{N}\big)^{x}\Big],\qquad p\text{-value}=\Pr[\chi^2_1\gt LR]
```

Mapping: $`N`$ is `len(realised)`, $`x`$ is `n_events` (the number of dates on which `realised` exceeds `pfe_forecast`), $`q`$ is `quantile` so that $`p=1-q`$, $`LR`$
is `statistic` and the $`p`$-value is `p_value`. The report states the lights as green at $`p\ge0.05`$, amber below 0.05 and red below 0.01, the page's
`Light` line. The page's golden is this equation: at $`x=Np`$ the second term cancels the first and $`LR=0`$; at $`x=0`$ it is $`-2N\ln(1-p)=-2N\ln(q)`$.

### `riskvalidation.validation.ccr.pit_exposure_backtest`

```python
def pit_exposure_backtest(realised: np.ndarray, simulated: np.ndarray, critical_simulated: dict[str, float] | None = None, effective_sample_size: float | None = None) -> TestResult: ...
```

- Units: `realised` (N,) the realised values at the horizon, one per backtest date; `simulated` (N, P) the simulated sample at the same horizon.
- Test id: `test_id = "ccr.pit_exposure_backtest"`. `statistic` is the Anderson-Darling `W^2`; `extras` carry the PITs, the iid critical values and the simulated ones.
- Light: when `critical_simulated` is `None` the function returns the `not_evaluated` light with the reason "no simulated critical values" in `notes` and `statistic`, `p_value` and `metric` all null (the iid table values are reported beside a simulated rule, never in its place, and no placeholder number stands in); otherwise: PIT of each realised value by `(i + 1) / (N_sim + 2)` with `1 / (N_sim + 2)` and `(N_sim + 1) / (N_sim + 2)` the tails (R5, Formenti et al. arXiv 1505.04593); `W^2 = -n - sum (2k - 1) / n [ln F(x_k) + ln(1 - F(x_{n+1-k}))]`; green below the simulated 5 percent critical value, amber between the 5 and 1 percent values, red above the 1 percent value; the critical values come from simulating the whole backtest under the model itself with the same dates and overlapping horizons (B5), the iid table values `1.248, 1.610, 1.933, 2.492, 3.880, 4.500, 6.000` (upper-tail probabilities 0.25, 0.15, 0.10, 0.05, 0.01, 0.005, 0.001) reported beside them; the effective sample size is stated.
- Golden: PITs `(i + 1) / (n + 2)`-uniform give a small `W^2`; the iid table values above; the PITs of a realised path drawn from the model itself have the size of the nominal level, and a halved sigma has power (U9-E2 tests); with PITs `[0.25, 0.5, 0.75]`, `W^2 = 0.269431` (recomputed from the formula, tolerance 5e-7).

Equation (technical report, `12-ccr.tex`, subsection "Exposure and CVA by one-factor Hull-White simulation, with collateral, initial margin and wrong-way risk", subsubsection "The exposure backtest"). For $`P`$ simulated values $`\hat r^{(1)}\lt \dots\lt \hat r^{(P)}`$ and a realised
value $`r`$, the probability integral transform and the Anderson-Darling distance of the $`n`$ transforms $`F(x_1),\dots,F(x_n)`$ ordered increasingly are

```math
F(r)=\begin{cases}\frac{1}{P+2},&r\lt \hat r^{(1)}\\[2pt]\frac{i+1}{P+2},&\hat r^{(i)}\lt r\lt \hat r^{(i+1)}\\[2pt]\frac{P+1}{P+2},&r\gt \hat r^{(P)}\end{cases}\qquad
W^2=-n-\sum_{k=1}^{n}\frac{2k-1}{n}\Big[\ln F(x_k)+\ln\big(1-F(x_{n+1-k})\big)\Big]
```

If the model matches the realised values the transforms are uniform. Mapping: $`P`$ is the number of columns of `simulated` (the page's `N_sim`), $`\hat r^{(i)}`$
is the `i`-th smallest simulated value of a row of `simulated`, $`r`$ is the entry of `realised`, $`n`$ is `len(realised)`, $`F(x_k)`$ is the sorted PIT of the page,
and $`W^2`$ is `statistic`; the critical values compared with it come from `critical_simulated` (the simulated 5 and 1 percent values), and without them the
function returns `not_evaluated`, as the `Light` line says. The page's `(i + 1) / (N_sim + 2)` with tails `1 / (N_sim + 2)` and `(N_sim + 1) / (N_sim + 2)`
is the first expression, and its `W^2` the second.

### `riskvalidation.validation.ccr.anderson_darling_w2`

```python
def anderson_darling_w2(pits: np.ndarray) -> float: ...
```

- Units: `pits` (N,) probability integral transforms strictly inside (0, 1); the result a dimensionless statistic.
- Invariants: `W^2 = -n - sum_{k=1}^n (2k - 1) / n [ln F(x_k) + ln(1 - F(x_{n+1-k}))]` of the ordered PITs `x_k` (Anderson and Darling; Formenti et al., arXiv 1505.04593, equation 2) with `F(x) = x` the uniform CDF; the value does not depend on the order of the input; nonnegative. `ValueError("pits must lie strictly inside (0, 1)")` for a value at or outside 0 or 1. Source: `validation/ccr.py :: anderson_darling_w2`.
- Golden (recomputed by calling the engine): `[0.1, 0.5, 0.9]` gives `0.2725528`; `[0.25, 0.5, 0.75]` gives `0.2694308`; the 100 PITs `k / 101`, `k = 1..100`, give `0.0292126`; `[0.0, 0.5]` raises `ValueError`.

Equation (technical report, `12-ccr.tex`, subsection "Exposure and CVA by one-factor Hull-White simulation, with collateral, initial margin and wrong-way risk", subsubsection "The exposure backtest"; the second expression of the numbered equation of the probability integral transform and the Anderson-Darling distance, which this page shows in the part each function implements). The Anderson-Darling distance of the $`n`$ transforms $`F(x_1),\dots,F(x_n)`$ ordered increasingly is

```math
W^2=-n-\sum_{k=1}^{n}\frac{2k-1}{n}\Big[\ln F(x_k)+\ln\big(1-F(x_{n+1-k})\big)\Big]
```

If the model matches the realised values the transforms are uniform. Mapping: the entries of `pits` are the transforms $`F(x_k)`$ themselves (the Invariants line writes the ordered values as $`x_k`$ with $`F(x)=x`$), so $`F(x_k)`$ is the $`k`$-th smallest entry of `pits`, $`n`$ is `len(pits)` and $`W^2`$ is the return; a transform at 0 or 1 makes a logarithm undefined, which is the refusal "pits must lie strictly inside (0, 1)". The sum does not depend on the order of the input because the function sorts it. The golden for `[0.25, 0.5, 0.75]` is the equation at the stated inputs ($`n=3`$).

### `riskvalidation.validation.ccr.pit_from_simulated`

```python
def pit_from_simulated(realised: np.ndarray, simulated: np.ndarray) -> np.ndarray: ...
```

- Units: `realised` (N,) money and `simulated` (N, P) the simulated sample of each realised value (one row per value); the result (N,) in (0, 1).
- Invariants: `PIT = (i + 1) / (P + 2)` with `i` the number of simulated values strictly below the realised one, so `1 / (P + 2)` below the whole sample and `(P + 1) / (P + 2)` above it: never 0 or 1, so `anderson_darling_w2` accepts it (Formenti et al., arXiv 1505.04593; the page's addendum R5). `ValueError("simulated must have one row per realised value (N), got M")` for a row count that differs. Source: `validation/ccr.py :: pit_from_simulated`.
- Golden (recomputed by calling the engine): four identical simulated rows `[1, 2, 3, 4]` (`P = 4`) and `realised = [0.5, 2.5, 4.5, 2.0]` give `[1/6, 1/2, 5/6, 1/3]`, that is `[0.1666667, 0.5, 0.8333333, 0.3333333]` (strictly-below counts `0, 2, 4, 1`); two realised values against four rows raise `ValueError`.

Equation (technical report, `12-ccr.tex`, subsection "Exposure and CVA by one-factor Hull-White simulation, with collateral, initial margin and wrong-way risk", subsubsection "The exposure backtest"; the first expression of the numbered equation of the probability integral transform and the Anderson-Darling distance). For $`P`$ simulated values $`\hat r^{(1)}\lt \dots\lt \hat r^{(P)}`$ and a realised value $`r`$, the probability integral transform is

```math
F(r)=\begin{cases}\frac{1}{P+2},&r\lt \hat r^{(1)}\\[2pt]\frac{i+1}{P+2},&\hat r^{(i)}\lt r\lt \hat r^{(i+1)}\\[2pt]\frac{P+1}{P+2},&r\gt \hat r^{(P)}\end{cases}
```

Mapping: $`P`$ is the number of columns of `simulated`, $`\hat r^{(i)}`$ is the $`i`$-th smallest entry of a row of `simulated`, $`r`$ is the entry of `realised` for that row and $`F(r)`$ is the entry of the result; the engine counts the simulated values strictly below $`r`$ and writes the three cases as one, $`(i+1)/(P+2)`$ with $`i`$ that count, which is `PIT` of the Invariants line. The report states the three cases for $`r`$ strictly between order statistics; the fourth value of the golden, a realised value equal to the second simulated value, is the engine's strict count and is not one of the report's cases. The other three goldens, $`1/6`$, $`1/2`$ and $`5/6`$, are the cases below the sample, between two values and above the sample at the stated inputs ($`P=4`$).

### `riskvalidation.validation.ccr.CriticalValues`

```python
@dataclass(frozen=True)
class CriticalValues:
    p05: float; p01: float; effective_sample_size: float; n_backtests: int; w2_samples: np.ndarray
```

- Units: `p05` and `p01` the 95th and 99th percentiles of `W^2` under the model, unitless; `effective_sample_size` a number of independent observations; `w2_samples` (n_backtests,) the simulated statistics.
- Invariants: frozen; `p01 >= p05 > 0`; `effective_sample_size` in `[1, n]`.

### `riskvalidation.validation.ccr.simulate_pit_critical_values`

```python
def simulate_pit_critical_values(pit_sampler: Callable[[np.random.Generator], np.ndarray], n_backtests: int, seed: int, max_lag: int | None = None) -> CriticalValues: ...
```

- Units: `pit_sampler(rng)` returns the PITs (n,) of ONE whole backtest simulated under the model itself, at the same dates and with the same overlapping horizons as the real backtest (the caller draws the realised path from the model and applies the `(i + 1) / (N_sim + 2)` rule); `n_backtests` the number of simulated backtests (the named parameter `backtest_simulated_critical_count`); `seed` for `numpy.random.default_rng(seed)`.
- Invariants: B5, addendum R5: the critical values come from simulating the whole backtest under the model, so the bake does not hand-roll statistics; `p05` and `p01` are the 0.95 and 0.99 empirical quantiles of `W^2` over the `n_backtests` statistics (inverse empirical distribution); the effective sample size is `effective_sample_size` of the first simulated PIT series; the same `seed` gives the same result; `n_backtests < 100` raises `ValueError` (a percentile of fewer is not stated); a sampler returning PITs outside (0, 1) raises `ValueError`.
- Golden: a sampler returning `n` independent uniforms gives `p05` near 2.492 and `p01` near 3.880 (the iid values of R5, Formenti et al. Table 1) within the Monte Carlo error of the count (a unit test with 4,000 backtests accepts a band of 0.15 and 0.35).

### `riskvalidation.validation.ccr.effective_sample_size`

```python
def effective_sample_size(pits: np.ndarray, max_lag: int | None = None) -> float: ...
```

- Units: `pits` (n,) PITs in (0, 1) in date order; the result a number of observations in `[1, n]`.
- Invariants: with `z_i = Phi^{-1}(PIT_i)` and `rho_k` the sample autocorrelation of `z`, `ESS = n / (1 + 2 sum_{k=1}^{L} (1 - k / (L + 1)) rho_k)` (Bartlett weights, `L = max_lag`, default the integer part of `n ** (1/3)`), clipped to `[1, n]`; non-overlapping (uncorrelated) PITs give about `n`; fully overlapping horizons give less; the value is stated in the document (`effective_sample_size` of each horizon). A convention of this contract (UNVERIFIED as a backtesting standard).
- Golden: `z = [1, 0, -1, 0]` has `rho_1 = 0` and with `max_lag = 1` gives `ESS = 4` (arithmetic).

Equation (technical report, `12-ccr.tex`, subsection "Exposure and CVA by one-factor Hull-White simulation, with collateral, initial margin and wrong-way risk", subsubsection "The exposure backtest"). The effective sample size of the transforms is computed from
$`z_i=\Phi^{-1}(\mathrm{PIT}_i)`$ and its autocorrelations $`\rho_k`$ with Bartlett weights, a convention of the contract and not a backtesting standard:

```math
\mathrm{ESS}=\frac{n}{1+2\sum_{k=1}^{L}\big(1-\frac{k}{L+1}\big)\rho_k},\qquad L=\lfloor n^{1/3}\rfloor,\qquad 1\le\mathrm{ESS}\le n
```

Mapping: $`n`$ is `len(pits)`, $`\mathrm{PIT}_i`$ is `pits[i]`, $`L`$ is `max_lag` (the default is the integer part of `n ** (1/3)`), $`\rho_k`$ is the sample
autocorrelation of $`z`$ at lag $`k`$, and $`\mathrm{ESS}`$ is the return, clipped to $`[1,n]`$. The `effective_sample_size` of `CriticalValues` is this quantity of
the first simulated PIT series.

## UNVERIFIED and open items

- The HW1F journal derivations (Hull and White 1990 and 1994, Jamshidian 1989) are not read as papers; the closed forms are transcribed from QuantLib 1.44 and the C12 bake reconciles the engine against it (sizing B4).
- The Andersen, Pykhtin and Sokol (2017) MPoR timelines are not modelled; the document states the limit (sizing B3).
- The Anderson-Darling critical values for the overlapping-horizon backtest come from simulating the backtest under the model; the Ruiz (2014) and Anfuso et al. (2014) procedures were not read (addendum R5).
- The default of ORE's `horizonCalendarDays` is not read (addendum R2); the contract takes the horizon and the MPoR in calendar days as named parameters of the document (14 and 14 for the 10-business-day variant, decision R1).
- The effective sample size of `effective_sample_size` (the Bartlett-kernel autocorrelation correction of the probit PITs) is the contract's convention, not a transcribed backtesting standard (BCBS 185 paragraph 25 requires only that the size be stated).
- ORE's wrong-way example is a different model (correlated credit LGM): the wrong-way variant has no ORE reconciliation and no ORE golden.
- No open CDS spread series is known (R5 of the sizing); the base credit curve is the HQM minus Treasury proxy of addendum R10, a floor for lower ratings.

## Functions without a numbered equation in the report, and open points of the transcription

The report states these formulas in prose or not at all, so the page adds no display equation for them; their formulas stay in the code spans of their
sections, unchanged: `bank_account` (the closed-form integral of the fitting function is written inline in the report), `simulate_short_rate`
(its law is the first equation under `phi`), `Swap`, `cash_flow_times`, `par_fixed_rate` (the par rate is inline), `swap_values_on_grid`, `epe`,
`net_values` and `netting_benefit` (the netting inequality is the second expression of the equation under `pfe`), `rung1_ead` (a wrapper of
`netting_set_ead`, whose equation is on the page of the regulatory contract), `mpor_floor` and `mpor_with_remargining` (rules of CRE53.24 to CRE53.26
stated in words), `variation_margin_exposure`, `apply_initial_margin` (the report writes
`E = max(E_VM - DIM, 0)` inline), `b_from_two_points`, and the validation functions `ee_analytic_vs_simulated`, `martingale_discounted_bonds`,
`eepe_recomputed`, `cva_recomputed`, `path_convergence`, `CriticalValues` and `simulate_pit_critical_values` (the thresholds are described in words).

One open point of the transcription, with the contract unchanged: the report writes $`E_t^2[X]`$ in the dynamic initial margin without saying how it is
estimated, and the contract fixes it as the sample mean.
