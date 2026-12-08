# The two data contracts, the sources and their licences

Contraste is real only if its data flows through two enforced contracts and every input carries its licence. A third gate, contract 3
(and 3b), holds what neither contract sees: that a method's answer is in the units of its question (sections below).
The design is section 2 of [the SDD](../design/SDD.md); the requirements and their gates are in
[`../design/features/contracts/requirements.md`](../design/features/contracts/requirements.md).

![Data in, artifacts out. The source registry and the fetch script feed a licence manifest with a hash for every file. Contract 1 states what may enter, in eight families, and rejects, flags or excludes each record. Contract 2 states what the pipeline commits: manifests, model records and variant artifacts with their lineage. Guards in CI and the web's two-way contract test hold both.](../figures/architecture-data-contracts.svg)

*Figure: the whole of this page in one drawing. Read `data-pipeline/config/sources.json` (the registry), `fetch.py` and the
licence manifest with the hash of every file, then contract 1 (the eight families and the three verdicts reject, flag and
exclude), then contract 2 (the manifests, the models artifacts and the variant artifacts with their lineage), and the
checks that hold both. It is the app's fifth architecture drawing (`frontend/src/architecture/05-data-contracts.svg`),
entry `architecture-data-contracts` of `docs/figures/figures.json`.*

## Sources, licence classes and the data root

`data-pipeline/config/sources.json` declares every data and scenario source the plan names: the publisher, the
landing page, the verbatim fragment of its licence or terms, the redistribution class, the access method, the cases
that read it, and the open questions (anything the research could not confirm at a primary page stays marked
UNVERIFIED). The four classes:

| Class | May a case read it? | What the repository and the web may carry |
|---|---|---|
| mirror-allowed | yes | raw rows (with attribution where required), aggregates, results |
| derived-only | yes | only aggregates, fitted parameters and results; never rows |
| link-only | no | a link to the publisher |
| unusable | no | a link at most, with the reason |

`data-pipeline/fetch.py <source>` downloads a source into the device data root, at
`<data root>/raw/<source>/<file>`. The data root is the environment variable `CONTRASTE_DATA` or the `--data-root`
argument; a root inside the repository is refused. Each file is hashed while it streams, and the licence manifest
`data/sources/manifest.json` records the URL, the retrieval date, the class, the licence text, the SHA-256 and the
byte count. The manifest pins each hash: a later fetch that finds other bytes fails and names the file, unless
`--refresh` accepts the new release (and the diff shows it). A source behind a registration is placed in the data
root by hand and the fetcher only hashes and records it.

## Contract 1, ingestion (raw to pipeline)

`data-pipeline/pipeline/io/contract.py` declares eight families. Each family lists its fields (kind, unit, range or
allowed values, required or not, and what happens when one is missing), its rules across fields or across the
records of a group, and the dataset parameters it needs.

| Family | What it carries | Rules beyond the field ranges |
|---|---|---|
| `scored_sample` | one row per obligor or account at its observation date: target, optional score, PD, grade, segment, protected attribute; the case adds its features | unique per identifier and date; a missing feature is flagged |
| `loan_panel` | one row per account per reporting date: dates, balance, limit, EIR, days past due, default, prepayment and write-off flags, workout cash flows | origination on or before reporting; a revolving limit covers the balance; a workout cash flow carries its date; a rise of days past due above 31 per month is flagged; an open workout at the cutoff is excluded and counted |
| `rating_history` | one rating per obligor and date, on a declared scale that includes D | a withdrawn rating (WR) is excluded, censored or kept as a state, as the case declares, and counted |
| `market_series` | one value per series and date, as a return, a log return, a level or a decimal rate | a gap over five business days is flagged; nothing is forward-filled across a forecast date |
| `curve` | one rate per curve date and tenor, with its compounding | tenors strictly increasing within a date; a rate outside [-0.05, 0.30] is flagged |
| `balance_sheet` | one amount per item, currency (USD, CLP, CLF, EUR) and repricing band (the 19 bands of SRP31.96 Table 3), with its behavioural class | a core share or core maturity above the SRP31 Table 4 cap is flagged, and the engine applies the cap |
| `loss_events` | one row per operational loss event, with its Level 1 event type (OPE25.17 Table 2) | a loss below the collection threshold is rejected (truncation is modelled, not hidden); a recovery above its loss is flagged |
| `macro_path` | one value per scenario, variable and date, with the date the path was published | a path published after the model's observation date is rejected (no look-ahead) |

Values are parsed strictly by their declared kind, so text read from a CSV becomes the declared number or date or
is rejected; nothing is clipped, filled or guessed. `validate()` returns the accepted records, the rejected ones
(every violation with its field, value, expected range and policy), the flagged ones, the excluded ones and the
columns it ignored. The declarations are exported to `data/derived/contract/`, where the web reads them for
bring-your-own-data, and `frontend/src/lib/contract.types.ts` mirrors them; `frontend/src/lib/contract.test.ts`
checks the export against the mirror in both directions.

## Contract 2, artifacts (pipeline to web)

`data-pipeline/pipeline/core/manifest.py` builds three documents, each with a versioned schema id:

- `data/derived/manifests/index.json` (`contraste.index/v1`): every case with its bilingual title and category, and
  the case the App opens on;
- `data/derived/manifests/<case>.json` (`contraste.manifest/v1`): the case's question, its sources, the seed, the
  engine versions, the contract-1 report of its inputs, its expected ranges, and one entry per variant (title,
  regime, truth status, artifact path and bytes, lane and gate verdict);
- `data/derived/<case>/<variant>.json` (`contraste.case/v1`): the model record of every rung, the outputs, the
  `TestResult` rows from `riskvalidation`, the impact (capital, provisions, liquidity, IRRBB), the findings (S1 to
  S4, each citing the tests that evidence it), the provenance and the lane.

`build_artifact` refuses, before anything is written, a lineage that includes a link-only or unusable source or a
source never fetched (no hashes vouch for it), and checks every block: test rows are exactly `TestResult` rows with
a reference, an H0 and a policy version; findings cite tests present in the artifact; impacts are finite with a unit
and a bilingual label. The provenance block is written from the same lineage object that was checked.

## Contract 3, units (the runtime gate)

Contracts 1 and 2 ask whether the data may enter and whether the artifact is well formed. Contract 3 asks the question neither asks: is a
method's answer in the units of the question it was asked. A PD written in percent (22 for 0.22) or a capital written in thousands passes both
schemas; it does not pass this gate. It is the binding rule `units-gate` of the product line, in the product as the feature
[`../design/features/units/`](../design/features/units/requirements.md), and it is never an accuracy gate: a method may be badly wrong and be
reported as badly wrong.

`data-pipeline/pipeline/stages/unit_gate.py` imports the standard library only, so the bake and `scripts/check_units.py` (which loads the file by
path) judge with one function. A **pair** of `data-pipeline/config/unit_pairs.json` names a prediction path and a target path in a document of a
case (`outputs.rungs.<m>.reliability[].pd`: `[]` walks an array, `<m>` walks a map and names the method in every message) with the **kind** of
target and the unit in words.

| Kind | Target | Range a prediction must reach |
|---|---|---|
| `series` | an observed series | the series widened by its full span on each side, `[lo - k span, hi + k span]` |
| `binary` | a 0/1 outcome reported as bin or cohort rates | the label's domain widened by its span, `[-1, 2]` |
| `scalar` | one known truth `t` | `[t - k abs(t), t + k abs(t)]`, and `[-k zero_scale, k zero_scale]` where `t` is 0 |
| `bound` | a prediction that is not an estimate of its target | not compared with a target: finite and inside the declared `domain` (with a `reason`) |

`k` is 1 (`RANGE_SLACK`) unless a `series` or `scalar` pair declares a `slack` between 1 and 10 with its `slack_reason` (C03 sequential defaults 9,
C18 Rosenberg and Schuermann 2). A pair whose observable is bounded by its definition (a probability, a rate, a share, a coverage: `[0, 1]`; a count
or an exposure: `[0, null]`) declares its `domain` with a one-sentence `domain_reason`. An entry of the specification is one of `pairs`, `bake_only`
(the predictions never reach an artifact beside their target: the hook that judges them), `withheld` (pairs judged in memory because the target may
not be published) or `not_applicable` (one sentence on why nothing is predicted and scored).

| Class | Meaning | Effect |
|---|---|---|
| `non_finite_prediction` | a prediction is NaN or infinite | blocking |
| `non_finite_target` | a value of a target is NaN or infinite (an absent target is a `None` the case writes on purpose) | blocking |
| `prediction_outside_observable` | every nonzero prediction lies outside the target's widened range (an exact 0 is the same number in every unit and is not judged) | blocking |
| `prediction_outside_domain` | any prediction of a pair with a `domain` lies outside it, element by element | blocking |
| `degenerate_constant_prediction` | the prediction is constant while the target varies | advisory, recorded |
| `method_without_prediction` | a key at a method position that no pair of its file reads and that states no reason for its absence | advisory, recorded |
| `missing_prediction` | a prediction is null, or a container on the way to it is an explicit null (a pair may declare `absent_ok` for the whole prediction) | advisory, recorded |

**Where it runs.** (1) In the bake, at the one choke point: `stages/export.py::write_artifact` (38 call sites in the 21 case modules and the
regulatory calculators) judges the document as the case built it, before `compact` writes NaN as null, before the schema and before a byte is
written; a blocking violation raises `UnitGateError` naming the case, the file, the pair, the method and both ranges, and a bake that fails for any
reason restores the case folder from a snapshot. (2) In memory, with the same function, where a prediction never reaches an artifact beside its
target: the C13 desk VaR per replication (`cases/c13/measure.py::check_units`), every C20 PD scored against labels (`cases/c20/fits.py::judge`)
and the C11 windows whose realised loss is withheld (`cases/c11/documents.py::check_withheld`, which records the verdict only, never a range, a
minimum or a maximum of the series). (3) Over the committed documents: `scripts/check_units.py`, in `ci.yml`, `deploy-pages.yml` and
`scripts/smoke.sh` and `scripts/smoke.ps1`, without installing the pipeline.

**The verdict is in the manifest.** `contract.units` of `data/derived/manifests/<case>.json` states `files_checked` (the artifacts with at least one
pair judged), `files_written` (every artifact written through the gate), `pairs_checked`, `blocking` (always 0: a blocking violation stops the bake
before there is a verdict), the advisories as class, pair, method and file, and apart the `withheld` and `bake_only` verdicts. The block is
required since `case-manifest` 3.0.0: every case was re-baked through the gate, a manifest without it no longer validates and
`scripts/check_units.py` fails on it. `data/derived/manifests/index.json` is the index (`case-index`), not a case manifest, and holds no block. The case pages
state what the gate checks for their case in a section generated from the specification (`scripts/make_unit_sections.py`).

## Contract 3b, constants (at author time)

`scripts/check_unit_constants.py` (standard library only) walks every float literal of the reviewed modules under `data-pipeline/pipeline/` and asks
that each declares its unit.

- **The module lists.** `scripts/unit_constants_modules.json` holds three reviewed lists: `method` (modules that fit or apply a method), `parameter`
  (named constants with their sources) and `outside` (pages, readers, fetchers and infrastructure, each with its one-sentence reason). The first two
  are walked. A module under the pipeline root in none of the lists fails, and so does a module in two lists or a listed module that is gone, so a
  new module cannot escape review.
- **The exemptions.** `0.0`, `1.0`, `0.5`, `2.0`, `10.0` and any literal of absolute value under `1e-5`. `100.0` and `1000.0` are walked: in this
  product they are percent and thousand conversions, and the conversion is where a unit is declared. Integer literals are not walked.
- **The baseline.** `scripts/unit_constants_baseline.json` has one entry per literal keyed `module::qualname::value::ordinal`, with a `class` from the
  closed list (`probability`, `ratio`, `relative-tolerance`, `training-hyperparameter`, `single-observable-limit`, `unit-conversion`,
  `source-cited-input`, `stated-assumption`, `run-budget`), a `unit` in words and a `reason`. A literal without an entry fails and is named at its
  line; an entry whose class, unit or reason is `TODO` or empty fails; an entry whose literal is gone fails. The rule's defect class (a literal
  comparable to a measured quantity in a path more than one observable can reach) has no class: such a literal is rewritten against a quantity,
  never baselined.
- **Where it runs.** `ci.yml`, `scripts/smoke.sh` and `scripts/smoke.ps1`; `--update` adds new literals as `TODO` and drops the entries whose literal
  is gone, so the diff of the baseline is the review.

## How they are held

| Guard | Where it runs | What fails it |
|---|---|---|
| `tests/test_contract.py` | locally, `pytest` | a family that accepts a violation, coerces a value, or loses its bilingual declaration |
| `tests/test_sources.py` | locally | a registry entry without a class or licence text, a case reading a link-only source, a fetch without a manifest row, a data root inside the repository, a changed hash accepted silently |
| `tests/test_licence_lineage.py`, `tests/test_manifest.py` | locally | an artifact written from a non-publishable lineage, or with a malformed block |
| `scripts/check_artifacts.py` | CI | the index, manifests and artifacts disagree, byte sizes included |
| `scripts/check_units.py`, `tests/test_unit_gate.py` | CI, smoke, before a Pages deploy; locally | a committed artifact whose prediction is not in the units of its target, a manifest without its `contract.units` block, a specification that does not cover a built case |
| `scripts/check_unit_constants.py`, `tests/test_unit_constants.py` | CI, smoke | a float literal of a method or parameter module without a reviewed baseline entry, a module in none of the lists |
| `scripts/make_unit_sections.py --check` | locally (`tests/test_unit_gate.py`) | a case page whose units gate section differs from what the specification generates |
| `scripts/check_provenance.py` | CI | an artifact without true provenance |
| `scripts/check_data_classes.py` | CI | raw rows of a non-mirror source anywhere in the tree, by path or by hash |
| `scripts/check_licences.py` | CI (`--installed` locally) | a requirement without a verified licence, or an AGPL, GPL or BSL package |
| `frontend/src/lib/contract.test.ts` | CI (web job) | the exported contracts or the committed artifacts differ from what the web declares |

### Pinned codegenerator compatibility

`openapi-typescript` 7.13.0 consumes private Redocly 1.x modules. Its resolved
`@redocly/openapi-core` is pinned by the lockfile to 1.34.22; its scoped `minimatch`
override is 11.0.1. That release fixes the pattern-amplification advisory
([GHSA-g3hv-75wg-m249](https://github.com/advisories/GHSA-g3hv-75wg-m249),
[upstream release](https://github.com/isaacs/minimatch/releases/tag/v11.0.1)).
An audit result alone does not establish generator compatibility: overriding Redocly to 2.7.0
breaks the private `lib/ref-utils.js` import that this generator uses.

Before dynamically importing `openapi-typescript`, `frontend/scripts/gen-contract-types.mjs`
runs `frontend/scripts/codegen-compatibility.mjs`. It resolves Redocly through the installed
producer, checks all three exact versions, local dependency paths, the named minimatch export
and the complete SHA256 of Redocly's `lib/utils.js`. The only change is
`const minimatch = require("minimatch");` to
`const { minimatch } = require("minimatch");`. Original and adapted bytes have distinct pinned
hashes; a second invocation verifies the adapted bytes without writing. No license notice or
other vendor byte changes. Unexpected versions, contents, absent dependencies, external or linked
dependency paths, and shared hard links fail before mutation. The helper never installs anything
and adds no loader hook. A fresh `npm ci` restores original vendor bytes; the next generation
reapplies this checked binding change to this frontend's own installation.

Run `node --test frontend/scripts/codegen-compatibility.test.mjs` from the repository root for
the original/adapted-byte and adversarial refusal tests. Use an external `CAOS_TEMP_ROOT` when
choosing a fixture location; otherwise these tests use the operating system temporary directory.
Then run `npm --prefix frontend run contracts:check`: it compares generated bytes in memory
against the existing committed types. Also exercise Redocly's actual `readFileFromUrl` header
patterns with a custom fetch response: matching and nonmatching protocol-qualified and
protocol-free patterns must include and omit the appropriate headers without a network request.

Remove this bridge only after an explicitly reviewed dependency update supplies a compatible
patched glob consumer, the byte guard is deliberately retired, real header-pattern operations
pass, and `contracts:check` preserves the schema-derived output. Do not relax the hash/version
checks merely to admit an unreviewed update.
