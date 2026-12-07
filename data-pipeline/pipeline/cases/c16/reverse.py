"""The reverse stress of C16 (``c16-outputs-reverse``): the run-off multiplier at which the survival period falls to the target.

Reverse liquidity stress (dossier 05 E.5 rung 5, decision Q9): the multiplier on every segment's daily rate of a base scenario (LiST
Adverse, LiST Extreme, the fast run), capped so that no rate exceeds 1. The solve is the engine's (``riskvalidation.liquidity.reverse``,
contract 1.2.0): the threshold multiplier, the smallest m at which SP(m) is at most the target, with the survival reached there and
the survival just below it (decision X1). The engine's net liquidity position takes no inflows, so the document hands it the CBC
plus the cumulative inflows less the cumulative other outflows, which leaves the ladder's own NLP at m = 1.
"""
from __future__ import annotations

import re
from typing import Any

import numpy as np
from riskvalidation.liquidity import ladder as eladder
from riskvalidation.liquidity import reverse as ereverse
from riskvalidation.liquidity.scenarios import Scenario
from riskvalidation.validation import liquidity as val

from . import anchors
from .assumptions import txt
from .document import Shared, finding, model_summary
from .variant import BANK, UNITS, VARIANT_LABEL, Path, _tr, survival_block, survival_days

BASES = ("list-adverse", "list-extreme", "fast-run")


def effective_cbc(lad: dict[str, Any]) -> np.ndarray:
    """The CBC the engine's reverse stress takes so that its NLP is the ladder's: CBC + cumulative inflows - cumulative other outflows."""
    seg_out = np.sum([s["outflows"] for s in lad["segments"]], axis=0)
    return np.array(lad["cbc_total"]) + np.cumsum(lad["total_inflows"]) - np.cumsum(np.array(lad["total_outflows"]) - seg_out)


def _es(reason: str, target: int) -> str:
    m = re.match(r"the target of (\d+) days is not below the horizon of (\d+) days", reason)
    if m:
        return (f"El objetivo de {m.group(1)} días no es menor que el horizonte de {m.group(2)} días, así que un período de supervivencia "
                "bajo él no se puede separar de sobrevivir el horizonte: no existe un intervalo.")
    m = re.match(r"the base survival period of (\d+) days is already at or below the target", reason)
    if m:
        return f"El período de supervivencia base de {m.group(1)} días ya es menor o igual que el objetivo de {target} días."
    return f"Ningún multiplicador bajo el tope alcanza un período de supervivencia de {target} días o menos."


def _horizon_text(reason: str) -> str:
    """The engine's refusal for a target at or above the horizon, completed with why it matters (no survival period under the target
    can be told from surviving the horizon)."""
    if "not below the horizon" in reason:
        return (reason[0].upper() + reason[1:] + ", so a survival period under it cannot be separated from surviving the horizon: "
                "no bracket exists.")
    return reason[0].upper() + reason[1:] + "."


def solved_block(scn: Scenario, cbc_eff: np.ndarray, target: int) -> dict[str, Any]:
    """The solve of the engine as the ``solved`` block of a base, plus ``survival_just_below`` (the survival block at m* - 1e-6, None for
    a refusal) for the round-trip row; the document writer drops that key."""
    sol = ereverse.solve_multiplier(scn, cbc_eff, target)
    if sol.status != "solved":
        en = _horizon_text(sol.reason or "no multiplier reaches the target")
        return {"status": "refused", "multiplier": None, "survival_at_multiplier": None, "target_days": target, "round_trip_error": None,
                "refusal_reason": txt(en, _es(sol.reason or "", target)), "survival_just_below": None}
    below = sol.survival_just_below
    jb = {"kind": "survives-horizon", "day": None, "horizon_days": below.horizon} if below.survives else \
        {"kind": "day", "day": int(below.day), "horizon_days": below.horizon}
    return {"status": "solved", "multiplier": float(sol.multiplier), "survival_at_multiplier": int(sol.survival_at_multiplier), "target_days": target,
            "round_trip_error": float(sol.survival_at_multiplier - target), "refusal_reason": None, "survival_just_below": jb}


def share_at(scn: Scenario, multiplier: float, days: int) -> float:
    """The share of the opening balance the base scenario runs off in its first ``days`` days with every rate scaled to ``min(m q, 1)``
    (the engine's own scaling rule and run-off ladder)."""
    out = eladder.behavioural_outflows(scn.opening, np.minimum(multiplier * scn.rates(), 1.0))
    return float(out[:, :days].sum() / scn.opening.sum())


def _share_refusal(reason: str, target: float, days: int) -> dict[str, Any]:
    """The engine's refusal of a share not bracketed, completed with why it matters, in both languages."""
    if "not below the horizon" in reason:
        en = (f"The event horizon of {days} days is not below the horizon of the base ladder, so the base has no outflow in it that a "
              "shorter survival period could be told from: no bracket exists.")
        es = (f"El horizonte del evento de {days} días no es menor que el horizonte de la escalera de la base, así que la base no tiene una salida en él que se "
              "pueda separar de un período de supervivencia más corto: no existe un intervalo.")
    elif "already at or below" in reason:
        en = (f"The base already runs off the share of {target} of its balance within {days} days, so the multiplier that reproduces it would be at most 1, "
              "below the grid of the document.")
        es = (f"La base ya sale la proporción de {target} de su balance dentro de {days} días, así que el multiplicador que la reproduce sería a lo más 1, "
              "bajo la grilla del documento.")
    else:
        en = f"No multiplier under the cap reaches the share of {target} of the base in {days} days."
        es = f"Ningún multiplicador bajo el tope alcanza la proporción de {target} de la base en {days} días."
    return {"status": "refused", "multiplier": None, "share_at_multiplier": None, "round_trip_error": None,
            "survival_at_multiplier": None, "refusal_reason": txt(en, es)}


def share_solved_block(scn: Scenario, target_share: float, days: int, cbc_eff: np.ndarray | None = None) -> dict[str, Any]:
    """The multiplier at which the base reproduces ``target_share`` of its opening balance in ``days`` days, solved by the engine's own
    reverse-stress solve (``riskvalidation.liquidity.reverse.solve_multiplier``, ADR-0069): a flat capacity equal to the target amount is
    exhausted inside ``days`` days exactly when the cumulative outflow exceeds it, so the smallest multiplier at which the survival period is at
    most ``days`` is the smallest at which the base runs off the share. The engine's refusal logic is the document's (a share not bracketed is
    refused with its reason, never a number). ``cbc_eff`` adds the survival period of the ladder (its own capacity) at the solved multiplier."""
    capacity = np.full(scn.horizon, target_share * float(scn.opening.sum()))
    sol = ereverse.solve_multiplier(scn, capacity, days)
    if sol.status != "solved":
        return _share_refusal(sol.reason or "", target_share, days)
    m = float(sol.multiplier)
    got = share_at(scn, m, days)
    sv = None
    if cbc_eff is not None:
        out = eladder.behavioural_outflows(scn.opening, np.minimum(m * scn.rates(), 1.0)).sum(axis=0)
        sv = survival_block(eladder.net_liquidity_position(cbc_eff, out, np.zeros_like(out)))
    return {"status": "solved", "multiplier": m, "share_at_multiplier": got, "round_trip_error": got - target_share, "refusal_reason": None,
            "survival_at_multiplier": sv}


def labelled_run_block(p: Path, observed_share: float, days: int) -> dict[str, Any]:
    """K-8: the multiplier at which the fast-run base reproduces the labelled run (the Board's stated share in the event horizon), solved by
    the bake from the base's own ladder, beside the multiplier that merely brings the survival period to the event horizon (the engine's
    solve) and the ratio of the two."""
    cbc_eff = effective_cbc(p.ladder)
    sol = share_solved_block(p.scn, observed_share, days, cbc_eff)
    thr = solved_block(p.scn, cbc_eff, days)
    thr.pop("survival_just_below")
    ratio = sol["multiplier"] / thr["multiplier"] if sol["status"] == "solved" and thr["status"] == "solved" else None
    solved = sol
    return {
        "base_id": "fast-run", "anchor_id": "board-stated-share", "observed_share": observed_share, "event_horizon_days": days,
        "statement": txt(
            f"The run-off multiplier at which the calibrated fast-run base reproduces the labelled run: every segment's daily rate scaled by one multiplier "
            f"(capped so that no rate exceeds 1) until the base runs off {observed_share:.2f} of its deposit base in {days} days, the share the Board "
            "review states for 9 and 10 March 2023. The share is a label, never a forecast, and the multiplier is a threshold on the base, not a score.",
            f"El multiplicador de salidas con el que la base de corrida rápida calibrada reproduce la corrida etiquetada: la tasa diaria de cada segmento escalada por un "
            f"mismo multiplicador (limitado para que ninguna tasa supere 1) hasta que la base sale {observed_share:.2f} de su base de depósitos en {days} días, la "
            "proporción que declara la revisión de la Junta para el 9 y 10 de marzo de 2023. La proporción es una etiqueta, nunca un pronóstico, y el multiplicador es "
            "un umbral sobre la base, no un puntaje."),
        "modelled_share_at_base": share_at(p.scn, 1.0, days), "max_multiplier": round(ereverse.max_multiplier(p.scn), 6),
        "solved": solved, "survival_threshold": thr, "ratio_to_survival_threshold": ratio}


def base_block(vid: str, p: Path, conv: dict, target: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """One base of the reverse stress: the SP(m) curve on the grid of the conventions (points beyond the cap omitted), the base survival
    and the solve. Returns the block and the solve with its survival just below."""
    cbc_eff = effective_cbc(p.ladder)
    cap = ereverse.max_multiplier(p.scn)
    grid = np.array([m for m in conv["runoff_multiplier_grid"]["values"] if m <= cap])
    sv = ereverse.survival_vs_multiplier(p.scn, cbc_eff, grid)
    curve = [{"multiplier": float(m), "survival": {"kind": "survives-horizon", "day": None, "horizon_days": s.horizon} if s.survives else
              {"kind": "day", "day": int(s.day), "horizon_days": s.horizon}} for m, s in zip(grid, sv)]
    solved = solved_block(p.scn, cbc_eff, target)
    jb = solved.pop("survival_just_below")
    blk = {"base_id": vid, "parameter_set": vid, "label": txt(*VARIANT_LABEL[vid][:2]), "base_survival": curve[0]["survival"],
           "max_rate_below_one": 1.0 / cap, "max_multiplier": round(cap, 6), "curve": curve, "solved": solved}
    return blk, {"survival_just_below": jb, "solved": solved}


def reverse_document(paths: dict[str, Path], sh: Shared) -> dict[str, Any]:
    """``outputs``, ``tests``, ``impact`` and ``findings`` of the reverse-stress document."""
    conv = sh.conv
    target = conv["reverse_target_days"]["value"]
    tol = conv["round_trip_tolerance_days"]["value"]
    bases, tests = [], []
    for vid in BASES:
        blk, extra = base_block(vid, paths[vid], conv, target)
        bases.append(blk)
        s = blk["solved"]
        jb = extra["survival_just_below"]
        below = None if jb is None else (float("inf") if jb["kind"] == "survives-horizon" else float(jb["day"]))
        tests.append(_tr(val.reverse_stress_round_trip(s["multiplier"], s["survival_at_multiplier"], target, tol, survival_just_below=below), segment=vid))
        days = [survival_days(p["survival"]) for p in blk["curve"]]
        tests.append(_tr(val.survival_monotone_in_severity(days, conv["monotonicity_tolerance_days"]["value"]), segment=vid))

    def mi(b: dict[str, Any], en: str, es: str) -> dict[str, Any]:
        return {"value": b["solved"]["multiplier"], "unit": "multiple of the daily rates", "label": txt(en, es)}

    o = {"kind": "reverse-stress", "valuation_date": "2022-12-31", "currency": "USD", "units": UNITS, "bank": BANK, "conventions": conv,
         "target": {"days": target, "statement": txt(
             f"The run-off multiplier at which the survival period first falls to {target} days (dossier 05 E.5 rung 5): the threshold multiplier, the "
             "smallest one at which the survival period is at most the target, with the survival reached there.",
             f"El multiplicador de salidas con el que el período de supervivencia cae por primera vez a {target} días (dossier 05 E.5, "
             "peldaño 5): el multiplicador umbral, el menor con el que el período de supervivencia es como máximo el objetivo, con la "
             "supervivencia alcanzada allí.")},
         "cap_rule": {"each_rate_below_one": True, "statement": txt(
             "The multiplier scales every segment's daily rate and is capped so that each rate stays at most 1; a rate already at 1 stays.",
             "El multiplicador escala la tasa diaria de cada segmento y se limita para que cada tasa quede como máximo 1; una tasa que ya "
             "es 1 se mantiene.")},
         "bases": bases,
         "labelled_run": labelled_run_block(paths["fast-run"], anchors.BOARD_SHARE, conv["event_horizon_days"]["value"])}
    impact = {"multiplier_list_adverse": mi(bases[0], "Reverse-stress multiplier, LiST Adverse", "Multiplicador del estrés inverso, LiST adverso"),
              "multiplier_list_extreme": mi(bases[1], "Reverse-stress multiplier, LiST Extreme", "Multiplicador del estrés inverso, LiST extremo"),
              "multiplier_fast_run": mi(bases[2], "Reverse-stress multiplier, fast run", "Multiplicador del estrés inverso, corrida rápida")}
    findings = []
    for b in bases:
        if b["solved"]["status"] == "refused":
            findings.append(finding(f"F-liq-reverse-{b['base_id']}", "S4", ["liq.reverse_stress_round_trip"],
                                    f"The reverse stress of the {VARIANT_LABEL[b['base_id']][0]} base is refused: its ladder is shorter than the target",
                                    f"El estrés inverso de la base {VARIANT_LABEL[b['base_id']][1]} se rechaza: su escalera es menor que el objetivo"))
    return {"outputs": o, "tests": tests, "impact": impact, "findings": findings, "models": [model_summary(sh.engine_version, "reverse-stress")]}


__all__ = ["BASES", "base_block", "effective_cbc", "labelled_run_block", "reverse_document", "share_at", "share_solved_block", "solved_block"]
