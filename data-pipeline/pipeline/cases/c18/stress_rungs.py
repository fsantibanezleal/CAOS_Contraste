"""The two state-of-the-art rungs of the macro stress ladder that sit beside the OLS satellites: the VAR conditional forecast and the
growth-at-risk quantile satellite (plan S-2 of the Contraste method tiers, tier ``sota``).

Both are computed by ``riskvalidation.stress.scenario_models`` (``fit_var``, ``var_conditional_forecast``, ``gar_quantile_regressions``,
``fit_skewed_t_to_quantiles``) and scored by ``riskvalidation.validation.stress`` (``satellite_backcast``, ``sensitivity_monotonicity``),
on the Board's historic table and charge-off rates the OLS satellites read (the VAR reads nothing else); the growth-at-risk rung reads, beside them, the quarterly averages of the Chicago Fed National Financial Conditions Index (``chicago-fed-nfci``, derived-only: the weekly rows stay in the data root). Every
fit reads the train span only: the quarters up to the window's ``fit_end``, which is before the first quarter of the episode it
predicts; a window whose fit ends at or after its start is refused (a leakage). Two windows are back-cast: the global financial crisis
(fit to 2007 Q4, predict 2008 Q1 to 2009 Q4) and the pandemic window the OLS satellites already carry (fit to 2019 Q4, predict 2020
Q1 to 2025 Q4). The OLS satellite is refitted on the same train span and back-cast over the same quarters, so each loan type shows the
classical and the state-of-the-art rung on one split.

* VAR: ``y_t = [real GDP growth, unemployment rate, g(rate_t)]`` with ``g`` the satellite's link, one lag (the satellite's AR order), fitted
  by OLS. The back-cast is a conditional forecast given the realised real GDP growth path alone: unemployment and the loss rate respond
  through the system. (Given both macro paths the conditional forecast of a VAR(1) is the OLS satellite's own regression, to rounding:
  ``full_conditioning_gap_to_ols`` records it, and that form would add no model.) Expected signs of the rate equation are declared here
  before the fit.
* Growth-at-risk (Adrian, Boyarchenko and Giannone 2019): quantile regressions of the average real GDP growth over the next four quarters
  on a constant, the current growth and the financial conditions of the paper, the Chicago Fed National Financial Conditions Index (source
  ``chicago-fed-nfci``, ``io/nfci.py``), averaged within each quarter by the Friday that ends each week (the paper's aggregation). The
  spread of the 10-year Treasury yield over the prime rate, which stood in for the index before it was registered, is kept as a labelled
  comparison (``stand_in`` of each window), never as the rung. The check is a rolling origin one: the coefficients are fixed at the end of
  the train span and every origin from there on is scored against the realised four-quarter growth, beside the unconditional quantile of
  the train span. The index is a current-vintage series (the publisher revises its history), not a real-time one.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from riskvalidation.stress import satellites as rv_sat
from riskvalidation.stress import scenario_models as rv_sm
from riskvalidation.validation import stress as rv_vs

from ...core import text as ct
from ...io import nfci
from . import params as P
from . import satellites as sat

T = P.text
VAR_MODEL_ID = "c18-var-conditional-forecast"
GAR_MODEL_ID = "c18-growth-at-risk"
VAR_LAGS = 1
BVAR_MODEL_ID = "c18-bvar-minnesota"
#: the Minnesota BVAR's named conventions: the overall tightness (0.2, the value Karlsson 2012 reports for Litterman's defaults), the multiple of it
#: that sets the sum-of-coefficients dummies (10 lambda, Banbura, Giannone and Reichlin 2008, a loose prior), and the prior mean of the first own lag
#: per variable of the system [real GDP growth, unemployment rate, the linked loss rate]: a white-noise prior for the growth rate and a random walk
#: for the two persistent series. The cross-variable tightness theta is the engine's fixed 1 (its dummy-observation form admits no other), so it is
#: stated, not chosen.
BVAR_LAMBDA = 0.2
BVAR_SUM_COEF_MULTIPLE = 10.0
BVAR_DELTA = (0.0, 1.0, 1.0)
BVAR_THETA = 1.0
GAR_HORIZON = 4
GAR_TAUS = (0.05, 0.25, 0.5, 0.75, 0.95)
GAR_REGRESSORS = ("real_gdp_growth", "financial_conditions")
GAR_STAND_IN_REGRESSORS = ("real_gdp_growth", "term_spread")
#: the engine clips the degrees of freedom of the skewed t to [0.5, 1000] (the distance is flat above the bound on near-normal quantiles)
NU_UPPER_BOUND = 1000.0
#: the sign each coefficient of the VAR rate equation is expected to carry, declared before the fit: the loss rate persists, a lower
#: growth and a higher unemployment last quarter raise it (the lagged terms only; the same-quarter effect runs through the covariance)
VAR_EXPECTED_SIGN = {"intercept": "none", "ar_1": "positive", "real_gdp_growth_lag1": "negative", "unemployment_rate_lag1": "positive"}
#: the sign each coefficient of the growth-at-risk quantile regression is expected to carry at every quantile, declared before the fit:
#: growth persists, tighter financial conditions (a higher index) go with lower growth ahead, and a steeper curve (a higher spread, the
#: stand-in's variable) with higher growth ahead
GAR_EXPECTED_SIGN = {"intercept": "none", "real_gdp_growth": "positive", "financial_conditions": "negative", "term_spread": "positive"}


@dataclass(frozen=True)
class Window:
    window_id: str
    fit_end: str
    start: str
    end: str
    label: dict[str, str]


WINDOWS = (
    Window("gfc-2008-09", "2007-12-31", P.GFC_START, P.GFC_END,
           T("Global financial crisis, 2008 Q1 to 2009 Q4, fitted to 2007 Q4", "Crisis financiera global, 2008 T1 a 2009 T4, ajustada hasta 2007 T4")),
    Window("pandemic-2020", P.FIT_END, P.BACKCAST_START, P.BACKCAST_END,
           T("Pandemic window, 2020 Q1 to 2025 Q4, fitted to 2019 Q4", "Ventana de la pandemia, 2020 T1 a 2025 T4, ajustada hasta 2019 T4")),
)


def _check_window(quarters: list[str] | tuple[str, ...], win: Window) -> tuple[int, int, int]:
    """The indices of the fit end, the first and the last quarter of the episode; a fit that reaches the episode is refused."""
    for q in (win.fit_end, win.start, win.end):
        if q not in quarters:
            raise ValueError(f"{win.window_id}: the quarter {q} is not in the data")
    i_fit, i0, i1 = quarters.index(win.fit_end), quarters.index(win.start), quarters.index(win.end)
    if i_fit >= i0:
        raise ValueError(f"{win.window_id}: the fit ends {win.fit_end}, not before the episode starts {win.start} (the train span would see the episode)")
    if i0 != i_fit + 1:
        raise ValueError(f"{win.window_id}: the episode must start the quarter after the fit ends ({win.fit_end} to {win.start})")
    return i_fit, i0, i1


def _peak_metrics(pred: np.ndarray, real: np.ndarray, qs: list[str], fit_end: str, model_id: str, loan: str) -> dict[str, Any]:
    test = rv_vs.satellite_backcast(pred, real, qs, fit_end, model_id=model_id, segment=loan)
    ip, ir = int(np.argmax(pred)), int(np.argmax(real))
    return {"rmse": float(np.sqrt(np.mean((pred - real) ** 2))), "peak_predicted": float(pred[ip]), "peak_predicted_quarter": qs[ip],
            "peak_realised": float(real[ir]), "peak_realised_quarter": qs[ir], "peak_timing_error_quarters": ip - ir,
            "peak_ratio": None if test.extras.get("peak_ratio") is None else float(test.extras["peak_ratio"]), "light": test.light.value}


def ols_backcast(s: sat.Satellite, win: Window) -> np.ndarray:
    """The OLS satellite refitted on the train span of the window and fed the realised regressors of the episode."""
    qs = list(s.quarters)
    i_fit, i0, i1 = _check_window(qs, win)
    first = P.FED_TYPES[s.loan_type][2]
    fit = rv_sat.fit_satellite(s.rates, s.x, P.REGRESSORS, P.LAGS, P.AR_ORDER, P.FED_TYPES[s.loan_type][1], qs, first, win.fit_end)
    last = rv_sat.link(fit.link, np.array([s.rates[i_fit]]))
    hist = s.x[i_fit - max(fit.lags) + 1: i_fit + 1]
    return np.asarray(rv_sat.project_scenario(fit, last, hist, s.x[i0: i1 + 1]).rates, dtype=float)


def var_backcast(s: sat.Satellite, win: Window) -> dict[str, Any]:
    """The VAR(1) of growth, unemployment and the linked loss rate on the train span, and its conditional forecast of the episode."""
    qs = list(s.quarters)
    i_fit, i0, i1 = _check_window(qs, win)
    link_name = P.FED_TYPES[s.loan_type][1]
    i_first = qs.index(P.FED_TYPES[s.loan_type][2])
    z_all = rv_sat.link(link_name, s.rates[i_first: i_fit + 1])
    y = np.column_stack([s.x[i_first: i_fit + 1, 0], s.x[i_first: i_fit + 1, 1], z_all])
    fit = rv_sm.fit_var(y, VAR_LAGS)
    # the scenario is its real GDP growth path; unemployment and the loss rate respond through the system (the stress-testing use of a conditional forecast)
    out = rv_sm.var_conditional_forecast(fit, y[-VAR_LAGS:], s.x[i0: i1 + 1, :1], [0])
    pred = np.asarray(rv_sat.inverse_link(link_name, out[:, 2]), dtype=float)
    # with BOTH macro paths given the conditional forecast is the OLS satellite's own regression (partitioned regression: the Gaussian
    # conditional mean on the OLS residual covariance reproduces it), so that form adds no model; the gap is the check that says so
    both = rv_sm.var_conditional_forecast(fit, y[-VAR_LAGS:], s.x[i0: i1 + 1], [0, 1])
    full = np.asarray(rv_sat.inverse_link(link_name, both[:, 2]), dtype=float)
    real = s.rates[i0: i1 + 1]
    if np.any(~np.isfinite(real)):
        raise ValueError(f"{s.loan_type}: the Board's table has a missing quarter in {win.start} to {win.end}; a missing quarter is never filled")
    # the classical errors of the rate equation (the engine's fit returns the point estimates and the residual covariance only)
    x = np.column_stack([np.ones(y.shape[0] - VAR_LAGS), y[:-VAR_LAGS]])
    cov = float(fit.sigma[2, 2]) * np.linalg.inv(x.T @ x)
    est = [float(fit.intercept[2]), float(fit.coefficients[0][2, 2]), float(fit.coefficients[0][2, 0]), float(fit.coefficients[0][2, 1])]
    se = [float(np.sqrt(cov[0, 0])), float(np.sqrt(cov[3, 3])), float(np.sqrt(cov[1, 1])), float(np.sqrt(cov[2, 2]))]
    names = ["intercept", "ar_1", "real_gdp_growth_lag1", "unemployment_rate_lag1"]
    sign = rv_vs.sensitivity_monotonicity(est, [VAR_EXPECTED_SIGN[n] for n in names], model_id=VAR_MODEL_ID, segment=s.loan_type)
    ols = ols_backcast(s, win)
    quarters = qs[i0: i1 + 1]
    m_var = _peak_metrics(pred, real, quarters, win.fit_end, VAR_MODEL_ID, s.loan_type)
    m_ols = _peak_metrics(ols, real, quarters, win.fit_end, sat.MODEL_ID, s.loan_type)
    ratio = m_var["rmse"] / m_ols["rmse"]
    gap = float(np.max(np.abs(full - ols)))
    return {"fed_loan_type": s.loan_type, "series_id": s.series_id, "link": link_name,
            "fit_window": {"start": qs[i_first], "end": win.fit_end}, "n_obs": int(y.shape[0] - VAR_LAGS),
            "coefficients": [{"name": n, "estimate": e, "std_error": d, "expected_sign": VAR_EXPECTED_SIGN[n]} for n, e, d in zip(names, est, se, strict=True)],
            "sign_check": {"wrong_signs": int(sign.statistic), "offending": [names[i] for i in sign.extras["offending_indices"]], "light": sign.light.value},
            "conditioned_on": ["real_gdp_growth"], "full_conditioning_gap_to_ols": gap,
            "quarters": [{"quarter_end": q, "var": float(a), "ols": float(b), "realised": float(c), "unemployment_var": float(d), "unemployment_realised": float(e)}
                         for q, a, b, c, d, e in zip(quarters, pred, ols, real, out[:, 1], s.x[i0: i1 + 1, 1], strict=True)],
            "metrics": {"var": m_var, "ols": m_ols, "rmse_ratio_var_over_ols": float(ratio)},
            "closer": "var" if ratio < 1.0 else "ols" if ratio > 1.0 else "tie"}


def bvar_conventions() -> dict[str, Any]:
    """The conventions of the Minnesota BVAR, each with its label and basis, and the posterior degrees-of-freedom convention the engine states."""
    def conv(en: str, es: str, **extra: Any) -> dict[str, Any]:
        return {**extra, "label": "convention", "basis": T(en, es)}

    return {
        "lambda": conv("The overall tightness of the Minnesota prior: 0.2, the value reported for Litterman's defaults (Karlsson 2012). A smaller value pulls the "
                       "coefficients toward the prior mean, a larger one toward the OLS fit.",
                       "La estrechez global de la distribución a priori de Minnesota: 0,2, el valor que se reporta para los valores por defecto de Litterman (Karlsson 2012). Un valor menor lleva "
                       "los coeficientes hacia la media a priori, uno mayor hacia el ajuste MCO.", value=BVAR_LAMBDA),
        "cross_variable_tightness": conv("The tightness of the other variables' lags relative to a variable's own, theta: fixed at 1 by the engine's dummy-observation form "
                                         "(a single tightness for every coefficient), so the equation-by-equation variant of Litterman is not available.",
                                         "La estrechez de los rezagos de las otras variables respecto de los propios, theta: fijada en 1 por la forma de observaciones ficticias del motor "
                                         "(una sola estrechez para todos los coeficientes), de modo que la variante ecuación por ecuación de Litterman no está disponible.",
                                         value=BVAR_THETA),
        "sum_of_coefficients": conv("The sum-of-coefficients dummy observations (Banbura, Giannone and Reichlin 2008) with a tightness of 10 lambda, a loose prior that the sum of "
                                    "each variable's own-lag coefficients is near the prior mean; the sample means of the train span enter the dummies.",
                                    "Las observaciones ficticias de suma de coeficientes (Banbura, Giannone y Reichlin 2008) con una estrechez de 10 lambda, una condición a priori laxa de que la suma "
                                    "de los coeficientes de los rezagos propios de cada variable queda cerca de la media a priori; las medias muestrales del tramo de ajuste entran en las observaciones.",
                                    tau=BVAR_SUM_COEF_MULTIPLE * BVAR_LAMBDA, multiple_of_lambda=BVAR_SUM_COEF_MULTIPLE),
        "delta": conv("The prior mean of the first own lag per variable, in the order real GDP growth, unemployment rate, linked loss rate: 0 (white noise) for the growth rate, "
                      "1 (a random walk) for the two persistent series.",
                      "La media a priori del primer rezago propio por variable, en el orden crecimiento del PIB real, tasa de desempleo, tasa de pérdida transformada: 0 "
                      "(ruido blanco) para el crecimiento, 1 (un paseo aleatorio) para las dos series persistentes.", values=[float(v) for v in BVAR_DELTA]),
        "degrees_of_freedom": conv(
            "The posterior of the residual covariance is inverse Wishart with T + T_d + 2 - k degrees of freedom (T the rows of the train span, T_d the dummy rows, k the "
            "regressors of an equation) under the convention of SciPy's invwishart, so its mean, the covariance the conditional forecast uses, is the scale over that figure less "
            "n + 1 (n the variables). Karlsson's proper-prior form has 2 degrees of freedom fewer; the coefficients are the same in both.",
            "El posterior de la covarianza residual es Wishart inversa con T + T_d + 2 - k grados de libertad (T las filas del tramo de ajuste, T_d las filas ficticias, k los "
            "regresores de una ecuación) bajo la convención de invwishart de SciPy, de modo que su media, la covarianza que usa el pronóstico condicional, es la escala dividida por esa "
            "cifra menos n + 1 (n las variables). La forma a priori propia de Karlsson tiene 2 grados de libertad menos; los coeficientes son los mismos en ambas.",
            statement=T("degrees of freedom T + T_d + 2 - k; mean degrees of freedom T + T_d + 2 - k - n - 1",
                        "grados de libertad T + T_d + 2 - k; grados de libertad de la media T + T_d + 2 - k - n - 1")),
    }


def bvar_backcast(s: sat.Satellite, win: Window, var_row: dict[str, Any], lam: float = BVAR_LAMBDA,
                  sum_coef_multiple: float | None = BVAR_SUM_COEF_MULTIPLE) -> dict[str, Any]:
    """The Minnesota BVAR of the same system on the same train span as the VAR (``var_row``), and its conditional forecast of the same episode given the
    realised real GDP growth path. A posterior the engine refuses is reported ``not-fitted`` with the engine's message, never filled."""
    qs = list(s.quarters)
    i_fit, i0, i1 = _check_window(qs, win)
    link_name = P.FED_TYPES[s.loan_type][1]
    i_first = qs.index(P.FED_TYPES[s.loan_type][2])
    y = np.column_stack([s.x[i_first: i_fit + 1, 0], s.x[i_first: i_fit + 1, 1], rv_sat.link(link_name, s.rates[i_first: i_fit + 1])])
    base = {"fed_loan_type": s.loan_type, "series_id": s.series_id, "link": link_name, "fit_window": dict(var_row["fit_window"]), "n_obs": int(var_row["n_obs"])}
    tau = None if sum_coef_multiple is None else sum_coef_multiple * lam
    try:
        post = rv_sm.bvar_posterior(y, VAR_LAGS, lam, delta=list(BVAR_DELTA), sum_coef_tau=tau)
        fit = post.var_fit()
    except (ValueError, np.linalg.LinAlgError) as exc:
        return {**base, "status": "not-fitted", "reason": f"{type(exc).__name__}: {exc}", "posterior": None, "coefficients": [], "sign_check": None, "quarters": [],
                "metrics": None, "closer": None}
    n_vars = y.shape[1]
    out = rv_sm.var_conditional_forecast(fit, y[-VAR_LAGS:], s.x[i0: i1 + 1, :1], [0])
    pred = np.asarray(rv_sat.inverse_link(link_name, out[:, 2]), dtype=float)
    real = s.rates[i0: i1 + 1]
    quarters = qs[i0: i1 + 1]
    m_bvar = _peak_metrics(pred, real, quarters, win.fit_end, BVAR_MODEL_ID, s.loan_type)
    names = ["intercept", "ar_1", "real_gdp_growth_lag1", "unemployment_rate_lag1"]
    est = [float(fit.intercept[2]), float(fit.coefficients[0][2, 2]), float(fit.coefficients[0][2, 0]), float(fit.coefficients[0][2, 1])]
    sign = rv_vs.sensitivity_monotonicity(est, [VAR_EXPECTED_SIGN[n] for n in names], model_id=BVAR_MODEL_ID, segment=s.loan_type)
    rmse = {"bvar": m_bvar["rmse"], "var": var_row["metrics"]["var"]["rmse"], "ols": var_row["metrics"]["ols"]["rmse"]}
    ordered = sorted(rmse.items(), key=lambda kv: kv[1])
    closer = ordered[0][0] if ordered[0][1] < ordered[1][1] else "tie"
    dof = float(post.dof)
    return {**base, "status": "fitted", "reason": None,
            "posterior": {"degrees_of_freedom": dof, "n_rows": int(post.n_rows), "n_dummy": int(post.n_dummy), "mean_degrees_of_freedom": dof - n_vars - 1.0, "proper": bool(dof - n_vars - 1.0 > 0.0)},
            "coefficients": [{"name": n, "estimate": e, "expected_sign": VAR_EXPECTED_SIGN[n]} for n, e in zip(names, est, strict=True)],
            "sign_check": {"wrong_signs": int(sign.statistic), "offending": [names[i] for i in sign.extras["offending_indices"]], "light": sign.light.value},
            "quarters": [{"quarter_end": q, "bvar": float(a), "realised": float(b)} for q, a, b in zip(quarters, pred, real, strict=True)],
            "metrics": {"bvar": m_bvar, "rmse_ratio_bvar_over_var": float(rmse["bvar"] / rmse["var"]), "rmse_ratio_bvar_over_ols": float(rmse["bvar"] / rmse["ols"])},
            "closer": closer}


def build_bvar(sats: dict[str, sat.Satellite], var_by_window: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """The BVAR back-cast of every window and loan type, each beside the VAR row of the same window and loan type (``var_by_window``: for the
    synthetic tests one row per window; for the bake the per window list of rows is read by loan type)."""
    windows = []
    for win in WINDOWS:
        rows = []
        for s in sats.values():
            src = var_by_window[win.window_id]
            var_row = src if isinstance(src, dict) else next(r for r in src if r["fed_loan_type"] == s.loan_type)
            rows.append(bvar_backcast(s, win, var_row))
        windows.append({"window_id": win.window_id, "label": win.label, "fit_end": win.fit_end, "start": win.start, "end": win.end, "per_loan_type": rows})
    summary = []
    for w in windows:
        fitted = [r for r in w["per_loan_type"] if r["status"] == "fitted"]
        summary.append({"window_id": w["window_id"], "loan_types": len(w["per_loan_type"]), "fitted": len(fitted),
                        "bvar_closer_than_var": sum(1 for r in fitted if r["metrics"]["rmse_ratio_bvar_over_var"] < 1.0),
                        "bvar_closer_than_ols": sum(1 for r in fitted if r["metrics"]["rmse_ratio_bvar_over_ols"] < 1.0),
                        "sign_checks_red": sum(1 for r in fitted if r["sign_check"]["light"] != "green")})
    return {"lags": VAR_LAGS, "variables": ["real_gdp_growth", "unemployment_rate", "linked_loss_rate"], "conditions_on": ["real_gdp_growth"],
            "conventions": bvar_conventions(), "windows": windows, "summary": summary}



def _pinball(y: np.ndarray, q: np.ndarray, tau: float) -> float:
    d = y - q
    return float(np.mean(np.where(d >= 0.0, tau * d, (tau - 1.0) * d)))


def with_financial_conditions(history: pd.DataFrame, quarterly: pd.DataFrame) -> pd.DataFrame:
    """The history with the quarterly index beside it; a quarter of the history without the index is refused, never filled."""
    have = dict(zip(quarterly["quarter_end"], quarterly["value"], strict=True))
    absent = [q for q in history["quarter_end"] if q not in have]
    if absent:
        raise ValueError(f"the financial conditions index has no complete quarter for {absent[0]} ({len(absent)} quarters of the history): a missing quarter is never filled")
    out = history.copy()
    out["financial_conditions"] = [float(have[q]) for q in out["quarter_end"]]
    return out


def skewed_t_record(quantiles: np.ndarray, taus: tuple[float, ...]) -> dict[str, Any]:
    """The skewed t fitted to the conditional quantiles of the first origin with the engine's fit; a fit the engine cannot make stays ``not-fitted``
    with its reason, and a degrees-of-freedom search that ends at the engine's upper bound (a near-normal shape) says so."""
    try:
        st = rv_sm.fit_skewed_t_to_quantiles(quantiles, taus)
    except (ValueError, OverflowError) as exc:
        return {"status": "not-fitted", "reason": f"{type(exc).__name__}: {exc}"}
    return {"status": "fitted", "mu": float(st.mu), "sigma": float(st.sigma), "alpha": float(st.alpha), "nu": float(st.nu), "distance": float(st.distance),
            "nu_at_upper_bound": bool(st.nu >= NU_UPPER_BOUND * (1.0 - 1e-6))}


def gar_window(history: pd.DataFrame, win: Window, taus: tuple[float, ...] = GAR_TAUS, horizon: int = GAR_HORIZON, variable: str = "financial_conditions") -> dict[str, Any]:
    """The quantile regressions on the train span of the window, and the rolling origins of the episode scored beside the unconditional quantiles.
    ``variable`` is the financial-conditions regressor: the index of the paper (``financial_conditions``, the history's column of that name) or the
    term spread that stood in for it (``term_spread``, the 10-year yield less the prime rate)."""
    if variable not in ("financial_conditions", "term_spread"):
        raise ValueError(f"unknown growth-at-risk variable {variable!r}")
    h = history.reset_index(drop=True)
    qs = list(h["quarter_end"])
    i_fit, _i0, i1 = _check_window(qs, win)
    growth = h["real_gdp_growth"].to_numpy(dtype=float)
    cond = h["financial_conditions"].to_numpy(dtype=float) if variable == "financial_conditions" else (h["treasury_10y"] - h["prime_rate"]).to_numpy(dtype=float)
    x_all = np.column_stack([np.ones(len(qs)), growth, cond])

    def realised(t: int) -> float:
        return float(np.mean(growth[t + 1: t + horizon + 1]))

    train = np.arange(0, i_fit - horizon + 1)            # the target of the last train origin ends at the fit end, never after it
    y_tr = np.array([realised(int(t)) for t in train])
    beta = rv_sm.gar_quantile_regressions(y_tr, x_all[train], taus)
    names = ["intercept", "real_gdp_growth", variable]
    coefs = []
    for tau, b in zip(taus, beta, strict=True):
        sign = rv_vs.sensitivity_monotonicity(list(b), [GAR_EXPECTED_SIGN[n] for n in names], model_id=GAR_MODEL_ID, segment=f"tau-{tau:g}")
        coefs.append({"tau": float(tau), "terms": [{"name": n, "estimate": float(v), "expected_sign": GAR_EXPECTED_SIGN[n]} for n, v in zip(names, b, strict=True)],
                      "sign_check": {"wrong_signs": int(sign.statistic), "offending": [names[i] for i in sign.extras["offending_indices"]], "light": sign.light.value}})
    # the unconditional quantile is the quantile regression on a constant alone (the engine's estimator, not a restated one)
    uncond = rv_sm.gar_quantile_regressions(y_tr, np.ones((y_tr.size, 1)), taus)[:, 0]
    origins = list(range(i_fit, i1 - horizon + 1))
    rows, crossed = [], 0
    for t in origins:
        raw = x_all[t] @ beta.T
        q = np.sort(raw)                                   # rearrangement: crossing quantiles are sorted, and counted
        crossed += int(np.any(np.diff(raw) < 0.0))
        rows.append({"origin": qs[t], "target_end": qs[t + horizon], "realised": realised(t), "quantiles": [float(v) for v in q]})
    y_o = np.array([r["realised"] for r in rows])
    q_o = np.array([r["quantiles"] for r in rows])
    cov, pin = [], []
    for k, tau in enumerate(taus):
        hits = int(np.sum(y_o < q_o[:, k]))
        cov.append({"tau": float(tau), "hits": hits, "n": len(rows), "rate": hits / len(rows)})
        c, u = _pinball(y_o, q_o[:, k], tau), _pinball(y_o, np.full(len(rows), uncond[k]), tau)
        pin.append({"tau": float(tau), "conditional": c, "unconditional": u, "ratio": c / u})
    skew = skewed_t_record(np.array(rows[0]["quantiles"]), taus)
    return {"window_id": win.window_id, "variable": variable, "fit_end": win.fit_end,
            "train_origins": {"first": qs[int(train[0])], "last": qs[int(train[-1])], "n": int(train.size)},
            "coefficients": coefs, "unconditional_quantiles": [float(v) for v in uncond], "origins": rows, "coverage": cov, "pinball": pin,
            "mean_pinball_ratio": float(np.mean([p["ratio"] for p in pin])), "crossing_origins": crossed, "skewed_t_at_first_origin": skew,
            "first_origin": {"origin": rows[0]["origin"], "realised": rows[0]["realised"], "growth_at_risk_5": rows[0]["quantiles"][0],
                             "below_growth_at_risk": bool(rows[0]["realised"] < rows[0]["quantiles"][0])}}


FC_NAME = T("Chicago Fed National Financial Conditions Index", "Índice Nacional de Condiciones Financieras de la Fed de Chicago")
FC_AGGREGATION = T(
    "The weekly index is averaged within each quarter, each week counted in the quarter of the Friday that ends it (the aggregation of Adrian, Boyarchenko and "
    "Giannone, 2019, which follows the convention of the Federal Reserve Economic Data service); a quarter is used only when the file holds every Friday of it "
    "(12 to 14 weeks), so a quarter never reads a week after its own end and the quarters at the two ends of the file that it does not cover are left out, never "
    "averaged over the weeks that are there.",
    "El índice semanal se promedia dentro de cada trimestre, y cada semana cuenta en el trimestre del viernes que la termina (la agregación de Adrian, Boyarchenko "
    "y Giannone, 2019, que sigue la convención del servicio Federal Reserve Economic Data); un trimestre se usa solo cuando el archivo trae todos sus viernes "
    "(de 12 a 14 semanas), de modo que un trimestre nunca lee una semana posterior a su propio fin y los trimestres de los dos extremos del archivo que este no "
    "cubre se dejan fuera, nunca promediados sobre las semanas que hay.")
FC_VINTAGE = T(
    "A current-vintage series, not a real-time one: the publisher revises the history of the index from week to week by small amounts, so the file is pinned by its "
    "retrieval date and its SHA-256, and a later retrieval can differ in the last digits.",
    "Una serie de la vintage vigente, no en tiempo real: el publicador revisa el historial del índice de una semana a otra en montos pequeños, de modo que el archivo "
    "queda fijado por su fecha de recuperación y su SHA-256, y una recuperación posterior puede diferir en los últimos dígitos.")


def financial_conditions_block(history: pd.DataFrame, series: nfci.Quarterly, retrieved: str) -> dict[str, Any]:
    """The quarterly averages the rung reads, committed with the licence class's limits: quarterly aggregates and no weekly row (derived-only)."""
    table = series.table.set_index("quarter_end")
    qs = list(history["quarter_end"])
    absent = [q for q in qs if q not in table.index]
    if absent:
        raise ValueError(f"the financial conditions index has no complete quarter for {absent[0]}: a missing quarter is never filled")
    return {"source": nfci.SOURCE_ID, "source_class": "derived-only", "name": FC_NAME, "retrieved": retrieved, "sha256": series.sha256, "bytes": series.bytes,
            "aggregation": FC_AGGREGATION, "vintage": FC_VINTAGE,
            "first_quarter": qs[0], "last_quarter": qs[-1], "incomplete_quarters_dropped": [dict(d) for d in series.dropped],
            "quarters": [{"quarter_end": q, "value": float(table.loc[q, "value"]), "weeks": int(table.loc[q, "weeks"])} for q in qs]}


# ------------------------------------------------------------------------------------------------ the details of the two model records


def _signs_text(var_rows: list[dict[str, Any]], gar: list[dict[str, Any]]) -> tuple[int, int]:
    return sum(r["sign_check"]["wrong_signs"] for r in var_rows), sum(c["sign_check"]["wrong_signs"] for g in gar for c in g["coefficients"])


def build(sats: dict[str, sat.Satellite], history: pd.DataFrame, series: nfci.Quarterly, retrieved: str) -> dict[str, Any]:
    """Everything both rungs add to the models document: the per window and loan type VAR back-cast, the growth-at-risk rolling origins on the
    financial conditions index (the term spread's run beside it, labelled), the verdicts as counts of the measured values, and the acceptance
    criterion of the plan stated against them. ``series`` is the quarterly index read from the data root and ``retrieved`` the date of its file."""
    fc = financial_conditions_block(history, series, retrieved)
    history = with_financial_conditions(history, series.table)
    var_windows, gar_windows = [], []
    for win in WINDOWS:
        rows = [var_backcast(s, win) for s in sats.values()]
        var_windows.append({"window_id": win.window_id, "label": win.label, "fit_end": win.fit_end, "start": win.start, "end": win.end, "per_loan_type": rows})
        gar_windows.append({**gar_window(history, win), "stand_in": gar_window(history, win, variable="term_spread")})
    summary = []
    for w in var_windows:
        n = len(w["per_loan_type"])
        wins = sum(1 for r in w["per_loan_type"] if r["closer"] == "var")
        summary.append({"window_id": w["window_id"], "loan_types": n, "var_closer": wins, "ols_closer": n - wins,
                        "sign_checks_red": sum(1 for r in w["per_loan_type"] if r["sign_check"]["light"] != "green")})
    gar_summary = [{"window_id": g["window_id"], "origins": len(g["origins"]), "mean_pinball_ratio": g["mean_pinball_ratio"],
                    "better_than_unconditional": bool(g["mean_pinball_ratio"] < 1.0), "first_origin_realised_below_5": g["first_origin"]["below_growth_at_risk"],
                    "stand_in_mean_pinball_ratio": g["stand_in"]["mean_pinball_ratio"]}
                   for g in gar_windows]
    leak_free = all(r["metrics"][k]["light"] != "error" for w in var_windows for r in w["per_loan_type"] for k in ("var", "ols"))
    complete = all(len(w["per_loan_type"]) == len(P.FED_TYPES) for w in var_windows) and len(gar_windows) == len(WINDOWS)
    wrong_var, wrong_gar = _signs_text([r for w in var_windows for r in w["per_loan_type"]], gar_windows)
    n_var = sum(len(w["per_loan_type"]) for w in var_windows)
    n_gar = sum(len(g["coefficients"]) for g in gar_windows)
    bvar = build_bvar(sats, {w["window_id"]: w["per_loan_type"] for w in var_windows})
    return {
        "tier": "sota", "bvar": bvar, "var": {"lags": VAR_LAGS, "variables": ["real_gdp_growth", "unemployment_rate", "linked_loss_rate"], "windows": var_windows, "summary": summary},
        "growth_at_risk": {"horizon_quarters": GAR_HORIZON, "taus": [float(t) for t in GAR_TAUS], "regressors": list(GAR_REGRESSORS),
                           "stand_in_regressors": list(GAR_STAND_IN_REGRESSORS), "financial_conditions": fc, "windows": gar_windows, "summary": gar_summary},
        "acceptance": {"leak_free": leak_free, "complete": complete, "sign_checks_reported": True, "var_wrong_signs": wrong_var, "var_sign_checks": n_var,
                       "gar_wrong_signs": wrong_gar, "gar_sign_checks": n_gar,
                       "met": bool(leak_free and complete)},
    }


def gar_finding(block: dict[str, Any]) -> dict[str, str]:
    """The finding on growth at risk in words, from the measured numbers of the block (``block["growth_at_risk"]``): the pinball ratio of the rung on the
    financial conditions index and of the term spread that stood in for it, per window, with the first origin's verdict and the skewed t's status."""
    g = block["growth_at_risk"]
    out = {}
    for lang in ("en", "es"):
        parts = []
        for w, s in zip(g["windows"], g["summary"], strict=True):
            win = next(x for x in WINDOWS if x.window_id == w["window_id"])
            r, r0 = ct.number(s["mean_pinball_ratio"], 2, lang=lang), ct.number(s["stand_in_mean_pinball_ratio"], 2, lang=lang)
            first = w["first_origin"]
            st = w["skewed_t_at_first_origin"]
            if lang == "en":
                verdict = "below" if s["better_than_unconditional"] else "not below"
                below = "below" if first["below_growth_at_risk"] else "not below"
                skew = "not fitted" if st["status"] != "fitted" else "fitted, its degrees of freedom at the engine's upper bound" if st["nu_at_upper_bound"] else "fitted"
                parts.append(f"{win.label['en']}: the growth-at-risk quantiles on the Chicago Fed National Financial Conditions Index score {r} of the unconditional quantiles' pinball loss "
                             f"over {s['origins']} origins ({verdict} 1), against {r0} with the term spread that stood in for it; the growth realised after the first origin "
                             f"is {below} its 5 percent quantile, and the skewed t of that origin is {skew}")
            else:
                verdict = "bajo" if s["better_than_unconditional"] else "no bajo"
                below = "bajo" if first["below_growth_at_risk"] else "no bajo"
                skew = "no ajustada" if st["status"] != "fitted" else "ajustada, con sus grados de libertad en el límite superior del motor" if st["nu_at_upper_bound"] else "ajustada"
                parts.append(f"{win.label['es']}: los cuantiles de crecimiento en riesgo sobre el Índice Nacional de Condiciones Financieras de la Fed de Chicago puntúan {r} de la pérdida "
                             f"pinball de los cuantiles incondicionales en {s['origins']} orígenes ({verdict} 1), frente a {r0} con el diferencial de tasas que lo reemplazaba; el crecimiento "
                             f"realizado tras el primer origen está {below} su cuantil de 5 por ciento, y la t asimétrica de ese origen está {skew}")
        out[lang] = "; ".join(parts)
    return out


def statement(block: dict[str, Any]) -> dict[str, str]:
    """The verdict in words, from the measured counts (the numbers are the block's)."""
    out = {}
    for lang in ("en", "es"):
        parts = []
        for s in block["var"]["summary"]:
            win = next(w for w in WINDOWS if w.window_id == s["window_id"])
            if lang == "en":
                parts.append(f"{win.label['en']}: the VAR is closer to the realised rates than the OLS satellite for {s['var_closer']} of {s['loan_types']} loan types")
            else:
                parts.append(f"{win.label['es']}: el VAR queda más cerca de las tasas realizadas que el satélite MCO en {s['var_closer']} de {s['loan_types']} tipos de préstamo")
        parts.append(gar_finding(block)[lang])
        out[lang] = "; ".join(parts) + "."
    return out


def records(engine_version: str, block: dict[str, Any]) -> list[dict[str, Any]]:
    """The two model records the models document adds after the three it had: the details carry the measured block, the tier and the verdict."""
    def rec(mid: str, rung: str, en: str, es: str, short_en: str, short_es: str, params: dict[str, tuple[float, str]], details: dict[str, Any]) -> dict[str, Any]:
        return {"id": mid, "family": "stress", "rung": rung, "title": T(en, es), "short_title": T(short_en, short_es), "engine": "riskvalidation",
                "engine_version": engine_version, "licence": "MIT", "calibration": None, "parameters": {k: {"value": v, "unit": u} for k, (v, u) in params.items()},
                "checkpoint_sha256": None, "details": {"engine_commit": engine_version, "tier": block["tier"], **details}}

    return [
        rec(VAR_MODEL_ID, "var-conditional-forecast", "VAR conditional forecast of the net charge-off rates, back-cast through 2008 to 2009 and 2020",
            "Pronóstico condicional VAR de las tasas de castigo netas, retroproyectado por 2008 a 2009 y 2020", "VAR conditional forecast", "Pronóstico condicional VAR",
            {"lags": (float(VAR_LAGS), "lags")},
            {"var": block["var"], "acceptance": block["acceptance"], "statement": statement(block)}),
        rec(GAR_MODEL_ID, "growth-at-risk-quantile", "Growth-at-risk quantile satellite of the four-quarter real GDP growth on the Chicago Fed National Financial Conditions Index, scored on rolling origins through 2008 to 2009 and 2020",
            "Satélite de cuantiles de crecimiento en riesgo del crecimiento del PIB real a cuatro trimestres sobre el Índice Nacional de Condiciones Financieras de la Fed de Chicago, evaluado en orígenes móviles por 2008 a 2009 y 2020",
            "Growth-at-risk quantiles", "Cuantiles de crecimiento en riesgo", {"horizon": (float(GAR_HORIZON), "quarters")}, {"growth_at_risk": block["growth_at_risk"]}),
    ]


def bvar_statement(block: dict[str, Any]) -> dict[str, str]:
    """The finding on the Minnesota BVAR in words, from the measured counts of the block (``block["bvar"]``), per window, in both languages."""
    out = {}
    for lang in ("en", "es"):
        parts = []
        for s in block["bvar"]["summary"]:
            win = next(w for w in WINDOWS if w.window_id == s["window_id"])
            if lang == "en":
                parts.append(f"{win.label['en']}: the Minnesota BVAR is closer to the realised rates than the OLS VAR for {s['bvar_closer_than_var']} of {s['loan_types']} loan types "
                             f"and closer than the OLS satellite for {s['bvar_closer_than_ols']}")
            else:
                parts.append(f"{win.label['es']}: el BVAR de Minnesota queda más cerca de las tasas realizadas que el VAR MCO en {s['bvar_closer_than_var']} de {s['loan_types']} tipos de préstamo "
                             f"y más cerca que el satélite MCO en {s['bvar_closer_than_ols']}")
        out[lang] = "; ".join(parts) + "."
    return out


def bvar_records(engine_version: str, block: dict[str, Any]) -> list[dict[str, Any]]:
    """The model record of the Minnesota BVAR, added to the models document after the VAR and the growth-at-risk records: the conventions, the posterior
    degrees of freedom and the back-cast of every window and loan type, beside the VAR's."""
    params = {"lambda": {"value": BVAR_LAMBDA, "unit": "overall tightness"}, "cross_variable_tightness": {"value": BVAR_THETA, "unit": "ratio"},
              "sum_of_coefficients_tau": {"value": BVAR_SUM_COEF_MULTIPLE * BVAR_LAMBDA, "unit": "tightness"}, "lags": {"value": float(VAR_LAGS), "unit": "lags"}}
    return [{"id": BVAR_MODEL_ID, "family": "stress", "rung": "bvar-minnesota",
             "title": T("Minnesota Bayesian VAR conditional forecast of the net charge-off rates, back-cast through 2008 to 2009 and 2020, beside the OLS VAR",
                        "Pronóstico condicional del VAR bayesiano de Minnesota de las tasas de castigo netas, retroproyectado por 2008 a 2009 y 2020, junto al VAR MCO"),
             "short_title": T("Minnesota BVAR", "BVAR de Minnesota"), "engine": "riskvalidation", "engine_version": engine_version, "licence": "MIT", "calibration": None,
             "parameters": params, "checkpoint_sha256": None,
             "details": {"engine_commit": engine_version, "tier": block["tier"], "bvar": block["bvar"], "statement": bvar_statement(block)}}]
