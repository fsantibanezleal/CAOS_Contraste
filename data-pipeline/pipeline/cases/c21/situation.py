"""K-12 (C21 half): the error rates of the situation-testing light against the cut points it corrects (``c21-outputs-situation``).

The engine function ``riskvalidation.fairness.situation.situation_test`` returns, for the complainants of the protected group, how many are significant at the
one-sided level 0.05. The light reads the share of significant complainants against an amber cut point. Each replication draws one dataset from the engine
plant ``riskvalidation.fairness.plants.ThresholdBiasPlant`` (the protected group is approved below a cut-off lower by ``gap`` log-odds; gap 0 is the null),
runs the ceteris-paribus test with ``k`` = 30 and records the counts. Rules evaluated on the same draws:

* the share of significant complainants at a cut ``c`` in (0.05, 0.075, 0.10, 0.15, 0.20, 0.25, 0.30): the engine's cut is 0.20, the cut of the first design 0.10;
* a one-sided binomial test of the number of significant complainants against the level 0.05 (the rule that treats the complainants as independent);
* a Bonferroni rule: at least one complainant significant at the level 0.05 over the number of complainants.

The plant and the test are the engine's; the grid of cells, the seeds and the rules compared are this module's. Nothing is read from a manuscript file.
"""
from __future__ import annotations

import os
from concurrent.futures import ProcessPoolExecutor
from typing import Any

import numpy as np
from scipy import stats

from .legal import t

BASE_SEED = 20261104
LEVEL = 0.05
K = 30
NS = (400, 1000)
GAPS = (0.0, 0.1, 0.2, 0.4, 0.8)
CUTS = (0.05, 0.075, 0.10, 0.15, 0.20, 0.25, 0.30)
REPS_NULL, REPS_GAP = 1000, 400
RULES = tuple(f"cut_{c:g}" for c in CUTS) + ("count_binomial", "bonferroni_any")


def rate(hits: int | float, reps: int) -> dict[str, Any]:
    """A rejection rate with its Monte Carlo standard error ``sqrt(r (1 - r) / R)``."""
    r = float(hits) / reps
    return {"rate": r, "se": float(np.sqrt(r * (1.0 - r) / reps)), "reps": reps}


def replication(args: tuple[int, float, int, int]) -> list[int]:
    """One dataset of the plant: the number of complainants, of cases, of significant complainants, and of those significant at the Bonferroni level."""
    n, gap, rep, seed = args
    from riskvalidation.fairness import plants, situation

    s = int(np.random.SeedSequence([seed, 3, n, int(round(100 * gap)), rep]).generate_state(1)[0])
    d = plants.ThresholdBiasPlant(n=n, gap=gap, seed=s).draw_default()
    r = situation.situation_test(d["x"], d["group"], d["decision"], K)
    bonf = situation.bonferroni_alpha(LEVEL, r.n_complainants)
    rb = situation.situation_test(d["x"], d["group"], d["decision"], K, alpha=bonf)
    return [r.n_complainants, r.n_cases, r.n_significant, rb.n_significant]


def summarise(n: int, gap: float, rows: list[list[int]]) -> dict[str, Any]:
    a = np.asarray(rows, dtype=float)
    reps = len(a)
    share = a[:, 2] / a[:, 0]
    rules = {f"cut_{c:g}": rate(int(np.sum(share >= c)), reps) for c in CUTS}
    pvals = [stats.binomtest(int(s), int(c), LEVEL, alternative="greater").pvalue for c, s in a[:, [0, 2]]]
    rules["count_binomial"] = rate(int(np.sum(np.asarray(pvals) < LEVEL)), reps)
    rules["bonferroni_any"] = rate(int(np.sum(a[:, 3] >= 1)), reps)
    mean_c = float(a[:, 0].mean())
    var_share = float(share.var(ddof=1))
    return {"n": n, "gap": gap, "reps": reps, "mean_complainants": mean_c, "mean_share": float(share.mean()), "sd_share": float(np.sqrt(var_share)),
            "q95_share": float(np.percentile(share, 95.0)), "min_share": float(share.min()),
            "design_effect": var_share * mean_c / (LEVEL * (1 - LEVEL)), "mean_share_cases": float((a[:, 1] / a[:, 0]).mean()), "rules": rules}


def reps_of(gap: float, reps_null: int, reps_gap: int) -> int:
    return reps_null if gap == 0.0 else reps_gap


def run(seed: int = BASE_SEED, reps_null: int = REPS_NULL, reps_gap: int = REPS_GAP, workers: int | None = None,
        ns: tuple[int, ...] = NS, gaps: tuple[float, ...] = GAPS) -> list[dict[str, Any]]:
    """Every cell of the design: ``reps_null`` replications at gap 0 and ``reps_gap`` at every other gap, for each number of applicants."""
    jobs = [(n, g, i, seed) for n in ns for g in gaps for i in range(reps_of(g, reps_null, reps_gap))]
    w = workers if workers is not None else max(1, min(len(jobs), (os.cpu_count() or 2) // 2))
    if w <= 1 or len(jobs) <= 1:
        rows = [replication(j) for j in jobs]
    else:
        with ProcessPoolExecutor(max_workers=w) as pool:
            rows = list(pool.map(replication, jobs, chunksize=8))
    cells, at = [], 0
    for n in ns:
        for g in gaps:
            k = reps_of(g, reps_null, reps_gap)
            cells.append(summarise(n, g, rows[at:at + k]))
            at += k
    return cells


def outputs(cells: list[dict[str, Any]], reps_null: int, reps_gap: int, seed: int = BASE_SEED) -> dict[str, Any]:
    """The ``outputs`` block of the ``situation-cut`` variant."""
    return {
        "kind": "situation-cut",
        "statement": t(
            "The error rates of the situation-testing light against the cut points it corrects, measured on simulated datasets that the bake draws from known seeds "
            "with the engine plant of a threshold bias: the protected group is approved below a cut-off lower by a gap in log-odds, and the light reads the share of "
            "significant complainants against an amber cut. The cut of 0.20 and the cut of 0.10 are scored beside a binomial count rule and a Bonferroni rule on the "
            "same datasets; a rule is better when it rejects less with no gap and more with one.",
            "Las tasas de error del semáforo de la prueba de situación frente a los cortes que corrige, medidas sobre conjuntos de datos simulados que el proceso "
            "extrae con semillas conocidas de la planta del motor de un sesgo de umbral: el grupo protegido se aprueba bajo un umbral menor en una brecha del logaritmo de la razón de probabilidades, "
            "y el semáforo lee la proporción de reclamantes significativos contra un corte ámbar. El corte de 0,20 y el corte de 0,10 se puntúan junto a una regla de "
            "conteo binomial y una regla de Bonferroni sobre los mismos conjuntos; una regla es mejor cuando rechaza menos sin brecha y más con una."),
        "design": {"seed": seed, "level": LEVEL, "neighbours": K, "applicants": list(NS), "gaps": list(GAPS), "replications_no_gap": reps_null,
                   "replications_gap": reps_gap, "cuts": list(CUTS), "rules": list(RULES)},
        "cells": cells,
    }
