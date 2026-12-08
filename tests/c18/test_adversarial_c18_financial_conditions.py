"""Adversarial checks of C18's growth-at-risk rung on the financial conditions index: what is planted, and the gate that must refuse it
(docs/design/features/c18/validation.md, CT-1827 to CT-1832)."""
from __future__ import annotations

import copy
import datetime as dt
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from c18_support import C18, ROOT
from jsonschema import Draft202012Validator
from test_c18_financial_conditions import GFC, synthetic_history, weekly_csv

from pipeline.cases.c18 import stress_rungs as sr
from pipeline.io import fetch as manifest_fetch
from pipeline.io import nfci
from pipeline.io import sources as registry
from pipeline.stages import unit_gate

SCHEMA = json.loads((ROOT / "tests" / "c18" / "stress_rungs.schema.json").read_text(encoding="utf-8"))


def gar_details() -> dict:
    doc = json.loads((C18 / "models-banco-andino.json").read_text(encoding="utf-8"))
    return copy.deepcopy(next(m for m in doc["model"] if m["id"] == sr.GAR_MODEL_ID)["details"])


def schema_errors(details: dict) -> list[str]:
    return [f"{list(e.path)}: {e.message}" for e in Draft202012Validator(SCHEMA).iter_errors(details)]


# CT-1827 ------------------------------------------------------------------------------------------------


def test_adversarial_a_changed_byte_of_the_pinned_index_file_stops_the_fetch(tmp_path: Path) -> None:
    reg = registry.load()
    good = (b"Friday_of_Week,NFCI\n01/08/1971,0.594\n",)
    manifest = tmp_path / "manifest.json"
    row = manifest_fetch.fetch(nfci.SOURCE_ID, root=tmp_path, opener=lambda _u: iter(good), manifest_path=manifest, today=dt.date(2026, 12, 6), reg=reg)
    assert row["class"] == "derived-only" and row["files"][0]["retrieved"] == "2026-12-06"
    with pytest.raises(manifest_fetch.FetchError, match="bytes changed"):
        manifest_fetch.fetch(nfci.SOURCE_ID, root=tmp_path, opener=lambda _u: iter((good[0] + b" ",)), manifest_path=manifest, reg=reg)


def test_adversarial_the_index_registered_as_mirror_allowed_would_let_its_rows_in_and_the_class_check_refuses_the_mismatch() -> None:
    row = json.loads((ROOT / "data" / "sources" / "manifest.json").read_text(encoding="utf-8"))["sources"][nfci.SOURCE_ID]
    reg = {s["id"]: s["class"] for s in json.loads((ROOT / "data-pipeline" / "config" / "sources.json").read_text(encoding="utf-8"))["sources"]}
    assert row["class"] == reg[nfci.SOURCE_ID] == "derived-only"
    assert registry.load()[nfci.SOURCE_ID].mirrorable is False          # a class that is not mirror-allowed commits no raw rows (scripts/check_data_classes.py)


# CT-1828 ------------------------------------------------------------------------------------------------


def start_week_aggregation(weekly: pd.DataFrame) -> pd.DataFrame:
    """The planted defect: a week counted in the quarter that it STARTS in (the Friday's quarter would be the one that ends it), a look-ahead past the quarter end."""
    days = [dt.date.fromisoformat(s) - dt.timedelta(days=4) for s in weekly["friday"]]          # Monday of the week
    out: dict[str, list[float]] = {}
    for d, v in zip(days, weekly["nfci"], strict=True):
        out.setdefault(nfci.quarter_end_of(d).isoformat(), []).append(float(v))
    return pd.DataFrame({"quarter_end": list(out), "value": [float(np.mean(v)) for v in out.values()]})


def reads_after_the_quarter_end(aggregate, tmp_path: Path) -> bool:
    """True when moving every week that ends after a quarter's end moves that quarter's value."""
    base = weekly_csv(tmp_path / "a.csv", "2019-12-27", 28)
    w = nfci.read_weekly(base)
    moved = w.copy()
    moved.loc[moved["friday"] > "2020-03-31", "nfci"] += 100.0
    a, b = aggregate(w).set_index("quarter_end")["value"], aggregate(moved).set_index("quarter_end")["value"]
    return bool(abs(a["2020-03-31"] - b["2020-03-31"]) > 1e-9)


def test_adversarial_a_week_counted_in_the_quarter_it_starts_in_reads_past_the_quarter_end_and_the_reader_does_not(tmp_path: Path) -> None:
    assert reads_after_the_quarter_end(start_week_aggregation, tmp_path) is True          # the planted defect is found by the probe
    assert reads_after_the_quarter_end(lambda w: nfci.quarterly(w).table, tmp_path) is False


def test_adversarial_a_quarter_averaged_over_the_weeks_that_are_there_is_left_out_not_averaged(tmp_path: Path) -> None:
    q = nfci.quarterly(nfci.read_weekly(weekly_csv(tmp_path / "n.csv", "2020-01-10", 20)))          # the file starts a week into 2020 Q1
    assert "2020-03-31" not in set(q.table["quarter_end"]) and "2020-03-31" in {d["quarter_end"] for d in q.dropped}


# CT-1829 ------------------------------------------------------------------------------------------------


def test_adversarial_the_stand_in_presented_as_the_rung_is_refused_by_the_schema() -> None:
    d = gar_details()
    assert schema_errors(d) == []
    d["growth_at_risk"]["regressors"] = ["real_gdp_growth", "term_spread"]
    for w in d["growth_at_risk"]["windows"]:
        w["variable"] = "term_spread"
    assert schema_errors(d)


def test_adversarial_a_fit_that_reaches_the_episode_is_refused_for_the_index_too() -> None:
    with pytest.raises(ValueError, match="not before the episode"):
        sr.gar_window(synthetic_history(), sr.Window("overlap", "2008-03-31", "2008-03-31", "2009-12-31", {"en": "x", "es": "x"}))
    h = synthetic_history()
    a, b = sr.gar_window(h, GFC), sr.gar_window(h.assign(financial_conditions=lambda x: np.where(x["quarter_end"] > "2007-12-31", 9.0, x["financial_conditions"])), GFC)
    assert a["coefficients"] == b["coefficients"]


# CT-1830 ------------------------------------------------------------------------------------------------


def test_adversarial_a_weekly_row_in_the_committed_block_is_refused_by_the_schema() -> None:
    d = gar_details()
    d["growth_at_risk"]["financial_conditions"]["quarters"][0]["friday"] = "1976-01-02"
    assert any("friday" in e or "Additional" in e for e in schema_errors(d))
    d = gar_details()
    d["growth_at_risk"]["financial_conditions"]["quarters"][0]["weeks"] = 1
    assert schema_errors(d)
    d = gar_details()
    d["growth_at_risk"]["financial_conditions"]["source_class"] = "mirror-allowed"
    assert schema_errors(d)


def test_adversarial_the_committed_block_holds_fewer_rows_than_the_weeks_of_the_file() -> None:
    n_weeks = (dt.date(2025, 12, 31) - dt.date(1976, 1, 1)).days // 7
    assert len(gar_details()["growth_at_risk"]["financial_conditions"]["quarters"]) < n_weeks / 10


# CT-1831 ------------------------------------------------------------------------------------------------


def skewed_t_findings(rec: dict) -> list[str]:
    out = []
    if rec["status"] == "fitted":
        if rec["nu_at_upper_bound"] != bool(rec["nu"] >= sr.NU_UPPER_BOUND * (1 - 1e-6)):
            out.append("the flag of the degrees-of-freedom bound disagrees with nu")
        if rec["distance"] < 0 or rec["sigma"] <= 0:
            out.append("a fit with a negative distance or a non-positive scale")
    elif not rec.get("reason"):
        out.append("a fit that is not made carries no reason")
    return out


def test_adversarial_a_fit_at_the_bound_that_is_not_flagged_and_a_failure_without_a_reason_are_found() -> None:
    for w in gar_details()["growth_at_risk"]["windows"]:
        assert skewed_t_findings(w["skewed_t_at_first_origin"]) == [] and skewed_t_findings(w["stand_in"]["skewed_t_at_first_origin"]) == []
    planted = {"status": "fitted", "mu": 1.0, "sigma": 2.0, "alpha": 0.1, "nu": 1000.0, "distance": 0.01, "nu_at_upper_bound": False}
    assert skewed_t_findings(planted)
    assert skewed_t_findings({"status": "not-fitted", "reason": ""})
    d = gar_details()
    d["growth_at_risk"]["windows"][0]["skewed_t_at_first_origin"] = {"status": "fitted", "mu": 1.0, "sigma": 2.0, "alpha": 0.1, "nu": 5.0, "distance": 0.01}
    assert schema_errors(d)          # the flag is required: a fit never hides that its degrees of freedom ran to the bound


# CT-1832 ------------------------------------------------------------------------------------------------


def test_adversarial_a_finding_that_prints_another_ratio_than_the_measured_one_is_found() -> None:
    d = json.loads((C18 / "models-banco-andino.json").read_text(encoding="utf-8"))
    var = next(m for m in d["model"] if m["id"] == sr.VAR_MODEL_ID)["details"]
    block = {"growth_at_risk": gar_details()["growth_at_risk"]}
    want = sr.gar_finding(block)
    assert want["en"] in var["statement"]["en"] and want["es"] in var["statement"]["es"]
    planted = copy.deepcopy(block)
    planted["growth_at_risk"]["summary"][0]["mean_pinball_ratio"] += 0.1
    assert sr.gar_finding(planted)["en"] not in var["statement"]["en"]          # the committed statement is not the one the changed number would give


# CT-1833 ------------------------------------------------------------------------------------------------


def test_adversarial_quantiles_written_as_an_index_level_instead_of_a_growth_rate_are_refused_by_the_unit_gate() -> None:
    spec = unit_gate.load_spec(ROOT / "data-pipeline" / "config" / "unit_pairs.json")
    doc = json.loads((C18 / "models-banco-andino.json").read_text(encoding="utf-8"))
    ok = unit_gate.check_document("C18", "models-banco-andino.json", doc, spec)
    assert ok.pairs_checked >= 1 and unit_gate.blocking(ok.violations) == []
    bad = copy.deepcopy(doc)
    rec = next(m for m in bad["model"] if m["id"] == sr.GAR_MODEL_ID)
    for w in rec["details"]["growth_at_risk"]["windows"]:
        for o in w["origins"]:
            o["quantiles"] = [100.0 + q for q in o["quantiles"]]          # an index level of 103 where a growth of 3 percent is meant
    got = unit_gate.check_document("C18", "models-banco-andino.json", bad, spec)
    assert any(v["pair"] == "c18-growth-at-risk" for v in unit_gate.blocking(got.violations))
