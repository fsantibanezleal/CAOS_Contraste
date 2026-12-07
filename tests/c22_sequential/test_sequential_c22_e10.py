"""E10, cell K-3 on C22: the VaR-hit experiment of the other-families variant gains the published e-backtest (Wang, Wang and Ziegel 2022), the
one-alternative monitor, the Sidak-corrected Kupiec test and the Kupiec test with a critical value calibrated by simulation to a size of 5 percent
over the horizon. The monitors are the engine's (``riskvalidation.validation.sequential``); the comparators are the ones the other rules of the block
already use. The rules written only in the manuscript's code (the beta-mixture e-process and the CUSUM) are not in the pinned engine and are not run here.

The pure functions run on planted streams against the engine's own functions; a small experiment runs end to end; the committed document is read as
committed (no test bakes the case, ADR-0074)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from riskvalidation.validation.sequential import detection_time, e_backtest_var, var_hit_eprocess
from scipy import stats

from pipeline.cases import c22_sequential as sq

ROOT = Path(__file__).resolve().parents[2]
DERIVED = ROOT / "data" / "derived"
NEW_RULES = ("e_wwz", "e_sprt3", "kupiec_sidak", "kupiec_calibrated")

# a hit stream that fails the 99 percent VaR early: nine hits in the first 80 days of a 400-day horizon
PLANTED = [4, 9, 15, 22, 30, 39, 49, 60, 72]


def hits(n: int = 400, days: list[int] = PLANTED) -> np.ndarray:
    h = np.zeros((1, n), dtype=int)
    h[0, days] = 1
    return h


def test_the_published_e_backtest_path_is_the_engine_e_process_of_the_hit_stream():
    h = hits()
    path = sq.e_backtest_paths(h, 0.01)
    ref = e_backtest_var(2.0 * h[0], np.ones(h.shape[1]), 0.01)
    assert path.shape == h.shape and np.allclose(path[0], ref.log_e)
    assert detection_time(path[0], sq.LEVEL) == detection_time(ref.log_e, 0.05) is not None


def test_the_one_alternative_monitor_is_the_engine_rate_process_at_three_times_alpha():
    h = hits()
    path = sq.one_alternative_paths(h, 0.01)
    assert np.allclose(path[0], var_hit_eprocess(h[0], 0.01, multipliers=[3.0]).log_e)


def test_the_sidak_level_is_the_per_look_level_of_the_looks_of_the_horizon():
    looks = 1000 - sq.FIRST_LOOK + 1
    assert sq.sidak_level(looks) == pytest.approx(1.0 - 0.95 ** (1.0 / looks))
    assert sq.sidak_level(1) == pytest.approx(0.05)


def test_the_calibrated_critical_value_is_the_upper_quantile_of_the_largest_statistic_of_the_null_streams():
    peaks = np.arange(1.0, 101.0)
    assert sq.critical_value(peaks, 0.05) == 96.0        # 'higher' quantile at 95 percent of 1..100
    # a rule that rejects strictly above it has a size of at most 5 percent on the streams it was calibrated on
    assert (peaks > sq.critical_value(peaks, 0.05)).mean() <= 0.05


def test_the_calibrated_kupiec_rule_holds_its_size_on_its_own_null():
    null = sq.null_peaks(seed=7, reps=300, horizon=400)
    cv = sq.critical_value(null["peaks"], sq.LEVEL)
    assert (null["peaks"] > cv).mean() <= sq.LEVEL
    # and it fires on the planted stream only when the largest statistic of the stream is above the value
    h = hits()
    fired = sq.first_true(sq.kupiec_statistic_paths(h, 0.01) > cv, sq.FIRST_LOOK - 1)[0]
    assert math.isinf(fired) == (sq.kupiec_statistic_paths(h, 0.01).max() <= cv)


def test_a_small_experiment_gives_every_scenario_the_new_rules_and_a_calibration():
    out = sq.run_hits(5, reps=24, horizon=300, calibration_reps=200)
    cal = out["calibration"]
    assert cal["n_null"] == 200 and cal["size"] == 0.05 and cal["first_look"] == sq.FIRST_LOOK and cal["looks"] == 300 - sq.FIRST_LOOK + 1
    assert cal["critical_values"]["kupiec_cumulative"] > 0 and cal["seed"] == 5
    for s in out["scenarios"]:
        for rule in NEW_RULES:
            d = s[rule]
            assert set(d) == {"ever", "by", "median_day", "median_day_among_detected"}, (s["id"], rule)
            assert 0.0 <= d["ever"] <= 1.0 and d["by"] <= d["ever"]


def test_the_engine_rules_of_the_experiment_do_not_depend_on_the_calibration_size():
    a = sq.run_hits(5, reps=24, horizon=300, calibration_reps=100)
    b = sq.run_hits(5, reps=24, horizon=300, calibration_reps=300)
    for sa, sb in zip(a["scenarios"], b["scenarios"], strict=True):
        for rule in ("e_rate", "e_cluster", "e_battery", "kupiec_trailing", "kupiec_cumulative", "traffic_light", "e_wwz", "e_sprt3", "kupiec_sidak"):
            assert sa[rule] == sb[rule], (sa["id"], rule)


def test_a_sidak_corrected_kupiec_never_fires_more_often_than_the_uncorrected_one():
    out = sq.run_hits(5, reps=60, horizon=300, calibration_reps=100)
    for s in out["scenarios"]:
        assert s["kupiec_sidak"]["ever"] <= s["kupiec_cumulative"]["ever"] + 1e-12, s["id"]


# --- the committed document -------------------------------------------------------------------------------------------------------------

def _hits() -> dict:
    doc = json.loads((DERIVED / "C22" / "other-families.json").read_text(encoding="utf-8"))
    return doc["outputs"]["sequential"]["hits"]


def test_the_committed_experiment_carries_the_new_rules_in_every_scenario():
    h = _hits()
    for s in h["scenarios"]:
        for rule in NEW_RULES:
            assert 0.0 <= s[rule]["ever"] <= 1.0, (s["id"], rule)


def test_the_committed_calibration_holds_the_size_of_the_calibrated_rule_and_the_sidak_rule():
    h = _hits()
    cal = h["calibration"]
    null = next(s for s in h["scenarios"] if s["id"] == "null")
    n = h["reps"]
    slack = 3 * math.sqrt(0.05 * 0.95 / n)
    assert cal["n_null"] >= 10000 and cal["size"] == 0.05 and cal["horizon"] == h["horizon"]
    assert null["kupiec_calibrated"]["ever"] <= 0.05 + slack            # calibrated to 5 percent over the horizon
    assert null["kupiec_sidak"]["ever"] <= 0.05 + slack                 # the Sidak level is a conservative family-wise bound
    assert null["e_wwz"]["ever"] <= 0.05 + slack and null["e_sprt3"]["ever"] <= 0.05 + slack     # e-processes keep their size at any stopping time
    # the published e-backtest and the one-alternative monitor see a hit rate three times too high
    x3 = next(s for s in h["scenarios"] if s["id"] == "rate-x3")
    assert x3["e_wwz"]["ever"] > 0.5 and x3["e_sprt3"]["ever"] > 0.5


def test_the_committed_critical_value_is_the_one_the_null_streams_give():
    h = _hits()
    cv = h["calibration"]["critical_values"]["kupiec_cumulative"]
    chi = stats.chi2.sf(cv, 1)
    assert 0.05 / h["calibration"]["looks"] < chi < 0.01       # far in the tail of one look's chi-square, and above the Sidak level over the looks (the statistic is strongly dependent across looks)
