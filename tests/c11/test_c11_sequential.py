"""BS-15 on the real windows of C11 (unit E10, cell K-3 of the methods-compared benchmark): the engine's e-process monitors and the fixed-window
comparators, read every day on the exceedance days of every model, tail level and window, inside the window document (``outputs.sequential``).

The block is recomputed here on a planted input by the engine itself (``riskvalidation.validation.sequential`` for the monitors,
``riskvalidation.validation.market.kupiec_pof`` for the Kupiec reading, ``riskvalidation.market.frtb`` for the Basel zone); the short-window
rule, the summary and the committed documents are each planted and found. The committed documents run through the same recomputation, and
the Kupiec and conditional-coverage p-values of every model (cell K-1, closed in 1.01.000) are asserted present."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from riskvalidation.market import frtb
from riskvalidation.validation import market as rv_market
from riskvalidation.validation.sequential import detection_time, eprocess_battery, var_hit_clustering_eprocess, var_hit_eprocess

from pipeline.cases.c11 import sequential as seq
from pipeline.cases.c11.constants import LEVELS, WINDOWS

ROOT = Path(__file__).resolve().parents[2]
COMMITTED = ROOT / "data" / "derived" / "C11"
WINDOW_IDS = tuple(w.window_id for w in WINDOWS)


def committed(window: str) -> dict:
    return json.loads((COMMITTED / f"{window}.json").read_text(encoding="utf-8"))


def model(model_id: str, alpha: float, days: list[int]) -> dict:
    """A model of the document's shape with the exceedance days given (the only field the monitors read)."""
    return {"model_id": model_id, "by_level": [{"alpha": alpha, "exceedance_days": days}]}


def flags(n: int, days: list[int]) -> np.ndarray:
    h = np.zeros(n, dtype=int)
    h[days] = 1
    return h


def dates(n: int) -> list[str]:
    return [str(np.datetime64("2008-01-01") + i) for i in range(n)]


def reading(row: dict, rule: str) -> dict:
    (r,) = [x for x in row["readings"] if x["rule"] == rule]
    return r


# a model that fails the 99 % VaR early: eight hits in the first 70 days of a 300-day window
PLANTED = [5, 9, 14, 20, 26, 33, 41, 50]
N = 300


def test_monitors_read_the_engine_first_crossing_on_the_planted_stream():
    blk = seq.block([model("m", 0.01, PLANTED)], N, dates(N))
    (row,) = blk["rows"]
    h = flags(N, PLANTED)
    rate, clus = var_hit_eprocess(h, 0.01), var_hit_clustering_eprocess(h, 0.01)
    assert reading(row, "e_rate")["first_day"] == detection_time(rate.log_e, 0.05) is not None
    assert reading(row, "e_cluster")["first_day"] == detection_time(clus.log_e, 0.05)
    assert reading(row, "e_battery")["first_day"] == detection_time(eprocess_battery({"rate": rate, "cluster": clus}).log_e, 0.05)


def test_the_comparators_read_the_engine_kupiec_and_basel_zone():
    blk = seq.block([model("m", 0.01, PLANTED)], N, dates(N))
    (row,) = blk["rows"]
    h = flags(N, PLANTED)
    # the cumulative Kupiec reading from day 50 (the engine's own p-value on the growing window), the first day it is below 5 percent
    first = next((t for t in range(seq.FIRST_LOOK, N + 1) if rv_market.kupiec_pof(h[:t], 0.01, "m").p_value < 0.05), None)
    assert first is not None and reading(row, "kupiec_cumulative")["first_day"] == first
    # the Basel traffic light of the trailing 250 days reads from day 250: the first non-green count
    k_min = next(k for k in range(251) if frtb.traffic_light_zone(k, 250, 0.99) != "green")
    assert k_min == 5 and reading(row, "traffic_light")["first_day"] == 250
    assert reading(row, "kupiec_trailing")["status"] == "evaluated"


def test_a_stream_that_never_fires_says_so_with_no_day():
    blk = seq.block([model("m", 0.01, [100])], N, dates(N))
    (row,) = blk["rows"]
    for rule in ("e_rate", "e_cluster", "e_battery", "kupiec_cumulative", "kupiec_trailing", "traffic_light"):
        r = reading(row, rule)
        assert r["status"] == "evaluated" and r["first_day"] is None and r["date"] is None and r["reason"] is None, rule


def test_a_window_shorter_than_the_rule_needs_marks_it_not_run_with_its_reason():
    n = 104                       # the equity-2020 length: under the 250 days of the trailing rules, over the 50 of the first look
    (row,) = seq.block([model("m", 0.01, [3, 4, 5, 6, 7, 8, 9, 10, 11, 12])], n, dates(n))["rows"]
    for rule in ("kupiec_trailing", "traffic_light", "independence_trailing"):
        r = reading(row, rule)
        assert r["status"] == "not-run" and r["first_day"] is None and r["reason"]["en"] and r["reason"]["es"], rule
    assert reading(row, "kupiec_cumulative")["status"] == "evaluated"
    (short,) = seq.block([model("m", 0.01, [1])], 30, dates(30))["rows"]
    assert reading(short, "kupiec_cumulative")["status"] == "not-run"


def test_the_traffic_light_is_a_99_percent_rule_only():
    (row,) = seq.block([model("m", 0.025, PLANTED)], N, dates(N))["rows"]
    r = reading(row, "traffic_light")
    assert r["status"] == "not-run" and "99" in r["reason"]["en"]


def test_a_flagged_day_carries_its_calendar_date():
    (row,) = seq.block([model("m", 0.01, PLANTED)], N, dates(N))["rows"]
    r = reading(row, "e_rate")
    assert r["date"] == dates(N)[r["first_day"] - 1]


def test_the_summary_counts_models_and_takes_the_median_first_day_of_those_flagged():
    models = [model("a", 0.01, PLANTED), model("b", 0.01, [5, 9, 14, 20, 26, 33, 41, 50, 60, 70]), model("c", 0.01, [100])]
    blk = seq.block(models, N, dates(N))
    cell = next(s for s in blk["summary"] if s["alpha"] == 0.01 and s["rule"] == "e_rate")
    days = sorted(reading(r, "e_rate")["first_day"] for r in blk["rows"] if reading(r, "e_rate")["first_day"] is not None)
    assert cell["n_models"] == 3 and cell["n_evaluated"] == 3 and cell["n_flagged"] == len(days) == 2
    assert cell["median_first_day"] == float(np.median(days)) and cell["first_day_min"] == days[0]
    none = next(s for s in seq.block([model("c", 0.01, [100])], N, dates(N))["summary"] if s["rule"] == "e_rate")
    assert none["n_flagged"] == 0 and none["median_first_day"] is None and none["first_day_min"] is None


def test_every_level_of_every_model_gets_a_row_and_every_rule_a_summary_cell():
    two = {"model_id": "m", "by_level": [{"alpha": 0.01, "exceedance_days": PLANTED}, {"alpha": 0.025, "exceedance_days": PLANTED}]}
    blk = seq.block([two], N, dates(N))
    assert [(r["model_id"], r["alpha"]) for r in blk["rows"]] == [("m", 0.01), ("m", 0.025)]
    assert {(s["alpha"], s["rule"]) for s in blk["summary"]} == {(a, r["id"]) for a in (0.01, 0.025) for r in blk["method"]["rules"]}


def test_the_method_names_its_engine_and_its_size():
    m = seq.block([model("m", 0.01, PLANTED)], N, dates(N))["method"]
    assert m["engine"] == "riskvalidation.validation.sequential" and m["alpha_level"] == 0.05 and m["threshold"] == 20.0
    assert m["first_look"] == 50 and m["window"] == 250
    assert [r["kind"] for r in m["rules"]].count("monitor") == 3 and [r["id"] for r in m["rules"]][:3] == ["e_rate", "e_cluster", "e_battery"]


# --- the committed documents ------------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("window", WINDOW_IDS)
def test_k1_every_model_and_level_carries_its_kupiec_and_conditional_coverage_p(window):
    """Cell K-1 (closed in 1.01.000): the p-values the benchmark copies exist for all 18 models, at both levels, in every window."""
    doc = committed(window)
    rows = {(t["test_id"], t["model_id"], t["segment"]): t for t in doc["tests"]}
    assert len(doc["outputs"]["models"]) == 18
    for m in doc["outputs"]["models"]:
        for a in LEVELS:
            for test in ("market.kupiec_pof", "market.christoffersen_conditional_coverage"):
                t = rows[(test, m["model_id"], f"alpha={a:g}")]
                assert "p_value" in t and (t["p_value"] is None or 0.0 <= t["p_value"] <= 1.0), (window, m["model_id"], a, test)
            kup = rows[("market.kupiec_pof", m["model_id"], f"alpha={a:g}")]
            assert kup["p_value"] is not None, (window, m["model_id"], a)


@pytest.mark.parametrize("window", WINDOW_IDS)
def test_the_committed_block_is_the_recomputation_from_the_documents_own_exceedance_days(window):
    doc = committed(window)
    o = doc["outputs"]
    assert o["sequential"] == seq.block(o["models"], o["window"]["n_forecast_days"], o["grid"]["dates"])


@pytest.mark.parametrize("window", WINDOW_IDS)
def test_the_committed_block_reads_no_model_twice_and_no_day_outside_the_window(window):
    o = committed(window)["outputs"]
    n = o["window"]["n_forecast_days"]
    keys = [(r["model_id"], r["alpha"]) for r in o["sequential"]["rows"]]
    assert len(keys) == len(set(keys)) == 18 * len(LEVELS)
    for r in o["sequential"]["rows"]:
        for x in r["readings"]:
            assert x["first_day"] is None or 1 <= x["first_day"] <= n
            assert math.isfinite(x["first_day"] or 0)
