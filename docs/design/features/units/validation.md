# Adversarial validation: the units gates

Status: planned. A gate written "planned (task T7)" names the test that task writes; it is in backticks once the file exists.

One row per requirement of [`requirements.md`](requirements.md): what is planted, and the test under `tests/product_plants/`
(it needs the pipeline) or `tests/adversarial/` (standard library and jsonschema only) that plants it in a throwaway copy of the
committed files, runs the existing gate on the copy and asserts that the clean copy passes and the planted copy fails.

| requirement | adversarial check | gate |
|---|---|---|
| CT-2401 | A C01 artifact whose reliability PDs are written in percent (22.1 for 0.221) is written when the check is removed from `write_artifact`; restored, the write is refused and names C01, the file, the pair and both ranges. | planned (task T7): tests/product_plants/test_adv_units.py::test_adversarial_ct2401_a_pd_in_percent_is_written_when_the_export_check_is_removed |
| CT-2402 | The `binary` kind scored against the bin rates instead of the label's domain fails the honest C01 P0 control under severe drift; the `scalar` kind with the literal point rule fails the honest C09 CCF estimates. Each planted rule is caught by the kinds test. | planned (task T7): tests/product_plants/test_adv_units.py::test_adversarial_ct2402_the_binary_kind_scored_on_bin_rates_fails_an_honest_control, planned (task T7): tests/product_plants/test_adv_units.py::test_adversarial_ct2402_a_point_widened_to_a_point_fails_honest_estimates |
| CT-2403 | A constant prediction made blocking refuses the C01 P0 control's artifact; the advisory test fails. | planned (task T7): tests/product_plants/test_adv_units.py::test_adversarial_ct2403_a_blocking_constant_rule_refuses_an_honest_control |
| CT-2404 | A copy of `data/derived/` with one C17 capital quantile multiplied by 1,000 (EUR read as thousands) passes `scripts/check_units.py` when it skips C17, and fails it when it reads every case. | planned (task T7): tests/adversarial/test_adv_units_shipped.py::test_adversarial_ct2404_a_capital_in_the_wrong_unit_ships_when_the_check_skips_its_case |
| CT-2405 | A built case removed from `unit_pairs.json`, and a `bound` pair stripped of its reason, are each found by the coverage test. | planned (task T7): tests/adversarial/test_adv_units_shipped.py::test_adversarial_ct2405_a_built_case_without_a_specification_is_found, planned (task T7): tests/adversarial/test_adv_units_shipped.py::test_adversarial_ct2405_a_bound_pair_without_a_reason_is_found |
| CT-2406 | The withheld guard removed, a C11 withheld window's artifact carries the minimum and maximum of its realised losses; the verdict-only test fails. | planned (task T7): tests/product_plants/test_adv_units.py::test_adversarial_ct2406_a_withheld_range_is_published_when_the_guard_is_removed |
| CT-2407 | A new float literal planted in a method module (`0.37` in `cases/c09/estimators.py`) passes when the baseline check is skipped and fails the constant check at its line otherwise; a baseline entry with `TODO` as its reason fails too. | planned (task T7): tests/adversarial/test_adv_unit_constants.py::test_adversarial_ct2407_a_new_literal_passes_when_the_baseline_is_skipped, planned (task T7): tests/adversarial/test_adv_unit_constants.py::test_adversarial_ct2407_a_todo_reason_fails |
| CT-2408 | A new module planted under `data-pipeline/pipeline/cases/` in no list is found by the constant check. | planned (task T7): tests/adversarial/test_adv_unit_constants.py::test_adversarial_ct2408_an_unlisted_module_is_found |
| CT-2410 | The C03 calibration rows' predicted PDs written in percent (x100: values below 0.01 stay inside the widened range [-1, 2], so only the domain sees the error) ship when the pair's `domain` is removed; with it declared the planted copy is refused as `prediction_outside_domain`, and the clean copy passes. | `tests/test_unit_gate.py::test_adversarial_ct2410_a_percent_defect_passes_when_the_domain_is_removed_and_fails_when_it_is_declared` |
| CT-2409 | The clean copies of the two adversarial files above pass both scripts on the committed tree. | planned (task T7): tests/adversarial/test_adv_units_shipped.py::test_clean_tree_passes, planned (task T7): tests/adversarial/test_adv_unit_constants.py::test_clean_tree_passes |

## What T3 (unit E0 of the 1.02.000 line) validated

The gates CT-2401 and CT-2406 of `requirements.md` name tests that exist now (`tests/test_unit_gate.py`):

- `test_write_artifact_refuses_a_prediction_outside_its_observable` plants the C01 percent defect of the CT-2401 row above on the committed `holdout.json`: the write is refused, the message names the case, the file, the pair, the method, the class and both ranges, no byte is written, and the honest document is written with its verdict in the entry. `test_the_gate_runs_before_the_schema_so_a_unit_defect_the_schema_cannot_see_is_refused_too` plants a C11 VaR a thousand times too large, which the document schema does not bound.
- `test_write_artifact_refuses_a_non_finite_prediction` plants a NaN (a Python float and a numpy float32) and shows that `compact` would have written it as null: the gate sees the document before that conversion.
- `test_withheld_target_records_the_verdict_only` calls the C11 withheld check with a realised series in memory: the document keeps `loss: null`, the verdict holds `pairs_checked`, `blocking` and the advisories and nothing of the series (no range, minimum or maximum, not the prediction range either), the manifest block carries it under `withheld`, and a planted percent-for-fraction series is refused naming the window and the pair.
- The two bake-only hooks raise on a planted percent-for-fraction array and on a NaN (`test_the_c13_hook_raises_on_a_planted_percent_for_fraction_var`, `test_the_c20_hook_raises_on_a_planted_percent_for_fraction_pd`).
- The manifest block is optional and closed: a manifest without it and one with a well-formed block pass the schema; eleven malformed blocks (a blocking count above 0, a missing or negative count, an unknown field, an advisory of a blocking class or without its file or with a range, a withheld verdict with a range or a minimum, a withheld value that is not an object) each fail it.

The adversarial rows above stay planned (task T7): they plant the same defects with the guard removed from `write_artifact` and from the withheld check, which the tests above do not do.

## What unit E0-x validated (the review of E0, findings F4 to F9 and F11)

Planted with the review's plants, `tests/test_bake_guard.py` and `tests/test_unit_gate.py`:

- F9: a fake case whose bake writes two artifacts then raises leaves its folder byte-equal and removes what it added; a case folder that did not exist is removed; a bake that fails the manifest schema after its last artifact, a keyboard interrupt and a real gate refusal at the second artifact (a C01 holdout in percent after a rewritten models document) restore too; a successful bake keeps its output; no snapshot remains in any outcome; another case, the manifests folder and the raw data are untouched; an unset temp root, or one inside the repository, refuses to bake.
- F7: the same bake twice states the block of one, and a narrower second bake does not inherit the keys of the first; another case's verdicts survive.
- F8: three files with 2, 0 and 1 pairs state `files_checked` 2 and `files_written` 3; a hook-judged case states 0 beside 7; the schema takes the block with `files_written` and refuses it missing, negative or a string.
- F4: a NaN or infinity in a series, scalar or binary target is `non_finite_target` naming the pair and the path (C10 `residential.json` with a NaN where the annual loss rate is null), while the same target written as null is judged; the other methods of the pair are still judged.
- F5: a C22 rate of 1.0000000000000002 (also as a numpy float64) and 1 + 4e-10 are written as 1.0; 1.00000001, 1.0000001, 1.001, 22 and negative values stay refused; a value under an exact key is judged as written; NaN and infinity are refused raw.
- F6: the planted withheld refusal holds neither the series' minimum and maximum nor the widened range (searched at four and six significant digits); an ordinary file's refusal keeps both ranges.
- F11: a C01 holdout with percent reliability PDs and its `grades` removed is refused naming both the class and the unreadable pair `c01-grade-bins`; the same document malformed alone is named by its schema.

## What unit E0-y validated (the review of E0, findings F1, F2, F3, F10 and F12)

- F1: a document whose method moved one level deeper is reported by name (`method_without_prediction`); a null value and a map with a `reason` are not; the committed C17 files bind ten methods (nine in `xi-1-1.json`, one stated absent); with the second path removed the committed-tree test finds the six methods.
- F2: each new pair is judged on every committed document its glob matches (`E0Y_FILE_PAIRS` holds the count), and the parametrised `test_a_percent_for_fraction_defect_planted_in_a_committed_document_fails_the_pair` refuses a value in percent for each (`c12-dim` at x1e6, the profile's decaying tail). The regulatory document is refused by the shipped check and by `write_artifact` when its recomputed values are written in thousands.
- F3: a NaN at `outputs.pd`, at a failed exponential in `outputs.generators.<m>.pd_*` is refused by `write_artifact`; the 63 Moody's nulls are still written as null and recorded as `missing_prediction`; the agency outputs rebuilt from the data root equal the committed documents before and after.
- F10: `fits.judge` records and refuses; a sample bake of C20 records the leaky rung, the seed refits and the shifted, shocked and perturbed PDs.
- F12: no committed C06 document holds `1e-9` in a lifetime or decile row; a missing prediction raises naming the row.

Decisions of 2026-12-03 (unit E0-y, second part): the manifest enum takes `method_without_prediction` (`test_a_manifest_takes_the_advisory_class_of_a_method_no_pair_reads`); the loader refuses nine malformed `slack` declarations and a reason without its slack; hand-computed ranges for a scalar, a series and a zero scale; every vintage of the five C03 documents binds with `slack` 9 and is refused by a planted x100 and x1000, and with the default slack five vintages are refused; a null container is an advisory, a missing key is the error, a null container under a method walk is no method without a prediction; the four C11 conformal pairs judge the committed windows and the in-memory view, skip a window without the block, and a planted refusal holds no number of the realised series.

## What unit E0-z validated (the second review of E0, findings G2 to G7)

- G2: a C04 `sp.json` with all four PD definitions null raises "resolves to nothing" and writes nothing; one definition null among four is the advisory of Moody's; a C11 window with `outputs.conformal: null` is judged only because the four conformal pairs declare `absent_ok`, and without the declaration it raises; the all-null rule holds per file, per method map and per group, and the loader refuses one of the two keys without the other (`test_a_pair_whose_every_binding_is_a_null_container_raises_unless_it_declares_the_absence` and the tests beside it); a full C11 bake whose wrapped runs are absent is refused naming the window (`tests/c11/test_c11_documents.py`); the committed tree keeps its three by-design advisories and 0 blocking.
- G3: a slack of 10.0001, 11, 100 and 1e12 does not load, 10 does; the pairs that declare one are exactly C03 `c03-sequential-defaults` (9) and C18 `c18-rosenberg-schuermann` (2).
- G4: a negative predicted count on any C03 vintage is refused as `prediction_outside_domain`, element by element.
- G5: C18 judges the committed 0.3376, -0.1, -0.39, 0.9 and 1.0 clean and refuses -0.5, 1.3 and the planted percent 33.76 against [-0.4, 1.2].
- G6: not changed, with the schema lines in `design.md`.
- G7: the restore tests plant a kept snapshot and a half rewritten folder (byte equal after, the snapshot and the staging folder gone, another case untouched, the printed summary), the newer-file refusal and `--force` (mtimes set by hand), every refusal listed in `design.md` leaves the folder and the snapshot alone (a path outside or nested, a missing snapshot or a file, a name that does not parse, an unknown or planned case id, a target that leaves the root by its id or by a junction), a corrupted or incomplete copy keeps the snapshot, a failed restore inside the bake names the command, the bake logs the snapshot, and the command line restores.
- `scripts/check_units.py`: 22 cases, 142 documents, 241 pair checks, 73 advisories, 0 blocking.
