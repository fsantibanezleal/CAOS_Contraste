"""The published e-backtests of VaR and of expected shortfall on the C11 windows (BL-121, method M-39).

Wang, Wang and Ziegel (2022), E-backtesting, arXiv 2209.00991, give two backtest e-statistics, one for the value at risk (equation (1)) and
one for the expected shortfall given its value at risk (equation (3), Theorem 1), and an e-process that multiplies the bets placed on them
(equation (7)). ``riskvalidation.validation.sequential.e_backtest`` implements them; this module runs the two functions on every model, tail
level and window of C11, reads the paper's quantities off the result and arranges them into the ``outputs.e_backtests`` block and the test
rows of the window document. It computes no statistic of its own: the e-statistics, the bets and the e-process are the engine's.

What the document carries per model, tail level and measure, as the paper reports: the e-value at the last day, the largest e-value the
process reached and the day it did, the first day it reached each alert threshold (2, 5 and 10 of the paper and 20, the engine's default
monitor of size 5 percent, the threshold that lights the test row), the betting method with its options, and the path of the process (its log,
one value a day) only where the window publishes its realised loss: a window whose loss is withheld (licence class derived-only) commits the
summary and no daily series, because the bets and the e-statistics are functions of the loss.

Edge cases, each stated in the document and never filled: a model that forecasts no ES has no expected-shortfall e-backtest (the equation (3)
needs the ES forecast), a model whose ES is undefined on some days has none either (the engine refuses a missing forecast and a gap would
break the time order of the bets), a process that never reaches a threshold records no day and says so, an empty window carries the engine's
message, and an infinite e-value (the paper's convention 1/0 = infinity) is a reading of kind ``infinite`` with no number, never the clipped
double the engine's test row would hold.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
from riskvalidation.validation.sequential import e_backtest_es, e_backtest_var
from riskvalidation.validation.sequential.monitor import detection_time

#: the e-process of the paper's Section 5.1 default (Sections 5.2 and 8), the closed-form solver the paper uses in its simulations, the cap of Remark 7
#: and no window (all past days); the engine's own defaults, written here so the document states them
METHOD = "GREM"
SOLVER = "taylor"
GAMMA = 0.5
WINDOW: int | None = None
#: the alert thresholds: 2, 5 and 10 are the paper's (minor, substantial and strong evidence, Remark 3 and Section 7), 20 is the engine's default monitor (size 0.05)
THRESHOLDS = (2, 5, 10, 20)
#: the threshold that lights the test row and the summary reads (the engine's default alpha_level 0.05)
DECISION = 20
#: log E above this is not an e-value a double can hold; the engine clips its test row there
MAX_LOG = 700.0
TEST_IDS = {"var": "sequential.e_backtest_var", "es": "sequential.e_backtest_es"}
SOURCE = "Wang, Wang and Ziegel (2022), E-backtesting, arXiv 2209.00991"
MEASURES = ("var", "es")


def _t(en: str, es: str) -> dict[str, str]:
    return {"en": en, "es": es}


def r9(x: float) -> float:
    """Nine significant digits, the precision the writer keeps, so a reading recomputes from the stored arrays."""
    return float(f"{x:.9g}")


THRESHOLD_LABEL = {
    2: _t("minor evidence", "evidencia menor"),
    5: _t("substantial evidence", "evidencia sustancial"),
    10: _t("strong evidence", "evidencia fuerte"),
    20: _t("rejection at the 5 percent level", "rechazo al nivel de 5 por ciento"),
}


def method_block() -> dict[str, Any]:
    """The method as the document states it: the source, the betting rule with its options and the alert thresholds."""
    return {
        "id": "e-backtest-wang-wang-ziegel-2022",
        "title": _t("E-backtests of value at risk and expected shortfall", "Pruebas retrospectivas-e del valor en riesgo y de la pérdida esperada en cola"),
        "source": SOURCE,
        "engine_ids": [TEST_IDS["var"], TEST_IDS["es"]],
        "betting": {"method": METHOD, "solver": SOLVER, "gamma": GAMMA, "window": WINDOW, "weights": "equal"},
        "thresholds": [{"threshold": k, "alpha_level": 1.0 / k, "label": THRESHOLD_LABEL[k]} for k in THRESHOLDS],
        "decision_threshold": DECISION,
        "description": _t(
            "Each day the tester bets a share of its wealth, at most one half, on the backtest e-statistic of the forecast and keeps the rest. For the value at risk the "
            "e-statistic is the indicator of a loss above the forecast divided by the tail probability (equation 1 of the paper); for the expected shortfall it is the "
            "excess of the loss over the value at risk divided by the tail probability times the gap between the expected shortfall forecast and the value at risk "
            "forecast (equation 3 and Theorem 1). The bet is chosen from the days before the one it is paid on, by the equal mixture of the two growth-rate rules of "
            "the paper. The wealth is an e-process: if the forecast does not understate the risk it is a non-negative supermartingale that starts at 1, and by "
            "Ville's inequality the chance that it ever reaches a threshold is at most one over the threshold, however often it is read. The test is one-sided: it "
            "reads understated risk only.",
            "Cada día el evaluador apuesta una parte de su riqueza, como máximo la mitad, al estadístico-e de la prueba retrospectiva del pronóstico y conserva el resto. "
            "Para el valor en riesgo el estadístico-e es el indicador de una pérdida sobre el pronóstico dividido por la probabilidad de cola (ecuación 1 del artículo); "
            "para la pérdida esperada en cola es el exceso de la pérdida sobre el valor en riesgo dividido por la probabilidad de cola por la diferencia entre el "
            "pronóstico de la pérdida esperada y el del valor en riesgo (ecuación 3 y Teorema 1). La apuesta se elige con los días anteriores al que se paga, por la "
            "mezcla equiponderada de las dos reglas de crecimiento del artículo. La riqueza es un proceso-e: si el pronóstico no subestima el riesgo es una "
            "supermartingala no negativa que parte en 1 y, por la desigualdad de Ville, la probabilidad de que alcance un umbral alguna vez es a lo más uno sobre el "
            "umbral, por muchas veces que se lea. La prueba es de un lado: solo lee el riesgo subestimado."),
        "conventions": _t(
            "A hit is a loss strictly above the value at risk forecast. A day with no bet contributes a factor of 1, and the first day bets nothing. When the expected "
            "shortfall forecast equals the value at risk forecast the paper sets 0/0 = 1 and 1/0 = infinity; an infinite e-value is written as an infinite reading, never "
            "as a number. A reading beyond what a double holds keeps its logarithm and no value.",
            "Un exceso es una pérdida estrictamente sobre el pronóstico del valor en riesgo. Un día sin apuesta aporta un factor 1 y el primer día no apuesta. Cuando el "
            "pronóstico de la pérdida esperada es igual al del valor en riesgo el artículo fija 0/0 = 1 y 1/0 = infinito; un valor-e infinito se escribe como una lectura "
            "infinita, nunca como un número. Una lectura más allá de lo que cabe en un doble conserva su logaritmo y no su valor."),
        "null": {
            "var": _t("The value at risk forecast is not below the true conditional value at risk on any day.",
                      "El pronóstico del valor en riesgo no está por debajo del valor en riesgo condicional verdadero en ningún día."),
            "es": _t("The expected shortfall forecast is not below the true conditional expected shortfall and the value at risk forecast equals the true one on every day.",
                     "El pronóstico de la pérdida esperada en cola no está por debajo de la verdadera condicional y el pronóstico del valor en riesgo es igual al verdadero en todos los días."),
        },
    }


def reading(log_e: float) -> dict[str, Any]:
    """An e-value as the document writes it: its value and logarithm when a double holds it, the logarithm alone beyond that, and the kind
    ``infinite`` with neither for an infinite one (the paper's 1/0 = infinity)."""
    if math.isinf(log_e) and log_e > 0:
        return {"e_value": None, "log_e": None, "kind": "infinite"}
    if log_e > MAX_LOG:
        return {"e_value": None, "log_e": r9(log_e), "kind": "beyond-double"}
    return {"e_value": r9(math.exp(log_e)), "log_e": r9(log_e), "kind": "finite"}


def _no_es_reason(forecasts_es: bool, n_undefined: int) -> dict[str, str]:
    if not forecasts_es:
        return _t("The model forecasts no expected shortfall, so there is no expected shortfall e-backtest: its e-statistic needs the expected shortfall forecast.",
                  "El modelo no pronostica la pérdida esperada en cola, así que no hay prueba retrospectiva-e de la pérdida esperada: su estadístico-e necesita ese pronóstico.")
    return _t(f"The expected shortfall is undefined on {n_undefined} days, and the e-process needs a forecast every day to keep the time order of its bets.",
              f"La pérdida esperada en cola no está definida en {n_undefined} días, y el proceso-e necesita un pronóstico cada día para mantener el orden de sus apuestas.")


def _crossings(log_e: np.ndarray, dates: list[str]) -> list[dict[str, Any]]:
    out = []
    for k in THRESHOLDS:
        day = detection_time(log_e, 1.0 / k)
        out.append({"threshold": k, "alpha_level": 1.0 / k, "day": day, "date": None if day is None else dates[day - 1],
                    "reason": None if day is not None else _t(
                        f"The process never reached {k} in this window: no day is recorded.",
                        f"El proceso nunca llegó a {k} en esta ventana: no se registra ningún día.")})
    return out


def evaluate(model_id: str, alpha: float, measure: str, loss: np.ndarray, var: np.ndarray, es: np.ndarray, dates: list[str], *,
             forecasts_es: bool, with_path: bool) -> tuple[dict[str, Any], dict[str, Any]]:
    """``(row, test row)`` of one model, tail level and measure.

    ``loss``, ``var`` and ``es`` are the rounded positive-loss arrays of the window (``es`` NaN where undefined); ``with_path`` is whether the
    window publishes its realised loss, hence a daily series. The engine runs once with its default monitor size (0.05); the thresholds are read
    off the same path."""
    segment = f"alpha={alpha}"
    base = {"model_id": model_id, "alpha": alpha, "measure": measure}
    n = int(loss.size)
    undefined = int(np.sum(~np.isfinite(es))) if measure == "es" else 0
    reason = None
    if measure == "es" and (not forecasts_es or undefined):
        reason = _no_es_reason(forecasts_es, undefined)
    empty = e_backtest_var([], [], alpha) if measure == "var" else e_backtest_es([], [], [], alpha)
    if reason is None and n == 0:   # the engine's own message for a series with nothing to bet on
        reason = _t(f"The window has no forecast day; the engine reports: {empty.to_test_result().notes}.",
                    "La ventana no tiene días de pronóstico; el motor informa: no evaluado: sin observaciones.")
    if reason is not None:
        test = empty.to_test_result(model_id, segment).to_dict()
        if n:   # the note of the row: short, one sentence per cause, so a Spanish view can read it whole
            test["notes"] = ("not evaluated: the model forecasts no expected shortfall" if not forecasts_es
                             else f"not evaluated: the expected shortfall is undefined on {undefined} days")
        test["n"], test["n_events"] = n, None
        row = {**base, "status": "not-evaluated", "reason": reason, "n_days": n, "n_hits": None, "bets_from_day": None, "n_bet_days": None,
               "final": None, "maximum": None, "maximum_day": None, "anytime_p_value": None, "crossings": [], "path": None}
        return row, test
    res = e_backtest_var(loss, var, alpha) if measure == "var" else e_backtest_es(loss, var, es, alpha)
    log_e = np.asarray(res.log_e, dtype=float)
    top = float(log_e.max())
    bets = np.asarray(res.betting, dtype=float)
    first_bet = np.flatnonzero(bets > 0.0)
    infinite_days = np.flatnonzero(np.isposinf(log_e))
    row = {**base, "status": "evaluated", "reason": None, "n_days": n, "n_hits": int(res.extras["n_hits"]),
           "bets_from_day": int(first_bet[0]) + 1 if first_bet.size else None, "n_bet_days": int(first_bet.size),
           "final": reading(float(log_e[-1])), "maximum": reading(top), "maximum_day": int(np.argmax(log_e)) + 1,
           "anytime_p_value": r9(res.anytime_p_value), "crossings": _crossings(log_e, dates),
           "path": {"log_e": [None if math.isinf(float(v)) else r9(float(v)) for v in log_e], "n_infinite_days": int(infinite_days.size)} if with_path else None}
    test = res.to_test_result(model_id, segment).to_dict()
    test["n_events"] = row["n_hits"]
    if top > MAX_LOG:  # the engine clips the statistic at exp(700); a clipped number is not the e-value, so the row keeps none
        test["statistic"] = None
        test["metric"] = None if float(log_e[-1]) > MAX_LOG else test["metric"]
        test["notes"] = (test["notes"] + "; the e-value is beyond what a double holds or infinite: the reading in the document carries its logarithm").strip("; ")
    for k in ("statistic", "metric"):  # a number the document rounds, so the row recomputes from the stored path
        if test[k] is not None:
            test[k] = r9(test[k])
    return row, test


def summary(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per measure, tail level and threshold: the models evaluated, the models whose process reached it and the median first day among those."""
    out = []
    for measure in MEASURES:
        for alpha in sorted({r["alpha"] for r in rows}):
            ev = [r for r in rows if r["measure"] == measure and r["alpha"] == alpha and r["status"] == "evaluated"]
            n_all = sum(1 for r in rows if r["measure"] == measure and r["alpha"] == alpha)
            for k in THRESHOLDS:
                days = [c["day"] for r in ev for c in r["crossings"] if c["threshold"] == k and c["day"] is not None]
                out.append({"measure": measure, "alpha": alpha, "threshold": k, "n_models": n_all, "n_evaluated": len(ev), "n_flagged": len(days),
                            "median_first_day": r9(float(np.median(days))) if days else None})
    return out


def block(rows: list[dict[str, Any]], with_path: bool) -> dict[str, Any]:
    """``outputs.e_backtests``: the method, the rows and the per-threshold summary, with the status of the daily paths."""
    paths = ({"status": "included", "reason": None} if with_path else
             {"status": "withheld-derived-only", "reason": _t(
                 "The realised loss of this window is withheld (a derived-only source), and the bets and the e-statistics are functions of the loss: the window commits "
                 "the readings and no daily path of the process.",
                 "La pérdida realizada de esta ventana está retenida (una fuente solo derivada), y las apuestas y los estadísticos-e son funciones de la pérdida: la "
                 "ventana publica las lecturas y ninguna trayectoria diaria del proceso.")})
    return {"method": method_block(), "paths": paths, "summary": summary(rows), "rows": rows}
