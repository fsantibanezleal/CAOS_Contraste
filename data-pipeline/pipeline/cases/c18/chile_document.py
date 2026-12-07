"""The Chilean credit-risk satellite block of C18 as a document (variant ``chile-satellites``, contract ``c18-outputs-chile``).

``build`` reads the raw files of the data root (``chile_fetch`` wrote them; a bake without the network reads the same bytes), fits the nine equations of
``chile_params.GRID`` by OLS, reports the BIC over one to four own lags as a sensitivity, simulates the eight quarters of the base path and of the stress
path, fits the panel quantile satellite of each portfolio across the banks and writes the ``outputs``, the engine's sign-check rows, the impact and
the findings. A raw file that is missing or differs from its record makes the block absent with its reason (``chile_panel.Absent``): never a partial fit.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ...core import text as tx
from ...io import bcch, cmf
from . import chile_fetch as cf
from . import chile_fit as fit
from . import chile_panel as pan
from . import chile_params as CP
from . import params as P
from .documents import plain, rows_of

T = P.text
KIND = "chile"
VARIANT_ID = "chile-satellites"
UNITS = {"money": "CLP millions", "rate": "percent per year", "growth": "percent per quarter, unless the name says annual",
         "ratio": "decimal per quarter (change of the stock of provisions, or write-offs, over the loans of the previous quarter-end)",
         "dates": "ISO date; quarters as the date of the quarter end"}


def n(x: Any) -> float | None:
    """A float, or None where the value is missing (NaN): nothing is filled."""
    if x is None:
        return None
    v = float(x)
    return None if math.isnan(v) else v


def arr(x: Any) -> list[float | None]:
    return [n(v) for v in np.asarray(x, dtype=float).tolist()]


def bi(fn: Any) -> dict[str, str]:
    """A bilingual text from a function of the language."""
    return T(fn("en"), fn("es"))


def num(x: float, d: int, lang: str) -> str:
    return tx.number(x, d, lang=lang)


def pct(x: float, d: int, lang: str) -> str:
    return tx.percent(x, d, lang=lang)


@dataclass
class Result:
    outputs: dict[str, Any]
    tests: list[dict[str, Any]]
    impact: dict[str, Any]
    findings: list[dict[str, Any]]
    model: list[dict[str, Any]]
    provenance: dict[str, list[dict[str, Any]]]
    values: dict[str, float]


# ------------------------------------------------------------------------------------------------ the pieces


def equation_block(panel: pan.Panel, eq: fit.Equation, tests: list[Any]) -> dict[str, Any]:
    spec = CP.GRID[eq.var][eq.port]
    sign = fit.sign_test(eq)
    tests.append(sign)
    signs = fit.expected_signs(eq)
    hold = fit.holdout(panel, eq.var, eq.port)
    return {
        "equation_id": eq.key, "variable": eq.var, "portfolio": eq.port, "table": spec["table"],
        "dependent": CP.FINANCIAL[eq.var], "regressors": [r for r in spec["regressors"]], "omitted": list(spec["omitted"]),
        "sample": {"first_quarter": eq.first, "last_quarter": eq.last, "n_obs": eq.n_obs},
        "r_squared": n(eq.r_squared), "residual_sd": float(eq.sigma),
        "coefficients": [{"name": nm, "estimate": float(b), "std_error": float(s), "expected_sign": sg}
                         for nm, b, s, sg in zip(eq.names, eq.estimate, eq.std_error, signs, strict=True)],
        "sign_check": {"wrong_signs": int(sign.statistic), "offending": [eq.names[i] for i in sign.extras["offending_indices"]], "light": sign.light.value},
        "bic_by_own_lag": fit.bic_sensitivity(panel, eq.var, eq.port),
        "holdout": hold,
    }


def series_table(data_root: Path | str, panel: pan.Panel) -> list[dict[str, Any]]:
    """Every BDE series of the block with its code, unit and the span it served."""
    folder = Path(data_root) / "raw" / CP.BDE_FOLDER
    rows = []
    for role, (code, freq, unit, title) in CP.BDE_SERIES.items():
        s = bcch.parse_series((folder / cf.bde_file(code)).read_bytes())
        v = s.values()
        days = sorted(v)
        rows.append({"role": role, "source": "bcch-bde", "code": code, "frequency": freq, "unit": unit, "title": title, "first_observation": days[0],
                     "last_observation": days[-1], "n_observations": len(days), "n_missing": len(s.missing())})
    return rows


def cmf_accounts() -> list[dict[str, Any]]:
    rows = []
    for item in ("loans", "stock", "writeoffs", "expense"):
        for port in cmf.PORTFOLIOS:
            spans = [{"first_month": first, "last_month": last, "account": by[item][port]} for first, last, by in cmf.ACCOUNTS if item in by]
            rows.append({"item": item, "portfolio": port, "file": cmf.FILES[item], "spans": spans})
    return rows


def conventions() -> list[dict[str, Any]]:
    def c(name: str, value: float, unit: str, en: str, es: str) -> dict[str, Any]:
        return {"name": name, "value": float(value), "unit": unit, "label": "convention", "basis": T(en, es)}

    return [
        c("own_lag", CP.OWN_LAG, "quarters", "The own lag of every equation is one quarter; the BIC over one to four quarters is reported and never chooses.",
          "El rezago propio de cada ecuación es un trimestre; el BIC entre uno y cuatro trimestres se informa y nunca elige."),
        c("financial_cross_lag", CP.FINANCIAL_CROSS_LAG, "quarters", "The other financial variable of a grid enters one quarter lagged (the equations are recursive).",
          "La otra variable financiera de una grilla entra con un trimestre de rezago (las ecuaciones son recursivas)."),
        c("horizon", CP.HORIZON_QUARTERS, "quarters", "The projection runs eight quarters; the credit-risk figure is the provisions expense accumulated over the two years (WP 801, p. 14).",
          "La proyección corre ocho trimestres; la cifra de riesgo de crédito es el gasto en provisiones acumulado en los dos años (WP 801, p. 14)."),
        c("short_rate_step", CP.SHORT_RATE_STEP_PP, "percentage points", "The short rate rises 300 basis points at the first quarter and stays there (WP 801, pp. 2-3).",
          "La tasa corta sube 300 puntos base en el primer trimestre y se mantiene (WP 801, pp. 2-3)."),
        c("long_rate_step", CP.LONG_RATE_STEP_PP, "percentage points", "The long rate rises 100 basis points at the first quarter and stays there (WP 801, pp. 2-3).",
          "La tasa larga sube 100 puntos base en el primer trimestre y se mantiene (WP 801, pp. 2-3)."),
        c("depreciation", CP.DEPRECIATION, "share", "The peso depreciates 20 percent against the dollar at the first quarter and stays there.",
          "El peso se deprecia 20 por ciento frente al dólar en el primer trimestre y se mantiene."),
        c("panel_bootstrap_replications", CP.PANEL_BOOT, "replications", "Entities are resampled whole (Canay 2011, appendix B.5 and B.6): a heuristic interval, never an analytic one.",
          "Las entidades se remuestrean completas (Canay 2011, apéndice B.5 y B.6): un intervalo heurístico, nunca analítico."),
        c("panel_size_floor", fit.SIZE_FLOOR, "share of the system's loans", "A bank-quarter enters the panel when the bank's loans of the portfolio at the previous quarter-end are at least this share of the system's.",
          "Un banco-trimestre entra al panel cuando las colocaciones de la cartera del banco al cierre del trimestre anterior son al menos esta proporción de las del sistema."),
        c("panel_outlier_mads", CP.PANEL_OUTLIER_MADS, "median absolute deviations", "A net provisions rate beyond this many median absolute deviations of its bank's median is a reporting break: listed and kept out of the panel.",
          "Una tasa neta de provisiones más allá de este número de desviaciones absolutas medianas de la mediana de su banco es un quiebre de reporte: se lista y queda fuera del panel."),
    ]


def scenario_block(panel: pan.Panel, jump: fit.Jump, paths: dict[str, dict[str, np.ndarray]]) -> dict[str, Any]:
    h = CP.HORIZON_QUARTERS
    qs = P.next_quarters(jump.quarter, h)
    dev = fit.episode_deviations(panel, h)
    info = {
        "d_imacec_a": ("percent", T("Realised annual GDP growth of 2008 Q3 to 2010 Q2 as the deviation from 2008 Q2, added to the last observed value",
                                   "Crecimiento anual realizado del PIB de 2008 T3 a 2010 T2 como desviación respecto de 2008 T2, sumado al último valor observado")),
        "d_imacec_m": ("percent", T("Realised quarterly growth of the seasonally adjusted GDP of the same quarters as the deviation from 2008 Q2, added to the last observed value",
                                   "Crecimiento trimestral realizado del PIB desestacionalizado de los mismos trimestres como desviación respecto de 2008 T2, sumado al último valor observado")),
        "stir": ("percent per year", T("The last observed value plus 300 basis points from the first quarter, held", "El último valor observado más 300 puntos base desde el primer trimestre, mantenido")),
        "mtir": ("percent per year", T("Held at the last observed value (no shock)", "Mantenida en el último valor observado (sin choque)")),
        "ltir": ("percent per year", T("The last observed value plus 100 basis points from the first quarter, held", "El último valor observado más 100 puntos base desde el primer trimestre, mantenido")),
        "d_fx_a": ("percent", T("A 20 percent depreciation of the peso at the first quarter, held: the annual change is raised for the four quarters until its anniversary",
                                "Una depreciación de 20 por ciento del peso en el primer trimestre, mantenida: el cambio anual sube durante los cuatro trimestres hasta su aniversario")),
        "unemployment": ("percent", T("Realised change of the unemployment rate of the University of Chile survey, 2008 Q3 to 2010 Q2, from 2008 Q2, added to the last observed level",
                                      "Cambio realizado de la tasa de desocupación de la encuesta de la Universidad de Chile, 2008 T3 a 2010 T2, desde 2008 T2, sumado al último nivel observado")),
        "d_unemployment_m": ("percent", T("The quarterly percentage change of the unemployment path; zero in the base path", "El cambio porcentual trimestral de la trayectoria de desocupación; cero en la trayectoria base")),
        "d_ipv_a": ("percent", T("Held at the last observed value under both paths (no house-price shock)", "Mantenida en el último valor observado en ambas trayectorias (sin choque de precios de vivienda)")),
        "d_ipv_m": ("percent", T("Held at the last observed value under both paths (no house-price shock)", "Mantenida en el último valor observado en ambas trayectorias (sin choque de precios de vivienda)")),
    }
    order = ["d_imacec_a", "d_imacec_m", "stir", "mtir", "ltir", "d_fx_a", "unemployment", "d_unemployment_m", "d_ipv_a", "d_ipv_m"]
    return {
        "scenario_id": CP.SCENARIO_ID,
        "title": T("Chilean stress scenario after the Financial Stability Report of the Banco Central de Chile", "Escenario de estrés chileno según el Informe de Estabilidad Financiera del Banco Central de Chile"),
        "statement": T("The reading of WP 801's stress (activity of 2008-09, a 300 basis point rise of the short rate and 100 of the long rate, a 20 percent depreciation, unemployment on its "
                       "realised change) applied to the last observed values; the shape of the realised 2008 Q3 to 2010 Q2 path is put on the last observed value, as C18's United States paths are.",
                       "La lectura del estrés de WP 801 (actividad de 2008-09, alza de 300 puntos base de la tasa corta y 100 de la larga, depreciación de 20 por ciento, desocupación según su "
                       "cambio realizado) aplicada a los últimos valores observados; la forma de la trayectoria realizada de 2008 T3 a 2010 T2 se pone sobre el último valor observado, como las trayectorias de EE. UU. de C18."),
        "episode": {"reference_quarter": CP.EPISODE_REFERENCE, "first_quarter": CP.EPISODE_FIRST,
                    "quarters": [str(q) for q in dev["quarters"]],
                    "gdp_growth_annual_deviation": arr(dev["gdp_growth_a"]), "gdp_growth_quarterly_deviation": arr(dev["gdp_growth_q"]),
                    "unemployment_deviation": arr(dev["unemployment"]),
                    "unemployment_series": {"code": CP.BDE_SERIES[CP.UNEMPLOYMENT_PATH_SERIES][0], "title": CP.BDE_SERIES[CP.UNEMPLOYMENT_PATH_SERIES][3],
                                            "reason": T("The only unemployment series that spans 2008 to 2010 under one methodology: the INE series on the current methodology starts in March 2010 and the "
                                                        "earlier INE series is a different survey.",
                                                        "La única serie de desocupación que cubre 2008 a 2010 con una metodología: la serie del INE con la metodología vigente parte en marzo de 2010 y la serie "
                                                        "anterior del INE es otra encuesta.")}},
        "jump_off": {"quarter_end": jump.quarter, "last_observed": [{"name": k, "value": float(v), "observed": jump.observed[k]} for k, v in jump.values.items()]},
        "quarters": qs,
        "paths": [{"regressor": k, "unit": info[k][0], "rule": info[k][1], "base": arr(paths["base"][k]), "stress": arr(paths["stress"][k])} for k in order],
    }


def path_block(sim: dict[str, np.ndarray]) -> dict[str, Any]:
    return {"net_provisions_rate": arr(sim["prov"]), "write_off_rate": arr(sim["wo"]), "loan_growth": arr(sim["lg"]), "loans_clp_m": arr(sim["loans"]),
            "provisions_stock_clp_m": arr(sim["stock"]), "provisions_expense_clp_m": arr(sim["expense"]), "cumulative_expense_clp_m": float(np.sum(sim["expense"]))}


def projection_block(jump: fit.Jump, sims: dict[str, dict[str, dict[str, np.ndarray]]]) -> dict[str, Any]:
    h = CP.HORIZON_QUARTERS
    ports = []
    tot_b = tot_s = 0.0
    for port in CP.PORTFOLIOS:
        b, s = path_block(sims["base"][port]), path_block(sims["stress"][port])
        tot_b += b["cumulative_expense_clp_m"]
        tot_s += s["cumulative_expense_clp_m"]
        ports.append({"portfolio": port, "loans_start_clp_m": jump.loans[port], "provisions_stock_start_clp_m": jump.stock[port], "base": b, "stress": s,
                      "cumulative": {"base_clp_m": b["cumulative_expense_clp_m"], "stress_clp_m": s["cumulative_expense_clp_m"],
                                     "difference_clp_m": s["cumulative_expense_clp_m"] - b["cumulative_expense_clp_m"],
                                     "stress_over_base": s["cumulative_expense_clp_m"] / b["cumulative_expense_clp_m"] if b["cumulative_expense_clp_m"] else None,
                                     "base_over_loans": b["cumulative_expense_clp_m"] / jump.loans[port], "stress_over_loans": s["cumulative_expense_clp_m"] / jump.loans[port]}})
    loans0 = sum(jump.loans.values())
    return {"horizon_quarters": h, "quarters": P.next_quarters(jump.quarter, h), "basis": T(
        "The provisions expense of a quarter is the net provisions rate plus the write-off rate, times the loans of the previous quarter-end; the credit-risk figure is its sum "
        "over the eight quarters (WP 801, p. 14).",
        "El gasto en provisiones de un trimestre es la tasa neta de provisiones más la tasa de castigos, por las colocaciones del cierre trimestral anterior; la cifra de riesgo de "
        "crédito es su suma en los ocho trimestres (WP 801, p. 14)."),
            "portfolios": ports,
            "total": {"base_clp_m": tot_b, "stress_clp_m": tot_s, "difference_clp_m": tot_s - tot_b, "stress_over_base": tot_s / tot_b, "loans_start_clp_m": loans0,
                      "base_over_loans": tot_b / loans0, "stress_over_loans": tot_s / loans0}}


def panel_block(panel: pan.Panel, eqs: dict[str, fit.Equation], jump: fit.Jump, paths: dict[str, dict[str, np.ndarray]],
                sims: dict[str, dict[str, dict[str, np.ndarray]]]) -> list[dict[str, Any]]:
    out = []
    h = CP.HORIZON_QUARTERS
    for port in CP.PORTFOLIOS:
        eq = eqs[f"prov-{port}"]
        data = fit.bank_panel(panel, eq)
        pq, boot = fit.panel_quantile_fit(data)
        proj = {name: fit.panel_projection(pq, boot, data, paths[name]) for name in ("base", "stress")}
        # the loan weights: the banks of the panel that report the portfolio at the jump-off quarter, by their loans there
        loans_now = panel.banks[(panel.banks["portfolio"] == port) & (panel.banks["quarter_end"] == jump.quarter)].set_index("bank")["loans"]
        w = np.array([float(loans_now.get(b, 0.0) or 0.0) if not math.isnan(float(loans_now.get(b, 0.0) or 0.0)) else 0.0 for b in pq.entities])
        wsum = float(w.sum())
        weights = w / wsum if wsum > 0 else np.zeros_like(w)
        taus = list(pq.taus)
        k_mid = taus.index(0.5)

        def agg(p: Any, k: int) -> np.ndarray:
            return (weights[:, None] * p.quantiles[:, :, k]).sum(axis=0)

        def agg_band(p: Any, k: int) -> tuple[np.ndarray, np.ndarray]:
            return (weights[:, None] * p.lower[:, :, k]).sum(axis=0), (weights[:, None] * p.upper[:, :, k]).sum(axis=0)

        ols_b = float(np.sum(sims["base"][port]["prov"]))
        ols_s = float(np.sum(sims["stress"][port]["prov"]))
        lo_b, hi_b = agg_band(proj["base"], k_mid)
        lo_s, hi_s = agg_band(proj["stress"], k_mid)
        by_bank: dict[str, list[tuple[str, float]]] = {}
        for bank, q, y in zip(data.entity, data.quarters, data.y, strict=True):
            by_bank.setdefault(str(bank), []).append((str(q), float(y)))
        out.append({
            "portfolio": port, "method": "two_step", "taus": [float(t) for t in taus], "regressors": list(data.names),
            "n_banks": int(pq.n), "n_obs": int(pq.n_obs), "mean_periods": float(pq.T), "n_over_t": float(pq.n_over_t), "wide_panel": bool(pq.wide_panel),
            "converged": bool(pq.converged),
            "coefficients": [{"tau": float(t), "values": [float(v) for v in pq.coef[k]], "lower": [float(v) for v in boot.lower[k]], "upper": [float(v) for v in boot.upper[k]]}
                             for k, t in enumerate(taus)],
            "bootstrap": {"scheme": boot.scheme, "n_boot": int(boot.n_boot), "level": float(boot.level), "seed": int(boot.seed), "heuristic": bool(boot.heuristic), "label": str(boot.label)},
            "exclusions": {"below_size_floor": int(data.excluded["below_size_floor"]), "reporting_breaks": data.excluded["reporting_breaks"]},
            "banks": [{"bank": b, "quarters": [q for q, _ in rows], "net_provisions_rate": [v for _, v in rows]} for b, rows in sorted(by_bank.items())],
            "weights": [{"bank": str(b), "weight": float(x)} for b, x in zip(pq.entities, weights, strict=True)],
            "projection": {"quarters": P.next_quarters(jump.quarter, h), "crossings": int(proj["stress"].crossings + proj["base"].crossings),
                           "label": T("The loan-weighted mean of the banks' quantiles at each quantile: a heuristic aggregate, not the quantile of the system",
                                      "El promedio ponderado por colocaciones de los cuantiles de los bancos en cada cuantil: un agregado heurístico, no el cuantil del sistema"),
                           "quantiles": [{"tau": float(t), "base": arr(agg(proj["base"], k)), "stress": arr(agg(proj["stress"], k))} for k, t in enumerate(taus)],
                           "median_band": {"base_lower": arr(lo_b), "base_upper": arr(hi_b), "stress_lower": arr(lo_s), "stress_upper": arr(hi_s), "level": float(boot.level),
                                           "heuristic": bool(boot.heuristic)}},
            "baseline_rung": {"model_id": CP.MODEL_ID, "cumulative_net_provisions_rate": {"ols_base": ols_b, "ols_stress": ols_s,
                                                                                            "panel_median_base": float(np.sum(agg(proj["base"], k_mid))),
                                                                                            "panel_median_stress": float(np.sum(agg(proj["stress"], k_mid)))}},
        })
    return out


def cross_check_block(panel: pan.Panel) -> list[dict[str, Any]]:
    out = []
    for port in CP.PORTFOLIOS:
        s = panel.system[port]
        ident = (s["stock"] - s["stock"].shift(1)) + s["writeoffs"]
        ok = s["expense"].notna() & ident.notna()
        qs = [q for q, flag in zip(s.index, ok, strict=True) if flag]
        a, b = ident.loc[qs].to_numpy(dtype=float), s["expense"].loc[qs].to_numpy(dtype=float)
        out.append({"portfolio": port, "first_quarter": qs[0], "last_quarter": qs[-1], "n_quarters": len(qs), "quarters": qs, "identity_clp_m": arr(a), "reported_clp_m": arr(b),
                    "correlation": float(pd.Series(a).corr(pd.Series(b))), "mean_ratio": float(np.mean(a / b)) if np.all(b != 0) else None,
                    "reading": T("The stock identity (change of the stock plus write-offs) against the reported provisions expense: the reported expense is net of nothing the "
                                 "identity has, so they differ by additional provisions, recoveries and reclassifications; the correlation is the cross-check.",
                                 "La identidad de stock (variación del stock más castigos) contra el gasto en provisiones reportado: el gasto reportado no es neto de nada de lo que "
                                 "tiene la identidad, de modo que difieren por provisiones adicionales, recuperaciones y reclasificaciones; la correlación es la verificación cruzada.")})
    return out


# ------------------------------------------------------------------------------------------------ the findings


def findings_of(proj: dict[str, Any], eqs: list[dict[str, Any]], pq: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tot = proj["total"]
    ratio = tot["stress_over_base"]
    com = next(p for p in proj["portfolios"] if p["portfolio"] == "commercial")["cumulative"]
    con = next(p for p in proj["portfolios"] if p["portfolio"] == "consumer")["cumulative"]
    wrong = [(e["equation_id"], e["sign_check"]["offending"]) for e in eqs if e["sign_check"]["wrong_signs"] > 0]
    n_wrong = sum(e["sign_check"]["wrong_signs"] for e in eqs)
    closer = sum(1 for e in eqs if e["holdout"]["closer"] == "equation")
    crossing = sum(1 for p in pq if p["projection"]["crossings"] > 0)
    heur = [p["portfolio"] for p in pq if p["wide_panel"]]
    out = [
        {"id": "chile-stress-expense", "severity": "S3", "status": "open", "evidence": ["design:docs/design/features/c18/design.md"],
         "title": bi(lambda L: (f"Under the stress path the provisions expense of the Chilean banking system over eight quarters is CLP {num(tot['stress_clp_m'] / 1e6, 2, L)} trillion against "
                                f"{num(tot['base_clp_m'] / 1e6, 2, L)} on the base path, {pct(ratio - 1.0, 1, L)} more; the commercial portfolio rises "
                                f"{pct(com['stress_over_base'] - 1.0, 1, L)} and the consumer portfolio moves {pct(con['stress_over_base'] - 1.0, 1, L)}.") if L == "en" else
                    (f"Bajo la trayectoria de estrés el gasto en provisiones del sistema bancario chileno en ocho trimestres es CLP {num(tot['stress_clp_m'] / 1e6, 2, L)} billones frente a "
                     f"{num(tot['base_clp_m'] / 1e6, 2, L)} en la trayectoria base, {pct(ratio - 1.0, 1, L)} más; la cartera comercial sube "
                     f"{pct(com['stress_over_base'] - 1.0, 1, L)} y la cartera de consumo se mueve {pct(con['stress_over_base'] - 1.0, 1, L)}."))},
        {"id": "chile-sign-checks", "severity": "S3", "status": "open", "evidence": ["stress.sensitivity_monotonicity"],
         "title": bi(lambda L: (f"{n_wrong} of the declared coefficient signs are not met across the nine equations ({', '.join(f'{a}: {b}' for a, b in wrong) if wrong else 'none'}); a coefficient with the wrong "
                                "sign pushes its portfolio's stress figure the wrong way, and the case reports it instead of tuning it away.") if L == "en" else
                    (f"{n_wrong} de los signos de coeficiente declarados no se cumplen en las nueve ecuaciones ({', '.join(f'{a}: {b}' for a, b in wrong) if wrong else 'ninguno'}); un coeficiente con "
                     "el signo equivocado empuja la cifra de estrés de su cartera en el sentido contrario, y el caso lo informa en lugar de ajustarlo."))},
        {"id": "chile-holdout", "severity": "S4", "status": "open", "evidence": ["design:docs/design/features/c18/design.md"],
         "title": bi(lambda L: (f"On the last eight quarters, one step ahead, the equation beats the no-change prediction in {closer} of {len(eqs)} equations; the fit is a satellite for a "
                                "scenario, not a forecast.") if L == "en" else
                    (f"En los últimos ocho trimestres, un paso adelante, la ecuación supera a la predicción de no cambio en {closer} de {len(eqs)} ecuaciones; el ajuste es un satélite "
                     "para un escenario, no un pronóstico."))},
        {"id": "chile-panel-quantile", "severity": "S4", "status": "open", "evidence": ["design:docs/design/features/c18/design.md"],
         "title": bi(lambda L: (f"The panel quantile satellite fits {len(pq)} portfolios across {', '.join(str(p['n_banks']) for p in pq)} banks; its intervals are the bootstrap's"
                                f"{', heuristic for ' + ', '.join(heur) if heur else ' (no panel is wide)'}, never analytic standard errors; {crossing} portfolios' quantiles crossed before the rearrangement.") if L == "en" else
                    (f"El satélite de cuantiles de panel ajusta {len(pq)} carteras sobre {', '.join(str(p['n_banks']) for p in pq)} bancos; sus intervalos son los del remuestreo"
                     f"{', heurísticos para ' + ', '.join(heur) if heur else ' (ningún panel es ancho)'}, nunca errores estándar analíticos; los cuantiles de {crossing} carteras se cruzaron antes del reordenamiento."))},
    ]
    return out


def model_records(ev: str) -> list[dict[str, Any]]:
    def rec(mid: str, rung: str, en: str, es: str, short_en: str, short_es: str, params: dict[str, tuple[float, str]]) -> dict[str, Any]:
        return {"id": mid, "family": "stress", "rung": rung, "title": T(en, es), "short_title": T(short_en, short_es), "engine": "riskvalidation", "engine_version": ev,
                "licence": "MIT", "calibration": None, "parameters": {k: {"value": v, "unit": u} for k, (v, u) in params.items()}, "checkpoint_sha256": None}

    return [
        rec(CP.MODEL_ID, "satellite-ols-chile", "Chilean credit-risk satellites, OLS equation by equation on the CMF and BDE quarterly panel (the grids of WP 801)",
            "Satélites de riesgo de crédito chilenos, MCO ecuación por ecuación sobre el panel trimestral de la CMF y el BDE (las grillas de WP 801)", "Chilean OLS satellites",
            "Satélites chilenos MCO", {"own_lag": (float(CP.OWN_LAG), "quarters"), "horizon": (float(CP.HORIZON_QUARTERS), "quarters")}),
        rec(CP.PANEL_MODEL_ID, "panel-quantile-two-step", "Panel quantile satellite of the net provisions rate across the banks, Canay's two-step estimator, bootstrap intervals",
            "Satélite de cuantiles de panel de la tasa neta de provisiones entre los bancos, estimador en dos pasos de Canay, intervalos por remuestreo", "Panel quantile satellite",
            "Satélite de cuantiles de panel", {"bootstrap_replications": (float(CP.PANEL_BOOT), "replications"), "quantiles": (float(len(CP.PANEL_TAUS)), "quantiles")}),
    ]


# ------------------------------------------------------------------------------------------------ the block


def build(data_root: Path | str, engine_version: str) -> Result:
    """The block from the raw files; ``chile_panel.Absent`` where a file is missing or changed, ``fit.NotFitted`` where a design is unusable."""
    prov = cf.load_provenance(data_root)
    panel = pan.build(data_root)
    tests: list[Any] = []
    eqs = {}
    blocks = []
    for var, port in CP.EQUATIONS:
        eq = fit.fit_equation(panel, var, port)
        eqs[eq.key] = eq
        blocks.append(equation_block(panel, eq, tests))
    jump = fit.jump_off(panel)
    paths = fit.scenario_paths(panel, jump)
    sims = {name: fit.simulate(eqs, jump, paths[name]) for name in ("base", "stress")}
    projection = projection_block(jump, sims)
    pq = panel_block(panel, eqs, jump, paths, sims)
    findings = findings_of(projection, blocks, pq)
    series = series_table(data_root, panel)
    first_full = panel.notes["unemployment_first_full_quarter"]
    outputs = {
        "kind": KIND, "currency": "CLP", "units": UNITS,
        "label": "chilean-calibration",
        "scope": T("The Chilean banking system (the CMF total, institution code 999) and its banks; the block stands beside the United States calibrated satellites of the scenario variants and "
                   "feeds none of Banco Andino's figures.",
                   "El sistema bancario chileno (el total de la CMF, código de institución 999) y sus bancos; el bloque está junto a los satélites calibrados en EE. UU. de las variantes de "
                   "escenario y no alimenta ninguna cifra de Banco Andino."),
        "sample": {"first_quarter": CP.FIRST_QUARTER, "last_quarter": CP.LAST_QUARTER, "cmf_portfolio_first_quarter": CP.CMF_PORTFOLIO_FIRST, "jump_off_quarter": jump.quarter,
                   "ifrs9_quarter": CP.IFRS9_QUARTER, "stock_break_quarter": CP.STOCK_BREAK_QUARTER, "unemployment_first_full_quarter": first_full},
        "series": series, "cmf_accounts": cmf_accounts(), "cmf_banks": {"first_month": CP.CMF_FIRST, "last_month": CP.CMF_LAST, "banks": list(panel.notes["banks"])},
        "data_checks": {"cpi_splice": {"months": int(panel.notes["cpi_splice"]["months"]), "ratio_spread": float(panel.notes["cpi_splice"]["ratio_spread"]),
                                       "ratio_mean": float(panel.notes["cpi_splice"]["ratio_mean"]),
                                       "reading": T("The CPI index spliced from the historic monthly change against the BDE's own index of base 2023: the ratio is constant to the spread shown, which is the "
                                                    "rounding of the monthly changes to one decimal.",
                                                    "El índice de IPC empalmado desde la variación mensual histórica frente al índice propio del BDE de base 2023: la razón es constante hasta la dispersión "
                                                    "indicada, que es el redondeo de las variaciones mensuales a un decimal.")}},
        "panel": pan.committed(panel),
        "equations": blocks, "conventions": conventions(),
        "divergences": [{"id": i, "statement": s} for i, s in CP.DIVERGENCES],
        "scenario": scenario_block(panel, jump, paths), "projection": projection, "panel_quantile": pq, "cross_check": cross_check_block(panel),
    }
    tot = projection["total"]
    impact = {k: {"value": None, "unit": "share of RWA" if k != "capital_simple_sum" else "CLP millions",
                  "label": T("Not computed in this variant: it projects the credit-risk provisions expense of the Chilean banking system, not the capital of Banco Andino",
                             "No se calculó en esta variante: proyecta el gasto en provisiones por riesgo de crédito del sistema bancario chileno, no el capital de Banco Andino")}
              for k in ("capital_simple_sum", "cet1_ratio_end_stress", "oi_headroom_min", "p2g_proxy")}
    values = {"chile_stress_over_base_expense": float(tot["stress_over_base"]), "chile_base_expense_over_loans": float(tot["base_over_loans"])}
    return Result(plain(outputs), rows_of(tests), impact, findings, model_records(engine_version), prov, values)
