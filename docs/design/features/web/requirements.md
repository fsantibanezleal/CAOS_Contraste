# Requirements: U1, the six-route web companion

Status: live

EARS (Mavin et al., RE'09, doi:10.1109/RE.2009.9). Every requirement names the gate that fails when it is violated.

| ID | Requirement | Gate |
|---|---|---|
| CT-106 | WHILE the App route is open, THE page SHALL fit the viewport and keep navigation on one row, in both themes and both languages. | `frontend/scripts/gate.mjs` (G5, G6) |
| CT-107 | WHEN the measured gate walks every route, tab, sub-tab and case at five sizes, both themes and both languages, THE site SHALL pass every check. | `frontend/scripts/gate.mjs` (G1 to G14) |
| CT-112 | THE App instrument SHALL have one tab row of at most six groups, in the order Model, Validation, Impact, Findings, Variants, Context. | `frontend/src/workbench/workbench.test.tsx::the instrument groups are the six questions, in order` |
| CT-113 | THE web SHALL show the lane (offline, replay or live) on every view of the instrument. | `frontend/src/workbench/workbench.test.tsx::every view carries its lane` |
| CT-114 | THE Context view SHALL show the case's data sources with their licence classes and its truth status. | `frontend/src/workbench/workbench.test.tsx::context names sources, licences and truth status` |
| WB-021 | WHEN a guided-story check starts its own preview, THE check SHALL use the shared Pages server and its returned URL at the configured VITE_BASE, including nested mounts. A supplied origin SHALL take precedence. The owned server SHALL close after browser assertions or browser launch failure. | `tests/browser/story_preview_base.py::test_adversarial_pages_subpaths_and_nested_mounts`, `tests/browser/story_preview_base.py::test_adversarial_supplied_origin_overrides_local_mount`, `tests/browser/story_preview_base.py::test_adversarial_failed_browser_launch_closes_preview` |
| WB-022 | WHILE the room that the least height of a drawing leaves the tables under it in one filling card is under 12 rem, or under the tables' whole height when that is shorter, THE instrument SHALL scroll the drawing and its tables as one box that carries the scroll cue; WHILE the room is larger, THE tables SHALL scroll under the drawing. | `frontend/src/workbench/stack-flow.test.ts::at a short window, where the drawing leaves under the readable window, the stack scrolls as one box` |
| WB-023 | WHEN a card draws one horizontal bar chart over tables, THE instrument SHALL give the drawing's box the plot floor of a bar chart (4 rem, under the nine rem of a line plot) and, as its least height, what the one rule gives for the bars it draws (1.4 rem a bar over 4 rem, at least 6 rem), so the tables keep the rest of the card in every case; a line plot, grouped bars, a box of two drawings and vertical bars SHALL keep the floor they have. | `frontend/src/workbench/bar-cards.test.tsx::every card of one bar chart over its tables declares the bar floor and the compact least height` |
| WB-024 | WHEN the reader opens a variant of any case, THE App SHALL read the scored applicants of its applicant rail from a C01 variant's holdout sample only, and SHALL treat a `sample` block of another case's document (C18's Chilean satellites holds the banks of its panel there) as no applicants. | `frontend/src/workbench/applicant-sample.test.ts::the C18 Chilean satellites variant, whose document has a sample of banks, gives none` |
