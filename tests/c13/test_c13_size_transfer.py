"""E10, cell K-6 of the methods-compared benchmark: the false-alarm rate of the scale-and-level complement on desks that differ from the desk it was
calibrated on (volatility persistence, volatility dispersion, pricing noise). The statistics, thresholds and flags are the engine's
(``riskvalidation.market.pla_complement``); the product runs the exact-model variant under a case seed of its own with one generator parameter
replaced, flags it with the thresholds calibrated on the committed null, and states the rates beside the regulatory zone."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pytest
from pipeline.cases.c13 import complement, generator, params, size_transfer
from riskvalidation.market import frtb

ROOT = Path(__file__).resolve().parents[2]
COMMITTED = ROOT / "data" / "derived" / "C13"
N = 50      # the replications per variant of the small bake (conftest SCALE)


def block(built) -> dict:
    return built["models"]["fit"]["size_transfer"]


# --- the generator -----------------------------------------------------------------------------------------------------------------------

def test_the_default_desk_is_unchanged_whether_the_parameters_are_left_out_or_stated():
    for did in ("none", "stale-volatility"):
        a = generator.replicate(did, 3, 13)
        b = generator.replicate(did, 3, 13, **({"vol_persistence": params.VOL_PHI, "vol_sd": params.VOL_SD, "residual_share": params.RESIDUAL_SHARE}
                                                if did == "none" else {}))
        assert np.array_equal(a.hpl, b.hpl) and np.array_equal(a.rtpl, b.rtpl)
        assert all(np.array_equal(a.var[x], b.var[x]) for x in params.ALPHAS)


def test_a_pricing_noise_override_changes_the_hypothetical_pnl_only():
    base = generator.replicate("none", 5, 23)
    noisy = generator.replicate("none", 5, 23, residual_share=0.30)
    assert np.array_equal(base.rtpl, noisy.rtpl) and np.array_equal(base.var[0.01], noisy.var[0.01])
    delta = noisy.hpl - base.hpl                      # (0.30 - 0.10) of the factor sd times the same standard normal draws
    ratio = delta / (0.20 * np.sqrt(generator.factor_variance()))
    assert math.isclose(float(np.std(ratio, ddof=1)), 1.0, abs_tol=0.15)                                       # the same standard normal draws


@pytest.mark.parametrize("override", [{"vol_sd": 0.50}, {"vol_sd": 0.20}, {"vol_persistence": 0.995}, {"vol_persistence": 0.90}])
def test_a_volatility_override_changes_the_volatility_path_of_both_series_and_the_var(override):
    base = generator.replicate("none", 5, 23)
    other = generator.replicate("none", 5, 23, **override)
    assert not np.array_equal(base.rtpl, other.rtpl) and not np.array_equal(base.hpl, other.hpl) and not np.array_equal(base.var[0.01], other.var[0.01])


def test_an_override_is_refused_on_a_variant_that_plants_a_deficiency_and_a_value_outside_the_model():
    with pytest.raises(ValueError, match="none"):
        generator.replicate("missing-basis", 0, 23, residual_share=0.3)
    with pytest.raises(ValueError):
        generator.replicate("none", 0, 23, vol_persistence=1.0)
    with pytest.raises(ValueError):
        generator.replicate("none", 0, 23, vol_sd=-0.1)
    with pytest.raises(ValueError):
        generator.replicate("none", 0, 23, residual_share=-0.1)


# --- the block ---------------------------------------------------------------------------------------------------------------------------

def test_the_plan_of_desks_is_fixed_before_the_run():
    assert size_transfer.CASE_SEED == 23 and not {23} & set(complement.NULL_CASE_SEEDS) and size_transfer.CASE_SEED != params.CASE_SEED
    assert [(d.id, d.parameter, d.value) for d in size_transfer.DESKS] == [
        ("persistence-0.90", "vol_persistence", 0.90), ("persistence-0.995", "vol_persistence", 0.995),
        ("dispersion-0.20", "vol_sd", 0.20), ("dispersion-0.50", "vol_sd", 0.50),
        ("pricing-noise-0.05", "residual_share", 0.05), ("pricing-noise-0.30", "residual_share", 0.30)]


def test_the_block_sits_in_the_models_document_and_in_no_variant(built):
    assert block(built)["desks"]
    for did in params.IDS:
        assert "size_transfer" not in built["variants"][did]["outputs"]


def test_every_desk_is_flagged_with_the_engine_zone_and_the_calibrated_thresholds(built):
    b = block(built)
    assert b["case_seed"] == 23 and b["n_replications"] == N and b["size"] == complement.SIZE and b["window_days"] == complement.WINDOW
    assert [d["id"] for d in b["desks"]] == [d.id for d in size_transfer.DESKS]
    cal = complement.calibrate(N)                       # the block states the thresholds it flagged with: the calibration of the bake
    assert b["thresholds_family"] == {"wald": cal.family.wald, "spearman_abs": cal.family.spearman_abs, "spearman_roll": cal.family.spearman_roll}
    d = size_transfer.DESKS[5]
    sts, zones = [], []
    for i in range(N):
        rep = generator.replicate("none", i, 23, **{d.parameter: d.value})
        sts.append(complement.pc.pla_complement_statistics(rep.hpl, rep.rtpl, complement.WINDOW))
        zones.append(frtb.pla_zone(frtb.pla_spearman(rep.hpl, rep.rtpl), frtb.pla_ks(rep.hpl, rep.rtpl)))
    expected = complement._flag_block(sts, zones, cal)
    assert b["desks"][5]["flags"] == expected


def test_each_rate_is_its_count_over_the_replications_with_a_wilson_interval(built):
    for d in block(built)["desks"]:
        for group in ("per_statistic", "family"):
            for r in d["flags"][group].values():
                assert r["n"] == N and 0 <= r["k"] <= N and r["rate"] == r["k"] / N and r["ci_low"] <= r["rate"] <= r["ci_high"]
        for key in ("pla_amber_or_red", "family_with_pla"):
            assert d["flags"][key]["n"] == N


def test_the_union_with_the_regulatory_zone_never_flags_fewer_desks_than_either(built):
    for d in block(built)["desks"]:
        assert d["flags"]["family_with_pla"]["k"] >= max(d["flags"]["family"]["any"]["k"], d["flags"]["pla_amber_or_red"]["k"])


def test_the_reading_names_the_largest_false_alarm_rate_and_its_desk(built):
    b = block(built)
    worst = max(b["desks"], key=lambda d: d["flags"]["family"]["any"]["rate"])
    assert b["largest"]["desk_id"] == worst["id"] and b["largest"]["rate"] == worst["flags"]["family"]["any"]["rate"]
    assert set(b["reading"]) == {"en", "es"} and all(b["reading"][k] for k in ("en", "es"))


# --- the committed documents -------------------------------------------------------------------------------------------------------------

def committed(name: str) -> dict:
    return json.loads((COMMITTED / f"{name}.json").read_text(encoding="utf-8"))


def test_the_committed_models_document_carries_six_desks_of_a_thousand_replications():
    b = committed("models-generator")["fit"]["size_transfer"]
    cal = committed("none")["outputs"]["pla_complement"]["calibration"]
    assert [d["id"] for d in b["desks"]] == [d.id for d in size_transfer.DESKS] and b["n_replications"] == 1000
    assert b["thresholds_family"] == cal["thresholds_family"]       # the thresholds the committed null calibrated
    for d in b["desks"]:
        assert d["flags"]["family"]["any"]["n"] == 1000 and 0.0 <= d["flags"]["family"]["any"]["rate"] <= 1.0


@pytest.mark.parametrize("name", list(params.IDS))
def test_no_committed_variant_carries_the_block(name):
    assert "size_transfer" not in committed(name)["outputs"]
