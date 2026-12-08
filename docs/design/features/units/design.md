# Design: the units gates (unit M15, CONTRACT 3 and CONTRACT 3b)

Status: live. Written in CAOS_MANAGE on 2026-11-15 and brought into the product with task T1 of the 1.01.000 line, with
`requirements.md`, `validation.md` and `tasks.md` of this folder. Sources: the binding rule `conventions/units-gate.md` (CAOS_MANAGE), its reference implementation
in CAOS_RES_Fragua (the stage `fragua/stages/unit_gate.py` of its pipeline and its script `check_unit_constants.py`; the rule names both), the
sizing `wip/contraste/m15-units-gate-sizing-2026-11-14.md` (accepted partial) and the decisions of 2026-11-14
(`plans/contraste/post-1-0-cycle.md`, "The units gate (M15)").

## Why

The rule asks one question no gate of Contraste asks today: is a method's answer in the units of the question. Every gate the
product has asks whether the pipeline ran (schemas, contract 1 on the inputs, contract 2 on the artifacts, determinism, expected
ranges per case). Contraste has more than twenty observables across 21 built cases (probabilities, LGD and CCF fractions, loss
rates, VaR as a decimal of value, exposures in USD, capital in EUR, outflow shares, yields), so every constant written for one of
them is a hypothesis for the others. The sizing found no defect (0 in 30 sampled and 38 targeted literals; 7 dry-run violations,
all honest-but-wrong or conservative by design): the gates are the guard for the next case and the next method, not a repair.

## CONTRACT 3, at runtime: a prediction lives in its observable

### The check

`data-pipeline/pipeline/stages/unit_gate.py`, standard library only (it imports `math`, `json`, `fnmatch` and nothing from the
package), so the shipped check loads the same file by path and the bake and CI judge with one function. Per pair of a prediction
array and its target:

| Class | Meaning | Effect |
|---|---|---|
| `non_finite_prediction` | a prediction is NaN or infinite | blocking |
| `non_finite_target` | a value of the target is NaN or infinite (every kind with a target but `bound`): an absent target is a `None` the case writes on purpose, never a NaN | blocking |
| `prediction_outside_observable` | every NONZERO prediction lies outside the target's widened range (an exact 0 is not judged) | blocking |
| `prediction_outside_domain` | a pair that declares a `domain` has ANY prediction outside it, element by element | blocking |
| `degenerate_constant_prediction` | the prediction is constant while the target varies | advisory, recorded |

`RANGE_SLACK = 1.0` (one full range on each side, as the rule and Fragua). A prediction partly inside the widened range passes:
the gate is about units, never accuracy, and a method may be reported as badly wrong.

### The scale rule (main session ruling of 2026-11-16, after T2's finding)

T2 found that a scale defect (a PD in percent, an amount in thousands) escaped the range rule wherever one prediction stayed
inside the widened range: an exact 0, or a PD below 0.02 written in percent. Two rules close it, both faithful to the binding
rule (units, never accuracy):

1. **An exact zero carries no evidence about scale.** Zero is the same number in every unit, so the series, binary and scalar
   kinds judge the NONZERO predictions: `prediction_outside_observable` fires when at least one prediction is nonzero and every
   nonzero prediction lies outside the widened range. An all-zero prediction over a varying target stays the advisory
   `degenerate_constant_prediction`; zeros beside nulls leave only the advisory `missing_prediction`.
2. **A bounded observable checks every prediction against its domain.** A pair whose observable is bounded by its definition
   declares `domain` (`[lo, hi]`, `null` an open end) with a one-sentence `domain_reason`: a probability, a default or exceedance
   rate, a coverage, a share is `[0, 1]`; a count or a variance, or an amount that is non-negative by definition, `[0, null]`; a
   difference of two probabilities `[-1, 1]`. The gate checks every prediction against it, element by element: ONE prediction
   outside blocks as `prediction_outside_domain`, because no honest method writes a probability of 22; the edges are inside. An
   observable that is not bounded by definition (an LGD or a CCF, which a workout or a drawn line can push past 1; a loss; a
   return; a yield; a correlation estimate) declares no domain, and a domain is never added to make a defect catchable. A `bound`
   pair keeps its own `domain` and `reason` (its class stays `prediction_outside_observable`); `domain_reason` is the field of the
   other kinds, and the specification is invalid with a domain without its reason, a reason without its domain, or an empty or
   inverted domain (CT-2410).

The 21 domains of the specification: the PD, cumulative PD and published PD pairs of C01 to C06 (`[0, 1]`), the C04 momentum error
(`[-1, 1]`), the C09 EAD and the C12 expected exposure (`[0, null]`) and the C16 shares (`[0, 1]`).

A null prediction (decided by the main session on 2026-11-15, T1's open question) is a missing value: counted as the advisory
`missing_prediction`, never range-checked and never blocking. The bake meets NaN and infinity in memory before any null is written,
as `non_finite_prediction`, which blocks; a null in a committed artifact is therefore a deliberate missing value (an analytic rung
with no Monte Carlo scenario, a method not fitted, each stated by its document). T3 calls the gate on the document as the case
built it, before any conversion of NaN to null. A null in a target is left out of its range; a target of nulls only is an error.

### The target kinds (decisions of 2026-11-14, and this design's for 0/1 outcomes)

| Kind | Target | Widened range | Where |
|---|---|---|---|
| `series` | an observed series | `[lo - span, hi + span]` | C08, C09 EAD, C10, C11, C12 (ORE as the reference), C15 curves, C16 table A1, C18 backcast |
| `binary` | a 0/1 outcome reported as bin or cohort rates | the label's domain `[0, 1]`, widened by its span | C01, C02, C03, C06 PD rows |
| `scalar` | a known truth `t` (span 0) | `[t - abs(t), t + abs(t)]`; when `t` is 0, by the pair's declared `zero_scale` | C04 generator truths, C05 approaches, C07 and C15 calibration targets, C09 CCF, C14, C16 denominators, C17, C22 estimators |
| `bound` | a prediction that is not an estimate of its target | not compared with the target; finite and inside the observable's declared domain (`domain`, for example `[0, 1]` for a probability, `[0, null]` for a non-negative amount) | C05 `outputs.bounds.*` (upper confidence bounds after few defaults); any later conservative-by-design row, with its reason |

`binary` is this design's answer to the sizing's question Q2: a PD model's target is the default indicator, whose observable is
`{0, 1}`, not the range of a few bin or cohort rates. Scored that way, the sizing's violations 1 to 4 (C01 P0 under severe drift,
C03's 2006-07, 2011-14 and 2015-17 cohorts) pass, and a PD written in percent (22 for 0.22) still fails, because 22 lies wholly
outside `[-1, 2]`. A `scalar` pair widened by `abs(t)` passes the 270 honest point targets of the dry run; the literal point rule
would fail 206 of them and the decade rule 12 (C17's lognormal LDA rows, a published finding), and both are accuracy gates, which
the rule forbids. A `bound` pair carries a one-sentence `reason` in the specification; without it the specification is invalid.

### The specification

`data-pipeline/config/unit_pairs.json`, one entry per built case (the registry's `built_cases()`), each one of:

- `pairs`: a list of `{id, file, prediction, target, kind, unit, group_by?, zero_scale?, domain?, domain_reason?, reason?}`. `file` is a glob under
  `data/derived/<case>/`; `prediction` and `target` are path expressions in the dotted syntax of the sizing (`outputs.rungs.<m>.
  reliability[].pd`: `[]` walks an array, `<m>` walks a map's keys and binds the method id the violation names). `unit` is the
  observable's unit in words (`probability`, `USD`, `decimal of portfolio value`).
- `bake_only`: `{hook, reason}` for a case whose predictions never reach an artifact with their target (C13's desk VaR per
  replication in `cases/c13/measure.py`, C20's PD arrays in `cases/c20/fits.py`).
- `withheld`: the pairs a case checks in memory because its target may not be published (C11's four `withheld-derived-only`
  windows, decision 3): the case manifest records the verdict (`contract.units.withheld`: pairs checked, blocking count, advisories), never a range,
  a minimum or a maximum of the withheld series.
- `not_applicable`: one sentence on why nothing is predicted and scored against a target (C21: estimators of a disparity
  coefficient; the amount blocks of C07 and C15 compare methods with each other on a synthetic bank).

What the sizing left unmapped is mapped or given its reason in task T2: C22's simulated rejection rates (a rate is a probability,
`bound` with `domain [0, 1]` against the nominal level, or `scalar` against an exact curve point), C10's correlation grids, C05's
`ldp-published.json`, C12's `wrong-way-risk.json`, C14's two dates without a realised year, C16's reverse stress, C04's agency
and thin variants.

### The mapping decisions of task T2 (`data-pipeline/config/unit_pairs.json`)

The specification holds the 21 built cases (C01 to C18, C20 to C22): 18 with `pairs` (C11 also with `withheld`), C13 and C20
`bake_only`, C21 `not_applicable`. Every `file` glob matches at least one committed file and every pair resolves on every file it
matches; a pair whose glob is narrower than its family says which files it skips in its `reason` (the field is free on any kind and
required only on a `bound`). The tests `test_every_built_case_is_covered`, `test_every_file_glob_matches_a_committed_file` and
`test_every_pair_resolves_on_every_committed_file_it_matches` keep that true; a case built later fails the first until it is added.
Dry run on the 171 committed documents: 169 pair checks, 0 blocking violations, 70 advisories (63 `missing_prediction`, 7
`degenerate_constant_prediction`, the C01 P0 control).

Kinds decided from the document's content (two differ from the labels of the brief, recorded here):

- `binary`: C01 (reliability and grade bins, the 50-row scorecard sample), C02, C03 (calibration rows, the 5-year vintage summary, the
  vintage curves), C06 (lifetime backtest, decile calibration). The sizing's violations 1 to 4 pass; the replay of the sizing's own
  `series` rule on the same fields reproduces exactly those four.
- `scalar`: C04 `coefficient` and the published parity (Engelmann `ttc_pd` and each portfolio's `pd0`, recomputed against printed), C07
  and C15 calibration targets, C09 CCF per design (`group_by` the row), C10 grid correlation per cell, C14, C16 denominators per
  element, C17 capital quantiles, C22 `null.json` estimators. `zero_scale` 1.0 is declared where the truth can be exactly 0 by
  construction (a share, a rate, a correlation, a coefficient, a difference of two PDs).
- `series` where the target is a vector, not one truth: C04's generator PDs (`estimators.<m>`, `pd_*`, `error_*`; the truth is one PD
  per grade, a vector of seven) and C05 `approaches.<m>.pd` against `default_rate1` (one observed rate per grade, seventeen). `scalar`
  needs exactly one value and would raise on both; this differs from the brief's list (C04, C05 approaches `scalar`).
- `bound` with domain [0, 1] and a reason: C05 `outputs.bounds.*` (the five families, `ldp-published.json` included because a bound
  needs no target), C04's agency PD matrices and estimator vectors (`sp`, `fitch`, `moodys`: real histories, no known truth), C10
  grid rejection rates, C22 simulated rejection rates (`[0, 1]`), C12 `wrong-way-risk.json` exposure (`[0, null]`, the sign every
  exposure has).
- `withheld` (C11): the four `withheld-derived-only` windows, one pair for the VaR and one for the ES, the same paths as the two
  published windows; the committed file holds a null realised loss, so only the bake can run them (T3) on the in-memory document.

What the sizing left unmapped, each decided from the document:

| File | Decision and why |
|---|---|
| C22 simulations (`outputs.simulations[].rates`) of all nine variants | `bound` [0, 1]. The exact reference (`exact.p<..>`) exists for 9 of 48 clustering scenarios only and a pair under `group_by` fails on an element without it, so the elementwise pairing is the case's own parity (`golden`, `exact_curves`). |
| C10 `grid-22.json`, `grid-40.json` | `mean_estimate` against `known_rho` per cell (`scalar`) and `rejection_rate` `bound`. |
| C05 `ldp-published.json` | the bounds as `bound` (no `true_pd` in a published example); `scaled_central_tendency` only where shipped (`ldp-*[!0].json`). |
| C12 `wrong-way-risk.json` | no ORE run (the reconciliation is null), so no reference series: `bound` [0, null]. |
| C14 `vd-2022-q2.json`, `vd-2022-q4.json` | not mapped: `out_of_sample.applicable` is false and projected and realised are null; the pair's `reason` says so. |
| C16 `reverse-stress.json` | not mapped: no `scoring` block. |
| C04 `thin.json` | not mapped: the document ships coverage and interval lengths of the known-truth design, no estimate. `published.json`: mapped (parity). Agency variants: `bound`. |
| C07, C15 scenario files | not mapped: the amounts compare methods with each other on a synthetic bank (no target); only the generator calibration is paired. |
| C18 `reverse-stress.json`, `t-copula-baseline.json` | not mapped: no backcast block. |

A limit the planted tests pin. Before the scale rule the gate blocked only when EVERY prediction lay outside the widened range, so
a percent-for-fraction defect (x100) was caught on 51 of the pairs on their committed documents and 9 needed x1000 or x1e6 (C03
calibration rows and vintage curves, C04 markov estimators, momentum errors, cycle and withdrawals PDs, C05 scaled central tendency,
C06 both pairs), because a PD below 0.02 written as a percentage is a valid fraction of `[-1, 2]` or because one prediction is
exactly 0. With the scale rule (T2b) every one of them is caught at x100 except `c05-bound-scaled-central`: its scaled central
tendency is below 0.01 everywhere, so a PD written in percent (0.5 for 0.005) is a valid probability and no rule about units can
see it (its domain [0, 1] is already declared). The C12 wrong-way bound is planted by a sign flip, and `c04-moodys-generators`
holds only null vectors today (nothing to plant).
`tests/test_unit_gate.py::test_a_percent_for_fraction_defect_planted_in_a_committed_document_fails_the_pair` records the factor of each
pair. T2b dry run over the committed documents of the 21 cases: 162 documents, 169 pair checks, 0 blocking violations, 70
advisories (unchanged).

### Where it runs

1. In the bake, at the single choke point. `stages/export.py::write_artifact` (38 call sites in 22 case modules) calls
   `unit_gate.check_document(case, rel, doc, spec)` on the document AS THE CASE BUILT IT: before `compact` (which turns NaN and
   infinity into null, so a gate after it would read a failed computation as a stated missing value), before the schema validation
   and before anything is written (the first sentence of this item said "after the schema validation"; T3 corrected it, and a
   C11 VaR a thousand times too large, which the schema has no bound for, is the test that shows the order). A blocking violation
   raises `UnitGateError` naming the case, the file, the pair, the method and both ranges, and nothing is written. The bake's
   manifest records `contract.units` beside `expect` (`core/manifest.py`): see "T3, what the bake does" below.
2. In the bake-only hooks (C13, C20) and the withheld windows (C11), on the in-memory arrays, with the same function.
3. Over the shipped artifacts: `scripts/check_units.py`, standard library only, next to `scripts/check_artifacts.py` in `ci.yml`,
   `deploy-pages.yml` and `scripts/smoke.sh`/`smoke.ps1`. It reads the specification and the committed `data/derived/`, so an
   artifact baked before the gate existed cannot ship either (the rule: "run inside the bake AND again over the shipped
   artifacts"). It reads tens of files in well under a second; CI gains one step and no job (the light-CI rule;
   `scripts/check_ci_budget.py` admits it).

## CONTRACT 3b, at author time: every constant declares its unit

`scripts/check_unit_constants.py`, standard library only: an AST walk of every float literal of the covered modules.

- Coverage. `scripts/unit_constants_modules.json` holds three reviewed lists of modules under `data-pipeline/pipeline/`: `method`
  (fit or apply a method; 99 by the sizing's heuristic, reviewed in T5), `parameter` (named constants with their sources: `params`,
  `assumptions`, `constants`, `anchors`, `targets`, the models documents of C14 and C15; 19), and `outside` (pages, documents,
  readers, fetchers, io and core infrastructure), each `outside` entry with its reason. A module in no list fails the check, so a new
  module cannot escape review. Fragua's `SKIP_PARTS = ("/cases/", ...)` is not used: 1,136 of Contraste's 1,161 method literals sit
  under `cases/`.
- Exemptions. The values Fragua exempts except two: `0.0`, `1.0`, `0.5`, `2.0`, `10.0` and `abs(v) < 1e-5` are exempt; `100.0` and
  `1000.0` are not, because in Contraste they are percent and thousand conversions (26 places in method modules) and the
  conversion is where the unit is declared.
- Baseline. `scripts/unit_constants_baseline.json`, one entry per literal keyed `module::qualname::value::ordinal` (Fragua's
  `module::value` collides when one value carries two units in one module, as `0.05` does in `cases/c01_retail_pd.py`), with
  `class` from a closed list (`probability`, `ratio`, `relative-tolerance`, `training-hyperparameter`, `single-observable-limit`,
  `unit-conversion`, `source-cited-input`, `stated-assumption`, `run-budget`), `unit` (words, required) and `reason` (required, never `TODO`). `--update` adds new
  literals as `TODO` and removes entries whose literal is gone; a `TODO` fails the check. The rule's defect class (a literal
  comparable to a measured quantity in a path more than one observable can reach) has no class: such a literal is rewritten against
  a quantity (the rule's table "Write against a quantity, not against a number"), never baselined.
- Where it runs: `ci.yml` beside `scripts/check_internal_names.py` (about 1.3 s, measured on the whole tree) and `scripts/smoke.*`,
  added by T6 when its baseline holds no `TODO` (before that the check fails by design).

### The classes after the review of T6 (the fix, 2026-11-16)

The closed list has nine classes. An entry's `unit` is the unit of that literal, never the group's, and its `reason` names what the
literal is in its own code line.

- `probability`, `ratio`, `relative-tolerance`, `training-hyperparameter`, `single-observable-limit`: as the rule defines them.
  An absolute tolerance on one observable (CCF points, AUC points) is a `single-observable-limit`, not a `relative-tolerance`.
- `unit-conversion`: only a literal that converts one unit to another (a percent, a thousand, days per year, a basis point, a
  label-to-number map of a tenor name). A time, a maturity or a repricing time is never one by being in years.
- `source-cited-input`: only a literal whose source the module or its parameter file cites; the reason names the source.
- `stated-assumption`: a modelling assumption of a case that carries a unit (an amount, a rate per year, a maturity, a repricing
  time); the unit and a reason saying what it assumes and why, no source required. It is never compared with a measured quantity:
  a literal that is, is the rule's defect class and is rewritten against a quantity.
- `run-budget`: a wall-clock or iteration limit of a run (a run timeout, a fetcher timeout, a back-off, a pause), its unit
  seconds, milliseconds or iterations.

### The decisions of task T5 (`scripts/check_unit_constants.py`)

- **The lists were reviewed, not copied from the sizing's heuristic.** All 277 modules were read by docstring and, where they hold a
  non-exempt float literal, by the literals themselves. The rule of the review: a module is `outside` only when no unit-bearing
  float literal can live in it (a package marker, a command line, the rendering of a case page from committed documents, a
  fetcher whose floats are timeouts in seconds, a reader of text formats, the registry, the schemas, the rng, the lineage); every
  `outside` entry carries its one-sentence reason in the file. A module that fits or applies a method, builds a document of numbers,
  holds expected ranges or thresholds (`bake`, `_case`, `documents`, `build`), reads a source into a family with a conversion (a
  percent into a decimal, cents into a rate) or holds a named constant with its source is walked: `method` or `parameter`. The two
  walked lists are treated alike by the check; the split is for the reader of the baseline.
- **Result: 172 method modules (1,523 literals), 27 parameter modules (544), 78 outside (58 literals, not walked: display scales,
  level keys and timeouts), 277 in all.** Against the sizing's 99 modules with 1,161 literals (and 19 with 456): 75 modules join
  the method list (356 literals: 137 in the `bake` modules' expected ranges and grids, 99 in the `documents` modules' thresholds and
  confidence levels, 35 in the `build` modules, 33 in the `_case` objects, 52 in panels, readers and others); `100.0` and `1000.0`,
  which the sizing exempted, are 42 of the 1,523 (37 and 5); `cases/c11/run` goes outside (a command line) and `cases/c12/book` to the parameter list (its
  docstring: "the named parameters of C12"), which also takes the models documents of C12, C16 and C18, `core/gate`, the contract-1
  field bounds (`io/contract`), the examples (`io/examples`) and the published tables (`io/papers`). The workload of T6 is therefore
  2,067 literals, not the sizing's 1,617.
- **The key** is `module::qualname::value::ordinal` with the module as the path under `data-pipeline/pipeline/` without suffix, the
  qualname the enclosing class and function path (a default argument and a decorator belong to the function, a lambda to its
  enclosing function), the value as Python's `repr` of the float (`1e-05`, `-0.25`, `100.0`), and the ordinal the position among the
  equal values of the same scope in source order. A negative literal is one entry, with its sign. A literal inserted above an equal
  one in the same function shifts the ordinals below it: `--update` then rewrites those keys as new `TODO` entries, and the review
  of the diff shows it.
- **A stale entry fails.** A baseline entry with no literal in the walked modules fails the check (and `--update` drops it), so the
  baseline never keeps a justification for code that is gone.
- **The outputs.** A finding names `path:line`, the value and the key; `--counts` prints the literals per list and per case group;
  `--update` prints how many entries it added, dropped and left `TODO`. The baseline is written sorted, one entry per line.

### The decisions of task T6 (`scripts/unit_constants_baseline.json`)

- **The classification is by group, from the code's own names.** The 2,067 literals were listed per module with their enclosing
  assignment, dictionary key, keyword argument or call, and each group of literals sharing one meaning received one class, one unit
  and one sentence naming the constant (the entry's reason starts with `<label> = <value>:`). 559 entries are assigned by a pattern
  and say so (`pattern: <rule>` at the start of the reason): the name of a probability level (`LEVEL`, `ALPHA`, a quantile), a value
  inside an expected-range dict, a percent, basis point or period conversion, a learning rate, decay or sampling fraction of a model
  constructor. The other 1,508 were first read from the listing of their group with the line they sit on; the review of T6 found that wrong for about one entry in six, and the fix (2026-11-16) reread every one of them in its own code line, with the function where the line did not settle the meaning (see below).
- **Counts by class after the fourth review (accepted 2026-11-19, its minor corrections applied):** ratio 556, single-observable-limit 448, probability 361, stated-assumption 267,
  source-cited-input 230, unit-conversion 124, training-hyperparameter 53, run-budget 28, relative-tolerance 16 (the sum is 2,083; the baseline is the
  record, `--counts` gives the per group figures). After the first fix the sum was 2,086: the three entries of the C20 stand-in range and the C15 page
  threshold are gone with their literals.
- **An expected-range dict is a `single-observable-limit`.** Each range is read by the check of its own key only (`expectations.check`
  looks the key up), so the one observable that reaches it is the key; the reason says so and the entry's unit is the key's unit.
  A run timeout (`RUN_MS`), a fetcher timeout and a back-off are `run-budget` (the wall-clock time of the run enters no case observable;
  the review of T6 found `single-observable-limit` a stretch for them).
- **A named constant of a parameter module is `source-cited-input`** only when the module or its parameter file cites its source (the
  entry's reason names it). A dimensionless assumption of the case is `ratio` or `probability`; one that carries a unit (an amount, a rate
  per year, a maturity, a repricing time) is `stated-assumption`, with its own unit and a reason saying what it assumes and why.
- **No literal of the defect class was found** (a constant comparable to a measured quantity in a path that more than one observable can
  reach). The literals examined for it, each reached by one observable (named in its entry), are in the T6 report: the C09 CCF features
  (log limit 8.0, score 700 and 100), the C09 generator clips, the C12 cube-mean tolerance 0.02, the C14 open-bucket stand-in 1e9
  years, the C17 severity-scale bounds 100 to 1e7 EUR, the C06 unemployment dead band 0.1, the C10 correlation grid bounds, the C15
  and C18 UR floor. The C20 `(-1e9, 1e9)` stand-in range, which every dimensionless C20 key could reach, WAS the defect class by the
  letter of the rule and is rewritten in the second fix below.

### The fix of task T6 after its review (2026-11-16)

The opus review of T6 (CHANGES REQUIRED) found 20 of 120 sampled listing-classed entries wrong (16.7 percent), four majors and nine
minors, and no literal of the defect class in substance. What the fix did:

- **Two classes** (`stated-assumption`, `run-budget`; the main session's decision on the review's question Q1) and the exit code of
  `scripts/smoke.ps1` under Windows PowerShell 5.1 (`exit $LASTEXITCODE` after each native call; a test runs the real script with stub
  checks under `powershell.exe`).
- **Every listing-classed entry reread in its code line** (1,508 entries, module by module): 570 of the 2,067 entries changed in
  class, unit or reason, 398 of them in class. A literal that shares a line with another meaning (a repricing time and its share, an
  effective rate and a correlation, a PD and a test level) is classified one by one, never with the line's unit. `unit-conversion` is kept
  for a literal that converts one unit to another (percent, basis points, days per year, a tenor label to years).
- **Three `outside` reasons were false** (`cases/c15/page`, `cases/c08/page`, `cases/c11/page` compute a value of their own); they join the
  `method` list with 19 literals classified, so the lists are 175 method, 27 parameter and 75 outside (202 walked, 2,086 literals).
- **A reason that quotes code quotes its own line.** `tests/test_unit_constants.py` checks that the `(code: ...)` of every reason is on the
  line of its literal. The correctness of the words stays with the reviewer.
- **Open after the first fix, closed by the second fix below:** the C20 stand-in range, the C02 and C21 prefix fallbacks (m6) and the C15 page threshold (m8).

### The second fix of task T6 (2026-11-16)

The re-review of the fix (CHANGES REQUIRED: a fresh sample of 150 read in its functions, 4.0 percent wrong overall but 5 of 60 in the 939
entries the first fix had confirmed from the code line alone) left three code findings, three run timeouts, 197 hedged units and a stratum
to reread. What the second fix did:

- **Three code findings rewritten against their source, each with a test** (`tests/test_t6_code_findings.py`). The C20 bake no longer
  compares a fixed interval with the observables: `expected_ranges` checks the declared ranges in the release bake and, in a subsample run
  (the tests), records the declared range of each observable without judging a subsample against it. No manifest form changes, so the
  contract version stays. The C02 and C21 `expect_ranges` match each key prefix explicitly and raise `ExpectationError` for a key of none
  of them. The C15 page reads the EVE threshold from `models.THRESHOLDS` (`eve_threshold()`), no copy of 0.15.
- **Three run timeouts to `run-budget`** (`RUN_MS` of C01, C04 and C05) and a test that every `RUN_MS` literal is one.
- **No unit hedges.** The 197 units containing the word "or" are split one literal one unit (an expected-range key names the unit of its
  own observable; a line with two roles has one entry per role), and a test fails any unit with the plain word `or`.
- **The 939 line-confirmed entries read in their enclosing functions**, module by module (the whole function up to 45 lines, else the
  window around the literal with its signature), each corrected where its unit, class or reason was not its own, and the re-review's error
  kinds swept over the whole baseline: a unit of the computed result instead of the literal, one reason covering literals of different roles, a
  conversion factor checked against its arithmetic, a citation the module does not make (those literals are `stated-assumption`).

### The third fix of task T6 (2026-11-19)

The third review found every code finding closed and 3 errors in 60 (5.0 percent) in the stratum of entries once confirmed by their
code line alone, against the rule of under 5 percent in each stratum. What the fix did:

- **Eight entries**: the four `SWAP` reasons say what the code at `c22_validator.py:1104-1107` does (a fraction of the gap between the
  true PDs of grades 3 and 4); C15 `cpi` 2.5 is a `stated-assumption` (percentage points); the two C12 `IID_CRITICAL` values are
  `ratio`; C13 `ecdf_step` is `probability`. Three sweeps over the whole baseline found 4 more entries: C22
  `other_studies_above_size` (a count of studies, its unit said rejection rate), the C17 exceedance axis (unit "decades of EUR",
  now decades), and the pattern prefixes that named several roles (the penalised regression `C_GRID` was filed as a learning rate).
- **C02 planted run**: a planted run records the declared ranges and compares none (the form of C20 and C10); the strict path is
  unchanged. The guards refuse any literal interval in the bake paths and assert what `expectations.check` is called with.
- **Units**: 38 units that listed several meanings (17 C01, 19 C06, 2 C08) are one unit each; 44 units with a comma inside a
  parenthesis were reworded, and a guard refuses "as its key", a semicolon and a comma inside a parenthesis.
- **Reasons**: where a reason hedged between roles with "or", the code line decided (C04 and C22 by key, C05 by the cited source,
  C15 margins by item kind, C22 correlations by true or assumed); a guard allows "or" only in a quoted phrase.
- The baseline keeps 2,083 entries for 2,083 literals.

## T3, what the bake does (release 1.02.000, unit E0)

Decided by the main session on 2026-11-29 and built in this unit; the re-bake of every case is the release's, once, on engine 1.5.0.

- **The choke point.** `write_artifact(root, "<case>/<file>", artifact, ...)` takes the case from the first segment of `rel`, loads the
  specification once per process (`unit_gate.load_spec`, validated, cached by path; `stages/export.unit_spec`), and, when a pair of the
  case matches the file, judges a plain copy of the document (numpy scalars and arrays as Python numbers, NaN kept: a float32 or an
  integer element is not a number to the gate). A file no pair matches, and a case with no entry, are written as before and count
  0 pairs. The entry `write_artifact` returns gains `units`: `{pairs_checked, blocking, advisories}` of that file (`blocking` is
  always 0: a blocking violation raises before there is a verdict).
- **The manifest.** `core/manifest.py::build_case_manifest` states `contract.units` beside `expect`, from the verdicts the export
  stage kept for the artifacts the manifest lists (a per-process ledger keyed by case, section and file, because six case modules
  copy the fields of a models entry and would drop a field the entry carries): `files_checked` (the artifacts with at least one pair
  judged), `files_written` (every artifact written through the gate's door, judged or not: C13 and C20, judged through their hooks, state
  `files_checked: 0` beside `files_written: 7` and their `bake_only` verdict), `pairs_checked`, `blocking`,
  `advisories` (`class`, `pair`, `method`, `file`, each once) and, apart, `withheld` and `bake_only` (the same three fields). The
  `units` field of an entry never reaches an artifact entry of the manifest. **The block is optional** in the schema
  (`case-manifest` 2.1.0, a minor step by ADR-0080; `api` 42.1.0; the required `files_written` inside the block is the minor step `case-manifest` 2.2.0, `api` 42.2.0, since no committed manifest carries the block): the committed manifests were baked without it and stay valid until
  the release re-bake, and a later unit makes it required (a major step). `scripts/check_units.py` reads `contract.units.withheld`
  and fails on a `blocking` or `violations` value above 0.
- **The bake-only hooks.** The specification's `bake_only` entries name the hook and the reason, not the arrays, so each hook module
  holds its own pair and calls the same function (`export.judge_pairs`): `cases/c13/measure.py::check_units` judges each replication's
  desk VaR by tail level (`var.<m>`) against that replication's own daily loss (`-HPL`), series kind, and `measure` records the
  variant's verdict; `cases/c20/fits.py::check_units` judges the holdout PD of every fitted rung (`pd.<m>`) against the 0/1 labels,
  binary kind with the `[0, 1]` domain, called by `fit_rungs` for each frame. A blocking violation raises.
- **The withheld windows.** `cases/c11/documents.py::check_withheld` runs when `build_window` builds a window whose realised loss is
  withheld: the `withheld` pairs of the specification are judged on a view of the document that carries the realised series read
  from the data root, the document itself keeps `loss: null`, and the verdict (pairs checked, blocking count, advisory classes with
  pair, method and window file) is recorded for `contract.units.withheld`. Never a range, a minimum or a maximum of the series, and
  not the range of the predictions either. A withheld window no `withheld` glob matches is an error, not a skip.
- **A NaN is not a missing value** unless the document states it. C11's `undefined-on-days` ES levels are written as `None` at their
  source (`level_result`), so the gate records `missing_prediction`; a NaN the document does not state is a computation that failed
  and blocks. The bakes of this unit's five cases report every non-finite value met at a prediction path in the unit's report.
- **The writers of `data/derived/` that do not go through `write_artifact`** (decision 6): the manifests (`write_json` of each case
  module and `pipeline._guard_manifest`), the source records and checksums of a case (`raw-sources`, `SHA256SUMS.txt`, C10
  `SOURCES.txt`), `data/derived/manifests/index.json` (`pipeline.write_index`), `readiness.json` (`core/readiness.py`), the contract-1 family
  declarations (`io/contract.py::export_contracts`, written to `data/derived/contract/`), the governance documents
  (`governance/bake.py`) and `benchmark/methods-compared.json` (`benchmark/methods.py`). Each carries no prediction: a manifest,
  a checksum list, an index, a readiness verdict, a family declaration and a governance register hold counts, names and hashes; the
  benchmark copies the metrics of documents that already passed the gate and holds no series. A scan of the benchmark, readiness, governance, index and contract-family documents (the first elements of each list) finds no list of
  numbers longer than four elements. C11's forecast cache (`cases/c11/forecast.py`, `conformal.py`) and C12's ORE inputs
  (`cases/c12/ore.py`) write outside `data/derived/`.

### After the review of unit E0 (unit E0-x, 2026-12-03): what the gate does inside the bake

- **The order of checks in `write_artifact`.** (1) The gate judges the document as written: `export.as_written` rounds every finite float
  with `compact` itself (keys the case leaves `exact` are not rounded) and keeps NaN and infinity raw, so a domain or a `bound` is compared
  on the value `compact` will write (a probability one unit in the last place above 1 is written as 1.0 and passes; one that stays outside
  after the rounding, or sits under an `exact` key, is refused) and the non-finite checks still see the raw value. (2) `compact`. (3) The
  schema. (4) The write. The observable ranges are computed from the same written view, so the bake and `scripts/check_units.py`, which
  reads the committed (already rounded) documents, judge the same numbers.
- **A document wrong for one pair and malformed for another** (F11). `check_document` judges every pair it can read before it raises on one
  whose path finds nothing: the `UnitGateError` carries the violations found (`violations`) and the message of each unreadable pair
  (`errors`). `write_artifact` raises a `UnitGateRefusal` naming both when a readable pair refuses; a document that is only malformed is
  still named by its schema first. Nothing is written in either case.
- **An absent target is a `None` the case writes on purpose, never a NaN** (F4). A NaN or infinity in a target is the blocking class
  `non_finite_target` (it names the pair, the method and the target path); the same target with the value written as null is judged
  with that value left out. A `bound` pair has no target.
- **The message of a withheld pair** (F6) states the pair, the method, the class and the prediction's range, and never the target's
  widened range or any count of the withheld series: inverting that range recovers the minimum and maximum of the series.
- **The ledger** (F7). The verdicts a manifest states are those of the bake that wrote it: `pipeline._guard_manifest` calls
  `export.clear_case` first, so two bakes of one case in one process (`run.py all` bakes every case in one) state the block of one.
  Other cases' verdicts are kept.
- **What a failed bake leaves** (F9). Nothing. Before a case bake `pipeline._guard_manifest` snapshots `data/derived/<case>/` under
  `<CAOS_TEMP_ROOT>/bake-snapshots` and, when the bake raises for any reason (a gate refusal at the k-th artifact, a schema violation, the
  manifest check, an exception of the case, a keyboard interrupt), restores the folder byte for byte and removes what the bake added
  (a folder that did not exist is removed). A successful bake drops the snapshot, which is removed in every outcome unless the restore
  itself fails (the error then names the kept snapshot). Without `CAOS_TEMP_ROOT`, or with it inside the repository, the bake refuses to
  start. Other cases, the manifests (staged as before) and the raw data are never touched.

### After the review of unit E0, part two (unit E0-y, 2026-12-03): the pairs the gate did not read

- **A method no pair reads is reported** (F1, class `method_without_prediction`, advisory). `check_document` groups the pairs of a file by the
  path up to their `<m>` segment, finds every key at that position anywhere in the document, and reports each key that none of the group's
  pairs binds to a value, naming the group's first pair, the file and the method. A key that states its own absence is not reported: a null
  value, or a map holding a `reason` text and no prediction (C17 `sla_mean_corrected` under an infinite-mean severity: `summary: null` beside
  its `reason`). A map with no reason, or an empty one, is reported: it has moved shape in silence. A key bound in one element and stated
  absent in another is bound. The committed tree gives zero instances (`test_the_committed_tree_holds_no_method_without_a_prediction`), and
  the same test with the second C17 path removed finds the six methods (`test_the_committed_tree_test_fails_when_the_second_c17_path_is_removed`).
  The manifest records it: `case-manifest` 2.3.0 (minor, `api` 42.3.0) adds the class to the enum of `$defs/unitAdvisory.class`.
- **C17.** The pair `c17-capital-quantile` reads `capital.<m>.capital_eur.*` (four methods); `c17-capital-quantile-summary` reads
  `capital.<m>.summary.capital_eur.*` (the scenario and the five severity-loss-approximation variants), so the ten methods are bound in the
  three files where every method has a capital and nine in `xi-1-1.json`, where `sla_mean_corrected` states in every cell that the mean does not exist.
  `c17-calibration-fit` (`series`, EUR, domain [0, null]) reads `calibration.fit.fitted_quantiles_eur[]` against the four published severity percentiles.
- **The pairs added** (the count is the committed documents each one judges; `test_every_pair_of_e0y_binds_the_committed_documents_it_matches`):

| Case | Pair | Kind and why | Files |
|---|---|---|---|
| C05 | `c05-golden-published` | `scalar` per cell (`group_by`), unit percent as printed: the printed tables run from 0.03 to 13.14, so one widened range over the 204 cells would be too wide to see a unit error | 1 |
| C06 | `c06-term-structure-cumulative`, `-marginal`, `-hazard`, `c06-account-origination`, `c06-account-current` | `bound` [0, 1]: a projected PD curve has no realised counterpart (the backtest pairs cover the rows that do) | 6 each |
| C03 | `c03-sequential-defaults` | `scalar` per vintage with `slack` 9 and its reason, domain `[0, null]` (a count; E0-z G4) | 5 |
| C08 | `c08-downturn-lgd` | `scalar` per row: one downturn LGD repeated in every row, each against its own realised crisis LGD (a `series` reports a constant prediction) | 6 |
| C11 | `c11-conformal-var`, `c11-conformal-es`; withheld `c11-withheld-conformal-var`, `-es` | `series` against the realised loss (file pairs on the two published windows, in memory on the four withheld) | 2 each, 4 each |
| C12 | `c12-discounted-expected-exposure`, `c12-eepe`, `c12-cva`, `c12-dim` | `series` (exposure, DIM) and `scalar` (EEPE, CVA) against the ORE run, domain [0, null]; DIM only in `with-im.json` | 5, 5, 5, 1 |
| C17 | `c17-capital-quantile-summary`, `c17-calibration-fit` | as above | 4 each |
| C18 | `c18-rosenberg-schuermann` | `scalar` against the high end (0.40) of the published range with `slack` 2 (range [-0.4, 1.2]), not a `bound`: a case value outside the published range, a negative overestimate or a value several times the published one is a finding of the case, not a unit error (E0-z G5: it replaced `-low` and `-high`, whose ranges [0, 0.6] and [0, 0.8] would have refused those findings) | 1 |
| regulatory | `regulatory-official-examples` | `series` per example (`group_by`), see below | 1 |

- **The regulatory document** has the case id `regulatory` (the bake judges `regulatory/calculators.json` under that id) and
  `scripts/check_units.py` reads its folder as a case (`CASE_DIR` names it; a folder without an entry fails). One pair: each official example's
  recomputed `outputs[].value` against the range of its printed `published[].value`. The gate cannot join two lists by name, so the pair is
  coarser than the contract checker's per-name comparison at 1e-9 (`check_regulatory`, which stays). It sees a whole example written in
  thousands, not one output. The outputs with no printed value are `addon_eur`, `addon_usd` and `pfe` (example 1), `pfe` (examples 2 to 4),
  `maturity_factor` and `pfe` (example 5); the two output-floor examples publish all their outputs
  (`test_each_regulatory_example_names_its_outputs_without_a_published_value`).
- **The pair model gains `slack`** (decision of 2026-12-03). A `series` or `scalar` pair may declare `slack` k (a finite number of at least 1,
  default 1) that multiplies the widening: `[lo - k span, hi + k span]`, `[t - k|t|, t + k|t|]`, `zero_scale` times k. A `slack` is at most 10 (E0-z G3: one entry cannot switch the range rule off; the loader refuses a larger one, and a test lists every pair that declares one: C03 9, C18 2). A `slack` above 1
  needs a `slack_reason` and a `slack_reason` needs a `slack` above 1 (the loader refuses one without the other); a `binary` or `bound`
  pair refuses both keys. The gate stays loose and about units: a method may be badly wrong and be reported as badly wrong, and an honest
  inaccurate prediction is never refused. Two uses of the word are kept apart: `RANGE_SLACK` is the default one full range, `slack` is a pair's
  own declared widening. C03 uses it once: `c03-sequential-defaults`, `scalar` per vintage (`group_by outputs.sequential.vintages[]`),
  `slack` 9 (the range reaches ten times the observed count): the model predicts between about a third and 2.3 times the defaults observed
  across the 15 vintages of the five committed documents, and a count in another unit is two orders away. With the default slack five
  honest vintages would be refused: fy2011-14 elements 1 and 2 (2544.70 and 2506.18 against widened ranges up to 2544 and 2480), fy2015-17
  elements 0 and 1 (4886.01 and 4742.31 against 4268 and 4388), fy2018-20 element 2 (2024.88 against 1888); as a `series` the pair would refuse three documents.
- **A null container is a stated absence** (decision of 2026-12-03). An explicit JSON null met on the way to a prediction (`outputs.conformal: null`
  in a partial bake, a rung's `summary: null` beside its `reason`) is a missing value: the pair records `missing_prediction` for the file
  and judges nothing there, and a method key so null is not a method without a prediction. A key that is missing still raises (the shape moved).
  On the target side a null container is a null target value for every kind: left out of its range, and a target of nulls only is an error, as
  for a null target value. Effect on the committed documents: three advisories, C04 `moodys.json` `outputs.pd.d4` and `outputs.pd.keep` (no default
  page) and C17 `xi-1-1.json` `sla_mean_corrected` (4 of 4 predictions null); advisories 70 to 73.
- **C11 conformal forecasts.** `c11-conformal-var` and `-es` (file pairs, `fx-2008` and `rates-2022`) and `c11-withheld-conformal-var` and `-es`
  (the four withheld windows, judged in memory by `check_withheld` on the view that carries the realised series; a window built without the
  block records the advisory and judges nothing). The refusal of a withheld conformal pair states the pair, the method, the class and the
  prediction's range only, never a number derived from the realised series (tested on a planted refusal at four and six significant digits).
- **A limit.** `c12-dim` is caught at x1e6 only: the profile decays towards 0 at the end of the trade, so at x100 and x1000 its tail stays inside
  the widened range and "a prediction partly inside passes" (CT-2402). The EEPE and CVA scalars of the same document catch x100.
- **F3: a failed computation is not a stated gap.** `c04_agency._strict` writes `None` only where its mask says the value does not exist by
  design and keeps any other NaN or infinity, which the gate then refuses before `compact` would write a null. Masks: `outputs.pd`
  (`_Rates.absent`, a cell with no ratings or a cohort without the page; a NaN where ratings exist is kept, where it used to be zeroed out of the
  pooled counts and written as null) and the PD vectors of `outputs.generators.<m>.pd_*` (None throughout only when the page has no default
  category, Moody's: 63 nulls in `moodys.json`; a non-finite exponential is kept). The lifetime columns, which no pair reads, keep their rows
  without ratings as `None` under an explicit `True` mask. `_num`, `_floats` (and `c04_bounds._f`) stay for values no pair reads: nothing in
  `outputs.rungs[].bounds` or `withdrawal_bounds` is a pair path, so a null there hides nothing from the gate, and `compact` writes the same
  null for a NaN. The proof at function level: rebuilding the three agency variants from the data root before and after the change gives
  outputs with the same hash and the same null counts (416, 596 and 515), equal to the committed documents.
- **F10: every PD the bake scores against a target is judged.** `c20/fits.judge(label, pds, labels)` runs `check_units` and records the
  verdict under its label in `bake_only`. Judged: the base fit (as before), the planted-leak rung with its leaking column intact and permuted
  (`v_leak`), each rung's seed refits on the holdout (`v_seeds`), the PDs under every shipped and applied shock (`v_shock`, on the rows' labels), under
  the shifts (`v_shift`, raw and calibrated) and under each scale of the zeros-kept noise (`v_perturb`). Not judged, by design: the bootstrap
  refits of `v_seeds` (their PDs only feed an attribution, nothing is scored against a target) and the engine's own perturbation curve (its PDs
  are computed inside the engine).
- **F12: no stand-in prediction.** `cases/c06/backtest._row` and the two decile builders raise (the bake refuses, naming the row) when a
  prediction is missing; the value `1e-9` is never written in its place. No committed C06 document holds it in a lifetime or decile row (252
  lifetime rows and 180 decile rows searched in the six dates). A genuinely tiny clipped prediction is a number the case made and is kept.
- **Counts of `scripts/check_units.py`**: before the unit 21 cases, 141 documents, 169 pair checks, 70 advisories, 0 blocking; after,
  22 cases, 142 documents, 242 pair checks, 73 advisories, 0 blocking.

## What it does not do

It does not judge accuracy, never fails an honest method for being wrong, and never reads or writes a withheld series' range. It
does not walk integer literals (scenario counts, milliseconds); the rule names float literals.

## Effort and order

The sizing's estimates: CONTRACT 3 about 4 to 5 days of implementer time, CONTRACT 3b about 4 to 5 days, the review of 1,161
method literals and 456 parameter literals the dominant cost (a pattern first pass, then a reviewer). Order in `tasks.md`. The
manifest field means one re-bake of the 21 manifests: it is the single re-bake of release 1.02.000 (T3 shipped the code and the optional block; the release run writes the documents).

## The web side of the manifest block

The web declares the block `contract.units` in `frontend/src/lib/contract.types.ts` (`MANIFEST.contract` is a map of source summaries with the one named key `units`, whose kind `CONTRACT_UNITS` lists its keys and marks `withheld` and `bake_only` optional) and holds it against the schema file in both directions in `frontend/src/lib/contract.test.ts`, so a block the pipeline writes and the web does not declare, or the reverse, fails there. Where the web lists the sources of a case (the evidence line of the Findings view, the sources note of the Context view) it reads `contractSources(manifest)`, every key of `contract` but `units`; `unitsVerdict(manifest)` gives the verdict or null for a manifest baked before the gate. The web does not show the verdict to a reader in this release step: where it is shown is a later unit's decision, and a manifest with or without the block renders the same text (`frontend/src/workbench/manifest-units.test.tsx`).

### After the second review of the unit (unit E0-z, 2026-12-03): the findings G2 to G7

The second review (`wip/contraste/review-e0-fixes-2026-12-03.md` in the coordination repository) read the fixes of the first with planted
documents. G1 (cases baked at the same time lost their staged manifests) is the staging fix of `82afaadc`; the other six are here.

- **A null container is a stated absence only where a pair declares it** (G2, narrows "A null container is a stated absence" above). The
  gate counts, per pair and per file, the bindings of the prediction that reached an explicit null container and the ones that reached a
  value (a leaf, null or not). Some null among judged ones: `missing_prediction` for the null ones, as before (C04 `moodys.json`
  `outputs.pd.d4` and `.keep`, C17 `xi-1-1.json` `sla_mean_corrected`, by design). EVERY binding null, which is what a defect that nulled
  every value leaves (planted: a C04 `sp.json` with all four PD definitions null; a C11 window with `outputs.conformal: null`): the pair raises
  the error it raised before the rule, "resolves to nothing", unless it declares `absent_ok: true` with a non-empty `absent_reason`. The rule
  holds per method map (all methods null raises, one among ten is an advisory) and per group (`group_by`: every group null raises). A withheld
  pair judged in memory follows the same rule on the in-memory view. The loader refuses one key without the other, and `absent_ok` other
  than `true`. The error is a plain `UnitGateError` (the gate cannot read the document), so at the bake the schema names the defect first when it can.
  Only the four C11 conformal pairs declare it: a partial bake (a subset of windows or models, as the tests run) builds no wrapped forecasts
  and writes `outputs.conformal: null`, a full bake always builds them. To close the hole that declaration leaves, `cases/c11/bake.py` refuses a
  FULL bake (every window, the three wrapped models among its models: the condition under which it computes `wrapped`) whose window document
  has no conformal block, naming the window, after the documents are built and before the windows are written (the models document is
  written earlier, and the case guard restores the folder).
- **Slack, count and C18** (G3, G4, G5): see the pair table and the slack bullet above. The C18 range [-0.4, 1.2] takes the committed 0.3376, a negative
  overestimate and a value of 1.0, and refuses 33.76 (percent).
- **G6, left as it is**: the C06 outputs schema declares `predicted_cumulative_pd` as `{"type": "number", "exclusiveMinimum": 0,
  "exclusiveMaximum": 1}` in both `c06LifetimeBacktest.rows[]` (`docs/contracts/schemas/c06/variant-reporting-date.schema.json` lines 1140 to
  1144) and `c06DecileCalibration.rows[]` (lines 1460 to 1464), with no null alternative, so a null prediction cannot be written beside
  its `reason` without a schema change, which this unit does not make. The refusal of F12 stays (`cases/c06/backtest._no_prediction`). The day the
  schema takes a null there, the row writes `None` with its reason and the gate records `missing_prediction`.
- **Putting a kept snapshot back** (G7). `python data-pipeline/run.py restore-snapshot <snapshot folder> [--output <root>] [--force]`
  (`pipeline.restore_snapshot`). Procedure after a bake killed outright (the bake logged the snapshot and this command when it took the snapshot):
  1. Stop every bake of the case (the check below is a guard, not a substitute). Export `CAOS_TEMP_ROOT` as the bake had it.
  2. Run the command with the snapshot folder `<CAOS_TEMP_ROOT>/bake-snapshots/<case>-<pid>-<8 hex>` and the bake's `--output` (none for the
     committed `data/derived`). A bake killed after it rewrote an artifact leaves a file newer than the snapshot, so the command refuses
     and says so; add `--force` once the process is dead.
  3. It checks: the path is a folder directly inside `bake-snapshots`; the name parses as `<case>-<process id>-<8 hex digits>`; the case is a built
     case of the registry; the output root exists and `<root>/<case>` is a folder directly under it (a link or junction to elsewhere is refused);
     no file of that folder is newer than the newest file of the snapshot (unless `--force`). Nothing is touched on a refusal.
  4. It copies the snapshot to `<root>/.restore/<case>`, verifies the copy file by file (names, sizes, SHA-256 of the bytes), swaps it for the
     folder, verifies the folder again, and only then removes the snapshot and the staging folder. A failed check keeps the snapshot and says so.
     It prints what it restored (case, files, bytes, snapshot and target). The manifests are not part of a snapshot: after a restore, `git status`
     on `data/derived/manifests` tells whether the kill came during the move of the manifest.
  The bake's error and log lines that name a snapshot (the log line at the snapshot, the error of a failed restore) state this command with
  the snapshot and the output root.
- **Counts of `scripts/check_units.py`**: before this unit 22 cases, 142 documents, 242 pair checks, 73 advisories, 0 blocking; after, 22 cases,
  142 documents, 241 pair checks (the two C18 pairs became one, and each judged the one file), 73 advisories (the three by-design ones among
  them), 0 blocking.

## T7, the gate goes live (unit E12)

- **The block is required.** Every committed case manifest carries `contract.units` (proved by `test_adversarial_ct2404_every_case_manifest_of_the_committed_tree_carries_its_block`), so the schema lists it under `contract.required`: `case-manifest` 3.0.0, `api` 50.0.0 (ADR-0080: a newly required key of a closed object is a major version). `scripts/check_units.py` fails on a manifest with no block, on a malformed block and on a withheld case with no withheld verdict; the regulatory document has no manifest and `data/derived/manifests/index.json` is not a case manifest.
- **The case pages are generated.** The "Units gate" block of `docs/cases/<case>.md` is written from `data-pipeline/config/unit_pairs.json` by `scripts/make_unit_sections.py` (`--check` fails on drift), so a page cannot disagree with the specification. The specification holds 61 domains today (21 when T2b measured it).
- **The plants.** `tests/product_plants/test_adv_units.py` (the plants that need the pipeline), `tests/adversarial/test_adv_units_shipped.py` and `tests/adversarial/test_adv_unit_constants.py` (standard library only) plant the defect of every requirement CT-2401 to CT-2430, with the guard removed, in a throwaway copy and run the gate on it; `validation.md` names each one.
