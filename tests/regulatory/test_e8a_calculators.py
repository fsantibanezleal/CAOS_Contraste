"""E8A (1.03.000, BL-076): the regulatory parity bake gains the standardised approach to CVA risk, the default risk charge for
non-securitisations and the residual risk add-on. The producer tests of the regulatory-calculators contract 2.0.0: every value of the
new cases is a return value of riskvalidation 1.5.1 (sa_cva, drc, rrao), a derived case is labelled derived and the one official
example (the Basel FAQ under MAR22.15 and MAR22.16) is labelled official, every case and table cites its paragraph and the engine's
in-force date, and a planted engine value reaches the document."""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import pytest
from reg_support import COMMITTED, INPUTS, ROOT, by_id, load_semantics, out

sys.path.insert(0, str(ROOT / "tests"))
sys.path.insert(0, str(ROOT / "tests" / "contracts"))
import contract_schemas as cs  # noqa: E402

REF = "regulatory/calculators"
SA_CVA = ["sa-cva-single-factor", "sa-cva-perfect-hedge", "sa-cva-correlated-factors", "sa-cva-from-sensitivities",
          "sa-cva-cross-bucket", "sa-cva-cap-and-floor"]
DRC = ["drc-basel-faq-mar22-15", "drc-seniority-and-maturity", "drc-bucket-hedge-benefit", "drc-floor-at-zero", "drc-three-buckets-plain-sum"]
RRAO = ["rrao-simple-sum", "rrao-exclusions", "rrao-no-offsetting"]
NEW_TABLES = ["mar50-56-table-3", "mar50-56-table-4", "mar22-12-lgd", "mar22-15-maturity-weight", "mar22-19-seniority", "mar22-24-table-2", "mar23-8-risk-weights"]


def committed() -> dict:
    return json.loads(COMMITTED.read_text(encoding="utf-8"))


@pytest.fixture(params=["built", "committed"])
def doc(request):
    return request.getfixturevalue("built") if request.param == "built" else committed()


# --- the cases, their labels, paragraphs and dates ----------------------------------------------------------------------------


def test_the_document_holds_every_new_case_under_its_calculator(doc) -> None:
    ex = by_id(doc)
    for ids, calculator in ((SA_CVA, "sa-cva"), (DRC, "drc"), (RRAO, "rrao")):
        for i in ids:
            assert i in ex, i
            assert ex[i]["calculator"] == calculator, i
    assert len(doc["official_examples"]) == 8 and len(doc["invariant_cases"]) == 21


def test_the_one_official_example_is_the_faq_and_every_other_new_case_is_derived(doc) -> None:
    ex = by_id(doc)
    faq = ex["drc-basel-faq-mar22-15"]
    assert faq["kind"] == "official-example" and faq["paragraph"] == "MAR22.15" and "MAR22.16" in faq["paragraph_range"]
    assert "FAQ" in faq["source"] and "DERIVED" not in faq["source"]
    assert {p["name"]: p["value"] for p in faq["published"]} == {"jtd_equity": 2.5, "jtd_future": -2.5, "net_jtd": 0}
    for i in SA_CVA + DRC[1:] + RRAO:
        e = ex[i]
        assert e["kind"] == "invariant" and e["published"] == [] and e["holds"] is True, i
        assert "DERIVED" in e["source"] and "not published" in e["source"], i


def test_every_new_case_cites_its_paragraph_and_the_in_force_date_of_the_engines_chapter(doc) -> None:
    from riskvalidation.regulatory import drc, rrao, sa_cva

    dates = {"MAR50": sa_cva.MAR50_IN_FORCE, "MAR22": drc.MAR22_IN_FORCE, "MAR23": rrao.MAR23_IN_FORCE}
    ex = by_id(doc)
    for i in SA_CVA + DRC + RRAO:
        e = ex[i]
        chapter = e["paragraph"][:5]
        assert e["in_force_date"] == dates[chapter], i
        assert e["published_date"] in ("2020-07-08", "2020-03-27"), i
        for v in e["inputs"] + e["outputs"]:
            assert v["paragraph"] and v["paragraph"][:5] in dates, (i, v["name"])
        assert e["title"]["en"] and e["title"]["es"] and e["tolerance_relative"] == 1e-9


# --- the numbers, from the engine ---------------------------------------------------------------------------------------------


def test_the_sa_cva_cases_hold_the_derived_numbers(doc) -> None:
    ex = by_id(doc)
    a = ex["sa-cva-single-factor"]
    assert (out(a, "k_b"), out(a, "s_b"), out(a, "k")) == (100.0, 100.0, 100.0)
    b = ex["sa-cva-perfect-hedge"]
    assert out(b, "ws") == [0.0] and out(b, "k_b") == pytest.approx(10.0, rel=1e-12) and out(b, "s_b") == 0.0
    c = ex["sa-cva-correlated-factors"]
    assert out(c, "k_b_unhedged") == pytest.approx(math.sqrt(21600.0), rel=1e-12)
    assert out(c, "k_b_hedged") == pytest.approx(math.sqrt(10000 + 400 + 2 * 0.91 * 2000 + 0.01 * 900), rel=1e-12)
    d = ex["sa-cva-from-sensitivities"]
    assert out(d, "ws_cva") == pytest.approx([22200.0, 9300.0], rel=1e-12)
    assert out(d, "k_b") == pytest.approx(30904.48511138796, rel=1e-12)
    assert out(d, "s_b") == pytest.approx(out(d, "k_b"), rel=1e-12)  # the sum of WS, 31,500, is capped at K_b
    assert out(d, "capital") == pytest.approx(out(d, "k_delta"), rel=1e-12) and out(d, "rwa") == pytest.approx(12.5 * out(d, "capital"), rel=1e-12)
    e = ex["sa-cva-cross-bucket"]
    assert out(e, "k") == pytest.approx(math.sqrt(100**2 + 60**2 + 2 * 0.5 * 100 * -60), rel=1e-12)
    f = ex["sa-cva-cap-and-floor"]
    assert out(f, "s_b_1") == pytest.approx(out(f, "k_b_1"), rel=1e-12) and out(f, "s_b_2") == pytest.approx(-out(f, "k_b_2"), rel=1e-12)
    given = {v["name"]: v["value"] for v in f["inputs"]}
    assert sum(given["ws_cva_1"]) > out(f, "k_b_1") and sum(given["ws_cva_2"]) < -out(f, "k_b_2")


def test_the_drc_cases_hold_the_derived_numbers_and_the_official_example(doc) -> None:
    ex = by_id(doc)
    faq = ex["drc-basel-faq-mar22-15"]
    assert out(faq, "jtd_future") == -2.5 and out(faq, "jtd_equity") == 2.5 and out(faq, "net_jtd") == 0.0
    assert out(faq, "net_long") == 0.0 and out(faq, "net_short") == 0.0
    b = ex["drc-seniority-and-maturity"]
    assert (out(b, "jtd_senior_one_year"), out(b, "jtd_senior_half_year")) == (75.0, 37.5)
    assert (out(b, "net_long_equity_short"), out(b, "net_short_equity_short")) == (0.0, -25.0)  # a short in the equity offsets the senior long
    assert (out(b, "net_long_senior_short"), out(b, "net_short_senior_short")) == (100.0, -75.0)  # a short in the senior bond does not offset the equity long
    c = ex["drc-bucket-hedge-benefit"]
    assert out(c, "hedge_benefit_ratio") == pytest.approx(2 / 3, rel=1e-12) and out(c, "drc_bucket") == pytest.approx(1.0, rel=1e-12)
    d = ex["drc-floor-at-zero"]
    assert out(d, "hedge_benefit_ratio") == pytest.approx(10 / 110, rel=1e-12) and out(d, "drc_bucket") == 0.0
    e = ex["drc-three-buckets-plain-sum"]
    assert [out(e, f"drc_{k}") for k in ("corporates", "sovereigns", "local_governments")] == pytest.approx([1.0, 1.0, 1.0])
    assert out(e, "drc") == pytest.approx(3.0, rel=1e-12)


def test_the_rrao_cases_hold_the_derived_numbers_and_the_engines_refusal_message(doc) -> None:
    ex = by_id(doc)
    a = ex["rrao-simple-sum"]
    assert (out(a, "exotic_charge"), out(a, "other_charge"), out(a, "charge")) == (pytest.approx(2.0), pytest.approx(1.0), pytest.approx(3.0))
    b = ex["rrao-exclusions"]
    assert [out(b, n) for n in ("category_back_to_back", "category_listed_other", "category_listed_exotic", "category_other")] == \
        ["excluded", "excluded", "exotic", "other"]
    c = ex["rrao-no-offsetting"]
    assert out(c, "exotic_notional") == 300.0 and out(c, "charge") == pytest.approx(3.0, rel=1e-12)
    assert out(c, "refusal_negative_notional") == "exotic_gross_notionals must be at least 0, got -150"


# --- every value comes from the engine ----------------------------------------------------------------------------------------


def test_the_inputs_file_holds_no_output_of_the_new_cases() -> None:
    data = json.loads(INPUTS.read_text(encoding="utf-8"))
    entries = {e["id"]: e for e in data["official_examples"] + data["invariant_cases"]}
    for i in SA_CVA + DRC + RRAO:
        assert i in entries and "outputs" not in entries[i], i
        assert all(set(s) == {"name", "symbol", "unit", "basis", "paragraph"} for s in entries[i]["output_specs"]), i


def test_adversarial_a_planted_engine_value_reaches_the_sa_cva_the_drc_and_the_rrao_cases(monkeypatch) -> None:
    from pipeline.regulatory import bake
    from riskvalidation.regulatory import drc, rrao, sa_cva

    monkeypatch.setattr(sa_cva, "bucket_k", lambda *a, **k: 7.25)
    monkeypatch.setattr(drc, "bucket_drc", lambda *a, **k: 4.5)
    real = rrao.rrao

    def planted(exotic, other):
        r = real(exotic, other)
        return type(r)(r.exotic_notional, r.other_notional, r.exotic_charge, r.other_charge, 98765.4, r.paragraphs)

    monkeypatch.setattr(rrao, "rrao", planted)
    doc = bake.build()
    ex = by_id(doc)
    assert out(ex["sa-cva-single-factor"], "k_b") == 7.25
    assert out(ex["drc-bucket-hedge-benefit"], "drc_bucket") == 4.5
    assert out(ex["rrao-simple-sum"], "charge") == 98765.4


def test_adversarial_a_refusal_of_the_engine_is_recorded_with_its_message_never_a_value(monkeypatch) -> None:
    from pipeline.regulatory import bake
    from riskvalidation.regulatory import rrao

    real = rrao.rrao

    def refuse(exotic, other):
        if any(x < 0 for x in exotic):
            raise ValueError("planted refusal of a net notional (MAR23.8)")
        return real(exotic, other)

    monkeypatch.setattr(rrao, "rrao", refuse)
    assert out(by_id(bake.build())["rrao-no-offsetting"], "refusal_negative_notional") == "planted refusal of a net notional (MAR23.8)"


def test_adversarial_the_bake_refuses_a_transcribed_input_the_engines_table_does_not_hold(monkeypatch) -> None:
    from pipeline.regulatory import bake
    from riskvalidation.regulatory import drc

    planted = dict(drc.DEFAULT_RISK_WEIGHTS)
    planted["BBB"] = type(planted["BBB"])(0.07, "MAR22.24", "MAR22.24 Table 2", "2023-01-01")
    monkeypatch.setattr(drc, "DEFAULT_RISK_WEIGHTS", planted)
    with pytest.raises(ValueError, match="rw_bbb"):
        bake.build()


# --- the tables the live ports read -------------------------------------------------------------------------------------------


def test_the_new_parameter_tables_are_the_engines_with_their_paragraph_and_date(doc) -> None:
    from riskvalidation.regulatory import drc, rrao, sa_cva

    tables = {t["id"]: t for t in doc["parameter_tables"]}
    assert len(tables) == 11 and set(NEW_TABLES) <= set(tables)
    rows = lambda i: {(r["key"], r["parameter"]): r["value"] for r in tables[i]["rows"]}  # noqa: E731
    assert rows("mar50-56-table-3") == {(f, "risk_weight"): p.value for f, p in sa_cva.IR_DELTA_RISK_WEIGHTS_SPECIFIED.items()}
    corr = rows("mar50-56-table-4")
    fs = sa_cva.IR_FACTORS_SPECIFIED
    assert len(corr) == 15 and all(corr[(f"{fs[i]}|{fs[j]}", "correlation")] == float(sa_cva.IR_DELTA_CORRELATION_SPECIFIED[i, j])
                                   for i in range(6) for j in range(i + 1, 6))
    assert rows("mar22-12-lgd") == {(k, "lgd"): p.value for k, p in drc.LGD.items()}
    assert rows("mar22-24-table-2") == {(k, "risk_weight"): p.value for k, p in drc.DEFAULT_RISK_WEIGHTS.items()}
    assert rows("mar22-15-maturity-weight") == {("horizon_years", "years"): drc.HORIZON_YEARS.value, ("floor_years", "years"): drc.MATURITY_FLOOR_YEARS.value}
    assert rows("mar22-19-seniority") == {(k, "rank"): float(v) for k, v in drc.SENIORITY.items()}
    assert rows("mar23-8-risk-weights") == {("exotic-underlying", "risk_weight"): rrao.RW_EXOTIC.value,
                                            ("other-residual-risks", "risk_weight"): rrao.RW_OTHER.value}
    want = {"mar50-56-table-3": ("MAR50.56", sa_cva.MAR50_IN_FORCE), "mar50-56-table-4": ("MAR50.56", sa_cva.MAR50_IN_FORCE),
            "mar22-12-lgd": ("MAR22.12", drc.MAR22_IN_FORCE), "mar22-19-seniority": ("MAR22.19", drc.MAR22_IN_FORCE),
            "mar22-15-maturity-weight": ("MAR22.15", drc.MAR22_IN_FORCE),
            "mar22-24-table-2": ("MAR22.24", drc.MAR22_IN_FORCE), "mar23-8-risk-weights": ("MAR23.8", rrao.MAR23_IN_FORCE)}
    for i, (paragraph, date) in want.items():
        assert (tables[i]["paragraph"], tables[i]["in_force_date"]) == (paragraph, date), i


# --- the contract -------------------------------------------------------------------------------------------------------------


def test_the_document_validates_and_the_checker_is_clean_with_the_new_cases(built) -> None:
    assert cs.errors(REF, built) == []
    assert load_semantics().check_regulatory(built) == []


def test_the_committed_document_is_the_one_the_bake_makes_with_the_new_cases(built) -> None:
    assert committed() == json.loads(json.dumps(built))


# --- adversarial: the independent checker and the schema refuse a planted defect --------------------------------------------


def _case(d: dict, case_id: str) -> dict:
    return next(e for e in d["official_examples"] + d["invariant_cases"] if e["id"] == case_id)


def test_adversarial_a_moved_derived_number_is_found_by_the_independent_checker(doc) -> None:
    import copy

    sem = load_semantics()
    assert sem.check_regulatory(doc) == []
    for case_id, name in [("sa-cva-from-sensitivities", "capital"), ("drc-bucket-hedge-benefit", "drc_bucket"), ("rrao-simple-sum", "charge"),
                          ("drc-basel-faq-mar22-15", "jtd_future")]:
        bad = copy.deepcopy(doc)
        value = next(o for o in _case(bad, case_id)["outputs"] if o["name"] == name)
        value["value"] = value["value"] * 1.001 + 0.001
        assert sem.check_regulatory(bad) != [], (case_id, name)


def test_adversarial_a_moved_table_value_is_found_by_the_independent_checker(doc) -> None:
    import copy

    sem = load_semantics()
    for table_id, key in [("mar22-24-table-2", "BBB"), ("mar50-56-table-3", "1y"), ("mar23-8-risk-weights", "exotic-underlying"), ("mar22-12-lgd", "senior")]:
        bad = copy.deepcopy(doc)
        row = next(r for t in bad["parameter_tables"] if t["id"] == table_id for r in t["rows"] if r["key"] == key)
        row["value"] = row["value"] * 1.01
        assert sem.check_regulatory(bad) != [], table_id


def test_adversarial_a_derived_case_passed_off_as_published_is_refused(doc) -> None:
    import copy

    bad = copy.deepcopy(doc)
    case = _case(bad, "sa-cva-single-factor")
    case["kind"] = "official-example"
    assert cs.errors(REF, bad) != [] or load_semantics().check_regulatory(bad) != []
    again = copy.deepcopy(doc)
    _case(again, "drc-basel-faq-mar22-15")["published"] = []
    assert cs.errors(REF, again) != [] or load_semantics().check_regulatory(again) != []


def test_adversarial_a_dropped_case_or_table_is_refused_by_the_schema(doc) -> None:
    import copy

    bad = copy.deepcopy(doc)
    bad["invariant_cases"] = [e for e in bad["invariant_cases"] if e["id"] not in ("sa-cva-cap-and-floor", "rrao-no-offsetting")]  # the schema floor is 20 and the document holds 21
    assert cs.errors(REF, bad) != []
    bad = copy.deepcopy(doc)
    bad["parameter_tables"] = [t for t in bad["parameter_tables"] if t["id"] != "mar22-24-table-2"]
    assert cs.errors(REF, bad) != []
    bad = copy.deepcopy(doc)
    bad["official_examples"] = [e for e in bad["official_examples"] if e["id"] != "drc-basel-faq-mar22-15"]
    assert cs.errors(REF, bad) != []


def test_adversarial_a_new_case_or_table_without_its_paragraph_or_in_force_date_is_refused(doc) -> None:
    import copy

    for case_id in ("sa-cva-from-sensitivities", "drc-basel-faq-mar22-15", "rrao-exclusions"):
        for field in ("paragraph", "in_force_date"):
            bad = copy.deepcopy(doc)
            del _case(bad, case_id)[field]
            assert cs.errors(REF, bad) != [], (case_id, field)
    for table_id in ("mar50-56-table-4", "mar22-19-seniority", "mar23-8-risk-weights"):
        for field in ("paragraph", "in_force_date"):
            bad = copy.deepcopy(doc)
            del next(t for t in bad["parameter_tables"] if t["id"] == table_id)[field]
            assert cs.errors(REF, bad) != [], (table_id, field)
