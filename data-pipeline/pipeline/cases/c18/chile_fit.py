"""The fits and the projection of the Chilean credit-risk satellites of C18 (BL-077).

Nine equations (net provisions rate, write-off rate and loan growth of three portfolios), each fitted by ordinary least squares on the quarterly
system panel, with the regressors of Tables 5 to 7 of WP 801 (``chile_params.GRID``). The own lag is one quarter; the BIC over one to four quarters is
reported as a sensitivity and never chooses (nor does the projection). Macro regressors are contemporaneous (the scenario supplies their path), the
other financial variable of a grid enters one quarter lagged (convention C-FIN). The projection is a forward simulation of the nine equations for eight
quarters under a base path and the stress path; its credit-risk figure is the provisions expense accumulated over the two years (WP 801 p. 14):
the net provisions plus the write-offs, over the loans of the previous quarter-end, times those loans.

The panel quantile satellite (the engine's ``fit_panel_quantile``, Canay's two-step estimator) fits each portfolio's net provisions rate across the banks
on the macro regressors and the dummies of the system equation; its intervals are the engine's bootstrap, labelled heuristic when the panel is wide.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
import statsmodels.api as sm
from riskvalidation.stress import panel_quantile as rv_pq
from riskvalidation.validation import stress as rv_vs

from . import chile_params as CP
from . import chile_panel as pan
from . import params as P


class NotFitted(Exception):
    """An equation has too few observations or a rank-deficient design: the block is absent with this reason, never a partial fit."""


# ------------------------------------------------------------------------------------------------ the design


def dummy_columns(var: str, quarters: list[str]) -> dict[str, np.ndarray]:
    """The dummies of an equation: the IFRS 9 step and the stock-account pulse on the provisions equations only."""
    if var != "prov":
        return {}
    return {CP.IFRS9_DUMMY: np.array([1.0 if q >= CP.IFRS9_QUARTER else 0.0 for q in quarters]),
            CP.STOCK_DUMMY: np.array([1.0 if q == CP.STOCK_BREAK_QUARTER else 0.0 for q in quarters])}


def series_for(panel: pan.Panel, var: str, port: str) -> pd.Series:
    """The dependent series of an equation on the panel's quarters (the system series of the portfolio)."""
    col = {"prov": "prov", "wo": "wo", "loans": "lg"}[var]
    return panel.system[port][col]


def regressor_frame(panel: pan.Panel, var: str, port: str, own_lag: int = CP.OWN_LAG) -> pd.DataFrame:
    """Every regressor of the equation on the panel's CMF quarters, in the order of the grid, with its own lag, its cross term and the dummies."""
    spec = CP.GRID[var][port]
    qs = list(panel.system.index)
    y = series_for(panel, var, port)
    cols: dict[str, pd.Series] = {}
    for name in spec["regressors"]:
        if name == "own":
            for k in range(1, own_lag + 1):
                cols["own" if k == 1 else f"own_{k}"] = y.shift(k)
        elif name == "loans":
            cols[name] = panel.system[port]["lg"].shift(CP.FINANCIAL_CROSS_LAG)
        elif name == "prov":
            cols[name] = panel.system[port]["prov"].shift(CP.FINANCIAL_CROSS_LAG)
        else:
            cols[name] = panel.macro.loc[qs, name]
    df = pd.DataFrame(cols, index=qs)
    for k, v in dummy_columns(var, qs).items():
        df[k] = v
    return df


@dataclass(frozen=True)
class Equation:
    var: str
    port: str
    names: tuple[str, ...]                 # intercept first
    estimate: np.ndarray
    std_error: np.ndarray
    n_obs: int
    first: str                             # first and last dependent quarter of the sample
    last: str
    r_squared: float
    sigma: float                           # residual standard deviation (n - k)
    bic: float
    own_lag: int
    quarters: tuple[str, ...]
    y: np.ndarray
    x: np.ndarray                          # the design with the intercept, in ``names`` order

    def coef(self, name: str) -> float:
        return float(self.estimate[self.names.index(name)])

    @property
    def key(self) -> str:
        return f"{self.var}-{self.port}"


def ols(y: np.ndarray, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, float, float, float]:
    """The ordinary least squares estimate, its classical standard errors, the residual standard deviation (n - k), R squared and the BIC
    (``n ln(RSS / n) + k ln n``, the Gaussian log-likelihood up to a constant)."""
    n, k = x.shape
    if n <= k or np.linalg.matrix_rank(x) < k:
        raise NotFitted(f"the design has {n} rows for {k} regressors or is rank-deficient")
    res = sm.OLS(y, x).fit()
    beta, se = np.asarray(res.params, dtype=float), np.asarray(res.bse, dtype=float)
    rss, s2 = float(res.ssr), float(res.scale)
    tss = float(((y - y.mean()) ** 2).sum())
    return beta, se, math.sqrt(s2), 1.0 - rss / tss if tss > 0 else math.nan, n * math.log(rss / n) + k * math.log(n)


def fit_equation(panel: pan.Panel, var: str, port: str, own_lag: int = CP.OWN_LAG, start: str | None = None, end: str | None = None) -> Equation:
    """One equation on every quarter whose dependent variable and regressors are all observed (from ``start`` to ``end`` when given)."""
    reg = regressor_frame(panel, var, port, own_lag)
    y = series_for(panel, var, port)
    ok = reg.notna().all(axis=1) & y.notna()
    if start is not None:
        ok &= pd.Series([q >= start for q in reg.index], index=reg.index)
    if end is not None:
        ok &= pd.Series([q <= end for q in reg.index], index=reg.index)
    idx = [q for q, flag in zip(reg.index, ok, strict=True) if flag]
    if len(idx) < 3 * (reg.shape[1] + 1):
        raise NotFitted(f"{var} {port}: {len(idx)} quarters for {reg.shape[1] + 1} coefficients")
    # a dummy with no variation in the sample is dropped (a pulse before the sample)
    use = [c for c in reg.columns if np.ptp(reg.loc[idx, c].to_numpy(dtype=float)) > 0.0]
    x = np.column_stack([np.ones(len(idx)), reg.loc[idx, use].to_numpy(dtype=float)])
    yy = y.loc[idx].to_numpy(dtype=float)
    beta, se, sigma, r2, bic = ols(yy, x)
    return Equation(var, port, ("intercept", *use), beta, se, len(idx), idx[0], idx[-1], r2, sigma, bic, own_lag, tuple(idx), yy, x)


def expected_signs(eq: Equation) -> list[str]:
    table = CP.EXPECTED_SIGN[eq.var]
    return [table["own"] if n == "own" or n.startswith("own_") else table.get(n, "none") for n in eq.names]


def sign_test(eq: Equation) -> Any:
    return rv_vs.sensitivity_monotonicity([float(v) for v in eq.estimate], expected_signs(eq), model_id=CP.MODEL_ID, segment=eq.key)


def bic_sensitivity(panel: pan.Panel, var: str, port: str) -> list[dict[str, Any]]:
    """The BIC of the equation with an own lag of one to four quarters, each on the same sample (the quarters the four-lag design can use), so the
    numbers compare. It is reported, never used: the own lag of the block is one quarter."""
    deepest = fit_equation(panel, var, port, own_lag=max(CP.BIC_LAGS))
    out = []
    for lag in CP.BIC_LAGS:
        eq = fit_equation(panel, var, port, own_lag=lag, start=deepest.first, end=deepest.last)
        out.append({"own_lag": lag, "bic": float(eq.bic), "n_obs": eq.n_obs})
    best = min(out, key=lambda r: r["bic"])["own_lag"]
    for r in out:
        r["lowest"] = r["own_lag"] == best
    return out


# ------------------------------------------------------------------------------------------------ the scenario


@dataclass(frozen=True)
class Jump:
    """The last observed values the base path holds, with the quarter each was observed."""
    quarter: str
    values: dict[str, float]
    observed: dict[str, str]
    loans: dict[str, float]
    stock: dict[str, float]
    last_y: dict[str, float]                  # "<var>-<port>" -> the last observed dependent value
    last_lg: dict[str, float]
    last_prov: dict[str, float]


def last_observed(s: pd.Series) -> tuple[str, float]:
    ok = s.dropna()
    if ok.empty:
        raise NotFitted(f"the series {s.name} has no observation")
    return str(ok.index[-1]), float(ok.iloc[-1])


def jump_off(panel: pan.Panel) -> Jump:
    qs = list(panel.system.index)
    quarter = qs[-1]
    values, observed = {}, {}
    for name in ("d_imacec_a", "d_imacec_m", "stir", "mtir", "ltir", "d_fx_a", "unemployment", "d_ipv_a", "d_ipv_m"):
        observed[name], values[name] = last_observed(panel.macro.loc[qs, name])
    loans = {p: float(panel.system[p]["loans"].iloc[-1]) for p in CP.PORTFOLIOS}
    stock = {p: float(panel.system[p]["stock"].iloc[-1]) for p in CP.PORTFOLIOS}
    last_y = {f"{v}-{p}": float(series_for(panel, v, p).iloc[-1]) for v, p in CP.EQUATIONS}
    return Jump(quarter, values, observed, loans, stock, last_y,
                {p: float(panel.system[p]["lg"].iloc[-1]) for p in CP.PORTFOLIOS}, {p: float(panel.system[p]["prov"].iloc[-1]) for p in CP.PORTFOLIOS})


def episode_deviations(panel: pan.Panel, horizon: int = CP.HORIZON_QUARTERS) -> dict[str, np.ndarray]:
    """The realised path of 2008 Q3 to 2010 Q2 as the deviation from the quarter before it (2008 Q2): the annual and the quarterly growth of the GDP
    and the unemployment rate of the University of Chile survey."""
    ps = panel.path_series
    qs = [CP.EPISODE_FIRST]
    while len(qs) < horizon:
        qs.append(P.next_quarters(qs[-1], 1)[0])
    ref = CP.EPISODE_REFERENCE
    out = {}
    for name, col in (("gdp_growth_a", "gdp_growth_a"), ("gdp_growth_q", "gdp_growth_q"), ("unemployment", "unemployment_path")):
        series = ps[col]
        needed = [ref, *qs]
        if series.loc[needed].isna().any():
            raise NotFitted(f"the realised path of {col} is missing in {[q for q in needed if math.isnan(series.loc[q])]}")
        out[name] = series.loc[qs].to_numpy(dtype=float) - float(series.loc[ref])
    out["quarters"] = np.array(qs)
    return out


def scenario_paths(panel: pan.Panel, jump: Jump) -> dict[str, dict[str, np.ndarray]]:
    """The macro regressors of the eight projected quarters under the base path (every regressor held at its last observed value; the unemployment level held,
    so its change is zero) and the stress path (the IEF reading of the backlog row)."""
    h = CP.HORIZON_QUARTERS
    dev = episode_deviations(panel, h)
    v = jump.values
    base = {k: np.full(h, x) for k, x in v.items()}
    base["d_unemployment_m"] = np.zeros(h)
    stress = {k: arr.copy() for k, arr in base.items()}
    stress["d_imacec_a"] = v["d_imacec_a"] + dev["gdp_growth_a"]
    stress["d_imacec_m"] = v["d_imacec_m"] + dev["gdp_growth_q"]
    stress["stir"] = base["stir"] + CP.SHORT_RATE_STEP_PP
    stress["ltir"] = base["ltir"] + CP.LONG_RATE_STEP_PP
    # the 20 percent depreciation is a step of the level held for the horizon: the annual change it adds lasts the four quarters until its anniversary
    fx = base["d_fx_a"].copy()
    fx[:4] = 100.0 * ((1.0 + v["d_fx_a"] / 100.0) * (1.0 + CP.DEPRECIATION) - 1.0)
    stress["d_fx_a"] = fx
    u = v["unemployment"] + dev["unemployment"]
    stress["unemployment"] = u
    prev = np.concatenate([[v["unemployment"]], u[:-1]])
    stress["d_unemployment_m"] = 100.0 * (u / prev - 1.0)
    return {"base": base, "stress": stress}


# ------------------------------------------------------------------------------------------------ the projection


def predict(eq: Equation, own: list[float], cross: float | None, macro: dict[str, float]) -> float:
    """One quarter of an equation: its own lags (most recent first), the lagged cross term, the contemporaneous macro regressors; the IFRS 9 step on, the pulse off."""
    total = eq.coef("intercept")
    for name in eq.names[1:]:
        c = eq.coef(name)
        if name == "own":
            total += c * own[0]
        elif name.startswith("own_"):
            total += c * own[int(name.split("_")[1]) - 1]
        elif name in ("loans", "prov"):
            total += c * float(cross)  # type: ignore[arg-type]
        elif name == CP.IFRS9_DUMMY:
            total += c
        elif name == CP.STOCK_DUMMY:
            total += 0.0
        else:
            total += c * macro[name]
    return float(total)


def simulate(eqs: dict[str, Equation], jump: Jump, paths: dict[str, np.ndarray]) -> dict[str, dict[str, np.ndarray]]:
    """The forward simulation of the nine equations under one macro path: per portfolio the net provisions rate, the write-off rate, the loan growth, the loans,
    the stock of provisions and the provisions expense (CLP millions) of each quarter."""
    h = CP.HORIZON_QUARTERS
    out: dict[str, dict[str, np.ndarray]] = {}
    for port in CP.PORTFOLIOS:
        prov, wo, lg = np.zeros(h), np.zeros(h), np.zeros(h)
        loans, stock, exp = np.zeros(h), np.zeros(h), np.zeros(h)
        p_prev, w_prev, l_prev = jump.last_y[f"prov-{port}"], jump.last_y[f"wo-{port}"], jump.last_y[f"loans-{port}"]
        cur_loans, cur_stock = jump.loans[port], jump.stock[port]
        for k in range(h):
            m = {n: float(arr[k]) for n, arr in paths.items()}
            prov[k] = predict(eqs[f"prov-{port}"], [p_prev], l_prev, m)
            wo[k] = predict(eqs[f"wo-{port}"], [w_prev], None, m)
            lg[k] = predict(eqs[f"loans-{port}"], [l_prev], p_prev, m)
            exp[k] = (prov[k] + wo[k]) * cur_loans
            cur_stock = cur_stock + prov[k] * cur_loans
            cur_loans = cur_loans * (1.0 + lg[k] / 100.0)
            loans[k], stock[k] = cur_loans, cur_stock
            p_prev, w_prev, l_prev = float(prov[k]), float(wo[k]), float(lg[k])
        out[port] = {"prov": prov, "wo": wo, "lg": lg, "loans": loans, "stock": stock, "expense": exp}
    return out


def own_lags_ok(eqs: dict[str, Equation]) -> bool:
    return all(e.own_lag == CP.OWN_LAG for e in eqs.values())


# ------------------------------------------------------------------------------------------------ the pseudo out-of-sample check


def holdout(panel: pan.Panel, var: str, port: str, n_hold: int = CP.HOLDOUT_QUARTERS) -> dict[str, Any]:
    """The equation fitted to the quarters before the last ``n_hold`` of its sample and its one-step-ahead predictions of those quarters on the realised
    regressors and lags, against the realised dependent value and against the no-change prediction (the previous quarter's value)."""
    full = fit_equation(panel, var, port)
    cut = full.quarters[-n_hold - 1]
    eq = fit_equation(panel, var, port, end=cut)
    reg = regressor_frame(panel, var, port, eq.own_lag)
    y = series_for(panel, var, port)
    rows = []
    for q in full.quarters[-n_hold:]:
        x = np.concatenate([[1.0], reg.loc[q, [n for n in eq.names[1:]]].to_numpy(dtype=float)])
        pred = float(x @ eq.estimate)
        prev = float(y.shift(1).loc[q])
        rows.append({"quarter_end": q, "predicted": pred, "realised": float(y.loc[q]), "no_change": prev})
    pred = np.array([r["predicted"] for r in rows])
    real = np.array([r["realised"] for r in rows])
    naive = np.array([r["no_change"] for r in rows])
    rmse, rmse_naive = float(np.sqrt(np.mean((pred - real) ** 2))), float(np.sqrt(np.mean((naive - real) ** 2)))
    return {"equation": eq.key, "fit_end": cut, "n_fit": eq.n_obs, "quarters": rows, "rmse": rmse, "rmse_no_change": rmse_naive,
            "ratio_to_no_change": rmse / rmse_naive if rmse_naive > 0 else math.nan, "closer": "equation" if rmse < rmse_naive else "no-change"}


# ------------------------------------------------------------------------------------------------ the panel quantile satellite


@dataclass(frozen=True)
class PanelData:
    port: str
    y: np.ndarray
    x: np.ndarray
    entity: np.ndarray
    quarters: np.ndarray
    names: tuple[str, ...]
    banks: tuple[str, ...]
    excluded: dict[str, Any]


#: the institutions that are aggregates of banks (``Bancos``, ``Bancos establecidos en Chile``, ``Sucursales de bancos extranjeros``) and the system total
AGGREGATES = ("900", "970", "980", "999")
SIZE_FLOOR = 0.002


def bank_panel(panel: pan.Panel, eq: Equation) -> PanelData:
    """The bank-quarter panel of a portfolio's net provisions rate on the macro regressors and dummies of the system equation (no lags: the projection of
    the engine takes covariate paths, so the panel covariates are the scenario's own). A bank-quarter enters when the previous quarter's loans of the bank
    are at least ``SIZE_FLOOR`` of the system's, its rate is finite and within ``PANEL_OUTLIER_MADS`` median absolute deviations of its bank's median (a
    reporting break otherwise: the break is listed); a bank needs ``PANEL_MIN_QUARTERS`` quarters."""
    port = eq.port
    macro_names = [n for n in eq.names[1:] if n not in ("own", "loans", CP.IFRS9_DUMMY, CP.STOCK_DUMMY) and not n.startswith("own_")]
    dummies = [n for n in eq.names[1:] if n in (CP.IFRS9_DUMMY, CP.STOCK_DUMMY)]
    b = panel.banks[(panel.banks["portfolio"] == port) & (~panel.banks["bank"].isin(AGGREGATES))].copy()
    sys_loans = panel.system[port]["loans"].shift(1)
    b["share"] = [float(l) / float(sys_loans.loc[q]) if q in sys_loans.index and sys_loans.loc[q] > 0 else math.nan
                  for l, q in zip(b["loans"].shift(1).where(b["bank"].eq(b["bank"].shift(1))), b["quarter_end"], strict=True)]
    finite = b["prov"].notna() & b["share"].notna()
    excluded: dict[str, Any] = {"below_size_floor": int((finite & (b["share"] < SIZE_FLOOR)).sum()), "reporting_breaks": []}
    b = b[finite & (b["share"] >= SIZE_FLOOR)]
    rows = []
    for bank, g in b.groupby("bank"):
        med = float(g["prov"].median())
        mad = max(float((g["prov"] - med).abs().median()), 5e-5)
        bad = (g["prov"] - med).abs() > CP.PANEL_OUTLIER_MADS * mad
        for q, v in zip(g.loc[bad, "quarter_end"], g.loc[bad, "prov"], strict=True):
            excluded["reporting_breaks"].append({"bank": bank, "quarter_end": q, "net_provisions_rate": float(v)})
        rows.append(g[~bad])
    b = pd.concat(rows) if rows else b.iloc[0:0]
    counts = b.groupby("bank").size()
    b = b[b["bank"].isin(counts[counts >= CP.PANEL_MIN_QUARTERS].index)]
    cols = [panel.macro.loc[b["quarter_end"], n].to_numpy(dtype=float) for n in macro_names]
    for d in dummies:
        cols.append(dummy_columns("prov", list(b["quarter_end"]))[d])
    x = np.column_stack([np.ones(len(b)), *cols]) if len(b) else np.zeros((0, 1 + len(macro_names) + len(dummies)))
    keep_rows = np.isfinite(x).all(axis=1)
    b = b[keep_rows]
    x = x[keep_rows]
    # a dummy that is constant on the panel's rows (the pulse outside the panel's quarters) has no information and would make the design singular
    names = ["intercept", *macro_names, *dummies]
    live = [i for i in range(x.shape[1]) if i == 0 or np.ptp(x[:, i]) > 0.0]
    x = x[:, live]
    return PanelData(port, b["prov"].to_numpy(dtype=float), x, b["bank"].to_numpy(dtype=str), b["quarter_end"].to_numpy(dtype=str), tuple(names[i] for i in live),
                     tuple(sorted(set(b["bank"]))), excluded)


def panel_quantile_fit(data: PanelData) -> tuple[rv_pq.PanelQuantileFit, rv_pq.PanelQuantileBootstrap]:
    fit = rv_pq.fit_panel_quantile(data.y, data.x, data.entity, CP.PANEL_TAUS, method="two_step")
    boot = rv_pq.panel_quantile_bootstrap(data.y, data.x, data.entity, CP.PANEL_TAUS, method="two_step", scheme="entity", n_boot=CP.PANEL_BOOT,
                                          seed=CP.PANEL_SEED, level=CP.PANEL_LEVEL)
    return fit, boot


def panel_projection(fit: rv_pq.PanelQuantileFit, boot: rv_pq.PanelQuantileBootstrap, data: PanelData, paths: dict[str, np.ndarray]) -> rv_pq.PanelQuantileProjection:
    h = CP.HORIZON_QUARTERS
    cols = []
    for n in data.names:
        if n == "intercept":
            cols.append(np.ones(h))
        elif n == CP.IFRS9_DUMMY:
            cols.append(np.ones(h))
        elif n == CP.STOCK_DUMMY:
            cols.append(np.zeros(h))
        else:
            cols.append(np.asarray(paths[n], dtype=float))
    return rv_pq.project_panel_quantiles(fit, np.column_stack(cols), bootstrap=boot)
