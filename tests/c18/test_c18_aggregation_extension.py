"""CT-1834 to CT-1838: the band's extension, a Clayton row on the survival copula and a vine row, both information beside the capital.

Known truth first, on small synthetic marginals (the functions of the producer are called with the engine beside them), then the documents
the bake builds: the extension block of the aggregation variant and of its stress.
"""
from __future__ import annotations

import importlib.metadata as md
import json
import math

import numpy as np
import pytest
from c18_support import SEED, requires_raw
from riskvalidation.aggregation import copulas as rv_cop
from riskvalidation.aggregation import vines as rv_vines
from scipy import stats

from pipeline.cases.c18 import aggregation as agg
from pipeline.cases.c18 import params as P
from pipeline.cases.c18.marginals import Marginal

N = 20_000
CORR = [[1.0, 0.5, 0.5, 0.2], [0.5, 1.0, 0.5, 0.2], [0.5, 0.5, 1.0, 0.2], [0.2, 0.2, 0.2, 1.0]]


def marginal(risk: str, mu: float, sigma: float, seed: int) -> Marginal:
    """A lognormal marginal as a sorted sample (a right-skewed loss), the engine's quantile function of a sample."""
    rng = np.random.default_rng(seed)
    srt = np.sort(rng.lognormal(mu, sigma, 50_000))
    el = float(srt.mean())
    var = float(np.quantile(srt, P.LEVEL))
    return Marginal(risk, el, var, var * 1.2, var - el, None, rv_cop.marginal_ppf_sample(srt), el, "test", ["test"], {"en": "t", "es": "t"}, [], {})


def marginals() -> list[Marginal]:
    return [marginal("credit", 1.0, 0.9, 1), marginal("market", 0.5, 1.1, 2), marginal("irrbb", 0.2, 0.8, 3), marginal("operational", 0.8, 1.3, 4)]


def total_ec(ms: list[Marginal]) -> float:
    return float(sum(m.ec for m in ms))


def joint_clayton_losses(ms: list[Marginal], n: int = 6_000) -> np.ndarray:
    return rv_cop.simulate_clayton_losses([m.ppf for m in ms], 1.5, n, SEED)


# ------------------------------------------------------------------------------------------------ the Clayton row (CT-1834, CT-1835)


def test_the_matched_tau_is_the_average_pairwise_kendall_tau_of_the_gaussian_row_and_theta_is_the_engines_inverse() -> None:
    corr = np.array(CORR)
    taus = agg.kendall_tau_matrix(corr)
    assert taus[0, 1] == pytest.approx(1.0 / 3.0) and taus[0, 3] == pytest.approx(2.0 / math.pi * math.asin(0.2))
    assert np.allclose(np.diag(taus), 1.0) and np.allclose(taus, taus.T)
    mean = (3 * (1.0 / 3.0) + 3 * (2.0 / math.pi * math.asin(0.2))) / 6
    assert agg.matched_tau(corr) == pytest.approx(mean)
    # the identity is the engine's own sample: the Kendall tau of Gaussian uniforms drawn by the engine
    u = rv_cop.simulate_copula_uniforms(corr, "gaussian", None, 30_000, SEED)
    assert stats.kendalltau(u[:, 0], u[:, 1]).statistic == pytest.approx(taus[0, 1], abs=0.01)
    assert stats.kendalltau(u[:, 0], u[:, 3]).statistic == pytest.approx(taus[0, 3], abs=0.01)
    ms = marginals()
    row = agg.clayton_row(ms, corr, N, SEED, total_ec(ms))
    assert row["copula"]["kendall_tau"] == pytest.approx(mean)
    assert row["copula"]["theta"] == pytest.approx(rv_cop.clayton_theta_from_tau(mean))
    assert rv_cop.clayton_kendall_tau(row["copula"]["theta"]) == pytest.approx(row["copula"]["kendall_tau"])


def test_the_clayton_row_is_the_engines_survival_aggregate_with_the_dependence_in_the_loss_tail() -> None:
    ms = marginals()
    corr = np.array(CORR)
    row = agg.clayton_row(ms, corr, N, SEED, total_ec(ms))
    ppfs = [m.ppf for m in ms]
    el = float(sum(m.el_for_aggregate for m in ms))
    want = rv_cop.clayton_aggregate(ppfs, row["copula"]["theta"], el, P.LEVEL, N, SEED, min(P.CHUNK, N), "marshall_olkin", True)
    assert row["copula"]["survival"] is True and row["copula"]["method"] == "marshall_olkin"
    assert row["capital_clp_m"] == pytest.approx(want.ec) and row["mc_se_clp_m"] == pytest.approx(want.var_se)
    assert row["diversification_factor"] == pytest.approx(want.ec / total_ec(ms))
    # the wrong tail (the Clayton copula as it is, lower tail dependent) would put the dependence where the losses are small: a lower capital on right-skewed losses
    wrong = rv_cop.clayton_aggregate(ppfs, row["copula"]["theta"], el, P.LEVEL, N, SEED, min(P.CHUNK, N), "marshall_olkin", False)
    assert row["capital_clp_m"] > wrong.ec * 1.01
    assert row["copula"]["upper_tail_dependence"] == pytest.approx(rv_cop.clayton_lower_tail_dependence(row["copula"]["theta"]))


def test_every_row_of_the_extension_is_information_and_the_clayton_figure_is_between_the_independent_and_the_comonotonic_sums() -> None:
    ms = marginals()
    block = agg.extension_block(ms, np.array(CORR), total_ec(ms), N, SEED)
    assert block["status"] == "information-not-capital" and block["label"]["en"].startswith("Information, not capital")
    for key in ("clayton", "vine"):
        assert block[key]["status"] == "information-not-capital" and block[key]["label"]["en"].startswith("Information, not capital")
        assert block[key]["method"] == f"{key}-copula"
    c = block["clayton"]
    assert c["computed"] == "computed" and 0.0 < c["capital_clp_m"] <= total_ec(ms) * 1.0001 and c["reason"] is None


# ------------------------------------------------------------------------------------------------ the vine row (CT-1836 to CT-1838)


def test_without_a_joint_sample_the_vine_row_is_not_computed_with_the_reason_and_nothing_is_simulated(monkeypatch: pytest.MonkeyPatch) -> None:
    def boom(*a, **k):
        raise AssertionError("a vine was fitted or drawn without a joint sample")

    monkeypatch.setattr(rv_vines, "fit_vine", boom)
    monkeypatch.setattr(rv_vines, "simulate_vine", boom)
    monkeypatch.setattr(rv_vines, "vine_aggregate", boom)
    ms = marginals()
    row = agg.vine_row(ms, None, N, SEED, total_ec(ms))
    assert row["computed"] == "not-computed" and row["capital_clp_m"] is None and row["diversification_factor"] is None and row["mc_se_clp_m"] is None
    assert row["structure"] is None and row["joint_sample"] is None
    assert "joint sample" in row["reason"]["en"] and "muestra conjunta" in row["reason"]["es"]
    assert row["status"] == "information-not-capital"


def test_with_a_joint_sample_the_vine_row_is_the_engines_fit_and_aggregate_and_is_deterministic() -> None:
    ms = marginals()
    joint = joint_clayton_losses(ms)
    basis = {"statement": {"en": "A synthetic joint sample of the test", "es": "Una muestra conjunta sintética de la prueba"}, "n_obs": int(joint.shape[0])}
    a = agg.vine_row(ms, joint, N, SEED, total_ec(ms), basis)
    b = agg.vine_row(ms, joint, N, SEED, total_ec(ms), basis)
    assert a == b
    assert a["computed"] == "computed" and a["reason"] is None and a["capital_clp_m"] > 0.0
    assert a["pyvinecopulib_version"] == md.version("pyvinecopulib")
    u = stats.rankdata(joint, axis=0) / (joint.shape[0] + 1)
    fit = rv_vines.fit_vine(u, seed=SEED)
    want = rv_vines.vine_aggregate([m.ppf for m in ms], fit, float(sum(m.el_for_aggregate for m in ms)), P.LEVEL, N, SEED)
    assert a["capital_clp_m"] == pytest.approx(want.ec) and a["diversification_factor"] == pytest.approx(want.ec / total_ec(ms))
    s = a["structure"]
    assert s["dim"] == 4 and len(s["trees"]) == 3 and [len(t) for t in s["trees"]] == [3, 2, 1]
    assert s["n_obs"] == joint.shape[0] and s["loglik"] == pytest.approx(fit.loglik) and s["aic"] == pytest.approx(fit.aic)
    first = s["trees"][0][0]
    assert {"conditioned", "conditioning", "family", "rotation", "parameters", "tau"} <= first.keys()
    assert any(e["family"] == "clayton" for t in s["trees"] for e in t)          # a Clayton-linked sample: the selection finds the family
    assert a["joint_sample"] == basis


def test_a_bake_without_the_vine_extra_writes_the_row_as_not_computed_with_the_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    def no_package():
        raise ImportError("the vine functions need pyvinecopulib, the optional extra `vine` (pip install riskvalidation[vine]; Python 3.11 or later)")

    monkeypatch.setattr(rv_vines, "_pv", no_package)
    ms = marginals()
    joint = joint_clayton_losses(ms, 500)
    row = agg.vine_row(ms, joint, N, SEED, total_ec(ms), {"statement": {"en": "x", "es": "x"}, "n_obs": 500})
    assert row["computed"] == "not-computed" and row["capital_clp_m"] is None and row["structure"] is None
    assert "pyvinecopulib" in row["reason"]["en"] and "riskvalidation[vine]" in row["reason"]["en"] and "pyvinecopulib" in row["reason"]["es"]
    assert row["pyvinecopulib_version"] is None


def test_the_extension_never_enters_the_band_the_headline_or_the_model_risk() -> None:
    ms = marginals()
    block = agg.extension_block(ms, np.array(CORR), total_ec(ms), N, SEED)
    assert set(block) == {"status", "label", "reference", "clayton", "vine"}
    assert block["reference"] == {"method": "gaussian-copula", "nu": None}
    assert "capital_clp_m" not in block and "headline" not in block
    assert agg.EXTENSION_METHODS == ("clayton-copula", "vine-copula")
    assert all(m not in ("lower-bound", "simple-sum", "variance-covariance", "gaussian-copula", "t-copula", "worst-case") for m in agg.EXTENSION_METHODS)


# ------------------------------------------------------------------------------------------------ the documents


@requires_raw
def test_the_aggregation_documents_carry_the_extension_beside_an_unchanged_band_and_headline(built) -> None:
    for vid in (*P.SCENARIOS.values(), P.FILE_NAMES["aggregation"]):
        if vid not in built.variants:
            continue
        a = built.variants[vid]["outputs"]["aggregation"]
        ext = a["band_extension"]
        total = sum(m["ec_clp_m"] for m in a["marginals"])
        assert a["headline"]["capital_clp_m"] == pytest.approx(total)
        assert [r["method"] for r in a["band"]] == ["lower-bound", "simple-sum", "variance-covariance", "gaussian-copula", "t-copula", "t-copula", "t-copula", "worst-case"]
        assert ext["clayton"]["capital_clp_m"] == pytest.approx(ext["clayton"]["diversification_factor"] * total)
        assert ext["clayton"]["status"] == "information-not-capital" and ext["vine"]["status"] == "information-not-capital"
        assert ext["vine"]["computed"] == "not-computed" and ext["vine"]["capital_clp_m"] is None
    st = built.variants[P.FILE_NAMES["aggregation"]]["outputs"]["correlation_stress"]["aggregation"]["band_extension"]
    base = built.variants[P.FILE_NAMES["aggregation"]]["outputs"]["aggregation"]["band_extension"]
    assert st["clayton"]["copula"]["kendall_tau"] > base["clayton"]["copula"]["kendall_tau"]          # the market-credit 0.8 stress raises the matched tau
    assert built.values["gaussian_over_simple_sum"] == pytest.approx(
        built.variants[P.FILE_NAMES["aggregation"]]["outputs"]["aggregation"]["band"][3]["capital_clp_m"] / built.variants[P.FILE_NAMES["aggregation"]]["outputs"]["aggregation"]["headline"]["capital_clp_m"])


# ------------------------------------------------------------------------------------------------ the extra and its licence (CT-1842)


def test_the_vine_extra_is_pinned_with_the_engine_and_its_licence_is_verified_and_permissive() -> None:
    from c18_support import ROOT

    req = (ROOT / "data-pipeline" / "requirements.txt").read_text(encoding="utf-8")
    assert "riskvalidation[market,ml,stress,vine]==1.5.1" in req and "pyvinecopulib==1.0.1" in req
    table = json.loads((ROOT / "data-pipeline" / "config" / "licences.json").read_text(encoding="utf-8"))["python"]
    entry = table["pyvinecopulib"]
    assert entry["licence"] == "MIT" and entry["verified"] and "pyvinecopulib 1.0.1" in entry["source"]
    assert md.version("pyvinecopulib") == "1.0.1"
    assert not any(bad in entry["licence"].upper() for bad in ("GPL", "AGPL", "BUSL"))
