"""E10, cell K-2 of the methods-compared benchmark: the adaptive conformal recalibration (the engine's wrapper, gamma 0.005, band 0.001 to 0.25) on the
seven other ladder models that answer a VaR and an ES at any tail level, beside the three of the plan's hypothesis (ten in all).

The hypothesis of the plan is about the three models it was written for and is judged on them alone: the seven extension rows are scored the same way
(the engine's tests and scores on the stored arrays) and enter no cell of the hypothesis. A forecast that is not finite at a deep working level holds
the previous day's, as a failed fit does, and is counted. These tests hold the machinery on synthetic series (no test bakes the real data, ADR-0074)
and read the committed documents."""
from __future__ import annotations

import dataclasses
import json
import math
from pathlib import Path

import numpy as np
import pytest

from pipeline.cases.c11 import conformal as cf, forecast as fc
from pipeline.cases.c11.constants import LEVELS, WINDOWS

ROOT = Path(__file__).resolve().parents[2]
COMMITTED = ROOT / "data" / "derived" / "C11"
WINDOW_IDS = tuple(w.window_id for w in WINDOWS)
EXTENDED = ("hs-500", "awhs", "dn-rolling", "ewma", "gjr-t", "egarch-t", "evt-mf")


@pytest.fixture(scope="module")
def hp(tiny):
    return dataclasses.replace(tiny, estimation_window_days=500, garch_refit_every_days=5)


def _y(n: int = 1400, seed: int = 11) -> np.ndarray:
    import sim

    return sim.shocks(n, seed, 0.01)


FIRST, N_DAYS = 1000, 40


def _idx() -> np.ndarray:
    return np.arange(FIRST, FIRST + N_DAYS)


def test_the_extension_is_the_seven_level_parametric_models_the_hypothesis_leaves_out():
    assert cf.EXTENDED == EXTENDED and cf.ALL == cf.WRAPPED + cf.EXTENDED and len(cf.ALL) == 10
    assert not set(cf.WRAPPED) & set(cf.EXTENDED)
    for m in cf.ALL:
        assert fc.SPEC_BY_ID[m].forecasts_es, m                      # the wrapper needs the ES, and FZ0 is undefined without it
    assert cf.WRAPPED == ("hs-250", "garch-t", "fhs")                # the plan's three, unchanged


def _doc(model_id: str, hp):
    y, idx = _y(), _idx()
    spec = fc.SPEC_BY_ID[model_id]
    ladder = fc.run_model(spec, y, idx, hp)
    run = cf.wrap_model(spec, y, idx, hp)
    loss = np.array([cf.r9(-v) for v in y[idx]])
    models = [{"model_id": model_id, "by_level": [
        {"alpha": a, "fz0_mean": 0.0, "exceedance_days": [int(i) for i in np.flatnonzero(loss > np.array([cf.r9(-v) for v in ladder.var[a]]))]}
        for a in LEVELS]}]
    return spec, loss, run, models


@pytest.mark.parametrize("model_id", ["dn-rolling", "ewma"])
def test_an_extension_row_is_scored_like_a_hypothesis_row_and_says_which_it_is(model_id, hp):
    spec, loss, run, models = _doc(model_id, hp)
    rows = cf.build_rows(spec, loss, run, models, hp, z2_draws=200)
    assert [r["role"] for r in rows] == ["extension"] * len(LEVELS)
    for r in rows:
        assert r["wrapped"]["n_exceedances"] == len(r["series"]["exceedance_days"]) and np.all(np.array(r["series"]["var"]) > 0)
    hyp = cf.build_rows(fc.SPEC_BY_ID["hs-250"], *(_doc("hs-250", hp)[1:3]), _doc("hs-250", hp)[3], hp, z2_draws=200)
    assert [r["role"] for r in hyp] == ["hypothesis"] * len(LEVELS)


def test_the_unwrapped_run_of_an_extension_model_is_the_ladders_own_forecast(hp):
    y, idx = _y(), _idx()
    spec = fc.SPEC_BY_ID["dn-rolling"]
    ladder, run = fc.run_model(spec, y, idx, hp), cf.wrap_model(spec, y, idx, hp)
    for a in LEVELS:
        assert np.array_equal(run.plain[a].var, ladder.var[a]) and np.array_equal(run.plain[a].es, ladder.es[a]) and run.plain[a].n_clipped == 0


def test_a_forecast_that_is_not_finite_holds_the_previous_days_and_is_counted(hp, monkeypatch):
    y = _y()
    spec = fc.SPEC_BY_ID["dn-rolling"]
    f = cf.ModelForecaster(spec, y, FIRST, hp)
    good = [f(FIRST + k, 0.01) for k in range(3)]
    real = fc._ordered
    calls = {"n": 0}

    def broken(ve, model_id, sd):
        calls["n"] += 1
        return (math.nan, math.nan) if calls["n"] == 1 else real(ve, model_id, sd)

    monkeypatch.setattr(fc, "_ordered", broken)
    held = f(FIRST + 3, 0.01)
    assert held == good[-1] and (FIRST + 3) in f.fallback_days
    assert all(math.isfinite(x) for x in f(FIRST + 4, 0.01)) and f.fallback_days == {FIRST + 3}


def test_a_window_whose_first_forecast_is_not_finite_fails_loudly_never_filled(hp, monkeypatch):
    f = cf.ModelForecaster(fc.SPEC_BY_ID["dn-rolling"], _y(), FIRST, hp)
    monkeypatch.setattr(fc, "_ordered", lambda ve, model_id, sd: (math.nan, math.nan))
    with pytest.raises(RuntimeError, match="no usable forecast on the first day"):
        f(FIRST, 0.01)


def test_the_block_names_the_extension_and_leaves_the_plans_three_in_wrapped_models(hp):
    spec, loss, run, models = _doc("dn-rolling", hp)
    b = cf.block(cf.build_rows(spec, loss, run, models, hp, z2_draws=100), None)
    assert b["method"]["wrapped_models"] == ["hs-250", "garch-t", "fhs"] and b["method"]["extended_models"] == list(EXTENDED)


def test_the_hypothesis_is_judged_on_the_three_models_whatever_rows_the_window_carries():
    def row(m, a, w, role, wrapped_p=0.5, un_p=0.01):
        sc = lambda p: {"kupiec_p": p, "conditional_coverage_p": p, "independence_p": 0.5}  # noqa: E731
        return {"model_id": m, "alpha": a, "role": role, "wrapped": sc(wrapped_p), "unwrapped": sc(un_p), "fz0_change": 0.01}

    rows = {w: [row(m, a, w, "hypothesis" if m in cf.WRAPPED else "extension") for m in cf.ALL for a in LEVELS] for w in cf.STRESS_WINDOWS}
    only = {w: [r for r in rs if r["model_id"] in cf.WRAPPED] for w, rs in rows.items()}
    assert cf.hypothesis(rows) == cf.hypothesis(only) and cf.hypothesis(rows)["n_cells"] == 6


# --- the committed documents ------------------------------------------------------------------------------------------------------------

def committed(window: str) -> dict:
    return json.loads((COMMITTED / f"{window}.json").read_text(encoding="utf-8"))["outputs"]


@pytest.mark.parametrize("window", WINDOW_IDS)
def test_every_committed_window_wraps_the_ten_models_at_both_levels(window):
    c = committed(window)["conformal"]
    assert [(r["model_id"], r["alpha"]) for r in c["rows"]] == [(m, a) for m in cf.ALL for a in LEVELS]
    assert [r["role"] for r in c["rows"]] == ["hypothesis"] * 6 + ["extension"] * 14
    assert c["method"]["wrapped_models"] == list(cf.WRAPPED) and c["method"]["extended_models"] == list(EXTENDED)


@pytest.mark.parametrize("window", WINDOW_IDS)
def test_the_unwrapped_run_of_every_wrapped_model_is_the_ladders_own_model(window):
    """The bake asserts it; the committed rows say the same: the model's own exceedance days are the wrapper's gamma-zero hits."""
    o = committed(window)
    ladder = {m["model_id"]: {lv["alpha"]: lv for lv in m["by_level"]} for m in o["models"]}
    for r in o["conformal"]["rows"]:
        lv = ladder[r["model_id"]][r["alpha"]]
        assert r["unwrapped"]["n_exceedances"] == lv["n_exceedances"], (window, r["model_id"], r["alpha"])
        assert r["unwrapped"]["fz0_mean"] == pytest.approx(lv["fz0_mean"], abs=1e-8)


@pytest.mark.parametrize("window", WINDOW_IDS)
def test_the_wrapped_hits_are_the_exceedances_of_the_stored_arrays_and_the_hypothesis_is_on_the_three(window):
    c = committed(window)["conformal"]
    for r in c["rows"]:
        s = r["series"]
        assert r["wrapped"]["n_exceedances"] == len(s["exceedance_days"])
        assert len(s["var"]) == len(s["es"]) == len(s["working_level"]) == r["n_days"]
    assert {x["model_id"] for x in c["hypothesis"]["cells"]} == set(cf.WRAPPED) and c["hypothesis"]["n_cells"] == 6
