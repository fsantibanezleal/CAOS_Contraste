"""E10, cell K-6 of the methods-compared benchmark: does the false-alarm rate of the scale-and-level complement hold on desks unlike the one it was
calibrated on?

The complement's thresholds (``complement``) are calibrated on a null simulated from the generator at its own parameters: a log-volatility with
persistence 0.98 and dispersion 0.35, and a pricing noise of 10 percent of the factor P&L. A desk the thresholds will be applied to has its own.
This module takes the exact-model variant (no deficiency planted, so every flag is a false alarm), changes one parameter of the desk at a time, flags
it with the thresholds already calibrated on the committed null, and states the rate beside the regulatory zone's: what the held-out size is on a
desk that differs, not on the calibration desk.

Six desks, fixed before the run and not tuned: the persistence at 0.90 and 0.995, the dispersion at 0.20 and 0.50, the pricing noise at 5 and at 30
percent, each under a case seed of its own (23, which meets no committed case seed and none of the null's) at the replication count of the bake.
The statistics, the zones, the thresholds and the flags are the engine's (``riskvalidation.market``); the generator only draws the desk (CT-1305).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
from riskvalidation.market import frtb
from riskvalidation.market import pla_complement as pc

from ...core.text import number, percent
from . import complement, generator, params

CASE_SEED = 23


@dataclass(frozen=True)
class Desk:
    """One desk unlike the calibration desk: the generator parameter it replaces and the value it takes."""

    id: str
    parameter: str
    value: float
    default: float
    label: dict[str, str]


def _t(en: str, es: str) -> dict[str, str]:
    return {"en": en, "es": es}


DESKS: tuple[Desk, ...] = (
    Desk("persistence-0.90", "vol_persistence", 0.90, params.VOL_PHI, _t("Volatility persistence 0.90", "Persistencia de la volatilidad 0,90")),
    Desk("persistence-0.995", "vol_persistence", 0.995, params.VOL_PHI, _t("Volatility persistence 0.995", "Persistencia de la volatilidad 0,995")),
    Desk("dispersion-0.20", "vol_sd", 0.20, params.VOL_SD, _t("Volatility dispersion 0.20", "Dispersión de la volatilidad 0,20")),
    Desk("dispersion-0.50", "vol_sd", 0.50, params.VOL_SD, _t("Volatility dispersion 0.50", "Dispersión de la volatilidad 0,50")),
    Desk("pricing-noise-0.05", "residual_share", 0.05, params.RESIDUAL_SHARE, _t("Pricing noise 5 %", "Ruido de valoración 5 %")),
    Desk("pricing-noise-0.30", "residual_share", 0.30, params.RESIDUAL_SHARE, _t("Pricing noise 30 %", "Ruido de valoración 30 %")),
)


def measure_desk(desk: Desk, n: int, case_seed: int = CASE_SEED) -> tuple[list[pc.PLAComplementStatistics], list[str]]:
    """The engine's three complement statistics and the regulatory zone of each of the ``n`` replications of the desk."""
    stats, zones = [], []
    for i in range(n):
        rep = generator.replicate("none", i, case_seed, **{desk.parameter: desk.value})
        stats.append(pc.pla_complement_statistics(rep.hpl, rep.rtpl, complement.WINDOW))
        zones.append(frtb.pla_zone(frtb.pla_spearman(rep.hpl, rep.rtpl), frtb.pla_ks(rep.hpl, rep.rtpl)))
    return stats, zones


def _reading(desks: list[dict[str, Any]], largest: dict[str, Any], n: int) -> dict[str, str]:
    worst = next(d for d in desks if d["id"] == largest["desk_id"])
    pla = worst["flags"]["pla_amber_or_red"]["rate"]
    def p(x: float, lang: str) -> str:
        return percent(x, 1, lang=lang)

    return _t(
        f"On {len(desks)} desks that differ from the calibration desk in one parameter, {number(n, 0, lang='en')} exact-model replications each, the complement flags "
        f"between {p(min(d['flags']['family']['any']['rate'] for d in desks), 'en')} and {p(largest['rate'], 'en')} at the size of 1 % it was "
        f"calibrated to. The highest rate is on the desk with {worst['label']['en'].lower()} ({p(pla, 'en')} for the regulatory zone on the same desk): "
        "a threshold calibrated on one desk does not keep its size on every desk.",
        f"En {len(desks)} mesas que difieren de la mesa de calibración en un parámetro, {number(n, 0, lang='es')} replicaciones de modelo exacto cada una, el "
        f"complemento marca entre {p(min(d['flags']['family']['any']['rate'] for d in desks), 'es')} y {p(largest['rate'], 'es')} con el tamaño "
        f"de 1 % al que se calibró. La tasa más alta está en la mesa con {worst['label']['es'].lower()} ({p(pla, 'es')} para la zona "
        "regulatoria en la misma mesa): un umbral calibrado en una mesa no conserva su tamaño en todas.")


def block(cal: complement.Calibration, n: int, case_seed: int = CASE_SEED) -> dict[str, Any]:
    """The ``size_transfer`` member of the exact-model variant's outputs: each desk's flags with the thresholds of ``cal``."""
    desks = []
    for desk in DESKS:
        stats, zones = measure_desk(desk, n, case_seed)
        desks.append({"id": desk.id, "label": desk.label, "parameter": desk.parameter, "value": desk.value, "calibration_value": desk.default,
                      "flags": complement._flag_block(stats, zones, cal)})
    top = max(desks, key=lambda d: d["flags"]["family"]["any"]["rate"])
    largest = {"desk_id": top["id"], "rate": top["flags"]["family"]["any"]["rate"]}
    return {"plan_id": complement.PLAN_ID, "engine_function": complement.ENGINE_FUNCTION, "case_seed": int(case_seed), "n_replications": int(n),
            "window_days": complement.WINDOW, "size": complement.SIZE, "correction": complement.CORRECTION,
            "thresholds_family": complement._thresholds(cal.family), "desks": desks, "largest": largest, "reading": _reading(desks, largest, n)}
