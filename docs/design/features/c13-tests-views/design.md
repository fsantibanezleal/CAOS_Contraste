# Design: the tests views of case C13 (unit E13-C13 of the 1.02.000 line)

Status: planned. Written in CAOS_MANAGE on 2026-11-30 (`wip/contraste/c13-tests-views-sdd-2026-11-30/`) and brought into the
product, as `docs/design/features/c13-tests-views/`, with task T1 of this feature, together with its line in
`docs/design/features/.status-allow`. Sources: the fifth capture review of the product, row M3 (re-read against 1.01.000 on
2026-11-29, `wip/contraste/minors-r5-triage-2026-11-29.md`: "no tests table on C13's Desk and PLA groups"), the rulings
(`wip/contraste/e13-rulings-2026-11-29.md`, row E13-C13: a feature of its own), and the code read on 2026-11-30 at
CAOS_Contraste `task/1-01-001`.

## Why

Every case that returns test rows shows them to the reader through one shared table (`U6TestsTable` of
`frontend/src/workbench/c03/U6Shared.tsx`): the statistic, the p-value, the light under the committed policy and its
reference, or the reason a test did not run. C13 does not. Its documents hold three rows per variant, measured on
`data/derived/C13/missing-basis.json` and the same in every variant: one `market.pla_test` row without a segment and two
`market.desk_backtest` rows with the segments `alpha=0.025` and `alpha=0.01`. The workbench draws their content in its own
views (ranks, distribution functions, zones, the desk back-test) and never prints the rows, so a reader cannot read the
light and the reference of the two tests the case is about, and the Findings view cites test rows the page does not show.

## What is built

1. **PLA group.** The group is a row of sub-views today (Ranks, ECDFs, Zones, Detection, Complement, Lag ladder; built in
   `frontend/src/workbench/c13/instrument.tsx`). It gains a seventh, Tests (Pruebas), last in the row: the shared table with
   `only` keeping `market.pla_test`.
2. **Desk back-test group.** The group is one view today (`DeskView`). It becomes a row of two sub-views: Back-test (Prueba
   retrospectiva), the view as it is, and Tests (Pruebas), the shared table with `only` keeping `market.desk_backtest`. The
   row of the level chosen in the rail carries `data-focus="true"` and the words "level in the rail" (nivel elegido) in its
   segment cell; no row is hidden.
3. **Labels of the rows.** `segmentLabels` of the shared table takes the case id. For C13 a row without a segment reads
   "the desk" (la mesa) and a segment `alpha=<a>` reads the level, written `levelLabel(a, lang)` of
   `frontend/src/workbench/c13/selection.ts`, which the rail already uses. The shared table's sentence that a row of no
   segment is the whole portfolio stays true for the credit cases and is not printed for C13: the none-label is a parameter
   of the table, and C13 passes its own.
4. **A table alone in a stage.** A tests sub-view of its own is the form C09 took (ADR-0071 rule 6: split, not scrolled),
   and since 1.01.000 one table alone takes its stage through `frontend/src/workbench/TableBox.tsx` and passes the measured
   gate's floors. Release 1.03.001 (CT-1329): a table of one or two rows alone in a card of the instrument's size drew on 17 to 28 percent of its stage and the instrument's views covered none of the viewport (G6), so each sub-view draws over its rows the replications the row was taken from, with the drawings the groups' own views use (`ZoneBars`, `ExceptionBars`); the table scrolls under the drawing in the shared stack.
5. **Descriptor.** `frontend/src/workbench/c13/descriptor.ts` declares the fields of `tests` the sub-views read
   (`test_id`, `segment`, `statistic`, `p_value`, `light`, `reference`, `notes`, `n`), so the conformance test reads them on
   the six variants.

## What is not built

- The sub-view in the address of the page: the shell owns that state and does not carry a sub-view yet (CAOS_APP_SHELL#239,
  backlog BL-135). A link opens the group's first sub-view, as in every other case.
- No change of the bake, the documents, the contracts or the engine: the rows exist.
- No new chart. The drawings of the two tests are the views the groups already have.

## Risks

- The shared table is used by C03, C08, C09 and C20: the label change must leave their rows byte for byte (their tests and
  the unit tests of the shared table hold it; the feature adds a test that renders one of them before and after).
- Six sub-views already fill the PLA row at 390 px wide: the row scrolls sideways by the shell's own rule (ADR-0071, one
  navigation row); the gate's check of the navigation row decides, and a wrap is a finding to fix by a shorter label, never
  by a second row.
