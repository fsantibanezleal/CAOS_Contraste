"""Plants for the requirements whose gate is a web test (vitest): CT-004, CT-104, CT-105, CT-112 to CT-114, CT-209,
CT-210, CT-215, CT-216, CT-308, CT-309, CT-410 to CT-412, CT-420, CT-2026, CT-2027, WB-022, WB-023, CT-524, CT-1826, CT-1314, CT-714, CT-421 to CT-423, CT-623, CT-1113, CT-1329, CT-218. Each plants one defect in a copy (a committed artifact or a
source file of the frontend), runs the web test on the copy with the installed packages linked in, and asserts the clean
copy passes and the planted one fails naming the check.

They need node and `npm ci` in frontend/ (the validation rows say `local-only`); the pipeline-side twin of each exists
in the other test_adv_* files wherever the requirement has a pipeline side."""
from __future__ import annotations

from pathlib import Path

import pytest
from product_planting import WEB_READY, edit, edit_json, prune_planned_cases, refute_web

pytestmark = pytest.mark.skipif(not WEB_READY, reason="needs node and `npm ci` in frontend/")


def _json(rel: str, fn):
    return lambda r: edit_json(r, rel, fn)


def test_ct004_an_undeclared_key_in_a_committed_index_is_found_by_the_contract_test(repo: Path) -> None:
    def mutate(d: dict) -> None:
        d["invented_key"] = 1

    refute_web(repo, "src/lib/contract.test.ts", _json("data/derived/manifests/index.json", mutate), "CONTRACT 2",
               prepare=prune_planned_cases)


def test_ct004_a_family_contract_key_the_web_does_not_declare_is_found(repo: Path) -> None:
    def mutate(d: dict) -> None:
        d["invented_key"] = 1

    refute_web(repo, "src/lib/contract.test.ts", _json("data/derived/contract/scored_sample.json", mutate), "CONTRACT 1",
               prepare=prune_planned_cases)


def test_ct104_a_threshold_labelled_regulatory_without_a_paragraph_reference_is_found(repo: Path) -> None:
    refute_web(repo, "src/lib/labels.test.ts",
               lambda r: edit(r, "frontend/src/lib/policy.ts", "Policy threshold, not regulatory", "Regulatory threshold"),
               "threshold labels", prepare=prune_planned_cases)


def test_ct105_a_committed_score_one_point_off_the_live_scorecard_is_found(repo: Path) -> None:
    def mutate(d: dict) -> None:
        d["outputs"]["sample"]["scorecard_score"][0] += 1

    refute_web(repo, "src/engine/parity.test.ts", _json("data/derived/C01/holdout.json", mutate), "scorecard points, scores and PDs",
               prepare=prune_planned_cases)


def test_ct112_a_renamed_group_of_the_instrument_is_found_by_the_order_test(repo: Path) -> None:
    refute_web(repo, "src/workbench/workbench.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/Workbench.tsx", "label: { en: 'Validation', es: 'Validación' }",
                              "label: { en: 'Checks', es: 'Validación' }"),
               "the instrument groups are the six questions, in order")


def test_ct113_a_view_without_its_lane_badge_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/workbench.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/ContextView.tsx",
                              "<PlotCard title={{ en: 'The case', es: 'El caso' }} lane={REPLAY}",
                              "<PlotCard title={{ en: 'The case', es: 'El caso' }}"),
               "a view without its lane")


def test_ct114_a_context_that_does_not_name_the_licence_class_of_a_source_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/workbench.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/ContextView.tsx", "data-licence-class={s?.class}", 'data-licence-class="unstated"'),
               "context names sources, licences and truth status")


def test_ct209_an_irb_risk_weight_one_part_in_a_million_off_the_live_port_is_found(repo: Path) -> None:
    def mutate(d: dict) -> None:
        d["outputs"]["parity"]["irb"][0]["risk_weight"] *= 1.000001

    refute_web(repo, "src/engine/credit.test.ts", _json("data/derived/C05/sp-2010.json", mutate), "the IRB risk weight equals regulatory.irb")


def test_ct210_a_renamed_group_of_the_c05_instrument_is_found_by_the_order_test(repo: Path) -> None:
    refute_web(repo, "src/workbench/c05.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c05/instrument.tsx", "label: { en: 'Validation', es: 'Validación' }",
                              "label: { en: 'Checks', es: 'Validación' }"),
               "the groups are the six questions, in order")


def test_ct215_a_retail_risk_weight_one_part_in_a_million_off_the_live_port_is_found(repo: Path) -> None:
    def mutate(d: dict) -> None:
        d["outputs"]["irb"]["parity"][0]["risk_weight"] *= 1.000001

    refute_web(repo, "src/engine/credit.test.ts", _json("data/derived/C01/holdout.json", mutate), "retail risk weight equals regulatory.irb")


def test_ct216_a_capital_view_that_does_not_say_a_floor_binds_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/workbench.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/CapitalView.tsx", 'data-lgd-floor="binding"', 'data-lgd-floor="ok"'),
               "says when the regime floor binds")


def test_ct216_a_capital_view_that_ignores_the_regime_floor_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/workbench.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/CapitalView.tsx", "lgdUsed(sel.lgd, floors[r]?.floor ?? null)", "sel.lgd"),
               "applies the regime floor from the document")


def test_ct216_a_web_floor_that_is_not_the_engines_is_found(repo: Path) -> None:
    refute_web(repo, "src/engine/credit.test.ts",
               lambda r: edit(r, "frontend/src/engine/credit.ts", "Math.max(lgd, floor)", "lgd"),
               "the floored points")


def test_ct216_a_floored_parity_point_one_part_in_a_million_off_the_engine_is_found(repo: Path) -> None:
    def mutate(d: dict) -> None:
        next(p for p in d["outputs"]["irb"]["parity"] if p["floor"] is not None)["risk_weight"] *= 1.000001

    refute_web(repo, "src/engine/credit.test.ts", _json("data/derived/C01/holdout.json", mutate), "retail risk weight equals regulatory.irb")


def test_ct308_an_exact_rejection_probability_one_part_in_a_million_off_the_live_port_is_found(repo: Path) -> None:
    def mutate(d: dict) -> None:
        d["fit"]["parity"][0]["probability"] *= 1.000001

    refute_web(repo, "src/engine/sizepower.test.ts", _json("data/derived/C22/models-generators.json", mutate), "CT-308")


def test_ct309_a_renamed_group_of_the_c22_instrument_is_found_by_the_order_test(repo: Path) -> None:
    refute_web(repo, "src/workbench/c22.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c22/instrument.tsx", "label: { en: 'Validation', es: 'Validación' }",
                              "label: { en: 'Checks', es: 'Validación' }"),
               "the groups are the six questions, in order")


def test_ct410_a_projected_default_rate_one_part_in_a_million_off_the_live_port_is_found(repo: Path) -> None:
    def mutate(d: dict) -> None:
        d["fit"]["parity"]["projection"][0]["default_rate"][3] *= 1.000001

    refute_web(repo, "src/engine/transitions.test.ts", _json("data/derived/C04/models-transitions.json", mutate), "transitions.test.ts")


def test_ct411_an_interval_bound_one_part_in_a_million_off_the_live_port_is_found(repo: Path) -> None:
    def mutate(d: dict) -> None:
        d["fit"]["parity"]["intervals"][0]["agresti_coull"][1] *= 1.000001

    refute_web(repo, "src/engine/transitions.test.ts", _json("data/derived/C04/models-transitions.json", mutate), "transitions.test.ts")


def test_ct411_a_capital_risk_weight_one_part_in_a_million_off_the_live_port_is_found(repo: Path) -> None:
    def mutate(d: dict) -> None:
        d["fit"]["parity"]["capital"][0]["risk_weight"] *= 1.000001

    refute_web(repo, "src/engine/transitions.test.ts", _json("data/derived/C04/models-transitions.json", mutate), "transitions.test.ts")


def test_ct412_a_renamed_group_of_the_c04_instrument_is_found_by_the_order_test(repo: Path) -> None:
    refute_web(repo, "src/workbench/c04.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c04/instrument.tsx", "label: { en: 'Validation', es: 'Validación' }",
                              "label: { en: 'Checks', es: 'Validación' }"),
               "the groups are the six questions, in order")


def test_ct420_a_rail_without_the_panel_estimate_position_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/c04/PanelCorrelation.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c04/instrument.tsx", "{agency && panel && (", "{false && ("),
               "gives the free knob and a Panel estimate position")


def test_wb022_a_stack_that_never_scrolls_as_one_box_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/stack-flow.test.ts",
               lambda r: edit(r, "frontend/src/workbench/layout.ts",
                              "  return m.stack - m.others - m.chart < Math.min(m.tables, toPx(TABLE_READ, remPx)) - 1;",
                              "  return false;"),
               "the stack scrolls as one box")


def test_ct2026_a_bar_card_without_its_plot_floor_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/c20/bar-stack.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c20/U14Common.tsx", "data-plot-floor={tight ? BAR_PLOT_FLOOR : undefined}",
                              "data-plot-floor={undefined}"),
               "declares the bar floor and the compact least height")


def test_ct2027_the_dataset_sentence_once_a_card_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/c20/bar-stack.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c20/ShockViews.tsx", "{block === 'shipped' ? <SgcdNotice sel={sel} /> : null}",
                              "<SgcdNotice sel={sel} />"),
               "carries the sentence of the dataset card once")


def test_wb023_a_bar_card_without_the_bar_floor_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/bar-cards.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c06/format.tsx", "data-plot-floor={tight ? BAR_PLOT_FLOOR : undefined}",
                              "data-plot-floor={undefined}"),
               "declares the bar floor and the compact least height")


def test_wb024_an_applicant_rail_that_reads_another_cases_sample_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/applicant-sample.test.ts",
               lambda r: edit(r, "frontend/src/workbench/Workbench.tsx", "  if (data?.manifest.case_id !== 'C01') return null;\n", ""),
               "gives none")


def test_ct524_a_pc_hazard_view_that_is_not_three_sub_views_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/c06/pch.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c06/instrument.tsx",
                              "      { id: 'pch-deciles', label: { en: 'PC-Hazard: deciles', es: 'PC-Hazard: deciles' }, content: <PchDecilesView sel={sel} /> },\n", ""),
               "the Validation group lists the three after the rungs")


def test_ct1826_a_variants_card_note_outside_its_stack_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/c18/variants-card.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c06/format.tsx", "      {foot}\n    </div>", "    </div>"),
               "the note of the reverse stress is a part of the stack")


def test_ct1314_a_lag_ladder_reason_outside_a_flowing_box_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/c13/lag-ladder-card.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c13/ComplementViews.tsx",
                              '<div className="ct-scroll" data-caos-flow="">\n            <p className="ct-note" data-state="unavailable">',
                              '<div className="ct-scroll">\n            <p className="ct-note" data-state="unavailable">'),
               "sit in a box that flows with the card")


def test_ct714_a_scenario_card_table_outside_a_scroll_box_is_found(repo: Path) -> None:
    refute_web(repo, "src/workbench/c07/delta-card.test.tsx",
               lambda r: edit(r, "frontend/src/workbench/c07/RegimeViews.tsx",
                              '        <div className="ct-scroll" data-caos-flow="">\n          {dv === null ? (',
                              '        <div>\n          {dv === null ? ('),
               "each card holds its table in a scroll box that flows")


# Release 1.03.001: the seven findings of the measured gate on release 1.03.000 (CT-421 to CT-423, CT-623, CT-1113, CT-1329, CT-218), each
# held by the one test file `gate-1-03-001.test.tsx`, which reads the committed documents the gate walks.
GATE_1_03_001 = "src/workbench/gate-1-03-001.test.tsx"


def test_ct421_an_intervals_chart_padded_with_empty_end_points_is_found(repo: Path) -> None:
    def plant(r: Path) -> None:
        edit(r, "frontend/src/workbench/c04/LiveViews.tsx",
             "x={{ values: GRADES.map((_, i) => i + 1), range: [0.5, GRADES.length + 0.5], label: GRADE_AXIS, format: { decimals: 0 } }}",
             "x={{ values: padded(GRADES.length), label: GRADE_AXIS, format: { decimals: 0 } }}")
        edit(r, "frontend/src/workbench/c04/LiveViews.tsx", "          series={drawn}\n          marks={[{ x: sel.grade + 1, label: G }]}",
             "          series={drawn.map(pad)}\n          marks={[{ x: sel.grade + 1, label: G }]}")

    refute_web(repo, GATE_1_03_001, plant, "F1: on every committed variant", prepare=prune_planned_cases)


def test_ct422_a_readout_that_repeats_not_available_on_four_rows_is_found(repo: Path) -> None:
    refute_web(repo, GATE_1_03_001,
               lambda r: edit(r, "frontend/src/workbench/c04/C04Common.tsx", "items={none ? [", "items={false ? ["),
               "a grade with no interval says it once", prepare=prune_planned_cases)


def test_ct423_an_equation_number_written_as_a_spanish_decimal_is_found(repo: Path) -> None:
    refute_web(repo, GATE_1_03_001,
               lambda r: edit(r, "frontend/src/workbench/c04/PanelCorrelationViews.tsx", "{markRefs(pick(asset, lang), lang)}", "{pick(asset, lang)}"),
               "the 3.4 of the note is inside a translate", prepare=prune_planned_cases)


def test_ct623_an_e_backtest_measure_outside_the_selection_key_is_found(repo: Path) -> None:
    refute_web(repo, GATE_1_03_001,
               lambda r: edit(r, "frontend/src/workbench/c11/instrument.tsx", "test: sel.test, measure },", "test: sel.test },"),
               "the instrument keys its views on the measure", prepare=prune_planned_cases)


def test_ct1113_a_simulator_card_without_its_chart_is_found(repo: Path) -> None:
    refute_web(repo, GATE_1_03_001,
               lambda r: edit(r, "frontend/src/workbench/c10/C10Common.tsx", "title={{ en: 'Size of the correlation test by series length', es: 'Tamaño de la prueba de correlación por largo de serie' }}",
                              "title={{ en: 'Test size', es: 'Tamaño de la prueba' }}"),
               "F2: the simulator card carries a bar chart", prepare=prune_planned_cases)


def test_ct1329_a_tests_sub_view_without_its_chart_is_found(repo: Path) -> None:
    refute_web(repo, GATE_1_03_001,
               lambda r: edit(r, "frontend/src/workbench/c13/TestsViews.tsx", "chart={(s) => <ZoneBars sel={s} />}", "chart={() => null}"),
               "F4: on every committed variant", prepare=prune_planned_cases)


def test_ct218_a_capital_sentence_outside_the_column_of_its_table_is_found(repo: Path) -> None:
    refute_web(repo, GATE_1_03_001,
               lambda r: edit(r, "frontend/src/workbench/CapitalView.tsx",
                              "            </table>\n            {exactA !== null && exactB !== null && exactAt !== null && (",
                              "            </table>\n          </div>\n          <div className=\"ct-share-2 ct-stack-natural\">\n            {exactA !== null && exactB !== null && exactAt !== null && ("),
               "F5: the sentence that checks the table", prepare=prune_planned_cases)
