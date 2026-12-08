# Engine transitions API contract: `engine-transitions-api` 1.0.1

Owner: E1-c2 (release 1.03.000, backlog BL-154: the engine packages built before the contract-first rule had no page). Implemented in `riskvalidation.transitions` (the modules `estimators`, `em`, `embedding`, `intervals`, `mobility`, `ttc` and `withdrawals`) and in `riskvalidation.validation.transitions` of the engine
repository CAOS_RiskValidation, release 1.5.1 (the release the product pins); called by the case C04 (the modules `c04_agency.py`, `c04_bounds.py`, `c04_correlation.py`, `c04_families.py`, `c04_parity.py`, `c04_published.py` and `c04_transitions.py` of `data-pipeline/pipeline/cases/`). The tests of this side are in
`tests/contracts_w1/test_w1_transitions_contract.py`: every name below has a section; every signature is the engine's (the signature guard `tests/contracts/test_engine_pages_signatures.py`); every golden recomputes through the pinned engine from the inputs the test writes; every refusal an Invariants
line states is raised with the text the code raises. Changing a signature, a unit or a golden value is a breaking change (a new major version of this contract). The names below are the 24 the pipeline uses from these eight modules; the other public names of the modules are listed, with the reason they have no section, in the
last section of this page. The package `riskvalidation.transitions` re-exports nothing (its `__all__` lists the seven module names): the pipeline imports every name from its defining module.

Sources: the engine's own code and docstrings at the pinned release (a module and a symbol are cited, never a line); the tests of the engine at that release for the published reference of each function; Anderson and Goodman (1957), doi:10.1214/aoms/1177707039; Schuermann and Hanson (2004), Estimating probabilities of default,
FRBNY Staff Report 190 (published as Hanson and Schuermann 2006, Journal of Banking and Finance 30(8), 2281-2301); Lando and Skodeberg (2002), doi:10.1016/S0378-4266(01)00228-X; Aalen and Johansen (1978); Bladt and Sorensen (2005), JRSS B 67(3), 395-410; Smith and dos Reis (2018), arXiv 1702.08867;
Israel, Rosenthal and Wei (2001), doi:10.1111/1467-9965.00114; Jarrow, Lando and Turnbull (1997); Agresti and Coull (1998); Miao and Gastwirth (2004); Brown, Cai and DasGupta (2001), doi:10.1214/ss/1009213286; Christensen, Hansen and Lando (2004), doi:10.1016/j.jbankfin.2004.06.003; Jafry and Schuermann (2004),
doi:10.1016/j.jbankfin.2004.06.004; Engelmann (2024), arXiv 2401.08892v1; Manski (1989), doi:10.2307/145818; Cro et al. (2020), doi:10.1002/sim.8569; dos Reis, Pfeuffer and Smith (2020), arXiv 1809.09889; EBA/GL/2017/16 paragraph 76.

Where the mathematics is derived. The display equations of this page are transcribed, with the report's own symbols, from the technical report of this repository (`manuscripts/contraste-technical-report/sections/`): the estimators, the generators, the embedding problem and the EM iteration from `07-ratings.tex`,
the section "Methods: rating scales, calibration and rating transitions", subsection "Transition estimators: cohort, duration, Aalen--Johansen, generators and EM" (its paragraphs "The cohort estimator", "The duration estimator and Aalen--Johansen", "From a matrix to a generator" and "The portfolio a matrix implies"); the
Jeffreys interval, the Agresti-Coull interval and the effective number of obligors from the paragraph "The long-run PD of a grade" of the same section; the withdrawal family, the tipping odds ratio and the anchor from `17-proposed.tex`, the subsection "An anchored tipping-point default probability under informative
rating withdrawals". The report states no equation for the mobility indices, for the Wald interval, for the percentile bootstrap, for the exact coverage and the overlap of intervals, nor for the four transition tests of the validation module (the chapter `16-validation-tests.tex` lists them without a formula): for those the
section states the formula the code implements, read in the module, and says the report has none. Each equation stands in the section of the function that implements it, introduced by what it computes and followed by the mapping from its symbols to the parameters and returns of that function. The report's macros are
written out (`\E` is `\mathbb{E}`).

The engine computes; it states no compliance claim. The lights below are the lights of a packaged policy, a policy choice and not a regulation. Every golden value is computed by calling the function on the inputs its line states and shown to the decimals its tolerance allows; where a published worked example
exists it is the golden and its table is named (Schuermann and Hanson 2004 Table 5; Israel, Rosenthal and Wei 2001 section 4; Engelmann 2024 section 4); a value this page could not verify by a call or by reading the code is marked `[untested]` (none is).

## Conventions (all functions)

- **States and counts.** States are ordered best to worst, default is last (index `-1`) and absorbing; a withdrawal is never a grade. A **count matrix** is square, rows the state at the start of a period and columns the state at its end, of non-negative counts of ratings; `withdrawn` is one count per start state, the ratings of that state
  withdrawn by the end. A **segment table** (`paths`) is a mapping of five equal-length columns, one row per stay of an obligor in a state: `obligor` (an identifier), `start` and `stop` (times in one unit, years in the case C04; `stop >= start`), `state` (the integer state of the stay) and `to`, the state entered at `stop`,
  or `CENSORED_END` (-1, the observation ended) or `WITHDRAWN` (-2) of `riskvalidation.transitions.estimators`; a stay in the default state is a row like any other.
- **Rates and probabilities.** A transition matrix `P` has non-negative entries and rows summing to 1 (within `1e-3` where a function says so: a printed matrix rounds); a generator `Q` has non-negative off-diagonal entries and rows summing to 0 and gives `P(t) = exp(tQ)`; a PD is a probability per period; a level is a decimal (a level of 95% is `0.95`).
- A function that draws takes an integer `seed` and uses `numpy.random.default_rng(seed)`: the same `seed`, inputs and `n_boot` give the same draw, and another seed another one. No function reads global state, the clock or the environment. Only `pd_bootstrap` draws; every other function of this page is deterministic.
- A function returning a `dict` returns a new dictionary with the keys its section lists and never mutates its input; a key `reference` carries the paper and the equations the function implements. Arrays are `numpy.ndarray` of `float64`; a function taking a matrix takes a list of lists or an array.
- A registered test returns one `TestResult` of `riskvalidation.core.result` (a frozen dataclass), serialised by `TestResult.to_dict()` into a row that validates against `common/test-result` (the schema `docs/contracts/schemas/common/test-result.schema.json`): `test_id`, `model_id`, `segment`, `statistic`,
  `p_value`, `metric`, `h0`, `alternative`, `policy_version`, `alpha_amber`, `alpha_red`, `light`, `n`, `n_events`, `inputs_hash`, `reference`, `notes`, `extras`. A non-finite number becomes `null` in the row.
- The light of a registered test is decided by the policy, never by the test: the packaged policy is `riskvalidation-default 2026.10.1` (`riskvalidation.core.policy.default_policy()`). Its rows for the three tests of this page are of kind `p_value` with `alpha_amber` 0.05 and `alpha_red` 0.01: **red when p < 0.01, amber when p < 0.05, green
  otherwise; a small p-value is the bad direction** (the null hypothesis is rejected). A test whose statistic is undefined for the sample returns `light` `not_evaluated`, `statistic` NaN (`null` in the row) and the reason in `notes`; it never returns a placeholder number. The registered test id is also its policy key.
- Tolerance: every golden states its own decimals; a golden shown to six decimals holds to `5e-7`, a printed table value to half a unit of its printed decimal.
- A statement that depends on a data file under the data root says so: the two published examples that start from a paper (Israel, Rosenthal and Wei 2001 and Engelmann 2024) read the paper from `RISKVALIDATION_DATA` (`israel-rosenthal-wei-2001/wei.pdf`, `engelmann-2024/2401.08892v1.pdf`, third-party documents, never committed); the test
  that starts from one skips with that reason when the file is absent, and every other golden of this page is computed on small inputs the test writes.
- Optional extras: none of the functions of this page needs an optional extra of the engine; they need `numpy` and `scipy` only. `pd_bootstrap` with `method="parametric"` draws its histories through `riskvalidation.generators.paths.RatingPaths`, a package this page does not govern.

## Inputs the goldens start from

The test writes these inputs; a Golden line names them.

```python
C4 = [[80, 15, 4, 1], [10, 70, 15, 5], [2, 18, 70, 10], [0, 0, 0, 0]]    # a cohort: three grades and default, best first
W4 = [5, 10, 5, 0]                                                       # the ratings of each start state withdrawn by the end
C4B = [[60, 25, 10, 5], [8, 62, 20, 10], [3, 12, 75, 10], [0, 0, 0, 0]]   # a second period
W4B = [2, 4, 6, 0]
P4 = [[0.80, 0.15, 0.04, 0.01], [0.10, 0.70, 0.15, 0.05], [0.02, 0.18, 0.70, 0.10], [0, 0, 0, 1]]   # cohort(C4, W4)["matrix"]
P0 = [[0.90, 0.10, 0.00], [0.05, 0.90, 0.05], [0, 0, 1]]                 # the zero cell (0, 2) is reachable through grade 1
T3 = [[0.89, 0.10, 0.01], [0.20, 0.75, 0.05], [0, 0, 1]]                 # two grades and default
O2 = [0.7, 0.3]                                                          # origination shares of the two grades
PATHS = {"obligor": [1, 1, 2, 2, 3, 4, 5, 5, 5, 6], "start": [0, 2, 0, 3, 0, 0, 0, 1, 3, 0], "stop": [2, 5, 3, 4, 4, 5, 1, 3, 5, 5],
         "state": [0, 1, 0, 1, 0, 0, 0, 1, 0, 1], "to": [1, -1, 1, 2, -2, -1, 1, 0, -1, -1]}                    # six obligors, states 0, 1 and default 2
STEPS = [{"counts": [[80, 15, 5], [10, 70, 20], [0, 0, 0]], "dt": 1.0}, {"counts": [[70, 20, 10], [12, 68, 20], [0, 0, 0]], "dt": 1.0}]
PERIODS = [[[80, 15, 5], [10, 70, 20], [0, 0, 1]], [[70, 20, 10], [12, 68, 20], [0, 0, 1]], [[60, 25, 15], [8, 72, 20], [0, 0, 1]]]
COUNTS3 = [[80, 15, 5], [10, 70, 20], [0, 0, 1]]
REF = [[0.7, 0.2, 0.1], [0.15, 0.65, 0.2], [0, 0, 1]]
REF_IMPOSSIBLE = [[0.7, 0.3, 0.0], [0.15, 0.65, 0.2], [0, 0, 1]]
```

`T10` is `PATHS` repeated ten times with the obligor numbers offset by 10 each time (sixty obligors); `MOMENTUM` is a segment table of thirty-two obligors in grades 0 and 1 and default 2, eight of each of four kinds (entered grade 1 at the start and defaulted at `4 + 0.1 i`; entered grade 1 at the start and was censored at 5; started in grade 0, moved down to grade 1 at
`1 + 0.05 i` and defaulted at `2 + 0.1 i`; started in grade 0, moved down at 1 and was censored at 5), written by the test; `SEVEN_NOTCH` is the seven-grade matrix whose grades each keep 0.9 and move the other 0.1 one notch (the last grade back one notch) and `SEVEN_SPREAD` the one that spreads the 0.1 evenly over the other six grades.

## How the documents use the engine

| Case module (consumer) | Functions of this page it calls |
|---|---|
| C04 agency matrices (`c04_agency.py`) | `estimators.cohort`, `pooled_cohort`; `em.em_generator`; `embedding.embedding_diagnostics`, `generator`, `is_generator`, `l1_distance`; `intervals.pd_wald`, `pd_agresti_coull`, `pd_jeffreys`; `mobility.svd_mobility`, `trace_mobility`; `transitions.rating_time_homogeneity`, `rating_matrix_reference` |
| C04 known-truth families (`c04_families.py`) | `estimators.cohort`, `pooled_cohort`, `duration_generator`; `em.em_generator`; `embedding.generator`; `intervals.pd_wald`, `pd_agresti_coull`, `pd_jeffreys`, `pd_bootstrap`, `exact_coverage`, `overlap_probability`; `transitions.rating_momentum` |
| C04 published matrices (`c04_published.py`) | `embedding.embedding_diagnostics`, `generator`, `l1_distance`, `log_series`; `intervals.pd_wald`, `pd_agresti_coull`; `ttc.ttc_portfolio`, `project` |
| C04 parity with the independent package (`c04_parity.py`) | `intervals.pd_wald`, `pd_agresti_coull`, `pd_jeffreys`; `ttc.propagation_matrix`, `project` |
| C04 correlation (`c04_correlation.py`) | `intervals.pd_wald`, `pd_agresti_coull` |
| C04 through-the-cycle portfolio (`c04_transitions.py`) | `ttc.ttc_portfolio` |
| C04 withdrawal bounds (`c04_bounds.py`) | `intervals.pd_jeffreys`, `withdrawals.withdrawal_bounds` |

## Module `riskvalidation/transitions/estimators.py`

The matrix estimators: the cohort estimator of one period and of the periods pooled (Anderson and Goodman 1957, equations 2.8 and 2.9) and the duration estimator of a generator from continuously observed paths (Lando and Skodeberg 2002). The module is shown by the package `riskvalidation.transitions`, which does not re-export
these names; the pipeline imports them from `riskvalidation.transitions.estimators`. The module also defines the two sentinels of the segment table, `CENSORED_END = -1` and `WITHDRAWN = -2`, and the Aalen-Johansen estimator `aalen_johansen`, which the pipeline does not call (last section).

### `riskvalidation.transitions.estimators.cohort`

```python
def cohort(counts: Sequence[Sequence[float]], withdrawn: Sequence[float] | None = None, *, treatment: str = 'exclude', default_state: int | None = -1) -> dict[str, Any]: ...
```

The cohort transition matrix of one period (the report's paragraph "The cohort estimator"): with $`n_{ij}`$ the ratings that moved from state $`i`$ to state $`j`$ and the withdrawn ratings removed (the industry standard, Schuermann and Hanson 2004 footnote 4: the same as distributing them over the states in proportion to their values),

```math
\hat p_{ij}=\frac{n_{ij}}{n_i},\qquad n_i=\sum_{k}n_{ik},\qquad \sum_{j}\hat p_{ij}=1
```

with `treatment="state"` the withdrawn $`w_i`$ stay in the denominator as a last, absorbing column and row,

```math
\hat p_{ij}=\frac{n_{ij}}{n_i+w_i},\qquad \hat p_{i,m+1}=\frac{w_i}{n_i+w_i},\qquad \hat p_{m+1,m+1}=1
```

and the withdrawn share of a start state is $`s_i=w_i/(n_i+w_i)`$. Symbols and their parameters: $`n_{ij}`$ is `counts[i][j]`, $`w_i`$ is `withdrawn[i]` (zero when omitted), $`m`$ the number of states, $`\hat p_{ij}`$ is `matrix[i][j]`, $`n_i`$ is `row_sizes[i]` (with `treatment="state"`, $`n_i+w_i`$) and $`s_i`$ is `withdrawn_share[i]`. The default row is replaced by the unit vector.

- Units: `counts` and `withdrawn` counts of ratings (non-negative, finite); `matrix` probabilities per period, `(m, m)` (with `treatment="state"`, `(m + 1, m + 1)`); `default_state` the index of the absorbing state (`-1` the last, `None` none). Returns `matrix`, `row_sizes`, `counts` (the table used, with the withdrawn column when `treatment="state"`), `withdrawn`, `withdrawn_share`, `treatment`, `default_state` (a non-negative index), `empty_rows` (the start states with no ratings) and `reference`.
- Invariants: each row of `matrix` sums to 1 except a row with no ratings, which is NaN and listed in `empty_rows`; the default row is the unit vector whatever a source reports after default (reinstatements); `treatment` `state` keeps them as a last absorbing column and its renormalised first `m` columns equal the `exclude` rows; `ValueError` `counts must be a matrix, got shape (n,)`, `ValueError` `counts must be finite and non-negative`, `ValueError` `counts must be square, got shape (2, 3)`, `ValueError` `withdrawn must be 3 non-negative numbers` (the count is the number of states), `ValueError` `treatment must be 'exclude' or 'state'`.
- Golden: `cohort(C4, W4)`: `matrix[0][0] = 0.800000`, `matrix[2][1] = 0.180000`, `row_sizes[0] = 100.000000`, `withdrawn_share[1] = 0.090909`; with `treatment="state"`: `matrix[0][0] = 0.761905`, `matrix[0][4] = 0.047619`, `row_sizes[0] = 105.000000`; the default row reported with a reinstatement, `cohort([[90, 8, 2], [5, 80, 15], [3, 1, 0]], [10, 20, 0])`, gives `matrix[2][2] = 1.000000`; a start state with no ratings, `cohort([[0, 0, 0], [5, 80, 15], [0, 0, 1]])`, has `empty_rows` `[0]`, shown here as the index `empty_rows` 0.

### `riskvalidation.transitions.estimators.pooled_cohort`

```python
def pooled_cohort(counts_by_period: Sequence[Sequence[Sequence[float]]], withdrawn_by_period: Sequence[Sequence[float]] | None = None, *, treatment: str = 'exclude', default_state: int | None = -1) -> dict[str, Any]: ...
```

Anderson and Goodman's stationary estimator (equation 2.8): the periods' count tables are added and each row normalised, the second form of the report's equation of the paragraph "The cohort estimator":

```math
\hat p_{ij}=\frac{\sum_{t}n_{ij}(t)}{\sum_{t}\sum_{k}n_{ik}(t)}
```

Symbols and their parameters: $`n_{ij}(t)`$ is `counts_by_period[t][i][j]`, the withdrawn counts of the periods are added likewise (`withdrawn_by_period`) and treated as in `cohort`, $`\hat p_{ij}`$ is `matrix[i][j]`; the result has the keys of `cohort` and `periods`, the number of periods.

- Units: tables of the units of `cohort`, one per period, all of one shape; the result as in `cohort`.
- Invariants: the result equals `cohort` of the summed tables (and summed withdrawals); `periods` is the number of tables; `ValueError` `at least one period is needed`, `ValueError` `every period's table must have the same shape`, `ValueError` `one withdrawals vector per period`, and the refusals of `cohort` for a table that is not a non-negative square matrix.
- Golden: `pooled_cohort([[[50, 5, 1], [2, 40, 8], [0, 0, 1]], [[40, 3, 1], [3, 40, 7], [0, 0, 1]]])` has `matrix[0][1] = 0.080000` (Anderson and Goodman's pooling: 90, 8 and 2 of 100); `pooled_cohort([C4, C4B], [W4, W4B])` has `matrix[0][0] = 0.700000`, `matrix[1][2] = 0.175000` and `periods` 2.

### `riskvalidation.transitions.estimators.duration_generator`

```python
def duration_generator(paths: Mapping[str, Any], n_states: int, *, default_state: int | None = -1) -> dict[str, Any]: ...
```

The maximum likelihood generator of a time-homogeneous chain observed continuously (Lando and Skodeberg 2002; the report's paragraph "The duration estimator and Aalen--Johansen"): with $`K_{ij}`$ the jumps from $`i`$ to $`j`$ and $`S_i`$ the time spent in $`i`$,

```math
\hat q_{ij}=\frac{K_{ij}}{S_i}\quad(j\ne i),\qquad \hat q_{ii}=-\sum_{j\ne i}\hat q_{ij},\qquad P(t)=\exp(t\hat Q)
```

Symbols and their parameters: $`K_{ij}`$ is `jumps[i][j]` (the rows of `paths` with `to >= 0`), $`S_i`$ is `holding[i]` (the sum of `stop - start` of the stays in state $`i`$, including those that end censored or withdrawn), $`\hat Q`$ is `generator`; `n_states` is $`m`$ and the default row of `generator` is zero.

- Units: times of `paths` in one unit (years in the case C04), so a rate is per that unit; `jumps` counts; `holding` time. Returns `generator`, `jumps`, `holding`, `unobserved` (the states other than default never occupied, whose row is zero: no information) and `reference`.
- Invariants: the rows of `generator` sum to 0 and its off-diagonal entries are non-negative; a withdrawn or censored stay adds its time and no jump; `ValueError` `every column of the segment table must have the same length`, `ValueError` `a segment stops before it starts`, `KeyError` `to` (a column of the five is missing).
- Golden: `duration_generator(PATHS, 3)`: `generator[0][1] = 0.176471` (3 jumps in 17 years), `generator[0][0] = -0.176471`, `generator[1][2] = 0.090909`, `jumps[0][1]` is the count `jumps` 3, `holding[0]` is `holding` 17 and `holding[1]` is `holding` 11; with four states, `duration_generator(PATHS, 4)` lists the state never occupied, `unobserved` 2.

## Module `riskvalidation/transitions/em.py`

The maximum likelihood generator of a chain observed only at fixed dates (snapshot counts), by expectation maximisation (Bladt and Sorensen 2005, as presented with closed-form expectations by Smith and dos Reis 2018).

### `riskvalidation.transitions.em.em_generator`

```python
def em_generator(steps: Sequence[dict[str, Any]], *, q0: np.ndarray | None = None, tol: float = 1e-09, max_iter: int = 2000, default_state: int = -1) -> dict[str, Any]: ...
```

The M-step of the report's EM iteration (the paragraph "From a matrix to a generator" and its algorithm), with the expectations in closed form by Van Loan's block exponentials, for a step of length $`\Delta`$ from state $`a`$ to state $`b`$:

```math
q'_{ij}=\frac{\mathbb{E}_Q[K_{ij}\mid y]}{\mathbb{E}_Q[S_i\mid y]},\qquad
\mathbb{E}[K_{ij}\mid a\to b]=\frac{\big(e^{C_\gamma^{(ij)}\Delta}\big)_{a,\,h+b}}{\big(e^{Q\Delta}\big)_{ab}},\qquad
\mathbb{E}[S_{i}\mid a\to b]=\frac{\big(e^{C_\phi^{(i)}\Delta}\big)_{a,\,h+b}}{\big(e^{Q\Delta}\big)_{ab}}
```

with $`C_\gamma^{(ij)}=\begin{pmatrix}Q&q_{ij}e_ie_j^{\top}\\0&Q\end{pmatrix}`$ and $`C_\phi^{(i)}=\begin{pmatrix}Q&e_ie_i^{\top}\\0&Q\end{pmatrix}`$, the expectations summed over the steps weighted by the counts $`n_{ab}`$, and the log-likelihood of the snapshots $`\ell(Q)=\sum n_{ab}\log (e^{Q\Delta})_{ab}`$ recorded at every iteration. Symbols and their parameters: $`n_{ab}`$ is `steps[s]["counts"][a][b]`, $`\Delta`$ is `steps[s]["dt"]` (default 1.0), $`h`$ the number of states, $`Q`$ the iterate, $`q'_{ij}`$ the next one, $`\ell`$ is the entries of `loglik`, $`\mathbb{E}[K_{ij}]`$ and $`\mathbb{E}[S_i]`$ of the last E-step are `expected_jumps` and `expected_holding`; the start `q0` defaults to every move from a non-default state at rate $`0.05/(h-1)`$ plus the cohort rates of the pooled one-step matrix (an entry that starts at 0 stays at 0).

- Units: `steps` a non-empty sequence of `{"counts": m x m, "dt": length}` (counts of ratings, `dt` in years); `tol` the relative change of the log-likelihood that stops the iteration, `max_iter` the cap. Returns `generator`, `loglik` (one value per iteration), `expected_jumps`, `expected_holding`, `iterations`, `converged` and `reference`.
- Invariants: the log-likelihood does not decrease from one iteration to the next; the rows of `generator` sum to 0, its default row is zero; steps of one length are added before the E-step (the E-step is linear in the counts); `converged` is `True` when the relative change fell below `tol` within `max_iter`; `ValueError` `at least one step is needed`, `ValueError` `every step needs an m x m non-negative count matrix and a positive dt`, `KeyError` `counts` (a step without its counts).
- Golden: `em_generator(STEPS)`: `generator[0][1] = 0.246275`, `generator[1][2] = 0.235737`, `generator[0][0] = -0.306106`, `iterations` 13, `converged` `True`, the log-likelihood of the first iteration `-308.914733` and of the last `-307.154597`.

## Module `riskvalidation/transitions/embedding.py`

The embedding problem: is a one-year transition matrix the exponential of a generator, and which generator to use when it is not (Israel, Rosenthal and Wei 2001). The module also holds the building blocks the pipeline calls through `generator` and `embedding_diagnostics`, listed in the last section.

### `riskvalidation.transitions.embedding.log_series`

```python
def log_series(p: Sequence[Sequence[float]], *, tol: float = 1e-14, max_terms: int = 2000) -> dict[str, Any]: ...
```

Theorem 1's series for $`\log P`$ (the report's paragraph "From a matrix to a generator"), summed until a term's largest entry falls below `tol`; it converges when $`S\lt 1`$:

```math
\tilde Q=(P-I)-\frac{(P-I)^2}{2}+\frac{(P-I)^3}{3}-\cdots,\qquad S=\max\{(a-1)^2+b^2:\ a+bi\ \text{an eigenvalue of }P\}
```

Symbols and their parameters: $`P`$ is `p`, $`\tilde Q`$ is `generator`, $`S`$ is `S`; `terms` is the number of terms summed, `converged` whether the last term fell below `tol`, `distance_to_logm` the largest entry of the difference to `scipy.linalg.logm` (None when the series did not converge) and `reference`.

- Units: `p` a row-stochastic matrix (rows sum to 1 within `1e-3`); `generator` a matrix of rates per period; `S` dimensionless.
- Invariants: when `converged`, the exponential of `generator` is the input matrix (to `1e-12` for `S < 1`) and its rows sum to 0, but its off-diagonal entries may be negative (use `generator` or `embedding_diagnostics`); a series that does not converge within `max_terms` returns `converged` `False`; `ValueError` `a transition matrix must be square, got shape`, `ValueError` `a transition matrix must be finite and non-negative`, `ValueError` `every row of a transition matrix must sum to 1`.
- Golden: `log_series(P4)`: `generator[0][1] = 0.198860`, `terms` 39, `S = 0.232102`; for the matrix with a reachable zero cell, `log_series(P0)` has the negative entry `generator[0][2] = -0.002884`.

### `riskvalidation.transitions.embedding.embedding_diagnostics`

```python
def embedding_diagnostics(p: Sequence[Sequence[float]], *, tol: float = 1e-12) -> dict[str, Any]: ...
```

What can be said of the embeddability of $`P`$: Theorem 1's $`S`$, the three conditions of Theorem 3 under which no exact generator exists, the negative off-diagonal entries of the log series (negative below `-tol`) and Lemma 1's monotonicity (the report's paragraph "From a matrix to a generator" states the conditions in words):

```math
\det P\le 0,\qquad \det P\gt\prod_i p_{ii},\qquad \exists\,i,j:\ j\text{ accessible from }i\text{ and }p_{ij}=0;\qquad \sum_{j\ge k}p_{ij}\ \text{nondecreasing in }i\ \ \text{for every }k
```

Symbols and their parameters: `theorem3_a`, `theorem3_b` and `theorem3_c` are the three conditions in order (`theorem3_c` lists the pairs `(i, j)`), `det` is $`\det P`$, `prod_diagonal` is $`\prod_i p_{ii}`$, `exact_generator_excluded` is their disjunction, `stochastically_monotone` is the last condition and `monotonicity_violations` lists each `(row, next_row, column, tail, next_tail)` where the tail sum falls; `S`, `series_converges`, `all_diagonal_above_half` (Theorem 2's sufficient condition), `series_negative_off_diagonal` (a list of `(i, j, value)`) and `reference` complete the keys.

- Units: `p` as in `log_series`; flags booleans, `det` and `prod_diagonal` dimensionless.
- Invariants: `exact_generator_excluded` is true when any of the three conditions holds, and then no exact generator exists; a matrix that is not excluded can still have a log series with negative entries; the diagonal-dominance flag is a sufficient, not a necessary, condition; `ValueError` `a transition matrix must be square, got shape`, `ValueError` `a transition matrix must be finite and non-negative`, `ValueError` `every row of a transition matrix must sum to 1`.
- Golden: `embedding_diagnostics(P4)`: `S = 0.232102`, `det = 0.360510`, `prod_diagonal = 0.392000`, `exact_generator_excluded` `False`; `embedding_diagnostics(P0)`: `S = 0.029142`, `theorem3_c` `[(0, 2)]`, `exact_generator_excluded` `True`, `series_negative_off_diagonal` `[(0, 2, -0.00288408452062909)]`, `stochastically_monotone` `True`; for `[[0.8, 0.10, 0.10], [0.10, 0.85, 0.05], [0, 0, 1]]` the first violation is in `row` 0 (column 2, tail 0.1 against 0.05).

### `riskvalidation.transitions.embedding.generator`

```python
def generator(p: Sequence[Sequence[float]], *, method: str = 'weighted') -> dict[str, Any]: ...
```

A generator for $`P`$ by `method`, with its validity and its distance to $`P`$: `"series"` is $`\tilde Q`$ of `log_series` (possibly not a generator); `"diagonal"` is Israel, Rosenthal and Wei's equation (2), `"weighted"` their equation (2') and `"jlt"` the approximation of Jarrow, Lando and Turnbull, equation (3), which assumes at most one move a year (the report's paragraph "From a matrix to a generator"):

```math
q_{ij}=\max(\tilde q_{ij},0),\qquad q_{ii}=\tilde q_{ii}+\sum_{j\ne i}\min(\tilde q_{ij},0)\qquad(\text{diagonal})
```

```math
G_i=|\tilde q_{ii}|+\sum_{j\ne i}\max(\tilde q_{ij},0),\quad B_i=\sum_{j\ne i}\max(-\tilde q_{ij},0),\quad q_{ij}=\begin{cases}0&\tilde q_{ij}\lt 0,\ j\ne i\\ \tilde q_{ij}-B_i|\tilde q_{ij}|/G_i&\text{otherwise}\end{cases}\qquad(\text{weighted})
```

```math
q_{ii}=\log p_{ii},\qquad q_{ij}=\frac{p_{ij}\log p_{ii}}{p_{ii}-1}\quad(j\ne i)\qquad(\text{jlt})
```

Symbols and their parameters: $`\tilde q_{ij}`$ is the entry of `log_series(p)["generator"]`, $`p_{ij}`$ is `p`, $`q_{ij}`$ is `generator`; where $`G_i=0`$ the row keeps $`\tilde q_{ij}`$; an absorbing row ($`p_{ii}=1`$) stays 0 under `jlt`. The result carries `generator`, `method`, `valid` (the result passes `is_generator`), `l1_distance` ($`\sum_{ij}|P-\exp(Q)|_{ij}`$, `l1_distance` of this module) and `reference`.

- Units: `p` as in `log_series`; `generator` rates per period; `l1_distance` dimensionless.
- Invariants: `valid` is `is_generator` of `generator`; for the matrix of the golden both `diagonal` and `weighted` return a generator and `series` does not; the rows of every returned generator sum to 0; `ValueError` `method must be 'series', 'diagonal', 'weighted' or 'jlt'`, `ValueError` `the log series does not converge for this matrix (S >= 1)` (for the three series-based methods), `ValueError` `row 0 has p_ii = 0: the JLT approximation needs log(p_ii)`, and the refusals of `log_series` for a matrix that is not a row-stochastic square matrix (`every row of a transition matrix must sum to 1`).
- Golden: published, Israel, Rosenthal and Wei (2001) section 4, the L1 distances recomputed from the printed matrices (the paper read from `RISKVALIDATION_DATA`): Standard and Poor's 1999 matrix, diagonal adjustment 0.001096, weighted adjustment 0.001088, approximation 0.103516; Moody's matrix 0.001401, 0.001371 and 0.100047; the matrix of their Table 3, 0.002736 and 0.002686 (and 0.116900 for the printed approximate generator). Computed on `P0`: `generator(P0, method="diagonal")["l1_distance"] = 0.005616` and its `valid` `True`, `generator(P0)["l1_distance"] = 0.005546` with `generator[0][0] = -0.109880`, `generator(P0, method="jlt")["l1_distance"] = 0.015263`, `generator(P0, method="series")` has `valid` `False`; on `P4`, `generator(P4, method="jlt")["l1_distance"] = 0.155286`.

### `riskvalidation.transitions.embedding.is_generator`

```python
def is_generator(q: np.ndarray, *, tol: float = 1e-12) -> bool: ...
```

Whether $`Q`$ is a generator: non-negative off-diagonal entries (down to `-tol`) and rows summing to 0 (to `1e-9`):

```math
q_{ij}\ge -\mathrm{tol}\ \ (j\ne i),\qquad \Big|\sum_j q_{ij}\Big|\le 10^{-9}\ \ \text{for every } i
```

Symbols and their parameters: $`Q`$ is `q` and the result is the returned boolean. The report has no equation for this check.

- Units: `q` a square matrix of rates; the result a Python `bool`.
- Invariants: the answer is a function of the two conditions above and of nothing else; no refusal of its own (a non-square array raises the error of `numpy`, not a contract of this function).
- Golden: `is_generator(generator(P0)["generator"])` is `True`; `is_generator([[-0.1, 0.1], [0.2, -0.3]])` is `False` (the second row sums to -0.1); the series of `P0`, `is_generator(log_series(P0)["generator"])`, is `False`.

### `riskvalidation.transitions.embedding.l1_distance`

```python
def l1_distance(p: Sequence[Sequence[float]], q: np.ndarray, *, t: float = 1.0) -> float: ...
```

The distance Israel, Rosenthal and Wei report, the sum of the absolute entries of $`P-\exp(tQ)`$:

```math
d_{L1}(P,Q)=\sum_{i,j}\big|P-\exp(tQ)\big|_{ij}
```

Symbols and their parameters: $`P`$ is `p`, $`Q`$ is `q`, $`t`$ is `t` (the horizon, one year by default). The report states the distance in words (the paragraph "From a matrix to a generator").

- Units: `p` a matrix of probabilities, `q` a generator of the same size, `t` in the unit of the rates of `q`; the result dimensionless and non-negative.
- Invariants: zero when `q` is an exact generator of `p` at horizon `t` (to round-off); no refusal of its own (matrices of different sizes raise the error of `numpy`, not a contract of this function).
- Golden: `l1_distance(P4, jlt_generator(P4)) = 0.155286` (the approximation of Jarrow, Lando and Turnbull, `jlt` of `generator`); `l1_distance(P4, zeros((4, 4))) = 1.600000` (the sum of the absolute entries of `P4 - I`).

## Module `riskvalidation/transitions/intervals.py`

Confidence intervals for a PD by grade, from Schuermann and Hanson (2004): Wald, Agresti-Coull with the dependence correction, Jeffreys and the bootstrap, and two exact properties of the analytical intervals for a binomial count. The module also holds the dictionary `INTERVALS` (the three analytical intervals by name, `wald`, `agresti_coull` and `jeffreys`, that `exact_coverage` and `overlap_probability` enumerate) and the function `effective_n` of the dependence correction, listed in the last section. The three analytical functions take a count of defaults and a
number of obligors (or firm-years) as scalars or as arrays of grades and return, for scalars, floats and, for arrays, arrays: `method`, `estimate`, `lower`, `upper` (both clipped to `[0, 1]`), `length`, `n`, `n_effective`, `level` and `reference`.

### `riskvalidation.transitions.intervals.pd_wald`

```python
def pd_wald(defaults: Any, n: Any, *, level: float = 0.95, rho: float = 0.0, trials: Any = None) -> dict[str, Any]: ...
```

The Wald interval, equation (2.2) of Schuermann and Hanson, on $`D`$ defaults in $`N`$ firm-years or obligors, $`N`$ replaced by the effective number $`N^{\dagger}`$ of equation (3.4) when `rho` is above 0 (the report states $`N^{\dagger}`$ in the paragraph "The long-run PD of a grade" and has no equation for the Wald interval, which it replaces by the Jeffreys interval):

```math
\mathrm{CI}_W=\widehat{\mathrm{PD}}\pm\kappa\sqrt{\frac{\widehat{\mathrm{PD}}\,(1-\widehat{\mathrm{PD}})}{N^{\dagger}}},\qquad \widehat{\mathrm{PD}}=\frac{D}{N},\qquad N^{\dagger}=\Big[\frac1N+\frac{2}{N^{2}}\sum_{i\lt j}\sqrt{N_iN_j}\,\rho_{ij}\Big]^{-1}
```

Symbols and their parameters: $`D`$ is `defaults`, $`N`$ is `n`, $`\kappa`$ is the standard normal quantile of $`0.5+\text{level}/2`$, $`\rho_{ij}`$ is the single `rho` between every pair, $`N_i`$ is `trials[i]` (without `trials` each obligor is one trial and $`N^{\dagger}=N/(1+(N-1)\rho)`$), $`N^{\dagger}`$ is `n_effective`, $`\widehat{\mathrm{PD}}`$ is `estimate`; `rule_of_thumb` is whether $`\widehat{\mathrm{PD}}\,N\ge10`$.

- Units: counts of defaults and of obligors or firm-years; `level` and `rho` decimals; the bounds and `length` probabilities per period (the case C04 prints them in basis points); `trials` one obligor's number of trials each (a one-dimensional array summing to `n`, one grade at a time).
- Invariants: `estimate` is `D/N` and the interval is symmetric about it when it is not clipped; the interval is clipped to `[0, 1]` and collapses to `[0, 0]` at no default; Schuermann and Hanson note that the Wald interval is too tight when defaults are dependent, and the report replaces it by the Jeffreys interval; `ValueError` `an empty grade (n = 0) has no PD to bound`, `ValueError` `defaults must lie between 0 and n`, `ValueError` `defaults and n must be finite`, `ValueError` `level must lie in (0, 1)`, `ValueError` `rho must lie in [0, 1]`, `ValueError` `trials describe one grade's obligors: pass one grade at a time`, `ValueError` `trials must be one obligor's count each, summing to n`.
- Golden: published, Schuermann and Hanson (2004) Table 5, BB in 2002, 15 defaults among 531 obligors (the one count that gives every printed bound), in basis points: independent, `pd_wald(15, 531)` lower 141.56, upper 423.41, length 281.84; with a default correlation of 1%, `n_effective` 84.3, lower 0.00 and upper 636.20; with 2%, `n_effective` 45.8 and upper 762.45. Computed: `pd_wald(10, 100)` has `rule_of_thumb` `True` and `pd_wald(3, 100)` has `rule_of_thumb` `False`; `pd_wald(0, 100)["upper"] = 0.000000`.

### `riskvalidation.transitions.intervals.pd_agresti_coull`

```python
def pd_agresti_coull(defaults: Any, n: Any, *, level: float = 0.95, rho: float = 0.0, trials: Any = None) -> dict[str, Any]: ...
```

The Agresti-Coull interval, equations (3.2) to (3.4) of Schuermann and Hanson ("add two successes and two failures"), with the effective number of obligors when `rho` is above 0; the report names it as the second interval it reports and states $`N^{\dagger}`$ (the paragraph "The long-run PD of a grade"):

```math
\widetilde{\mathrm{PD}}=\frac{\widehat{\mathrm{PD}}\,N^{\dagger}+\kappa^{2}/2}{N^{\dagger}+\kappa^{2}},\qquad \mathrm{CI}_{AC}=\widetilde{\mathrm{PD}}\pm\kappa\sqrt{\frac{\widetilde{\mathrm{PD}}\,(1-\widetilde{\mathrm{PD}})}{N^{\dagger}+\kappa^{2}}}
```

Symbols and their parameters: the symbols of `pd_wald`; $`\widetilde{\mathrm{PD}}`$ is `estimate` (the centre of the interval), $`\widehat{\mathrm{PD}}=D/N`$ is `observed_rate`.

- Units: as `pd_wald`; `estimate` and `observed_rate` probabilities per period.
- Invariants: the centre is $`(\widehat{\mathrm{PD}}N^{\dagger}+\kappa^2/2)/(N^{\dagger}+\kappa^2)`$, above the observed rate for a rate below one half, so the interval has a positive upper bound at no default; clipped to `[0, 1]`; `ValueError` `an empty grade (n = 0) has no PD to bound`, `ValueError` `defaults must lie between 0 and n`, `ValueError` `level must lie in (0, 1)`, `ValueError` `rho must lie in [0, 1]`, and the refusals of `pd_wald` for `trials`.
- Golden: published, Schuermann and Hanson (2004) Table 5, 15 defaults among 531 obligors, basis points: independent, `pd_agresti_coull(15, 531)` lower 168.03, upper 464.71, length 296.68; with a correlation of 1% lower 38.25, upper 938.00 and length 899.75; with 2% upper 1332.56 (lower 0.00, length 1332.56). Computed: `pd_agresti_coull(15, 531)` has `observed_rate` 0.028249 and `estimate` 0.031637; `pd_agresti_coull(0, 100)["lower"] = 0.000000` (and a positive upper bound).

### `riskvalidation.transitions.intervals.pd_jeffreys`

```python
def pd_jeffreys(defaults: Any, n: Any, *, level: float = 0.95) -> dict[str, Any]: ...
```

The equal-tailed Jeffreys interval, the posterior interval under the prior $`\mathrm{Beta}(\tfrac12,\tfrac12)`$ (Brown, Cai and DasGupta 2001; the report's equation in the paragraph "The long-run PD of a grade"):

```math
\Big[\,B_{\alpha/2}\big(D+\tfrac12,\,N-D+\tfrac12\big),\; B_{1-\alpha/2}\big(D+\tfrac12,\,N-D+\tfrac12\big)\Big]
```

with the lower bound set to 0 when $`D=0`$ and the upper bound to 1 when $`D=N`$. Symbols and their parameters: $`D`$ is `defaults`, $`N`$ is `n`, $`\alpha=1-\text{level}`$, $`B_q`$ the $`q`$-quantile of the Beta distribution, the bounds are `lower` and `upper`; `estimate` is the observed rate $`D/N`$ and `n_effective` equals `n` (no dependence correction).

- Units: as `pd_wald` without `rho` and `trials`.
- Invariants: the lower bound is 0 at no default and the upper bound 1 at all defaults; the interval contains the observed rate; `ValueError` `an empty grade (n = 0) has no PD to bound`, `ValueError` `defaults must lie between 0 and n`, `ValueError` `defaults and n must be finite`, `ValueError` `level must lie in (0, 1)`.
- Golden: `pd_jeffreys(15, 531)`: `lower = 0.016605`, `upper = 0.045005`, `estimate = 0.028249`; no defaults, `pd_jeffreys(0, 100)`: `lower = 0.000000` and `upper = 0.024745` (the 0.975 quantile of $`\mathrm{Beta}(0.5, 100.5)`$); `pd_jeffreys([0, 3, 10], [100, 100, 10])["upper"][2] = 1.000000` (all defaults in the third grade).

### `riskvalidation.transitions.intervals.pd_bootstrap`

```python
def pd_bootstrap(paths: Mapping[str, Any], n_states: int, *, method: str = 'resample', horizon: float = 1.0, n_boot: int = 1000, level: float = 0.95, window: float | None = None, default_state: int = -1, seed: int = 0, keep: bool = False) -> dict[str, Any]: ...
```

Percentile intervals for the duration-based PD by grade at `horizon`, the default column of $`\exp(h\hat Q)`$ (the report has no equation for the percentile bootstrap; the code implements the formula below). `method="resample"` (Schuermann and Hanson section 2.3) draws the obligors' histories with replacement and re-estimates; `method="parametric"` (Christensen, Hansen and Lando 2004, as described there) simulates every obligor from the estimated generator, starting in its first observed state, over `window` (default: the latest `stop` of the table) and re-estimates, with default as the last state:

```math
\widehat{\mathrm{PD}}^{*}_{b}=\big(e^{h\hat Q^{*}_{b}}\big)_{\cdot,d},\qquad [\ell,u]=\Big[\mathrm{quantile}_{\alpha/2}\{\widehat{\mathrm{PD}}^{*}_{b}\},\ \mathrm{quantile}_{1-\alpha/2}\{\widehat{\mathrm{PD}}^{*}_{b}\}\Big],\qquad \mathrm{se}=\mathrm{sd}_{b}\big(\widehat{\mathrm{PD}}^{*}_{b}\big)
```

Symbols and their parameters: $`h`$ is `horizon`, $`d`$ is `default_state`, $`b=1,\dots,B`$ with $`B`$ = `n_boot`, $`\hat Q^{*}_{b}`$ the generator re-estimated on replicate $`b`$ by `duration_generator`, $`\alpha=1-\text{level}`$, $`\ell`$ is `lower`, $`u`$ is `upper`, `estimate` is $`(e^{h\hat Q})_{\cdot,d}`$ on the data, `se` is the sample standard deviation (`ddof=1`) of the replicates; the arrays hold one entry per grade below default (`grades`).

- Units: `paths` as `duration_generator` (times in years), `horizon` in the unit of the times, `n_boot` the number of replicates, `window` the length of the simulated histories; the arrays are probabilities per `horizon`. Returns `method` (`bootstrap_resample` or `bootstrap_parametric`), `estimate`, `lower`, `upper`, `length`, `se`, `n_boot`, `horizon`, `level`, `grades`, `seed`, `reference`, and `replicates` (`n_boot` rows) when `keep` is `True`.
- Invariants: the same `seed` gives the same draw: the same inputs, `method`, `n_boot` and `seed` return identical arrays, and another seed another one; the two methods share the same `estimate`; a grade with no time spent in it is refused before drawing; `ValueError` `method is 'resample' or 'parametric'`, `ValueError` `n_boot must be at least 2 and horizon positive`, `ValueError` `level must lie in (0, 1)`, `ValueError` `the parametric bootstrap simulates with default as the last state`, `ValueError` `grades [2] have no time spent in them: no PD to bound` (the list is the grades), and the refusals of `duration_generator` for a table that is not a segment table.
- Golden: on `T10`, 200 replicates, `seed` 7, `n_states` 3 (the arrays are per grade): resample `estimate[0] = 0.007134`, `estimate[1] = 0.083336`, `lower[0] = 0.002966`, `upper[0] = 0.013114`, `se[0] = 0.002752`, `lower[1] = 0.039713`, `upper[1] = 0.139750`; parametric `lower[0] = 0.003322`, `upper[0] = 0.012055`, `se[1] = 0.024886`; the grades are `grades` `[0, 1]`.

### `riskvalidation.transitions.intervals.exact_coverage`

```python
def exact_coverage(method: str, n: int, pd: Any, *, level: float = 0.95) -> dict[str, Any]: ...
```

The exact coverage and expected length of an analytical interval for $`n`$ obligors whose defaults are independent with probability $`p`$, a finite sum over the binomial count, never simulated (the report has no equation; the code implements this one):

```math
C(p)=\sum_{d=0}^{n}\binom{n}{d}p^{d}(1-p)^{n-d}\,\mathbf 1\{\ell(d)\le p\le u(d)\},\qquad L(p)=\sum_{d=0}^{n}\binom{n}{d}p^{d}(1-p)^{n-d}\,\big(u(d)-\ell(d)\big)
```

Symbols and their parameters: $`n`$ is `n`, $`p`$ is `pd` (a scalar, or an array of true PDs with one result each), $`[\ell(d),u(d)]`$ the interval of `method` (`wald`, `agresti_coull` or `jeffreys` of `INTERVALS`, at `level`, without dependence correction) for the count $`d`$, $`C`$ is `coverage`, $`L`$ is `expected_length`; the result also carries `method`, `n`, `level`, `pd` and `reference`.

- Units: `n` a positive whole number of obligors; `pd` probabilities in `[0, 1]`; `coverage` a probability, `expected_length` a probability width.
- Invariants: the result sums over the binomial count 0 to `n` and equals the sum by hand; the coverage of a true PD of 0 is 1 for `wald` (its interval at no default is `[0, 0]`); `ValueError` `unknown interval 'score': one of ['agresti_coull', 'jeffreys', 'wald']` (the name asked), `ValueError` `n must be a positive whole number of obligors`, `ValueError` `a true PD must lie in [0, 1]`, `ValueError` `level must lie in (0, 1)`.
- Golden: 200 obligors and a true PD of 0.005: `coverage` 0.632478 for `wald`, 0.981319 for `agresti_coull` and 0.981319 for `jeffreys`, `expected_length` of `jeffreys` 0.021286; 1000 obligors and a true PD of 0.02: `coverage` 0.949747 (`wald`), 0.946677 (`agresti_coull`) and 0.958862 (`jeffreys`); `exact_coverage("wald", 200, 0.0)["coverage"] = 1.000000`.

### `riskvalidation.transitions.intervals.overlap_probability`

```python
def overlap_probability(method: str, n: int, pd_a: float, pd_b: float, *, level: float = 0.95, n_b: int | None = None) -> float: ...
```

The probability that the intervals of two grades overlap, the measure of Schuermann and Hanson's finding that investment-grade PDs "cannot be distinguished" at the notch level; the defaults of the two grades are independent and the sum is exact over every pair of counts (the report has no equation; the code implements this one):

```math
P_{\text{overlap}}=\sum_{d_a=0}^{n_a}\sum_{d_b=0}^{n_b}\binom{n_a}{d_a}p_a^{d_a}(1-p_a)^{n_a-d_a}\binom{n_b}{d_b}p_b^{d_b}(1-p_b)^{n_b-d_b}\,\mathbf 1\{\ell_a(d_a)\le u_b(d_b)\ \text{and}\ \ell_b(d_b)\le u_a(d_a)\}
```

Symbols and their parameters: $`n_a`$ is `n`, $`n_b`$ is `n_b` (`n` when omitted), $`p_a`$ is `pd_a`, $`p_b`$ is `pd_b`, $`[\ell,u]`$ the interval of `method` at `level`, the result is $`P_{\text{overlap}}`$ as a float.

- Units: `n` and `n_b` positive whole numbers of obligors; `pd_a` and `pd_b` probabilities in `[0, 1]`, one per grade; the result a probability.
- Invariants: symmetric in the two grades (exchange `n` with `n_b` and `pd_a` with `pd_b`); near 1 for two grades whose PDs the intervals cannot tell apart at these sizes and 0 for far PDs; `ValueError` `overlap_probability takes one true PD per grade`, `ValueError` `unknown interval 'x': one of` the three names, `ValueError` `a true PD must lie in [0, 1]`, `ValueError` `n must be a positive whole number of obligors`.
- Golden: `overlap_probability("jeffreys", 50, 0.01, 0.03) = 0.997732`; two investment grades, `overlap_probability("jeffreys", 1000, 0.0002, 0.0005) = 0.999999`; far apart, `overlap_probability("jeffreys", 1000, 0.01, 0.2) = 0.000000`.

## Module `riskvalidation/transitions/mobility.py`

The mobility of a migration matrix: how much of the probability mass leaves the diagonal. Both indices are zero on the identity; whether the default row (an absorbing zero row of $`P-I`$) belongs in the matrix is the caller's choice (the case C04 reports both on the full published matrix).

### `riskvalidation.transitions.mobility.svd_mobility`

```python
def svd_mobility(p: Any) -> float: ...
```

Jafry and Schuermann's singular-value mobility, the mean singular value of $`P-I`$ (the report has no equation for the mobility indices; the code implements this one):

```math
M_{SVD}(P)=\frac1n\sum_{i=1}^{n}\sigma_i(P-I)
```

Symbols and their parameters: $`P`$ is `p` (an $`n\times n`$ matrix), $`\sigma_i`$ the singular values of $`P-I`$, the result is $`M_{SVD}`$. The difference of two matrices' $`M_{SVD}`$ compares their mobility; it is sensitive to the distribution of the off-diagonal mass.

- Units: `p` a square matrix of probabilities with at least two states; the result dimensionless, a probability mass per state.
- Invariants: zero on the identity; on two states $`P=\begin{pmatrix}1-a&a\\b&1-b\end{pmatrix}`$ it has the closed form $`\sqrt{2(a^2+b^2)}/2`$ (the matrix $`P-I`$ has rank one); it separates two matrices the trace index cannot (the golden); it is not a distance in notches; `ValueError` `a migration matrix must be square with at least two states, got shape (1, 2)` (the shape is the input's), `ValueError` `the matrix must be finite`.
- Golden: seven grades that each keep 0.9, the other 0.1 moved one notch (`SEVEN_NOTCH`): `svd_mobility = 0.120605`; spread over the other six grades (`SEVEN_SPREAD`): `0.100000`; the two-state matrix `[[0.9, 0.1], [0.2, 0.8]]`: `0.158114` (the closed form `sqrt(0.1) / 2`); the identity of order 8: `0.000000`; `svd_mobility(P4) = 0.215402`.

### `riskvalidation.transitions.mobility.trace_mobility`

```python
def trace_mobility(p: Any) -> float: ...
```

The trace index of mobility, which the literature attributes to Shorrocks (1978); that paper was not read for this contract (UNVERIFIED), so the page states the formula the code implements and cites no equation of it (the report has none):

```math
M_{tr}(P)=\frac{n-\operatorname{tr}P}{n-1}
```

Symbols and their parameters: $`P`$ is `p` (an $`n\times n`$ matrix), $`\operatorname{tr}P`$ its trace, the result is $`M_{tr}`$. It sees only the diagonal.

- Units: as `svd_mobility`.
- Invariants: zero on the identity; on two states it equals $`a+b`$ (the two off-diagonal masses); it cannot tell mass moved one notch from mass spread over every grade (the same value for the two matrices of the golden); the refusals are those of `svd_mobility`: `ValueError` `a migration matrix must be square with at least two states, got shape (1, 1)` (the shape is the input's), `ValueError` `the matrix must be finite`.
- Golden: `SEVEN_NOTCH` and `SEVEN_SPREAD` both give `0.116667` (`0.7 / 6`); `[[0.9, 0.1], [0.2, 0.8]]` gives `0.300000`; `trace_mobility(P4) = 0.266667`.

## Module `riskvalidation/transitions/ttc.py`

The through-the-cycle portfolio a migration matrix implies and the projection that drifts towards it (Engelmann 2024, equations 9 and 10 and Theorem 1). A printed matrix has rows summing to 1 only up to its rounding; the functions use it as printed (rows within `atol` of 1) and keep the balance constant by rescaling the portfolio to unit balance after each period.

### `riskvalidation.transitions.ttc.propagation_matrix`

```python
def propagation_matrix(transition: Any, origination: Any, *, atol: float = 0.001) -> np.ndarray: ...
```

The matrix $`M`$ that propagates a portfolio one period with the defaulted part written off and re-originated (the report's paragraph "The portfolio a matrix implies" states the one-period map; Engelmann's equation 9 with a constant matrix):

```math
W'_t=W'_{t-1}T\,I_w+\big(W'_{t-1}T\,V_w\big)O'=W'_{t-1}M,\qquad M=T\,I_w+(T\,V_w)\,O'
```

with $`I_w`$ the identity whose last diagonal entry is 0 and $`V_w=(0,\dots,0,1)'`$. Symbols and their parameters: $`T`$ is `transition` (default last, absorbing), $`O`$ is `origination` (shares of the $`n-1`$ grades, or $`n`$ with a last share of 0, summing to 1 within `atol`), $`M`$ is the result.

- Units: `transition` an $`n\times n`$ transition matrix with $`n\ge3`$, `origination` shares (dimensionless), `atol` the tolerance on the row sums and the share sum.
- Invariants: the rows of the result sum to 1 for a transition matrix whose rows do; its last column is 0 (the defaulted part is re-originated, never kept); `ValueError` `the transition matrix must be square with at least two grades and default, got`, `ValueError` `the transition matrix must be finite and non-negative`, `ValueError` `a row sums to 1 +- 0.1, beyond atol 0.001` (the deviation is the input's), `ValueError` `default (the last state) must be absorbing`, `ValueError` `the origination vector must give 2 or 3 non-negative shares`, `ValueError` `origination into default breaks Theorem 1's second condition (o_n = 0)`, `ValueError` `the origination shares sum to`.
- Golden: `propagation_matrix(T3, O2)`: `[0][0] = 0.897000`, `[0][1] = 0.103000`, `[2][0] = 0.700000` (the origination share of grade 0), `[0][2] = 0.000000`.

### `riskvalidation.transitions.ttc.ttc_portfolio`

```python
def ttc_portfolio(transition: Any, origination: Any, *, atol: float = 0.001, tol: float = 1e-14, max_iter: int = 1000000) -> dict[str, Any]: ...
```

Engelmann's through-the-cycle portfolio: equation (9) iterated with the unstressed matrix from the uniform performing portfolio at unit balance until the L1 change is below `tol`. If the performing block $`T_p=(p_{ij})_{i,j\lt n}`$ is primitive and $`o_n=0`$ (Theorem 1) the fixed point is unique, reached from any start (the report's paragraph "The portfolio a matrix implies"):

```math
W_{ttc}'=W_{ttc}'\,T\,I_w+\big(W_{ttc}'\,T\,V_w\big)O',\qquad \mathrm{PD}_{ttc}=W_{ttc}'\,T\,V_w=\sum_i w_i\,T_{in}
```

Primitivity is checked by Wielandt's bound (`is_primitive`, last section): a non-negative $`k\times k`$ matrix is primitive if and only if its $`((k-1)^2+1)`$-th power is strictly positive. Symbols and their parameters: $`W_{ttc}`$ is `portfolio` (default share 0), $`\mathrm{PD}_{ttc}`$ is `default_rate`, `iterations` the number of iterations of (9), `converged` whether the L1 change fell below `tol` within `max_iter`, `eigenvector_distance` the L1 distance to the Perron vector of $`M`$, `row_sum_deviation` the largest deviation of a row sum from 1 and `reference` the paper and equations.

- Units: as `propagation_matrix`; `portfolio` shares summing to 1; `default_rate` a probability per period.
- Invariants: the result is the fixed point of the propagation matrix, `portfolio @ M = portfolio`, sums to 1 and has a last entry of 0, and `eigenvector_distance` is below `1e-10` for a converged result; on two grades it has the closed form $`w_1=(b+p_2o_1)/(a+p_1(1-o_1)+b+p_2o_1)`$ for $`T=\begin{pmatrix}1-a-p_1&a&p_1\\b&1-b-p_2&p_2\\0&0&1\end{pmatrix}`$; `ValueError` `the performing block is not primitive (Theorem 1's first condition): no unique TTC portfolio`, and for the matrix and the origination the refusals of `propagation_matrix`: `ValueError` `the transition matrix must be finite and non-negative`, `ValueError` `a row sums to 1 +- 0.1, beyond atol 0.001` (the deviation is the input's), `ValueError` `default (the last state) must be absorbing`, `ValueError` `the origination vector must give 2 or 3 non-negative shares`, `ValueError` `origination into default breaks Theorem 1's second condition (o_n = 0)`.
- Golden: `ttc_portfolio(T3, O2)`: `portfolio[0] = 0.695266` (the closed form `0.235 / 0.338 = 0.695266`), `portfolio[1] = 0.304734`, `default_rate = 0.022189`, `iterations` 75, `converged` `True`. Published, Engelmann (2024) section 4, the matrix (11) of Trueck and Rachev (2009) with the origination `[0, 0.2, 0.3, 0.3, 0.2, 0, 0, 0]` (the paper read from `RISKVALIDATION_DATA`): the portfolio `0.0183, 0.1423, 0.3379, 0.2633, 0.1321, 0.0911, 0.0150, 0.0` and the portfolio PD of 1.198%.

### `riskvalidation.transitions.ttc.project`

```python
def project(transition: Any, portfolio: Any, origination: Any, years: int | None = None, *, atol: float = 0.001) -> dict[str, Any]: ...
```

Propagates `portfolio` by equation (9) at unit balance: `transition` one matrix (the unstressed projection, over `years`) or one matrix per year (a stressed path $`T(z_t)`$):

```math
W'_t=\frac{(W'_{t-1}T_t)_{\text{performing}}+(W'_{t-1}T_tV_w)\,O'}{\text{balance}},\qquad r_t=W'_{t-1}T_t\,V_w
```

Symbols and their parameters: $`W_t`$ is `portfolio[t]` (`years + 1` rows, row 0 the start), $`r_t`$ is `default_rate[t]` (the default rate of year $`t+1`$, one value per year), $`T_t`$ the matrix of year $`t`$; for one matrix the result also has `ttc` (the dict of `ttc_portfolio`) and `distance_to_ttc` (the L1 distance of each date's portfolio to its portfolio).

- Units: `portfolio` shares of the $`n-1`$ grades or of $`n`$ states (default 0), summing to 1 within `atol`; `years` a whole number of years; `default_rate` probabilities per year.
- Invariants: `portfolio` has `years + 1` rows each summing to 1 and `default_rate` has `years` entries; with one matrix the result has `ttc` and `distance_to_ttc`, with a path of matrices it has neither; with the same matrix repeated the two forms give the same portfolio; the convergence to the through-the-cycle portfolio is not monotonic, so a projection under the unstressed matrix can show a spurious recession or boom; `ValueError` `one matrix needs years >= 1`, `ValueError` `transition is one matrix or one matrix per year`, `ValueError` `years must equal the number of matrices`, `ValueError` `the portfolio must give 2 or 3 non-negative shares summing to 1`, and the refusals of `propagation_matrix` for the matrices and the origination.
- Golden: `project(T3, [1, 0, 0], O2, 3)`: `portfolio[1][0] = 0.897000`, `portfolio[3][1] = 0.216325`, `default_rate[0] = 0.010000`, `default_rate[2] = 0.016847`, `distance_to_ttc[0] = 0.609467` and `ttc` the portfolio of `ttc_portfolio` with `default_rate` 0.022189; a stressed path, `project([T3, T3, [[0.8, 0.15, 0.05], [0.1, 0.8, 0.1], [0, 0, 1]]], [1, 0, 0], O2)`, has `default_rate[2] = 0.058559`. Published, Engelmann (2024) section 4, over 50 years under the unstressed matrix (11): the portfolio PD of the starting portfolios 1.161%, 2.725% and 1.83%, the minimum projected PD 0.722% and the maximum 2.14%.

## Module `riskvalidation/transitions/withdrawals.py`

The PD by grade under informative rating withdrawals: the tipping-point family $`\mathrm{PD}(k)`$, its Manski bounds and the anchor that pins $`k`$ down where a second source counts the defaults of the same ratings. Everything is closed form: no random numbers are drawn and the output is deterministic. The module also holds the four functions the family is built from (`withdrawn_defaulters`, `withdrawal_pd`, `odds_multiplier`, `tipping_k`) and the constants `ASSUMPTIONS`, `CRO_2020` and `MANSKI_1989`, listed in the last section.

### `riskvalidation.transitions.withdrawals.withdrawal_bounds`

```python
def withdrawal_bounds(counts: Sequence[Sequence[float]], withdrawn: Sequence[float], *, anchor_defaults: Sequence[float] | None = None, anchor_obligors: Sequence[float] | float | None = None, thresholds: Sequence[float] | float | None = None, k_grid: Sequence[float] = (0.0, 1.0, 3.0, 9.0, inf), level: float = 0.95, default_state: int = -1) -> dict[str, Any]: ...
```

The PD by grade as a function of the informativeness $`k`$ of withdrawal, its bounds, the anchored $`k`$ and the tipping $`k`$ of a decision, for one period's cohort. For each grade below the default state: $`D`$ the default column, $`S`$ the rest of its row, $`W`$ its withdrawals, $`N=D+S+W`$. Of the $`W`$ withdrawn, $`X`$ would have defaulted within the period; $`k`$ is the odds of being withdrawn among the ratings that would default relative to the odds among those that would not (the report's subsection "An anchored tipping-point default probability under informative rating withdrawals", `17-proposed.tex`):

```math
k=\frac{X/D}{(W-X)/S},\qquad X(k)=W\,\frac{kD}{kD+S},\qquad \mathrm{PD}(k)=\frac{D+X(k)}{N}
```

with $`k=0`$ the unfollowed treatment $`D/N`$, $`k=1`$ (withdrawal independent of default) the industry treatment $`D/(D+S)`$ of `cohort`, and $`k\to\infty`$ every withdrawal a default in waiting, $`(D+W)/N`$, Manski's bound. The tipping $`k`$ of a decision at a threshold $`t`$, and the anchor, where a second source gives $`A`$ defaults among $`N_a`$ ratings of the same grade:

```math
k^{*}=\frac{X^{*}S}{D\,(W-X^{*})},\quad X^{*}=tN-D\in[0,W];\qquad \mathrm{PD}(k_A)=\frac{A}{N_a},\quad X=N\frac{A}{N_a}-D\ \ (\text{clipped to }[0,W])
```

The anchored $`k`$ band comes from the Jeffreys interval of $`A/N_a`$ through the same inversion, and the anchored PD interval runs from the Jeffreys lower bound of $`(D+X_{\text{low}})/N`$ to the Jeffreys upper bound of $`(D+X_{\text{high}})/N`$; the `identified` band is the Jeffreys lower bound of $`D/N`$ to the Jeffreys upper bound of $`(D+W)/N`$ at `level`. Symbols and their parameters: $`D`$, $`S`$, $`W`$, $`N`$ are `defaults`, `survivors`, `withdrawn` and `n`; $`t`$ is `thresholds` (one or one per grade), $`A`$ is `anchor_defaults`, $`N_a`$ is `anchor_obligors` (one number or one per grade, default $`N`$), $`k`$ runs over `k_grid`, $`\mathrm{PD}(k)`$ is `pd_by_k` (grades by `k_grid`), $`k^{*}`$ is `tipping["k"]`, the anchored $`k`$ is `anchor["k"]` with `k_low` and `k_high`, $`X`$ is `anchor["defaults_implied"]` and the anchored PD is `anchor["pd"]`.

Returned (arrays have one entry per grade, in order): `grades`, `defaults`, `survivors`, `withdrawn`, `n`, `withdrawn_share`, `k_grid`, `pd_by_k`, `pd_unfollowed` ($`k=0`$), `pd_industry` ($`k=1`$), `pd_manski_upper` ($`k=\infty`$), `identified` (`lower` and `upper`), `level`, `anchor` (None unless `anchor_defaults` is given: `k`, `k_low`, `k_high`, `defaults_implied`, `pd`, `lower`, `upper`, `anchor_rate`, `flag`, `level`), `tipping` (None unless `thresholds` is given: `threshold`, `k`, `decision_industry` and `status`), `reason`, `assumptions` and `reference`. `flag` per grade is `ok`, `anchor_below_observed` (the anchor counts fewer defaults than the transition page already saw: $`k`$ clipped to 0), `anchor_above_identified` (more than $`D+W`$: clipped to $`\infty`$) or `no_anchor`; `status` per grade is `flips_up` (below the threshold at $`k=1`$, reached at larger $`k`$), `flips_down` (above at $`k=1`$, below at smaller $`k`$) or `robust` (the threshold is not crossed for any $`k\ge0`$); `reason` per grade is `ok`, `no_cohort` ($`N=0`$, NaN), `no_observed_defaults` ($`D=0`$: only Manski's bound is valid) or `no_withdrawals` ($`W=0`$: the PD is $`D/N`$ whatever $`k`$).

- Units: `counts` the square count matrix of `cohort` and `withdrawn` the ratings of each start state withdrawn by the end (counts of ratings); PDs probabilities per period; $`k`$ a ratio of odds, dimensionless, in $`[0,\infty]`$ (`inf` allowed, Manski's bound); `level` a decimal; `thresholds` PDs in `(0, 1)`.
- Invariants: `pd_by_k` is nondecreasing in `k` along `k_grid` in increasing order; `pd_industry` equals the default column of `cohort(counts, withdrawn)["matrix"]` for the grades, `pd_unfollowed` is $`D/N`$ and `pd_manski_upper` is $`(D+W)/N`$; a grade with $`D=0`$ has `reason` `no_observed_defaults`, $`X(k)=0`$ for every finite $`k`$ (the odds relative to zero defaults are undefined) and only Manski's bound $`W/N`$ is valid; the assumptions stated in `assumptions` hold for every result (withdrawal is the only reason a rating leaves the cohort unobserved; one $`k`$ per grade and period; a withdrawn rating that would default does so within the period; the anchor's definition of default equals the transition page's); `ValueError` `level must lie in (0, 1)`, `ValueError` `k_grid needs at least one value`, `ValueError` `k, an odds ratio, must be non-negative (np.inf is allowed: Manski's bound)`, `ValueError` `counts must be a square matrix, got shape`, `ValueError` `counts must be finite and non-negative`, `ValueError` `withdrawn must be 4 non-negative numbers` (the count is the number of states), `ValueError` `anchor_defaults and anchor_obligors must give one number for each of the 3 grades` (the count is the number of grades), `ValueError` `anchor_defaults and anchor_obligors must be finite, defaults non-negative`, `ValueError` `an anchor needs 0 <= anchor_defaults <= anchor_obligors with a positive cohort`.
- Golden: `withdrawal_bounds(C4, W4)`, grade 0 ($`D=1`$, $`S=99`$, $`W=5`$, $`N=105`$): `pd_unfollowed[0] = 0.009524`, `pd_industry[0] = 0.010000`, `pd_manski_upper[0] = 0.057143`, `pd_by_k[0][2] = 0.010924` (at $`k=3`$), `pd_manski_upper[1] = 0.136364`, `identified["lower"][0] = 0.001030`, `identified["upper"][0] = 0.113974`, `reason` `['ok', 'ok', 'ok']`; with `anchor_defaults=[2, 6, 12]` and `anchor_obligors=100`: `anchor["k"][0] = 27.923077`, `anchor["pd"][0] = 0.020000`, `anchor["defaults_implied"][0] = 1.100000`, `anchor["upper"][1] = 0.189760`; with `thresholds=[0.02, 0.048, 0.15]`: `tipping["k"][0] = 27.923077`, `tipping["k"][1] = 0.547325` and `status` `['flips_up', 'flips_down', 'robust']`.

## Module `riskvalidation/validation/transitions.py`

The registered tests on rating transitions (Anderson and Goodman 1957 and dos Reis, Pfeuffer and Smith 2020): time homogeneity, a matrix against a reference and rating momentum. Each is a `@register`ed function returning a `TestResult`; the test of the order of the chain, `rating_markov_order`, is not called by the pipeline (last section). The asymptotics of Anderson and Goodman assume every $`p_{ij}\gt 0`$ and rating tables are sparse: each row's degrees of freedom count only the columns with a positive pooled (or reference) probability and only the periods (or first states) in which the row was observed, and both forms of each statistic are in `extras`. The report has no equation for these tests; each section states the formula the code implements.

### `riskvalidation.validation.transitions.rating_time_homogeneity`

```python
def rating_time_homogeneity(counts_by_period: Sequence[Sequence[Sequence[float]]], *, form: str = 'chi2', default_state: int | None = -1, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The test of the null hypothesis that the transition probabilities are the same in every period (Anderson and Goodman, section 3.2): the chi-square of the contingency form (3.8) across $`T`$ periods' count matrices, or with `form="lr"` the likelihood ratio (3.5); the default row is left out:

```math
\chi^{2}=\sum_{i}\sum_{t}n_i(t)\sum_{j}\frac{\big(\hat p_{ij}(t)-\hat p_{ij}\big)^{2}}{\hat p_{ij}},\qquad -2\log\lambda=2\sum_{i,t,j}n_{ij}(t)\log\frac{\hat p_{ij}(t)}{\hat p_{ij}},\qquad \text{dof}=\sum_{i}(T_i-1)(c_i-1)
```

Symbols and their parameters: $`n_{ij}(t)`$ is `counts_by_period[t][i][j]`, $`n_i(t)=\sum_jn_{ij}(t)`$, $`\hat p_{ij}(t)=n_{ij}(t)/n_i(t)`$, $`\hat p_{ij}`$ the pooled probability over the periods in which row $`i`$ was observed, $`T_i`$ the number of those periods (at least 2), $`c_i`$ the number of columns with a positive pooled probability; `statistic` is $`\chi^2`$ (or $`-2\log\lambda`$ with `form="lr"`), `p_value` its upper tail with `extras["dof"]` degrees of freedom; `extras` carries `dof`, `form`, `chi2`, `chi2_p_value`, `lr`, `lr_p_value`, `periods` and `rows` (per row `row`, `periods`, `columns`, `lr`, `chi2`, `dof`); `n` is the total count and `notes` states the form and the degrees of freedom.

- Registry: test id `rating.time_homogeneity`; policy key `rating.time_homogeneity`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the transition probabilities change between periods).
- Units: `counts_by_period` an array of $`T`$ square count matrices (counts of ratings, rows the start state); `form` `chi2` or `lr`; `default_state` the absorbing state left out (`None` none); `statistic` dimensionless, `p_value` a probability.
- Invariants: `p_value` is `chi2.sf(statistic, dof)` with `extras["dof"]` degrees of freedom; with `form` `chi2` the `statistic` equals `extras["chi2"]`; a row observed in fewer than two periods carries no information and is left out; if no row was observed in two periods the result is `not_evaluated` with a NaN `statistic` (`null` in the row), no `p_value` and the note `no row was observed in two periods`; `ValueError` `form is 'chi2' or 'lr'`, `ValueError` `counts_by_period must have 3 dimensions with square trailing axes, got shape`, `ValueError` `counts_by_period must be finite and non-negative`.
- Golden: `rating_time_homogeneity(PERIODS)`: `statistic = 11.271429`, `p_value = 0.186789` (the light is green), `dof` 8; with `form="lr"`: `statistic = 11.545860` and `p_value = 0.172645`.

### `riskvalidation.validation.transitions.rating_matrix_reference`

```python
def rating_matrix_reference(counts: Sequence[Sequence[float]], reference: Sequence[Sequence[float]], *, form: str = 'lr', default_state: int | None = -1, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The test of a migration matrix against a reference matrix (Anderson and Goodman, section 3.1): by default the likelihood ratio, the analogue of equation (3.1); with `form="chi2"` equation (3.1) itself; both over the reference's positive cells and both in `extras`:

```math
G^{2}=2\sum_{i}\sum_{j:\,p^{0}_{ij}\gt 0}n_{ij}\log\frac{\hat p_{ij}}{p^{0}_{ij}},\qquad \chi^{2}=\sum_{i}\sum_{j:\,p^{0}_{ij}\gt 0}n_i\frac{\big(\hat p_{ij}-p^{0}_{ij}\big)^{2}}{p^{0}_{ij}},\qquad \text{dof}=\sum_{i}\big(\#\{j:p^{0}_{ij}\gt 0\}-1\big)
```

Symbols and their parameters: $`n_{ij}`$ is `counts[i][j]`, $`n_i=\sum_jn_{ij}`$, $`\hat p_{ij}=n_{ij}/n_i`$, $`p^{0}_{ij}`$ is `reference[i][j]`; the sums run over the rows with data other than the default row; `statistic` is $`G^2`$ (or $`\chi^2`$ with `form="chi2"`), `p_value` its upper tail with $`\text{dof}`$ degrees of freedom; `extras` carries `dof`, `form`, `lr`, `chi2`, `chi2_p_value` and `impossible_moves` (the pairs `(i, j)` observed that the reference makes impossible).

- Registry: test id `rating.matrix_reference`; policy key `rating.matrix_reference`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (the transition probabilities differ from the reference).
- Units: `counts` a square count matrix and `reference` a matrix of probabilities of the same shape; `statistic` dimensionless, `p_value` a probability.
- Invariants: a move the reference makes impossible ($`p^0_{ij}=0`$) that the counts show rejects outright: `p_value` is 0, the light red and the pair is in `impossible_moves`; a match of the counts with the reference gives `statistic` 0 and `p_value` 1; if no row has data and two positive cells the result is `not_evaluated` with a NaN `statistic` (`null` in the row) and the note `no row with data and two positive cells`; `ValueError` `form is 'lr' or 'chi2'`, `ValueError` `counts and reference must have the same shape`, `ValueError` `counts must have 2 dimensions with square trailing axes, got shape`, `ValueError` `reference must be finite and non-negative`.
- Golden: `rating_matrix_reference(COUNTS3, REF)`: `statistic = 8.068903`, `p_value = 0.089087`, `extras["chi2"] = 7.229853`, `dof` 4; against `REF_IMPOSSIBLE` the `p_value` is `0.000000` and `impossible_moves` `[(0, 2)]` (the light is red); against the observed proportions `[[0.8, 0.15, 0.05], [0.1, 0.7, 0.2], [0, 0, 1]]` the `p_value` is `1.000000`.

### `riskvalidation.validation.transitions.rating_momentum`

```python
def rating_momentum(paths: Mapping[str, Any], *, direction: str = 'down', default_state: int | None = -1, policy: Policy | None = None, model_id: str | None = None, segment: str | None = None) -> TestResult: ...
```

The test of rating momentum (dos Reis, Pfeuffer and Smith 2020, section 4.1): the hazard of leaving a grade $`g`$ is $`\lambda(t)=q_g(t)\exp(cZ)`$, with $`Z=1`$ for an obligor downgraded (`direction="down"`) or upgraded (`"up"`) into its current grade, fitted by the partial likelihood stratified by grade on calendar time (each grade its own baseline, an obligor at risk from its entry into the grade); the Markov null $`c=0`$ is tested by the likelihood ratio:

```math
\ell(c)=\sum_{e}\Big[c\,z_e-\log\big(n^{0}_{e}+n^{1}_{e}e^{c}\big)\Big],\qquad \mathrm{LR}=2\big[\ell(\hat c)-\ell(0)\big]\sim\chi^{2}_{1}
```

Symbols and their parameters: $`e`$ runs over the exits (the rows of `paths` with `to >= 0`) of the grades that have stays of both kinds, $`z_e`$ is the covariate of the stay that exits, $`n^{0}_{e}`$ and $`n^{1}_{e}`$ the stays at risk just before the exit time with $`Z=0`$ and $`Z=1`$, $`\hat c`$ the maximiser (by Newton) is `extras["coefficient"]`, `extras["hazard_ratio"]` is $`e^{\hat c}`$, `statistic` is LR and `p_value` its upper tail with one degree of freedom; `n` is the number of stays and `n_events` the number of exits used. The first stay of an obligor (its initial rating) has $`Z=0`$; the default state is taken as `default_state` of the number of states $`\max(\text{state})+1`$, so a table in which no stay sits in default treats its highest grade as default.

- Registry: test id `rating.momentum`; policy key `rating.momentum`; decision `p_value`; light red when p < 0.01, amber when p < 0.05, green otherwise (packaged policy `riskvalidation-default 2026.10.1`); a small p-value is the bad direction (obligors downgraded into a grade leave it at a different rate; upgraded with `direction="up"`).
- Units: `paths` a segment table (times in years); `direction` `down` or `up`; `statistic` dimensionless, `p_value` a probability, `coefficient` the log hazard ratio.
- Invariants: the table is read by obligor and `start`; a grade with no exit, with no stay of one kind (`Z` all 0 or all 1) is left out; if no grade has stays of both kinds with exits the result is `not_evaluated` with a NaN `statistic` (`null` in the row) and the note `no grade has stays of both kinds with exits`; `ValueError` `direction must be 'down' or 'up'`, `KeyError` `to` (a column of the five is missing).
- Golden: `rating_momentum(MOMENTUM)`: `statistic = 0.473181`, `p_value = 0.491527`, `extras["coefficient"] = 0.346574`, `extras["hazard_ratio"] = 1.414214` (the square root of 2), `n_events` 16; with `direction="up"` the same table has no upgrade into a grade with exits and the result is `not_evaluated`.

## Names of the modules this page does not show

The pipeline does not call these public names of the eight modules, so they have no section yet (a later version of this page adds one when a case calls it): `riskvalidation.transitions.estimators`: `aalen_johansen` (the Aalen-Johansen estimate of $`P(s,t)`$ from a segment table); `riskvalidation.transitions.embedding`: `diagonal_adjustment`, `eigen_condition`, `jlt_generator`, `monotonicity_violations` and `weighted_adjustment` (the building blocks of `generator` and `embedding_diagnostics`, each documented by the equation of the section that calls it); `riskvalidation.transitions.intervals`: `effective_n` (the effective number of obligors, equation (3.4)); `riskvalidation.transitions.ttc`: `is_primitive` (Wielandt's bound); `riskvalidation.transitions.withdrawals`: `odds_multiplier`, `tipping_k`, `withdrawal_pd` and `withdrawn_defaulters` (the family of `withdrawal_bounds`, whose equations are in its section); `riskvalidation.validation.transitions`: `rating_markov_order` (the first against the second order chain). The modules `riskvalidation.transitions.em` and `riskvalidation.transitions.mobility` have no other public name. The list is compared with the `__all__` of the modules by the contract test of this page. A name the pipeline starts to call is a new section and a minor version of this contract.
