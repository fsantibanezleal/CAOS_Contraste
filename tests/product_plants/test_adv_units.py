"""Plants for the units gates (M15, CT-2401 to CT-2430 of ``docs/design/features/units/requirements.md``): a defect planted in the gate, in the bake
or in a copy of the specification, the feature's own gate test run on the copy, red on the plant and green on the clean copy. A plant that
changes nothing fails at the edit, so none can pass vacuously. Each plant of CT-2401 to CT-2406 also runs the gate's function on committed
documents of the copy, so the reader sees what the removed rule would have let through (a document written, a control refused).

The rows of ``validation.md`` name these tests. The gates they run are ``tests/test_unit_gate.py``, ``tests/test_bake_guard.py`` and the case
tests the requirements name; the plants never edit those files, the specification or a baseline of the real tree: they edit the copy."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from product_planting import edit, edit_json, edit_re, refute

GATE = "tests/test_unit_gate.py"
BAKE = "tests/test_bake_guard.py"
EXPORT = "data-pipeline/pipeline/stages/export.py"
UNIT_GATE = "data-pipeline/pipeline/stages/unit_gate.py"
PIPELINE = "data-pipeline/pipeline/pipeline.py"
SPEC = "data-pipeline/config/unit_pairs.json"

# what the plants show on committed documents: the gate's own function, run in the copy, reports its verdict as JSON
JUDGE = """
import json, sys
from pathlib import Path
from pipeline.stages import unit_gate as ug
spec = ug.load_spec(Path("data-pipeline/config/unit_pairs.json"))
out = {}
for arg in sys.argv[1:]:
    case, rel = arg.split("/", 1)
    doc = json.loads(Path("data/derived", case, rel).read_text(encoding="utf-8"))
    r = ug.check_document(case, rel, doc, spec)
    out[arg] = {"blocking": sorted({v["class"] + ":" + v["pair"] for v in r.violations}), "advisories": sorted({v["class"] for v in r.advisories})}
print(json.dumps(out, sort_keys=True))
"""

# C01 holdout with the reliability PDs, and separately the scorecard sample PDs, written in percent; written through write_artifact into a
# throwaway folder: prints WRITTEN, REFUSED (the unit gate) or SCHEMA (the document schema stopped it) with the first words of the message
PERCENT = """
import json, sys, tempfile
from pathlib import Path
from pipeline.stages import export as ex
field = sys.argv[1]
doc = json.loads(Path("data/derived/C01/holdout.json").read_text(encoding="utf-8"))
if field == "reliability":
    for rung in doc["outputs"]["rungs"].values():
        for row in rung["reliability"]:
            row["pd"] = row["pd"] * 100.0
else:
    doc["outputs"]["sample"]["scorecard_pd"] = [p * 100.0 for p in doc["outputs"]["sample"]["scorecard_pd"]]
root = Path(tempfile.mkdtemp(dir=sys.argv[2]))
try:
    ex.write_artifact(root, "C01/holdout.json", doc, exact=frozenset({"sample", "parity"}), engines={"riskvalidation"}, run_ms=1.0)
    print("WRITTEN")
except ex.UnitGateError as exc:
    print("REFUSED", str(exc)[:240])
except Exception as exc:  # the schema, once the gate no longer stops the document first
    print("SCHEMA", type(exc).__name__, str(exc)[:240])
"""


def run_py(repo: Path, code: str, *args: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONPATH": str(repo / "data-pipeline"), "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    r = subprocess.run([sys.executable, "-c", code, *args], capture_output=True, encoding="utf-8", errors="replace", cwd=repo, env=env, timeout=300)
    assert r.returncode == 0 and r.stdout.strip(), f"the probe failed (exit {r.returncode}): {r.stderr[-1200:]}"
    return r


def judged(repo: Path, *files: str) -> dict:
    return json.loads(run_py(repo, JUDGE, *files).stdout)


def percent(repo: Path, field: str, scratch: Path) -> str:
    return run_py(repo, PERCENT, field, str(scratch)).stdout.strip()


def drop_pair(pair_id: str):
    """A plant that removes one pair of the specification of the copy."""
    def plant(repo: Path) -> None:
        def mutate(spec: dict) -> None:
            n = 0
            for entry in spec.values():
                for key in ("pairs", "withheld"):
                    kept = [p for p in entry.get(key, []) if p["id"] != pair_id]
                    n += len(entry.get(key, [])) - len(kept)
                    if key in entry:
                        entry[key] = kept
            assert n == 1, f"{pair_id} is not a pair of the specification"
        edit_json(repo, SPEC, mutate)
    return plant


def strip_keys(pair_id: str, *keys: str):
    """A plant that removes keys of one pair of the specification of the copy."""
    def plant(repo: Path) -> None:
        def mutate(spec: dict) -> None:
            found = [p for e in spec.values() for k in ("pairs", "withheld") for p in e.get(k, []) if p["id"] == pair_id]
            assert len(found) == 1 and all(k in found[0] for k in keys), f"{pair_id} has no {keys}"
            for k in keys:
                del found[0][k]
        edit_json(repo, SPEC, mutate)
    return plant


# ---- CT-2401 -------------------------------------------------------------------------------------------------------------------------

def test_adversarial_ct2401_a_pd_in_percent_is_written_when_the_export_check_is_removed(base_copy: Path, repo: Path, tmp_path: Path) -> None:
    gate = f"{GATE}::test_write_artifact_refuses_a_prediction_outside_its_observable"
    # the clean copy: both percent defects are refused by the unit gate, naming the case, the file and the pair
    for field in ("reliability", "sample"):
        said = percent(base_copy, field, tmp_path)
        assert said.startswith("REFUSED") and "C01 holdout.json" in said and "c01-" in said, said
    refute(base_copy, repo, gate,
           lambda r: edit(r, EXPORT, "units = judge_file(case, inner, artifact, unit_spec(), exact=exact)",
                          "units = verdict_of(unit_gate.Result())"), "test_write_artifact_refuses_a_prediction_outside_its_observable")
    # with the check removed the PD of the scorecard sample (a field the document schema leaves unbounded) is WRITTEN in percent; the PD of
    # the reliability bins reaches the schema, whose maximum of 1 is the second line of defence for that one field
    assert percent(repo, "sample", tmp_path) == "WRITTEN"
    schema = percent(repo, "reliability", tmp_path)
    assert schema.startswith("SCHEMA SchemaViolation") and "greater than or equal to the maximum of 1" in schema, schema


# ---- CT-2402 -------------------------------------------------------------------------------------------------------------------------

def test_adversarial_ct2402_the_binary_kind_scored_on_bin_rates_fails_an_honest_control(base_copy: Path, repo: Path) -> None:
    honest = "C01/drift-severe.json"  # the control under severe drift: its P0 constant predicts the base rate, the bins observe a drifted one
    before = judged(base_copy, honest)[honest]
    assert before["blocking"] == []
    refute(base_copy, repo, f"{GATE}::test_target_kinds",
           lambda r: edit(r, UNIT_GATE, "        return [0.0 - RANGE_SLACK, 1.0 + RANGE_SLACK], varies",
                          "        if tvals:\n            return [lo - (hi - lo), hi + (hi - lo)], varies\n"
                          "        return [0.0 - RANGE_SLACK, 1.0 + RANGE_SLACK], varies"),
           "test_target_kinds")
    after = judged(repo, honest)[honest]
    assert "prediction_outside_observable:c01-reliability-bins" in after["blocking"], after  # an honest control is refused by the planted rule


def test_adversarial_ct2402_a_point_widened_to_a_point_fails_honest_estimates(base_copy: Path, repo: Path) -> None:
    files = [f"C09/level-{i}.json" for i in range(6)]
    assert all(v["blocking"] == [] for v in judged(base_copy, *files).values())
    refute(base_copy, repo, f"{GATE}::test_target_kinds",
           lambda r: edit(r, UNIT_GATE, "        return [t - k * abs(t), t + k * abs(t)], False", "        return [t, t], False"),
           "test_target_kinds")
    after = judged(repo, *files)
    assert all(v["blocking"] == ["prediction_outside_observable:c09-ccf-by-design"] for v in after.values()), after  # every honest CCF estimate


# ---- CT-2403 -------------------------------------------------------------------------------------------------------------------------

def test_adversarial_ct2403_a_blocking_constant_rule_refuses_an_honest_control(base_copy: Path, repo: Path) -> None:
    honest = "C01/holdout.json"  # P0-constant is a control that predicts one number on purpose
    before = judged(base_copy, honest)[honest]
    assert before["blocking"] == [] and "degenerate_constant_prediction" in before["advisories"]
    refute(base_copy, repo, f"{GATE}::test_constant_prediction_is_advisory",
           lambda r: edit(r, UNIT_GATE, "violation(CLASS_CONSTANT, False,", "violation(CLASS_CONSTANT, True,"),
           "test_constant_prediction_is_advisory")
    after = judged(repo, honest)[honest]
    assert after["blocking"] == ["degenerate_constant_prediction:c01-reliability-bins"], after  # the control's artifact would be refused


# ---- CT-2406 -------------------------------------------------------------------------------------------------------------------------

LEAK_PROBE = """
import json
from pathlib import Path
from pipeline.cases.c11 import documents
from pipeline.stages import export as ex
doc = json.loads(Path("data/derived/C11/calm-2004-06.json").read_text(encoding="utf-8"))
loss = list(doc["outputs"]["models"][0]["by_level"][0]["var"])  # a stand-in realised series in the unit of the VaR
ex.clear_case("C11")
documents.check_withheld(doc, loss)
block = ex.units_block("C11", [])["withheld"]
print(json.dumps({"keys": sorted(block), "min": min(loss), "max": max(loss), "text": json.dumps(block)}))
"""


def test_adversarial_ct2406_a_withheld_range_is_published_when_the_guard_is_removed(base_copy: Path, repo: Path) -> None:
    clean = json.loads(run_py(base_copy, LEAK_PROBE).stdout)
    assert clean["keys"] == ["advisories", "blocking", "pairs_checked"] and str(clean["min"]) not in clean["text"]

    def plant(r: Path) -> None:
        # the guard: the verdict a withheld window records holds counts and advisories only. Removed, it records the series' range too
        edit(r, EXPORT, '    verdict = verdict_of(result)\n    record_units(case, "withheld", rel, verdict)',
             '    verdict = verdict_of(result)\n    leak = [x for x in doc["outputs"]["grid"]["realised_loss"]["loss"]]\n'
             '    verdict = {**verdict, "minimum": min(leak), "maximum": max(leak)}\n    record_units(case, "withheld", rel, verdict)')
        edit(r, EXPORT, "    return {\"pairs_checked\": sum(v[\"pairs_checked\"] for v in items), \"blocking\": sum(v[\"blocking\"] for v in items),\n"
                        "            \"advisories\": [dict(seen[k]) for k in sorted(seen)]}",
             "    return {\"pairs_checked\": sum(v[\"pairs_checked\"] for v in items), \"blocking\": sum(v[\"blocking\"] for v in items),\n"
             "            \"advisories\": [dict(seen[k]) for k in sorted(seen)],\n"
             "            **{k: x for v in items for k, x in v.items() if k not in (\"pairs_checked\", \"blocking\", \"advisories\")}}")

    refute(base_copy, repo, f"{GATE}::test_withheld_target_records_the_verdict_only", plant, "test_withheld_target_records_the_verdict_only")
    leaked = json.loads(run_py(repo, LEAK_PROBE).stdout)
    assert {"minimum", "maximum"} <= set(leaked["keys"]) and str(leaked["min"]) in leaked["text"] and str(leaked["max"]) in leaked["text"], leaked


# ---- CT-2411 to CT-2430: the plants of the gates the later units added -------------------------------------------------------------------

def test_adversarial_ct2411_a_failed_bake_leaves_its_folder_as_it_wrote_it_when_the_restore_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{BAKE}::test_a_bake_that_writes_two_artifacts_then_raises_leaves_the_folder_byte_equal",
           lambda r: edit(r, PIPELINE, "                    _restore_folder(folder, snapshot if held else None)",
                          "                    pass"),
           "test_a_bake_that_writes_two_artifacts_then_raises_leaves_the_folder_byte_equal")


def test_adversarial_ct2411_a_bake_without_a_temp_root_starts_when_the_refusal_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{BAKE}::test_the_temp_root_unset_refuses_to_bake_and_guesses_no_location",
           lambda r: edit(r, PIPELINE, "    value = os.environ.get(TEMP_ROOT_ENV, \"\").strip()\n    if not value:",
                          "    value = os.environ.get(TEMP_ROOT_ENV, \"\").strip() or str(REPO_ROOT.parent / 'guessed-temp')\n    if not value:"),
           "test_the_temp_root_unset_refuses_to_bake_and_guesses_no_location")


def test_adversarial_ct2412_files_checked_counts_every_file_when_the_pair_count_is_dropped(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{BAKE}::test_files_checked_counts_the_artifacts_with_a_pair_judged_and_files_written_every_one",
           lambda r: edit(r, EXPORT, '"files_checked": sum(1 for f in files if f["pairs_checked"])', '"files_checked": len(files)'),
           "test_files_checked_counts_the_artifacts_with_a_pair_judged_and_files_written_every_one")


def test_adversarial_ct2412_a_second_bake_states_the_sum_of_two_when_the_ledger_is_not_cleared(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{BAKE}::test_a_second_bake_of_a_case_in_one_process_states_the_block_of_one",
           lambda r: edit(r, PIPELINE, "        unit_export.clear_case(case_id)  # the verdicts the manifest states are this bake's, never an earlier bake's of the process",
                          "        pass"),
           "test_a_second_bake_of_a_case_in_one_process_states_the_block_of_one")


def test_adversarial_ct2413_a_nan_target_is_judged_as_a_number_when_the_non_finite_check_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_the_gate_names_the_path_of_a_non_finite_target",
           lambda r: edit(r, UNIT_GATE, "            unfit = [t for t in tvals if not math.isfinite(t)]", "            unfit = []"),
           "test_the_gate_names_the_path_of_a_non_finite_target")


def test_adversarial_ct2414_a_value_one_ulp_above_its_domain_is_refused_when_the_rounding_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo,
           f"{GATE}::test_a_bound_value_that_compact_writes_inside_its_domain_passes_and_the_document_holds_the_rounded_value",
           lambda r: edit(r, EXPORT, "result = unit_gate.check_document(case, rel, as_written(_plain(doc), exact), spec)",
                          "result = unit_gate.check_document(case, rel, _plain(doc), spec)"),
           "test_a_bound_value_that_compact_writes_inside_its_domain_passes_and_the_document_holds_the_rounded_value")


def test_adversarial_ct2415_a_withheld_refusal_states_the_target_range_when_the_guard_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_a_withheld_refusal_message_leaks_no_number_of_the_withheld_series",
           lambda r: edit(r, EXPORT, "    if withheld:\n        parts =", "    if False:\n        parts ="),
           "test_a_withheld_refusal_message_leaks_no_number_of_the_withheld_series")


def test_adversarial_ct2416_a_document_wrong_and_malformed_is_named_once_when_the_collection_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_write_artifact_names_both_the_refusal_and_the_malformed_pair_and_writes_nothing",
           lambda r: edit(r, EXPORT, "        if found:\n            # wrong for the pairs it could read", "        if False:\n            # wrong for the pairs it could read"),
           "test_write_artifact_names_both_the_refusal_and_the_malformed_pair_and_writes_nothing")


def test_adversarial_ct2417_a_method_no_pair_reads_is_skipped_in_silence_when_the_report_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_a_method_no_pair_reads_is_an_advisory_naming_the_pair_the_file_and_the_method",
           lambda r: edit(r, UNIT_GATE, "    found.extend(_methods_without_prediction(case, rel, doc, read))", "    pass"),
           "test_a_method_no_pair_reads_is_an_advisory_naming_the_pair_the_file_and_the_method")


def test_adversarial_ct2418_the_c17_summary_methods_go_unjudged_when_their_pair_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_the_committed_c17_documents_bind_all_ten_capital_methods", drop_pair("c17-capital-quantile-summary"),
           "test_the_committed_c17_documents_bind_all_ten_capital_methods")


def test_adversarial_ct2419_the_regulatory_document_goes_unjudged_when_its_entry_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_the_regulatory_document_has_its_entry_and_the_shipped_check_judges_it",
           lambda r: edit_json(r, SPEC, lambda spec: spec.pop("regulatory")),
           "test_the_regulatory_document_has_its_entry_and_the_shipped_check_judges_it")


def test_adversarial_ct2420_a_failed_c04_pd_is_written_as_a_null_when_the_agency_mask_is_removed(base_copy: Path, repo: Path) -> None:
    def plant(r: Path) -> None:
        path = "data-pipeline/pipeline/cases/c04_agency.py"
        edit(r, path, "    out = arr.astype(object)\n    if undefined is True:", "    out = arr.astype(object)\n    out[~np.isfinite(arr)] = None\n    if undefined is True:")

    # the null a failed computation leaves is a stated gap to the gate; the agency outputs must keep it a number the gate refuses
    refute(base_copy, repo, "tests/test_c04_agency.py::test_the_rate_of_a_cell_without_ratings_is_none_and_a_nan_where_ratings_exist_is_kept", plant,
           "test_the_rate_of_a_cell_without_ratings_is_none_and_a_nan_where_ratings_exist_is_kept")


def test_adversarial_ct2421_a_c20_refit_goes_unjudged_when_the_judge_is_a_no_op(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, "tests/c20/test_c20_unit_gate.py::test_judge_records_the_verdict_under_its_label_and_refuses_a_wrong_unit_or_a_non_finite_pd",
           lambda r: edit(r, "data-pipeline/pipeline/cases/c20/fits.py",
                          'unit_export.record_units(CASE_ID, "bake_only", label, check_units(label, pds, labels))',
                          'unit_export.record_units(CASE_ID, "bake_only", label, {"pairs_checked": 0, "blocking": 0, "advisories": []})'),
           "test_judge_records_the_verdict_under_its_label_and_refuses_a_wrong_unit_or_a_non_finite_pd")


def test_adversarial_ct2422_c06_writes_the_stand_in_when_the_refusal_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, "tests/c06/test_c06_no_stand_in.py::test_a_missing_lifetime_prediction_raises_with_the_row_named_and_writes_no_stand_in",
           lambda r: edit_re(r, "data-pipeline/pipeline/cases/c06/backtest.py", r'    raise ValueError\(f"C06 \{where\}: there is no predicted.*?\n',
                             "    return 1e-9\n"),
           "test_a_missing_lifetime_prediction_raises_with_the_row_named_and_writes_no_stand_in")


def test_adversarial_ct2423_a_slack_above_ten_loads_when_the_bound_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_a_slack_above_ten_does_not_load",
           lambda r: edit(r, UNIT_GATE, "MAX_SLACK = 10.0", "MAX_SLACK = 1e12"), "test_a_slack_above_ten_does_not_load")


def test_adversarial_ct2423_a_declared_slack_widens_nothing_when_the_multiplication_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_slack_widens_a_scalar_and_a_series_by_hand_computed_ranges",
           lambda r: edit(r, UNIT_GATE, 'float(pair.get("slack", RANGE_SLACK))', "RANGE_SLACK"),
           "test_slack_widens_a_scalar_and_a_series_by_hand_computed_ranges")


def test_adversarial_ct2424_the_c03_count_is_judged_without_its_domain_when_the_domain_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_the_c03_count_declares_its_domain_and_a_negative_count_is_refused",
           strip_keys("c03-sequential-defaults", "domain", "domain_reason"),
           "test_the_c03_count_declares_its_domain_and_a_negative_count_is_refused")


def test_adversarial_ct2425_a_null_container_raises_when_the_stated_absence_rule_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo,
           f"{GATE}::test_a_null_container_on_the_way_to_a_prediction_is_an_advisory_and_judges_nothing_where_the_pair_declares_the_absence",
           lambda r: edit(r, UNIT_GATE, "        if child is None and (seg.depth > 0 or i + 1 < len(segments)):", "        if False:"),
           "test_a_null_container_on_the_way_to_a_prediction_is_an_advisory_and_judges_nothing_where_the_pair_declares_the_absence")


def test_adversarial_ct2426_the_conformal_forecasts_go_unjudged_when_their_pair_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_the_conformal_pairs_judge_the_published_windows_and_the_withheld_windows_in_memory",
           drop_pair("c11-conformal-var"), "test_the_conformal_pairs_judge_the_published_windows_and_the_withheld_windows_in_memory")


def test_adversarial_ct2427_a_prediction_nulled_everywhere_is_written_when_the_all_null_rule_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_a_pair_whose_every_binding_is_a_null_container_raises_unless_it_declares_the_absence",
           lambda r: edit(r, UNIT_GATE, '    if tally["null"] and not tally["valued"] and not pair.get("absent_ok"):', "    if False:"),
           "test_a_pair_whose_every_binding_is_a_null_container_raises_unless_it_declares_the_absence")


def test_adversarial_ct2428_a_full_c11_bake_without_its_conformal_block_is_written_when_the_check_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, "tests/c11/test_c11_documents.py::test_a_full_bake_whose_window_has_no_conformal_block_is_refused_with_the_window_named",
           lambda r: edit(r, "data-pipeline/pipeline/cases/c11/bake.py", "        if bare:\n            raise RuntimeError(f\"a full bake built window",
                          "        if False:\n            raise RuntimeError(f\"a full bake built window"),
           "test_a_full_bake_whose_window_has_no_conformal_block_is_refused_with_the_window_named")


def test_adversarial_ct2429_a_negative_c18_overestimate_is_refused_when_the_slack_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{GATE}::test_c18_has_one_pair_against_the_high_end_of_the_published_range",
           strip_keys("c18-rosenberg-schuermann", "slack", "slack_reason"), "test_c18_has_one_pair_against_the_high_end_of_the_published_range")


def test_adversarial_ct2430_a_snapshot_is_put_over_a_running_bake_when_the_newer_file_refusal_is_removed(base_copy: Path, repo: Path) -> None:
    refute(base_copy, repo, f"{BAKE}::test_a_case_folder_with_a_file_newer_than_the_snapshot_is_refused_unless_forced",
           lambda r: edit(r, PIPELINE, "    if newer and not force:", "    if False:"),
           "test_a_case_folder_with_a_file_newer_than_the_snapshot_is_refused_unless_forced")
