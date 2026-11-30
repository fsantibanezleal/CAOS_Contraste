# Sequenced local workflow

One standard-library helper implements the four numbered steps; thin parallel shell entrypoints dispatch to it from their own location. A small checked-in JSON configuration declares environments, API activation, required artifacts and actual producer commands. Existing flat commands remain compatible.

Prerequisite checks accept Python 3.12 or newer and Node satisfying the matching package/lock range ^22.12.0 || ^24.0.0 || >=26.0.0; explicit system installation uses a supported platform package manager and never replaces compatible installed software. Initialization copies nonsecret example settings without evaluating dotenv text, preserves an existing file, and fingerprints recursive requirements and the npm lock before successful environment-local installation.

Generation requires an external CAOS_TEMP_ROOT. Each run owns a fresh stage with data/derived, models and checkpoints. Every producer destination is explicit, including measured outputs and ONNX/checkpoint paths. A narrow bridge calls existing producer APIs when a CLI lacks an output option; scientific sources and fingerprint inputs remain unchanged. Source caches use the configured external CAOS_DATA_ROOT. The staged metadata view uses the real catalog/schemas and VERSION for existing artifact/document validators and readiness computation.

Default generation never promotes. If initialization finds missing shipped artifacts, it runs the complete sandbox generation path and then names the explicit release-promotion command required before dev can consume the new set. Shipped complete artifacts need no downloads, fitting or generation.

Explicit release mode validates versions, complete catalog/index coverage, readiness and existing semantic/schema gates before replacing anything. A receipt binds the source/configuration and all staged payload bytes. Prepared incoming directories and backups are confined to the declared canonical target parents; multi-directory replacement rolls back every old target on failure. Checkpoint caches never become release payloads.

Development validates initialized dependencies and free loopback ports, then supervises the frontend plus the API only when configured active. It waits for API health, returns child failures and stops only its own process trees. Tests use fixture subprocesses, never real installation, training or release promotion. Final real initialized app launch remains a separate integration check.

Receipts bind recursive -r/-c pins and the current catalog/schema/validator identity; staged admission metadata
must match the checkout. The template readiness self-row exclusion is explicit configuration; OreFlow has none.
Rollback tries every target and retains all backups with exact recovery paths on incomplete restoration.
Development verifies primary and active API recursive requirements stamps before any preparation. Declared runtime
directory aliases may resolve externally; payload and recursive deletion paths cannot use that exception.
Standard subprocess.Popen starts each service in its own Windows console group or POSIX session. Cleanup
always targets that recorded group after leader exit; Windows also attempts the tracked PID/tree with taskkill.
Existing app-execution-base venvs remain supported. The existing base-integrity CI guard enforces tracked shell
mode100755. Native stdout/stderr and exit codes retain the existing subprocess.Popen behavior.

The supported existing venv is tested with an HTTP descendant that outlives its launcher and an independent
control server. A taskkill-only red probe and console-group green probe document the bounded Windows behavior;
neither probe installs or migrates a runtime.

Authored stage_inputs are copied byte-for-byte, bound into source receipt identity and compared again before
admission. They are authored inputs only (source tables, configuration): a version-stamped document, a JSON file whose
top-level object carries engine_version or product_version (trained models' metrics, a manifest, readiness), is produced by the
generation and never carried when it lies inside a promoted folder, so `authored_inputs` refuses it by name before any stage
or generation command exists (on generation and on the --from-stage admission alike; RP-030). A stamped document outside every
promoted folder (a test fixture a readiness provider reads in the stage) is never promoted and never compared with VERSION, so
it is carried (0.15.013). Without it a product finds the stale stamp only when
validate_stage ends a full bake (CAOS_ChancaDEM 0.13.000, 97 minutes, #120). The template declares only params-record=partial and api=missing as exceptions to available states,
and requires scripts/check_readiness.py to recompute the actual producer document. Both validate_stage and
check_shipped use that same state admission and the template's real validator plan. Only read-only inventory
validation may target the bridge's own checkout; write modes retain external-stage containment.

Staged `product_version` values always match `VERSION`. Staged `engine_version` values do too unless one exact promoted
JSON path is listed in `stage_engine_versions`; that mapping binds the field to the package's exact version, and the
declared file must carry that stamp. The package-specific contract validator remains responsible for its other fields.
The original four-row params CSV and its two deliberate rejected
IDs remain intact; the five engine cases remain registry-derived. Missing manifests, artifacts or models cannot
use those exceptions. OreFlow declares no stage_inputs/readiness exceptions and retains strict17-row admission.

After shipped-data validation, development creates a separate environment dictionary for frontend_prepare
and frontend_command, applying only the explicit frontend_environment mapping and existing substitutions.
The template maps the legacy copy-data consumer's CAOS_DATA_ROOT to the validated local data/derived tree.
API/generation and the caller retain the global raw/model/temp roots; no storage contract is renamed. With no
declaration the environment values stay identical. The regression executes the actual Node copy-data consumer
and compares frontend, real HTTP child and generation environments in external fixtures. Product adoption of
this template-only follow-up waits for the owner's active smoke gate; no product file is changed here.

When `readiness_provider` is declared, shipped and staged admission delegates the product-specific readiness shape to
the guarded `readiness_check` in the product checkout. The provider receives the checkout or external stage being
judged. Template-only manifest-index, `contracts` inventory and catalog-hash assumptions are skipped for that lane;
required-path, source-identity, payload-hash, contract-metadata and configured validator checks remain active. The
default template lane retains its strict manifest and contract inventory checks. RP-032 covers the integration.

## The wiki figure specification (E16-0c)

`docs/figures/figures.json` lists the figures of the documentation wiki and `scripts/make_doc_figures.py` writes them (RP-034 to
RP-037, RP-044). The script's module docstring is the contract; this section gives one small example of each form of a chart entry
added in E16-0c. Every form draws committed numbers only: the generator computes no statistic, so a ratio, a difference, a sum or a
rank a figure needs is a field the document's producer writes first.

**One value from each of several documents (`each`).** The series lists its points; `x` is the literal category and `y` a pointer
to one number of that point's document. Each document is licence-checked and printed as a caption line.

```json
{"label": "Loss", "each": [{"document": "data/derived/C04/a.json", "x": "Model A", "y": "/outputs/loss"},
                           {"document": "data/derived/C04/b.json", "x": "Model B", "y": "/outputs/loss"}]}
```

**A subset of a list (`*[field=value]`).** A pointer segment maps over the matching items only, in document order; several filters
narrow it and `field` may be a nested path with dots. A number equals its number, anything else compares as text. A filter that
matches nothing fails naming itself.

```json
{"label": "P4, bucket 3", "document": "data/derived/C03/rungs.json",
 "x": "/outputs/rungs/*[rung=P4][bucket=3]/x", "y": "/outputs/rungs/*[rung=P4][bucket=3]/pd"}
```

**A null item.** Under `*`, a null item (or a null the rest of the pointer meets inside an item) is a null value: a line breaks there,
a bar is absent, and the figure's description counts them. A key that is missing stays a failure.

**Category labels.** Every category of a bar chart is labelled and none is dropped. Labels that fit their band stay on one line, as
before; the others wrap on spaces into at most three lines; the others all rotate by one angle with the anchor at the end, only when the
rotated labels take at most 40 percent of the plot's height and stay inside the canvas. A label that fits none of the three fails the figure,
names itself and says the entry should use `orient: "h"`. Eleven committed
bar charts whose labels were thinned to every second one now carry all of them.

**Reference lines (`refs`).** A dashed line across the plot, named in the legend, on every chart kind; the value is a number or a
pointer to one number in a document. A value outside the axis grows the axis. Several lines differ in dash pattern.

```json
"refs": [{"axis": "y", "value": 0.05, "label": "Size of the test"},
         {"axis": "y", "value": {"document": "data/derived/C06/limits.json", "pointer": "/outputs/green_limit"}, "label": "Green limit"}]
```

**Intervals (`lo`, `hi`).** Beside `y`: whiskers on `bar` and `points`, a band on `line` and `step`. Both bounds are committed
numbers; lo above y or hi below y fails the figure, and a null on both sides leaves no mark.

```json
{"label": "Estimate", "document": "data/derived/C20/windows.json", "x": "/outputs/windows/*/window", "y": "/outputs/windows/*/auc",
 "lo": "/outputs/windows/*/auc_lo", "hi": "/outputs/windows/*/auc_hi"}
```

**Composite categories.** `x` of a category chart may be a list of pointers; the category is their values joined by `, `. A category
that repeats fails every category chart, because two bars would overlap.

```json
{"label": "VaR", "document": "data/derived/C10/credit-cards.json",
 "x": ["/outputs/rungs/*/name", "/outputs/rungs/*/level"], "y": "/outputs/rungs/*/var"}
```

**Bars on a log axis.** With `"y": {"label": "...", "scale": "log"}` the bars rise from the lower bound of the axis. A value, a
bound or a reference line that is not positive fails the figure.

**Horizontal bars (`orient`).** `"orient": "h"` on a `bar` chart writes every category in full down the left side and puts the values
on the bottom axis; `x` and `y` of the entry keep their meaning. Reference lines (`axis: "y"`) and intervals follow. A label that
needs more than 45 percent of the width fails the figure.

```json
{"id": "c21-example", "kind": "chart", "chart": "bar", "orient": "h", "title": "...", "alt": "...",
 "x": {"label": "Race group"}, "y": {"label": "Ratio"}, "series": [{"label": "Ratio", "document": "...", "x": "/names", "y": "/ratio"}]}
```

**Tick labels and `tick_factor`.** Zero prints `0` on every axis; a linear axis prints plain digits below one thousand million with one
precision for the whole axis and the exponent form (one mantissa format, `2e10`) from there; a log axis prints 0.0001 to 1000000 as
plain numbers. An axis may scale its labels (not its data) and must then state the unit in its title; the left margin grows to hold
the widest label of the y axis.

```json
"y": {"label": "Provision (CLP thousand million)", "tick_factor": 1e-9}
```

**Histogram.** `"chart": "histogram"` with series `{label, document, edges, counts}`: adjoining bars on a numeric axis, `edges` one
longer than `counts` and strictly increasing; the second series is outlined, not filled.

```json
{"label": "Null distribution", "document": "data/derived/C11/es-backtests.json", "edges": "/outputs/es_backtests/0/histogram/edges", "counts": "/outputs/es_backtests/0/histogram/counts"}
```

**Dates.** An axis with `"scale": "date"` takes ISO strings (`YYYY-MM-DD`, `YYYY-MM`, `YYYY`) and places them by the days between them,
with ticks at month, quarter, half-year or year starts labelled in ISO form. A string that is not ISO fails the figure, and dates out
of order fail a line or a step.

```json
"x": {"label": "Date", "scale": "date"}, "series": [{"label": "a", "document": "data/derived/C12/calibration.json", "x": "/outputs/dates", "y": "/outputs/a"}]
```

**Box.** `"chart": "box"` draws, per category, five committed numbers (`min`, `q1`, `median`, `q3`, `max`; the generator computes no
quantile, so the whiskers may be the committed 5th and 95th percentiles) as pointers over one list, or one number each through `each`;
`points` draws committed outliers; `orient: "h"` is allowed. Numbers out of order fail the figure, naming the category.

```json
{"label": "Capital over truth", "each": [
  {"document": "data/derived/C17/xi-0-8.json", "x": "LDA lognormal",
   "min": "/outputs/cells/0/capital/lda_lognormal/ratio_to_truth/p05", "q1": "/outputs/cells/0/capital/lda_lognormal/ratio_to_truth/p25",
   "median": "/outputs/cells/0/capital/lda_lognormal/ratio_to_truth/median", "q3": "/outputs/cells/0/capital/lda_lognormal/ratio_to_truth/p75",
   "max": "/outputs/cells/0/capital/lda_lognormal/ratio_to_truth/p95"}]}
```

**Matrix.** `"chart": "matrix"` draws a grid of committed numbers: `rows` and `cols` (pointers to label lists or literal lists), `cells`
(a pointer to a list of rows of numbers, or `{row, col, value}` pointers over one list; a cell the list lacks reads `n/a`), and `levels`
(up to four increasing thresholds; without them the distinct committed values, when there are at most five). Each cell is filled from the
palette's step-1 to step-5 ramp and carries its value as text, and a legend names the levels. The governance tier rule (materiality by
complexity) would be written this way once its 5 by 5 matrix of tiers is a committed list; today the documents commit the tier of each
reading of one entry (`/outputs/entries/0/tier_block/tier_sensitivity/*/m`, `c`, `tier`), which the `{row, col, value}` form reads.

```json
{"chart": "matrix", "x": {"label": "Complexity score C"}, "y": {"label": "Materiality score M"}, "document": "data/derived/governance/inventory.json",
 "rows": [0, 1, 2, 3, 4], "cols": [0, 1, 2, 3, 4],
 "cells": {"row": "/outputs/entries/0/tier_block/tier_sensitivity/*/m", "col": "/outputs/entries/0/tier_block/tier_sensitivity/*/c", "value": "/outputs/entries/0/tier_block/tier_sensitivity/*/tier"}}
```

## The documentation tooling (RP-038 to RP-078)

Five guards and one generator keep the wiki's pages deep, readable where GitHub renders them and free of stale pointers. Each runs on
the committed tree with the standard library only, prints one line per finding as `page:line: message` and exits 1 when it finds
any; the requirement rows name the tests that hold each rule.

**The depth guard** (`scripts/check_docs_depth.py`, RP-038 to RP-043 and RP-045) measures each page of `docs/` outside `docs/design/`
against its class in `scripts/docs_depth_classes.json`: a display equation is a fenced `math` block, a figure a distinct link to an SVG
of `docs/figures/`. It also checks every image target, the fences, the internal method names, the theme-aware form of every figure and,
since RP-045, an equation label of the technical report that carries an internal id: the wiki names the report's subsection by its
title. It runs in CI beside the documentation paths guard.

**The mathematics guard** (`scripts/check_docs_math.py`, RP-046 to RP-056) holds the two forms of mathematics that GitHub's Markdown
leaves unchanged, a fenced `math` block and the dollar-backtick span, and refuses every other way of writing it, the signs and row
breaks GitHub rewrites, the macros of the report's preamble, mathematics in a generated block and a span glued to a word. `--fix`
rewrites only the delimiters, the two signs and the row breaks and is idempotent. It runs in CI.

**The parse test** (`frontend/src/docs-math.test.ts`, RP-057) parses every formula of those two forms with KaTeX and fails when the
wiki holds none, so the guard above cannot pass on an empty wiki. It runs with the web's tests.

**The pointers guard** (`scripts/check_doc_pointers.py`, RP-058 to RP-062) holds that a pointer into a page names a section that
exists and never a line, that a TeX file is cited by section title, and that a pointer into a tracked file lies inside it. A
deliberate exception carries the comment `pointer-ok` with its reason. It runs in CI.

**The figure generator** (`scripts/make_doc_figures.py`, RP-034 to RP-037, RP-044 and RP-063 to RP-078) draws every figure of
`docs/figures/figures.json` from committed numbers only; the forms of a chart entry added in E16-0c are one row each. Its `--check`
runs in CI and fails on a figure that differs from what the specification and the documents give.

**The two detectors of the methodology pages** (`frontend/src/pages/methodology-caption-math.test.tsx`, RP-076 and RP-077) read the
rendered markup of every methodology page in both languages and refuse mathematics written as ASCII in a caption, a drawing label or
a paragraph, and a formula that leaves a KaTeX error. The same file also holds two detectors of a damaged TeX string (a control
character, a command without its backslash); the guard of the requirements cannot resolve those two tests by name, because a regular
expression with backticks earlier in the file hides them from its scanner, so no row names them.
