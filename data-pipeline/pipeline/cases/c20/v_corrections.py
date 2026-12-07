"""K-12 (C20 half): the error rates of two corrected validation tests against the rules they correct (``c20-outputs-corrections``).

Two experiments, each scoring every rule on the same replications of its cell, with every random number drawn from a seeded stream:

* the split-conformal coverage test, binomial count against Beta-Binomial. The engine function ``riskvalidation.ml.conformal.conformal_coverage`` returns both
  p-values of the covered count of ``m`` test rows given a calibration window of ``n`` rows; the rate at which each falls below the level 0.05 when the
  calibration and the test scores are exchangeable is its size, and when the test scores are stochastically larger its power. The covered count is the only
  statistic the tests read, so the variants of the ablation are evaluated on the same counts, and the size of every test is also computed exactly by summing
  the Beta-Binomial law of the count over the rejection region.
* the worst-subsample resilience light of a model under covariate shift: fixed cut points of the area-under-the-curve drop against a permutation reference
  built on development rows only (``riskvalidation.ml.robustness.shift_development_reference``), and the variance z rule, on the engine plant
  ``riskvalidation.ml.plants.CovariateShiftPlant``.

The engine's functions and plants are called, never re-implemented; the experiment's design (the grid of cells, the seeds, the exact law of the count, the
rules compared) is this module's. Nothing is read from a manuscript file.
"""
from __future__ import annotations

import math
import os
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import numpy as np
from scipy import stats

from .conv import t

BASE_SEED = 20261104       # the root of every SeedSequence of the experiments
LEVEL = 0.05               # the level of every test
CONFORMAL_ALPHA = 0.10     # the miscoverage of the conformal sets (target 0.90)
TARGET = 1.0 - CONFORMAL_ALPHA
REL = 1.0 + 1e-7           # the tolerance of the minimum-likelihood rule of scipy.stats.binomtest and of the engine

# the coverage design
COV_REPS = 4000
SIZE_NS = (200, 1000, 5000)
SIZE_RATIOS = (0.1, 0.25, 0.5, 1.0, 2.0, 4.0, 8.0)
POWER_PAIRS = ((20000, 2000), (2000, 2000), (1000, 4000))
SHAPES = (1.0, 1.02, 1.05, 1.10, 1.20)
COV_RULES = ("bb", "bin", "bb_eqtail", "z_inflated", "bb_n_half", "bb_n_double", "bin_oracle")

# the shift design
SHIFT_REPS = 400
SHARE = 0.25
DRAWS = 199
DRAW_GRID = (19, 39, 99, 199)
CUTS = (0.05, 0.10)
SHIFT_N_EVAL = 500
SHIFT_SHIFTS = (0.0, 1.0, 2.0, 3.0)
SHIFT_RULES = tuple(f"fixed_{c:.2f}" for c in CUTS) + ("z_rule",) + tuple(f"perm_{r}" for r in DRAW_GRID)


def rate(hits: int | float, reps: int) -> dict[str, Any]:
    """A rejection rate with its Monte Carlo standard error ``sqrt(r (1 - r) / R)``."""
    r = float(hits) / reps
    return {"rate": r, "se": math.sqrt(r * (1.0 - r) / reps), "reps": reps}


# ------------------------------------------------------------------------------------------------------ the coverage test


def coverage_cells() -> list[tuple[int, int, float]]:
    """The cells ``(n, m, b)`` in the order that numbers their random streams: the size grid, then the power pairs at every shape ``b`` not already there."""
    out: list[tuple[int, int, float]] = []
    for n in SIZE_NS:
        for r in SIZE_RATIOS:
            out.append((n, int(round(r * n)), 1.0))
    for n, m in POWER_PAIRS:
        for b in SHAPES:
            if (n, m, b) not in out:
                out.append((n, m, b))
    return out


def rank(n: int) -> int:
    """``k = ceil((n + 1)(1 - alpha))`` on the exact decimal, as the engine computes it."""
    return math.ceil((n + 1) * 9 / 10)


def min_likelihood_p(pmf: np.ndarray) -> np.ndarray:
    """For every count c, the sum of the probabilities of the counts no more likely than c (the rule of the engine)."""
    order = np.argsort(pmf, kind="stable")
    ps = pmf[order]
    cum = np.cumsum(ps)
    idx = np.searchsorted(ps, pmf * REL, side="right")
    return np.clip(cum[idx - 1], 0.0, 1.0)


def tables(n: int, m: int) -> dict[str, np.ndarray]:
    """The p-value of every count 0..m under each variant, and the exact law of the count under exchangeability."""
    c = np.arange(m + 1)
    k = rank(n)
    pmf_true = stats.betabinom.pmf(c, m, k, n + 1 - k)
    out = {"law": pmf_true, "bb": min_likelihood_p(pmf_true), "bin": min_likelihood_p(stats.binom.pmf(c, m, TARGET))}
    cdf = np.cumsum(pmf_true)
    upper = 1.0 - np.concatenate(([0.0], cdf[:-1]))
    out["bb_eqtail"] = np.minimum(1.0, 2.0 * np.minimum(cdf, upper))
    var = m * TARGET * (1 - TARGET) * (m + n + 1) / (n + 2)
    out["z_inflated"] = 2.0 * stats.norm.sf(np.abs(c - m * TARGET) / math.sqrt(var))
    for tag, n_wrong in (("bb_n_half", max(2, n // 2)), ("bb_n_double", 2 * n)):
        kw = rank(n_wrong)
        out[tag] = min_likelihood_p(stats.betabinom.pmf(c, m, kw, n_wrong + 1 - kw))
    return out


def oracle_threshold(p_bin: np.ndarray, law: np.ndarray) -> float:
    """The largest threshold t of the binomial p-value whose exact size under the law stays at most the level (-1 when none does)."""
    values, inverse = np.unique(p_bin, return_inverse=True)
    mass = np.cumsum(np.bincount(inverse, weights=law))
    ok = np.flatnonzero(mass <= LEVEL)
    return float(values[ok[-1]]) if ok.size else -1.0


def exact_sizes(tab: dict[str, np.ndarray], t_star: float) -> dict[str, float]:
    law = tab["law"]
    out = {name: float(law[tab[name] < LEVEL].sum()) for name in ("bb", "bin", "bb_eqtail", "z_inflated", "bb_n_half", "bb_n_double")}
    out["bin_oracle"] = float(law[tab["bin"] <= t_star].sum()) if t_star >= 0 else 0.0
    return out


def coverage_cell(args: tuple[int, int, float, int, int, int]) -> dict[str, Any]:
    """One cell: ``reps`` draws of a calibration window of ``n`` scores and ``m`` test scores (``U ** (1 / b)``: the coverage of a quantile ``q`` is
    ``q ** b``, so ``b = 1`` is the null), the engine's two p-values of the covered count, and every variant read on the same count."""
    n, m, b, reps, index, seed = args
    from riskvalidation.ml import conformal

    tab = tables(n, m)
    t_star = oracle_threshold(tab["bin"], tab["law"])
    rng = np.random.default_rng(np.random.SeedSequence([seed, 1, index]))
    hits = {name: 0 for name in COV_RULES}
    coverage = 0.0
    mismatches = 0
    zeros = np.zeros(m, dtype=int)
    blank = np.zeros(m, dtype=bool)
    for _ in range(reps):
        q = conformal.split_conformal_quantile(rng.random(n), CONFORMAL_ALPHA)
        u = rng.random(m)
        scores = u if b == 1.0 else u ** (1.0 / b)
        covered = scores <= q
        res = conformal.conformal_coverage(np.column_stack([covered, blank]), zeros, CONFORMAL_ALPHA, n_cal=n)
        c = int(round(res.coverage * m))
        coverage += res.coverage
        if abs(res.p_value - tab["bb"][c]) > 1e-9 or abs(res.p_value_binomial - tab["bin"][c]) > 1e-9:
            mismatches += 1
        hits["bb"] += res.p_value < LEVEL
        hits["bin"] += res.p_value_binomial < LEVEL
        for name in ("bb_eqtail", "z_inflated", "bb_n_half", "bb_n_double"):
            hits[name] += tab[name][c] < LEVEL
        hits["bin_oracle"] += (tab["bin"][c] <= t_star) if t_star >= 0 else 0
    out: dict[str, Any] = {"n": n, "m": m, "b": b, "ratio": m / n, "k": rank(n), "reps": reps, "mean_coverage": coverage / reps,
                           "engine_mismatches": mismatches, "oracle_threshold": t_star,
                           "rates": {name: rate(h, reps) for name, h in hits.items()}, "exact": None, "normal_approx_binomial": None}
    if b == 1.0:
        out["exact"] = exact_sizes(tab, t_star)
        out["normal_approx_binomial"] = float(2.0 * stats.norm.sf(1.959964 / math.sqrt(1.0 + (m - 1.0) / (n + 2.0))))
    return out


def run_coverage(reps: int = COV_REPS, seed: int = BASE_SEED, workers: int | None = None, only: tuple[tuple[int, int, float], ...] | None = None) -> list[dict[str, Any]]:
    """Every cell of the coverage design (or the ``only`` cells, each keeping the stream of its place in the full design)."""
    jobs = [(n, m, b, reps, i, seed) for i, (n, m, b) in enumerate(coverage_cells()) if only is None or (n, m, b) in only]
    return _map(coverage_cell, jobs, workers)


# ------------------------------------------------------------------------------------------------------ the shift light


def shift_replication(args: tuple[int, float, int, int]) -> dict[str, Any]:
    """One replication: a development sample and an evaluation sample from the engine covariate-shift plant (a quarter of the evaluation rows shifted by
    ``shift`` standard deviations on the first covariate; 0 is the null), every evaluation row scored by its resemblance to the development rows, the worst
    quarter, and the area-under-the-curve drop of that subsample read by every rule on the same draw."""
    n_eval, shift, rep, seed = args
    from riskvalidation.ml import plants, robustness
    from riskvalidation.validation.discrimination import auc_with_variance

    seeds = np.random.SeedSequence([seed, 2, n_eval, int(round(10 * shift)), rep]).generate_state(3)
    n_dev = 2 * n_eval
    plant = plants.CovariateShiftPlant(n=n_dev, shift=shift, features=[0], seed=int(seeds[0]))
    d = plant.sample()
    x_eval, y_eval = d["X_eval"][:n_eval], d["y_eval"][:n_eval]
    score = robustness.shift_score_rank(d["X_dev"], x_eval, seed=int(seeds[1]))
    try:
        ref = robustness.shift_development_reference(plant.predict, d["X_dev"], d["y_dev"], x_eval, y_eval, score, SHARE, DRAWS, seed=int(seeds[2]))
    except robustness.SingleClassSubsampleError:
        return {"skipped": True}
    p = np.asarray(plant.predict(x_eval), dtype=float)
    m = math.ceil(SHARE * n_eval)
    worst = np.argsort(-score, kind="stable")[:m]
    rest = np.setdiff1d(np.arange(n_eval), worst)
    auc_w, var_w = auc_with_variance(p[worst], y_eval[worst])[:2]
    auc_r, var_r = auc_with_variance(p[rest], y_eval[rest])[:2]
    z = (auc_r - auc_w) / math.sqrt(var_r + var_w)
    nulls = np.asarray(ref.null_drops)
    p_by_draws = {str(r): float((1 + np.sum(nulls[:r] >= ref.observed_drop)) / (len(nulls[:r]) + 1)) for r in DRAW_GRID}
    return {"skipped": False, "drop": float(ref.observed_drop), "z_p": float(stats.norm.sf(z)), "p": p_by_draws, "undefined": int(ref.n_undefined),
            "null_mean": float(nulls.mean())}


def summarise_shift(n_eval: int, shift: float, rows: list[dict[str, Any]]) -> dict[str, Any]:
    ok = [r for r in rows if not r["skipped"]]
    n = len(ok)
    drops = np.array([r["drop"] for r in ok])
    rules = {f"fixed_{c:.2f}": rate(int(np.sum(drops > c)), n) for c in CUTS}
    rules["z_rule"] = rate(sum(r["z_p"] < LEVEL for r in ok), n)
    for r in DRAW_GRID:
        rules[f"perm_{r}"] = rate(sum(x["p"][str(r)] < LEVEL for x in ok), n)
    return {"n_eval": n_eval, "n_dev": 2 * n_eval, "shift": shift, "n": n, "skipped": len(rows) - n, "undefined_draws": int(sum(r["undefined"] for r in ok)),
            "mean_drop": float(drops.mean()), "sd_drop": float(drops.std(ddof=1)), "q95_drop": float(np.percentile(drops, 95.0)),
            "mean_null_mean": float(np.mean([r["null_mean"] for r in ok])), "rules": rules}


def run_shift(reps: int = SHIFT_REPS, seed: int = BASE_SEED, workers: int | None = None, n_eval: int = SHIFT_N_EVAL,
              shifts: tuple[float, ...] = SHIFT_SHIFTS) -> list[dict[str, Any]]:
    """Every cell of the shift design: ``reps`` replications at each shift of the evaluation size ``n_eval``."""
    jobs = [(n_eval, s, i, seed) for s in shifts for i in range(reps)]
    rows = _map(shift_replication, jobs, workers, chunksize=4)
    return [summarise_shift(n_eval, s, rows[k * reps:(k + 1) * reps]) for k, s in enumerate(shifts)]


def _map(fn, jobs: list, workers: int | None, chunksize: int = 1) -> list:
    w = workers if workers is not None else max(1, min(len(jobs), (os.cpu_count() or 2) // 2))
    if w <= 1 or len(jobs) <= 1:
        return [fn(j) for j in jobs]
    with ProcessPoolExecutor(max_workers=w) as pool:
        return list(pool.map(fn, jobs, chunksize=chunksize))


# ------------------------------------------------------------------------------------------------------ the document


def outputs(coverage: list[dict[str, Any]], shift: list[dict[str, Any]], cov_reps: int, shift_reps: int, seed: int = BASE_SEED) -> dict[str, Any]:
    """The ``outputs`` block of the ``corrections`` variant."""
    return {
        "kind": "corrections",
        "statement": t(
            "The error rates of two corrected validation tests against the rules they correct, measured on simulated replications drawn by the bake from known seeds: "
            "the coverage test of a conformal set (the Beta-Binomial p-value against the binomial count of covered points) under exchangeability and under a heavier "
            "test tail, and the shift light of a model (a permutation reference built on development rows against fixed cut points of the area-under-the-curve "
            "drop) without and with a shift of the covariates. A rule is better when it rejects less under the null and more under the planted change. The case "
            "documents of the ladder hold one instance of each corrected statistic, not its rate.",
            "Las tasas de error de dos pruebas de validación corregidas frente a las reglas que corrigen, medidas sobre réplicas simuladas que el proceso extrae con "
            "semillas conocidas: la prueba de cobertura de un conjunto conformal (el valor p Beta-Binomial frente al conteo binomial de puntos cubiertos) bajo "
            "intercambiabilidad y bajo una cola de prueba más pesada, y el semáforo de cambio de un modelo (una referencia por permutación construida con filas de "
            "desarrollo frente a cortes fijos de la caída del área bajo la curva) sin y con un cambio de las covariables. Una regla es mejor cuando rechaza menos "
            "bajo la nula y más bajo el cambio plantado. Los documentos de caso de la escalera traen una instancia de cada estadístico corregido, no su tasa."),
        "coverage": {
            "design": {"seed": seed, "level": LEVEL, "conformal_alpha": CONFORMAL_ALPHA, "replications": cov_reps, "calibration_sizes": list(SIZE_NS),
                       "size_ratios": list(SIZE_RATIOS), "power_pairs": [list(p) for p in POWER_PAIRS], "shapes": list(SHAPES), "rules": list(COV_RULES)},
            "cells": coverage},
        "shift": {
            "design": {"seed": seed, "level": LEVEL, "replications": shift_reps, "evaluation_size": SHIFT_N_EVAL, "development_size_ratio": 2,
                       "worst_share": SHARE, "permutation_draws": DRAWS, "draw_grid": list(DRAW_GRID), "fixed_cuts": list(CUTS), "shifts": list(SHIFT_SHIFTS),
                       "rules": list(SHIFT_RULES)},
            "cells": shift},
    }


def model_records(ev: str) -> list[dict[str, Any]]:
    """The two engine tests the experiments score, as model summaries (the contract-2 keys only)."""
    def rec(mid: str, rung: str, en: str, es: str, params: dict[str, tuple[float, str]]) -> dict[str, Any]:
        return {"id": mid, "family": "ml", "rung": rung, "title": t(en, es), "short_title": t(en.split(",")[0], es.split(",")[0]),
                "engine": "riskvalidation", "engine_version": ev, "licence": "MIT", "calibration": None,
                "parameters": {k: {"value": v, "unit": u} for k, (v, u) in params.items()}, "checkpoint_sha256": None}

    return [
        rec("ml-conformal-coverage-test", "conformal-coverage", "Split-conformal coverage test, Beta-Binomial and binomial p-values",
            "Prueba de cobertura conformal dividida, valores p Beta-Binomial y binomial",
            {"conformal_alpha": (CONFORMAL_ALPHA, "probability"), "level": (LEVEL, "probability")}),
        rec("ml-shift-development-reference", "shift-resilience", "Worst-subsample resilience light, development-only permutation reference",
            "Semáforo de resiliencia del peor subconjunto, referencia por permutación solo con desarrollo",
            {"worst_share": (SHARE, "share"), "permutation_draws": (float(DRAWS), "draws"), "level": (LEVEL, "probability")}),
    ]
