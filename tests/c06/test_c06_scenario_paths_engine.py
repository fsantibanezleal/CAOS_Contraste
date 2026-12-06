"""BL-079: C06's scenario paths run on the engine's ``riskvalidation.stress.paths`` (transpose_path, revert_to_baseline,
check_vintage), and the paths equal the product's earlier own loop. Three witnesses: a direct composition of the engine functions, the
earlier loop kept here as a reference, and the call itself (a spy). The real Federal Reserve tables are read from the data root and the
test skips without them; a synthetic table always runs."""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from riskvalidation.stress import paths as engine

from pipeline.cases.c06 import _case, macro as mc
from pipeline.io import sba as readers

TOL = 1e-12
HORIZONS = (5, 12, 13, 14, 25, 40, 60)  # shorter than the published path, equal to it, longer, and past path plus reversion
DATA_ROOT = Path(os.environ.get("CONTRASTE_DATA", "E:/_Datos/contraste"))
FED_DIR = DATA_ROOT / "raw" / readers.FED_FOLDER


def _legacy(fed, history: mc.History, n_quarters: int) -> dict[str, np.ndarray]:
    """The product's own loop before BL-079, kept as an independent reference."""
    jump = fed.history[fed.history["date"] == pd.Timestamp(mc.FED_JUMPOFF)][list(mc.MACRO_VARS)].to_numpy(dtype=float)[0]
    base = fed.scenarios["baseline"][list(mc.MACRO_VARS)].to_numpy(dtype=float) - jump
    sev = fed.scenarios["severely-adverse"][list(mc.MACRO_VARS)].to_numpy(dtype=float) - jump
    shapes = {"baseline": base, "adverse": 0.5 * (base + sev), "severely-adverse": sev}
    last = history.at(history.last)
    base_tail = last + shapes["baseline"][-1]
    out = {}
    for name in mc.SCENARIOS:
        shape = shapes[name]
        path = np.empty((n_quarters, 3))
        k13 = last + shape[-1]
        for k in range(1, n_quarters + 1):
            if k <= shape.shape[0]:
                path[k - 1] = last + shape[k - 1]
            else:
                w = min(1.0, (k - shape.shape[0]) / 12)
                path[k - 1] = k13 + w * (base_tail - k13)
        path[:, 0] = np.maximum(path[:, 0], 1.0)
        path[:, 2] = np.maximum(path[:, 2], 0.0)
        out[name] = path
    return out


def _engine_composition(fed, history: mc.History, n: int) -> dict[str, np.ndarray]:
    """A direct composition of the engine's functions, written here and not through any helper of macro.py."""
    cols = list(mc.MACRO_VARS)
    jump = fed.history[fed.history["date"] == pd.Timestamp(mc.FED_JUMPOFF)][cols].to_numpy(dtype=float)[0]
    base = fed.scenarios["baseline"][cols].to_numpy(dtype=float)
    sev = fed.scenarios["severely-adverse"][cols].to_numpy(dtype=float)
    zero = np.zeros(3)
    # the midpoint scenario is the midpoint of the two SHAPES (the changes from the jump-off), transposed as a path whose jump-off is zero
    sources = {"baseline": (base, jump), "adverse": (0.5 * ((base - jump) + (sev - jump)), zero), "severely-adverse": (sev, jump)}
    last = history.at(history.last)
    h = base.shape[0]
    tail = [engine.transpose_path(base[:, j], jump[j], last[j], h)[-1] for j in range(3)]
    out = {}
    for name, (lv, off) in sources.items():
        cols_out = []
        for j in range(3):
            if n <= h:
                col = engine.transpose_path(lv[:, j], off[j], last[j], n)
            else:
                col = engine.revert_to_baseline(engine.transpose_path(lv[:, j], off[j], last[j], h), tail[j], n, 12)
            cols_out.append(col)
        p = np.column_stack(cols_out)
        p[:, 0] = np.maximum(p[:, 0], 1.0)
        p[:, 2] = np.maximum(p[:, 2], 0.0)
        out[name] = p
    return out


def _synthetic():
    """A small Federal Reserve table: 8 history quarters ending at the jump-off and two 13-quarter scenarios, values with
    fractions so that rounding would show."""
    dates = pd.date_range("2024-03-31", periods=8, freq="QE")
    assert dates[-1] == pd.Timestamp(mc.FED_JUMPOFF)
    rng = np.random.default_rng(7)

    def frame(d, base_level, drift):
        n = len(d)
        k = np.arange(n)
        return pd.DataFrame({"scenario": "x", "date": d, "unemployment_rate": base_level[0] + drift[0] * k + rng.normal(0, .07, n),
                             "real_gdp_growth": base_level[1] + drift[1] * k + rng.normal(0, .3, n),
                             "prime_rate": base_level[2] + drift[2] * k + rng.normal(0, .05, n)})

    hist = frame(dates, (4.1, 2.2, 7.5), (0.03, -0.1, -0.05))
    scen_dates = pd.date_range("2026-03-31", periods=13, freq="QE")
    base = frame(scen_dates, (4.4, 1.9, 6.9), (0.01, 0.02, -0.04))
    sev = frame(scen_dates, (5.0, -2.5, 4.0), (0.35, 0.4, -0.2))
    return readers.FedTables(history=hist, scenarios={"baseline": base, "severely-adverse": sev}, files=())


def _fed_real():
    missing = [f for f in readers.FED_FILES if not (FED_DIR / f).exists()]
    if missing:
        pytest.skip(f"{missing[0]} is not in {FED_DIR}: the real Federal Reserve tables are not in the data root")
    return readers.read_fed(DATA_ROOT)


def _compare(fed, dates):
    worst = 0.0
    for ds in dates:
        hist = mc.history_known(fed, np.datetime64(ds))
        for n in HORIZONS:
            got = mc.scenario_paths(fed, hist, n)
            for ref in (_engine_composition(fed, hist, n), _legacy(fed, hist, n)):
                assert set(got) == set(ref)
                for name in got:
                    assert got[name].shape == (n, 3)
                    d = float(np.max(np.abs(got[name] - ref[name])))
                    worst = max(worst, d)
                    assert d == 0.0, (ds, name, n, d)  # bit for bit: the same arithmetic in the same order
    return worst


def test_paths_equal_engine_composition_and_earlier_loop_on_real_tables() -> None:
    fed = _fed_real()
    assert _compare(fed, _case.REPORTING_DATES) == 0.0


def test_paths_equal_engine_composition_and_earlier_loop_on_a_synthetic_table() -> None:
    fed = _synthetic()
    assert _compare(fed, ("2024-12-31", "2025-06-30", "2025-12-31")) == 0.0


def test_tail_past_published_path_and_reversion_equals_the_baseline() -> None:
    fed = _synthetic()
    hist = mc.history_known(fed, np.datetime64("2025-06-30"))
    n = 13 + mc.REVERSION_QUARTERS + 6
    p = mc.scenario_paths(fed, hist, n)
    for name in mc.SCENARIOS:
        tail = p[name][13 + mc.REVERSION_QUARTERS:]
        assert np.allclose(tail, p["baseline"][12], atol=TOL), name  # every scenario ends on the baseline's last published value


def test_the_product_value_of_the_reversion_is_explicit_and_equals_the_engine_constant() -> None:
    assert mc.REVERSION_QUARTERS == 12
    assert mc.REVERSION_QUARTERS == engine.REVERSION_QUARTERS


def test_scenario_paths_calls_the_engines_functions_with_the_products_reversion(monkeypatch) -> None:
    calls = {"transpose": 0, "revert": []}
    real_t, real_r = engine.transpose_path, engine.revert_to_baseline

    def t(*a, **k):
        calls["transpose"] += 1
        return real_t(*a, **k)

    def r(path, tail, n, reversion_quarters):
        calls["revert"].append(reversion_quarters)
        return real_r(path, tail, n, reversion_quarters)

    monkeypatch.setattr(mc, "transpose_path", t, raising=False)
    monkeypatch.setattr(mc, "revert_to_baseline", r, raising=False)
    monkeypatch.setattr(mc, "REVERSION_QUARTERS", 7)  # a changed product value must reach the engine call: it is not the engine default
    fed = _synthetic()
    mc.scenario_paths(fed, mc.history_known(fed, np.datetime64("2025-06-30")), 30)
    assert calls["transpose"] >= 3 * 3 and calls["revert"] and set(calls["revert"]) == {7}
