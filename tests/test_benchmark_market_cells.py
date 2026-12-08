"""E10 (BL-119, market): the methods-compared benchmark reads the cells K-1, K-2, K-3 and K-6 from the committed case documents, each with its citation.

The document is built in memory from the committed case documents (``methods.build``), never read from ``data/derived/benchmark`` (the main session
regenerates that once, after the units of 1.03.000). A cell here is a value copied from a case document the bake wrote: none cites a manuscript
result file, and the cited value is the value at the cited pointer."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline.benchmark import methods as bm

ROOT = Path(__file__).resolve().parents[1]
WRAPPED10 = ("hs-250", "garch-t", "fhs", "hs-500", "awhs", "dn-rolling", "ewma", "gjr-t", "egarch-t", "evt-mf")
WINDOWS = ("calm-2004-06", "equity-2007-09", "equity-2020", "rates-2022", "fx-2008", "mixed-2023")
DESKS = ("persistence-0.90", "persistence-0.995", "dispersion-0.20", "dispersion-0.50", "pricing-noise-0.05", "pricing-noise-0.30")


@pytest.fixture(scope="module")
def doc() -> dict:
    return bm.build(ROOT)


def question(doc: dict, qid: str) -> dict:
    return next(q for q in doc["questions"] if q["id"] == qid)


def row(q: dict, rid: str) -> dict:
    return next(r for r in q["rows"] if r["id"] == rid)


def cells(r: dict, metric: str) -> list[dict]:
    return [c for c in r["cells"] if c["metric"] == metric]


def committed(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def at(node, pointer: str):
    for raw in pointer.split("/")[1:]:
        tok = raw.replace("~1", "/").replace("~0", "~")
        node = node[int(tok)] if isinstance(node, list) else node[tok]
    return node


def test_k1_every_ladder_model_carries_its_kupiec_and_conditional_coverage_p_in_every_window(doc):
    q = question(doc, "Q1")
    for r in q["rows"]:
        if r["id"] in ("expected",) or r["id"].endswith("-aci"):
            continue
        for metric in ("kupiec_1", "cc_1"):
            cs = cells(r, metric)
            assert len(cs) == len(WINDOWS) and all(c["cited"] for c in cs), (r["id"], metric)
            assert all(c["cited"]["pointer"].startswith("/tests/") for c in cs)


@pytest.mark.parametrize("model", WRAPPED10)
def test_k2_each_of_the_ten_wrapped_models_is_a_row_whose_cells_cite_the_conformal_rows(doc, model):
    r = row(question(doc, "Q1"), f"{model}-aci")
    for metric in ("fz0_1", "fz0_25", "exceed_1", "kupiec_1", "cc_1"):
        for c in cells(r, metric):
            assert c["cited"] and "/outputs/conformal/rows/" in c["cited"]["pointer"], (model, metric, c["column"])
            assert c["value"] == at(committed(c["cited"]["path"]), c["cited"]["pointer"])
    assert any(c["value"] is not None for c in cells(r, "exceed_1"))


def test_k3_the_real_window_cells_cite_the_c11_documents_and_no_manuscript_file(doc):
    q = question(doc, "Q2")
    run = next(r for r in q["runs"] if r["id"] == "real-windows")
    assert run["files"] and all(f.startswith("data/derived/C11/") for f in run["files"])
    for rid in ("e_rate", "e_cluster", "e_battery", "kupiec_cumulative", "kupiec_trailing", "traffic_light", "independence_trailing"):
        cs = cells(row(q, rid), "real_median")
        assert len(cs) == len(WINDOWS), rid
        for c in cs:
            assert c["cited"]["path"].startswith("data/derived/C11/") and "/outputs/sequential/summary/" in c["cited"]["pointer"]
            assert c["value"] == at(committed(c["cited"]["path"]), c["cited"]["pointer"])
            assert c["value"] is not None or c["null_reason"]
    assert not [f for r in q["runs"] if r["id"] == "real-windows" for f in r["files"] if "manuscripts" in f]


def test_k3_the_generator_run_carries_the_published_e_backtest_the_one_alternative_monitor_and_the_two_calibrated_comparators(doc):
    q = question(doc, "Q2")
    for rid, key in (("e_wwz_var", "e_wwz"), ("e_sprt3", "e_sprt3"), ("kupiec_sidak", "kupiec_sidak"), ("kupiec_calibrated", "kupiec_calibrated")):
        r = row(q, rid)
        size = cells(r, "gen_size")
        assert size and size[0]["cited"]["path"] == "data/derived/C22/other-families.json"
        assert f"/{key}/ever" in size[0]["cited"]["pointer"] and 0.0 <= size[0]["value"] <= 1.0
        assert len(cells(r, "gen_power")) == 6


def test_k3_the_rules_the_engine_cannot_run_stay_stated_as_absent_with_their_backlog_row(doc):
    q = question(doc, "Q2")
    left = [a for a in q["absent"] if "CUSUM" in a["method"]["en"]]
    assert len(left) == 1 and "K-3" in left[0]["backlog"] and "engine" in left[0]["reason"]["en"]


def test_k6_the_false_alarm_rate_on_desks_unlike_the_calibration_desk_cites_the_models_document(doc):
    q = question(doc, "Q3")
    run = next(r for r in q["runs"] if r["id"] == "unlike-desks")
    assert run["files"] == ["data/derived/C13/models-generator.json"]
    for rid, field in (("pla", "pla_amber_or_red"), ("complement", "family/any"), ("complement-pla", "family_with_pla")):
        cs = cells(row(q, rid), "false_alarm_unlike")
        assert [c["column"] for c in cs] == list(DESKS)
        for c in cs:
            assert c["cited"]["path"] == "data/derived/C13/models-generator.json" and "/fit/size_transfer/desks/" in c["cited"]["pointer"]
            assert c["cited"]["pointer"].endswith(f"/flags/{field}/rate") and c["value"] == at(committed(c["cited"]["path"]), c["cited"]["pointer"])


def test_k6_the_calibration_desk_runs_and_the_unlike_desks_share_no_file(doc):
    q = question(doc, "Q3")
    files = {r["id"]: set(r["files"]) for r in q["runs"]}
    assert files["desk"].isdisjoint(files["unlike-desks"])
