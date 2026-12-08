"""The standardised approach to CVA risk (SA-CVA, MAR50.27 to MAR50.77) of the swap book, from CVA sensitivities measured by bumping.

The engine's ``sa_cva_capital`` takes net sensitivities and nothing else: the CVA sensitivities are the bank's (MAR50.31 to MAR50.36,
MAR50.47). This module measures them on the book of the case: a risk factor is shifted by its convention (a named bump with its unit),
the CVA is recomputed through the engine (``riskvalidation.ccr.cva.cva``, on the discounted EE the shifted market gives) and the
sensitivity is the change of the CVA divided by the size of the change (MAR50.47). Then ``sa_cva_capital`` aggregates them.

What the book has, and what it does not:

* interest rate delta: the swaps are valued on the Treasury zero curve; the five tenors of MAR50.56 (1, 2, 5, 10 and 30 years) are
  shifted by 1 basis point in a hat that falls to zero at the neighbouring tenors (flat beyond the first and the last), the swaps are
  re-simulated with the same random numbers and the CVA recomputed with the same counterparty spread curve. The inflation factor
  is not applicable: no swap pays an inflation rate.
* counterparty credit spread delta: the HQM-minus-Treasury spread of the one counterparty (a financial, investment grade, bucket 2 of
  MAR50.63 Table 5) is shifted by 1 basis point in the same hat over the five tenors of MAR50.65 (0.5, 1, 3, 5 and 10 years); the
  exposure does not change.
* interest rate vega: MAR50.48 requires vega sensitivities whether or not the book holds options, and the volatility shift applies to
  the volatilities that generate the risk factor paths; the model's one volatility is the Hull-White sigma, shifted by 1 percent
  relative (MAR50.58) with the same random numbers. The inflation volatility is not applicable.
* FX, reference credit spread, equity and commodity: not applicable, each with its reason; no charge is written for them.

There is no hedge in the book, so every hedge sensitivity is zero by the absence of a hedge, and the full BA-CVA of MAR50.20 equals the
reduced one (K_hedged with no hedge is K_reduced). The SA-CVA needs the supervisor's approval (MAR50.7); the document says so and no
compliance claim is made.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

import numpy as np
from riskvalidation.ccr import cva as cv
from riskvalidation.regulatory import ba_cva
from riskvalidation.regulatory import sa_cva as sa

from . import book, credit
from . import regulatory as rg

IN_FORCE = sa.MAR50_IN_FORCE
#: the bump sizes are conventions with their unit; the sizes are those the regulation prescribes (MAR50.56, MAR50.65, MAR50.58)
IR_BUMP = 1e-4
CCS_BUMP = 1e-4
VEGA_BUMP = 0.01
#: the sensitivities are checked for stability at these multiples of every bump (tests/c12/test_c12_sa_cva.py)
STABILITY_FACTORS = (0.5, 2.0)
IR_FACTORS = tuple(f for f in sa.IR_FACTORS_SPECIFIED if f != "inflation")
IR_TENORS = tuple(float(f[:-1]) for f in IR_FACTORS)
CCS_TENORS = tuple(sa.CCS_TENORS)
COUNTERPARTY = "CPTY-1"
BUCKET = "2"                       # Table 5: financials including government-backed financials (the BA-CVA sector of the case)
INVESTMENT_GRADE = True
VEGA_FACTOR = "ir_vol"


def text(en: str, es: str) -> dict[str, str]:
    return {"en": en, "es": es}


@dataclass(frozen=True)
class Inputs:
    """What the bumps need: the curve of the simulation, the counterparty spread curve, the discounted EE of the variant and the
    function that gives the discounted EE on a shifted zero curve and a scaled volatility (the simulation with the same random numbers)."""

    tenors: np.ndarray
    zeros: np.ndarray
    report: np.ndarray
    curve: credit.Curve
    lgd: float
    ee_d: np.ndarray
    ee_d_of: Callable[[np.ndarray, float], np.ndarray]


@dataclass(frozen=True)
class Factor:
    """One measured sensitivity: the factor, the size of its bump, the CVA after it and s = (CVA bumped - CVA) / bump."""

    risk_class: str
    kind: str
    factor: str
    tenor_years: float | None
    bump: float
    cva_bumped: float
    s: float


def hat(points: np.ndarray, nodes: tuple[float, ...], k: int) -> np.ndarray:
    """A shift of 1 at node k that falls linearly to 0 at the neighbouring nodes and is flat beyond the first and the last."""
    unit = np.zeros(len(nodes))
    unit[k] = 1.0
    return np.interp(points, np.array(nodes), unit)


def cva_of(ee_d: np.ndarray, spreads: np.ndarray, report: np.ndarray, lgd: float) -> float:
    """The engine's CVA of a discounted EE profile and a spread curve at 0 and the report grid (credit triangle survival)."""
    survival = cv.survival_from_spread(spreads, np.concatenate([[0.0], report]), lgd)
    return float(cv.cva(ee_d, cv.default_probabilities(survival), lgd)[0])


def base_cva(inp: Inputs) -> float:
    return cva_of(inp.ee_d, inp.curve.spreads, inp.report, inp.lgd)


def measure(inp: Inputs, scale: float = 1.0) -> list[Factor]:
    """Every sensitivity of the book at ``scale`` times each bump (1.0 is the convention; the stability test uses the multiples of
    STABILITY_FACTORS). Order: interest rate delta by tenor, counterparty credit spread delta by tenor, interest rate vega."""
    base = base_cva(inp)
    times = np.concatenate([[0.0], inp.report])
    out: list[Factor] = []
    for k, (name, tenor) in enumerate(zip(IR_FACTORS, IR_TENORS, strict=True)):
        bump = IR_BUMP * scale
        shifted = inp.zeros + bump * hat(inp.tenors, IR_TENORS, k)
        v = cva_of(inp.ee_d_of(shifted, 1.0), inp.curve.spreads, inp.report, inp.lgd)
        out.append(Factor("ir", "delta", name, tenor, bump, v, (v - base) / bump))
    for k, tenor in enumerate(CCS_TENORS):
        bump = CCS_BUMP * scale
        v = cva_of(inp.ee_d, inp.curve.spreads + bump * hat(times, CCS_TENORS, k), inp.report, inp.lgd)
        out.append(Factor("ccs", "delta", str(tenor), tenor, bump, v, (v - base) / bump))
    bump = VEGA_BUMP * scale
    v = cva_of(inp.ee_d_of(inp.zeros, 1.0 + bump), inp.curve.spreads, inp.report, inp.lgd)
    out.append(Factor("ir", "vega", VEGA_FACTOR, None, bump, v, (v - base) / bump))
    return out


def stability(inp: Inputs, scales: tuple[float, ...] = STABILITY_FACTORS) -> float:
    """The largest gap between a sensitivity at a multiple of its bump and the one at the bump, as a share of the largest |s| of its risk
    class and kind (CT-1225). A finite difference that is not stable to the bump size is not a sensitivity: the caller bounds this number."""
    base = measure(inp)
    worst = 0.0
    for scale in scales:
        other = measure(inp, scale)
        for key in {(f.risk_class, f.kind) for f in base}:
            pairs = [(f, g) for f, g in zip(base, other, strict=True) if (f.risk_class, f.kind) == key]
            top = max(abs(f.s) for f, _ in pairs)
            if top == 0.0:
                raise ValueError(f"the {key[0]} {key[1]} sensitivities are all zero: the bump does not move the CVA")
            worst = max(worst, max(abs(g.s - f.s) for f, g in pairs) / top)
    return worst


def sensitivities(factors: list[Factor]) -> list[sa.Sensitivity]:
    """The engine's records of the measured factors (no hedge: s_hdg is 0)."""
    recs = []
    for f in factors:
        if f.risk_class == "ir":
            recs.append(sa.Sensitivity("ir", f.kind, book.CURRENCY, f.factor, f.s))
        else:
            recs.append(sa.Sensitivity("ccs", "delta", BUCKET, float(f.factor), f.s, 0.0, COUNTERPARTY, INVESTMENT_GRADE))
    return recs


def capital(factors: list[Factor]) -> sa.SaCvaCapital:
    return sa.sa_cva_capital(sensitivities(factors), book.CURRENCY)


def risk_weight(f: Factor) -> float:
    if f.risk_class == "ir":
        return sa.sa_cva_parameters("ir", f.kind, True).risk_weight("*", f.factor)
    return sa.sa_cva_parameters("ccs", "delta").risk_weight(BUCKET, quality="IG")


NOT_APPLICABLE: tuple[tuple[str, str, dict[str, str]], ...] = (
    ("fx", "delta", text("The book is in one currency, the reporting currency, and MAR50.59 sets no FX bucket for it.",
                         "La cartera está en una sola moneda, la de reporte, y MAR50.59 no fija un tramo FX para ella.")),
    ("rcs", "delta", text("No swap of the book depends on a reference credit name: the counterparty credit spread is its only credit factor.",
                          "Ninguna permuta de la cartera depende de un nombre de crédito de referencia: el diferencial de crédito de la contraparte es su único factor de crédito.")),
    ("eq", "delta", text("No swap of the book references an equity price.", "Ninguna permuta de la cartera referencia un precio de acciones.")),
    ("com", "delta", text("No swap of the book references a commodity price.", "Ninguna permuta de la cartera referencia un precio de materias primas.")),
    ("fx", "vega", text("The book is in one currency, the reporting currency, and MAR50.59 sets no FX bucket for it.",
                        "La cartera está en una sola moneda, la de reporte, y MAR50.59 no fija un tramo FX para ella.")),
    ("rcs", "vega", text("No swap of the book depends on a reference credit name.", "Ninguna permuta de la cartera depende de un nombre de crédito de referencia.")),
    ("eq", "vega", text("No swap of the book references an equity price.", "Ninguna permuta de la cartera referencia un precio de acciones.")),
    ("com", "vega", text("No swap of the book references a commodity price.", "Ninguna permuta de la cartera referencia un precio de materias primas.")),
)
CCS_VEGA = ("ccs", "vega", text("MAR50.45 and MAR50.63: counterparty credit spread risk has no vega capital requirement.",
                                "MAR50.45 y MAR50.63: el riesgo de diferencial de crédito de la contraparte no tiene requerimiento de capital por vega."))
INFLATION = (
    {"risk_class": "ir", "kind": "delta", "factor": "inflation",
     "reason": text("No swap of the book pays an inflation rate.", "Ninguna permuta de la cartera paga una tasa de inflación.")},
    {"risk_class": "ir", "kind": "vega", "factor": "inflation_vol",
     "reason": text("No swap of the book pays an inflation rate, so it has no inflation volatility.",
                    "Ninguna permuta de la cartera paga una tasa de inflación, por lo que no tiene volatilidad de inflación.")},
)
APPROVAL = text("The SA-CVA needs the supervisor's approval: a bank uses the BA-CVA unless it receives that approval (MAR50.7). The "
                "number is the engine's calculator applied to sensitivities measured on a synthetic book; it is not a claim that a bank "
                "meets the conditions of MAR50.31 to MAR50.36 or may use the approach.",
                "El SA-CVA requiere la aprobación del supervisor: un banco usa el BA-CVA a menos que reciba esa aprobación (MAR50.7). El "
                "número es la calculadora del motor aplicada a sensibilidades medidas sobre una cartera sintética; no afirma que un banco "
                "cumpla las condiciones de MAR50.31 a MAR50.36 ni que pueda usar el enfoque.")
FULL_READING = text("The book has no eligible CVA hedge, so K_hedged equals K_reduced and the full BA-CVA equals the reduced one "
                    "(MAR50.20 to MAR50.25); the two are shown so that the comparison states what the full approach would change with a hedge.",
                    "La cartera no tiene cobertura de CVA elegible, así que el capital cubierto es igual al capital reducido y el BA-CVA completo es igual al "
                    "reducido (MAR50.20 a MAR50.25); se muestran los dos para que la comparación diga qué cambiaría el enfoque completo con una cobertura.")
LIMIT = text("The sensitivities are measured on the model of the case (Hull-White with a historical sigma, the independent CVA, the "
             "HQM-minus-Treasury spread), not on a CVA desk's pricing models: MAR50.31 to MAR50.36 are not met or claimed. Every bump is a "
             "named convention; the stability of the sensitivities at half and double the bump is tested.",
             "Las sensibilidades se miden con el modelo del caso (Hull-White con un sigma histórico, el CVA independiente, el diferencial "
             "HQM menos Tesoro), no con los modelos de valorización de una mesa de CVA: MAR50.31 a MAR50.36 no se cumplen ni se afirman. "
             "Cada bump es una convención con nombre; la estabilidad de las sensibilidades a la mitad y al doble del bump se prueba.")


def _conv(value: float, unit: str, paragraph: str) -> dict[str, Any]:
    return {"value": value, "unit": unit, "paragraph": paragraph, "label": "convention"}


def ba_full_block(ba: dict[str, Any]) -> dict[str, Any]:
    """The full BA-CVA (MAR50.20) of the same counterparty with no CVA hedge: K_hedged from the engine with SNH, IH and HMA zero."""
    scva = [c["scva"] for c in ba["counterparties"]]
    k_red = ba_cva.k_reduced(scva)
    k_hedged = ba_cva.k_hedged(scva, 0.0, [0.0] * len(scva))
    k_full = ba_cva.k_full(k_red, k_hedged)
    return {"paragraph": "MAR50.20 to MAR50.25", "beta": ba_cva.BETA, "hedges": text("none", "ninguna"), "k_hedged": float(k_hedged),
            "k_full": float(k_full), "capital": rg.money(ba_cva.capital(k_full)), "reading": FULL_READING}


def block(inp: Inputs, factors: list[Factor], ba: dict[str, Any], cva_amount: float) -> dict[str, Any]:
    """The ``sa_cva`` block: conventions, the measured sensitivities with their weights, K by risk class, the capital and the
    comparison with the BA-CVA. A refusal of the engine is raised with its own message (never a value in its place)."""
    base = base_cva(inp)
    if abs(base - cva_amount) > 1e-9 * max(abs(cva_amount), 1.0):
        raise ValueError(f"the CVA of the bumps' base ({base}) is not the CVA of the document ({cva_amount})")
    try:
        res = capital(factors)
    except ValueError as exc:
        raise ValueError(f"the engine's sa_cva_capital refuses the sensitivities: {exc}") from exc
    rows = [{"risk_class": f.risk_class, "kind": f.kind, "factor": f.factor, "tenor_years": f.tenor_years, "bump": f.bump,
             "cva_bumped": rg.money(f.cva_bumped), "s_cva": f.s, "s_hdg": 0.0, "risk_weight": risk_weight(f),
             "weighted_sensitivity": risk_weight(f) * f.s} for f in factors]
    classes: list[dict[str, Any]] = []
    by = {(c.risk_class, c.kind): c for c in res.classes}
    for kind in sa.KINDS:
        for rc in sa.RISK_CLASSES:
            found = by.get((rc, kind))
            if found is not None:
                classes.append({"risk_class": rc, "kind": kind, "status": "computed", "k": float(found.k), "reason": None,
                                "buckets": [{"bucket": b, "k_b": float(found.bucket_k[b]), "s_b": float(found.bucket_s[b])}
                                            for b in found.bucket_k]})
                continue
            reason = next((r for c, k_, r in (*NOT_APPLICABLE, CCS_VEGA) if (c, k_) == (rc, kind)), None)
            if reason is None:
                raise ValueError(f"risk class {rc} {kind} is neither computed nor stated not applicable")
            classes.append({"risk_class": rc, "kind": kind, "status": "not-applicable", "k": None, "reason": reason, "buckets": []})
    red = rg.money(ba["capital"]["amount"])
    return {
        "paragraph": "MAR50.27 to MAR50.77", "in_force_date": IN_FORCE, "reporting_currency": book.CURRENCY,
        "approval": {"paragraph": "MAR50.7", "required": True, "text": APPROVAL},
        "parameters": {"m_cva": res.m_cva, "m_cva_paragraph": "MAR50.41", "hedging_disallowance": sa.R.value, "rwa_factor": sa.RWA_FACTOR.value},
        "conventions": {
            "ir_delta_bump": _conv(IR_BUMP, "absolute change of the continuously compounded zero rate at a tenor (1 basis point), in a hat "
                                            "that falls to zero at the neighbouring tenors", "MAR50.56"),
            "ccs_delta_bump": _conv(CCS_BUMP, "absolute change of the counterparty credit spread at a tenor (1 basis point), in a hat "
                                              "that falls to zero at the neighbouring tenors", "MAR50.65"),
            "ir_vega_bump": _conv(VEGA_BUMP, "relative change of the Hull-White sigma (1 percent)", "MAR50.58"),
            "stability_factors": _conv(list(STABILITY_FACTORS), "multiples of every bump at which the sensitivities are tested", "MAR50.47"),
            "ir_tenors_years": _conv(list(IR_TENORS), "years", "MAR50.56"), "ccs_tenors_years": _conv(list(CCS_TENORS), "years", "MAR50.65"),
        },
        "counterparty": {"counterparty_id": COUNTERPARTY, "bucket": BUCKET, "sector": ba["counterparties"][0]["sector"],
                         "investment_grade": INVESTMENT_GRADE, "paragraph": "MAR50.63 Table 5 and MAR50.65 Table 7"},
        "cva_basis": rg.money(base), "hedges": text("none: the book holds no eligible CVA hedge, so every hedge sensitivity is zero",
                                                    "ninguna: la cartera no tiene una cobertura de CVA elegible, así que toda sensibilidad de cobertura es cero"),
        "sensitivities": rows, "factors_not_applicable": list(INFLATION), "risk_classes": classes,
        "k_delta": float(res.k_delta), "k_vega": float(res.k_vega), "capital": rg.money(res.capital), "rwa": rg.money(res.rwa),
        "comparison": {"ba_cva_reduced": {"paragraph": "MAR50.14 to MAR50.16", "k": float(ba["k_reduced"]), "capital": red,
                                          "rwa": rg.money(sa.RWA_FACTOR.value * red["amount"])},
                       "ba_cva_full": {**ba_full_block(ba), "rwa": rg.money(sa.RWA_FACTOR.value * ba_full_block(ba)["capital"]["amount"])},
                       "sa_cva": {"paragraph": "MAR50.42", "capital": rg.money(res.capital), "rwa": rg.money(res.rwa)},
                       "reading": APPROVAL},
        "limit": LIMIT}
