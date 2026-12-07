"""W1 (E1-c4, BL-154): the engine contract `engine-regulatory-api` at 2.5.0, the sections of the SA-CVA, the DRC and the RRAO.

The page `docs/contracts/engine/regulatory-api.md` gains the modules `riskvalidation.regulatory.sa_cva` (MAR50.27 to MAR50.77), `.drc` (MAR22) and
`.rrao` (MAR23) that the regulatory parity bake (`data-pipeline/pipeline/regulatory/bake.py`) and the C12 bake (`cases/c12/sa_cva.py`) call. These
tests hold the new sections from this side of the boundary, through the pinned engine (riskvalidation 1.5.1):

* every name the pipeline uses from the three modules (the scan of the coverage guard, re-measured here) has a section with its signature, its Units,
  Invariants and Golden lines; every record the pipeline constructs or reads has a section with its fields;
* every golden of the page recomputes through the pinned engine (the inputs are written here, the value shown on the page is the one the engine
  returns, never copied); the SA-CVA, DRC and RRAO figures are also recomputed by loops written apart from the engine, and the Basel FAQ under
  MAR22.15 and MAR22.16 (index future and underlying, three-month floor) is the published worked example;
* every refusal an Invariants line states is raised, with the exception type and the text the code raises;
* an adversarial case per kind: a section removed from a copy of the page, a golden changed in its last digit, a refusal that does not raise, a standing
  word and a line pointer: each is found, and the committed page is the control.
"""
from __future__ import annotations

import dataclasses
import inspect
import itertools
import math
import re
from pathlib import Path
from typing import Callable

import numpy as np
import pytest

pytest.importorskip("riskvalidation")

import engine_pages  # noqa: E402  (tests/engine_pages.py: the catalog version and the page heading)
import test_engine_pages_cover_pipeline_calls as cover  # noqa: E402  (tests/contracts: the scan of the pipeline's engine names)
import w1_pages as W  # noqa: E402  (tests/contracts_w1: the page as sections and the findings)
from riskvalidation.regulatory import drc, rrao  # noqa: E402
from riskvalidation.regulatory import sa_cva as sa  # noqa: E402

PAGE = W.page("regulatory-api.md")
CONTRACT = "engine-regulatory-api"
THIS = Path(__file__).name
SA, DR, RR = "riskvalidation.regulatory.sa_cva", "riskvalidation.regulatory.drc", "riskvalidation.regulatory.rrao"

FUNCTIONS = (
    f"{SA}.weighted_sensitivity", f"{SA}.bucket_k", f"{SA}.bucket_s", f"{SA}.risk_class_k", f"{SA}.sa_cva_capital", f"{SA}.sa_cva_parameters",
    f"{DR}.gross_jtd", f"{DR}.net_jtd", f"{DR}.hedge_benefit_ratio", f"{DR}.bucket_drc", f"{DR}.drc_non_securitisation",
    f"{RR}.rrao", f"{RR}.classify_instrument",
)
RECORDS = (
    f"{SA}.Sensitivity", f"{SA}.SaCvaCapital", f"{SA}.RiskClassResult", f"{SA}.SaCvaParameters",
    f"{DR}.DrcExposure", f"{DR}.NetJtd", f"{DR}.DrcResult", f"{RR}.RraoResult",
)
# the 15 names the guard measured on 2026-12-06 (the others of FUNCTIONS and RECORDS are shown because the pipeline reads their results)
MEASURED = (
    f"{SA}.SaCvaCapital", f"{SA}.Sensitivity", f"{SA}.bucket_k", f"{SA}.bucket_s", f"{SA}.risk_class_k", f"{SA}.sa_cva_capital",
    f"{SA}.weighted_sensitivity", f"{DR}.DrcExposure", f"{DR}.bucket_drc", f"{DR}.drc_non_securitisation", f"{DR}.gross_jtd",
    f"{DR}.hedge_benefit_ratio", f"{DR}.net_jtd", f"{RR}.classify_instrument", f"{RR}.rrao",
)
MODULES = (SA, DR, RR)
MIN_DISPLAY_EQUATIONS = 14

S = sa.Sensitivity
E = drc.DrcExposure

# --- the inputs --------------------------------------------------------------------------------------------------------------------

# one SA-CVA book, reporting currency USD: interest rate delta (1y with a hedge, 2y), FX delta in EUR, counterparty credit spread delta of one
# investment grade name in bucket 2 (financials), equity vega in bucket 5 (a large capitalisation bucket)
BOOK = [
    S("ir", "delta", "USD", "1y", 1000.0, 400.0), S("ir", "delta", "USD", "2y", 500.0), S("fx", "delta", "EUR", None, 200.0, 50.0),
    S("ccs", "delta", "2", 5.0, 300.0, 0.0, "ACME", True), S("eq", "vega", "5", None, 40.0),
]
RHO2 = [[1.0, 0.91], [0.91, 1.0]]  # MAR50.56 Table 4: 1 year against 2 years
WS_C, WS_H = [11.1, 4.65], [4.44, 0.0]  # the weighted sensitivities of the 1y and 2y factors of the book
FX2 = [S("fx", "delta", "EUR", None, 200.0, 50.0), S("fx", "delta", "GBP", None, -100.0)]


def cap(*book: sa.Sensitivity, reporting: str = "USD", m: float = 1.0) -> sa.SaCvaCapital:
    return sa.sa_cva_capital(list(book), reporting, m)


# independent routes, written apart from the engine (plain loops, no matrix code)
def ref_k_b(ws_cva: list[float], ws_hdg: list[float], rho: list[list[float]] | None, r: float = 0.01) -> float:
    ws = [a - b for a, b in zip(ws_cva, ws_hdg)]
    total = sum(w * w for w in ws) + r * sum(h * h for h in ws_hdg)
    if rho is not None:
        total += sum(rho[i][j] * ws[i] * ws[j] for i in range(len(ws)) for j in range(len(ws)) if i != j)
    return math.sqrt(max(0.0, total))


def ref_k(k_b: list[float], s_b: list[float], gamma: list[list[float]], m: float = 1.0) -> float:
    total = sum(k * k for k in k_b) + sum(gamma[b][c] * s_b[b] * s_b[c] for b in range(len(k_b)) for c in range(len(k_b)) if b != c)
    return m * math.sqrt(max(0.0, total))


def ref_gross(direction: str, notional: float, pnl: float, lgd: float, maturity: float) -> float:
    raw = lgd * notional + pnl
    return (max(raw, 0.0) if direction == "long" else min(raw, 0.0)) * min(1.0, max(0.25, maturity))


def ref_bucket(long_by: dict[str, float], short_by: dict[str, float]) -> float:
    rw = {"AAA": 0.005, "AA": 0.02, "A": 0.03, "BBB": 0.06, "BB": 0.15, "B": 0.30, "CCC": 0.50, "unrated": 0.15, "defaulted": 1.0}
    long_sum, short_abs = sum(long_by.values()), sum(abs(v) for v in short_by.values())
    hbr = long_sum / (long_sum + short_abs) if long_sum + short_abs > 0 else 0.0
    return max(sum(rw[r] * v for r, v in long_by.items()) - hbr * sum(rw[r] * abs(v) for r, v in short_by.items()), 0.0)


def two_factor_k(res: sa.SaCvaCapital) -> float:
    return next(c for c in res.classes if (c.risk_class, c.kind) == ("ir", "delta")).k


def fx_book_k() -> float:
    """MAR50.53 over the buckets EUR and GBP of the FX class, by hand: K_b = sqrt(WS^2 + R WS_hdg^2), S_b = clamp(WS, -K_b, K_b), gamma = 0.6."""
    k_eur = math.sqrt((0.11 * 150.0) ** 2 + 0.01 * (0.11 * 50.0) ** 2)
    k_gbp = 0.11 * 100.0
    s_eur, s_gbp = max(-k_eur, min(0.11 * 150.0, k_eur)), -k_gbp
    return math.sqrt(k_eur ** 2 + k_gbp ** 2 + 2 * 0.6 * s_eur * s_gbp)


# --- the goldens: (dotted name, the string the section's Golden line shows, the call that returns that value) ----------------------------

def G(name: str, shown: str, call: Callable[[], object]) -> tuple[str, str, Callable[[], object]]:
    return name, shown, call


def klass(res: sa.SaCvaCapital, risk_class: str, kind: str) -> sa.RiskClassResult:
    return next(c for c in res.classes if (c.risk_class, c.kind) == (risk_class, kind))


NUMERIC = [
    # sa_cva: the weighted sensitivity of the 1y factor (weight 1.11 percent, MAR50.56 Table 3): 1000 and 400 of sensitivity
    G(f"{SA}.weighted_sensitivity", "11.100000", lambda: sa.weighted_sensitivity(0.0111, 1000.0, 400.0)[0]),
    G(f"{SA}.weighted_sensitivity", "4.440000", lambda: sa.weighted_sensitivity(0.0111, 1000.0, 400.0)[1]),
    G(f"{SA}.weighted_sensitivity", "6.660000", lambda: sa.weighted_sensitivity(0.0111, 1000.0, 400.0)[2]),
    G(f"{SA}.weighted_sensitivity", "4.650000", lambda: sa.weighted_sensitivity([0.0111, 0.0093], [1000.0, 500.0], [400.0, 0.0])[2][1]),
    G(f"{SA}.bucket_k", "6.674784", lambda: sa.bucket_k([11.1], [4.44], None)),
    G(f"{SA}.bucket_k", "11.069725", lambda: sa.bucket_k(WS_C, WS_H, RHO2)),
    G(f"{SA}.bucket_k", "15.452243", lambda: sa.bucket_k(WS_C, [0.0, 0.0], RHO2)),
    G(f"{SA}.bucket_k", "0.000000", lambda: sa.bucket_k([], [], None)),
    G(f"{SA}.bucket_s", "11.069725", lambda: sa.bucket_s([6.66, 4.65], sa.bucket_k(WS_C, WS_H, RHO2))),
    G(f"{SA}.bucket_s", "10.000000", lambda: sa.bucket_s([100.0], 10.0)),
    G(f"{SA}.bucket_s", "-10.000000", lambda: sa.bucket_s([-100.0], 10.0)),
    G(f"{SA}.bucket_s", "6.660000", lambda: sa.bucket_s([6.66], 6.674784)),
    G(f"{SA}.risk_class_k", "21.213203", lambda: sa.risk_class_k([10.0, 20.0], [5.0, -10.0], [[1.0, 0.5], [0.5, 1.0]])),
    G(f"{SA}.risk_class_k", "25.455844", lambda: sa.risk_class_k([10.0, 20.0], [5.0, -10.0], [[1.0, 0.5], [0.5, 1.0]], 1.2)),
    G(f"{SA}.risk_class_k", "0.000000", lambda: sa.risk_class_k([], [], np.zeros((0, 0)))),
    G(f"{SA}.sa_cva_capital", "42.578889", lambda: cap(*BOOK).k_delta),
    G(f"{SA}.sa_cva_capital", "31.200000", lambda: cap(*BOOK).k_vega),
    G(f"{SA}.sa_cva_capital", "73.778889", lambda: cap(*BOOK).capital),
    G(f"{SA}.sa_cva_capital", "922.236117", lambda: cap(*BOOK).rwa),
    G(f"{SA}.sa_cva_capital", "16.509164", lambda: klass(cap(*BOOK), "fx", "delta").k),
    G(f"{SA}.sa_cva_capital", "15.000000", lambda: klass(cap(*BOOK), "ccs", "delta").k),
    G(f"{SA}.sa_cva_capital", "13.257168", lambda: cap(*FX2).capital),
    G(f"{SA}.sa_cva_parameters", "0.011100", lambda: sa.sa_cva_parameters("ir", "delta", True).risk_weight("*", "1y")),
    G(f"{SA}.sa_cva_parameters", "0.050000", lambda: sa.sa_cva_parameters("ccs", "delta").risk_weight("2", quality="IG")),
    G(f"{SA}.sa_cva_parameters", "0.910000", lambda: sa.sa_cva_parameters("ir", "delta", True).correlation[0, 1]),
    G(f"{SA}.sa_cva_parameters", "0.600000", lambda: sa.sa_cva_parameters("fx", "delta").gamma_between("EUR", "GBP")),
    G(f"{SA}.Sensitivity", "0.000000", lambda: S("ir", "delta", "USD", "1y", 1.0).s_hdg),
    G(f"{SA}.SaCvaCapital", "12.500000", lambda: cap(*BOOK).rwa / cap(*BOOK).capital),
    G(f"{SA}.RiskClassResult", "11.069725", lambda: klass(cap(*BOOK), "ir", "delta").bucket_s["USD"]),
    G(f"{SA}.SaCvaParameters", "0.780000", lambda: sa.sa_cva_parameters("eq", "vega").risk_weight("5")),
    # drc
    G(f"{DR}.gross_jtd", "75.000000", lambda: drc.gross_jtd("long", 100.0, 0.0, "senior", 2.0)),
    G(f"{DR}.gross_jtd", "37.500000", lambda: drc.gross_jtd("long", 100.0, 0.0, "senior", 0.5)),
    G(f"{DR}.gross_jtd", "-65.000000", lambda: drc.gross_jtd("short", -100.0, 10.0, 0.75, 5.0)),
    G(f"{DR}.gross_jtd", "2.500000", lambda: drc.gross_jtd("long", 10.0, 0.0, 1.0, 0.25)),
    G(f"{DR}.gross_jtd", "-2.500000", lambda: drc.gross_jtd("short", -10.0, 0.0, 1.0, 1.0 / 12.0)),
    G(f"{DR}.gross_jtd", "0.000000", lambda: drc.gross_jtd("long", 100.0, 0.0, "senior", 0.5, unwind_allowed=True)),
    G(f"{DR}.gross_jtd", "100.000000", lambda: drc.gross_jtd("long", 100.0, 0.0, "senior", 5.0, recovery_linked=False)),
    G(f"{DR}.net_jtd", "15.000000", lambda: drc.net_jtd([E("A", "corporates", "BBB", "senior_debt", 75.0), E("A", "corporates", "BBB", "equity", -60.0)])[0].net_long),
    G(f"{DR}.net_jtd", "100.000000", lambda: drc.net_jtd([E("A", "corporates", "BBB", "equity", 100.0), E("A", "corporates", "BBB", "senior_debt", -75.0)])[0].net_long),
    G(f"{DR}.net_jtd", "-75.000000", lambda: drc.net_jtd([E("A", "corporates", "BBB", "equity", 100.0), E("A", "corporates", "BBB", "senior_debt", -75.0)])[0].net_short),
    G(f"{DR}.net_jtd", "0.000000", lambda: abs(drc.net_jtd([E("EQ-INDEX", "corporates", "BBB", "equity", -2.5), E("EQ-INDEX", "corporates", "BBB", "equity", 2.5)])[0].net_long)),
    G(f"{DR}.hedge_benefit_ratio", "0.666667", lambda: drc.hedge_benefit_ratio(100.0, 50.0)),
    G(f"{DR}.hedge_benefit_ratio", "1.000000", lambda: drc.hedge_benefit_ratio(10.0, 0.0)),
    G(f"{DR}.hedge_benefit_ratio", "0.000000", lambda: drc.hedge_benefit_ratio(0.0, 0.0)),
    G(f"{DR}.bucket_drc", "1.000000", lambda: drc.bucket_drc({"BBB": 100.0}, {"BB": -50.0})),
    G(f"{DR}.bucket_drc", "0.000000", lambda: drc.bucket_drc({"AAA": 10.0}, {"CCC": -100.0})),
    G(f"{DR}.bucket_drc", "7.500000", lambda: drc.bucket_drc({"BBB": 100.0, "unrated": 10.0}, {})),
    G(f"{DR}.drc_non_securitisation", "3.000000", lambda: drc.drc_non_securitisation({b: ({"BBB": 100.0}, {"BB": -50.0}) for b in drc.BUCKETS}).charge),
    G(f"{DR}.drc_non_securitisation", "6.000000", lambda: drc.drc_non_securitisation({"corporates": ({"BBB": 100.0}, {}), "sovereigns": ({}, {"BBB": -100.0})}).charge),
    G(f"{DR}.DrcExposure", "75.000000", lambda: E("A", "corporates", "BBB", "senior_debt", drc.gross_jtd("long", 100.0, 0.0, "senior", 2.0)).jtd),
    G(f"{DR}.NetJtd", "15.000000", lambda: drc.net_jtd([E("A", "corporates", "BBB", "senior_debt", 75.0), E("A", "corporates", "BBB", "equity", -60.0)])[0].net_long),
    G(f"{DR}.DrcResult", "1.000000", lambda: drc.drc_non_securitisation({"corporates": ({"BBB": 100.0}, {"BB": -50.0})}).bucket_charges["corporates"]),
    # rrao
    G(f"{RR}.rrao", "2.000000", lambda: rrao.rrao([200.0], [1000.0]).exotic_charge),
    G(f"{RR}.rrao", "1.000000", lambda: rrao.rrao([200.0], [1000.0]).other_charge),
    G(f"{RR}.rrao", "3.000000", lambda: rrao.rrao([200.0], [1000.0]).charge),
    G(f"{RR}.rrao", "2.500000", lambda: rrao.rrao([100.0, 100.0], [50.0, 50.0, 400.0]).charge),
    G(f"{RR}.RraoResult", "500.000000", lambda: rrao.rrao([100.0, 100.0], [50.0, 50.0, 400.0]).other_notional),
]
# labels: a golden that is a word, not a number (the category an instrument takes)
LABELS = [
    G(f"{RR}.classify_instrument", "exotic", lambda: rrao.classify_instrument(exotic_underlying=True, other_residual_risk=False, back_to_back=False, listed_or_cleared=True)),
    G(f"{RR}.classify_instrument", "other", lambda: rrao.classify_instrument(exotic_underlying=False, other_residual_risk=True, back_to_back=False, listed_or_cleared=False)),
    G(f"{RR}.classify_instrument", "excluded", lambda: rrao.classify_instrument(exotic_underlying=True, other_residual_risk=True, back_to_back=True, listed_or_cleared=False)),
]
GOLDENS = NUMERIC + LABELS


def numeric_of(shown: str) -> float:
    return float(re.search(r"-?\d+(?:\.\d+)?", shown).group())


# --- the refusals: (dotted name, the call, the exception, the text of the message the Invariants line states) -----------------------------

def R(name: str, call: Callable[[], object], text: str) -> tuple[str, Callable[[], object], type[BaseException], str]:
    return name, call, ValueError, text


nan = float("nan")
REFUSALS = [
    R(f"{SA}.weighted_sensitivity", lambda: sa.weighted_sensitivity(-0.1, 1.0, 0.0), "rw must be at least 0"),
    R(f"{SA}.weighted_sensitivity", lambda: sa.weighted_sensitivity(0.1, nan, 0.0), "s_cva must be finite"),
    R(f"{SA}.bucket_k", lambda: sa.bucket_k([1.0, 2.0], [1.0], np.eye(2)), "ws_hdg must have the same length as ws_cva"),
    R(f"{SA}.bucket_k", lambda: sa.bucket_k([1.0, 2.0], [1.0, 0.0], None), "rho is required for a bucket of 2 risk factors"),
    R(f"{SA}.bucket_k", lambda: sa.bucket_k([1.0, 2.0], [1.0, 0.0], [[1.0]]), "rho must be a 2 x 2 matrix"),
    R(f"{SA}.bucket_k", lambda: sa.bucket_k([1.0, 2.0], [1.0, 0.0], [[1.0, 0.3], [0.4, 1.0]]), "rho must be symmetric"),
    R(f"{SA}.bucket_k", lambda: sa.bucket_k([1.0, 2.0], [1.0, 0.0], [[1.0, 1.5], [1.5, 1.0]]), "rho entries must lie in [-1, 1]"),
    R(f"{SA}.bucket_k", lambda: sa.bucket_k([1.0], [1.0], None, -1.0), "r must be at least 0"),
    R(f"{SA}.bucket_k", lambda: sa.bucket_k([[1.0]], [[1.0]], None), "ws_cva must be a one-dimensional sequence"),
    R(f"{SA}.bucket_k", lambda: sa.bucket_k([nan], [1.0], None), "ws_cva must be finite"),
    R(f"{SA}.bucket_s", lambda: sa.bucket_s([1.0], -1.0), "k_b must be at least 0"),
    R(f"{SA}.bucket_s", lambda: sa.bucket_s([float("inf")], 1.0), "ws must be finite"),
    R(f"{SA}.risk_class_k", lambda: sa.risk_class_k([1.0], [1.0], [[1.0]], 0.9), "m_cva must be at least 1.0 (MAR50.41)"),
    R(f"{SA}.risk_class_k", lambda: sa.risk_class_k([-1.0], [1.0], [[1.0]]), "k_b must be at least 0"),
    R(f"{SA}.risk_class_k", lambda: sa.risk_class_k([1.0, 2.0], [1.0], [[1.0]]), "s_b must have the same length as k_b (2)"),
    R(f"{SA}.risk_class_k", lambda: sa.risk_class_k([1.0, 2.0], [1.0, 1.0], [[1.0]]), "gamma must be a 2 x 2 matrix"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ccs", "vega", "2", 5.0, 1.0, 0.0, "A", True)), "counterparty credit spread risk has no vega capital requirement (MAR50.45, MAR50.63)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("zz", "delta", "2", 5.0, 1.0)), "risk_class 'zz' is not one of ['ir', 'fx', 'ccs', 'rcs', 'eq', 'com'] (MAR50.43)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ir", "gamma", "USD", "1y", 1.0)), "kind 'gamma' is not one of ['delta', 'vega'] (MAR50.42)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("fx", "delta", "USD", None, 1.0)), "is the reporting currency, which has no FX bucket (MAR50.59)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("fx", "delta", "EUR", "1y", 1.0)), "is not a risk factor of FX risk (one factor per currency: pass None)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ir", "delta", "USD", "3y", 1.0)), "is not an interest rate delta risk factor of 'USD'"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ir", "delta", "XYZ", "1y", 1.0)), "is not an interest rate delta risk factor of 'XYZ': ['parallel', 'inflation'] (MAR50.57)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ccs", "delta", "1", 5.0, 1.0, 0.0, "A", True)), "bucket 1 of counterparty credit spread risk is '1a' or '1b'"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ccs", "delta", "2", 5.0, 1.0, 0.0, None, True)), "name (the entity or the index) is required for a counterparty credit spread factor (MAR50.65)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ccs", "delta", "2", 5.0, 1.0, 0.0, "A", None)), "investment_grade must be True or False for a counterparty credit spread factor"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ccs", "delta", "2", 2.0, 1.0, 0.0, "A", True)), "is not one of [0.5, 1.0, 3.0, 5.0, 10.0] years (MAR50.65)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("eq", "delta", "14", None, 1.0)), "is not a bucket of equity risk (it has buckets 1 to 13)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("eq", "delta", "5", "x", 1.0)), "is not a risk factor of equity risk (one factor per bucket: pass None)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ir", "delta", "USD", "1y", 1.0), reporting=""), "reporting_currency must be a currency code"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ir", "delta", "USD", "1y", 1.0), m=0.5), "m_cva must be at least 1.0 (MAR50.41)"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ir", "delta", "USD", "1y", nan)), "s_cva must be finite"),
    R(f"{SA}.sa_cva_capital", lambda: sa.sa_cva_capital(["x"], "USD"), "sensitivities must hold Sensitivity records"),
    R(f"{SA}.sa_cva_capital", lambda: cap(S("ccs", "delta", "2", 5.0, 1.0, 0.0, "A", True), S("ccs", "delta", "2", 5.0, 1.0, 0.0, "A", False)),
      "investment_grade differs between two sensitivities of the factor"),
    R(f"{SA}.sa_cva_parameters", lambda: sa.sa_cva_parameters("zz", "delta"), "risk_class 'zz' is not one of"),
    R(f"{SA}.sa_cva_parameters", lambda: sa.sa_cva_parameters("ccs", "vega"), "counterparty credit spread risk has no vega capital requirement (MAR50.45, MAR50.63)"),
    R(f"{SA}.SaCvaParameters", lambda: sa.sa_cva_parameters("ir", "delta").risk_weight("*", "3y"), "no risk weight for bucket '*', factor '3y'"),
    R(f"{SA}.SaCvaParameters", lambda: sa.sa_cva_parameters("eq", "delta").gamma_between("1", "20"), "are not both buckets of equity risk"),
    R(f"{DR}.gross_jtd", lambda: drc.gross_jtd("flat", 1.0, 0.0, 1.0, 1.0), "direction must be 'long' or 'short'"),
    R(f"{DR}.gross_jtd", lambda: drc.gross_jtd("long", -1.0, 0.0, 1.0, 1.0), "notional must be at least 0 for a long exposure (MAR22.13)"),
    R(f"{DR}.gross_jtd", lambda: drc.gross_jtd("short", 1.0, 0.0, 1.0, 1.0), "notional must be at most 0 for a short exposure (MAR22.13)"),
    R(f"{DR}.gross_jtd", lambda: drc.gross_jtd("long", 1.0, 0.0, 1.5, 1.0), "lgd must lie in [0, 1]"),
    R(f"{DR}.gross_jtd", lambda: drc.gross_jtd("long", 1.0, 0.0, "junior", 1.0), "lgd 'junior' is not one of ['covered_bond', 'equity_or_non_senior', 'senior'] (MAR22.12)"),
    R(f"{DR}.gross_jtd", lambda: drc.gross_jtd("long", 1.0, 0.0, 1.0, -0.5), "maturity_years must be at least 0"),
    R(f"{DR}.gross_jtd", lambda: drc.gross_jtd("long", 1.0, nan, 1.0, 1.0), "pnl must be finite"),
    R(f"{DR}.net_jtd", lambda: drc.net_jtd([E("A", "banks", "BBB", "equity", 1.0)]), "bucket 'banks' is not one of ['corporates', 'sovereigns', 'local_governments'] (MAR22.22)"),
    R(f"{DR}.net_jtd", lambda: drc.net_jtd([E("A", "corporates", "BBBB", "equity", 1.0)]), "rating 'BBBB' is not one of"),
    R(f"{DR}.net_jtd", lambda: drc.net_jtd([E("A", "corporates", "BBB", "preferred", 1.0)]), "seniority 'preferred' is not one of"),
    R(f"{DR}.net_jtd", lambda: drc.net_jtd([E("A", "corporates", "BBB", True, 1.0)]), "seniority must be one of ['equity', 'non_senior_debt', 'senior_debt', 'covered_bond'] or an integer rank"),
    R(f"{DR}.net_jtd", lambda: drc.net_jtd([E("A", "corporates", "BBB", "equity", nan)]), "jtd must be finite"),
    R(f"{DR}.net_jtd", lambda: drc.net_jtd([E("A", "corporates", "BBB", "equity", 1.0), E("A", "corporates", "BB", "equity", 1.0)]),
      "one obligor has one bucket and one rating category"),
    R(f"{DR}.hedge_benefit_ratio", lambda: drc.hedge_benefit_ratio(-1.0, 0.0), "net_long_sum must be at least 0"),
    R(f"{DR}.hedge_benefit_ratio", lambda: drc.hedge_benefit_ratio(0.0, nan), "net_short_abs_sum must be finite"),
    R(f"{DR}.bucket_drc", lambda: drc.bucket_drc({"BBBB": 1.0}, {}), "rating 'BBBB' is not one of"),
    R(f"{DR}.bucket_drc", lambda: drc.bucket_drc({"BBB": -1.0}, {}), "long_by_rating must be at least 0 (a net long JTD is positive)"),
    R(f"{DR}.bucket_drc", lambda: drc.bucket_drc({}, {"BBB": 1.0}), "short_by_rating must be at most 0 (a net short JTD is negative)"),
    R(f"{DR}.drc_non_securitisation", lambda: drc.drc_non_securitisation({"banks": ({}, {})}), "bucket 'banks' is not one of"),
    R(f"{RR}.rrao", lambda: rrao.rrao([-1.0], []), "exotic_gross_notionals must be at least 0"),
    R(f"{RR}.rrao", lambda: rrao.rrao([], [nan]), "other_gross_notionals must be finite"),
    R(f"{RR}.classify_instrument", lambda: rrao.classify_instrument(exotic_underlying=False, other_residual_risk=True, back_to_back=1, listed_or_cleared=False),
      "back_to_back must be a bool"),
]
# a section that states that it has no refusal says so with this phrase (a record states its own frozen and field rules instead)
NO_REFUSAL = "no refusal"


# --- the page -----------------------------------------------------------------------------------------------------------------------

def page_text() -> str:
    return PAGE.read_text(encoding="utf-8")


def findings(text: str) -> list[str]:
    return W.section_findings(text, FUNCTIONS, RECORDS)


# --- the tests ----------------------------------------------------------------------------------------------------------------------

def test_the_names_the_pipeline_uses_are_the_measured_fifteen_and_each_has_a_section() -> None:
    """The coverage guard measured these 15 names on 2026-12-06; re-measured here from the scan of `data-pipeline/**/*.py` in the three modules."""
    used = set()
    for dotted in cover.scan(cover.pipeline_files()):
        obj = cover.resolve(dotted)
        if (inspect.isfunction(obj) or inspect.isclass(obj)) and obj.__module__ in MODULES and not obj.__name__.startswith("_"):
            used.add(f"{obj.__module__}.{obj.__name__}")
    assert len(MEASURED) == 15
    assert sorted(used - set(MEASURED) - set(FUNCTIONS) - set(RECORDS)) == [], "names the pipeline uses that this test does not list"
    assert sorted(set(MEASURED) - used) == [], "names of the measured list the pipeline no longer uses"
    secs = W.sections(page_text())
    for dotted in MEASURED:
        assert dotted in secs, f"{dotted}: no section"


def test_the_page_heads_its_version_and_has_a_section_per_name_with_units_invariants_and_golden() -> None:
    text = page_text()
    assert engine_pages.heading_version(PAGE, CONTRACT) == engine_pages.catalog_version(CONTRACT) == "2.5.0"
    assert findings(text) == []


@pytest.mark.parametrize("dotted", FUNCTIONS + RECORDS)
def test_every_name_is_importable_from_its_defining_module(dotted: str) -> None:
    module, _, name = dotted.rpartition(".")
    obj = cover.resolve(dotted)
    assert obj is not None, dotted
    assert module in MODULES
    if name in {r.rsplit(".", 1)[-1] for r in RECORDS}:
        assert inspect.isclass(obj) and dataclasses.is_dataclass(obj) and obj.__module__ == module, dotted
    else:
        assert callable(obj) and getattr(inspect.unwrap(obj), "__module__", None) == module, dotted


@pytest.mark.parametrize("dotted", [r for r in RECORDS if not r.endswith("SaCvaParameters")])
def test_a_record_is_frozen_and_the_page_states_its_fields_in_order(dotted: str) -> None:
    cls = cover.resolve(dotted)
    sec = W.sections(page_text())[dotted]
    assert cls.__dataclass_params__.frozen, dotted
    block = re.search(rf"{W.FENCE}python\n(.*?)\n{W.FENCE}", sec, re.S).group(1)
    fields = [m.group(1) for m in re.finditer(r"^    (\w+): ", block, re.M)]
    assert fields == [f.name for f in dataclasses.fields(cls)], (dotted, fields)
    assert "frozen" in sec, f"{dotted}: the section does not say the record is frozen"


@pytest.mark.parametrize("name,shown,call", NUMERIC, ids=[f"{n.rsplit('.', 2)[-2]}.{n.rsplit('.', 1)[-1]}:{s}" for n, s, _ in NUMERIC])
def test_a_numeric_golden_of_the_page_recomputes_through_the_pinned_engine(name: str, shown: str, call: Callable[[], object]) -> None:
    value = float(call())
    d = W.decimals(shown)
    assert d is not None, shown
    assert value == pytest.approx(numeric_of(shown), abs=0.5 * 10.0 ** -d + 1e-12), (name, shown, value)
    assert W.golden_findings(page_text(), [(name, shown, call)]) == []


@pytest.mark.parametrize("name,shown,call", LABELS, ids=[f"{n.rsplit('.', 1)[-1]}:{s}" for n, s, _ in LABELS])
def test_a_label_golden_of_the_page_recomputes_through_the_pinned_engine(name: str, shown: str, call: Callable[[], object]) -> None:
    assert call() == shown
    assert W.golden_findings(page_text(), [(name, f'"{shown}"', call)]) == []


def test_the_goldens_of_the_page_cover_every_function_section() -> None:
    assert {n for n, _, _ in GOLDENS} >= set(FUNCTIONS), sorted(set(FUNCTIONS) - {n for n, _, _ in GOLDENS})


@pytest.mark.parametrize("name,call,exc,text", REFUSALS, ids=[f"{n.rsplit('.', 1)[-1]}:{t[:48]}" for n, _, _, t in REFUSALS])
def test_each_refusal_the_invariants_line_states_is_raised_with_its_text(name: str, call, exc, text: str) -> None:
    stated = W.line_of(W.sections(page_text())[name], "Invariants")
    assert W.refusal_findings(call, exc, text, stated) == [], (name, text)


def test_every_function_section_states_a_refusal_or_the_absence_of_one() -> None:
    secs = W.sections(page_text())
    with_refusal = {n for n, _, _, _ in REFUSALS}
    for dotted in FUNCTIONS:
        if dotted not in with_refusal:
            assert NO_REFUSAL in W.line_of(secs[dotted], "Invariants"), dotted


# the engine's own routes against loops written here: the formulas of MAR50.53, MAR22.11 to MAR22.26 and MAR23.8 (the page's equations)

def test_the_bucket_formula_of_mar50_53_recomputes_by_an_independent_loop() -> None:
    rng = np.random.default_rng(50)
    for _ in range(60):
        n = int(rng.integers(1, 6))
        a = rng.normal(size=(n, n))
        rho = np.clip((a + a.T) / 2.0, -0.9, 0.9)
        np.fill_diagonal(rho, 1.0)
        ws_c, ws_h = rng.normal(size=n) * 10.0, rng.normal(size=n) * 3.0
        want = ref_k_b(list(ws_c), list(ws_h), rho.tolist())
        assert sa.bucket_k(ws_c, ws_h, rho) == pytest.approx(want, rel=1e-12, abs=1e-12)
    assert sa.bucket_k([11.1], [4.44], None) == pytest.approx(ref_k_b([11.1], [4.44], None), rel=1e-14)
    # the hedging disallowance sits inside the root: a perfect hedge leaves K_b = sqrt(R) |WS_hdg|, not 0
    assert sa.bucket_k([5.0], [5.0], None) == pytest.approx(0.1 * 5.0, rel=1e-14)


def test_the_cross_bucket_formula_and_the_cap_of_s_b_recompute_by_an_independent_loop() -> None:
    assert sa.risk_class_k([10.0, 20.0], [5.0, -10.0], [[1.0, 0.5], [0.5, 1.0]]) == pytest.approx(ref_k([10.0, 20.0], [5.0, -10.0], [[1, 0.5], [0.5, 1]]), rel=1e-14)
    assert sa.bucket_s([100.0, 100.0], 10.0) == 10.0 and sa.bucket_s([-100.0, -100.0], 10.0) == -10.0 and sa.bucket_s([3.0, -1.0], 10.0) == 2.0
    # a negative radicand is 0, not a complex number
    assert sa.risk_class_k([1.0, 1.0], [1.0, -1.0], [[1.0, 1.0], [1.0, 1.0]]) == pytest.approx(math.sqrt(max(0.0, 2.0 - 2.0)))


def test_the_capital_of_a_book_recomputes_by_hand_and_the_classes_are_ordered_delta_then_vega() -> None:
    res = cap(*BOOK)
    ir = ref_k_b(WS_C, WS_H, RHO2)
    fx = math.sqrt((0.11 * 150.0) ** 2 + 0.01 * (0.11 * 50.0) ** 2)
    ccs, eq = 0.05 * 300.0, 0.78 * 40.0
    assert res.k_delta == pytest.approx(ir + fx + ccs, rel=1e-12) and res.k_vega == pytest.approx(eq, rel=1e-12)
    assert res.capital == res.k_delta + res.k_vega and res.rwa == 12.5 * res.capital and res.m_cva == 1.0
    assert [(c.risk_class, c.kind) for c in res.classes] == [("ir", "delta"), ("fx", "delta"), ("ccs", "delta"), ("eq", "vega")]
    assert two_factor_k(res) == pytest.approx(ir, rel=1e-12)
    # the hedging term of the engine's own 1y weight (1.11 percent) is the one of Table 3
    assert klass(res, "ir", "delta").bucket_k["USD"] == pytest.approx(sa.bucket_k(WS_C, WS_H, RHO2), rel=1e-14)
    assert cap(*FX2).capital == pytest.approx(fx_book_k(), rel=1e-12)
    # the sum of the sensitivities of one factor is taken before the weight: two halves give the whole
    halves = cap(S("ir", "delta", "USD", "1y", 500.0, 200.0), S("ir", "delta", "USD", "1y", 500.0, 200.0), *BOOK[1:])
    assert halves.capital == pytest.approx(res.capital, rel=1e-14)
    # a currency outside the specified ones takes one parallel factor at 1.58 percent (MAR50.57)
    other = cap(S("ir", "delta", "CLP", "parallel", 1000.0), reporting="USD")
    assert other.capital == pytest.approx(0.0158 * 1000.0, rel=1e-14)
    # the multiplier scales the capital of every class linearly
    assert cap(*BOOK, m=1.5).k_delta == pytest.approx(1.5 * res.k_delta, rel=1e-12)


def test_the_gross_jtd_of_mar22_11_recomputes_over_a_grid_and_the_basel_faq_is_the_worked_example() -> None:
    for direction, notional, pnl, lgd, maturity in itertools.product(("long", "short"), (0.0, 50.0), (-80.0, -10.0, 0.0, 25.0, 90.0), (0.25, 0.75, 1.0), (0.05, 0.25, 0.6, 1.0, 3.0)):
        signed = notional if direction == "long" else -notional
        assert drc.gross_jtd(direction, signed, pnl, lgd, maturity) == pytest.approx(ref_gross(direction, signed, pnl, lgd, maturity), abs=1e-12)
    # the FAQ under MAR22.15 and MAR22.16: an index future of -10 (a one month maturity, floored at three months) and the underlying of +10
    future = drc.gross_jtd("short", -10.0, 0.0, 1.0, 1.0 / 12.0)
    underlying = drc.gross_jtd("long", 10.0, 0.0, 1.0, 0.25)
    assert (future, underlying) == (-2.5, 2.5)
    (net,) = drc.net_jtd([E("EQ-INDEX", "corporates", "BBB", "equity", future), E("EQ-INDEX", "corporates", "BBB", "equity", underlying)])
    assert net.net_long == 0.0 and net.net_short == 0.0 and future + underlying == 0.0


def test_the_net_jtd_offset_is_the_largest_the_rule_allows_over_random_books() -> None:
    """The total offset equals a brute-force search over the allocation of each short to the longs it may offset (a short offsets a long of the same or
    lower seniority, MAR22.19), written here for books of up to four exposures."""
    names = list(drc.SENIORITY)
    rng = np.random.default_rng(1911)

    def best_offset(longs: list[tuple[float, int]], shorts: list[tuple[float, int]]) -> float:
        # a fine grid over the pairwise flows is exact for integer amounts: try every integer flow matrix by recursion
        def go(i: int, left: list[float]) -> float:
            if i == len(shorts):
                return 0.0
            amount, rank = shorts[i]
            best = 0.0
            targets = [j for j, (_, lr) in enumerate(longs) if lr >= rank]

            def split(k: int, remaining: float, cur: list[float], got: float) -> None:
                nonlocal best
                if k == len(targets):
                    best = max(best, got + go(i + 1, cur))
                    return
                j = targets[k]
                for take in range(int(min(remaining, cur[j])) + 1):
                    nxt = cur.copy()
                    nxt[j] -= take
                    split(k + 1, remaining - take, nxt, got + take)

            split(0, amount, left, 0.0)
            return best

        return go(0, [a for a, _ in longs])

    for _ in range(40):
        n = int(rng.integers(2, 5))
        rows = [(float(rng.integers(1, 9)) * (1 if rng.random() < 0.5 else -1), int(rng.integers(0, 4))) for _ in range(n)]
        longs = [(v, s) for v, s in rows if v > 0]
        shorts = [(-v, s) for v, s in rows if v < 0]
        if not longs or not shorts:
            continue
        offset = best_offset(longs, shorts)
        (net,) = drc.net_jtd([E("A", "corporates", "BB", names[s], v) for v, s in rows])
        assert net.net_long == pytest.approx(sum(v for v, _ in longs) - offset, abs=1e-9)
        assert net.net_short == pytest.approx(-(sum(v for v, _ in shorts) - offset), abs=1e-9)


def test_the_bucket_requirement_and_the_total_recompute_by_an_independent_loop() -> None:
    rng = np.random.default_rng(22)
    names = list(drc.RATINGS)
    for _ in range(100):
        long_r = {r: float(rng.integers(0, 200)) for r in rng.choice(names, size=int(rng.integers(0, 5)), replace=False)}
        short_r = {r: -float(rng.integers(0, 200)) for r in rng.choice(names, size=int(rng.integers(0, 5)), replace=False)}
        assert drc.bucket_drc(long_r, short_r) == pytest.approx(ref_bucket(long_r, short_r), rel=1e-12, abs=1e-12)
    one = ({"BBB": 100.0}, {"BB": -50.0})
    res = drc.drc_non_securitisation({"corporates": one, "sovereigns": ({"AA": 150.0}, {}), "local_governments": one})
    assert res.charge == pytest.approx(ref_bucket(*one) * 2 + 0.02 * 150.0, rel=1e-14)
    # a negative zero is the net short of a bucket with nothing left to offset (compare with == 0.0, never with the sign)
    assert math.copysign(1.0, drc.net_jtd([E("A", "corporates", "BBB", "equity", 1.0)])[0].net_short) == -1.0
    # a bucket not passed has no charge and its ratio is 0
    assert drc.drc_non_securitisation({}).charge == 0.0 and drc.drc_non_securitisation({}).hedge_benefit_ratios == {b: 0.0 for b in drc.BUCKETS}


def test_the_rrao_is_a_simple_sum_with_no_offsetting_and_the_classification_is_the_truth_table_of_mar23_7() -> None:
    assert rrao.rrao([100.0, 100.0], [50.0, 50.0, 400.0]).charge == pytest.approx(0.01 * 200.0 + 0.001 * 500.0, rel=1e-15)
    assert rrao.rrao([], []).charge == 0.0

    def ref(exotic: bool, other: bool, back_to_back: bool, listed: bool) -> str:
        if back_to_back:
            return "excluded"
        if exotic:
            return "exotic"
        return "other" if other and not listed else "excluded"

    for exotic, other, b2b, listed in itertools.product((False, True), repeat=4):
        got = rrao.classify_instrument(exotic_underlying=exotic, other_residual_risk=other, back_to_back=b2b, listed_or_cleared=listed)
        assert got == ref(exotic, other, b2b, listed), (exotic, other, b2b, listed)


def test_the_parameters_the_pipeline_reads_as_data_are_the_values_the_page_states() -> None:
    text = page_text()
    assert (sa.R.value, sa.M_CVA.value, sa.RWA_FACTOR.value, sa.MAR50_IN_FORCE) == (0.01, 1.0, 12.5, "2023-01-01")
    assert sa.RISK_CLASSES == ("ir", "fx", "ccs", "rcs", "eq", "com") and sa.KINDS == ("delta", "vega")
    assert sa.IR_FACTORS_SPECIFIED == ("1y", "2y", "5y", "10y", "30y", "inflation") and sa.CCS_TENORS == (0.5, 1.0, 3.0, 5.0, 10.0)
    assert sa.SPECIFIED_CURRENCIES == ("USD", "EUR", "GBP", "AUD", "CAD", "SEK", "JPY")
    assert (sa.IR_GAMMA.value, sa.FX_GAMMA.value, sa.FX_DELTA_RISK_WEIGHT.value) == (0.5, 0.6, 0.11)
    assert {k: v.value for k, v in drc.LGD.items()} == {"equity_or_non_senior": 1.0, "senior": 0.75, "covered_bond": 0.25}
    assert tuple(drc.BUCKETS) == ("corporates", "sovereigns", "local_governments") and drc.MATURITY_FLOOR_YEARS.value == 0.25
    assert [v.value for v in drc.DEFAULT_RISK_WEIGHTS.values()] == [0.005, 0.02, 0.03, 0.06, 0.15, 0.30, 0.50, 0.15, 1.00]
    assert (rrao.RW_EXOTIC.value, rrao.RW_OTHER.value) == (0.01, 0.001)
    block = text.split("## Parameters of the three modules the pipeline reads as data", 1)
    assert len(block) == 2, "the section of the parameters is missing"
    for token in ("`sa_cva.R`", "`sa_cva.M_CVA`", "`sa_cva.RWA_FACTOR`", "`sa_cva.RISK_CLASSES`", "`sa_cva.KINDS`", "`sa_cva.IR_FACTORS_SPECIFIED`", "`sa_cva.CCS_TENORS`",
                  "`sa_cva.IR_GAMMA`", "`sa_cva.FX_GAMMA`", "`sa_cva.MAR50_IN_FORCE`", "`drc.LGD`", "`drc.BUCKETS`", "`drc.DEFAULT_RISK_WEIGHTS`", "`rrao.RW_EXOTIC`", "`rrao.RW_OTHER`"):
        assert token in block[1], token
    for number in ("0.0111", "12.5", "0.005", "0.0158", "0.001"):
        assert number in block[1], number


def test_the_page_states_no_standing_word_and_no_line_pointer_and_enough_equations() -> None:
    text = page_text()
    assert W.standing_findings(text) == []
    assert W.equation_blocks(text) >= 16 + 9, W.equation_blocks(text)  # the 16 display equations that were there, and the new ones
    new = text.split("## Module `riskvalidation/regulatory/sa_cva.py`", 1)[1]
    assert W.equation_blocks(new) >= 9, "the three new modules carry at least nine display equations"
    for paragraph in ("MAR50.53", "MAR50.51", "MAR22.11", "MAR22.23", "MAR22.25", "MAR22.19", "MAR23.8", "MAR23.7"):
        assert paragraph in new, f"the paragraph {paragraph} is not named"


def test_the_page_names_what_the_new_modules_do_not_compute() -> None:
    text = page_text()
    assert "SA-CVA, DRC and RRAO are out of scope (sizing decision D1)" not in text, "the open item that said the three are out of scope is stale"
    new = text.split("## Module `riskvalidation/regulatory/sa_cva.py`", 1)[1]
    for limit in ("securitisation", "index look-through", "MAR22.4", "compliance claim", "exotic"):
        assert limit in new, limit


def test_the_catalog_row_the_history_row_and_the_producer_tests() -> None:
    cells, history = W.catalog_row(CONTRACT)
    assert cells[1] == engine_pages.catalog_version(CONTRACT) == "2.5.0"
    assert cells[3] == "docs/contracts/engine/regulatory-api.md"
    assert re.search(rf"\| {CONTRACT} \| 2\.5\.0 \| 2026-12-06 \| .* \| minor \|", history)
    assert f"| {CONTRACT} | 2.4.1 |" in history
    node_ids = re.findall(rf"tests/contracts_w1/{re.escape(THIS)}::(\w+)", " ".join(cells))
    assert node_ids, "the row names this file's tests as its producer and consumer tests"
    module_text = Path(__file__).read_text(encoding="utf-8")
    for node in node_ids:
        assert re.search(rf"^def {node}\(", module_text, re.M), node
    assert "ImportError" in cells[8] or "pinned engine" in cells[8], "the missing-data cell states what a bake does when the pinned engine lacks a function"


def test_the_coverage_guard_finds_no_name_of_these_modules_unshown() -> None:
    unshown = [n for n in cover.measure(cover.pipeline_files())["unshown"] if cover.resolve(n).__module__ in MODULES]
    assert unshown == [], unshown


# --- the adversarial cases: each plant is found, the committed page is the control ------------------------------------------------------

def test_adversarial_the_committed_page_is_clean() -> None:
    text = page_text()
    assert findings(text) == [] and W.golden_findings(text, NUMERIC) == [] and W.standing_findings(text) == []


def test_adversarial_a_section_removed_from_a_copy_of_the_page_is_found() -> None:
    text = page_text()
    planted = W.mutated(text, f"### `{SA}.bucket_s`", "### `retired`")
    assert any("bucket_s: no section" in f for f in findings(planted)), findings(planted)
    renamed = W.mutated(text, f"### `{RR}.RraoResult`", f"### `{RR}.RraoResultx`")
    assert any("RraoResult: no section" in f for f in findings(renamed))


def test_adversarial_a_missing_def_line_or_golden_line_is_found() -> None:
    text = page_text()
    sec = W.sections(text)[f"{DR}.hedge_benefit_ratio"]
    no_def = text.replace(sec, sec.replace("def hedge_benefit_ratio(", "def hedge_benefit_ratiox(", 1), 1)
    assert any("hedge_benefit_ratio: no python block with its def" in f for f in findings(no_def))
    no_golden = text.replace(sec, sec.replace("- Golden", "- Gold", 1), 1)
    assert any("hedge_benefit_ratio: no Golden line" in f for f in findings(no_golden))


@pytest.mark.parametrize("name,shown", [(f"{SA}.bucket_k", "11.069725"), (f"{DR}.bucket_drc", "7.500000"), (f"{RR}.rrao", "2.500000")])
def test_adversarial_a_golden_changed_in_its_last_digit_is_found(name: str, shown: str) -> None:
    text = page_text()
    changed = shown[:-1] + str((int(shown[-1]) + 1) % 10)
    golden = W.line_of(W.sections(text)[name], "Golden")
    assert shown in golden
    planted = text.replace(golden, golden.replace(shown, changed), 1)
    found = W.golden_findings(planted, [g for g in NUMERIC if g[0] == name and g[1] == shown])
    assert any(shown in f for f in found), found
    value = next(call for n, s, call in NUMERIC if n == name and s == shown)()
    assert abs(float(value) - float(changed)) > 0.5e-6, "the engine does not return the changed value"


def test_adversarial_a_golden_follows_its_input_not_a_copied_literal() -> None:
    """A golden is computed: changing one input of a call moves the value away from the shown digits."""
    assert sa.bucket_k(WS_C, WS_H, RHO2) == pytest.approx(11.069725, abs=5e-7)
    assert sa.bucket_k(WS_C, WS_H, [[1.0, 0.5], [0.5, 1.0]]) != pytest.approx(11.069725, abs=5e-7)
    assert drc.bucket_drc({"BBB": 100.0}, {"BB": -50.0}) == pytest.approx(1.0, abs=5e-7)
    assert drc.bucket_drc({"BBB": 100.0}, {"BB": -60.0}) != pytest.approx(1.0, abs=5e-7)
    assert rrao.rrao([200.0], [1001.0]).charge != pytest.approx(3.0, abs=5e-7)
    assert cap(*BOOK[:-1], S("eq", "vega", "5", None, 41.0)).capital != pytest.approx(73.778889, abs=5e-7)


def test_adversarial_a_refusal_that_does_not_raise_is_found() -> None:
    inv = "`ValueError` `rw must be at least 0`"
    assert W.refusal_findings(lambda: sa.weighted_sensitivity(0.1, 1.0, 0.0), ValueError, "rw must be at least 0", inv)[0].startswith("did not raise")
    assert W.refusal_findings(lambda: sa.weighted_sensitivity(-0.1, 1.0, 0.0), ValueError, "rw must be at least 0", inv) == []
    assert any("lacks" in f for f in W.refusal_findings(lambda: sa.weighted_sensitivity(-0.1, 1.0, 0.0), ValueError, "rw must be above 0", inv))
    assert any("does not state" in f for f in W.refusal_findings(lambda: sa.weighted_sensitivity(-0.1, 1.0, 0.0), ValueError, "rw must be at least 0", "no refusal"))
    assert any("not ValueError" in f for f in W.refusal_findings(lambda: 1 / 0, ValueError, "rw", inv))


def test_adversarial_a_standing_word_and_a_line_pointer_are_found() -> None:
    text = page_text()
    assert any("standing word" in f for f in W.standing_findings(text + "\nThe classical estimator.\n"))
    assert any("standing word" in f for f in W.standing_findings(text + "\nA BS-2 method.\n"))
    assert any("line pointer" in f for f in W.standing_findings(text + "\nSee `drc.py:120`.\n"))
    assert W.standing_findings(text + f"\n{W.FENCE}python\nx = 'drc.py:120'\n{W.FENCE}\n") == []


def test_adversarial_the_coverage_guard_finds_a_section_of_this_page_removed() -> None:
    """The guard, run on a copy of the pages without the section of `net_jtd`, finds it unshown; on the committed pages it does not."""
    import os
    import shutil
    import tempfile

    folder = Path(tempfile.mkdtemp(prefix="w1-reg-", dir=os.environ.get("CAOS_TEMP_ROOT")))
    try:
        for page in cover.PAGES.glob("*.md"):
            text = page.read_text(encoding="utf-8")
            if page.name == PAGE.name:
                text = W.mutated(text, f"### `{DR}.net_jtd`", "### `retired`")
            (folder / page.name).write_bytes(text.encode("utf-8"))
        found = cover.measure(cover.pipeline_files(), folder)["unshown"]
        assert f"{DR}.net_jtd" in found, found
        assert f"{DR}.net_jtd" not in cover.measure(cover.pipeline_files())["unshown"]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
