"""Adversarial rows of CT-1834 to CT-1841: each plants the defect the requirement forbids and the check that owns it must find it.

The extension rows (Clayton and vine) are checked on the committed aggregation document, the BVAR on its committed models record, and the producer's
own functions on the small synthetic marginals of the positive tests.
"""
from __future__ import annotations

import copy
import json

import numpy as np
import pytest
from c18_support import C18, ROOT, requires_raw, semantics
from jsonschema import Draft202012Validator
from riskvalidation.aggregation import copulas as rv_cop
from riskvalidation.aggregation import vines as rv_vines
from test_c18_aggregation_extension import CORR, N, SEED, joint_clayton_losses, marginals, total_ec

from pipeline.cases.c18 import aggregation as agg
from pipeline.cases.c18 import params as P
from pipeline.cases.c18 import stress_rungs as sr
from pipeline.core.schemas import validate_document

SCHEMA = json.loads((ROOT / "tests" / "c18" / "stress_rungs.schema.json").read_text(encoding="utf-8"))
AGG = "t-copula-baseline"


def committed(name: str) -> dict:
    return json.loads((C18 / f"{name}.json").read_text(encoding="utf-8"))


def refused(doc: dict, name: str) -> bool:
    try:
        validate_document(f"data/derived/C18/{name}.json", doc)
    except Exception:
        return True
    return False


# ------------------------------------------------------------------------------------------------ CT-1834: the matched tau and theta


@requires_raw
def test_adversarial_a_theta_that_is_not_the_matched_tau_and_a_lower_tail_clayton_are_found() -> None:
    doc = committed(AGG)
    assert semantics().violations(doc) == []
    bad = copy.deepcopy(doc)
    bad["outputs"]["aggregation"]["band_extension"]["clayton"]["copula"]["theta"] *= 1.2
    assert any("theta" in m and "2 tau / (1 - tau)" in m for m in semantics().violations(bad))
    bad = copy.deepcopy(doc)
    bad["outputs"]["aggregation"]["band_extension"]["clayton"]["copula"]["kendall_tau"] = 0.5
    assert any("matched tau" in m for m in semantics().violations(bad))
    lower = copy.deepcopy(doc)
    lower["outputs"]["aggregation"]["band_extension"]["clayton"]["copula"]["survival"] = False
    assert refused(lower, AGG)


# ------------------------------------------------------------------------------------------------ CT-1835: information, never capital


@requires_raw
def test_adversarial_an_extension_row_presented_as_capital_or_summed_into_the_headline_is_found() -> None:
    doc = committed(AGG)
    bad = copy.deepcopy(doc)
    bad["outputs"]["aggregation"]["band_extension"]["clayton"]["status"] = "headline-capital"
    assert refused(bad, AGG)
    summed = copy.deepcopy(doc)
    a = summed["outputs"]["aggregation"]
    a["headline"]["capital_clp_m"] += a["band_extension"]["clayton"]["capital_clp_m"]
    assert any("headline capital" in m for m in semantics().violations(summed))
    in_band = copy.deepcopy(doc)
    row = copy.deepcopy(in_band["outputs"]["aggregation"]["band"][3])
    row["method"] = "clayton-copula"
    in_band["outputs"]["aggregation"]["band"].append(row)
    assert refused(in_band, AGG)
    moved = copy.deepcopy(doc)
    moved["outputs"]["aggregation"]["band_extension"]["clayton"]["diversification_factor"] *= 0.8
    assert any("diversification_factor" in m for m in semantics().violations(moved))
    above = copy.deepcopy(doc)
    worst = above["outputs"]["aggregation"]["band"][-1]["capital_clp_m"]
    above["outputs"]["aggregation"]["band_extension"]["clayton"]["capital_clp_m"] = worst * 1.5
    assert any("above the worst case" in m for m in semantics().violations(above))


# ------------------------------------------------------------------------------------------------ CT-1836 and CT-1837: the vine row


@requires_raw
def test_adversarial_a_vine_row_written_as_computed_without_its_structure_or_a_not_computed_row_with_a_number_is_refused() -> None:
    doc = committed(AGG)
    vine = doc["outputs"]["aggregation"]["band_extension"]["vine"]
    assert vine["computed"] == "not-computed" and vine["reason"]["en"] and vine["capital_clp_m"] is None
    fake = copy.deepcopy(doc)
    fv = fake["outputs"]["aggregation"]["band_extension"]["vine"]
    fv["computed"] = "computed"
    assert refused(fake, AGG)                                   # computed with no structure, no sample, no number, no package version
    number = copy.deepcopy(doc)
    number["outputs"]["aggregation"]["band_extension"]["vine"]["capital_clp_m"] = 1000.0
    number["outputs"]["aggregation"]["band_extension"]["vine"]["diversification_factor"] = 0.5
    assert refused(number, AGG)                                 # a number beside the reason: a stand-in for a fit that was not made
    silent = copy.deepcopy(doc)
    silent["outputs"]["aggregation"]["band_extension"]["vine"]["reason"] = None
    assert refused(silent, AGG)                                 # not computed without saying why


def test_adversarial_the_vine_is_not_fitted_or_simulated_when_the_extra_is_missing_and_the_row_never_says_computed(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[str] = []

    def no_package():
        calls.append("pv")
        raise ImportError("the vine functions need pyvinecopulib")

    monkeypatch.setattr(rv_vines, "_pv", no_package)
    ms = marginals()
    row = agg.vine_row(ms, joint_clayton_losses(ms, 400), N, SEED, total_ec(ms), {"statement": {"en": "s", "es": "s"}, "n_obs": 400})
    assert calls and row["computed"] == "not-computed" and row["capital_clp_m"] is None and row["structure"] is None


# ------------------------------------------------------------------------------------------------ CT-1838: determinism


def test_adversarial_another_seed_changes_the_vine_and_the_clayton_figures_so_the_determinism_check_is_not_vacuous() -> None:
    ms = marginals()
    joint = joint_clayton_losses(ms, 2_000)
    a = agg.vine_row(ms, joint, N, SEED, total_ec(ms), {"statement": {"en": "s", "es": "s"}, "n_obs": 2_000})
    b = agg.vine_row(ms, joint, N, SEED + 1, total_ec(ms), {"statement": {"en": "s", "es": "s"}, "n_obs": 2_000})
    assert a["capital_clp_m"] != b["capital_clp_m"]
    assert agg.clayton_row(ms, np.array(CORR), N, SEED, total_ec(ms))["capital_clp_m"] != agg.clayton_row(ms, np.array(CORR), N, SEED + 1, total_ec(ms))["capital_clp_m"]
    assert rv_cop.clayton_theta_from_tau(0.2308) != rv_cop.clayton_theta_from_tau(0.3333)


# ------------------------------------------------------------------------------------------------ CT-1839 to CT-1841: the BVAR


def bvar_details() -> dict:
    rec = next(m for m in committed("models-banco-andino")["model"] if m["id"] == sr.BVAR_MODEL_ID)
    return rec["details"]


@requires_raw
def test_adversarial_a_bvar_record_without_its_conventions_or_with_an_improper_fitted_posterior_is_refused() -> None:
    d = bvar_details()
    validator = Draft202012Validator(SCHEMA)
    assert list(validator.iter_errors(d)) == []
    no_conv = copy.deepcopy(d)
    del no_conv["bvar"]["conventions"]["degrees_of_freedom"]
    assert list(validator.iter_errors(no_conv))
    no_label = copy.deepcopy(d)
    no_label["bvar"]["conventions"]["lambda"]["label"] = "estimate"
    assert list(validator.iter_errors(no_label))
    improper = copy.deepcopy(d)
    improper["bvar"]["windows"][0]["per_loan_type"][0]["posterior"]["proper"] = False
    assert list(validator.iter_errors(improper))
    silent = copy.deepcopy(d)
    row = silent["bvar"]["windows"][0]["per_loan_type"][0]
    row["status"] = "not-fitted"
    assert list(validator.iter_errors(silent))                  # not fitted with neither a reason nor an empty forecast
    wrong_theta = copy.deepcopy(d)
    wrong_theta["bvar"]["conventions"]["cross_variable_tightness"]["value"] = 0.5
    assert list(validator.iter_errors(wrong_theta))             # the engine's form fixes theta at 1


def test_adversarial_a_fit_that_reaches_the_episode_is_refused_before_the_bvar_is_fitted() -> None:
    from test_c18_stress_rungs import GFC, synthetic_satellite

    s = synthetic_satellite()
    leak = sr.Window("leak", "2008-03-31", "2008-03-31", "2009-12-31", {"en": "x", "es": "x"})
    var_row = sr.var_backcast(s, GFC)
    with pytest.raises(ValueError, match="would see the episode"):
        sr.bvar_backcast(s, leak, var_row)


def test_adversarial_the_bvar_conventions_written_in_the_producer_are_the_ones_the_fit_uses(monkeypatch: pytest.MonkeyPatch) -> None:
    from riskvalidation.stress import scenario_models as rv_sm
    from test_c18_stress_rungs import GFC, synthetic_satellite

    seen: dict = {}
    real = rv_sm.bvar_posterior

    def spy(y, lags, lam, delta=None, sum_coef_tau=None, *a, **k):
        seen.update(lam=lam, delta=list(delta), tau=sum_coef_tau)
        return real(y, lags, lam, delta, sum_coef_tau, *a, **k)

    monkeypatch.setattr(rv_sm, "bvar_posterior", spy)
    s = synthetic_satellite()
    sr.bvar_backcast(s, GFC, sr.var_backcast(s, GFC))
    conv = sr.bvar_conventions()
    assert seen == {"lam": conv["lambda"]["value"], "delta": conv["delta"]["values"], "tau": conv["sum_of_coefficients"]["tau"]}
    assert P.LEVEL == 0.999
