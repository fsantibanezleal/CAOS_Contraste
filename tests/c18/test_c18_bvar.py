"""CT-1839 to CT-1841: the Minnesota BVAR beside the OLS VAR and the OLS satellite in C18's scenario-model rungs.

Known truth on a synthetic series first (the engine's fit through the case's producer, on a train span only), the conventions and the posterior
degrees of freedom of the record, the engine's refusal reported with its message, then the committed models document.
"""
from __future__ import annotations

import json

import numpy as np
import pytest
from c18_support import C18, ROOT, requires_raw
from riskvalidation.stress import satellites as rv_sat
from riskvalidation.stress import scenario_models as rv_sm
from test_c18_stress_rungs import COVID, GFC, perturbed_after, synthetic_satellite

from pipeline.cases.c18 import params as P
from pipeline.cases.c18 import stress_rungs as sr

EM_DASH = chr(0x2014)


def train_matrix(s, win):
    qs = list(s.quarters)
    i_fit, _i0, _i1 = sr._check_window(qs, win)
    i_first = qs.index(P.FED_TYPES[s.loan_type][2])
    z = rv_sat.link(P.FED_TYPES[s.loan_type][1], s.rates[i_first: i_fit + 1])
    return np.column_stack([s.x[i_first: i_fit + 1, 0], s.x[i_first: i_fit + 1, 1], z])


def test_the_bvar_back_cast_is_the_engines_fit_on_the_train_span_with_the_named_conventions() -> None:
    s = synthetic_satellite()
    var_row = sr.var_backcast(s, GFC)
    r = sr.bvar_backcast(s, GFC, var_row)
    y = train_matrix(s, GFC)
    fit = rv_sm.fit_bvar_minnesota(y, sr.VAR_LAGS, sr.BVAR_LAMBDA, delta=list(sr.BVAR_DELTA), sum_coef_tau=sr.BVAR_SUM_COEF_MULTIPLE * sr.BVAR_LAMBDA)
    i0 = list(s.quarters).index(GFC.start)
    out = rv_sm.var_conditional_forecast(fit, y[-1:], s.x[i0: i0 + 8, :1], [0])
    want = np.asarray(rv_sat.inverse_link("identity", out[:, 2]), dtype=float)
    assert r["status"] == "fitted" and r["reason"] is None
    assert [q["bvar"] for q in r["quarters"]] == pytest.approx(list(want)) and [q["quarter_end"] for q in r["quarters"]][0] == "2008-03-31"
    assert r["n_obs"] == var_row["n_obs"] and r["fit_window"] == var_row["fit_window"]
    assert r["metrics"]["rmse_ratio_bvar_over_var"] == pytest.approx(r["metrics"]["bvar"]["rmse"] / var_row["metrics"]["var"]["rmse"])
    assert r["metrics"]["rmse_ratio_bvar_over_ols"] == pytest.approx(r["metrics"]["bvar"]["rmse"] / var_row["metrics"]["ols"]["rmse"])
    assert r["closer"] in ("bvar", "var", "ols")
    assert [c["name"] for c in r["coefficients"]] == ["intercept", "ar_1", "real_gdp_growth_lag1", "unemployment_rate_lag1"]
    assert [c["expected_sign"] for c in r["coefficients"]] == ["none", "positive", "negative", "positive"]
    assert r["sign_check"]["light"] in ("green", "amber", "red")


def test_the_conventions_and_the_posterior_degrees_of_freedom_are_stated() -> None:
    s = synthetic_satellite()
    r = sr.bvar_backcast(s, COVID, sr.var_backcast(s, COVID))
    y = train_matrix(s, COVID)
    post = rv_sm.bvar_posterior(y, sr.VAR_LAGS, sr.BVAR_LAMBDA, delta=list(sr.BVAR_DELTA), sum_coef_tau=sr.BVAR_SUM_COEF_MULTIPLE * sr.BVAR_LAMBDA)
    p = r["posterior"]
    assert p["degrees_of_freedom"] == pytest.approx(post.dof) and p["n_rows"] == post.n_rows and p["n_dummy"] == post.n_dummy
    n, k = 3, 3 * sr.VAR_LAGS + 1
    assert p["degrees_of_freedom"] == post.n_rows + post.n_dummy + 2 - k
    assert p["mean_degrees_of_freedom"] == p["degrees_of_freedom"] - n - 1
    assert p["proper"] is True and p["mean_degrees_of_freedom"] > 0
    conv = sr.bvar_conventions()
    assert conv["lambda"]["value"] == 0.2 and conv["cross_variable_tightness"]["value"] == 1.0
    assert conv["sum_of_coefficients"]["tau"] == pytest.approx(10 * 0.2) and conv["delta"]["values"] == [0.0, 1.0, 1.0]
    for k_ in ("lambda", "cross_variable_tightness", "sum_of_coefficients", "delta", "degrees_of_freedom"):
        assert conv[k_]["label"] == "convention" and conv[k_]["basis"]["en"] and conv[k_]["basis"]["es"]
    assert "T + T_d + 2 - k" in conv["degrees_of_freedom"]["statement"]["en"] or "degrees of freedom" in conv["degrees_of_freedom"]["statement"]["en"]


def test_no_quarter_after_the_fit_end_enters_the_posterior_mean() -> None:
    s = synthetic_satellite()
    a = sr.bvar_backcast(s, GFC, sr.var_backcast(s, GFC))
    moved = perturbed_after(s, GFC.fit_end)
    b = sr.bvar_backcast(moved, GFC, sr.var_backcast(moved, GFC))
    assert [c["estimate"] for c in a["coefficients"]] == pytest.approx([c["estimate"] for c in b["coefficients"]], rel=1e-12)
    assert a["posterior"] == b["posterior"]


def test_a_very_loose_prior_returns_the_ols_var() -> None:
    s = synthetic_satellite()
    var_row = sr.var_backcast(s, COVID)
    loose = sr.bvar_backcast(s, COVID, var_row, lam=1e9, sum_coef_multiple=None)
    var = np.array([q["var"] for q in var_row["quarters"]])
    bvar = np.array([q["bvar"] for q in loose["quarters"]])
    assert float(np.max(np.abs(var - bvar))) < 1e-5
    tight = sr.bvar_backcast(s, COVID, var_row, lam=1e-4, sum_coef_multiple=None)
    assert float(np.max(np.abs(np.array([q["bvar"] for q in tight["quarters"]]) - var))) > 1e-4         # a tight prior moves the forecast


def test_a_posterior_the_engine_refuses_is_reported_with_the_engines_message(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*a, **k):
        raise ValueError("lam must be a finite number above 0, got -1")

    monkeypatch.setattr(rv_sm, "bvar_posterior", refuse)
    s = synthetic_satellite()
    r = sr.bvar_backcast(s, GFC, sr.var_backcast(s, GFC))
    assert r["status"] == "not-fitted" and r["reason"] == "ValueError: lam must be a finite number above 0, got -1"
    assert r["quarters"] == [] and r["metrics"] is None and r["posterior"] is None and r["closer"] is None


def test_a_window_whose_fit_reaches_the_episode_is_refused_by_the_bvar_too() -> None:
    s = synthetic_satellite()
    bad = sr.Window("leak", "2008-03-31", "2008-03-31", "2009-12-31", {"en": "x", "es": "x"})
    with pytest.raises(ValueError, match="not before the episode starts"):
        sr.bvar_backcast(s, bad, sr.var_backcast(s, GFC))


def test_the_bvar_record_carries_the_conventions_and_the_engine_version() -> None:
    s = synthetic_satellite()
    block = {"tier": "sota", "bvar": sr.build_bvar({"residential": s}, {"gfc-2008-09": sr.var_backcast(s, GFC), "pandemic-2020": sr.var_backcast(s, COVID)})}
    recs = sr.bvar_records("1.5.1", block)
    assert len(recs) == 1 and recs[0]["id"] == sr.BVAR_MODEL_ID == "c18-bvar-minnesota"
    assert recs[0]["family"] == "stress" and recs[0]["rung"] == "bvar-minnesota" and recs[0]["licence"] == "MIT"
    assert recs[0]["parameters"]["lambda"]["value"] == 0.2 and recs[0]["parameters"]["sum_of_coefficients_tau"]["value"] == pytest.approx(2.0)
    d = recs[0]["details"]["bvar"]
    assert d["conventions"]["lambda"]["value"] == 0.2 and [w["window_id"] for w in d["windows"]] == ["gfc-2008-09", "pandemic-2020"]
    assert d["summary"][0]["loan_types"] == 1
    for w in recs[0]["short_title"].values():
        assert EM_DASH not in w


@requires_raw
def test_the_committed_models_document_carries_the_bvar_beside_the_var() -> None:
    doc = json.loads((C18 / "models-banco-andino.json").read_text(encoding="utf-8"))
    rec = next(m for m in doc["model"] if m["id"] == sr.BVAR_MODEL_ID)
    var = next(m for m in doc["model"] if m["id"] == sr.VAR_MODEL_ID)["details"]["var"]["windows"]
    b = rec["details"]["bvar"]["windows"]
    assert [w["window_id"] for w in b] == [w["window_id"] for w in var]
    for wb, wv in zip(b, var, strict=True):
        assert [r["fed_loan_type"] for r in wb["per_loan_type"]] == [r["fed_loan_type"] for r in wv["per_loan_type"]]
        for rb, rv in zip(wb["per_loan_type"], wv["per_loan_type"], strict=True):
            assert [q["quarter_end"] for q in rb["quarters"]] == [q["quarter_end"] for q in rv["quarters"]]
            assert rb["status"] == "fitted" and rb["posterior"]["proper"] is True
            assert rb["metrics"]["rmse_ratio_bvar_over_var"] == pytest.approx(rb["metrics"]["bvar"]["rmse"] / rv["metrics"]["var"]["rmse"])
    assert (ROOT / "tests" / "c18" / "stress_rungs.schema.json").exists()
