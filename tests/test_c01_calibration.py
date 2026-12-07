"""K-5 on C01: the calibration slope of each rung's held-out PD (Cox's logistic recalibration of the outcome on the logit of
the PD). The estimator against statsmodels on planted outcomes with a known slope, the cases it refuses with a reason,
and the committed documents (every rung of every variant carries the block, and a rung that cannot be recalibrated says
why)."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
import statsmodels.api as sm

from pipeline.cases import c01_calibration as cal

ROOT = Path(__file__).resolve().parents[1]
C01 = ROOT / "data" / "derived" / "C01"
KEYS = {"slope", "slope_se", "intercept", "intercept_se", "n", "reason"}


def _planted(slope: float, intercept: float, n: int = 40_000, seed: int = 3) -> tuple[np.ndarray, np.ndarray]:
    """PDs spread over the grades and outcomes drawn from expit(intercept + slope logit(PD))."""
    rng = np.random.default_rng(seed)
    pd = np.clip(rng.beta(1.2, 6.0, n), 1e-4, 1 - 1e-4)
    z = np.log(pd) - np.log1p(-pd)
    y = (rng.random(n) < 1.0 / (1.0 + np.exp(-(intercept + slope * z)))).astype(float)
    return pd, y


def test_the_slope_is_the_logistic_fit_of_the_outcome_on_the_logit():
    pd, y = _planted(0.6, -0.2)
    out = cal.calibration_slope(pd, y)
    z = np.log(pd) - np.log1p(-pd)
    ref = sm.Logit(y, sm.add_constant(z)).fit(disp=0)
    assert set(out) == KEYS and out["reason"] is None and out["n"] == pd.size
    assert out["slope"] == pytest.approx(float(ref.params[1]), rel=1e-9)
    assert out["intercept"] == pytest.approx(float(ref.params[0]), rel=1e-9)
    assert out["slope_se"] == pytest.approx(float(ref.bse[1]), rel=1e-9)
    assert out["intercept_se"] == pytest.approx(float(ref.bse[0]), rel=1e-9)


def test_the_planted_slope_is_recovered_within_its_standard_error():
    for slope, intercept in ((0.6, -0.2), (1.0, 0.0), (1.4, 0.3)):
        out = cal.calibration_slope(*_planted(slope, intercept))
        assert abs(out["slope"] - slope) < 3.5 * out["slope_se"]
        assert abs(out["intercept"] - intercept) < 3.5 * out["intercept_se"]


def test_a_calibrated_pd_has_slope_one_and_intercept_zero():
    out = cal.calibration_slope(*_planted(1.0, 0.0, n=80_000, seed=9))
    assert abs(out["slope"] - 1.0) < 3.5 * out["slope_se"] and abs(out["intercept"]) < 3.5 * out["intercept_se"]


def test_the_slope_moves_with_the_spread_of_the_pd_not_with_its_rank():
    pd, y = _planted(1.0, 0.0)
    flat = cal.calibration_slope(0.5 * pd + 0.25 * pd.mean(), y)       # squeezed toward the mean: a slope above 1
    wide = cal.calibration_slope(pd, y)
    assert flat["slope"] > wide["slope"]


def test_a_constant_pd_has_no_slope_and_says_why():
    out = cal.calibration_slope(np.full(500, 0.2), (np.arange(500) % 5 == 0).astype(float))
    assert out["slope"] is None and out["intercept"] is None and out["n"] == 500
    assert "same PD" in out["reason"]["en"] and out["reason"]["es"]


def test_an_outcome_of_one_class_has_no_slope_and_says_why():
    out = cal.calibration_slope(np.linspace(0.01, 0.9, 50), np.zeros(50))
    assert out["slope"] is None and "one class" in out["reason"]["en"]


def test_a_perfectly_separated_outcome_has_no_slope_and_says_why():
    pd = np.linspace(0.02, 0.95, 200)
    out = cal.calibration_slope(pd, (pd > 0.5).astype(float))
    assert out["slope"] is None and out["reason"]["en"].startswith("the recalibration did not")


def test_what_is_not_a_pd_or_an_outcome_is_refused():
    ok = np.array([0.1, 0.2, 0.3, 0.4])
    with pytest.raises(ValueError, match="open interval"):
        cal.calibration_slope(np.array([0.0, 0.2, 0.3, 0.4]), np.array([0.0, 1.0, 0.0, 1.0]))
    with pytest.raises(ValueError, match="open interval"):
        cal.calibration_slope(np.array([0.1, 1.0, 0.3, 0.4]), np.array([0.0, 1.0, 0.0, 1.0]))
    with pytest.raises(ValueError, match="open interval"):
        cal.calibration_slope(np.array([0.1, math.nan, 0.3, 0.4]), np.array([0.0, 1.0, 0.0, 1.0]))
    with pytest.raises(ValueError, match="0 or 1"):
        cal.calibration_slope(ok, np.array([0.0, 2.0, 0.0, 1.0]))
    with pytest.raises(ValueError, match="same non-zero length"):
        cal.calibration_slope(ok, np.array([0.0, 1.0]))


def test_the_result_is_plain_json():
    out = cal.calibration_slope(*_planted(0.8, 0.0, n=2000))
    assert json.loads(json.dumps(out)) == out


# ---------------------------------------------------------------------------------------------------------------------
# the committed documents


def _variants() -> list[Path]:
    return sorted(p for p in C01.glob("*.json") if not p.name.startswith("models-"))


def test_every_rung_of_every_committed_variant_carries_the_block():
    paths = _variants()
    assert len(paths) == 7
    for path in paths:
        doc = json.loads(path.read_text(encoding="utf-8"))
        for rid, rung in doc["outputs"]["rungs"].items():
            block = rung["calibration_slope"]
            assert set(block) == KEYS, (path.name, rid)
            if block["slope"] is None:
                assert block["reason"]["en"] and block["reason"]["es"] and block["intercept"] is None
            else:
                assert block["reason"] is None and block["slope_se"] > 0 and math.isfinite(block["slope"])


def test_the_constant_rung_has_no_slope_in_the_committed_holdout():
    doc = json.loads((C01 / "holdout.json").read_text(encoding="utf-8"))
    block = doc["outputs"]["rungs"]["P0-constant"]["calibration_slope"]
    assert block["slope"] is None and "same PD" in block["reason"]["en"]


def test_the_scorecard_slope_in_the_committed_holdout_is_near_one():
    # a logistic scorecard fitted by maximum likelihood is calibrated in spread on the data it was fitted on; on a held-out
    # sample its slope stays within a few standard errors of one
    doc = json.loads((C01 / "holdout.json").read_text(encoding="utf-8"))
    block = doc["outputs"]["rungs"]["P1-scorecard"]["calibration_slope"]
    assert abs(block["slope"] - 1.0) < 5 * block["slope_se"]
