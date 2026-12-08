# Governance: the model inventory, the tiers, the findings register, the appetite and the validation reports

The Experiments route shows how Contraste governs the models it validates: a **model inventory** with a dependency map and a tier for every entry, a
**findings register** across the cases, the **model risk appetite** metrics and one **validation report** of twelve sections per entry. This page is the
reading guide of those documents and, between its markers, their figures, generated from them.

Contraste approves no model (SDD non-goals 1 and 8). The inventory records Contraste's own models, under a
synthetic bank. The opinion and the recommendation of a report are the rule's output on the evidence; Contraste approves no model.

## What the bake does

`python -m pipeline.governance` from `data-pipeline/` (code `data-pipeline/pipeline/governance/`, contracts `governance-inventory`, `governance-findings`,
`governance-report` and `governance-appetite` 1.0.0, engine contract `engine-governance-api`) reads every committed case document and calls
`riskvalidation.governance` for every computed value: the scope test, the exposure band, the materiality, the complexity, the tier and its sensitivity to the
rubric's readings, the next review dates, the deadlines, the ageing, the overdue flag, the quantitative anchor, the opinion, the appetite metrics and the
report. The product computes none of them (ADR-0069). It writes `data/derived/governance/` (the four documents, one report per entry and `SHA256SUMS.txt`) and
the block below. Two bakes give the same bytes; no clock is read.

- **An entry is one fit** (decision W15-1), keyed `case_id/fit_id`. Its components are the model records of its models document, each with a role (champion,
  challenger, benchmark or reference) that is a convention by rung unless a committed page names the champion.
- **The as-of date** is the date of the newest release heading of `CHANGELOG.md` (W15-13). A raised date is the release date of the code version of the
  document that holds the finding (R4). Both are committed values.
- **A variant belongs to a fit** by the engine's rule (W15-15): the fit whose sources its provenance reads, or the single models document of the case. Where the
  engine finds no fit because several fits read the same sources, the bake tries two committed identities: the variant's model records carry the ids of
  exactly one fit, then the variant id equals the fit id. A variant that no rule places is listed below and never assigned by guess.
- **The tiering inputs** are in `data-pipeline/pipeline/governance/inputs.json`, each with its basis, its tag (`doc`: read in a committed document, `convention`:
  a stated convention) and its document pointer. C02 and C20, built after the research addendum, are scored by the same rubric and evidence standard (W15-18).
- **The dependency edges** are in `data-pipeline/pipeline/governance/edges.json`: document reads and code imports, each with its stated source. A test fails if a
  downstream package stops reading the document or the import line goes away. A related link is never a dependency.
- **The findings** stay in their variant documents with their five fields; the register adds the owner role, the deadline, the ageing, the anchor and the
  workflow state (W15-5). An accepted finding is a stated limit of a synthetic case, mapped to `risk_accepted` with no approver and no expiry.

## What is a convention

Every tier count, exposure band, deadline, frequency and appetite limit is a convention, labelled `convention` in the documents with its basis (item 30 of
the dossier UNVERIFIED list). None is a requirement of any supervisor. The ECB opinion levels and its 5 and 10 percent cut points on an RWEA anchor are the
ECB's (Instructions of February 2019, section 2.4.2); the rule that turns findings into a level is a convention (W15-7).

## The two rules in equations

Two rules of the module are stated as mathematics, and both are conventions of Contraste. The technical report carries no labelled equation for
either of them (it describes the governance documents in its contract sections), so the source of the two equations below is the web: the tier rule is
`TIER_RULE_TEX` in `frontend/src/workbench/governance/model.ts` (shown on the Methodology page, section on model tiering) and the opinion level is
the equation of the Methodology page's section on the overall opinion (`frontend/src/pages/methodology/governance.tsx`). They are transcribed with
their symbols and nothing is derived. The word tier here is the model risk tier of the inventory, not a standing of any method.

The tier of an inventory entry is read from the 4 by 4 matrix of its materiality and its complexity. $`M`$ is the materiality, the maximum of three
scores from 1 to 4 (the exposure band, the regulatory use and the decision criticality), and $`C`$ is the complexity score, the mean of the factor
scores rounded half up, also from 1 to 4; Tier 1 is the most material:

```math
\mathrm{Tier}=\begin{cases}
1 & M=4\ \text{or}\ (M=3\ \text{and}\ C\ge 3)
\\ 2 & M=3\ \text{or}\ (M=2\ \text{and}\ C\ge 3)
\\ 3 & M=2\ \text{or}\ (M=1\ \text{and}\ C\ge 3)
\\ 4 & \text{otherwise}
\end{cases}
```

The opinion level $`L`$ of an entry, from 1 (adequate with no deficiencies) to 4 (severe deficiencies), is the larger of two levels. $`L_{\mathrm{sev}}`$
comes from the most severe open finding of the entry (those open or overdue and not risk accepted; S1 is critical and S4 minor), and
$`L_{\mathrm{RWEA}}`$ from the share $`s`$ of risk-weighted exposure amounts of a finding's quantitative anchor where it has one, at the ECB's cut points of 5
and 10 percent; where the anchor gives no level the term is absent, so the share can only raise the level and a critical finding is never lowered by
a small share:

```math
\begin{aligned}
L&=\max\left(L_{\mathrm{sev}},\,L_{\mathrm{RWEA}}\right),
\\ L_{\mathrm{sev}}&=\begin{cases}4&\exists\,S1\\3&\exists\,S2\\2&\exists\,S3\ \text{or}\ S4\\1&\text{none}\end{cases},\qquad
L_{\mathrm{RWEA}}=\begin{cases}4&s\ge 0.10\\3&0.05\le s\lt 0.10\\\text{none}&s\lt 0.05\end{cases}
\end{aligned}
```

The tiering rests on two choices, the regulatory use literal or graded and the complexity as the mean or as the maximum of its factors, so the
inventory records the tier under four readings, A to D, and adopts one of them (the reading B, graded and mean, W15-3). The figure shows how many
entries fall in each tier under each reading, read from `data/derived/governance/inventory.json` (`tier_counts`):

![Number of inventory entries in each model risk tier under the four readings of the tiering rubric](figures/governance-tiers-by-reading.svg)

*Entries by tier under the four readings.* Each group of bars is one reading and each bar one tier. The adopted reading (B) puts 18 entries
in Tier 1 and 15 in Tier 2; the other three readings put almost every entry in Tier 1, and one entry stays in Tier 4 under all four, which shows
how much a tier rests on the rubric. The inventory table below gives the tier of each entry under the adopted reading.

The same dependence shows on the matrix of the rule. The entry `C01/german` holds a cell of the matrix under each reading, and the figure places the four of them:

![The 4 by 4 matrix of materiality M by complexity C with the four cells of the entry C01/german under the four readings and their tiers: M 4, C 2, Tier 1; M 3, C 2, Tier 2; M 4, C 4, Tier 1; M 3, C 4, Tier 1.](figures/governance-tier-cells-c01-german.svg)

*The cells of the tier matrix held by `C01/german` (`data/derived/governance/inventory.json`, `entries[0].tier_block.tier_sensitivity`, fields `m`, `c` and `tier`).* Rows are the materiality score M and columns the
complexity score C, both from 1 to 4. Reading A (regulatory use literal, complexity the mean) puts the entry at M 4 and C 2, Tier 1; the adopted reading B (graded, mean) at M 3 and C 2, Tier 2; reading C (literal, maximum) at M 4 and C 4,
Tier 1; reading D (graded, maximum) at M 3 and C 4, Tier 1. Each filled cell carries its tier, 1 or 2 (the legend names the tiers present; the cells do not name their reading, the sentences above do), and agrees with the rule above (M 4 is Tier 1; M 3 with C below 3 is Tier 2, and with C 3 or more Tier 1). The twelve cells that read n/a (not available, never "the rule does not apply") are those in which the
document holds no reading of this entry: the document commits the tier of the cells an entry reaches, not the sixteen tiers of the rule as a list, so this figure cannot draw the rule itself.

### Where the full treatment is

The governance module is described in the Methodology page of the app (the sections on model tiering, the findings, the overall opinion and the model
risk appetite, `frontend/src/pages/methodology/governance.tsx`) and its computations are the engine's (`riskvalidation.governance`, contract
`engine-governance-api`); the technical report describes the governance documents in its contract sections and carries no labelled equation for either rule, which this page reports rather than fills.

## Results

<!-- governance-results:begin -->

The documents were baked over the committed case documents with `riskvalidation` 1.5.1 as of 2026-12-05 (the newest release heading of the changelog; a convention, never the clock). 192 paths were read, each listed with its sha256 in the documents.

### The inventory

34 entries (one per fit) for 21 built cases, holding 129 variant documents and 269 model records. 21 dependency edges join the entries, in 3 generations; every entry also depends on the engine node.

| Entry | Tier | M | C | Opinion level | Variants | Register rows | Open S1 | Open S2 | Open S3 | Open S4 | Next review |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `C01/german` | 2 | 3 | 2 | 3 | 1 | 7 | 0 | 1 | 5 | 0 | 2027-12-05 |
| `C01/taiwan` | 2 | 3 | 2 | 3 | 5 | 66 | 0 | 28 | 27 | 1 | 2027-12-05 |
| `C01/taiwan-small` | 2 | 3 | 2 | 3 | 1 | 10 | 0 | 2 | 6 | 0 | 2027-12-05 |
| `C02/polish-horizons` | 2 | 3 | 2 | 3 | 6 | 40 | 0 | 2 | 20 | 0 | 2027-12-02 |
| `C03/sba-7a` | 2 | 3 | 2 | 3 | 5 | 65 | 0 | 32 | 23 | 0 | 2027-12-02 |
| `C04/transitions` | 1 | 4 | 1 | 3 | 9 | 53 | 0 | 20 | 20 | 0 | 2027-12-05 |
| `C05/ldp` | 1 | 4 | 1 | 3 | 1 | 4 | 0 | 2 | 1 | 0 | 2027-12-02 |
| `C05/sp2009` | 1 | 4 | 1 | 3 | 2 | 11 | 0 | 5 | 2 | 0 | 2027-12-02 |
| `C06/rd-2006-12` | 1 | 4 | 1 | 3 | 1 | 9 | 0 | 3 | 1 | 0 | 2027-12-05 |
| `C06/rd-2008-12` | 1 | 4 | 1 | 3 | 1 | 8 | 0 | 2 | 1 | 0 | 2027-12-05 |
| `C06/rd-2010-12` | 1 | 4 | 1 | 3 | 1 | 8 | 0 | 2 | 1 | 0 | 2027-12-05 |
| `C06/rd-2019-12` | 1 | 4 | 1 | 3 | 1 | 8 | 0 | 1 | 1 | 1 | 2027-12-05 |
| `C06/rd-2020-06` | 1 | 4 | 1 | 3 | 1 | 11 | 0 | 5 | 1 | 0 | 2027-12-05 |
| `C06/rd-2023-06` | 1 | 4 | 1 | 3 | 1 | 8 | 0 | 1 | 1 | 1 | 2027-12-05 |
| `C07/banco-andino` | 1 | 4 | 1 | 3 | 6 | 29 | 0 | 3 | 14 | 0 | 2027-12-02 |
| `C08/dc-2003-06` | 2 | 3 | 2 | 3 | 1 | 4 | 0 | 3 | 1 | 0 | 2027-12-02 |
| `C08/dc-2007-08` | 2 | 3 | 2 | 3 | 1 | 4 | 0 | 3 | 1 | 0 | 2027-12-02 |
| `C08/dc-2009-10` | 2 | 3 | 2 | 3 | 1 | 4 | 0 | 3 | 1 | 0 | 2027-12-02 |
| `C08/dc-2011-13` | 2 | 3 | 2 | 3 | 1 | 3 | 0 | 2 | 1 | 0 | 2027-12-02 |
| `C08/dc-2014-19` | 2 | 3 | 2 | 3 | 1 | 4 | 0 | 3 | 1 | 0 | 2027-12-02 |
| `C08/dc-2020-23` | 2 | 3 | 2 | 3 | 1 | 4 | 0 | 3 | 1 | 0 | 2027-12-02 |
| `C09/generator` | 2 | 3 | 1 | 3 | 6 | 43 | 0 | 13 | 15 | 0 | 2027-12-02 |
| `C10/c10` | 1 | 4 | 1 | 3 | 7 | 36 | 0 | 9 | 13 | 0 | 2027-12-02 |
| `C11/ladder` | 2 | 3 | 2 | 3 | 6 | 43 | 0 | 40 | 2 | 1 | 2027-12-05 |
| `C12/hw1f-treasury-2000-2025` | 1 | 4 | 1 | 3 | 6 | 27 | 0 | 27 | 0 | 0 | 2027-12-05 |
| `C13/generator` | 2 | 3 | 1 | 3 | 6 | 25 | 0 | 4 | 8 | 0 | 2027-12-05 |
| `C14/svb-2021-2022` | 1 | 4 | 1 | 4 | 4 | 12 | 3 | 4 | 5 | 0 | 2027-12-05 |
| `C15/banco-andino-2026-09` | 1 | 4 | 2 | 3 | 6 | 24 | 0 | 1 | 17 | 6 | 2027-12-05 |
| `C16/svb-liquidity` | 1 | 4 | 1 | 3 | 6 | 19 | 0 | 13 | 5 | 1 | 2027-12-05 |
| `C17/generator` | 1 | 4 | 1 | 3 | 4 | 25 | 0 | 13 | 12 | 0 | 2027-12-02 |
| `C18/banco-andino` | 1 | 4 | 2 | 4 | 7 | 38 | 2 | 7 | 19 | 10 | 2027-12-05 |
| `C20/c20-ladder` | 2 | 3 | 2 | 3 | 7 | 39 | 0 | 18 | 9 | 0 | 2027-12-05 |
| `C21/hmda-de-2018-2023` | 1 | 4 | 1 | 3 | 7 | 38 | 0 | 6 | 14 | 6 | 2027-12-05 |
| `C22/generators` | 4 | 1 | 1 | 3 | 9 | 33 | 0 | 10 | 0 | 0 | 2029-12-05 |

### Tier counts under the four readings

The tier is the matrix of materiality and complexity (06 B.3). Two inputs of the rubric are open, so the tier is shown under four readings and the adopted one is B (regulatory use graded, complexity the mean rounded half up; decision W15-3). Each cell is the number of entries in Tier 1/2/3/4.

| Reading | Regulatory use | Complexity | Entries in Tier 1/2/3/4 |
|---|---:|---:|---:|
| A | literal | mean | 33/0/0/1 |
| B | graded | mean | 18/15/0/1 |
| C | literal | maximum | 33/0/0/1 |
| D | graded | maximum | 31/2/0/1 |

### The dependency edges

A document edge means the downstream package reads the upstream case's committed document, a code edge that it imports the upstream case's code. A page statement, a shared method or a shared source is a related link and is not listed here.

| Upstream | Downstream | Kind |
|---|---|---:|
| `C01/taiwan` | `C02/polish-horizons` | code |
| `C01/taiwan` | `C03/sba-7a` | code |
| `C01/taiwan` | `C04/transitions` | code |
| `C01/taiwan` | `C05/ldp` | code |
| `C01/taiwan` | `C05/sp2009` | code |
| `C01/taiwan` | `C20/c20-ladder` | code |
| `C01/taiwan` | `C22/generators` | code |
| `C05/sp2009` | `C04/transitions` | code |
| `C06/rd-2020-06` | `C03/sba-7a` | code |
| `C06/rd-2020-06` | `C08/dc-2003-06` | code |
| `C06/rd-2020-06` | `C08/dc-2007-08` | code |
| `C06/rd-2020-06` | `C08/dc-2009-10` | code |
| `C06/rd-2020-06` | `C08/dc-2011-13` | code |
| `C06/rd-2020-06` | `C08/dc-2014-19` | code |
| `C06/rd-2020-06` | `C08/dc-2020-23` | code |
| `C07/banco-andino` | `C15/banco-andino-2026-09` | code |
| `C07/banco-andino` | `C18/banco-andino` | document |
| `C10/c10` | `C18/banco-andino` | code |
| `C11/ladder` | `C18/banco-andino` | document |
| `C15/banco-andino-2026-09` | `C18/banco-andino` | document |
| `C17/generator` | `C18/banco-andino` | document |

### The findings register

762 rows from the 34 entries' variant documents (0 overdue). The register enriches the five fields of a finding with its owner role, deadline, ageing, anchor and workflow state; no case document is rewritten.

| Severity | ECB F | open | action_plan_agreed | in_progress | submitted_for_closure | validated_closed | overdue | risk_accepted |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| S1 | F4 | 5 | 0 | 0 | 0 | 0 | 0 | 0 |
| S2 | F3 | 291 | 0 | 0 | 0 | 3 | 0 | 5 |
| S3 | F2 | 249 | 0 | 0 | 0 | 0 | 0 | 37 |
| S4 | F1 | 27 | 0 | 0 | 0 | 4 | 0 | 141 |

Finding rows in the variant documents: 779; in the register: 762; in the variants no fit could be determined for: 17.

Cases with no finding row in the committed documents: none.

| Case | Rows | S1 | S2 | S3 | S4 | Overdue |
|---|---:|---:|---:|---:|---:|---:|
| C01 | 83 | 0 | 31 | 45 | 7 | 0 |
| C02 | 40 | 0 | 2 | 20 | 18 | 0 |
| C03 | 65 | 0 | 32 | 28 | 5 | 0 |
| C04 | 53 | 0 | 20 | 30 | 3 | 0 |
| C05 | 15 | 0 | 7 | 3 | 5 | 0 |
| C06 | 52 | 0 | 14 | 6 | 32 | 0 |
| C07 | 29 | 0 | 3 | 14 | 12 | 0 |
| C08 | 23 | 0 | 17 | 6 | 0 | 0 |
| C09 | 43 | 0 | 13 | 21 | 9 | 0 |
| C10 | 36 | 0 | 9 | 13 | 14 | 0 |
| C11 | 43 | 0 | 40 | 2 | 1 | 0 |
| C12 | 27 | 0 | 27 | 0 | 0 | 0 |
| C13 | 25 | 0 | 4 | 8 | 13 | 0 |
| C14 | 12 | 3 | 4 | 5 | 0 | 0 |
| C15 | 24 | 0 | 1 | 17 | 6 | 0 |
| C16 | 19 | 0 | 13 | 5 | 1 | 0 |
| C17 | 25 | 0 | 13 | 12 | 0 | 0 |
| C18 | 38 | 2 | 7 | 19 | 10 | 0 |
| C20 | 39 | 0 | 18 | 9 | 12 | 0 |
| C21 | 38 | 0 | 6 | 14 | 18 | 0 |
| C22 | 33 | 0 | 18 | 9 | 6 | 0 |

### The model risk appetite

The seven metrics of 06 B.6 with their thresholds. Every limit is a convention (item 30 of the dossier UNVERIFIED list); a metric with no population has no value. The metrics that count findings include the inventory's own findings (GOV-RUBRIC-BLIND-SPOT, GOV-INDEPENDENCE-NOT-ESTABLISHED), beside the register rows.

| Metric | Value | Numerator | Denominator | Light |
|---|---:|---:|---:|---:|
| Share of Tier 1 entries validated on time | 1 | 18 | 18 | green |
| Open high-severity findings (S1 and S2) | 148 | 148 | 341 | red |
| Overdue remediation | 0 | 0 | 341 | green |
| Entries used under exception | 0 | 0 | 34 | green |
| Entries in breach of their thresholds (a red test row) | 32 | 32 | 34 | red |
| PMA magnitude relative to the model output | 0.0033 | 324129997.0 | 97592002519.53 | green |
| Share of entries with an owner role and a complete record | 0 | 0 | 34 | red |

### The reports

34 validation reports of twelve sections, one per entry. The opinion is the rule's output on the evidence; Contraste approves no model.

| Opinion level | Entries |
|---|---:|
| 1 | 0 |
| 2 | 0 |
| 3 | 32 |
| 4 | 2 |

### What the bake leaves out

Planned cases with no committed document: C19.

Variants no fit could be determined for (decision W15-15: never assigned by guess), each with the engine's reason:

- `C05/ldp-sim-0`: no fit can be assigned to the variant: the variant's provenance names no source, so no fit can be determined; its 5 finding rows are not in the register
- `C05/ldp-sim-1`: no fit can be assigned to the variant: the variant's provenance names no source, so no fit can be determined; its 5 finding rows are not in the register
- `C05/ldp-sim-3`: no fit can be assigned to the variant: the variant's provenance names no source, so no fit can be determined; its 7 finding rows are not in the register

<!-- governance-results:end -->

## Limits

- The inventory has 40 attributes (06 B.2). Eighteen of them have no committed source in most entries and are `missing` or `not-applicable` with their reason; the
  completeness counts are in `inventory.json`. A32 and A33 are `not-applicable` for every entry: there is no approver and no approval date, because Contraste approves no model.
- The independence of the validator is not established, because the pipeline and the engine are built in the same programme (finding
  `GOV-INDEPENDENCE-NOT-ESTABLISHED`, S2). The tier rubric has no materiality term for fan-out (finding `GOV-RUBRIC-BLIND-SPOT`, S3).
- Inline `contraste-<family>-battery` policy strings have no policy file, so a report states the kind of a threshold and leaves its direction null with the reason
  (backlog BL-085, done at the next re-bake).
- UNVERIFIED, carried from the dossier: the SS1/23 2026 text against the 2023 text (not diffed), the OSFI 2017 rescission, the EU AI Act Annex III 5(b) reading on
  a reproduction, a post-2019 ECB reporting instruction, the EBA draft RTS on material model changes. OSFI's transition is "an 18-month transition period" in
  OSFI's own words.

Sources: dossier 06 (model risk management and validation), the U15 research addendum (D1 to D6), the U15 unit sizing and its decisions W15-1 to W15-19, and
SR 26-2, PRA SS1/23, OSFI E-23 and the ECB instructions of February 2019, confirmed from their primary sources in the addendum.
