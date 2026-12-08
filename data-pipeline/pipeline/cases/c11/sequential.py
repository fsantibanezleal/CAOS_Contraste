"""The e-process monitors on the real windows of C11 (unit E10, cell K-3 of the methods-compared benchmark; BS-15 of the method tiers).

C22 measures the sequential monitors of the engine (``riskvalidation.validation.sequential``) against the fixed-window tests on streams of
known truth. This module reads the same rules on the streams that have none: the exceedance days of every model of the ladder, at both tail
levels, in each window, from the strictly rolling forecasts the document already holds. A real window has no known truth, so the block says
*when* each rule first fires, never which rule is right.

Seven rules, each read every day and each answered with the first day (1-based, in the window) it fires, or no day:

- the engine's monitors, size 5 percent (they fire when the process reaches 1 / 0.05 = 20, Ville's inequality): the rate e-process, the
  clustering e-process and their average (the battery);
- the fixed-window comparators read every day (``cases.hit_monitors``): Kupiec's proportion-of-failures test on all days so far (from day 50,
  the engine evaluation's convention), the same test on the trailing 250 days, the Basel traffic light of the trailing 250 days (a 99 percent
  rule) and Christoffersen's independence test on the trailing 250 days.

A rule that needs more days than the window has is stated as not run, with its reason; a model that never fires has no day and says so. Nothing
here computes a statistic of its own: the e-processes and the Basel count are the engine's, the comparators are the ones C22 measures.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from riskvalidation.validation.sequential import detection_time, eprocess_battery, var_hit_clustering_eprocess, var_hit_eprocess

from ..hit_monitors import basel_first_non_green, first_true, independence_reject, kupiec_reject

ENGINE = "riskvalidation.validation.sequential"
ALPHA_LEVEL = 0.05
THRESHOLD = 1.0 / ALPHA_LEVEL
FIRST_LOOK = 50          # the growing-window Kupiec test is read from day 50
WINDOW = 250             # the trailing window of Kupiec, the traffic light and the independence test
TRAFFIC_LIGHT_ALPHA = 0.01


def t(en: str, es: str) -> dict[str, str]:
    return {"en": en, "es": es}


#: id, kind, label (the order of the readings of every row)
RULES: tuple[tuple[str, str, dict[str, str]], ...] = (
    ("e_rate", "monitor", t("Rate e-process", "Proceso e de tasa")),
    ("e_cluster", "monitor", t("Clustering e-process", "Proceso e de agrupamiento")),
    ("e_battery", "monitor", t("Battery e-process", "Proceso e de batería")),
    ("kupiec_cumulative", "comparator", t("Kupiec POF on all days so far", "Kupiec POF sobre todos los días hasta la fecha")),
    ("kupiec_trailing", "comparator", t("Kupiec POF on the trailing 250 days", "Kupiec POF sobre los últimos 250 días")),
    ("traffic_light", "comparator", t("Basel traffic light (5 exceptions)", "Semáforo de Basilea (5 excepciones)")),
    ("independence_trailing", "comparator", t("Christoffersen independence test on the trailing 250 days",
                                             "Prueba de independencia de Christoffersen sobre los últimos 250 días")),
)


def method() -> dict[str, Any]:
    return {
        "id": "e-process-monitors", "engine": ENGINE, "alpha_level": ALPHA_LEVEL, "threshold": THRESHOLD, "first_look": FIRST_LOOK, "window": WINDOW,
        "rules": [{"id": i, "kind": k, "label": dict(lab)} for i, k, lab in RULES],
        "description": t(
            "Each model's exceedance days are read as a stream, one day at a time. The three e-processes start at 1 and fire the first time they "
            "reach 20, so their size is at most 5 % however often they are read; the four comparators are the fixed-window tests a desk "
            "reads every day. A window has no known truth: the table says on which day each rule fires, never which one is right.",
            "Los días de exceso de cada modelo se leen como una serie, un día a la vez. Los tres procesos e parten en 1 y señalan la primera vez "
            "que llegan a 20, por lo que su tamaño es a lo más 5 % sin importar cuán seguido se lean; los cuatro comparadores son las "
            "pruebas de ventana fija que una mesa lee todos los días. Una ventana no tiene verdad conocida: la tabla dice en qué día señala "
            "cada regla, nunca cuál acierta."),
    }


def _short(rule: str, need: int, n: int) -> dict[str, str]:
    return t(f"The window has {n} forecast days, fewer than the {need} this rule reads.",
             f"La ventana tiene {n} días de pronóstico, menos de los {need} que lee esta regla.")


def _days(path: np.ndarray) -> int | None:
    return detection_time(path, ALPHA_LEVEL)


def _first(mask: np.ndarray, start: int = 0) -> int | None:
    d = float(first_true(mask[None, :], start)[0])
    return None if math.isinf(d) else int(d)


def read_model(h: np.ndarray, alpha: float) -> dict[str, tuple[str, int | None, dict[str, str] | None]]:
    """``{rule: (status, first day, reason)}`` of one exceedance stream at one tail level."""
    n = int(h.size)
    rate = var_hit_eprocess(h, alpha, alpha_level=ALPHA_LEVEL)
    clus = var_hit_clustering_eprocess(h, alpha, alpha_level=ALPHA_LEVEL)
    out: dict[str, tuple[str, int | None, dict[str, str] | None]] = {
        "e_rate": ("evaluated", _days(rate.log_e), None),
        "e_cluster": ("evaluated", _days(clus.log_e), None),
        "e_battery": ("evaluated", _days(eprocess_battery({"rate": rate, "cluster": clus}, alpha_level=ALPHA_LEVEL).log_e), None),
    }
    batch = h[None, :].astype(float)
    if n >= FIRST_LOOK:
        cum = np.cumsum(batch, axis=1)
        reject = kupiec_reject(cum, np.broadcast_to(np.arange(1, n + 1, dtype=float), cum.shape), alpha, ALPHA_LEVEL)
        out["kupiec_cumulative"] = ("evaluated", _first(reject[0], FIRST_LOOK - 1), None)
    else:
        out["kupiec_cumulative"] = ("not-run", None, _short("kupiec_cumulative", FIRST_LOOK, n))
    if n >= WINDOW:
        c0 = np.concatenate([np.zeros((1, 1)), np.cumsum(batch, axis=1)], axis=1)
        trailing = c0[:, WINDOW:] - c0[:, :-WINDOW]
        reject = np.zeros((1, n), dtype=bool)
        reject[:, WINDOW - 1:] = kupiec_reject(trailing, np.full(trailing.shape, float(WINDOW)), alpha, ALPHA_LEVEL)
        out["kupiec_trailing"] = ("evaluated", _first(reject[0]), None)
        out["independence_trailing"] = ("evaluated", _first(independence_reject(batch, WINDOW, ALPHA_LEVEL)[0]), None)
    else:
        out["kupiec_trailing"] = ("not-run", None, _short("kupiec_trailing", WINDOW, n))
        out["independence_trailing"] = ("not-run", None, _short("independence_trailing", WINDOW, n))
    if abs(alpha - TRAFFIC_LIGHT_ALPHA) > 1e-12:
        out["traffic_light"] = ("not-run", None, t("The Basel traffic light is a rule of the 99 percent VaR; this level is not 99 percent.",
                                                  "El semáforo de Basilea es una regla del VaR al 99 por ciento; este nivel no es 99 por ciento."))
    elif n >= WINDOW:
        out["traffic_light"] = ("evaluated", _first_day(basel_first_non_green(batch.astype(int))[0][0]), None)
    else:
        out["traffic_light"] = ("not-run", None, _short("traffic_light", WINDOW, n))
    return out


def _first_day(x: float) -> int | None:
    return None if math.isinf(x) else int(x)


def row(model_id: str, alpha: float, exceedance_days: list[int], n_days: int, dates: list[str]) -> dict[str, Any]:
    h = np.zeros(n_days, dtype=int)
    h[list(exceedance_days)] = 1
    read = read_model(h, alpha)
    readings = []
    for rule, _kind, _label in RULES:
        status, day, reason = read[rule]
        readings.append({"rule": rule, "status": status, "first_day": day, "date": None if day is None else dates[day - 1], "reason": reason})
    return {"model_id": model_id, "alpha": alpha, "n_days": n_days, "n_exceedances": int(h.sum()), "readings": readings}


def summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per tail level and rule: the models, those the rule ran on, those it fired on, the median and the earliest first day among them."""
    out = []
    for alpha in sorted({r["alpha"] for r in rows}):
        for rule, _kind, _label in RULES:
            reads = [x for r in rows if r["alpha"] == alpha for x in r["readings"] if x["rule"] == rule]
            fired = sorted(x["first_day"] for x in reads if x["first_day"] is not None)
            out.append({"alpha": alpha, "rule": rule, "n_models": len(reads), "n_evaluated": sum(x["status"] == "evaluated" for x in reads),
                        "n_flagged": len(fired), "median_first_day": float(np.median(fired)) if fired else None,
                        "first_day_min": fired[0] if fired else None})
    return out


def block(models: list[dict[str, Any]], n_days: int, dates: list[str]) -> dict[str, Any]:
    """The ``outputs.sequential`` block of a window from its ``outputs.models`` (the exceedance days of every model and level)."""
    rows = [row(m["model_id"], lv["alpha"], lv["exceedance_days"], n_days, dates) for m in models for lv in m["by_level"]]
    return {"method": method(), "rows": rows, "summary": summary(rows)}
