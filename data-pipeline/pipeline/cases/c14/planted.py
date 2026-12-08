"""K-11: the planted histories of the behavioural breach test, as a document of C14 (``c14-outputs-planted``).

A stated behavioural parameter (a core maturity in years, starting at 4) lives over 12 quarters with a breach chain (stationary prevalence ``p``,
persistence 0.8), changes that have nothing to do with a breach (a rate ``lam`` per quarter), and, in the alternative arm, a lengthening at each breach
date with probability ``pi_m`` (at least one). Both arms share the breach chain and the unrelated changes (paired). Every history has at least one
breach after its first date. Each rule is scored on the same histories: the engine's ``irrbb.behavioural_change_at_breach``, the plain stability
reading (any change), three published tests of the signed or absolute changes against the breach flags (Fisher exact, Mann-Whitney, Welch), and two
tests of a shift in the level (a break at an unknown date, with and without the requirement that the break date be a breach date), calibrated at 5 percent
by the conformal quantile of their statistic on null histories of the cell that no test history shares.

The engine's test and the three published tests (``scipy.stats``) are called, not re-implemented; the generator of the histories, the shift statistic
(a supremum-t over the single break date) and the interval and area statistics are the design of the experiment. Nothing is read from a manuscript
file: the document is computed from the seeds ``[seed, cell, block, history]`` and ``[seed, cell, 1000, history]``.
"""
from __future__ import annotations

import math
import os
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import numpy as np
from scipy import stats

from ...core.text import percent
from .slotting import t

SEED = 7101
T_QUARTERS = 12
ALPHA = 0.05
STAY = 0.8
BLOCKS = 5
PER_BLOCK = 800
N_CAL = 1000
LAMS = (0.05, 0.10, 0.20)
PREVS = (0.10, 0.25, 0.50)
PI_M = 0.5
SWEEP_PI = (0.25, 1.0)
SWEEP_BASE = (0.10, 0.25)
SHIFT_MIN_SEGMENT = 3
AUC_REPS = 500
DETECTORS = ("engine", "any_change", "fisher", "mannwhitney", "welch", "shift", "shift_at_breach")
SHIFT_DETECTORS = ("shift", "shift_at_breach")
PARAMETER_START = 4.0
PARAMETER_FLOOR = 0.5

#: the rules in words, in both languages, with the reference of each
RULES = {
    "engine": ("Breach test, as the engine reads a stated parameter", "Prueba de brecha, como el motor lee un parámetro declarado", "riskvalidation.validation.irrbb.behavioural_change_at_breach"),
    "any_change": ("Any change of the parameter (the plain stability reading)", "Cualquier cambio del parámetro (la lectura simple de estabilidad)", "BCBS d368 stability reading"),
    "fisher": ("Fisher exact test on the flag counts", "Prueba exacta de Fisher sobre los conteos de alertas", "scipy.stats.fisher_exact"),
    "mannwhitney": ("Mann-Whitney U test on the parameter", "Prueba U de Mann-Whitney sobre el parámetro", "scipy.stats.mannwhitneyu"),
    "welch": ("Welch t test on the parameter", "Prueba t de Welch sobre el parámetro", "scipy.stats.ttest_ind"),
    "shift": (f"Break in level at an unknown date (conformal, {percent(ALPHA, None, lang='en')})", f"Quiebre de nivel en una fecha desconocida (conformal, {percent(ALPHA, None, lang='es')})", "supremum-t of a single break, conformal quantile"),
    "shift_at_breach": (f"Break in level restricted to breach dates (conformal, {percent(ALPHA, None, lang='en')})", f"Quiebre de nivel restringido a fechas de brecha (conformal, {percent(ALPHA, None, lang='es')})", "supremum-t of a single break on a breach date, conformal quantile"),
}


def dates(n: int) -> np.ndarray:
    """Quarterly dates for the engine (strictly increasing; only the order matters to the test)."""
    return np.datetime64("2019-01-01", "D") + 91 * np.arange(n)


def breach_chain(rng: np.random.Generator, n: int, prevalence: float, stay: float = STAY, min_breaches: int = 1) -> np.ndarray:
    """A two-state Markov chain of breach flags with stationary prevalence ``prevalence`` and ``P(b_t=1 | b_{t-1}=1) = stay``, redrawn until at least
    ``min_breaches`` of the dates after the first are breached (the test can flag nothing otherwise)."""
    enter = prevalence * (1.0 - stay) / (1.0 - prevalence)
    while True:
        b = np.empty(n, dtype=bool)
        b[0] = rng.random() < prevalence
        for k in range(1, n):
            b[k] = rng.random() < (stay if b[k - 1] else enter)
        if int(b[1:].sum()) >= min_breaches:
            return b


def plant_dates(rng: np.random.Generator, b: np.ndarray, prob: float) -> np.ndarray:
    """The breach dates (after the first) at which an assumption is changed to address the breach: each with probability ``prob``, at least one
    (a uniformly chosen breach date when none is drawn). A boolean mask of the dates."""
    cand = np.flatnonzero(b)
    cand = cand[cand >= 1]
    mask = np.zeros(b.size, dtype=bool)
    mask[cand[rng.random(cand.size) < prob]] = True
    if not mask.any():
        mask[rng.choice(cand)] = True
    return mask


def stated_draws(rng: np.random.Generator, n: int, rate: float) -> dict[str, np.ndarray]:
    """The random numbers of one stated parameter, drawn once so that the history without and with a planted change share them: the dates and the
    signed amounts of the changes that have nothing to do with a breach (each date with probability ``rate``, 0.25 to 1.0 years of random sign) and
    the amount a planted change would add (0.5 to 2.0 years, lengthening)."""
    chg = rng.random(n) < rate
    amount = rng.choice([-1.0, 1.0], n) * rng.uniform(0.25, 1.0, n)
    return {"innocent": np.where(chg, amount, 0.0), "planted": rng.uniform(0.5, 2.0, n)}


def stated_history(draws: dict[str, np.ndarray], planted: np.ndarray | None) -> np.ndarray:
    """A stated parameter (a core maturity, years) starting at 4: at each date it moves by the unrelated amount, plus the planted amount at a planted
    date, with a floor of 0.5 years."""
    n = draws["innocent"].size
    th = np.empty(n)
    th[0] = PARAMETER_START
    for k in range(1, n):
        d = draws["innocent"][k] + (draws["planted"][k] if planted is not None and planted[k] else 0.0)
        th[k] = max(th[k - 1] + d, PARAMETER_FLOOR)
    return th


def shift_statistic(theta: np.ndarray) -> tuple[float, int]:
    """The one-sided supremum-t statistic of a single upward shift in the level of a series (the Quandt-Andrews family of tests of a break at an
    unknown date): for each first date ``tau`` of a new regime (at least ``SHIFT_MIN_SEGMENT`` dates on each side) the difference of the means after
    and before, divided by its standard error under the pooled variance of the two segments; returns the largest value and the date at which it is
    reached (0 and -1 when the series is too short for two segments)."""
    th = np.asarray(theta, dtype=float)
    n = th.size
    if n < 2 * SHIFT_MIN_SEGMENT:
        return 0.0, -1
    best, at = -np.inf, SHIFT_MIN_SEGMENT
    for tau in range(SHIFT_MIN_SEGMENT, n - SHIFT_MIN_SEGMENT + 1):
        x, y = th[:tau], th[tau:]
        ssr = float(((x - x.mean()) ** 2).sum() + ((y - y.mean()) ** 2).sum())
        s2 = max(ssr / (n - 2), 1e-12)
        tt = (y.mean() - x.mean()) / math.sqrt(s2 * (1.0 / x.size + 1.0 / y.size))
        if tt > best:
            best, at = tt, tau
    return float(best), int(at)


def shift_scores(theta: np.ndarray, b: np.ndarray) -> tuple[float, float]:
    """The statistic of the shift test and of the rule "a shift is found and its estimated break date is a breach date" (the statistic when that date
    is a breach date, 0 otherwise)."""
    stat, at = shift_statistic(theta)
    return stat, (stat if at >= 0 and bool(b[at]) else 0.0)


def scores(theta: np.ndarray, b: np.ndarray) -> dict[str, float]:
    """Every detector's statistic on one history. ``engine_count`` is the engine's statistic, ``any_change`` the number of changes whatever the breach
    flags; ``fisher_p``, ``mannwhitney_p`` and ``welch_p`` are the one-sided p-values of the published tests (1 when the test is undefined)."""
    from riskvalidation.validation import irrbb as rv_irrbb

    d = np.diff(theta)
    ad = np.abs(d)
    bb = b[1:]
    chg = ad > 0.0
    out: dict[str, float] = {}
    out["engine_count"] = float(rv_irrbb.behavioural_change_at_breach(np.asarray(theta, dtype=float), dates(theta.size), np.asarray(b, dtype=bool)).statistic)
    out["any_change"] = float(chg.sum())
    out["shift"], out["shift_at_breach"] = shift_scores(theta, b)
    tab = [[int((chg & bb).sum()), int((chg & ~bb).sum())], [int((~chg & bb).sum()), int((~chg & ~bb).sum())]]
    out["fisher_p"] = float(stats.fisher_exact(tab, alternative="greater")[1])
    mw = wp = 1.0
    if bb.any() and (~bb).any():
        if np.ptp(ad) > 0:
            mw = float(stats.mannwhitneyu(ad[bb], ad[~bb], alternative="greater", method="asymptotic")[1])
        if d.size > 2 and np.ptp(d) > 0:
            wp = float(stats.ttest_ind(d[bb], d[~bb], equal_var=False, alternative="greater")[1])
            wp = 1.0 if wp != wp else wp
    out["mannwhitney_p"] = mw
    out["welch_p"] = wp
    return out


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float, float]:
    """The rate ``k/n`` and its 95 percent Wilson interval."""
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return p, max(0.0, centre - half), min(1.0, centre + half)


def auc(null: np.ndarray, alt: np.ndarray) -> float:
    """The probability that an alternative score exceeds a null one, a tie counting one half."""
    null, alt = np.asarray(null, float), np.asarray(alt, float)
    ranks = stats.rankdata(np.concatenate([alt, null]))
    u = ranks[: alt.size].sum() - alt.size * (alt.size + 1) / 2.0
    return float(u / (alt.size * null.size))


def auc_ci(null: np.ndarray, alt: np.ndarray, rng: np.random.Generator, reps: int = AUC_REPS) -> tuple[float, float, float]:
    """The area and its percentile bootstrap interval (``reps`` resamples of both arms)."""
    a0 = auc(null, alt)
    vals = [auc(rng.choice(null, null.size), rng.choice(alt, alt.size)) for _ in range(reps)]
    lo, hi = np.percentile(vals, [2.5, 97.5])
    return a0, float(lo), float(hi)


def conformal_threshold(null_scores: np.ndarray, alpha: float) -> float:
    """The ``ceil((n+1)(1-alpha))``-th smallest null score: a new null score above it has probability at most ``alpha`` when it is exchangeable with
    the calibration scores (``inf`` when the sample is too small for the level)."""
    s = np.sort(np.asarray(null_scores, float))
    k = math.ceil((s.size + 1) * (1.0 - alpha))
    return float("inf") if k > s.size else float(s[k - 1])


def flag(sc: dict[str, float], name: str, delta: float | None = None) -> bool:
    """Whether a detector flags the history whose statistics are ``sc`` (``delta`` is the critical value of the two shift rules)."""
    if name == "engine":
        return sc["engine_count"] >= 1.0
    if name == "any_change":
        return sc["any_change"] >= 1.0
    if name in ("fisher", "mannwhitney", "welch"):
        return sc[name + "_p"] <= ALPHA
    return sc[name] > delta


def shift_deltas(seed: int, cell: int, lam: float, prev: float, n_cal: int, n: int = T_QUARTERS) -> dict[str, float]:
    """The critical values of the two shift tests: the conformal quantile at 5 percent of their statistic on null histories of the cell."""
    st: dict[str, list[float]] = {d: [] for d in SHIFT_DETECTORS}
    for i in range(n_cal):
        rng = np.random.default_rng([seed, cell, 1000, i])
        b = breach_chain(rng, n, prev)
        draws = stated_draws(rng, n, lam)
        s, sb = shift_scores(stated_history(draws, None), b)
        st["shift"].append(s)
        st["shift_at_breach"].append(sb)
    return {d: conformal_threshold(np.array(v), ALPHA) for d, v in st.items()}


def run_cell(args: tuple[int, int, float, float, float, int, int]) -> dict[str, Any]:
    """One cell of the design: ``blocks`` blocks of ``per_block`` paired histories (a null arm and an alternative arm), the flag rate of each rule with its
    Wilson interval and the standard deviation across blocks, and the ROC area of each rule's statistic with its bootstrap interval."""
    seed, cell, lam, prev, pi_m, per_block, n_cal = args
    if n_cal < 19:
        raise ValueError(f"the calibration of the shift tests needs at least 19 null histories to reach the level {ALPHA}, got {n_cal}")
    flags = {arm: {d: [0] * BLOCKS for d in DETECTORS} for arm in ("null", "alt")}
    raw = {arm: {d: [] for d in ("engine", "fisher", "mannwhitney", "welch", "any_change") + SHIFT_DETECTORS} for arm in ("null", "alt")}
    delta = shift_deltas(seed, cell, lam, prev, n_cal)
    n_breach: list[int] = []
    for blk in range(BLOCKS):
        for i in range(per_block):
            rng = np.random.default_rng([seed, cell, blk, i])
            b = breach_chain(rng, T_QUARTERS, prev)
            draws = stated_draws(rng, T_QUARTERS, lam)
            plant = plant_dates(rng, b, pi_m)
            n_breach.append(int(b[1:].sum()))
            for arm, th in (("null", stated_history(draws, None)), ("alt", stated_history(draws, plant))):
                sc = scores(th, b)
                for d in DETECTORS:
                    flags[arm][d][blk] += int(flag(sc, d, delta.get(d)))
                raw[arm]["engine"].append(sc["engine_count"])
                raw[arm]["any_change"].append(sc["any_change"])
                for d in SHIFT_DETECTORS:
                    raw[arm][d].append(sc[d])
                for d in ("fisher", "mannwhitney", "welch"):
                    raw[arm][d].append(-sc[d + "_p"])
    n = per_block * BLOCKS
    rates: dict[str, Any] = {}
    for arm in ("null", "alt"):
        rates[arm] = {}
        for d in DETECTORS:
            k = sum(flags[arm][d])
            p, lo, hi = wilson(k, n)
            per = [x / per_block for x in flags[arm][d]]
            rates[arm][d] = {"k": k, "rate": p, "lo": lo, "hi": hi, "block_sd": float(np.std(per, ddof=1))}
    rng = np.random.default_rng([seed, cell, 999])
    areas = {}
    for d in ("engine", "fisher", "mannwhitney", "welch", "any_change") + SHIFT_DETECTORS:
        a, lo, hi = auc_ci(np.array(raw["null"][d]), np.array(raw["alt"][d]), rng)
        areas[d] = {"auc": a, "lo": lo, "hi": hi}
    return {"cell": cell, "lam": lam, "prevalence": prev, "pi_m": pi_m, "n_per_arm": n, "blocks": BLOCKS,
            "mean_breach_dates": float(np.mean(n_breach)), "shift_delta": delta, "rates": rates, "auc": areas}


def grid() -> list[tuple[int, float, float, float]]:
    """The cells of the design, numbered as the seeds of the experiment number them: the nine pairs of the unrelated-change rate (outermost) and the breach
    prevalence at the planted probability one half, then the sweep of the planted probability at the middle pair."""
    cells = [(i, lam, prev, PI_M) for i, (lam, prev) in enumerate((lam, prev) for lam in LAMS for prev in PREVS)]
    return cells + [(len(cells) + k, SWEEP_BASE[0], SWEEP_BASE[1], pi) for k, pi in enumerate(SWEEP_PI)]


def run_design(seed: int = SEED, per_block: int = PER_BLOCK, n_cal: int = N_CAL, workers: int | None = None,
               cells: tuple[int, ...] | None = None) -> list[dict[str, Any]]:
    """Every cell of the design (or the numbered ``cells``), one process per cell; the cells are independent, so the result does not depend on the
    number of workers."""
    jobs = [(seed, c, lam, prev, pi, per_block, n_cal) for c, lam, prev, pi in grid() if cells is None or c in cells]
    w = workers if workers is not None else max(1, min(len(jobs), (os.cpu_count() or 2) // 2))
    if w <= 1:
        return [run_cell(j) for j in jobs]
    with ProcessPoolExecutor(max_workers=w) as pool:
        return list(pool.map(run_cell, jobs))


def document_outputs(cells: list[dict[str, Any]], seed: int, per_block: int, n_cal: int) -> dict[str, Any]:
    """The ``outputs`` block of the ``planted-histories`` variant."""
    n = per_block * BLOCKS
    return {
        "kind": "planted-histories",
        "statement": t(
            "Planted histories of a stated behavioural parameter over 12 quarters, in paired arms: the same breach chain and the same unrelated changes in both arms, "
            "the parameter lengthening at a breach date with probability one half in the second arm. Every rule is scored on the same histories: the flag rate "
            "without a planted change is its false-flag rate and with one its detection rate. The histories are drawn by the bake from known seeds; the bank "
            "documents of this case show that the test operates on one bank, not that the bank behaved as the test flags.",
            "Historias plantadas de un parámetro de comportamiento declarado a lo largo de 12 trimestres, en brazos pareados: la misma cadena de brechas y los mismos "
            "cambios no relacionados en ambos brazos, con el parámetro alargándose en una fecha de brecha con probabilidad de un medio en el segundo brazo. Cada regla se "
            "puntúa sobre las mismas historias: la tasa de alertas sin un cambio plantado es su tasa de falsas alertas y con uno su tasa de detección. El proceso "
            "extrae las historias con semillas conocidas; los documentos del banco de este caso muestran que la prueba opera en un banco, no que el banco se comportó "
            "como la prueba señala."),
        "design": {"seed": seed, "quarters": T_QUARTERS, "alpha": ALPHA, "breach_persistence": STAY, "blocks": BLOCKS, "histories_per_block": per_block,
                   "histories_per_arm": n, "calibration_histories": n_cal, "unrelated_change_rates": list(LAMS), "breach_prevalences": list(PREVS),
                   "planted_probability": PI_M, "planted_probability_sweep": list(SWEEP_PI), "parameter_start_years": PARAMETER_START, "parameter_floor_years": PARAMETER_FLOOR,
                   "auc_bootstrap_resamples": AUC_REPS},
        "rules": [{"id": k, "label": t(en, es), "reference": ref} for k, (en, es, ref) in RULES.items()],
        "cells": cells,
    }
