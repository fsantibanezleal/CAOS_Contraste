# Engine harness API contract: `engine-harness-api` 1.0.0

Owner: E1-c3 (release 1.03.000, backlog BL-154: the engine packages built before the contract-first rule had no page). Implemented in `riskvalidation.core` (the result record, the policy
and the registry), `riskvalidation.generators` (the known-truth generators and the named size and power studies), `riskvalidation.harness` (rates, exact rejection probabilities, estimator
performance and the simulation) and `riskvalidation.validation.sequential` (the e-process monitors and the e-backtests) of the engine repository CAOS_RiskValidation, release 1.5.1 (the
release the product pins); called by the cases C22 (the validator, its studies and its sequential monitors), C04, C02, C03, C05, C11 and C12. The tests of this side are in
`tests/contracts_w1/test_w1_harness_contract.py`: every name below has a section; every signature is the engine's (the signature guard `tests/contracts/test_engine_pages_signatures.py`); every
golden recomputes through the pinned engine from the inputs the test writes, and the closed forms are recomputed again by scipy; every refusal an Invariants line states is raised with the text
the code raises. Changing a signature, a unit or a golden value is a breaking change (a new major version of this contract). The page holds 47 sections: the names the pipeline uses from
these four packages, and the records whose fields the pipeline reads from a function's result (`TestSpec`, `Study`, `Rule`, `Simulation`, `EProcessResult`, `GradeEProcessResult` and
`EBacktestResult`). The other public names of the modules are listed, with the reason they have no section, in the last section of this page.

Sources: the engine's own code and docstrings at the pinned release (a module and a symbol are cited, never a line); the tests of the engine at that release for the published reference of each
function; BCBS (2005), Studies on the validation of internal rating systems, Working Paper 14 (revised), simulation study (pages 58 to 67); ECB (2019), Instructions for reporting the validation
results of internal models: IRB Pillar I models for credit risk (sections 2.5.5.2 and 2.5.5.3); Morris, White and Crowther (2019), doi:10.1002/sim.8086; Brown, Cai and DasGupta (2001),
doi:10.1214/ss/1009213286; Wilson (1927); Hanley and McNeil (1982), doi:10.1148/radiology.143.1.7063747; Demler, Pencina and D'Agostino (2012), doi:10.1002/sim.5328; Yurdakul and Naranjo (2020),
doi:10.21314/JRMV.2020.227; dos Reis, Pfeuffer and Smith (2020), arXiv 1809.09889; Ville (1939); Ramdas, Grunwald, Vovk and Shafer (2023), Statistical Science 38(4):576-601, arXiv 2210.01948;
Wang, Wang and Ziegel (2022), E-backtesting, arXiv 2209.00991; Kupiec (1995) and Christoffersen (1998) for the fixed-window tests the monitors are compared with; Jeffreys (1946),
doi:10.1098/rspa.1946.0056.

Where the mathematics is derived. The display equations of this page are transcribed, with the report's own symbols, from the technical report of this repository
(`manuscripts/contraste-technical-report/sections/`): the rejection rate with its Monte Carlo error and Wilson interval, the one-sided size bound, the agreement with a published rate, the
exact rejection probability of a count test and the generator of the working-paper study from `16-validation-tests.tex`, the subsection "Rerun of the published size and power studies of the
validation tests"; the same measurement stated for the whole catalogue from `17-proposed.tex`, the subsection "Measured size and power of the validation tests on planted defects"; the
e-process monitors from `17-proposed.tex`, the subsection "E-process sequential monitors for calibration and back-tests"; the e-backtests from `11-market.tex`, the subsubsection "The published
e-backtests of value at risk and expected shortfall". Each equation stands in the section of the function that implements it, introduced by what it computes and followed by the mapping from its
symbols to the parameters and returns of that function. Where the report states no equation for a function, the section states the formula the code implements, read in the module, and says the
report has none. The equations add to the contract and change none of its lines.

The engine computes; it states no compliance claim. Every golden value is computed by calling the function on the inputs its line states and shown to the decimals its tolerance allows; where a
published worked example exists it is the golden and its source is named; a value this page could not verify by a call or by reading the code is marked `[untested]` (none is).

## Conventions (all functions)

- Arrays and sequences are `float64` (counts `int64`, flags `0` and `1`); a function takes a list or a `numpy.ndarray` and returns a new array, record or dictionary, never mutating its input.
  `K` grades (best first), `T` years or days, `n` obligors or repetitions.
- Rates, probabilities, correlations and confidence levels are decimals (a PD of 1% is `0.01`, a level of 95% is `0.95`). A PD given to a generator is open, `0 < pd < 1`.
- A generator is a frozen configuration: `config()` gives its name, the package version and every parameter, `draw(rng)` one dataset from a `numpy.random.Generator` keyed by the names of the test
  arguments it feeds, `truth()` the exact truth and `verify()` a large draw on the generator's own stream checked against the truth. The same seed gives the same draw, and another seed another one.
  The page says which package re-exports each name: `riskvalidation.generators`, `riskvalidation.harness` and `riskvalidation.validation.sequential` re-export the names of their modules; the page
  documents each once, under its defining module, and a name imported through the package is the same object.
- A registered test or monitor returns one `TestResult` (or, for a monitor, an `EProcessResult` whose `to_test_result()` gives one), serialised by `TestResult.to_dict()` into a row that validates
  against `common/test-result` (`docs/contracts/schemas/common/test-result.schema.json`): `test_id`, `model_id`, `segment`, `statistic`, `p_value`, `metric`, `h0`, `alternative`, `policy_version`,
  `alpha_amber`, `alpha_red`, `light`, `n`, `n_events`, `inputs_hash`, `reference`, `notes`, `extras`. A non-finite number becomes `null` in the row.
- The packaged policy is `riskvalidation-default 2026.10.1` (`riskvalidation.core.policy.default_policy()`): a p-value test is red when p < 0.01, amber when p < 0.05, green otherwise, and a small
  p-value is the bad direction. The sequential monitors hold no row in that policy: their light is their own (red when the monitor rejected, green otherwise, `not_evaluated` for an empty series).
- Tolerance: every golden states its own decimals; a golden shown to six decimals holds to `5e-7`.
- Optional extras: the functions of this page need `numpy` and `scipy` only, except `riskvalidation.generators.size_studies`, which imports the fairness and machine-learning pipelines of the
  engine (`riskvalidation.fairness`, `riskvalidation.ml`) and so needs the dependencies those packages need; the page that governs them states them. No function reads a data file under the data root.
- A frozen record refuses an assignment with `FrozenInstanceError` (`dataclasses.FrozenInstanceError`, an `AttributeError`); the records that are not frozen are named in their sections.

## How the documents use the engine

| Case or stage (consumer) | Names of this page it calls |
|---|---|
| C22 validator (`c22_validator.py`) | the generators `BinormalScores`, `DefaultCounts`, `GradeFrequencies`, `LogisticPortfolio`, `Migrations`, `NestedLda`, `TwoSample`, `RatingPaths` with `feed_cell`, `feed_grades`, `feed_series`; `jsonable`, `GH_NODES`, `GH_WEIGHTS`; `break_monotonicity`, `concentrate`, `decaying_matrix`; `Rate`, `agrees`, `agrees_with_published`, `estimator_performance`, `metric_above`, `rejection_probability`, `simulate`, `size_bound`, `traffic_lights_rejection_probability`, `within_size`, `wp14_true_confidence` |
| C22 studies (`c22_studies.py`) | `registry.catalogue`, `simulate_study`, `jsonable`, `Rate`, `size_bound` |
| C22 sequential monitors (`c22_sequential.py`) | `VarHits`, `var_hit_eprocess`, `var_hit_clustering_eprocess`, `eprocess_battery`, `pd_grade_eprocess`, `detection_time` |
| C03 (`c03/evaluate.py`, `c03/sequential.py`) | `default_policy`, `registry.spec`, `pd_grade_eprocess`, `detection_time` |
| C04 agency and family studies (`c04_families.py`, `c04_bounds.py`, `c04_transitions.py`) | `RatingPaths`, `Rate`, `estimator_performance`, `simulate`, `size_bound`, `jsonable` |
| C05 low-default calibration (`c05_ldp_calibration.py`) | `DefaultCounts` |
| C02 battery (`c02/battery.py`) | `wilson_interval` |
| C11 e-backtests (`c11/ebacktests.py`) | `e_backtest_var`, `e_backtest_es` |
| C12 variants (`c12/variant.py`) | `TestResult`, `Light` |

## Module `riskvalidation/core/policy.py`

The versioned policy: the thresholds that turn a statistic into a light. A threshold is an institution's policy choice, not a regulation. The module is shown by the package `riskvalidation.core`,
which does not re-export these names; the pipeline imports them from `riskvalidation.core.policy`.

### `riskvalidation.core.policy.default_policy`

```python
def default_policy() -> Policy: ...
```

The packaged default policy, loaded once from the engine's `policies/default.json` and cached (the same object on every call). Its `label` is `riskvalidation-default 2026.10.1`; `thresholds` maps
a registered test id to a `Threshold` of kind `p_value`, `upper_bad` or `lower_bad` with an `amber` and a `red` cut point; `classify(test_id, p_value=..., metric=...)` returns the light and the
threshold. For a `p_value` threshold the light is red when `p < red`, amber when `red <= p < amber`, green otherwise; a test with no row has the light `not_evaluated`.

```math
\text{light}(p)=\begin{cases}\text{red}&p\lt \alpha_{\mathrm{red}}\\ \text{amber}&\alpha_{\mathrm{red}}\le p\lt \alpha_{\mathrm{amber}}\\ \text{green}&p\ge \alpha_{\mathrm{amber}}\end{cases}
```

The report states the 5 and 1 percent levels of this rule in the test catalogue of `16-validation-tests.tex` (the section "The test catalogue for probability-of-default calibration, discrimination,
stability and rating structure") without an equation of its own. Symbols and their parameters: $`\alpha_{\mathrm{amber}}`$ is `Threshold.amber`, $`\alpha_{\mathrm{red}}`$ is `Threshold.red` and $`p`$ the
`p_value`.

- Units: no argument; the cut points are decimals in `[0, 1]` with `red <= amber`; the label is a text.
- Invariants: a pure read of a packaged file, no refusal; the policy is frozen (a `Policy` and its `Threshold` entries are frozen dataclasses); the monitors and the e-backtests of the sequential package have no row in it.
- Golden: the label `riskvalidation-default 2026.10.1`; `48` entries in `thresholds`; the row of `pd.binomial` is `('p_value', 0.05, 0.01)` (kind, amber, red); `classify("pd.binomial", p_value=0.03)` is `amber`; the object is cached: `True` for `default_policy() is default_policy()`.

## Module `riskvalidation/core/registry.py`

The test catalogue: every registered test states its identity, hypothesis and reference once. A test registers when the module that defines it is imported, so the catalogue holds the tests of the
modules imported so far. The module is shown by the package `riskvalidation.core`, which does not re-export these names.

### `riskvalidation.core.registry.spec`

```python
def spec(test_id: str) -> TestSpec: ...
```

The `TestSpec` registered under `test_id`; `spec("pd.binomial").func` is the test function itself (`pd_binomial`).

- Units: `test_id` a text such as `pd.binomial`.
- Invariants: `KeyError` `no registered test 'nope'` for an id nobody registered (the exception message quotes the id); the id is the policy key of the test.
- Golden: `spec("pd.binomial")` has the family, name and decision `('pd-calibration', 'Binomial test', 'p_value')` and its function is `pd_binomial`.

### `riskvalidation.core.registry.catalogue`

```python
def catalogue(family: str | None = None) -> list[TestSpec]: ...
```

The registered tests, optionally of one family, sorted by id. The pipeline reads the p-value tests outside the credit families from it (the studies of C22).

- Units: `family` a family name or `None` for all; the result a list of `TestSpec`, a new list on every call.
- Invariants: no refusal (an unknown family gives an empty list); sorted by `test_id`; its length depends on the modules imported (140 after the sequential package is imported with the others of this page, 134 before it); `decision` is `p_value` or `metric`.
- Golden: after `riskvalidation.validation.sequential` is imported, `catalogue("sequential")` lists `['sequential.battery', 'sequential.e_backtest_es', 'sequential.e_backtest_var', 'sequential.pd_grades', 'sequential.var_hit_clustering', 'sequential.var_hits']`; the list is sorted by id: `True`; the decisions are `['metric', 'p_value']`.

### `riskvalidation.core.registry.TestSpec`

```python
@dataclass(frozen=True)
class TestSpec: test_id: str; family: str; name: str; h0: str; reference: str; decision: str; func: Callable[..., Any]
```

The identity of one registered test: its id (also its policy key), its family, its name, the null hypothesis (for a descriptive metric, what is measured), the primary source that defines it, its
`decision` (`p_value` or `metric`) and the function. The pipeline reads `test_id`, `family`, `h0` and `decision` of a spec.

- Units: texts, and `func` the registered callable.
- Invariants: `ValueError` `decision must be one of ('p_value', 'metric'), got 'x'` for another decision; frozen.
- Golden: the record is a frozen dataclass: `True`; its fields are `['test_id', 'family', 'name', 'h0', 'reference', 'decision', 'func']`.

## Module `riskvalidation/core/result.py`

The one record every validation test returns. A result is evidence, not a verdict on compliance. The module is shown by the package `riskvalidation.core`, which does not re-export these names.

### `riskvalidation.core.result.TestResult`

```python
@dataclass(frozen=True)
class TestResult:
    test_id: str; h0: str; reference: str; policy_version: str; light: Light
    statistic: float | None = None; p_value: float | None = None; metric: float | None = None
    alternative: str = ""; alpha_amber: float | None = None; alpha_red: float | None = None
    n: int | None = None; n_events: int | None = None; model_id: str | None = None; segment: str | None = None
    inputs_hash: str = ""; notes: str = ""; extras: Mapping[str, Any] = field(default_factory=dict)
    def to_dict(self) -> dict[str, Any]: ...

class Light(str, Enum): GREEN = "green"; AMBER = "amber"; RED = "red"; NOT_EVALUATED = "not_evaluated"; ERROR = "error"
```

The enumeration `Light` of the same module (the pipeline imports it from `riskvalidation.core.result`) is shown in this block: `green`, `amber`, `red`, `not_evaluated` (the policy holds no thresholds for
the test, or the statistic is undefined; no colour is shown) and `error` (the test raised; the exception is in `notes`); `Light("amber")` is `Light.AMBER`, and an unknown value raises. The record
carries the statistic, the null it was tested against (`h0`), the reference, the policy label that decided the light and the light. The fields are `test_id`, `h0`, `reference`, `policy_version`, `light`, `statistic`, `p_value`, `metric`, `alternative`, `alpha_amber`, `alpha_red`, `n`, `n_events`, `model_id`, `segment`, `inputs_hash`, `notes` and `extras`. A result that is not an error carries at least one of `statistic`,
`p_value` or `metric`. A policy label that ends in `+custom` moves the cut points it used into `extras["policy_override"]`.

- Units: `statistic` dimensionless as the test defines it; `p_value` a probability in `[0, 1]`; `metric` in the unit of the test; `alpha_amber` and `alpha_red` decimals; `n` and `n_events` integers; `extras` a mapping of JSON-safe values; `inputs_hash` a hash of the inputs, `""` when none.
- Invariants: `ValueError` `TestResult.test_id must be a non-empty string` (also for `h0`, `reference` and `policy_version`); `ValueError` `TestResult.p_value must lie in [0, 1], got 1.5`; `ValueError` `a non-error TestResult needs a statistic, a p-value or a metric`; `TypeError` `TestResult.light must be a Light`; `ValueError` `'x' is not a valid Light` for `Light("x")`; frozen, an assignment raises `FrozenInstanceError`; `to_dict()` returns a new dictionary with the 18 keys of the conventions section and turns every non-finite float, also inside `extras` (lists, tuples, mappings and numpy arrays), into `null`.
- Golden: `to_dict()` has the keys `['alpha_amber', 'alpha_red', 'alternative', 'extras', 'h0', 'inputs_hash', 'light', 'metric', 'model_id', 'n', 'n_events', 'notes', 'p_value', 'policy_version', 'reference', 'segment', 'statistic', 'test_id']`; a NaN statistic gives `None` in the row; `extras={"a": array([1.0, nan])}` gives `{'a': [1.0, None]}`; the members of `Light` are `['green', 'amber', 'red', 'not_evaluated', 'error']`; `Light("amber").name` is `AMBER`.

## Module `riskvalidation/generators/_base.py`

The generator contract: a frozen configuration, one dataset per draw, an exact truth and a verifier. The names below are re-exported by the package `riskvalidation.generators`; the pipeline imports
`jsonable` from either dotted name.

### `riskvalidation.generators._base.jsonable`

```python
def jsonable(value: Any) -> Any: ...
```

NumPy arrays, tuples and scalars as plain JSON values; a non-finite float becomes `None`, a `numpy.bool_` a `bool`, a `numpy.integer` an `int`, a mapping gets text keys.

- Units: any nested value; the result a new nested structure of lists, dictionaries, numbers, booleans, texts and `None`.
- Invariants: no refusal; a value of another type (a text, `None`) is returned as it is.
- Golden: `jsonable(array([1.0, nan, inf]))` is `[1.0, None, None]`; `jsonable({"a": int64(3), "b": (1, float64(2.5)), "c": bool_(True)})` is `{'a': 3, 'b': [1, 2.5], 'c': True}`.

### The Gauss-Hermite rule `riskvalidation.generators._base.GH_NODES` and `GH_WEIGHTS`

Two module values the pipeline reads (re-exported by `riskvalidation.generators._base` only; they are values, not functions, so this section has no signature block):

```python
GH_NODES: numpy.ndarray    # shape (256,), the nodes x_i of the probabilists' Gauss-Hermite rule
GH_WEIGHTS: numpy.ndarray  # shape (256,), the weights w_i divided by sqrt(2 pi), so that they sum to 1
```

The rule integrates against the standard normal density, the factor the one-factor model conditions on (`numpy.polynomial.hermite_e.hermegauss(256)`, with the weights divided by $`\sqrt{2\pi}`$):

```math
\mathbb E\bigl[f(Z)\bigr]\approx\sum_{i=1}^{256}w_i\,f(x_i),\qquad Z\sim\mathrm N(0,1)
```

The report states this rule in the subsection "Rerun of the published size and power studies of the validation tests" of `16-validation-tests.tex` as the 256-node rule of the exact rejection
probability (its algorithm uses $`Q=256`$ nodes). Symbols and their parameters: $`x_i`$ is `GH_NODES[i]`, $`w_i`$ is `GH_WEIGHTS[i]`.

- Units: `GH_NODES` standard normal units; `GH_WEIGHTS` dimensionless, summing to 1.
- Invariants: read-only by convention (a module value, never mutated by the engine); no refusal; the weights integrate the first moments of the standard normal law exactly: sum of w 1, w x^2 and w x^4 are 1, 1 and 3.
- Golden: `sum(GH_WEIGHTS)` = 1.000000; `GH_WEIGHTS @ GH_NODES**2` = 1.000000; `GH_WEIGHTS @ GH_NODES**4` = 3.000000; the shape `(256,)`.

## Module `riskvalidation/generators/counts.py`

Default counts of rating grades over years in the one-factor model of BCBS Working Paper 14's simulation study (pages 61 to 62). The names below are re-exported by the package
`riskvalidation.generators`; the pipeline imports them from there.

### `riskvalidation.generators.counts.DefaultCounts`

```python
@dataclass(frozen=True)
class DefaultCounts(GeneratorBase):
    obligors: Any; pd_true: Any; pd_forecast: Any = None; rho: Any = 0.0; theta: float = 0.0
    @classmethod
    def over_years(cls, obligors: Any, pd_true: Any, pd_forecast: Any = None, rho: Any = 0.0, theta: float = 0.0) -> DefaultCounts: ...
    def draw(self, rng: np.random.Generator) -> dict[str, Any]: ...
    def truth(self) -> dict[str, Any]: ...
    def verify(self, n_draws: int = 20_000, seed: int = 20261005) -> list[Check]: ...
```

`obligors[t][g]` obligors of grade `g` in year `t` with true PDs `pd_true[t][g]`; the PDs the test is given are `pd_forecast[t][g]` (the true PDs when omitted, so every calibration null holds at its
boundary); `rho[t]` the asset correlation of year `t` and `theta` the factor correlation between years. The array arguments broadcast to (years, grades); a one-dimensional argument is one year of
grades, and `over_years` builds one grade observed over years. Year `t` has a systematic factor $`S_t`$, jointly standard normal with $`\mathrm{corr}(S_s,S_t)=\vartheta^{|s-t|}`$; given the
factors the counts are independent binomials with the conditional PD of the working-paper generator, the equation of the subsection "Rerun of the published size and power studies of the
validation tests" in `16-validation-tests.tex`, and the variance of a year's count and the default correlation follow from the bivariate normal:

```math
p_t(S)=\Phi\Bigl(\frac{\Phi^{-1}(p_t)-\sqrt{\rho_t}\,S_t}{\sqrt{1-\rho_t}}\Bigr),\qquad
\mathrm{Var}(D_t)=Np(1-p)+N(N-1)(\pi_2-p^2),\qquad
\mathrm{corr}=\frac{\pi_2-p^2}{p(1-p)},\quad \pi_2=\Phi_2(c,c;\rho),\ c=\Phi^{-1}(p)
```

Symbols and their parameters: $`p_t`$ is `pd_true[t][g]`, $`\rho_t`$ is `rho[t]`, $`\vartheta`$ is `theta`, $`N`$ is `obligors[t][g]`, $`D_t`$ the count `d[t][g]`. `draw(rng)` consumes the stream
as the factors first (one standard normal per year, correlated through the Cholesky factor of $`\vartheta^{|s-t|}`$ when `theta` is not 0), then the binomial counts; it returns `n`, `d`, `pd` (the
forecast), `pd_true` and `factor`. `truth()` returns the exact `expected_defaults`, `variance_defaults`, `default_correlation`, `factor_correlation`, `calibration_null_holds` (true when no forecast
is below the true PD) and the reference of the working paper.

- Units: `obligors` positive integers; PDs decimals in `(0, 1)`; `rho` decimals in `[0, 1)`, one value or one per year; `theta` a decimal in `(-1, 1)`; counts `d` integers in `[0, n]`.
- Invariants: the same seed gives the same draw (`numpy.random.default_rng(seed)` is the only source of randomness); `ValueError` `obligors must be positive integers`, `ValueError` `pd_true must lie in (0, 1)` (also `pd_forecast`), `ValueError` `asset correlation must lie in [0, 1)`, `ValueError` `factor correlation theta must lie in (-1, 1)`, `ValueError` `rho needs one value, or one per year`, `ValueError` `obligors and PDs must broadcast to (years, grades)`; frozen.
- Golden: published, WP14 printed percent to two decimals (the default correlation next to the asset correlations 5, 10, 15 and 20 percent at PD 1%, "0.41, 0.94, 1.60 and 2.41", the examples of pages 58 to 59): `DefaultCounts(1000, 0.01, rho=0.05).truth()["default_correlation"]` 0.41, rho 0.10 0.94, rho 0.15 1.60, rho 0.20 2.41; the variance of a count at `rho=0.05` is 50.475438 and at `rho=0` 9.900000; `DefaultCounts((300, 800, 1500), (0.002, 0.01, 0.05), rho=0.12).draw(default_rng(3))["d"]` is `[[0, 1, 10]]` with the first factor 2.040919, and on `default_rng(4)` `[[1, 17, 89]]`; `over_years([1000]*3, [0.01, 0.02, 0.03]).shape` is `(3, 1)`; `calibration_null_holds` is `True` for a forecast of 0.02 against a true 0.01 and `False` for a forecast of 0.01 against a true 0.02 (the call `DefaultCounts(1000, 0.02, 0.01)` states the forecast third); the factor correlation of years 1 and 3 at `theta=0.5` is 0.250000.

### `riskvalidation.generators.counts.feed_cell`

```python
def feed_cell(t: int = 0, g: int = 0): ...
```

A feed for the harness: a function of a draw that returns the arguments of a count test for grade `g` of year `t`: `n`, `d` and `pd` as scalars (`int`, `int`, `float`).

- Units: `t` and `g` zero-based indices; the draw is the dictionary of `DefaultCounts.draw`.
- Invariants: no refusal in the feed's own code (an index out of the draw's shape raises `IndexError` from numpy); the returned function does not mutate the draw.
- Golden: on a draw with `n = [[1000, 500], [1000, 500]]`, `d = [[7, 15], [8, 9]]`, `pd = [[0.01, 0.02], [0.01, 0.02]]`, `feed_cell(1, 1)` gives `{'n': 500, 'd': 9, 'pd': 0.02}`.

### `riskvalidation.generators.counts.feed_series`

```python
def feed_series(g: int = 0): ...
```

A feed for one grade over the years: `n`, `d` and `pd` per year, and the yearly `default_rates` `d / n`.

- Units: `g` a zero-based grade index; the arrays have one value per year.
- Invariants: no refusal; the returned arrays are views of the draw's columns and `default_rates` a new array.
- Golden: on the draw of `feed_cell`, `feed_series(0)` gives `{'n': [1000, 1000], 'd': [7, 8], 'pd': [0.01, 0.01], 'default_rates': [0.007, 0.008]}`.

### `riskvalidation.generators.counts.feed_grades`

```python
def feed_grades(t: int = 0): ...
```

A feed for the grades of one year: `n`, `d` and `pd` per grade.

- Units: `t` a zero-based year index.
- Invariants: no refusal in the feed's own code; the returned arrays are views of the draw's row.
- Golden: on the draw of `feed_cell`, `feed_grades(1)` gives `{'n': [1000, 500], 'd': [8, 9], 'pd': [0.01, 0.02]}`.

## Module `riskvalidation/generators/ratings.py`

Rating-system generators: migration matrices and grade frequencies, with the planted defects of the ECB tests. The ECB's migration z-tests (2019, section 2.5.5.2) expect transition frequencies
that do not increase moving away from the diagonal; the concentration test (section 2.5.5.3) compares the Herfindahl index of the grade distribution with the one at development. The names below
are re-exported by the package `riskvalidation.generators`.

### `riskvalidation.generators.ratings.decaying_matrix`

```python
def decaying_matrix(k: int, stay: float = 0.8, decay: float = 0.5) -> np.ndarray: ...
```

A `k` by `k` migration matrix with `stay` on the diagonal and the off-diagonal cells of a row falling geometrically, `decay` per notch, on both sides; every row sums to one and the ECB null holds
strictly when `decay` is below 1. The report has no equation for it; the code builds row `i` from the weights $`w_{ij}=\mathrm{decay}^{|i-j|-1}`$ for $`j\ne i`$:

```math
m_{ii}=\mathrm{stay},\qquad m_{ij}=(1-\mathrm{stay})\,\frac{w_{ij}}{\sum_{l\ne i}w_{il}},\qquad w_{ij}=\mathrm{decay}^{\,|i-j|-1}
```

Symbols and their parameters: $`\mathrm{stay}`$ is `stay`, $`\mathrm{decay}`$ is `decay`, $`m_{ij}`$ is `result[i][j]`.

- Units: `k` an integer at least 2; `stay` a decimal in `(0, 1)`; `decay` a decimal in `(0, 1]`; the result a row-stochastic matrix.
- Invariants: `ValueError` `k >= 2, stay in (0, 1) and decay in (0, 1] are required`; the rows sum to 1.
- Golden: `decaying_matrix(3, 0.8, 0.5)` has row 0 equal to 0.8, 0.133333, 0.066667 (cells 1 and 2: 0.133333 and 0.066667); `decaying_matrix(4)[0][1]` = 0.114286; its row sums are 1.000000.

### `riskvalidation.generators.ratings.break_monotonicity`

```python
def break_monotonicity(matrix: Any, row: int, col: int, ratio: float) -> np.ndarray: ...
```

Sets the cell (`row`, `col`), two or more notches from the diagonal, to `ratio` times its neighbour one notch closer to the diagonal, the mass coming from the diagonal cell. `ratio` 1 is the
boundary of the ECB null; above 1 the null fails. The report has none; the code does, with $`\nu`$ the neighbour of the cell (`col + 1` left of the diagonal, `col - 1` right of it):

```math
\delta=\mathrm{ratio}\,m_{r\nu}-m_{rc},\qquad m_{rc}\leftarrow m_{rc}+\delta,\qquad m_{rr}\leftarrow m_{rr}-\delta
```

Symbols and their parameters: $`r`$ is `row`, $`c`$ is `col`, $`\mathrm{ratio}`$ is `ratio`, $`m`$ is `matrix`; the result is a new array.

- Units: indices zero-based; `ratio` a positive number; the matrix a row-stochastic array.
- Invariants: `ValueError` `the planted cell must be at least two notches from the diagonal`; `ValueError` `the ratio leaves a negative probability`; the input is not mutated and the rows still sum to 1.
- Golden: `break_monotonicity(decaying_matrix(4), 3, 1, 2.0)` has cell (3, 1) equal to 0.228571 and the diagonal cell (3, 3) equal to 0.628571; its cells by `monotone_cells` are `{'inside': 11, 'boundary': 0, 'outside': 1}`, and at `ratio` 1.0 `{'inside': 11, 'boundary': 1, 'outside': 0}`.

### `riskvalidation.generators.ratings.concentrate`

```python
def concentrate(probabilities: Any, share: float) -> np.ndarray: ...
```

Moves `share` of every grade's mass into the modal grade. The report has no equation; the code computes $`(1-s)\,p+s\,e_{\mathrm{mode}}`$:

```math
q_i=(1-s)\,p_i+s\,\mathbf 1[i=\arg\max_j p_j]
```

Symbols and their parameters: $`p`$ is `probabilities`, $`s`$ is `share`, $`q`$ the result.

- Units: `probabilities` a probability vector; `share` a decimal in `[0, 1]`.
- Invariants: `ValueError` `share must lie in [0, 1]`; the sum is preserved; the input is not mutated.
- Golden: `concentrate([0.1, 0.2, 0.5, 0.2], 0.5)` has the modal cell 0.750000 and the first cell 0.050000.

### `riskvalidation.generators.ratings.GradeFrequencies`

```python
@dataclass(frozen=True)
class GradeFrequencies(GeneratorBase):
    obligors: int; probabilities: Any; initial: Any = None; development_obligors: int | None = None
    def draw(self, rng: np.random.Generator) -> dict[str, Any]: ...
    def truth(self) -> dict[str, Any]: ...
    def verify(self, n_draws: int = 4_000, seed: int = 20261005) -> list[Check]: ...
```

`obligors` obligors over grades with the current population's `probabilities`; `initial` is the grade distribution at development, given to the test as fixed (the current population when omitted:
the boundary of the ECB concentration null). With `development_obligors` the draw also holds a development sample of that size from `initial`. `draw` returns `freq_current` (a multinomial count),
`freq_initial` and, with a development sample, `expected_counts` and `actual_counts`. `truth()` returns the coefficient of variation and Herfindahl index of both distributions with
`null_holds` (the current index at most the initial one) and the ECB reference; the index is the one of `riskvalidation.validation.rating_system.concentration`:
$`\mathrm{CV}=\sqrt{K\sum_i(R_i-1/K)^2}`$, $`\mathrm{HI}=1+\ln((\mathrm{CV}^2+1)/K)/\ln K`$ (the report states no equation for it).

- Units: `obligors` a positive integer; `probabilities` and `initial` probability vectors over the same at least two grades; counts integers.
- Invariants: the same seed gives the same draw; `ValueError` `probabilities must be a probability vector over at least two grades` (and `initial must be a probability vector over at least two grades`), `ValueError` `at least one obligor is required`; frozen.
- Golden: for `GradeFrequencies(1000, [0.1, 0.2, 0.5, 0.2], [0.25] * 4)` the truth is `cv_current` 0.600000 and `hi_current` 0.221803, with `null_holds` `False`; with `initial` omitted `null_holds` is `True`; `draw(default_rng(5))["freq_current"]` is `[111, 190, 486, 213]` for `GradeFrequencies(1000, [0.1, 0.2, 0.5, 0.2])`; with `development_obligors=500` the draw has the keys `['actual_counts', 'expected_counts', 'freq_current', 'freq_initial']`.

### `riskvalidation.generators.ratings.Migrations`

```python
@dataclass(frozen=True)
class Migrations(GeneratorBase):
    obligors: Any; matrix: Any
    def draw(self, rng: np.random.Generator) -> dict[str, Any]: ...
    def truth(self) -> dict[str, Any]: ...
    def verify(self, n_draws: int = 4_000, seed: int = 20261005) -> list[Check]: ...
```

`obligors[i]` obligors start in grade `i` and migrate by the rows of `matrix` (multinomial, one draw per starting grade). `draw` returns `counts`, a matrix of integers; `truth()` returns the
`matrix`, the `expected_counts` $`N_i m_{ij}`$ (as floats), the cells inside, on the boundary of and outside the ECB null and `null_holds` (no cell outside).

- Units: `obligors` non-negative integers, one per starting grade; `matrix` a square row-stochastic matrix.
- Invariants: the same seed gives the same draw; `ValueError` `matrix must be square with one obligor count per starting grade`, `ValueError` `every row of the matrix must be a probability vector`, `ValueError` `obligors must be non-negative integers`; frozen.
- Golden: for `Migrations((1000, 500), [[0.9, 0.1], [0.2, 0.8]])` the expected counts are `[[900.0, 100.0], [100.0, 400.0]]` and `draw(default_rng(5))["counts"]` is `[[889, 111], [96, 404]]`; a matrix with a planted far cell, `break_monotonicity(decaying_matrix(4), 3, 1, 2.0)`, has `null_holds` `False`.

## Module `riskvalidation/generators/scores.py`

Scored samples with a known truth: binormal scores (an exact AUC) and a logistic portfolio (an exact PD per obligor). The names below are re-exported by the package
`riskvalidation.generators`.

### `riskvalidation.generators.scores.BinormalScores`

```python
@dataclass(frozen=True)
class BinormalScores(GeneratorBase):
    n_defaulters: int; n_survivors: int; separation: float = 1.0; separation_development: float | None = None
    development_size: float | None = None; challenger_separation: float | None = None; challenger_correlation: float = 0.5; leak: float | None = None
    def draw(self, rng: np.random.Generator) -> dict[str, Any]: ...
    def truth(self) -> dict[str, Any]: ...
    def verify(self, n_draws: int = 2_000, seed: int = 20261005) -> list[Check]: ...
```

Defaulters score $`\mathrm N(\delta,1)`$, survivors $`\mathrm N(0,1)`$, higher is riskier, so the AUC is exact, and so is the variance of the Mann-Whitney estimate (Hanley and McNeil 1982). The
report cites the Mann-Whitney AUC in the paragraph "Discriminatory power" of `16-validation-tests.tex` and states no equation for the generator's truth; the code computes, for equal class variances:

```math
\mathrm{AUC}=\Phi\!\left(\frac{\delta}{\sqrt2}\right),\qquad
\mathrm{Var}(\widehat{\mathrm{AUC}})=\frac{A(1-A)+(n_1-1)(Q-A^2)+(n_0-1)(Q-A^2)}{n_1n_0},\quad A=\Phi(a),\ a=\frac{\delta}{\sqrt2},\ Q=\Phi_2\!\left(a,a;\tfrac12\right)
```

Symbols and their parameters: $`\delta`$ is `separation`, $`n_1`$ is `n_defaulters`, $`n_0`$ is `n_survivors`; `truth()` returns `auc_current` $`A`$, `auc_variance_current`, `auc_development`
(with `separation_development`, and the leak), `auc_genuine_current`, `auc_challenger` and the null flags. `development_size` is `None` to give the test the true development AUC (the ECB treats it as a
known number) or a positive multiple of the current sample size to estimate it on a development sample; `challenger_separation` and `challenger_correlation` add a second, non-nested score for DeLong;
`leak` adds a feature that carries the outcome at development and is noise at decision time (a leak of 0 is the null of the leakage family). `draw` returns `defaults`, `risk`, `risk_1`, `auc_initial`
and, as the options ask, `risk_2`, `feature_current`, `feature_development`, `expected_counts`, `actual_counts`, `development_risk`, `development_defaults` and `development_auc_variance`.

- Units: `n_defaulters` and `n_survivors` integers at least 2; `separation` in score standard deviations; AUC a decimal in `(0, 1)`; `development_size` a positive multiple.
- Invariants: the same seed gives the same draw; `ValueError` `at least two defaulters and two survivors are required`, `ValueError` `development_size must be positive`, `ValueError` `challenger_correlation must lie in (-1, 1)`; frozen.
- Golden: for `BinormalScores(50, 450, separation=1.0)` the truth is `auc_current` 0.760250 (the value of Hanley and McNeil's relation $`\Phi(\delta/\sqrt2)`$) and `auc_variance_current` 0.001241; at `separation=0.0` the AUC is 0.500000; with `leak=1.0` the development AUC is 0.841345; `draw(default_rng(7))` has `50` defaulters, a first risk score of 1.001230 and `auc_initial` 0.760250.

### `riskvalidation.generators.scores.LogisticPortfolio`

```python
@dataclass(frozen=True)
class LogisticPortfolio(GeneratorBase):
    n: int = 5000; intercept: float = -3.5; coefficients: Any = (0.8, 0.5, 0.3); correlation: float = 0.3; shift: Any = 0.0; quadratic: float = 0.0
    calibration_intercept: float = 0.0; calibration_slope: float = 1.0; rho: float = 0.0
    def draw(self, rng: np.random.Generator) -> dict[str, Any]: ...
    def truth(self) -> dict[str, Any]: ...
    def verify(self, n_draws: int = 1_000, seed: int = 20261005) -> list[Check]: ...
```

`n` obligors with equicorrelated standard normal covariates (correlation `correlation`, mean `shift`); the true PD is logistic in them, $`\mathrm{logit}\,\pi=\beta_0+\beta'x`$ (plus
`quadratic` times $`x_1^2-1`$, a term the model omits). The model under test gives PD $`=\mathrm{expit}(a+b\eta)`$ with `calibration_intercept` $`a`$ and `calibration_slope` $`b`$: intercept 0 and
slope 1 is a right model. `rho` makes the defaults of the sample depend on one systematic factor. The linear predictor $`\eta`$ is normal, so the truths are one-dimensional integrals by the rule of
`GH_NODES` (the report has no equation for them):

```math
\bar\pi=\mathbb E\bigl[\mathrm{expit}(\eta)\bigr]=\sum_i w_i\,\mathrm{expit}(m+s\,x_i),\qquad m=\beta_0+\beta'\mu,\quad s=\sqrt{\beta'\Sigma\beta}
```

Symbols and their parameters: $`\beta_0`$ is `intercept`, $`\beta`$ is `coefficients`, $`\mu`$ is `shift`, $`\Sigma`$ the equicorrelation matrix of `correlation`. `truth()` returns `mean_pd_true`,
`mean_pd_model`, `expected_brier_true_pd`, `expected_brier_model`, `linear_predictor_mean`, `linear_predictor_sd`, `auc_model` (when the slope is positive and there is no quadratic term) and
`calibration_null_holds`. `draw` returns `defaults`, `pd` (the model's), `pd_true`, `risk` (the model logit), `x` and, with `rho > 0`, `factor`.

- Units: `n` an integer at least 2; PDs decimals; `intercept` and the linear predictor in log-odds; `rho` in `[0, 1)`.
- Invariants: the same seed gives the same draw; `ValueError` `at least one coefficient is required`, `ValueError` `at least two obligors are required`, `ValueError` `rho must lie in [0, 1)`, `ValueError` `the equicorrelation must keep the covariance positive definite`; frozen.
- Golden: for `LogisticPortfolio(n=2000)` the truth has `mean_pd_true` 0.052232, `auc_model` 0.792279 and `linear_predictor_sd` 1.205819; with `calibration_intercept=-0.5` the model's mean PD is 0.033582; `draw(default_rng(7))` has `91` defaults and a first model PD of 0.031897.

## Module `riskvalidation/generators/framingham.py`

Nested discriminant models fitted on the sample they are compared on: the design of Demler, Pencina and D'Agostino (2012, section 2.3), the means and correlations of the Framingham Heart Study as
printed. The name below is re-exported by the package `riskvalidation.generators`.

### `riskvalidation.generators.framingham.NestedLda`

```python
@dataclass(frozen=True)
class NestedLda(GeneratorBase):
    n_cases: int = 621; n_noncases: int = 7640; effects: Any = FRAMINGHAM_EFFECTS; correlation: Any = FRAMINGHAM_CORRELATION; added_effect: float = 0.0
    def draw(self, rng: np.random.Generator) -> dict[str, Any]: ...
    def truth(self) -> dict[str, Any]: ...
    def verify(self, n_draws: int = 200, seed: int = 20261005) -> list[Check]: ...
```

Cases and non-cases with a common correlation; a reduced linear discriminant on the first predictors and a full one with one more, uncorrelated with the others, whose effect is `added_effect` (0 is the
null of equal AUCs). Both discriminants are fitted on the drawn sample, with the pooled covariance, and their scores returned on the same sample (`risk_1` the full, `risk_2` the reduced, `defaults`).
The population AUC of the discriminant is the equation 3 of Demler et al. (the report cites the study in the subsection "Rerun of the published size and power studies of the validation tests" of
`16-validation-tests.tex` and states no equation for it):

```math
\mathrm{AUC}=\Phi\!\left(\sqrt{M^2/2}\right),\qquad M^2=d'R^{-1}d
```

Symbols and their parameters: $`d`$ is `effects` (with `added_effect` appended for the full model), $`R`$ is `correlation` (extended by an identity row and column for the added predictor);
`truth()` returns `auc_full`, `auc_reduced`, `null_holds` (`added_effect == 0`) and the reference of Demler et al.

- Units: `n_cases` and `n_noncases` integers at least 3; `effects` standardised mean differences; `correlation` a symmetric positive definite matrix of the size of `effects`.
- Invariants: the same seed gives the same draw; `ValueError` `correlation must be a positive definite matrix matching the effects`, `ValueError` `at least three cases and three non-cases are required`; frozen.
- Golden: the default design has `auc_full` 0.808390 equal to `auc_reduced` 0.808390 and `null_holds` `True`; with `added_effect=0.25` `auc_full` is 0.813191 and `auc_reduced` stays 0.808390; `NestedLda(n_cases=30, n_noncases=300).draw(default_rng(2))` has a `risk_1` of shape and a defaults sum `((330,), 30)`.

## Module `riskvalidation/generators/drift.py`

Two samples of one variable, the second possibly shifted: the design of Yurdakul and Naranjo's PSI study (2020, section 4). The name below is re-exported by the package
`riskvalidation.generators`.

### `riskvalidation.generators.drift.TwoSample`

```python
@dataclass(frozen=True)
class TwoSample(GeneratorBase):
    n_base: int; n_target: int; shift: float = 0.0; scale: float = 1.0; sd: float = 8.0; bins: int = 10; binning: str = "population"
    def draw(self, rng: np.random.Generator) -> dict[str, Any]: ...
    def truth(self) -> dict[str, Any]: ...
    def verify(self, n_draws: int = 4_000, seed: int = 20261005) -> list[Check]: ...
```

`n_base` observations of $`\mathrm N(0,\mathrm{sd}^2)`$ and `n_target` of $`\mathrm N(\mathrm{shift}\cdot\mathrm{sd},(\mathrm{scale}\cdot\mathrm{sd})^2)`$, binned in `bins` bins: the deciles of the base
population (`binning="population"`) or the base sample's own quantiles (`"sample"`). `draw` returns `development`, `current`, `expected_counts`, `actual_counts` and `edges`. The population PSI is exact
(the report states the index in the paragraph "Stability and rating structure" of `16-validation-tests.tex`; the code sums over the population bin probabilities $`p_i`$ of the base and $`q_i`$ of the target):

```math
\mathrm{PSI}=\sum_{i=1}^{B}(q_i-p_i)\ln\frac{q_i}{p_i}
```

Symbols and their parameters: $`B`$ is `bins`; `truth()` returns `bins_base`, `bins_target`, `population_psi`, `wasserstein_1` (`|shift| sd`, `None` when `scale` is not 1), `null_holds` (shift 0 and scale 1) and the reference.

- Units: sample sizes integers at least 2; `shift` in standard deviations of the base; `sd` positive; the PSI dimensionless.
- Invariants: the same seed gives the same draw; `ValueError` `both samples need at least two observations`, `ValueError` `scale and sd must be positive`, `ValueError` `at least two bins are required`, `ValueError` `binning is 'population' or 'sample'`; frozen.
- Golden: for `TwoSample(100, 100, shift=0.5)` the `population_psi` is 0.237749 and `wasserstein_1` is 4.000000; with no shift the PSI is 0.000000; `draw(default_rng(2))["expected_counts"]` is `[8, 8, 15, 9, 11, 12, 9, 8, 12, 8]` and with `binning="sample"` `[10, 10, 10, 10, 10, 10, 10, 10, 10, 10]` (the sample's own deciles).

## Module `riskvalidation/generators/hits.py`

Back-test series of the market tests: VaR exceedances, each with a null that holds exactly and one stated departure. The name below is re-exported by the package `riskvalidation.generators`.

### `riskvalidation.generators.hits.VarHits`

```python
@dataclass(frozen=True)
class VarHits(GeneratorBase):
    t: int; alpha: float; rate_factor: float = 1.0; cluster: float | None = None; with_var: bool = True
    def draw(self, rng: np.random.Generator) -> dict[str, Any]: ...
    def truth(self) -> dict[str, Any]: ...
    def verify(self, n_draws: int = 300, seed: int = 20261021) -> list[Check]: ...
```

`t` days of VaR exceedances at level `alpha`; the null is independent Bernoulli(`alpha`) hits; `rate_factor` multiplies the hit probability and `cluster` is the probability of a hit the day after a hit
(a first-order Markov chain with the same unconditional hit rate $`p=\alpha\cdot\mathrm{rate\_factor}`$); `with_var` also draws the VaR series $`-0.02+0.004Z`$ the dynamic quantile test regresses on.
The report states the exceedance process in the subsection "E-process sequential monitors for calibration and back-tests" of `17-proposed.tex` as the null of its monitors; the code drives the chain
with the uniforms of the draw:

```math
\Pr(h_t=1\mid h_{t-1}=1)=\mathrm{cluster},\qquad \Pr(h_t=1\mid h_{t-1}=0)=\frac{p\,(1-\mathrm{cluster})}{1-p}
```

Symbols and their parameters: $`h_t`$ is `hits[t]`, $`p`$ is `hit_rate`; without `cluster` each hit is `u < hit_rate` for a uniform `u`. `draw` returns `exceedances` and `hits` (the same boolean array),
`alpha` and, with `with_var`, `var`; `truth()` returns `hit_rate`, `nominal_hit_rate`, `p_hit_after_hit` and `null_holds`.

- Units: `t` an integer at least 20 (days); `alpha` a decimal in `(0, 1)`; `rate_factor` positive with `alpha * rate_factor` below 1; `cluster` a decimal in `[hit_rate, 1)`.
- Invariants: the same seed gives the same draw; `ValueError` `t must be an integer of at least 20`, `ValueError` `alpha must lie strictly between 0 and 1, got 1.5`, `ValueError` `rate_factor must be positive and keep the hit rate below 1`, `ValueError` `cluster is the probability of a hit after a hit: it must lie in [alpha, 1)`; frozen.
- Golden: `VarHits(250, 0.05, rate_factor=1.3).truth()["hit_rate"]` is 0.065000; with `cluster=0.2` `p_hit_after_hit` is 0.200000; `null_holds` is `True` for the plain generator and `False` with `cluster=0.2`; `VarHits(250, 0.05).draw(default_rng(11))` has `16` hits and a first VaR of -0.025907; with `with_var=False` the draw has the keys `['alpha', 'exceedances', 'hits']`.

## Module `riskvalidation/generators/paths.py`

Rating paths in continuous time, with a known generator and optional planted defects (momentum of dos Reis, Pfeuffer and Smith 2020, regimes and withdrawals). The name below is imported by the
pipeline from `riskvalidation.generators.paths`; the package `riskvalidation.generators` does not re-export it.

### `riskvalidation.generators.paths.RatingPaths`

```python
@dataclass(frozen=True)
class RatingPaths(GeneratorBase):
    generator: tuple; obligors: tuple; horizon: float = 5.0; regimes: tuple | None = None; momentum: tuple | None = None
    investment_grades: int | None = None; withdrawal_rate: float = 0.0; informative: float = 0.0; window: float = 1.0; snapshots: tuple | None = None
    @property
    def n_states(self) -> int: ...
    def draw(self, rng: np.random.Generator) -> dict[str, Any]: ...
    def truth(self) -> dict[str, Any]: ...
    def verify(self, n_draws: int = 1, seed: int = 20261006) -> list[Check]: ...
```

`generator` is the baseline matrix $`Q`$ (default last and absorbing), `obligors` the number starting in each non-default state, `horizon` the years simulated, `regimes` a sequence of (start time,
generator) pairs applying from each start time on, `momentum` the pairs $`(\alpha_1,\beta_1),(\alpha_2,\beta_2)`$ of the self-exciting downgrade intensity with `investment_grades` the number of
investment grades, `withdrawal_rate`, `informative` and `window` the withdrawals, `snapshots` the dates of the stock-model observations. Simulation is exact (Ogata's thinning). The truth is the matrix
exponential (the report states no equation for this generator; the page states the formula the code implements):

```math
P(h)=\exp(hQ),\qquad \mathrm{PD}_i(h)=P(h)_{i,m}
```

where $`m`$ is the absorbing default state. Symbols and their parameters: $`Q`$ is `generator`, $`h`$ the horizon in years (1 to 5 in `pd_by_grade`), $`m`$ is `n_states - 1`; `truth()` returns `generator`,
`regimes`, `markov` (no momentum), `time_homogeneous` (no regimes), `one_year_matrix` $`P(1)`$, `pd_by_grade` keyed by the horizon text (`"1"` to `"5"`), `step_matrices` (the homogeneous Markov case
with snapshots), `withdrawals` and the reference. `draw` returns `segments` (the paths as arrays `state`, `to`, `start`, `stop`, `obligor`), `n_states` and, with snapshots, `snapshot_states`, `steps`
(per step the counts and withdrawals) and `triplets`.

- Units: rates per year; `horizon`, `regimes` start times and `snapshots` in years; `obligors` non-negative integers, one per non-default state; the matrices are probabilities.
- Invariants: the same seed gives the same draw (`numpy.random.default_rng(seed)`); `ValueError` `a generator must be square, got shape (2, 3)`, `ValueError` `a generator has non-negative off-diagonal entries and rows summing to 0`, `ValueError` `the last state (default) must be absorbing`, `ValueError` `obligors must give 2 non-negative counts, one per non-default state`, `ValueError` `horizon must be positive`, `ValueError` `snapshots must increase within [0, horizon]`, `ValueError` `momentum needs investment_grades, the number of investment grades`; frozen.
- Golden: for `Q = [[-0.2, 0.15, 0.05], [0.1, -0.3, 0.2], [0, 0, 0]]` and `RatingPaths(Q, (100, 50), horizon=2.0)`: `one_year_matrix[0][0]` 0.824679 (equal to `scipy.linalg.expm(Q)`), the one-year PD of grade 1 0.058160 and the two-year PD of grade 2 0.310753; with `snapshots=(0.0, 1.0, 2.0)` the first step's counts on `default_rng(3)` are `[[81.0, 10.0, 9.0], [1.0, 43.0, 6.0], [0.0, 0.0, 0.0]]`; `truth()` gives `markov` `True` for the plain generator and `time_homogeneous` `False` once a regime is added, the pair `(True, False)` of the two calls.

## Module `riskvalidation/generators/size_studies.py`

The named size and power studies of the p-value tests: each is an importable configuration of a null scenario and one alternative, with its seed and the keyword arguments of the test. The module is
imported by path (`riskvalidation.generators.size_studies`); the package `riskvalidation.generators` does not import it, because it imports the fairness and machine-learning pipelines
(`riskvalidation.fairness`, `riskvalidation.ml`) of the engine.

### `riskvalidation.generators.size_studies.Study`

```python
@dataclass(frozen=True)
class Study:
    test_id: str; label: str; null: GeneratorBase; alternative: GeneratorBase; alternative_text: str; seed: int; power_seed: int
    test_kwargs: dict[str, Any] = field(default_factory=dict); n_rep: int = N_REP; null_text: str = ""
    feed: Callable[[dict[str, Any]], dict[str, Any]] | None = None; null_runner: Callable[..., Any] | None = None; alt_runner: Callable[..., Any] | None = None
    rule: str = "p"; power_n_rep: int | None = None
```

One study: the test, its null scenario (a generator at the boundary of the test's null with its assumptions met), its alternative (the same generator with one stated departure), the two seeds, the fixed
arguments of the test, the repetitions of the size run (`n_rep`, 4000 by default) and of the power run (`power_n_rep`, `n_rep` when `None`), an optional feed and optional runners, and the rejection
`rule`: `p` (p below 0.05 and 0.01), `p_le` (p at most 0.05, for a Monte Carlo p-value that can equal it), `red` (the light is red) or `alarm` (the light is not green). `STUDIES[test_id]` lists the
studies of a test and `study(test_id, index=0)` returns one; the pipeline reads them through `simulate_study`.

- Units: seeds integers; repetitions positive integers; the texts are the study's wording.
- Invariants: `ValueError` `rule is one of ('p', 'p_le', 'red', 'alarm'), got 'x'`; frozen.
- Golden: `study("market.kupiec_pof")` has `(700, 2000, 'red')` for its `n_rep`, `power_n_rep` and `rule`; the rules are `('p', 'p_le', 'red', 'alarm')`.

### `riskvalidation.generators.size_studies.simulate_study`

```python
def simulate_study(study: Study, which: str = "null", *, n_rep: int | None = None, seed: int | None = None) -> Simulation: ...
```

Runs the null or the alternative of a study with `riskvalidation.harness.simulate`: its generator, its seed (`seed` for the null, `power_seed` for the alternative unless `seed` is given), its feed,
its fixed arguments and its rejection rule; the one entry point of the suites and of C22, so that a scenario is never rebuilt. The estimand is the rejection probability of the test, estimated by
the rejection rate of the repetitions, as in the equation of `simulate`.

- Units: `which` is `"null"` or `"alternative"`; `n_rep` a positive integer or `None` for the study's own; `seed` an integer or `None`.
- Invariants: the same seed gives the same draw: the same study, `which`, `n_rep` and seed give the same p-values; `ValueError` `which is 'null' or 'alternative'`; the result is a `Simulation`; the module needs the fairness and machine-learning pipelines of the engine (`riskvalidation.fairness` and `riskvalidation.ml`), which this page does not govern.
- Golden: `simulate_study(study("market.kupiec_pof"), "null", n_rep=60, seed=7)` rejects `3` of 60 at the red light; the alternative on 60 repetitions rejects `41`, with the seed `5311` (the study's power seed); `simulate_study(study("fair.two_proportion_z"), "null", n_rep=40)` has `40` repetitions and the rates `['p<0.05', 'p<0.01']`.

## Module `riskvalidation/harness/rates.py`

Rejection rates with their Monte Carlo error. A simulated rate of `k` rejections in `n` repetitions is an estimate, so every rate carries its standard error and its Wilson interval (Morris, White and
Crowther 2019, Table 6; Brown, Cai and DasGupta 2001). The module holds two normal quantiles, `Z_SIZE` (the 0.999 quantile, 3.090232) for the one-sided size bound and `Z_AGREE` (the 0.9995 quantile,
3.290527) for the two-sided agreement; the signatures below carry them as their defaults. The names below are re-exported by the package `riskvalidation.harness`.

### `riskvalidation.harness.rates.wilson_interval`

```python
def wilson_interval(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]: ...
```

The Wilson score interval for `k` successes in `n` trials, at the two-sided normal quantile `z` (1.96 is 95 percent). At `k = 0` and `k = n` the bounds 0 and 1 are returned exactly. The report states
the interval in the subsection "Rerun of the published size and power studies of the validation tests" of `16-validation-tests.tex`, with the standard error of the rate beside it:

```math
\widehat{\mathrm{SE}}(\hat r)=\sqrt{\frac{\hat r(1-\hat r)}{n}},\qquad
\left[\frac{\hat r+\frac{z^2}{2n}\pm z\sqrt{\frac{\hat r(1-\hat r)}{n}+\frac{z^2}{4n^2}}}{1+\frac{z^2}{n}}\right]
```

Symbols and their parameters: $`\hat r=k/n`$ with $`k`$ the parameter `k` and $`n`$ the parameter `n`, $`z`$ the parameter `z`; the result is the pair (lower, upper). The standard error is the
`se` of `Rate`.

- Units: `k` and `n` counts; `z` a normal quantile (dimensionless); the bounds decimals in `[0, 1]`.
- Invariants: `ValueError` `n must be positive`; `ValueError` `k must lie in [0, n]`; the interval always lies in `[0, 1]` and contains `k / n`; no seed (the function is deterministic).
- Golden: `wilson_interval(0, 10)` has upper limit 0.277533 and `wilson_interval(10, 10)` lower limit 0.722467; `wilson_interval(50, 1000)` is (0.038130, 0.065314); with `z = 2.5758293035489` the lower limit of `wilson_interval(5, 50)` is 0.033991; the bounds at `k = 0` and `k = n` are the exact pair `(0.0, 1.0)`. The published values: Wilson's limits as printed by the engine's tests are 0.27753 for 0 of 10 and 0.03813 for 50 of 1000.

### `riskvalidation.harness.rates.Rate`

```python
@dataclass(frozen=True)
class Rate:
    rejections: int
    n: int
    undefined: int = 0
    @property
    def rate(self) -> float: ...
    @property
    def se(self) -> float: ...
    @property
    def interval(self) -> tuple[float, float]: ...
    def to_dict(self) -> dict[str, Any]: ...
```

`rejections` out of `n` repetitions; `undefined` of them gave the rule no answer and count as not rejected. `rate` is `rejections / n`, `se` the Monte Carlo standard error of the equation of
`wilson_interval` and `interval` its Wilson interval at 95 percent. `to_dict()` returns the keys `n`, `rate`, `rejections`, `se`, `undefined`, `wilson_high` and `wilson_low`.

- Units: counts; `rate`, `se` and the interval decimals.
- Invariants: `ValueError` `invalid counts` (a rejection count above `n`, a negative count, or `n` not positive); the record is frozen, an assignment raises `FrozenInstanceError`.
- Golden: `Rate(50, 1000)` has `se` 0.006892 and upper interval limit 0.065314, and `to_dict()` has the keys `['n', 'rate', 'rejections', 'se', 'undefined', 'wilson_high', 'wilson_low']`; `Rate(7, 100, 3)` has `(rate, undefined)` equal to `(0.07, 3)`.

### `riskvalidation.harness.rates.size_bound`

```python
def size_bound(alpha: float, n: int, z: float = 3.090232306167813) -> float: ...
```

The largest simulated rate consistent with a true size of at most `alpha` over `n` repetitions: a test holds its size when its measured rate is no larger. The report states it as the equation
`eq:vt-sizebound` of the subsection "Rerun of the published size and power studies of the validation tests" of `16-validation-tests.tex`:

```math
\hat r\le\alpha+z_{0.999}\sqrt{\frac{\alpha(1-\alpha)}{n}}
```

Symbols and their parameters: $`\alpha`$ is `alpha`, $`n`$ is `n`, $`z_{0.999}`$ is `z`; the result is the right side.

- Units: `alpha` a decimal in `(0, 1)`; `n` repetitions; `z` a normal quantile; the result a decimal.
- Invariants: no refusal (a function of its arguments; a size of zero gives `alpha` back).
- Golden: `size_bound(0.05, 4000)` is 0.060649 and `size_bound(0.01, 4000)` is 0.014862; at `z = 0.0` the bound is the level, `size_bound(0.05, 4000, 0.0)` is 0.050000.

### `riskvalidation.harness.rates.within_size`

```python
def within_size(rate: Rate, alpha: float, z: float = 3.090232306167813) -> bool: ...
```

Whether a rate measured under the null is consistent with a size of at most `alpha`: `rate.rate` is no larger than `size_bound(alpha, rate.n, z)` (one-sided).

- Units: a `Rate`; `alpha` a decimal; the result a flag.
- Invariants: no refusal; the answer is a plain `bool`.
- Golden: `within_size(Rate(200, 4000), 0.05)` is `True` (a rate of 0.05) and `within_size(Rate(300, 4000), 0.05)` is `False` (0.075 is above the bound 0.060649).

### `riskvalidation.harness.rates.agrees`

```python
def agrees(rate: Rate, exact: float, z: float = 3.290526731491926) -> bool: ...
```

Whether a simulated rate agrees with an exact probability `exact`: the difference is within `z` Monte Carlo standard errors at the exact probability, and equals it when `exact` is 0 or 1. The report
states the comparison in the same subsection, as the two-sided bound against an exact probability $`\pi`$:

```math
|\hat r-\pi|\le 3.29\sqrt{\frac{\pi(1-\pi)}{n}}
```

Symbols and their parameters: $`\hat r`$ is `rate.rate`, $`\pi`$ is `exact`, $`n`$ is `rate.n`, the constant 3.29 is `z`.

- Units: a `Rate`; `exact` a decimal in `[0, 1]`; the result a flag.
- Invariants: no refusal; at `exact` 0 or 1 only an identical rate agrees.
- Golden: `agrees(Rate(50, 1000), 0.05)` is `True` and `agrees(Rate(80, 1000), 0.05)` is `False`; at an exact probability of 0, `agrees(Rate(0, 100), 0.0)` and `agrees(Rate(1, 100), 0.0)` are `(True, False)`.

### `riskvalidation.harness.rates.agrees_with_published`

```python
def agrees_with_published(rate: Rate, published: float, n_published: int, z: float = 3.290526731491926) -> tuple[bool, float]: ...
```

Whether a simulated rate agrees with a published simulated rate of `n_published` runs: both estimate one true rate, so the difference is judged by its standard error at the pooled rate. Returns the
flag and the difference in standard errors. The report states it as the equation `eq:vt-agree` of the same subsection of `16-validation-tests.tex`:

```math
\bar r=\frac{k+r'n'}{n+n'},\qquad z=\frac{\hat r-r'}{\sqrt{\bar r(1-\bar r)\,(1/n+1/n')}},\qquad\text{agree}\iff|z|\le 3.29
```

Symbols and their parameters: $`k`$ is `rate.rejections`, $`n`$ is `rate.n`, $`r'`$ is `published`, $`n'`$ is `n_published`, $`z`$ the second returned value (its absolute value) and the bound 3.29 is the
parameter `z`.

- Units: `published` a decimal in `[0, 1]`; `n_published` runs; the second returned value dimensionless (standard errors).
- Invariants: no refusal; at a pooled rate of 0 or 1 the difference is 0.
- Golden: `agrees_with_published(Rate(500, 10000), 0.05, 10000)` is `(True, 0.0)`; with 560 rejections the difference is 1.893753 standard errors and with 600 rejections 3.101614, which still agrees (`True`) since it is below 3.29.

## Module `riskvalidation/harness/exact.py`

Exact rejection probabilities of the count tests: no simulation needed, so the simulated rates of `riskvalidation.harness.rates` can be checked against them. The names below are re-exported by the
package `riskvalidation.harness`.

### `riskvalidation.harness.exact.rejection_probability`

```python
def rejection_probability(test: str | Callable[..., TestResult], n: int, pd_applied: float, alpha: float, *, pd_true: float | None = None, rho_true: float = 0.0, **test_kwargs: Any) -> dict[str, Any]: ...
```

The exact probability that a count test rejects at level `alpha` when the PD applied is `pd_applied` and the true PD and asset correlation are `pd_true` (the PD applied when omitted: the size) and
`rho_true`. The three count tests see the data through one default count `D` of `n` obligors and their p-value decreases in `D`, so each rejects exactly when `D` reaches the critical count `k*`, found
by evaluating the registered test itself. The report states the probability as the equation `eq:vt-exact` of the same subsection of `16-validation-tests.tex`, the binomial tail alone when `rho_true` is 0:

```math
P(\text{reject})=P_{\pi,\rho}(D\ge k^{*})=\int\bar F_{\mathrm{Bin}(N,\,p(x))}(k^{*}-1)\,\varphi(x)\,\mathrm{d}x,\qquad p(x)=\Phi\Bigl(\frac{\Phi^{-1}(\pi)-\sqrt{\rho}\,x}{\sqrt{1-\rho}}\Bigr)
```

Symbols and their parameters: $`N`$ is `n`, $`\pi`$ is `pd_true`, $`\rho`$ is `rho_true`, $`k^{*}`$ is the returned `critical_count`, $`\bar F`$ the survival function of the binomial law, $`\varphi`$ the
standard normal density, integrated by the 256-node Gauss-Hermite rule of `GH_NODES`. The result holds `probability`, `critical_count`, `n`, `pd_applied`, `pd_true`, `rho_true` and `alpha`. Extra keyword
arguments go to the test (the assumed `rho` of `pd.binomial_vasicek`).

- Units: `n` obligors; the PDs, `rho_true` and `alpha` decimals; `probability` a decimal; `critical_count` a count.
- Invariants: `KeyError` `no registered test 'nope'` for a test id that is not registered; with `rho_true` 0 the probability is the binomial tail at the critical count; deterministic, no seed.
- Golden: `rejection_probability("pd.binomial", 1000, 0.01, 0.01)` has probability 0.006905 and critical count `19`; with an asset correlation `rho_true` of 0.05, 0.10, 0.15 and 0.20 the probability is 0.111, 0.144, 0.154 and 0.155 (BCBS WP14, Example 3: the printed 0.111, 0.144, 0.154 and 0.155); `pd.jeffreys` at 0.05 has critical count `16` and probability 0.047871; `pd.binomial_vasicek` with `pd_true=0.015`, `rho_true=0.05` and `rho=0.05` has probability 0.144827.

### `riskvalidation.harness.exact.traffic_lights_rejection_probability`

```python
def traffic_lights_rejection_probability(n: Any, pd_applied: Any, alpha: float, *, pd_true: Any = None, probs: Any = (0.5, 0.3, 0.15, 0.05), ties: str = "lower") -> dict[str, Any]: ...
```

The exact probability that the traffic-lights test rejects at `alpha` when the years are independent (no asset or factor correlation): each year's colour probabilities from its binomial count under the
true PD, coloured by the test's own rule, the profile distribution by convolution over the years, and the rejection region from the test's cumulative profile table. The report describes the computation
in the paragraph after `eq:vt-exact` of `16-validation-tests.tex` and states no equation for it. The result holds `probability`, `colour_probabilities` (years by four colours), `ties` and `alpha`.

- Units: `n` obligors per year, `pd_applied` and `pd_true` PDs per year, `alpha` a decimal; `probs` the four reference colour probabilities.
- Invariants: no refusal in the sense of a message of its own: the arguments of the registered test are checked by the test; deterministic, no seed.
- Golden: five years of 1,000 obligors at a PD of 0.03 and `alpha` 0.05 give the probability 0.037882, and the colour probabilities have shape `(5, 4)`; with the applied PDs 0.01, 0.02, 0.03, 0.04 and 0.06, the true PDs 0.015, 0.025, 0.035, 0.045 and 0.065 and `ties="upper"` the probability is 0.620079.

### `riskvalidation.harness.exact.wp14_true_confidence`

```python
def wp14_true_confidence(pd: float, n: int, rho: float, q_uncorrelated: float) -> float: ...
```

BCBS WP14's large-portfolio approximation (page 59) of the true confidence of an independence-based binomial test of confidence `q_uncorrelated` when the defaults follow the one-factor model with asset
correlation `rho`; the report cites the working paper's simulation study in the subsection "Rerun of the published size and power studies of the validation tests" and the page follows the engine's
formula:

```math
\Phi\!\left(\frac{\sqrt{1-\rho}\,\Phi^{-1}\!\Bigl(\mathrm{PD}+\Phi^{-1}(q)\sqrt{\mathrm{PD}(1-\mathrm{PD})/n}\Bigr)-\Phi^{-1}(\mathrm{PD})}{\sqrt{\rho}}\right)
```

Symbols and their parameters: $`\mathrm{PD}`$ is `pd`, $`n`$ is `n`, $`\rho`$ is `rho`, $`q`$ is `q_uncorrelated`; the result is the true confidence.

- Units: `pd`, `rho` and `q_uncorrelated` decimals; `n` obligors; the result a decimal in `[0, 1]`.
- Invariants: `ValueError` `the critical default rate leaves (0, 1)` when the quantile the formula inverts is outside the open unit interval; deterministic.
- Golden: `wp14_true_confidence(0.01, 1000, 0.05, 0.99)` is 0.884026 and at `rho` 0.20 it is 0.835659; `wp14_true_confidence(0.005, 100, 0.12, 0.999)` is 0.986413.

## Module `riskvalidation/harness/performance.py`

Performance of an estimator against its known truth, with Monte Carlo standard errors (Morris, White and Crowther 2019, Table 6). The name below is re-exported by the package
`riskvalidation.harness`.

### `riskvalidation.harness.performance.estimator_performance`

```python
def estimator_performance(estimates: Any, truth: float, *, model_se: Any = None, lower: Any = None, upper: Any = None) -> dict[str, Any]: ...
```

The bias, empirical standard error, mean squared error, average model standard error and interval coverage of `estimates` of `truth`, each with its Monte Carlo standard error. The report names the
measures in the subsection "Rerun of the published size and power studies of the validation tests" and in the design paragraph of the estimator studies; the page states the formulas the module
implements (the root of the MSE carries its Monte Carlo error by the delta method, a step of the package):

```math
\mathrm{EmpSE}=\sqrt{\frac{\sum_i(\hat\theta_i-\bar\theta)^2}{n-1}},\qquad
\mathrm{RMSE}=\sqrt{\frac1n\sum_i(\hat\theta_i-\theta)^2},\qquad
\mathrm{MCSE}(\mathrm{RMSE})=\frac{\mathrm{MCSE}(\mathrm{MSE})}{2\,\mathrm{RMSE}}
```

Symbols and their parameters: $`\hat\theta_i`$ is `estimates[i]`, $`\theta`$ is `truth`, $`n`$ the number of estimates, $`\bar\theta`$ their mean. The result holds `n`, `truth`, `mean`, `bias`, `bias_mcse`,
`empirical_se`, `empirical_se_mcse`, `mse`, `mse_mcse`, `rmse`, `rmse_mcse` and, with `model_se`, `model_se`, `model_se_relative_error_pct` and `model_se_relative_error_mcse_pct`; with `lower` and
`upper`, `coverage` and `coverage_mcse`.

- Units: estimates and truth in the unit of the estimated quantity; the relative error in percent; coverage a decimal.
- Invariants: `ValueError` `at least two estimates are required`; the root's Monte Carlo error is 0 when every estimate is exact; no seed.
- Golden: for the estimates 0.1, 0.2, 0.3, 0.4 of the truth 0.25 the empirical standard error is 0.129099, the root mean squared error 0.111803 and its Monte Carlo error 0.025820; with a model standard error of 0.1 the relative error is -22.540333 percent; with the intervals (0, 0.2), (0.1, 0.3), (0.2, 0.4), (0.3, 0.5) the coverage is 0.500000; three estimates that equal the truth have `(mse, rmse_mcse)` equal to `(0.0, 0.0)`.

## Module `riskvalidation/harness/run.py`

Run a registered test over repetitions of a generator and measure its rejection rates. One seed per study, one independent stream per repetition: `SeedSequence(seed).spawn(n_rep)` gives repetition `i`
its own generator, so it re-runs alone to the same data. The names below are re-exported by the package `riskvalidation.harness`.

### `riskvalidation.harness.run.Rule`

```python
@dataclass(frozen=True)
class Rule:
    label: str
    decide: Callable[[TestResult], bool | None]
```

A decision read from a result: `decide` returns `True` for a rejection, `False` for no rejection and `None` when the result has no answer for the rule (the repetition is then counted as undefined).
The engine builds a rule with `p_below` (p below an alpha, label `p<0.05`), `light_not_green` and `metric_above`.

- Units: `label` a text; `decide` a function of a `TestResult`.
- Invariants: no refusal; frozen, an assignment raises `FrozenInstanceError`.
- Golden: `p_below(0.05)` has `(label, decide on a p-value of 0.04, decide on an amber result)` equal to `('p<0.05', True, True)` where the amber case is read through `light_not_green`.

### `riskvalidation.harness.run.metric_above`

```python
def metric_above(threshold: float, label: str | None = None) -> Rule: ...
```

A rule that rejects when the result's `metric` exceeds `threshold` (for example the PSI's 0.10 and 0.25 rules of thumb); a result without a metric is undefined. The label is `metric>` followed by the
threshold when none is given.

- Units: `threshold` in the unit of the metric.
- Invariants: no refusal; the returned `Rule` is frozen.
- Golden: `(metric_above(0.1).label, metric_above(0.3, "psi").label)` is `('metric>0.1', 'psi')`; a result with a metric of 0.2 gives `True` for a threshold of 0.1 and `False` for 0.3, and a result with only a p-value gives `None`: the triple is `(True, False, None)`.

### `riskvalidation.harness.run.simulate`

```python
def simulate(test: str | Callable[..., TestResult], generator: Any, *, n_rep: int, seed: int, feed: Callable[[dict[str, Any]], dict[str, Any]] | None = None, alphas: Sequence[float] = (0.05, 0.01), rules: Sequence[Rule] = (), test_kwargs: Mapping[str, Any] | None = None, cache: bool = True) -> Simulation: ...
```

Draws `n_rep` datasets from `generator`, runs `test` (a registered test id or a function) on each and counts the rejections per level and per rule. `feed` maps a draw to the test's arguments (the
draw's keys the test accepts when omitted); `alphas` give the rules `p<alpha`; `rules` add the rules above. The estimand is the rejection probability of the test; its estimator is the rate of the
equation of `wilson_interval`, with $`k`$ the rejections and $`n`$ the parameter `n_rep`.

- Units: `n_rep` repetitions; `seed` an integer; `alphas` decimals.
- Invariants: `ValueError` `n_rep must be positive`; `KeyError` `no registered test 'nope'`; the same seed gives the same draw (and the same p-values), another seed another one; repetition `i` re-run alone from its stream gives the same p-value.
- Golden: `simulate("pd.binomial", DefaultCounts(1000, 0.01), n_rep=50, seed=99, feed=feed_cell())` rejects `(2, 0)` of 50 at 5 and 1 percent, its p-value of repetition 17 is 0.416959 and `p_histogram(5)` is `[7, 7, 14, 8, 14]`, with `seed_injected` `False`; a test with its own randomness (`pd.default_profile`, six repetitions) has `seed_injected` `True`; `simulate("stability.psi", TwoSample(100, 100), n_rep=200, seed=3, rules=(metric_above(0.10),))` has the rates `['p<0.05', 'p<0.01', 'metric>0.1']` and the rule `metric>0.1` rejects `174` of 200.

### `riskvalidation.harness.run.Simulation`

```python
@dataclass
class Simulation:
    test_id: str
    generator: dict[str, Any]
    truth: dict[str, Any]
    n_rep: int
    seed: int
    test_kwargs: dict[str, Any]
    rates: dict[str, Rate]
    p_values: np.ndarray
    metrics: np.ndarray
    statistics: np.ndarray
    seed_injected: bool = False
    extras: dict[str, Any] = field(default_factory=dict)
    def rate(self, rule: str | float) -> Rate: ...
    def p_histogram(self, bins: int = 20) -> list[int]: ...
    def to_dict(self, histogram_bins: int = 20) -> dict[str, Any]: ...
```

The outcome of `simulate`: the rate of every rule (`rates`, keyed by the rule label), and the p-value, metric and statistic of every repetition. `rate(0.05)` reads the rule `p<0.05`; `p_histogram(bins)`
counts the p-values by bin; `to_dict()` returns the keys `extras`, `generator`, `n_rep`, `p_histogram`, `rates`, `seed`, `seed_injected`, `test_id`, `test_kwargs`, `truth` and `undefined`.

- Units: p-values decimals, one per repetition; counts integers.
- Invariants: no refusal; not frozen (the record is a plain dataclass), the fields are as listed.
- Golden: the fields of `Simulation` are `['test_id', 'generator', 'truth', 'n_rep', 'seed', 'test_kwargs', 'rates', 'p_values', 'metrics', 'statistics', 'seed_injected', 'extras']`, and `to_dict()` of a 20-repetition run has the keys `['extras', 'generator', 'n_rep', 'p_histogram', 'rates', 'seed', 'seed_injected', 'test_id', 'test_kwargs', 'truth', 'undefined']`.

## Module `riskvalidation/validation/sequential/monitor.py`

The e-process record and the readings every sequential monitor shares. An e-process `E_t` is a non-negative process that starts at 1 and whose expected value under the null does not exceed 1 at any
stopping time. Ville's inequality bounds the chance that it ever reaches `1 / alpha_level` by `alpha_level`, so the monitor that rejects the first time `E_t >= 1 / alpha_level` has size at most
`alpha_level` however often, and for however long, it is read. The statistics are kept as `log E_t`. A reading is evidence, not a verdict on compliance. The names below are re-exported by the package
`riskvalidation.validation.sequential`. The report states the construction in the subsection "E-process sequential monitors for calibration and back-tests" of `17-proposed.tex`:

```math
\mathbb P\Bigl(\sup_t E_t\ge 1/a\Bigr)\le a,\qquad \tau=\min\{t:\ E_t\ge 1/a\},\qquad p_{\mathrm{any}}=\min\Bigl(1,\ 1/\sup_t E_t\Bigr)
```

Symbols and their parameters: $`a`$ is `alpha_level`, $`\log E_t`$ is `log_e[t - 1]`, $`\tau`$ is `rejection_time` (1-based), $`p_{\mathrm{any}}`$ is `anytime_p_value`, $`1/a`$ is `threshold`.

### `riskvalidation.validation.sequential.monitor.detection_time`

```python
def detection_time(log_e: np.ndarray, alpha_level: float = 0.05) -> int | None: ...
```

The first time `t` (1-based) with `log E_t >= log(1 / alpha_level)`, or `None` when the path never crosses. The detection delay of a planted defect is this time minus the time the defect starts.

- Units: `log_e` natural logs, dimensionless, one value per time step; `alpha_level` a decimal in `(0, 1)`; the result a count of steps.
- Invariants: `ValueError` `alpha_level must lie strictly between 0 and 1, got 1.5`; `ValueError` `log_e must be one-dimensional`; deterministic.
- Golden: for the e-values 2, 10, 30 and 5 as logs, `detection_time(np.log([2, 10, 30, 5]), 0.05)` is `3` (the threshold is 20), at `alpha_level` 0.0025 (threshold 400) it is `None`, and for `np.log([25, 2])` it is `1`.

### `riskvalidation.validation.sequential.monitor.EProcessResult`

```python
@dataclass(frozen=True)
class EProcessResult:
    monitor_id: str
    log_e: np.ndarray
    alpha_level: float
    h0: str
    reference: str
    notes: str = ""
    inputs_hash: str = ""
    extras: Mapping[str, Any] = field(default_factory=dict)
    @property
    def n(self) -> int: ...
    @property
    def threshold(self) -> float: ...
    @property
    def max_log_e(self) -> float: ...
    @property
    def rejection_time(self) -> int | None: ...
    @property
    def rejected(self) -> bool: ...
    @property
    def anytime_p_value(self) -> float | None: ...
    @property
    def e_process(self) -> np.ndarray: ...
    def to_test_result(self, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

One monitored quantity: the path `log E_t` for `t = 1..n`, the size of the monitor, the null, its source and the parameters used (`extras`: the alternatives and their weights). `n` is the number of steps,
`threshold` is `1 / alpha_level`, `max_log_e` the largest value of the path, `rejection_time` the result of `detection_time`, `rejected` whether it exists, `anytime_p_value` the equation above (`None`
for an empty path) and `e_process` the exponential of the path. `to_test_result` maps the record to the engine's `TestResult` without registering a test: light red when the monitor rejected, green
otherwise, `not_evaluated` for an empty series; the statistic is the largest `E_t` and the p-value the anytime-valid one.

- Units: `log_e` dimensionless; times 1-based counts of observations (days, vintages or years, as the caller's series are); `alpha_level` a decimal.
- Invariants: `ValueError` `log_e must be one-dimensional`; `ValueError` `alpha_level must lie strictly between 0 and 1, got 0.0`; frozen, an assignment raises `FrozenInstanceError`.
- Golden: for the monitor `var_hit_eprocess(HITS60, 0.05, direction="upper")` with six hits in a row on days 11 to 16 of 60 the anytime-valid p-value is 0.001236, the threshold is 20.000000, the rejection time is `14`, the light of `to_test_result()` is `red` and its statistic is 808.742505; for three hits among 30 days (days 6, 11 and 13) the largest log value is 1.599538 and `(rejected, n)` is `(False, 30)`; an empty series gives `not_evaluated` as its light and `(None, None)` as its `(anytime_p_value, rejection_time)`.

### `riskvalidation.validation.sequential.monitor.GradeEProcessResult`

```python
@dataclass(frozen=True)
class GradeEProcessResult(EProcessResult):
    monitor_id: str
    log_e: np.ndarray
    alpha_level: float
    h0: str
    reference: str
    notes: str = ""
    inputs_hash: str = ""
    extras: Mapping[str, Any] = field(default_factory=dict)
    grade_log_e: np.ndarray = field(default_factory=lambda: np.zeros((0, 0)))
    grades: tuple[str, ...] = ()
    combine: str = "product"
    def grade_rejection_times(self) -> dict[str, int | None]: ...
```

An `EProcessResult` for a rating scale: `log_e` is the combined path and `grade_log_e` the path of each grade, of shape (steps, grades); `grades` labels the columns; `combine` is `product` or `average`.
`grade_rejection_times()` gives each grade's first crossing of its own threshold.

- Units: as `EProcessResult`; `grade_log_e` dimensionless.
- Invariants: no refusal of its own (the checks of `EProcessResult` apply); frozen.
- Golden: for the defaults of grade A in six steps (2, 3, 3, 4, 3, 4 of 100 obligors each, predicted PD 0.01) and none for grade B (predicted PD 0.02), the final log value of grade A is 8.249203, the shape of `grade_log_e` is `(6, 2)` and `grade_rejection_times()` is `{'A': 4, 'B': None}`.

## Module `riskvalidation/validation/sequential/var_hits.py`

Anytime-valid monitors of VaR exceedances: a betting e-process on the hit rate and one on hit clustering. A VaR at level `alpha` produces the hit `I_t = 1{loss_t > VaR_t}`, Bernoulli(`alpha`) and
independent over time when the model is right. Both monitors are likelihood-ratio mixtures against stated alternatives, so each is an e-process. The names below are re-exported by the package
`riskvalidation.validation.sequential`.

### `riskvalidation.validation.sequential.var_hits.var_hit_eprocess`

```python
def var_hit_eprocess(hits: object, alpha: float, *, alpha_level: float = 0.05, direction: str = "two-sided", multipliers: Sequence[float] | None = None) -> EProcessResult: ...
```

The e-process of the VaR hit rate against `alpha`, the exceedance probability the VaR claims. The alternatives are hit rates `m * alpha` for a grid of multipliers `m` (default 0.25 and 0.5 below,
1.5, 2, 3, 4, 6 and 10 above, equal weights; `direction` keeps one side, `upper` the hit rate above `alpha`, the VaR that understates the risk). Alternatives with `m * alpha >= 1` are dropped. The
report states it as the first display equation of the subsection "E-process sequential monitors for calibration and back-tests" of `17-proposed.tex`:

```math
E_t=\sum_{m\in\mathcal M}w_m\prod_{s=1}^{t}\frac{(m\alpha)^{h_s}(1-m\alpha)^{1-h_s}}{\alpha^{h_s}(1-\alpha)^{1-h_s}},\qquad \text{reject at }\tau=\min\{t:\ E_t\ge 1/a\}
```

Symbols and their parameters: $`h_s`$ is `hits[s - 1]`, $`\alpha`$ is `alpha`, $`\mathcal M`$ is `multipliers` (returned in `extras["multipliers"]`), $`w_m`$ equal weights, $`a`$ is `alpha_level`; the
result is an `EProcessResult` with the path $`\log E_t`$.

- Registry: test id `sequential.var_hits`; policy key `sequential.var_hits`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for it, so a result read through `to_test_result` is red when the monitor rejected, green when it did not and `not_evaluated` for an empty series; the larger the e-process above its threshold, the worse (the hit rate exceeds `alpha`).
- Units: `hits` flags in time order (0 or 1, `False` or `True`); `alpha` and `alpha_level` decimals in `(0, 1)`; `multipliers` positive factors of `alpha`, none equal to 1; dimensionless.
- Invariants: `ValueError` `hits must hold flags (0, 1, False or True)`; `ValueError` `hits holds a NaN or an infinite value: a missing observation is not a non-hit`; `ValueError` `hits must be one-dimensional, got shape (1, 2)`; `ValueError` `alpha must lie strictly between 0 and 1, got 1.0`; `ValueError` `alpha_level must lie strictly between 0 and 1, got 0`; `ValueError` `direction must be 'upper', 'lower' or 'two-sided', got 'x'`; `ValueError` `multipliers must be a non-empty list of positive numbers different from 1`; `ValueError` `no alternative hit rate below 1 for alpha = 0.05: lower the multipliers`; the product of likelihood ratios equals the path (checked by a direct product).
- Golden: for three hits among 30 days (days 6, 11 and 13) at `alpha` 0.05 the last log value is -0.319448; for six hits in a row on days 11 to 16 of 60 with `direction="upper"` it is 0.328430, the rejection time `14` and the multipliers `[1.5, 2.0, 3.0, 4.0, 6.0, 10.0]`; with `multipliers=[2.0, 4.0]` the hit rates of the alternatives are `[0.1, 0.2]`.

### `riskvalidation.validation.sequential.var_hits.var_hit_clustering_eprocess`

```python
def var_hit_clustering_eprocess(hits: object, alpha: float, *, alpha_level: float = 0.05, multipliers: Sequence[float] | None = None) -> EProcessResult: ...
```

The e-process of hit clustering: the null is independent Bernoulli(`alpha`); the alternatives are first-order Markov chains with `P(hit | hit yesterday) = m * alpha` (default `m` 3, 6, 12, 25 and 50,
equal weights; those with `m * alpha >= 1` are dropped). A day that follows a non-hit contributes a factor 1, the first day has no predecessor and contributes 1, so the process does not move on the
hit rate alone. The report names the monitor in the paragraph after the second display equation of that subsection and states no equation for it; the code multiplies, for each alternative $`q=m\alpha`$, over the days $`s`$ that follow a hit:

```math
E_t=\sum_{m}w_m\prod_{s\le t:\ h_{s-1}=1}\frac{q^{h_s}(1-q)^{1-h_s}}{\alpha^{h_s}(1-\alpha)^{1-h_s}},\qquad q=m\alpha
```

Symbols and their parameters: $`h_s`$ is `hits[s - 1]`, $`\alpha`$ is `alpha`, $`m`$ ranges over `multipliers` (returned in `extras["multipliers"]`).

- Registry: test id `sequential.var_hit_clustering`; policy key `sequential.var_hit_clustering`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for it, so a result read through `to_test_result` is red when the monitor rejected, green when it did not and `not_evaluated` for an empty series; the larger the e-process above its threshold, the worse (hits follow hits).
- Units: as `var_hit_eprocess`; dimensionless.
- Invariants: `ValueError` `hits must hold flags (0, 1, False or True)`; `ValueError` `no alternative P(hit | hit) below 1 for alpha = 0.5: lower the multipliers`; the same checks of `hits`, `alpha` and `alpha_level` as `var_hit_eprocess`; a series that alternates hit and non-hit never moves above 1.
- Golden: for six hits in a row on days 11 to 16 of 60 at `alpha` 0.05 the last log value is 10.516134, the anytime-valid p-value 0.000012, the rejection time `13` and the multipliers `[3.0, 6.0, 12.0]` (the multipliers 25 and 50 give `q` of 1.25 and 2.5 and are dropped); the series `[1, 0] * 30` has its largest log value at most 0: `True`.

## Module `riskvalidation/validation/sequential/e_backtest.py`

The e-backtests of VaR and of expected shortfall of Wang, Wang and Ziegel (2022): backtest e-statistics, betting processes and the e-process that multiplies the bets. Losses are positive, a hit is
`loss > forecast`, `alpha` is the exceedance probability (a level of 97.5 percent is `alpha` 0.025), `alpha_level` the size of the monitor and times are 1-based day counts. The default method is `GREM`
(the equal mixture of the wealth of `GREE` and `GREL`, the paper's recommendation); the report runs the closed-form bet of `GREE`. The names below are re-exported by the package
`riskvalidation.validation.sequential`. The report states the e-statistic and the product in the subsubsection "The published e-backtests of value at risk and expected shortfall" of
`11-market.tex`:

```math
e_t=\frac{h_t}{\alpha},\qquad M_t=\prod_{s=1}^{t}\bigl(1-\lambda_s+\lambda_s\,e_s\bigr),\quad 0\le\lambda_s\le\gamma,\qquad
\lambda_t=\min\!\left\{\gamma,\ \max\!\left\{0,\ \frac{H_{t-1}/\alpha-(t-1)}{H_{t-1}\left(1/\alpha-1\right)^{2}+\left(t-1-H_{t-1}\right)}\right\}\right\}
```

Symbols and their parameters: $`h_t`$ is `loss[t - 1] > var[t - 1]`, $`\alpha`$ is `alpha`, $`\gamma`$ is `gamma`, $`H_{t-1}`$ the number of hits before day $`t`$ (`extras["n_hits"]` at the end),
$`\log M_t`$ is `log_e[t - 1]`. The second display is the closed-form bet of `GREE` (`solver="taylor"`); the first day bets 0.

### `riskvalidation.validation.sequential.e_backtest.EBacktestResult`

```python
@dataclass(frozen=True)
class EBacktestResult(EProcessResult):
    monitor_id: str
    log_e: np.ndarray
    alpha_level: float
    h0: str
    reference: str
    notes: str = ""
    inputs_hash: str = ""
    extras: Mapping[str, Any] = field(default_factory=dict)
    e_statistic: np.ndarray = field(default_factory=lambda: np.zeros(0))
    betting: np.ndarray = field(default_factory=lambda: np.zeros(0))
    component_log_e: Mapping[str, np.ndarray] = field(default_factory=dict)
```

An `EProcessResult` of an e-backtest: `log_e` is `log M_t`, `e_statistic` the backtest e-statistic of each day (infinite where the paper's conventions say so), `betting` the bet `lambda_t` of each day
and, under `GREM`, `component_log_e` the logs of the wealth of `GREE` and of `GREL`, whose mean is `M_t`. `extras` carries the parameters (`alpha`, `measure` `var` or `es`, `method`, `solver`,
`gamma`, `window`) and `n_hits`.

- Units: `e_statistic` dimensionless (a hit gives `1 / alpha`); `betting` fractions in `[0, gamma]`.
- Invariants: `ValueError` `log_e must be one-dimensional`; frozen.
- Golden: on 60 days with a loss of 3 on the six hit days (days 11 to 16) and 1 otherwise against a VaR of 2 at `alpha` 0.05 the largest e-statistic is 20.000000 and the first bet is 0.000000; the components of the default method are `['GREE', 'GREL']` and `[]` for `method="GREE"`; the keys of `extras` are `['alpha', 'gamma', 'measure', 'method', 'n_hits', 'solver', 'window']`.

### `riskvalidation.validation.sequential.e_backtest.e_backtest_var`

```python
def e_backtest_var(loss: object, var: object, alpha: float, *, alpha_level: float = 0.05, method: str = "GREM", solver: str = "taylor", gamma: float = 0.5, window: int | None = None) -> EBacktestResult: ...
```

The e-backtest of a VaR forecast: the e-process of the e-statistic `1{loss > var} / alpha` with the betting process `method` (`GREE`, `GREL` or `GREM`), solved by the closed form (`taylor`) or by the
maximisation of the empirical growth rate (`exact`), on all past days or the last `window` days. The test is one-sided: a VaR above the truth is not rejected. The equations are those of the head of the
module.

- Registry: test id `sequential.e_backtest_var`; policy key `sequential.e_backtest_var`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for it, so a result read through `to_test_result` is red when the monitor rejected, green when it did not and `not_evaluated` for an empty series; the larger the e-process above its threshold, the worse (the VaR is below the truth).
- Units: `loss` and `var` positive finite numbers in the same currency unit, one per day, in time order; `alpha`, `alpha_level` and `gamma` decimals in `(0, 1)`; `window` a positive whole number of days or `None`.
- Invariants: `ValueError` `loss, var must have the same length`; `ValueError` `loss holds a NaN or an infinite value`; `ValueError` `alpha must lie strictly between 0 and 1, got 1.0`; `ValueError` `method must be one of ('GREE', 'GREL', 'GREM'), got 'x'`; `ValueError` `solver must be one of ('taylor', 'exact'), got 'x'`; `ValueError` `window must be None or a positive whole number of days, got 0`; `ValueError` `gamma must lie strictly between 0 and 1, got 1.0`; the path of `GREE` equals the product of `1 - lambda + lambda * e` of the report (checked by a direct loop).
- Golden: on 60 days with a loss of 3 on the six hit days and 1 otherwise against a VaR of 2 at `alpha` 0.05 the last log value is 1.094761 (the same under `method="GREE"`), the anytime-valid p-value 0.061984, and `(rejection_time, n_hits)` is `(None, 6)`; a loss of 1 against a VaR of 2 for 30 days never rejects (`None`) and a loss of 3 against 2 rejects on day `6`.

### `riskvalidation.validation.sequential.e_backtest.e_backtest_es`

```python
def e_backtest_es(loss: object, var: object, es: object, alpha: float, *, alpha_level: float = 0.05, method: str = "GREM", solver: str = "taylor", gamma: float = 0.5, window: int | None = None) -> EBacktestResult: ...
```

The e-backtest of an expected-shortfall forecast and its VaR forecast (Wang, Wang and Ziegel 2022, Theorem 1): the e-process of the e-statistic of the equation below with the betting process
`method`. The report states the statistic as `eq:mk-ebt-es` of the subsubsection "The published e-backtests of value at risk and expected shortfall" of `11-market.tex`; a 0/0 is 1 and a 1/0 is infinite:

```math
e^{\mathrm{ES}}_t=\frac{(\ell_t-\mathrm{VaR}_t)_{+}}{\alpha\,(\mathrm{ES}_t-\mathrm{VaR}_t)}
```

Symbols and their parameters: $`\ell_t`$ is `loss[t - 1]`, $`\mathrm{VaR}_t`$ is `var[t - 1]`, $`\mathrm{ES}_t`$ is `es[t - 1]`, $`\alpha`$ is `alpha`; the result is an `EBacktestResult` whose
`e_statistic` holds $`e^{\mathrm{ES}}_t`$.

- Registry: test id `sequential.e_backtest_es`; policy key `sequential.e_backtest_es`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for it, so a result read through `to_test_result` is red when the monitor rejected, green when it did not and `not_evaluated` for an empty series; the larger the e-process above its threshold, the worse (the ES is below the truth).
- Units: `loss`, `var` and `es` in the same currency unit; `es` never below `var`; the other parameters as `e_backtest_var`.
- Invariants: `ValueError` `es must not be below var: an ES forecast below the VaR forecast of the same level is invalid`; `ValueError` `loss, var, es must have the same length`; the checks of `e_backtest_var`; the largest e-statistic of the test case equals `(3 - 2) / (0.05 (3.5 - 2))` by the equation.
- Golden: on the 60 days above with an ES forecast of 3.5 the last log value is 0.298680 and the largest e-statistic 13.333333; the rejection time is `None`; `to_test_result().test_id` is `sequential.e_backtest_es`.

## Module `riskvalidation/validation/sequential/battery.py`

A battery of e-processes: several monitors read as one anytime-valid verdict. The name below is re-exported by the package `riskvalidation.validation.sequential`.

### `riskvalidation.validation.sequential.battery.eprocess_battery`

```python
def eprocess_battery(components: Mapping[str, EProcessResult], *, combine: str = "average", alpha_level: float | None = None) -> EProcessResult: ...
```

Combines named e-processes that cover the same steps into one: the mean (`average`, an e-process whatever the dependence between the components) or the product (`product`, an e-process when the
components are independent given the past). The null of the battery is the intersection of the component nulls, a rejection says that at least one fails, and `extras["components"]` holds each
component's name, final `E`, supremum and first crossing. The report names the battery in the paragraph after the second display equation of the subsection "E-process sequential monitors for calibration and back-tests" of `17-proposed.tex`, with the average and the product of
that equation for the grades; the page states the formula of the code:

```math
E^{\mathrm{avg}}_t=\frac1K\sum_{k=1}^{K}E^{(k)}_t,\qquad E^{\mathrm{prod}}_t=\prod_{k=1}^{K}E^{(k)}_t
```

Symbols and their parameters: $`E^{(k)}_t`$ is the e-process of component `k` of `components`, $`K`$ their number, `combine` chooses the form; `alpha_level` defaults to the first component's.

- Registry: test id `sequential.battery`; policy key `sequential.battery`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for it, so a result read through `to_test_result` is red when the monitor rejected, green when it did not and `not_evaluated` for an empty series; the larger the e-process above its threshold, the worse (at least one component null fails).
- Units: components as `EProcessResult`; dimensionless.
- Invariants: `ValueError` `a battery needs at least one component`; `ValueError` `combine must be 'average' or 'product', got 'x'`; `TypeError` `component 'a' must be an EProcessResult, got int`; `ValueError` `the components must cover the same steps, got lengths [30, 60]`; the mean of the components is checked by a direct mean of the exponentials.
- Golden: the rate monitor (`var_hit_eprocess` with `direction="upper"`) and the clustering monitor on six hits in a row on days 11 to 16 of 60 at `alpha` 0.05 give a battery with last log value 9.823024 by the mean, 10.844563 by `combine="product"`, rejection time `13` and component names `['cluster', 'rate']`.

## Module `riskvalidation/validation/sequential/pd_grades.py`

Anytime-valid monitor of defaults against the predicted PD of each rating grade. At each step `t` grade `g` holds `n_{t,g}` obligors of which `d_{t,g}` default; the null is that the defaults of a step
are Binomial(`n_{t,g}`, `p_g`), the alternative a multiplicative miscalibration, the true PD `m * p_g`. The name below is re-exported by the package `riskvalidation.validation.sequential`.

### `riskvalidation.validation.sequential.pd_grades.pd_grade_eprocess`

```python
def pd_grade_eprocess(defaults: object, exposures: object, predicted_pd: object, *, alpha_level: float = 0.05, direction: str = "two-sided", multipliers: Sequence[float] | None = None, combine: str = "product", grades: Sequence[str] | None = None) -> GradeEProcessResult: ...
```

The e-process of observed defaults against the predicted PD of each grade, and the combined one. The monitor bets on the factor `m` by a mixture over a log-spaced grid (default 16 points from 1/4 to 4,
1 excluded) whose weights follow the Jeffreys prior of a binomial proportion, normalised; the weights use the mean predicted PD of the grade, fixed before any outcome. The grades combine by `product`
(an e-process when the defaults of the grades are independent given the past) or `average` (no independence assumption). The report states it as the second display equation of the subsection "E-process sequential
monitors for calibration and back-tests" of `17-proposed.tex`:

```math
E^{(g)}_t=\sum_{m\in\mathcal G}v_m\prod_{s\le t}\frac{(m p_g)^{D_{g,s}}(1-m p_g)^{n_{g,s}-D_{g,s}}}{p_g^{D_{g,s}}(1-p_g)^{n_{g,s}-D_{g,s}}},\qquad
E^{\mathrm{prod}}_t=\prod_{g}E^{(g)}_t,\quad E^{\mathrm{avg}}_t=\frac1G\sum_{g}E^{(g)}_t
```

Symbols and their parameters: $`D_{g,s}`$ is `defaults[s - 1][g]`, $`n_{g,s}`$ is `exposures[s - 1][g]`, $`p_g`$ is `predicted_pd` for grade `g`, $`\mathcal G`$ is `multipliers` (in
`extras["multipliers"]`), $`v_m\propto\sqrt{m p_g/(1-m p_g)}`$ normalised (in `extras["weights"]`), $`G`$ the number of grades. The result is a `GradeEProcessResult`.

- Registry: test id `sequential.pd_grades`; policy key `sequential.pd_grades`; decision `metric`; the packaged policy `riskvalidation-default 2026.10.1` holds no row for it, so a result read through `to_test_result` is red when the monitor rejected, green when it did not and `not_evaluated` for an empty series; the larger the e-process above its threshold, the worse (the true PD exceeds the predicted one with `direction="upper"`).
- Units: `defaults` and `exposures` arrays of whole numbers, shape (steps, grades), defaults at most the obligors; `predicted_pd` decimals strictly between 0 and 1, one per grade or one per step and grade; a step with no obligor in a grade contributes 1.
- Invariants: `ValueError` `predicted_pd must lie strictly between 0 and 1 for every grade`; `ValueError` `defaults (6, 2) and exposures (3, 2) must have the same shape`; `ValueError` `a grade has more defaults than obligors`; `ValueError` `predicted_pd must hold one PD per grade (2) or one per step and grade (6, 2), got shape (1,)`; `ValueError` `grades must name every column`; `ValueError` `combine must be 'product' or 'average', got 'x'`; `ValueError` `defaults must hold non-negative whole numbers`; the log of the combined path equals the sum of the grade paths (checked).
- Golden: for the defaults of grade A in six steps (2, 3, 3, 4, 3, 4 of 100 obligors) and none for grade B, with predicted PDs 0.01 and 0.02 and `direction="upper"`, the last combined log value is 3.580116 (7.556058 with `combine="average"`) and the rejection time is `6` (`4` with `average`); the weight of the first multiplier of grade A is 0.089885; the default grid has 16 multipliers and `grades=["A", "B"]` gives the labels, `(16, ('A', 'B'))`.

## Names this page does not show

The page shows the names the pipeline uses; it shows no other name, and each name below is public in a module this page covers, or is a module of the four packages, with the reason it has no section.
A name here is not a promise of stability: a case that begins to use one gets a section in a minor version of this contract.

Public names of the shown modules that the pipeline does not use (listed by module, not shown):

- `riskvalidation.core.policy`: `Policy`, `Threshold`, `load_policy`, `packaged_labels`, `packaged_policy` and `policy_from_mapping` build and load other policies than the packaged one; the pipeline reads the packaged policy through `default_policy` only.
- `riskvalidation.core.registry`: `register` is the decorator the engine's tests use to enter the registry; the pipeline reads the registry through `spec` and `catalogue`.
- `riskvalidation.core.result`: `Light` is shown in the block of `TestResult`, where its five values are listed.
- `riskvalidation.generators._base`: `Check`, `GeneratorBase`, `bvn_equal`, `bvn_equal_excess`, `frozen_array`, `mean_check`, `proportion_check` and `variance_check` are the base class and the helpers of the generators' `verify`; the pipeline calls `draw` and `truth` of a concrete generator.
- `riskvalidation.generators.counts`: `default_correlation`, `feed_portfolio` and `joint_default_probability` are the closed forms and one more feed of the count generator; `truth()` returns the same quantities.
- `riskvalidation.generators.ratings`: `monotone_cells` and `neighbour` classify the cells of a migration matrix against the ECB null; `Migrations.truth()` returns the classification.
- `riskvalidation.generators.scores`: `binormal_auc` and `binormal_auc_variance` are the closed forms behind `BinormalScores.truth()`.
- `riskvalidation.generators.framingham`: `lda_auc` is the closed form behind `NestedLda.truth()`.
- `riskvalidation.generators.drift`: `population_psi` is the closed form behind `TwoSample.truth()`.
- `riskvalidation.generators.hits`: `EsLosses` and `PitSeries` are the generators of expected-shortfall losses and of probability-integral-transform series; the pipeline uses `VarHits` only.
- `riskvalidation.generators.size_studies`: `rejection_label` and `study` read the table of named studies (`STUDIES`, `RULES`); the pipeline reads a `Study` through the function `study`, whose result is the record shown, and runs it through `simulate_study`.
- `riskvalidation.harness.exact`: `count_pmf` and `critical_count` are the two steps of `rejection_probability`.
- `riskvalidation.harness.run`: `light_not_green` and `p_below` build the rules `Rule` records; the golden of `Rule` calls both.
- `riskvalidation.validation.sequential.monitor`: `anytime_p_value` is the function behind the property of the same name of `EProcessResult`.
- `riskvalidation.validation.sequential.e_backtest`: `betting_process` gives the bets of an e-backtest, and `es_backtest_e_statistic` and `var_backtest_e_statistic` the e-statistics of the equations of that module; the pipeline reads them through `e_backtest_var` and `e_backtest_es`.

Modules of the four packages that no section covers:

- `riskvalidation.core.build`, `riskvalidation.core.deprecation`, `riskvalidation.core.hashing` and `riskvalidation.core.suite`: the engine's own build, deprecation, input-hash and suite machinery; the pipeline calls none of them.
- `riskvalidation.generators.credit`, `riskvalidation.generators.exceedances`, `riskvalidation.generators.montecarlo`, `riskvalidation.generators.pipelines` and `riskvalidation.generators.size_sharded`: generators and helpers the pipeline does not import.
- `riskvalidation.validation.sequential._core`: a private module of the monitors.
