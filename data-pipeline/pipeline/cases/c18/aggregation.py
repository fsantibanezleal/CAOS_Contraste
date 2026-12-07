"""The aggregation of the four marginals: the simple sum is the headline capital, every other figure is information (05 l.519).

Every number is ``riskvalidation.aggregation`` (``dependence_band``: the lower bound, the simple sum, variance-covariance, the Gaussian
copula, the t copula at each nu of the set and the worst case, all over the same marginals at one year and 99.9 percent; the Euler
allocation of the aggregate expected shortfall through ``portfolio.euler``; ``model_risk``; ``simple``) or
``riskvalidation.validation.aggregation`` (the tests of G.5). This module only maps the engine's dataclasses onto the document block.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import importlib.metadata as md
import math

import numpy as np
from riskvalidation.aggregation import band as rv_band
from riskvalidation.aggregation import copulas as rv_cop
from riskvalidation.aggregation import model_risk as rv_mr
from riskvalidation.aggregation import simple as rv_simple
from riskvalidation.aggregation import vines as rv_vines
from riskvalidation.portfolio import euler as rv_euler
from riskvalidation.portfolio import portfolio as rv_port
from riskvalidation.validation import aggregation as rv_va
from riskvalidation.validation import portfolio as rv_vp
from scipy import stats

from . import params as P
from .marginals import Marginal

T = P.text
INFO = T("Information, not capital: a diversified or bound figure shown for the validator")
HEADLINE = T("Headline capital: the simple sum of the four marginals")
MODEL_ID = "c18-aggregation-ladder"
#: the two rows beside the band: a Clayton copula on the losses and a vine fitted to a joint sample of the four marginals; information, never capital
EXTENSION_METHODS = ("clayton-copula", "vine-copula")
EXTENSION_INFO = T("Information, not capital: a figure under a dependence structure that is not Gaussian or t, shown for the validator",
                   "Información, no capital: una cifra bajo una estructura de dependencia que no es gaussiana ni t, mostrada para el validador")
CLAYTON_METHOD = "marshall_olkin"


@dataclass(frozen=True)
class AggregationResult:
    block: dict[str, Any]
    band: rv_band.Band
    tests: list[Any]                  # TestResult objects of the band-level tests (without the stress pair)
    ec: np.ndarray
    gaussian: float
    euler_total: float


def marginal_block(m: Marginal, named: dict[str, dict[str, Any]]) -> dict[str, Any]:
    undefined = m.el is None
    return {
        "risk": m.risk, "horizon_years": P.HORIZON_YEARS, "confidence_level": P.LEVEL, "el_clp_m": m.el,
        "el_status": "undefined (infinite mean)" if undefined else "finite", "var_clp_m": m.var, "es_clp_m": m.es, "ec_clp_m": m.ec,
        "ec_basis": "var-alone-infinite-mean" if undefined else "var-less-el",
        "ec_label": T("The severity has an infinite mean (xi of 1 or more): the expected loss is undefined, so the EC is the VaR alone (05 l.482)") if undefined else None,
        "var_se_clp_m": m.var_se, "producer": m.producer, "source_documents": m.source_documents,
        "scaling": {"statement": m.statement, "parameters": [named[p] for p in m.parameters]}}


def run_band(marginals: list[Marginal], corr: list[list[float]], nu_set: tuple[float, ...] = P.NU_SET, n_draws: int = P.N_DRAWS,
             seed: int = P.SEED) -> rv_band.Band:
    ppfs = [m.ppf for m in marginals]
    ec = np.array([m.ec for m in marginals])
    el = np.array([m.el_for_aggregate for m in marginals])
    return rv_band.dependence_band(ppfs, ec, el, np.array(corr), list(nu_set), level=P.LEVEL, horizon_years=P.HORIZON_YEARS, n_draws=n_draws, seed=seed,
                                   chunk_size=min(P.CHUNK, n_draws), bounds_n=min(P.BOUNDS_N, n_draws), bounds_epsilon=P.BOUNDS_EPSILON, ec_consistency_tolerance=P.EC_TOLERANCE)


def band_rows(band: rv_band.Band) -> list[dict[str, Any]]:
    out = []
    for r in band.rows:
        out.append({"method": r.method, "nu": r.nu, "capital_clp_m": r.capital, "diversification_factor": r.diversification_factor,
                    "status": r.status, "label": HEADLINE if r.method == "simple-sum" else INFO, "horizon_years": band.horizon_years,
                    "confidence_level": band.confidence_level, "mc_se_clp_m": r.mc_se})
    return out


def _row(band: rv_band.Band, method: str, nu: float | None = None) -> rv_band.BandRow:
    return next(r for r in band.rows if r.method == method and (method != "t-copula" or r.nu == nu))


def euler_and_risk(marginals: list[Marginal], corr: list[list[float]], band: rv_band.Band, n_draws: int = P.N_DRAWS, seed: int = P.SEED
                   ) -> tuple[dict[str, Any], dict[str, Any], Any, float]:
    """The Euler allocation of the Gaussian aggregate's expected shortfall, the diversification, and the model risk measures."""
    ppfs = [m.ppf for m in marginals]
    joint = rv_cop.simulate_component_losses(ppfs, np.array(corr), "gaussian", None, n_draws, seed, min(P.CHUNK, n_draws))
    total = joint.sum(axis=1)
    es_total = rv_port.es_from_sample(total, P.LEVEL)
    contrib = rv_euler.es_contributions(joint, total, P.LEVEL)
    add = rv_vp.euler_additivity(contrib, es_total, 1e-6, model_id=MODEL_ID)
    s = float(contrib.sum())
    rel = abs(s - es_total) / es_total if es_total else 0.0
    risks = [m.risk for m in marginals]
    euler = {"status": "information-not-capital", "label": T("Information, not capital: an allocation of the aggregate expected shortfall shown for the validator"),
             "risk_measure": "es", "level": P.LEVEL, "horizon_years": P.HORIZON_YEARS, "copula": {"family": "gaussian", "nu": None},
             "es_total_clp_m": es_total,
             "allocation": [{"risk": r, "contribution_clp_m": float(c), "share": float(c) / es_total} for r, c in zip(risks, contrib, strict=True)],
             "additivity": {"sum_clp_m": s, "relative_error": rel, "tolerance": 1e-6}}
    gauss = _row(band, "gaussian-copula")
    benefit = {"status": "information-not-capital",
               "label": T("Information, not capital: the diversification of the Gaussian copula row against the simple sum"),
               "reference_row": {"method": "gaussian-copula", "nu": None}, "factor": gauss.diversification_factor,
               "benefit": 1.0 - gauss.diversification_factor,
               "euler_benefit_by_risk": [{"risk": r, "benefit": rv_simple.euler_diversification_benefit(float(c), m.es)}
                                         for r, c, m in zip(risks, contrib, marginals, strict=True)]}
    # the loss function of the Glasserman and Xu measure: the aggregate loss of the Gaussian copula sample, tilted within a relative entropy budget
    gx = rv_mr.glasserman_xu_worst_case(total, P.GX_BUDGET)
    caps = [r.capital for r in band.rows]
    labels = [(r.method, r.nu) for r in band.rows]
    ref = labels.index(("gaussian-copula", None))
    bs = rv_mr.barrieu_scandolo(caps, ref)
    model_risk = {"status": "information-not-capital",
                  "label": T("Information, not capital: model risk measures are sensitivity information for the validator"),
                  "set_of_models": "band-rows", "reference_model": {"method": "gaussian-copula", "nu": None},
                  "barrieu_scandolo": {"rho_x0_clp_m": bs.rho_x0, "rho_max_clp_m": bs.rho_max, "rho_min_clp_m": bs.rho_min, "am": bs.am, "rm": bs.rm},
                  "glasserman_xu": {"quantity": T("Expected aggregate loss under the Gaussian copula, and its worst case over reweightings of the sample within the relative entropy budget"),
                                    "relative_entropy_budget": P.GX_BUDGET, "theta": gx.theta, "baseline_clp_m": gx.baseline, "worst_case_clp_m": gx.worst_case}}
    return euler, benefit, (model_risk, add), es_total


def aggregation_block(marginals: list[Marginal], named: dict[str, dict[str, Any]], corr_name: str, band: rv_band.Band, n_draws: int = P.N_DRAWS,
                      seed: int = P.SEED) -> AggregationResult:
    corr = named[corr_name]["matrix"]
    euler, div, (model_risk, add), es_total = euler_and_risk(marginals, corr, band, n_draws, seed)
    ec = np.array([m.ec for m in marginals])
    block = {"capital_basis": "economic-capital-var-less-el", "horizon_years": P.HORIZON_YEARS, "confidence_level": P.LEVEL, "correlation": named[corr_name],
             "nu_set": named["nu_set"], "marginals": [marginal_block(m, named) for m in marginals],
             "headline": {"method": "simple-sum", "capital_clp_m": band.headline,
                          "label": T("The headline capital of C18 is the simple sum: the IAPE adds up the capital needed for each risk and the ECB does not "
                                     "recognise inter-risk diversification in the SREP")},
             "band": band_rows(band), "band_extension": extension_block(marginals, np.array(corr), band.headline, n_draws, seed),
             "model_risk": model_risk, "euler": euler, "diversification": div}
    gauss = _row(band, "gaussian-copula")
    return AggregationResult(block, band, [add], ec, gauss.capital, es_total)


def band_tests(marginals: list[Marginal], corr: list[list[float]], base: rv_band.Band, stressed: rv_band.Band, add: Any,
               ) -> list[Any]:
    """The tests of G.5 on a base band and its market-credit-0.8 stress."""
    ec = np.array([m.ec for m in marginals])
    gauss, gauss_s = _row(base, "gaussian-copula"), _row(stressed, "gaussian-copula")
    lower, worst = _row(base, "lower-bound"), _row(base, "worst-case")
    between = [r.capital for r in base.rows if r.method not in ("lower-bound", "worst-case")]
    diversified = [r.diversification_factor for r in base.rows if r.method in ("variance-covariance", "gaussian-copula", "t-copula")]
    t_caps = [(r.nu, r.capital) for r in base.rows if r.method == "t-copula"]
    return [
        rv_va.simple_sum_and_variance_covariance(ec, np.array(corr), gauss.capital, model_id=MODEL_ID),
        rv_va.copula_choice_sensitivity(gauss.capital, t_caps, model_id=MODEL_ID),
        rv_va.worst_case_bracket(lower.capital, between, worst.capital, model_id=MODEL_ID),
        rv_va.correlation_stress(gauss.capital, gauss_s.capital, model_id=MODEL_ID),
        rv_va.diversification_sign(diversified, model_id=MODEL_ID),
        rv_va.horizon_confidence_consistency([P.HORIZON_YEARS] * len(marginals), [P.LEVEL] * len(marginals), model_id=MODEL_ID),
        add,
    ]


def elliptical_check(marginals: list[Marginal], corr: list[list[float]], n_draws: int = P.N_DRAWS, seed: int = P.SEED + 7) -> Any:
    """Normal marginals of the same EC, a Gaussian copula and the same matrix: the Monte Carlo capital against the variance-covariance anchor."""
    z = float(stats.norm.ppf(P.LEVEL))
    sds = [m.ec / z for m in marginals]
    ppfs = [(lambda u, s=s: s * stats.norm.ppf(u)) for s in sds]
    agg = rv_cop.copula_aggregate(ppfs, np.array(corr), "gaussian", None, 0.0, P.LEVEL, n_draws, seed, min(P.CHUNK, n_draws))
    vc = rv_simple.variance_covariance(np.array([m.ec for m in marginals]), np.array(corr))
    se = agg.var_se if agg.var_se is not None else 0.0
    return rv_va.elliptical_mc_agreement(agg.ec, se, vc, model_id=MODEL_ID)


def rosenberg_schuermann(base: rv_band.Band, marginals: list[Marginal]) -> tuple[Any, dict[str, Any]]:
    gauss = _row(base, "gaussian-copula")
    total = base.headline
    test = rv_va.rosenberg_schuermann_reference(total, gauss.capital, model_id=MODEL_ID)
    over = total / gauss.capital - 1.0
    block = {"role": "reference-not-a-gate", "weights": {"market": 0.041, "credit": 0.264, "operational": 0.695},
             "correlations": {"market_credit": 0.5, "market_operational": 0.2, "credit_operational": 0.2},
             "published_additive_overestimate": {"low": 0.30, "high": 0.40}, "case_additive_overestimate": over,
             "within_published_range": 0.30 <= over <= 0.40}
    return test, block


def copula_sensitivity(base: rv_band.Band) -> list[dict[str, Any]]:
    gauss = _row(base, "gaussian-copula").capital
    return [{"nu": r.nu, "gaussian_capital_clp_m": gauss, "t_capital_clp_m": r.capital, "relative_difference": r.capital / gauss - 1.0}
            for r in base.rows if r.method == "t-copula"]


# ------------------------------------------------------------------------------------------------ the extension of the band: the Clayton copula and a vine


def kendall_tau_matrix(corr: np.ndarray) -> np.ndarray:
    """Kendall's tau of every pair of a Gaussian copula with the correlation matrix ``corr``, (2 / pi) arcsin(rho): the identity of the elliptical
    copulas that the engine states for the pairs it draws (``copulas.simulate_copula_uniforms``)."""
    return 2.0 / math.pi * np.arcsin(np.asarray(corr, dtype=float))


def matched_tau(corr: np.ndarray) -> float:
    """The Kendall tau a one-parameter exchangeable copula can match to a correlation matrix: the average of the pairwise taus of the Gaussian row."""
    taus = kendall_tau_matrix(corr)
    return float(taus[np.triu_indices(taus.shape[0], 1)].mean())


def _el(marginals: list[Marginal]) -> float:
    return float(sum(m.el_for_aggregate for m in marginals))


def clayton_row(marginals: list[Marginal], corr: np.ndarray, n_draws: int, seed: int, total: float) -> dict[str, Any]:
    """The Clayton row on the survival copula: the draws are ``1 - U`` of the Clayton uniforms, so the dependence sits in the joint large-loss tail (the
    Clayton copula itself is lower-tail dependent and on losses the tail that matters is the upper one). Theta is the engine's inverse of Kendall's tau
    at the average pairwise tau of the Gaussian row's correlation; the aggregate is the engine's ``clayton_aggregate`` over the same marginals."""
    tau = matched_tau(corr)
    theta = rv_cop.clayton_theta_from_tau(tau)
    agg = rv_cop.clayton_aggregate([m.ppf for m in marginals], theta, _el(marginals), P.LEVEL, n_draws, seed, min(P.CHUNK, n_draws), CLAYTON_METHOD, True)
    return {"method": "clayton-copula", "status": "information-not-capital", "label": EXTENSION_INFO, "computed": "computed", "reason": None,
            "capital_clp_m": agg.ec, "diversification_factor": agg.ec / total, "mc_se_clp_m": agg.var_se, "horizon_years": P.HORIZON_YEARS, "confidence_level": P.LEVEL,
            "copula": {"family": "clayton", "survival": True, "method": CLAYTON_METHOD, "theta": theta, "kendall_tau": tau,
                       "tau_basis": T("The average of the six pairwise Kendall taus of the Gaussian row's correlation, (2 / pi) arcsin(rho): an exchangeable copula has one parameter, so it "
                                      "can match one number, and the average is the one chosen.",
                                      "El promedio de las seis tau de Kendall por pares de la correlación de la fila gaussiana, (2 / pi) arcsin(rho): una cópula intercambiable tiene un "
                                      "parámetro, de modo que puede igualar un solo número, y se elige el promedio."),
                       "upper_tail_dependence": rv_cop.clayton_lower_tail_dependence(theta),
                       "tail_statement": T("The Clayton copula is lower-tail dependent; the draws are taken as one minus the uniforms, the survival copula, so the pairs of losses move "
                                           "together in the large-loss tail, with the coefficient shown.",
                                           "La cópula de Clayton tiene dependencia en la cola inferior; las simulaciones se toman como uno menos los uniformes, la cópula de supervivencia, de modo "
                                           "que los pares de pérdidas se mueven juntos en la cola de grandes pérdidas, con el coeficiente indicado."),
                       "n_draws": int(n_draws), "seed": int(seed)}}


def pyvinecopulib_version() -> str | None:
    """The installed pyvinecopulib the engine's `vine` extra brings, or None where the engine cannot import it (the bake records it in the document)."""
    try:
        rv_vines._pv()
        return md.version("pyvinecopulib")
    except (ImportError, md.PackageNotFoundError):
        return None


NO_JOINT = T("The four marginals are simulated apart (the credit grouped copula, C11's scaled VaR and ES, the Hull-White paths of C15 and the C17 compound Poisson), so no draw of one is "
             "paired with a draw of another and no joint sample of the four exists. A vine needs the pseudo-observations of a joint sample; fitting it to a pairing the models did not produce, "
             "or to draws of the Gaussian row's own copula, would restate an assumption as if it were data, so the row is not computed.",
             "Las cuatro marginales se simulan por separado (la cópula agrupada de crédito, el VaR y el ES escalados de C11, las trayectorias de Hull-White de C15 y el Poisson compuesto "
             "de C17), de modo que ninguna simulación de una se aparea con una de otra y no existe una muestra conjunta de las cuatro. Una viña necesita las pseudo-observaciones de una "
             "muestra conjunta; ajustarla a un apareamiento que los modelos no produjeron, o a simulaciones de la cópula de la propia fila gaussiana, presentaría un supuesto como si "
             "fuera un dato, por lo que la fila no se calcula.")
NO_EXTRA = T("The engine's `vine` extra (pyvinecopulib 1.0.1 or later, MIT, Python 3.11 or later) is not installed in the bake environment, so the vine is not fitted: install it with "
             "`pip install riskvalidation[vine]` and bake again.",
             "El extra `vine` del motor (pyvinecopulib 1.0.1 o posterior, MIT, Python 3.11 o posterior) no está instalado en el entorno de la bake, por lo que la viña no se ajusta: "
             "instálelo con `pip install riskvalidation[vine]` y vuelva a hornear.")


def _vine_not_computed(reason: dict[str, str], basis: dict[str, Any] | None) -> dict[str, Any]:
    return {"method": "vine-copula", "status": "information-not-capital", "label": EXTENSION_INFO, "computed": "not-computed", "reason": reason, "capital_clp_m": None,
            "diversification_factor": None, "mc_se_clp_m": None, "horizon_years": P.HORIZON_YEARS, "confidence_level": P.LEVEL, "pyvinecopulib_version": pyvinecopulib_version(),
            "joint_sample": basis, "structure": None}


def vine_row(marginals: list[Marginal], joint_losses: np.ndarray | None, n_draws: int, seed: int, total: float, basis: dict[str, Any] | None = None) -> dict[str, Any]:
    """The vine row: a regular vine fitted by the engine (``vines.fit_vine``, one thread, a fixed seed) to the pseudo-observations (ranks over n + 1) of a
    joint sample of the four marginals' losses, and the aggregate of its draws through the same marginals. Without a joint sample, or without the engine's
    `vine` extra, the row is written as not computed with its reason and nothing is simulated to stand in for it."""
    if joint_losses is None:
        return _vine_not_computed(NO_JOINT, None)
    from scipy import stats

    joint = np.asarray(joint_losses, dtype=float)
    u = stats.rankdata(joint, axis=0) / (joint.shape[0] + 1.0)
    try:
        fit = rv_vines.fit_vine(u, seed=seed)
    except ImportError:
        return _vine_not_computed(NO_EXTRA, basis)
    agg = rv_vines.vine_aggregate([m.ppf for m in marginals], fit, _el(marginals), P.LEVEL, n_draws, seed)
    desc = fit.description
    structure = {"dim": desc["dim"], "structure": desc["structure"], "order": desc["order"], "trunc_lvl": desc["trunc_lvl"], "n_obs": int(fit.n_obs), "loglik": float(fit.loglik),
                 "aic": float(fit.aic), "n_params": float(fit.n_params), "trees": desc["trees"]}
    return {"method": "vine-copula", "status": "information-not-capital", "label": EXTENSION_INFO, "computed": "computed", "reason": None, "capital_clp_m": agg.ec,
            "diversification_factor": agg.ec / total, "mc_se_clp_m": agg.var_se, "horizon_years": P.HORIZON_YEARS, "confidence_level": P.LEVEL,
            "pyvinecopulib_version": pyvinecopulib_version(), "joint_sample": basis, "structure": structure}


def extension_block(marginals: list[Marginal], corr: np.ndarray, total: float, n_draws: int, seed: int, joint_losses: np.ndarray | None = None,
                    joint_basis: dict[str, Any] | None = None) -> dict[str, Any]:
    """The rows beside the band: the Clayton row and the vine row, both information (CT-1811), neither in the band, the headline or the model risk measures."""
    return {"status": "information-not-capital", "label": EXTENSION_INFO, "reference": {"method": "gaussian-copula", "nu": None},
            "clayton": clayton_row(marginals, np.asarray(corr, dtype=float), n_draws, seed, total),
            "vine": vine_row(marginals, joint_losses, n_draws, seed, total, joint_basis)}
