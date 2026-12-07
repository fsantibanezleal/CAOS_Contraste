"""The quarterly panel of the Chilean satellites of C18: the macro series of the BDE and the system and bank series of the CMF files, on quarter ends.

Everything is read from the raw files of the device data root (``chile_fetch`` wrote them) and verified against their provenance first. A quarter with
a missing observation is missing (``NaN``): nothing is interpolated or filled. Units: rates in percent per year, growth in percent per quarter or
per year as named, the net provisions and write-off rates as decimals per quarter (change of the stock, or write-offs, over the loans of the previous
quarter-end), money in CLP millions.
"""
from __future__ import annotations

import datetime as dt
import math
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from ...io import bcch, cmf
from . import chile_fetch as cf
from . import chile_params as CP
from . import params as P

#: a daily series needs this many observed days in a quarter to give a quarterly mean (a quarter has about 62 business days)
MIN_DAYS = 40
CMF_ITEMS = ("loans", "stock", "writeoffs", "expense")


class Absent(Exception):
    """A raw input of the block is not in the data root or differs from its record: the block is absent, with this reason (never a partial fit)."""


def quarter_end(day: str) -> str:
    """The quarter end of an ISO date (``2026-04-17`` -> ``2026-06-30``)."""
    y, m = int(day[:4]), int(day[5:7])
    return P.quarter_end(y, (m - 1) // 3 + 1)


def quarter_start_end(day: str) -> str:
    """The quarter end of a BDE quarterly observation, which the BDE dates at the first day of the quarter (``2026-07-01`` -> ``2026-09-30``)."""
    return quarter_end(day)


def quarter_months(q: str) -> list[str]:
    y, m = int(q[:4]), int(q[5:7])
    return [f"{y:04d}-{k:02d}-01" for k in (m - 2, m - 1, m)]


def quarters(first: str = CP.FIRST_QUARTER, last: str = CP.LAST_QUARTER) -> list[str]:
    out = [first]
    while out[-1] < last:
        out.append(P.next_quarters(out[-1], 1)[0])
    return out


def daily_mean(values: dict[str, float], qs: list[str], min_days: int = MIN_DAYS) -> pd.Series:
    """The mean of the observed days of each quarter; a quarter with fewer than ``min_days`` observed days is missing."""
    buckets: dict[str, list[float]] = {}
    for d, v in values.items():
        buckets.setdefault(quarter_end(d), []).append(v)
    return pd.Series({q: (float(np.mean(buckets[q])) if len(buckets.get(q, ())) >= min_days else math.nan) for q in qs}, name="mean", dtype=float)


def monthly_mean(values: dict[str, float], qs: list[str]) -> pd.Series:
    """The mean of the three months of each quarter; a quarter with a missing month is missing."""
    out = {}
    for q in qs:
        ms = [values.get(m) for m in quarter_months(q)]
        out[q] = float(np.mean(ms)) if all(v is not None for v in ms) else math.nan
    return pd.Series(out, dtype=float)


def quarterly_values(values: dict[str, float], qs: list[str]) -> pd.Series:
    """A BDE quarterly series (dated at the first day of the quarter) on quarter ends."""
    by_q = {quarter_start_end(d): v for d, v in values.items()}
    return pd.Series({q: by_q.get(q, math.nan) for q in qs}, dtype=float)


def splice_cpi(changes: dict[str, float]) -> dict[str, float]:
    """The CPI index from the historic monthly change (percent), the way the BDE splices it: ``index(m) = index(m-1) (1 + change(m) / 100)``, base 100 at
    the month before the first change. A gap in the months is refused (a missing month is never filled)."""
    months = sorted(changes)
    out: dict[str, float] = {}
    level = 100.0
    prev: tuple[int, int] | None = None
    for m in months:
        y, mm = int(m[:4]), int(m[5:7])
        if prev is not None and (y, mm) != ((prev[0] + 1, 1) if prev[1] == 12 else (prev[0], prev[1] + 1)):
            raise Absent(f"the CPI monthly change has a gap before {m}: a missing month is never filled")
        level *= 1.0 + changes[m] / 100.0
        out[m] = level
        prev = (y, mm)
    return out


def splice_check(spliced: dict[str, float], index_2023: dict[str, float]) -> dict[str, float]:
    """The spliced index against the BDE's own index of base 2023 over their common months: the ratio should be a constant. Returns the number of months, the
    relative spread of the ratio (max over min less one) and its mean."""
    common = sorted(set(spliced) & set(index_2023))
    if not common:
        return {"months": 0, "ratio_spread": math.nan, "ratio_mean": math.nan}
    ratio = np.array([spliced[m] / index_2023[m] for m in common])
    return {"months": len(common), "ratio_spread": float(ratio.max() / ratio.min() - 1.0), "ratio_mean": float(ratio.mean())}


def pct(series: pd.Series, lag: int) -> pd.Series:
    """The percentage change over ``lag`` quarters."""
    return 100.0 * (series / series.shift(lag) - 1.0)


@dataclass(frozen=True)
class Panel:
    quarters: tuple[str, ...]
    macro: pd.DataFrame                       # index: quarter end; the regressors and their sources
    system: pd.DataFrame                      # index: quarter end; per portfolio: loans, stock, writeoffs, expense, prov, wo, lg (growth)
    banks: pd.DataFrame                       # long: quarter_end, bank, portfolio, loans, stock, writeoffs, expense, prov, wo, lg
    notes: dict[str, Any] = field(default_factory=dict)
    path_series: pd.DataFrame | None = None   # the realised path of the episode: quarterly GDP growth, annual GDP growth, unemployment (University of Chile)


def read_bde(data_root: str | Path) -> dict[str, dict[str, float]]:
    """``{role: {ISO date: value}}`` of every BDE series of the block, verified against the record."""
    try:
        cf.load_bde_provenance(data_root)
    except (FileNotFoundError, ValueError) as exc:
        raise Absent(f"the BDE series of the Chilean block: {exc}") from None
    folder = Path(data_root) / "raw" / CP.BDE_FOLDER
    out: dict[str, dict[str, float]] = {}
    for role, (code, *_rest) in CP.BDE_SERIES.items():
        s = bcch.parse_series((folder / cf.bde_file(code)).read_bytes())
        if s.series_id != code:
            raise Absent(f"{folder / cf.bde_file(code)}: holds the series {s.series_id!r}, not {code}")
        out[role] = s.values()
    return out


def macro_frame(bde: dict[str, dict[str, float]], qs: list[str]) -> tuple[pd.DataFrame, dict[str, Any]]:
    """The quarterly macro regressors of the grids and the series the scenario reads."""
    ratio = {d: bde["dollar"][d] / bde["uf"][d] for d in bde["dollar"] if d in bde["uf"]}
    imacec = monthly_mean(bde["imacec"], qs)
    imacec_sa = monthly_mean(bde["imacec_sa"], qs)
    cpi_idx = splice_cpi(bde["cpi_change"])
    cpi_q = monthly_mean(cpi_idx, qs)
    ipv_nominal = quarterly_values(bde["house_price"], qs)
    ipv_real = ipv_nominal / cpi_q * 100.0
    unemployment = monthly_mean(bde["unemployment"], qs)
    fx = daily_mean(ratio, qs)
    gdp = quarterly_values(bde["gdp"], qs)
    df = pd.DataFrame({
        "stir": daily_mean(bde["policy_rate"], qs),
        "mtir": monthly_mean(bde["consumer_rate"], qs),
        "ltir": monthly_mean(bde["mortgage_rate"], qs),
        "imacec": imacec,
        "d_imacec_a": pct(imacec, 4),
        "imacec_sa": imacec_sa,
        "d_imacec_m": pct(imacec_sa, 1),
        "tco_over_uf": fx,
        "d_fx_a": pct(fx, 4),
        "unemployment": unemployment,
        "d_unemployment_m": pct(unemployment, 1),
        "cpi": cpi_q,
        "house_price_nominal": ipv_nominal,
        "house_price_real": ipv_real,
        "d_ipv_a": pct(ipv_real, 4),
        "d_ipv_m": pct(ipv_real, 1),
        "gdp": gdp,
    }, index=qs)
    notes = {"cpi_splice": splice_check(cpi_idx, bde["cpi_index_2023"]),
             "unemployment_first_full_quarter": next((q for q in qs if not math.isnan(unemployment[q])), None)}
    return df, notes


def path_frame(bde: dict[str, dict[str, float]], qs: list[str]) -> pd.DataFrame:
    """The realised path the scenario reads: quarterly and annual GDP growth, and the unemployment of the University of Chile survey."""
    gdp = quarterly_values(bde["gdp"], qs)
    gdp_sa = quarterly_values(bde["gdp_sa"], qs)
    return pd.DataFrame({"gdp_growth_q": pct(gdp_sa, 1), "gdp_growth_a": pct(gdp, 4),
                         "unemployment_path": quarterly_values(bde[CP.UNEMPLOYMENT_PATH_SERIES], qs)}, index=qs)


def read_cmf(data_root: str | Path, qs: list[str]) -> dict[str, dict[str, dict[str, dict[str, float | None]]]]:
    """``{quarter end: {institution: {item: {portfolio: CLP millions}}}}`` of the quarter-end months from 2008-03, verified against the record."""
    try:
        rows = {r["name"]: r for r in cmf.load_provenance(data_root)}
    except (FileNotFoundError, ValueError) as exc:
        raise Absent(f"the CMF monthly files: {exc}") from None
    folder = Path(data_root) / "raw" / cmf.FOLDER
    out: dict[str, dict[str, dict[str, dict[str, float | None]]]] = {}
    for q in qs:
        if q < CP.CMF_PORTFOLIO_FIRST:
            continue
        key = q[:7]
        name = cmf.file_name(key)
        if name not in rows:
            raise Absent(f"the CMF zip of {key} is not in the record: fetch it again")
        try:
            out[q] = cmf.read_month(folder / name, key)
        except (ValueError, zipfile.BadZipFile) as exc:
            raise Absent(f"{folder / name}: {exc}") from None
    return out


def flow(cum: pd.Series) -> pd.Series:
    """A quarterly flow from a within-year cumulative at the quarter ends: the first quarter of the year is its own cumulative, the others the difference."""
    out = cum.copy()
    idx = list(cum.index)
    for i, q in enumerate(idx):
        if q[5:7] != "03" and i > 0:
            out.iloc[i] = cum.iloc[i] - cum.iloc[i - 1]
    return out


def series_of(table: dict[str, dict[str, dict[str, dict[str, float | None]]]], qs: list[str], inst: str, item: str, port: str) -> pd.Series:
    vals = []
    for q in qs:
        row = table.get(q, {}).get(inst)
        v = None if row is None else row.get(item, {}).get(port)
        vals.append(math.nan if v is None else float(v))
    return pd.Series(vals, index=qs, dtype=float)


def entity_frame(table: dict[str, dict[str, dict[str, dict[str, float | None]]]], qs: list[str], inst: str, port: str) -> pd.DataFrame:
    """The series of one institution and portfolio: the stocks, the flows of the write-offs and the expense, and the three rates of the satellites."""
    loans = series_of(table, qs, inst, "loans", port)
    stock = series_of(table, qs, inst, "stock", port)
    wo = flow(series_of(table, qs, inst, "writeoffs", port))
    exp = flow(series_of(table, qs, inst, "expense", port))
    prev_loans = loans.shift(1)
    df = pd.DataFrame({
        "loans": loans, "stock": stock, "writeoffs": wo, "expense": exp,
        "lg": pct(loans, 1),
        "prov": (stock - stock.shift(1)) / prev_loans,
        "wo": wo / prev_loans,
    })
    df.loc[~(prev_loans > 0.0), ["prov", "wo", "lg"]] = math.nan
    return df


def build(data_root: str | Path) -> Panel:
    """The panel from the raw files; ``Absent`` where a file is missing or changed."""
    bde = read_bde(data_root)
    qs_all = quarters()
    macro, notes = macro_frame(bde, qs_all)
    qs = [q for q in qs_all if q >= CP.CMF_PORTFOLIO_FIRST]
    table = read_cmf(data_root, qs)
    insts = sorted({i for q in qs for i in table[q] if i != cmf.SYSTEM})
    system = pd.concat({port: entity_frame(table, qs, cmf.SYSTEM, port) for port in CP.PORTFOLIOS}, axis=1)
    pieces = []
    for inst in insts:
        for port in CP.PORTFOLIOS:
            f = entity_frame(table, qs, inst, port)
            f.insert(0, "portfolio", port)
            f.insert(0, "bank", inst)
            f.insert(0, "quarter_end", f.index)
            pieces.append(f.reset_index(drop=True))
    banks = pd.concat(pieces, ignore_index=True)
    notes["banks"] = insts
    notes["quarters_cmf"] = [qs[0], qs[-1]]
    return Panel(tuple(qs_all), macro, system, banks, notes, path_frame(bde, qs_all))


def committed(panel: Panel) -> dict[str, Any]:
    """The compact form the document commits: the system panel and the macro series on their quarters, ``None`` where missing."""
    def col(s: pd.Series) -> list[float | None]:
        return [None if (isinstance(v, float) and math.isnan(v)) else float(v) for v in s.tolist()]

    q = [q for q in panel.quarters if q >= CP.CMF_PORTFOLIO_FIRST]
    return {"quarters": q,
            "macro": {k: col(panel.macro.loc[q, k]) for k in ("stir", "mtir", "ltir", "d_imacec_a", "d_imacec_m", "d_fx_a", "unemployment", "d_unemployment_m",
                                                               "d_ipv_a", "d_ipv_m")},
            "system": {port: {k: col(panel.system[port][k].loc[q]) for k in ("loans", "stock", "writeoffs", "expense", "lg", "prov", "wo")} for port in CP.PORTFOLIOS}}
