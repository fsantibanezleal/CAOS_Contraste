"""W1 (E1-c2, BL-154): the engine contract `engine-transitions-api`, the page of the transition-matrix packages of `riskvalidation`.

The page `docs/contracts/engine/transitions-api.md` governs the package `riskvalidation.transitions` (the modules `estimators`, `em`,
`embedding`, `intervals`, `mobility`, `ttc` and `withdrawals`) and the module `riskvalidation.validation.transitions`. These tests hold it
from this side of the boundary, through the pinned engine:

* every name the pipeline uses from those packages (the scan of the coverage guard, re-measured here) has a section with its signature, its
  Units, Invariants and Golden lines, and a registered test states its registry id, its policy key and the direction of its light;
* every golden of the page recomputes through the pinned engine (the inputs are written here, the value shown on the page is the one the
  engine returns, never copied); the published worked examples (Schuermann and Hanson 2004 Table 5, Israel, Rosenthal and Wei 2001,
  Engelmann 2024) are goldens, the two that start from a paper under the data root skip with that reason when it is absent;
* every refusal the Invariants line states is raised, with the exception type and the text the code raises;
* a seed gives the same draw, and a different seed another one;
* an adversarial case per kind: a section removed from a copy of the page, a golden changed in its last digit, a refusal that does not
  raise, a standing word and a line pointer: each is found, and the committed page is the control.
"""
from __future__ import annotations

import importlib
import inspect
import math
import os
import re
from pathlib import Path
from typing import Callable

import numpy as np
import pytest

pytest.importorskip("riskvalidation")

import engine_pages  # noqa: E402  (tests/engine_pages.py: the catalog version and the page heading)
import test_engine_pages_cover_pipeline_calls as cover  # noqa: E402  (tests/contracts: the scan of the pipeline's engine names)
from riskvalidation.core.policy import default_policy  # noqa: E402
from riskvalidation.core.registry import spec as registry_spec  # noqa: E402
from riskvalidation.transitions import em, embedding, estimators, intervals, mobility, ttc, withdrawals  # noqa: E402
from riskvalidation.validation import transitions as vt  # noqa: E402
from scipy import stats  # noqa: E402
from scipy.linalg import expm  # noqa: E402

ROOT = engine_pages.ROOT
PAGE = ROOT / "docs" / "contracts" / "engine" / "transitions-api.md"
CONTRACT = "engine-transitions-api"
FENCE = "`" * 3
THIS = Path(__file__).name

PACKAGES = ("riskvalidation.transitions", "riskvalidation.validation.transitions")
MODULES: dict[str, tuple[str, ...]] = {
    "riskvalidation.transitions.estimators": ("cohort", "pooled_cohort", "duration_generator"),
    "riskvalidation.transitions.em": ("em_generator",),
    "riskvalidation.transitions.embedding": ("embedding_diagnostics", "generator", "is_generator", "l1_distance", "log_series"),
    "riskvalidation.transitions.intervals": (
        "pd_wald", "pd_agresti_coull", "pd_jeffreys", "pd_bootstrap", "exact_coverage", "overlap_probability"),
    "riskvalidation.transitions.mobility": ("svd_mobility", "trace_mobility"),
    "riskvalidation.transitions.ttc": ("propagation_matrix", "ttc_portfolio", "project"),
    "riskvalidation.transitions.withdrawals": ("withdrawal_bounds",),
    "riskvalidation.validation.transitions": ("rating_time_homogeneity", "rating_matrix_reference", "rating_momentum"),
}
NAMES = tuple(f"{m}.{n}" for m, ns in MODULES.items() for n in ns)
REGISTERED = {  # name -> registry test id (the function carries `@register`)
    "rating_time_homogeneity": "rating.time_homogeneity", "rating_matrix_reference": "rating.matrix_reference",
    "rating_momentum": "rating.momentum",
}
STANDING_WORDS = re.compile(r"\b(classical|state[- ]of[- ]the[- ]art|SOTA|BS-\d+|beyond the state)\b", re.I)
LINE_POINTER = re.compile(r"\w+\.py:\d")
MIN_DISPLAY_EQUATIONS = 28
SECTIONS_STATED = 24

# --- the inputs the goldens start from ------------------------------------------------------------------------------------------------

C4 = [[80, 15, 4, 1], [10, 70, 15, 5], [2, 18, 70, 10], [0, 0, 0, 0]]  # a cohort's counts: three grades and default, best first
W4 = [5, 10, 5, 0]  # the ratings of each start state withdrawn by the end
C4B = [[60, 25, 10, 5], [8, 62, 20, 10], [3, 12, 75, 10], [0, 0, 0, 0]]
W4B = [2, 4, 6, 0]
P4 = [[0.80, 0.15, 0.04, 0.01], [0.10, 0.70, 0.15, 0.05], [0.02, 0.18, 0.70, 0.10], [0.0, 0.0, 0.0, 1.0]]  # cohort(C4, W4)["matrix"]
P0 = [[0.90, 0.10, 0.00], [0.05, 0.90, 0.05], [0.0, 0.0, 1.0]]  # a zero cell reachable through another grade: Theorem 3 (c)
T3 = [[0.89, 0.10, 0.01], [0.20, 0.75, 0.05], [0.0, 0.0, 1.0]]  # two grades and default
O2 = [0.7, 0.3]  # the origination shares of the two grades
# a segment table of six obligors in three states (0, 1, default 2): one row per stay, `to` the state entered or -1 censored, -2 withdrawn
PATHS = {
    "obligor": [1, 1, 2, 2, 3, 4, 5, 5, 5, 6], "start": [0, 2, 0, 3, 0, 0, 0, 1, 3, 0], "stop": [2, 5, 3, 4, 4, 5, 1, 3, 5, 5],
    "state": [0, 1, 0, 1, 0, 0, 0, 1, 0, 1], "to": [1, -1, 1, 2, -2, -1, 1, 0, -1, -1],
}
STEPS = [{"counts": [[80, 15, 5], [10, 70, 20], [0, 0, 0]], "dt": 1.0}, {"counts": [[70, 20, 10], [12, 68, 20], [0, 0, 0]], "dt": 1.0}]
PERIODS = [[[80, 15, 5], [10, 70, 20], [0, 0, 1]], [[70, 20, 10], [12, 68, 20], [0, 0, 1]], [[60, 25, 15], [8, 72, 20], [0, 0, 1]]]
REF = [[0.7, 0.2, 0.1], [0.15, 0.65, 0.2], [0.0, 0.0, 1.0]]
REF_IMPOSSIBLE = [[0.7, 0.3, 0.0], [0.15, 0.65, 0.2], [0.0, 0.0, 1.0]]
COUNTS3 = [[80, 15, 5], [10, 70, 20], [0, 0, 1]]
SEVEN_NOTCH = np.eye(7) * 0.9  # seven grades that each keep 0.9 and move the other 0.1 one notch
for _i in range(6):
    SEVEN_NOTCH[_i, _i + 1] = 0.1
SEVEN_NOTCH[6, 5] = 0.1
SEVEN_SPREAD = np.full((7, 7), 0.1 / 6)  # the same 0.1 spread over the other six grades
np.fill_diagonal(SEVEN_SPREAD, 0.9)


def tiled(paths: dict[str, list], times: int) -> dict[str, list]:
    """The segment table repeated `times` times, the obligor numbers offset by 10 each time."""
    out: dict[str, list] = {k: [] for k in paths}
    for r in range(times):
        for k, v in paths.items():
            out[k] += [x + 10 * r for x in v] if k == "obligor" else list(v)
    return out


def momentum_paths() -> dict[str, list]:
    """Thirty-two obligors in grades 0 and 1 and default 2: eight of each of four kinds; the ones entered into grade 1 by a downgrade
    (kinds three and four) leave it faster (kind three) or are censored (kind four)."""
    cols: dict[str, list] = {k: [] for k in ("obligor", "start", "stop", "state", "to")}
    oid = 0

    def add(o: int, a: float, b: float, s: int, t: int) -> None:
        for key, v in zip(cols, (o, a, b, s, t), strict=True):
            cols[key].append(v)

    for i in range(8):
        oid += 1
        add(oid, 0, 4 + 0.1 * i, 1, 2)
        add(oid, 4 + 0.1 * i, 5, 2, -1)
        oid += 1
        add(oid, 0, 5, 1, -1)
        oid += 1
        add(oid, 0, 1 + 0.05 * i, 0, 1)
        add(oid, 1 + 0.05 * i, 2 + 0.1 * i, 1, 2)
        add(oid, 2 + 0.1 * i, 5, 2, -1)
        oid += 1
        add(oid, 0, 1, 0, 1)
        add(oid, 1, 5, 1, -1)
    return cols


T10 = tiled(PATHS, 10)
MOMENTUM = momentum_paths()

PAPERS = Path(os.environ.get("RISKVALIDATION_DATA", "E:/_Datos/riskvalidation"))
IRW_PDF = PAPERS / "israel-rosenthal-wei-2001" / "wei.pdf"
ENGELMANN_PDF = PAPERS / "engelmann-2024" / "2401.08892v1.pdf"
needs_irw = pytest.mark.skipif(not IRW_PDF.is_file(), reason="Israel, Rosenthal and Wei (2001) is read from RISKVALIDATION_DATA/israel-rosenthal-wei-2001/wei.pdf")
needs_engelmann = pytest.mark.skipif(
    not ENGELMANN_PDF.is_file(), reason="Engelmann (2024) is read from RISKVALIDATION_DATA/engelmann-2024/2401.08892v1.pdf")


def bp(x: float) -> float:
    return round(1e4 * x, 2)


# --- the goldens: (engine name, the string the section's Golden line shows, the call that returns that value) ---------------------------
# The shown string states the decimals; the value must agree with it to half a unit of its last digit. A shown value ending in `True` or
# `False` is a flag, one ending in a backticked list or tuple is a literal: the call returns its text. The calls are the inputs.

def G(name: str, shown: str, call: Callable[[], object]) -> tuple[str, str, Callable[[], object]]:
    return name, shown, call


def ex(x: object) -> str:
    return str(x)


GOLDENS = [
    # estimators.cohort
    G("estimators.cohort", "0.800000", lambda: estimators.cohort(C4, W4)["matrix"][0][0]),
    G("estimators.cohort", "0.180000", lambda: estimators.cohort(C4, W4)["matrix"][2][1]),
    G("estimators.cohort", "100.000000", lambda: estimators.cohort(C4, W4)["row_sizes"][0]),
    G("estimators.cohort", "0.090909", lambda: estimators.cohort(C4, W4)["withdrawn_share"][1]),
    G("estimators.cohort", "0.761905", lambda: estimators.cohort(C4, W4, treatment="state")["matrix"][0][0]),
    G("estimators.cohort", "0.047619", lambda: estimators.cohort(C4, W4, treatment="state")["matrix"][0][4]),
    G("estimators.cohort", "105.000000", lambda: estimators.cohort(C4, W4, treatment="state")["row_sizes"][0]),
    G("estimators.cohort", "1.000000", lambda: estimators.cohort([[90, 8, 2], [5, 80, 15], [3, 1, 0]], [10, 20, 0])["matrix"][2][2]),
    G("estimators.cohort", "`empty_rows` 0", lambda: estimators.cohort([[0, 0, 0], [5, 80, 15], [0, 0, 1]])["empty_rows"][0]),
    # estimators.pooled_cohort
    G("estimators.pooled_cohort", "0.080000", lambda: estimators.pooled_cohort(
        [[[50, 5, 1], [2, 40, 8], [0, 0, 1]], [[40, 3, 1], [3, 40, 7], [0, 0, 1]]])["matrix"][0][1]),
    G("estimators.pooled_cohort", "0.700000", lambda: estimators.pooled_cohort([C4, C4B], [W4, W4B])["matrix"][0][0]),
    G("estimators.pooled_cohort", "0.175000", lambda: estimators.pooled_cohort([C4, C4B], [W4, W4B])["matrix"][1][2]),
    G("estimators.pooled_cohort", "`periods` 2", lambda: estimators.pooled_cohort([C4, C4B], [W4, W4B])["periods"]),
    # estimators.duration_generator
    G("estimators.duration_generator", "0.176471", lambda: estimators.duration_generator(PATHS, 3)["generator"][0][1]),
    G("estimators.duration_generator", "-0.176471", lambda: estimators.duration_generator(PATHS, 3)["generator"][0][0]),
    G("estimators.duration_generator", "0.090909", lambda: estimators.duration_generator(PATHS, 3)["generator"][1][2]),
    G("estimators.duration_generator", "`jumps` 3", lambda: estimators.duration_generator(PATHS, 3)["jumps"][0][1]),
    G("estimators.duration_generator", "`holding` 17", lambda: estimators.duration_generator(PATHS, 3)["holding"][0]),
    G("estimators.duration_generator", "`holding` 11", lambda: estimators.duration_generator(PATHS, 3)["holding"][1]),
    G("estimators.duration_generator", "`unobserved` 2", lambda: estimators.duration_generator(PATHS, 4)["unobserved"][0]),
    # em.em_generator
    G("em.em_generator", "0.246275", lambda: em.em_generator(STEPS)["generator"][0][1]),
    G("em.em_generator", "0.235737", lambda: em.em_generator(STEPS)["generator"][1][2]),
    G("em.em_generator", "-0.306106", lambda: em.em_generator(STEPS)["generator"][0][0]),
    G("em.em_generator", "`iterations` 13", lambda: em.em_generator(STEPS)["iterations"]),
    G("em.em_generator", "-308.914733", lambda: em.em_generator(STEPS)["loglik"][0]),
    G("em.em_generator", "-307.154597", lambda: em.em_generator(STEPS)["loglik"][-1]),
    G("em.em_generator", "`converged` `True`", lambda: em.em_generator(STEPS)["converged"]),
    # embedding.log_series
    G("embedding.log_series", "0.198860", lambda: embedding.log_series(P4)["generator"][0][1]),
    G("embedding.log_series", "`terms` 39", lambda: embedding.log_series(P4)["terms"]),
    G("embedding.log_series", "0.232102", lambda: embedding.log_series(P4)["S"]),
    G("embedding.log_series", "-0.002884", lambda: embedding.log_series(P0)["generator"][0][2]),
    # embedding.embedding_diagnostics
    G("embedding.embedding_diagnostics", "0.232102", lambda: embedding.embedding_diagnostics(P4)["S"]),
    G("embedding.embedding_diagnostics", "0.360510", lambda: embedding.embedding_diagnostics(P4)["det"]),
    G("embedding.embedding_diagnostics", "0.392000", lambda: embedding.embedding_diagnostics(P4)["prod_diagonal"]),
    G("embedding.embedding_diagnostics", "`exact_generator_excluded` `False`", lambda: embedding.embedding_diagnostics(P4)["exact_generator_excluded"]),
    G("embedding.embedding_diagnostics", "0.029142", lambda: embedding.embedding_diagnostics(P0)["S"]),
    G("embedding.embedding_diagnostics", "`theorem3_c` `[(0, 2)]`", lambda: ex(embedding.embedding_diagnostics(P0)["theorem3_c"])),
    G("embedding.embedding_diagnostics", "`exact_generator_excluded` `True`", lambda: embedding.embedding_diagnostics(P0)["exact_generator_excluded"]),
    G("embedding.embedding_diagnostics", "`series_negative_off_diagonal` `[(0, 2, -0.00288408452062909)]`", lambda: ex(
        embedding.embedding_diagnostics(P0)["series_negative_off_diagonal"])),
    G("embedding.embedding_diagnostics", "`stochastically_monotone` `True`", lambda: embedding.embedding_diagnostics(P0)["stochastically_monotone"]),
    G("embedding.embedding_diagnostics", "`row` 0", lambda: embedding.embedding_diagnostics(
        [[0.8, 0.10, 0.10], [0.10, 0.85, 0.05], [0, 0, 1]])["monotonicity_violations"][0]["row"]),
    # embedding.generator
    G("embedding.generator", "0.005616", lambda: embedding.generator(P0, method="diagonal")["l1_distance"]),
    G("embedding.generator", "0.005546", lambda: embedding.generator(P0)["l1_distance"]),
    G("embedding.generator", "0.015263", lambda: embedding.generator(P0, method="jlt")["l1_distance"]),
    G("embedding.generator", "`valid` `False`", lambda: embedding.generator(P0, method="series")["valid"]),
    G("embedding.generator", "`valid` `True`", lambda: embedding.generator(P0, method="diagonal")["valid"]),
    G("embedding.generator", "-0.109880", lambda: embedding.generator(P0)["generator"][0][0]),
    G("embedding.generator", "0.155286", lambda: embedding.generator(P4, method="jlt")["l1_distance"]),
    # embedding.is_generator
    G("embedding.is_generator", "`True`", lambda: embedding.is_generator(embedding.generator(P0)["generator"])),
    G("embedding.is_generator", "`False`", lambda: embedding.is_generator([[-0.1, 0.1], [0.2, -0.3]])),
    G("embedding.is_generator", "`False`", lambda: embedding.is_generator(embedding.log_series(P0)["generator"])),
    # embedding.l1_distance
    G("embedding.l1_distance", "0.155286", lambda: embedding.l1_distance(P4, embedding.jlt_generator(P4))),
    G("embedding.l1_distance", "1.600000", lambda: embedding.l1_distance(P4, np.zeros((4, 4)))),
    # intervals: Schuermann and Hanson (2004) Table 5, BB in 2002: 15 defaults among 531 obligors, basis points
    G("intervals.pd_wald", "141.56", lambda: bp(intervals.pd_wald(15, 531)["lower"])),
    G("intervals.pd_wald", "423.41", lambda: bp(intervals.pd_wald(15, 531)["upper"])),
    G("intervals.pd_wald", "281.84", lambda: bp(intervals.pd_wald(15, 531)["length"])),
    G("intervals.pd_wald", "84.3", lambda: round(intervals.pd_wald(15, 531, rho=0.01)["n_effective"], 1)),
    G("intervals.pd_wald", "636.20", lambda: bp(intervals.pd_wald(15, 531, rho=0.01)["upper"])),
    G("intervals.pd_wald", "0.00", lambda: bp(intervals.pd_wald(15, 531, rho=0.01)["lower"])),
    G("intervals.pd_wald", "45.8", lambda: round(intervals.pd_wald(15, 531, rho=0.02)["n_effective"], 1)),
    G("intervals.pd_wald", "762.45", lambda: bp(intervals.pd_wald(15, 531, rho=0.02)["upper"])),
    G("intervals.pd_wald", "`rule_of_thumb` `True`", lambda: intervals.pd_wald(10, 100)["rule_of_thumb"]),
    G("intervals.pd_wald", "`rule_of_thumb` `False`", lambda: intervals.pd_wald(3, 100)["rule_of_thumb"]),
    G("intervals.pd_wald", "0.000000", lambda: intervals.pd_wald(0, 100)["upper"]),
    G("intervals.pd_agresti_coull", "168.03", lambda: bp(intervals.pd_agresti_coull(15, 531)["lower"])),
    G("intervals.pd_agresti_coull", "464.71", lambda: bp(intervals.pd_agresti_coull(15, 531)["upper"])),
    G("intervals.pd_agresti_coull", "296.68", lambda: bp(intervals.pd_agresti_coull(15, 531)["length"])),
    G("intervals.pd_agresti_coull", "38.25", lambda: bp(intervals.pd_agresti_coull(15, 531, rho=0.01)["lower"])),
    G("intervals.pd_agresti_coull", "938.00", lambda: bp(intervals.pd_agresti_coull(15, 531, rho=0.01)["upper"])),
    G("intervals.pd_agresti_coull", "1332.56", lambda: bp(intervals.pd_agresti_coull(15, 531, rho=0.02)["upper"])),
    G("intervals.pd_agresti_coull", "0.028249", lambda: intervals.pd_agresti_coull(15, 531)["observed_rate"]),
    G("intervals.pd_agresti_coull", "0.031637", lambda: intervals.pd_agresti_coull(15, 531)["estimate"]),
    G("intervals.pd_agresti_coull", "0.000000", lambda: intervals.pd_agresti_coull(0, 100)["lower"]),
    G("intervals.pd_jeffreys", "0.016605", lambda: intervals.pd_jeffreys(15, 531)["lower"]),
    G("intervals.pd_jeffreys", "0.045005", lambda: intervals.pd_jeffreys(15, 531)["upper"]),
    G("intervals.pd_jeffreys", "0.028249", lambda: intervals.pd_jeffreys(15, 531)["estimate"]),
    G("intervals.pd_jeffreys", "0.000000", lambda: intervals.pd_jeffreys(0, 100)["lower"]),
    G("intervals.pd_jeffreys", "0.024745", lambda: intervals.pd_jeffreys(0, 100)["upper"]),
    G("intervals.pd_jeffreys", "1.000000", lambda: intervals.pd_jeffreys([0, 3, 10], [100, 100, 10])["upper"][2]),
    # intervals.pd_bootstrap: the segment table of six obligors repeated ten times, 200 replicates, seed 7
    G("intervals.pd_bootstrap", "0.007134", lambda: intervals.pd_bootstrap(T10, 3, n_boot=200, seed=7)["estimate"][0]),
    G("intervals.pd_bootstrap", "0.083336", lambda: intervals.pd_bootstrap(T10, 3, n_boot=200, seed=7)["estimate"][1]),
    G("intervals.pd_bootstrap", "0.002966", lambda: intervals.pd_bootstrap(T10, 3, n_boot=200, seed=7)["lower"][0]),
    G("intervals.pd_bootstrap", "0.013114", lambda: intervals.pd_bootstrap(T10, 3, n_boot=200, seed=7)["upper"][0]),
    G("intervals.pd_bootstrap", "0.002752", lambda: intervals.pd_bootstrap(T10, 3, n_boot=200, seed=7)["se"][0]),
    G("intervals.pd_bootstrap", "0.039713", lambda: intervals.pd_bootstrap(T10, 3, n_boot=200, seed=7)["lower"][1]),
    G("intervals.pd_bootstrap", "0.139750", lambda: intervals.pd_bootstrap(T10, 3, n_boot=200, seed=7)["upper"][1]),
    G("intervals.pd_bootstrap", "0.003322", lambda: intervals.pd_bootstrap(T10, 3, method="parametric", n_boot=200, seed=7)["lower"][0]),
    G("intervals.pd_bootstrap", "0.012055", lambda: intervals.pd_bootstrap(T10, 3, method="parametric", n_boot=200, seed=7)["upper"][0]),
    G("intervals.pd_bootstrap", "0.024886", lambda: intervals.pd_bootstrap(T10, 3, method="parametric", n_boot=200, seed=7)["se"][1]),
    G("intervals.pd_bootstrap", "`grades` `[0, 1]`", lambda: ex(intervals.pd_bootstrap(T10, 3, n_boot=20, seed=7)["grades"])),
    # intervals.exact_coverage
    G("intervals.exact_coverage", "0.632478", lambda: intervals.exact_coverage("wald", 200, 0.005)["coverage"]),
    G("intervals.exact_coverage", "0.981319", lambda: intervals.exact_coverage("agresti_coull", 200, 0.005)["coverage"]),
    G("intervals.exact_coverage", "0.981319", lambda: intervals.exact_coverage("jeffreys", 200, 0.005)["coverage"]),
    G("intervals.exact_coverage", "0.021286", lambda: intervals.exact_coverage("jeffreys", 200, 0.005)["expected_length"]),
    G("intervals.exact_coverage", "0.949747", lambda: intervals.exact_coverage("wald", 1000, 0.02)["coverage"]),
    G("intervals.exact_coverage", "0.946677", lambda: intervals.exact_coverage("agresti_coull", 1000, 0.02)["coverage"]),
    G("intervals.exact_coverage", "0.958862", lambda: intervals.exact_coverage("jeffreys", 1000, 0.02)["coverage"]),
    G("intervals.exact_coverage", "1.000000", lambda: intervals.exact_coverage("wald", 200, 0.0)["coverage"]),
    # intervals.overlap_probability
    G("intervals.overlap_probability", "0.997732", lambda: intervals.overlap_probability("jeffreys", 50, 0.01, 0.03)),
    G("intervals.overlap_probability", "0.999999", lambda: intervals.overlap_probability("jeffreys", 1000, 0.0002, 0.0005)),
    G("intervals.overlap_probability", "0.000000", lambda: intervals.overlap_probability("jeffreys", 1000, 0.01, 0.2)),
    # mobility
    G("mobility.svd_mobility", "0.120605", lambda: mobility.svd_mobility(SEVEN_NOTCH)),
    G("mobility.svd_mobility", "0.100000", lambda: mobility.svd_mobility(SEVEN_SPREAD)),
    G("mobility.svd_mobility", "0.158114", lambda: mobility.svd_mobility([[0.9, 0.1], [0.2, 0.8]])),
    G("mobility.svd_mobility", "0.000000", lambda: mobility.svd_mobility(np.eye(8))),
    G("mobility.svd_mobility", "0.215402", lambda: mobility.svd_mobility(P4)),
    G("mobility.trace_mobility", "0.116667", lambda: mobility.trace_mobility(SEVEN_NOTCH)),
    G("mobility.trace_mobility", "0.116667", lambda: mobility.trace_mobility(SEVEN_SPREAD)),
    G("mobility.trace_mobility", "0.300000", lambda: mobility.trace_mobility([[0.9, 0.1], [0.2, 0.8]])),
    G("mobility.trace_mobility", "0.266667", lambda: mobility.trace_mobility(P4)),
    # ttc
    G("ttc.propagation_matrix", "0.897000", lambda: ttc.propagation_matrix(T3, O2)[0][0]),
    G("ttc.propagation_matrix", "0.103000", lambda: ttc.propagation_matrix(T3, O2)[0][1]),
    G("ttc.propagation_matrix", "0.700000", lambda: ttc.propagation_matrix(T3, O2)[2][0]),
    G("ttc.propagation_matrix", "0.000000", lambda: ttc.propagation_matrix(T3, O2)[0][2]),
    G("ttc.ttc_portfolio", "0.695266", lambda: ttc.ttc_portfolio(T3, O2)["portfolio"][0]),
    G("ttc.ttc_portfolio", "0.304734", lambda: ttc.ttc_portfolio(T3, O2)["portfolio"][1]),
    G("ttc.ttc_portfolio", "0.022189", lambda: ttc.ttc_portfolio(T3, O2)["default_rate"]),
    G("ttc.ttc_portfolio", "`iterations` 75", lambda: ttc.ttc_portfolio(T3, O2)["iterations"]),
    G("ttc.ttc_portfolio", "`converged` `True`", lambda: ttc.ttc_portfolio(T3, O2)["converged"]),
    G("ttc.ttc_portfolio", "0.695266", lambda: (0.2 + 0.05 * 0.7) / (0.1 + 0.01 * (1 - 0.7) + 0.2 + 0.05 * 0.7)),
    G("ttc.project", "0.897000", lambda: ttc.project(T3, [1, 0, 0], O2, 3)["portfolio"][1][0]),
    G("ttc.project", "0.216325", lambda: ttc.project(T3, [1, 0, 0], O2, 3)["portfolio"][3][1]),
    G("ttc.project", "0.010000", lambda: ttc.project(T3, [1, 0, 0], O2, 3)["default_rate"][0]),
    G("ttc.project", "0.016847", lambda: ttc.project(T3, [1, 0, 0], O2, 3)["default_rate"][2]),
    G("ttc.project", "0.609467", lambda: ttc.project(T3, [1, 0, 0], O2, 3)["distance_to_ttc"][0]),
    G("ttc.project", "0.058559", lambda: ttc.project(
        [T3, T3, [[0.8, 0.15, 0.05], [0.1, 0.8, 0.1], [0, 0, 1]]], [1, 0, 0], O2)["default_rate"][2]),
    G("ttc.project", "0.022189", lambda: ttc.project(T3, [1, 0, 0], O2, 3)["ttc"]["default_rate"]),
    # withdrawals.withdrawal_bounds: the counts C4 and the withdrawals W4 (grade 0: D 1, S 99, W 5; grade 1: D 5, S 95, W 10)
    G("withdrawals.withdrawal_bounds", "0.009524", lambda: withdrawals.withdrawal_bounds(C4, W4)["pd_unfollowed"][0]),
    G("withdrawals.withdrawal_bounds", "0.010000", lambda: withdrawals.withdrawal_bounds(C4, W4)["pd_industry"][0]),
    G("withdrawals.withdrawal_bounds", "0.057143", lambda: withdrawals.withdrawal_bounds(C4, W4)["pd_manski_upper"][0]),
    G("withdrawals.withdrawal_bounds", "0.010924", lambda: withdrawals.withdrawal_bounds(C4, W4)["pd_by_k"][0][2]),
    G("withdrawals.withdrawal_bounds", "0.136364", lambda: withdrawals.withdrawal_bounds(C4, W4)["pd_manski_upper"][1]),
    G("withdrawals.withdrawal_bounds", "0.001030", lambda: withdrawals.withdrawal_bounds(C4, W4)["identified"]["lower"][0]),
    G("withdrawals.withdrawal_bounds", "0.113974", lambda: withdrawals.withdrawal_bounds(C4, W4)["identified"]["upper"][0]),
    G("withdrawals.withdrawal_bounds", "27.923077", lambda: withdrawals.withdrawal_bounds(
        C4, W4, anchor_defaults=[2, 6, 12], anchor_obligors=100)["anchor"]["k"][0]),
    G("withdrawals.withdrawal_bounds", "0.020000", lambda: withdrawals.withdrawal_bounds(
        C4, W4, anchor_defaults=[2, 6, 12], anchor_obligors=100)["anchor"]["pd"][0]),
    G("withdrawals.withdrawal_bounds", "1.100000", lambda: withdrawals.withdrawal_bounds(
        C4, W4, anchor_defaults=[2, 6, 12], anchor_obligors=100)["anchor"]["defaults_implied"][0]),
    G("withdrawals.withdrawal_bounds", "0.189760", lambda: withdrawals.withdrawal_bounds(
        C4, W4, anchor_defaults=[2, 6, 12], anchor_obligors=100)["anchor"]["upper"][1]),
    G("withdrawals.withdrawal_bounds", "27.923077", lambda: withdrawals.withdrawal_bounds(C4, W4, thresholds=[0.02, 0.048, 0.15])["tipping"]["k"][0]),
    G("withdrawals.withdrawal_bounds", "0.547325", lambda: withdrawals.withdrawal_bounds(C4, W4, thresholds=[0.02, 0.048, 0.15])["tipping"]["k"][1]),
    G("withdrawals.withdrawal_bounds", "`status` `['flips_up', 'flips_down', 'robust']`", lambda: ex(
        withdrawals.withdrawal_bounds(C4, W4, thresholds=[0.02, 0.048, 0.15])["tipping"]["status"])),
    G("withdrawals.withdrawal_bounds", "`reason` `['ok', 'ok', 'ok']`", lambda: ex(withdrawals.withdrawal_bounds(C4, W4)["reason"])),
    # validation.transitions
    G("transitions.rating_time_homogeneity", "11.271429", lambda: vt.rating_time_homogeneity(PERIODS).statistic),
    G("transitions.rating_time_homogeneity", "0.186789", lambda: vt.rating_time_homogeneity(PERIODS).p_value),
    G("transitions.rating_time_homogeneity", "11.545860", lambda: vt.rating_time_homogeneity(PERIODS, form="lr").statistic),
    G("transitions.rating_time_homogeneity", "0.172645", lambda: vt.rating_time_homogeneity(PERIODS, form="lr").p_value),
    G("transitions.rating_time_homogeneity", "`dof` 8", lambda: vt.rating_time_homogeneity(PERIODS).extras["dof"]),
    G("transitions.rating_matrix_reference", "8.068903", lambda: vt.rating_matrix_reference(COUNTS3, REF).statistic),
    G("transitions.rating_matrix_reference", "0.089087", lambda: vt.rating_matrix_reference(COUNTS3, REF).p_value),
    G("transitions.rating_matrix_reference", "7.229853", lambda: vt.rating_matrix_reference(COUNTS3, REF).extras["chi2"]),
    G("transitions.rating_matrix_reference", "`dof` 4", lambda: vt.rating_matrix_reference(COUNTS3, REF).extras["dof"]),
    G("transitions.rating_matrix_reference", "0.000000", lambda: vt.rating_matrix_reference(COUNTS3, REF_IMPOSSIBLE).p_value),
    G("transitions.rating_matrix_reference", "`impossible_moves` `[(0, 2)]`", lambda: ex(
        vt.rating_matrix_reference(COUNTS3, REF_IMPOSSIBLE).extras["impossible_moves"])),
    G("transitions.rating_matrix_reference", "1.000000", lambda: vt.rating_matrix_reference(
        COUNTS3, [[0.8, 0.15, 0.05], [0.1, 0.7, 0.2], [0, 0, 1]]).p_value),
    G("transitions.rating_momentum", "0.473181", lambda: vt.rating_momentum(MOMENTUM).statistic),
    G("transitions.rating_momentum", "0.491527", lambda: vt.rating_momentum(MOMENTUM).p_value),
    G("transitions.rating_momentum", "0.346574", lambda: vt.rating_momentum(MOMENTUM).extras["coefficient"]),
    G("transitions.rating_momentum", "1.414214", lambda: vt.rating_momentum(MOMENTUM).extras["hazard_ratio"]),
    G("transitions.rating_momentum", "`n_events` 16", lambda: vt.rating_momentum(MOMENTUM).n_events),
]


def decimals(shown: str) -> int | None:
    m = re.fullmatch(r"-?\d+(?:\.(\d+))?", shown)
    return None if m is None else len(m.group(1) or "")


def numeric_of(shown: str) -> float | None:
    m = re.search(r"-?\d+(?:\.\d+)?", shown)
    return None if m is None else float(m.group())


def value_findings(shown: str, value: object) -> list[str]:
    """What is wrong with one recomputed golden: the engine's value does not agree with the shown string."""
    flag = re.search(r"`(True|False)`$", shown)
    literal = re.search(r"`(\[.*\]|\(.*\))`$", shown)
    if flag:
        ok = bool(value) is (flag.group(1) == "True") and isinstance(value, (bool, np.bool_))
        return [] if ok else [f"{shown}: the engine returned {value!r}"]
    if literal:
        return [] if literal.group(1) == str(value) else [f"{shown}: the engine returned {value}"]
    d = decimals(shown)
    expected = numeric_of(shown)
    if expected is None:
        return [f"{shown}: no number"]
    tol = 1e-12 if d is None else 0.5 * 10.0 ** -d + 1e-12
    if d is None:  # `iterations` 13: an integer shown after its key
        tol = 1e-12
    return [] if abs(float(value) - expected) <= tol else [f"{shown}: the engine returned {float(value)!r}"]


# --- the refusals: (engine name, the call, the exception, the text of the message the Invariants line states) --------------------------

def R(name: str, call: Callable[[], object], exc: type[BaseException], text: str) -> tuple[str, Callable[[], object], type[BaseException], str]:
    return name, call, exc, text


V = ValueError
REFUSALS = [
    R("estimators.cohort", lambda: estimators.cohort([1, 2, 3]), V, "counts must be a matrix, got shape"),
    R("estimators.cohort", lambda: estimators.cohort([[1, -1], [0, 1]]), V, "counts must be finite and non-negative"),
    R("estimators.cohort", lambda: estimators.cohort([[1, 2, 3], [4, 5, 6]]), V, "counts must be square, got shape"),
    R("estimators.cohort", lambda: estimators.cohort([[1, 0], [0, 1]], [1, 2, 3]), V, "non-negative numbers"),
    R("estimators.cohort", lambda: estimators.cohort([[1, 0], [0, 1]], treatment="x"), V, "treatment must be 'exclude' or 'state'"),
    R("estimators.pooled_cohort", lambda: estimators.pooled_cohort([]), V, "at least one period is needed"),
    R("estimators.pooled_cohort", lambda: estimators.pooled_cohort([[[1, 0], [0, 1]], [[1, 0, 0], [0, 1, 0], [0, 0, 1]]]), V,
      "every period's table must have the same shape"),
    R("estimators.pooled_cohort", lambda: estimators.pooled_cohort([[[1, 0], [0, 1]]], [[0, 0], [0, 0]]), V, "one withdrawals vector per period"),
    R("estimators.duration_generator", lambda: estimators.duration_generator({**PATHS, "to": [1, 2]}, 3), V,
      "every column of the segment table must have the same length"),
    R("estimators.duration_generator", lambda: estimators.duration_generator({**PATHS, "start": [1] * 10, "stop": [0] * 10}, 3), V,
      "a segment stops before it starts"),
    R("estimators.duration_generator", lambda: estimators.duration_generator({k: v for k, v in PATHS.items() if k != "to"}, 3), KeyError, "to"),
    R("em.em_generator", lambda: em.em_generator([]), V, "at least one step is needed"),
    R("em.em_generator", lambda: em.em_generator([{"counts": [[1, 0], [0, 1]], "dt": 0}]), V,
      "every step needs an m x m non-negative count matrix and a positive dt"),
    R("em.em_generator", lambda: em.em_generator([{"dt": 1}]), KeyError, "counts"),
    R("embedding.embedding_diagnostics", lambda: embedding.embedding_diagnostics([[1, 0, 0], [0, 1, 0]]), V, "a transition matrix must be square, got shape"),
    R("embedding.embedding_diagnostics", lambda: embedding.embedding_diagnostics([[1.1, -0.1], [0, 1]]), V,
      "a transition matrix must be finite and non-negative"),
    R("embedding.embedding_diagnostics", lambda: embedding.embedding_diagnostics([[0.5, 0.6], [0.5, 0.5]]), V,
      "every row of a transition matrix must sum to 1"),
    R("embedding.generator", lambda: embedding.generator(P4, method="cubic"), V, "method must be 'series', 'diagonal', 'weighted' or 'jlt'"),
    R("embedding.generator", lambda: embedding.generator([[0, 1], [1, 0]]), V, "the log series does not converge for this matrix (S >= 1)"),
    R("embedding.generator", lambda: embedding.generator([[0, 1], [0.5, 0.5]], method="jlt"), V,
      "row 0 has p_ii = 0: the JLT approximation needs log(p_ii)"),
    R("embedding.generator", lambda: embedding.generator([[0.5, 0.6], [0.5, 0.5]]), V, "every row of a transition matrix must sum to 1"),
    R("embedding.log_series", lambda: embedding.log_series([[0.5, 0.6], [0.5, 0.5]]), V, "every row of a transition matrix must sum to 1"),
    R("intervals.pd_wald", lambda: intervals.pd_wald(0, 0), V, "an empty grade (n = 0) has no PD to bound"),
    R("intervals.pd_wald", lambda: intervals.pd_wald(5, 3), V, "defaults must lie between 0 and n"),
    R("intervals.pd_wald", lambda: intervals.pd_wald(float("nan"), 3), V, "defaults and n must be finite"),
    R("intervals.pd_wald", lambda: intervals.pd_wald(1, 10, level=1.0), V, "level must lie in (0, 1)"),
    R("intervals.pd_wald", lambda: intervals.pd_wald(1, 10, rho=1.5), V, "rho must lie in [0, 1]"),
    R("intervals.pd_wald", lambda: intervals.pd_wald([1, 2], [10, 10], rho=0.1, trials=[5, 5]), V,
      "trials describe one grade's obligors: pass one grade at a time"),
    R("intervals.pd_wald", lambda: intervals.pd_wald(1, 10, rho=0.1, trials=[5, 4]), V, "trials must be one obligor's count each, summing to n"),
    R("intervals.pd_agresti_coull", lambda: intervals.pd_agresti_coull(0, 0), V, "an empty grade (n = 0) has no PD to bound"),
    R("intervals.pd_agresti_coull", lambda: intervals.pd_agresti_coull(5, 3), V, "defaults must lie between 0 and n"),
    R("intervals.pd_agresti_coull", lambda: intervals.pd_agresti_coull(1, 10, level=0), V, "level must lie in (0, 1)"),
    R("intervals.pd_agresti_coull", lambda: intervals.pd_agresti_coull(1, 10, rho=-0.1), V, "rho must lie in [0, 1]"),
    R("intervals.pd_jeffreys", lambda: intervals.pd_jeffreys(0, 0), V, "an empty grade (n = 0) has no PD to bound"),
    R("intervals.pd_jeffreys", lambda: intervals.pd_jeffreys(5, 3), V, "defaults must lie between 0 and n"),
    R("intervals.pd_jeffreys", lambda: intervals.pd_jeffreys(float("nan"), 3), V, "defaults and n must be finite"),
    R("intervals.pd_jeffreys", lambda: intervals.pd_jeffreys(1, 10, level=2), V, "level must lie in (0, 1)"),
    R("intervals.pd_bootstrap", lambda: intervals.pd_bootstrap(PATHS, 3, method="x"), V, "method is 'resample' or 'parametric'"),
    R("intervals.pd_bootstrap", lambda: intervals.pd_bootstrap(PATHS, 3, n_boot=1), V, "n_boot must be at least 2 and horizon positive"),
    R("intervals.pd_bootstrap", lambda: intervals.pd_bootstrap(PATHS, 3, horizon=0), V, "n_boot must be at least 2 and horizon positive"),
    R("intervals.pd_bootstrap", lambda: intervals.pd_bootstrap(PATHS, 3, level=1.5), V, "level must lie in (0, 1)"),
    R("intervals.pd_bootstrap", lambda: intervals.pd_bootstrap(PATHS, 3, method="parametric", default_state=0), V,
      "the parametric bootstrap simulates with default as the last state"),
    R("intervals.pd_bootstrap", lambda: intervals.pd_bootstrap(PATHS, 4), V, "have no time spent in them: no PD to bound"),
    R("intervals.exact_coverage", lambda: intervals.exact_coverage("score", 10, 0.1), V, "unknown interval 'score': one of"),
    R("intervals.exact_coverage", lambda: intervals.exact_coverage("wald", 0, 0.1), V, "n must be a positive whole number of obligors"),
    R("intervals.exact_coverage", lambda: intervals.exact_coverage("wald", 10.5, 0.1), V, "n must be a positive whole number of obligors"),
    R("intervals.exact_coverage", lambda: intervals.exact_coverage("wald", 10, 1.5), V, "a true PD must lie in [0, 1]"),
    R("intervals.exact_coverage", lambda: intervals.exact_coverage("wald", 10, 0.1, level=1.0), V, "level must lie in (0, 1)"),
    R("intervals.overlap_probability", lambda: intervals.overlap_probability("jeffreys", 10, [0.1, 0.2], 0.1), V,
      "overlap_probability takes one true PD per grade"),
    R("intervals.overlap_probability", lambda: intervals.overlap_probability("x", 10, 0.1, 0.2), V, "unknown interval 'x': one of"),
    R("intervals.overlap_probability", lambda: intervals.overlap_probability("wald", 10, -0.1, 0.2), V, "a true PD must lie in [0, 1]"),
    R("intervals.overlap_probability", lambda: intervals.overlap_probability("wald", 0, 0.1, 0.2), V, "n must be a positive whole number of obligors"),
    R("mobility.svd_mobility", lambda: mobility.svd_mobility([[1.0, 0.0]]), V, "a migration matrix must be square with at least two states, got shape"),
    R("mobility.svd_mobility", lambda: mobility.svd_mobility([[1.0, float("nan")], [0, 1]]), V, "the matrix must be finite"),
    R("mobility.trace_mobility", lambda: mobility.trace_mobility([[1.0]]), V, "a migration matrix must be square with at least two states, got shape"),
    R("mobility.trace_mobility", lambda: mobility.trace_mobility([[1.0, float("nan")], [0, 1]]), V, "the matrix must be finite"),
    R("ttc.propagation_matrix", lambda: ttc.propagation_matrix([[1, 0], [0, 1]], [1, 0]), V,
      "the transition matrix must be square with at least two grades and default, got"),
    R("ttc.propagation_matrix", lambda: ttc.propagation_matrix(T3, [0.5, 0.4, 0.1]), V,
      "origination into default breaks Theorem 1's second condition (o_n = 0)"),
    R("ttc.propagation_matrix", lambda: ttc.propagation_matrix(T3, [0.5, 0.4]), V, "the origination shares sum to"),
    R("ttc.ttc_portfolio", lambda: ttc.ttc_portfolio([[1.1, -0.1, 0], [0.1, 0.8, 0.1], [0, 0, 1]], O2), V,
      "the transition matrix must be finite and non-negative"),
    R("ttc.ttc_portfolio", lambda: ttc.ttc_portfolio([[0.9, 0.2, 0.0], [0.1, 0.8, 0.1], [0, 0, 1]], O2), V, "beyond atol 0.001"),
    R("ttc.ttc_portfolio", lambda: ttc.ttc_portfolio([[0.9, 0.1, 0.0], [0.1, 0.8, 0.1], [0.5, 0.0, 0.5]], O2), V,
      "default (the last state) must be absorbing"),
    R("ttc.ttc_portfolio", lambda: ttc.ttc_portfolio([[0, 1, 0], [1, 0, 0], [0, 0, 1]], O2), V,
      "the performing block is not primitive (Theorem 1's first condition): no unique TTC portfolio"),
    R("ttc.ttc_portfolio", lambda: ttc.ttc_portfolio(T3, [1.0]), V, "the origination vector must give 2 or 3 non-negative shares"),
    R("ttc.project", lambda: ttc.project(T3, [1, 0, 0], O2), V, "one matrix needs years >= 1"),
    R("ttc.project", lambda: ttc.project([1, 0, 0], [1, 0, 0], O2, 2), V, "transition is one matrix or one matrix per year"),
    R("ttc.project", lambda: ttc.project([T3, T3], [1, 0, 0], O2, 3), V, "years must equal the number of matrices"),
    R("ttc.project", lambda: ttc.project(T3, [0.5, 0.2, 0.0], O2, 2), V, "the portfolio must give 2 or 3 non-negative shares summing to 1"),
    R("withdrawals.withdrawal_bounds", lambda: withdrawals.withdrawal_bounds(C4, W4, level=1.0), V, "level must lie in (0, 1)"),
    R("withdrawals.withdrawal_bounds", lambda: withdrawals.withdrawal_bounds(C4, W4, k_grid=[]), V, "k_grid needs at least one value"),
    R("withdrawals.withdrawal_bounds", lambda: withdrawals.withdrawal_bounds(C4, W4, k_grid=[-1.0]), V,
      "k, an odds ratio, must be non-negative (np.inf is allowed: Manski's bound)"),
    R("withdrawals.withdrawal_bounds", lambda: withdrawals.withdrawal_bounds([[1, 2, 3], [4, 5, 6]], [0, 0]), V, "counts must be a square matrix, got shape"),
    R("withdrawals.withdrawal_bounds", lambda: withdrawals.withdrawal_bounds([[1, -1], [0, 1]], [0, 0]), V, "counts must be finite and non-negative"),
    R("withdrawals.withdrawal_bounds", lambda: withdrawals.withdrawal_bounds(C4, [5, 10, 5]), V, "withdrawn must be 4 non-negative numbers"),
    R("withdrawals.withdrawal_bounds", lambda: withdrawals.withdrawal_bounds(C4, W4, anchor_defaults=[1, 2]), V,
      "anchor_defaults and anchor_obligors must give one number for each of the 3 grades"),
    R("withdrawals.withdrawal_bounds", lambda: withdrawals.withdrawal_bounds(C4, W4, anchor_defaults=[-1, 2, 3]), V,
      "anchor_defaults and anchor_obligors must be finite, defaults non-negative"),
    R("withdrawals.withdrawal_bounds", lambda: withdrawals.withdrawal_bounds(C4, W4, anchor_defaults=[200, 2, 3], anchor_obligors=100), V,
      "an anchor needs 0 <= anchor_defaults <= anchor_obligors with a positive cohort"),
    R("transitions.rating_time_homogeneity", lambda: vt.rating_time_homogeneity(PERIODS, form="x"), V, "form is 'chi2' or 'lr'"),
    R("transitions.rating_time_homogeneity", lambda: vt.rating_time_homogeneity([[1, 2], [3, 4]]), V,
      "counts_by_period must have 3 dimensions with square trailing axes, got shape"),
    R("transitions.rating_time_homogeneity", lambda: vt.rating_time_homogeneity([[[1, -1], [0, 1]]] * 2), V,
      "counts_by_period must be finite and non-negative"),
    R("transitions.rating_matrix_reference", lambda: vt.rating_matrix_reference(COUNTS3, REF, form="x"), V, "form is 'lr' or 'chi2'"),
    R("transitions.rating_matrix_reference", lambda: vt.rating_matrix_reference([[1, 0], [0, 1]], REF), V,
      "counts and reference must have the same shape"),
    R("transitions.rating_matrix_reference", lambda: vt.rating_matrix_reference(COUNTS3, [[0.7, -0.2, 0.5], [0.15, 0.65, 0.2], [0, 0, 1]]), V,
      "reference must be finite and non-negative"),
    R("transitions.rating_matrix_reference", lambda: vt.rating_matrix_reference([1, 2], [[1, 0], [0, 1]]), V,
      "counts must have 2 dimensions with square trailing axes, got shape"),
    R("transitions.rating_momentum", lambda: vt.rating_momentum(PATHS, direction="sideways"), V, "direction must be 'down' or 'up'"),
    R("transitions.rating_momentum", lambda: vt.rating_momentum({k: v for k, v in PATHS.items() if k != "to"}), KeyError, "to"),
]

# Results that are not refusals but the not_evaluated answer: (name, call)
UNDEFINED = [
    ("transitions.rating_time_homogeneity", lambda: vt.rating_time_homogeneity([PERIODS[0]])),
    ("transitions.rating_matrix_reference", lambda: vt.rating_matrix_reference([[0, 0], [0, 0]], [[1, 0], [0, 1]])),
    ("transitions.rating_momentum", lambda: vt.rating_momentum(MOMENTUM, direction="up")),
]


# --- the invariants the Invariants lines state, each with a check that holds: (name, a phrase of the line, the check) -----------------

def _rows_sum(m: object, value: float) -> bool:
    return bool(np.allclose(np.asarray(m).sum(axis=1), value, atol=1e-12))


def _cohort_state_matches_exclude() -> bool:
    st = estimators.cohort(C4, W4, treatment="state")["matrix"]
    ex_ = estimators.cohort(C4, W4)["matrix"]
    return bool(np.allclose(st[0, :4] / st[0, :4].sum(), ex_[0]))


def _pooled_is_cohort_of_sum() -> bool:
    a = estimators.pooled_cohort([C4, C4B], [W4, W4B])["matrix"]
    b = estimators.cohort(np.array(C4) + np.array(C4B), np.array(W4) + np.array(W4B))["matrix"]
    return bool(np.allclose(a, b, atol=1e-15))


def _em_monotone() -> bool:
    r = em.em_generator(STEPS)
    return bool(np.all(np.diff(r["loglik"]) >= -1e-9) and _rows_sum(r["generator"], 0.0) and np.all(r["generator"][2] == 0.0))


def _series_exponentiates() -> bool:
    return bool(np.allclose(expm(embedding.log_series(P4)["generator"]), P4, atol=1e-12))


def _jeffreys_ends() -> bool:
    r = intervals.pd_jeffreys([0, 3, 10], [100, 100, 10])
    return bool(r["lower"][0] == 0.0 and r["upper"][2] == 1.0 and 0.0 < r["lower"][1] < 0.03 < r["upper"][1])


def _wald_symmetric() -> bool:
    r = intervals.pd_wald(10, 100)
    return bool(r["estimate"] == 0.1 and abs((r["upper"] - 0.1) - (0.1 - r["lower"])) < 1e-15)


def _ac_centre() -> bool:
    z = float(stats.norm.ppf(0.975))
    r = intervals.pd_agresti_coull(15, 531)
    return abs(r["estimate"] - (15 + z * z / 2) / (531 + z * z)) < 1e-15


def _coverage_by_hand() -> bool:
    n, p = 200, 0.005
    d = np.arange(n + 1)
    r = intervals.pd_wald(d, np.full(n + 1, n))
    by_hand = float(np.sum(stats.binom.pmf(d, n, p) * ((r["lower"] <= p) & (p <= r["upper"]))))
    return abs(by_hand - intervals.exact_coverage("wald", n, p)["coverage"]) < 1e-12


def _overlap_symmetric() -> bool:
    a = intervals.overlap_probability("wald", 100, 0.02, 0.05, n_b=400)
    b = intervals.overlap_probability("wald", 400, 0.05, 0.02, n_b=100)
    return abs(a - b) < 1e-12


def _two_state_closed_forms() -> bool:
    a, b = 0.1, 0.2
    two = [[1 - a, a], [b, 1 - b]]
    return bool(abs(mobility.svd_mobility(two) - math.sqrt(2 * (a * a + b * b)) / 2) < 1e-12 and abs(mobility.trace_mobility(two) - (a + b)) < 1e-12)


def _ttc_fixed_point() -> bool:
    r = ttc.ttc_portfolio(T3, O2)
    m = ttc.propagation_matrix(T3, O2)
    return bool(np.allclose(r["portfolio"] @ m, r["portfolio"], atol=1e-13) and abs(r["portfolio"].sum() - 1) < 1e-12 and r["portfolio"][-1] == 0
                and r["eigenvector_distance"] < 1e-10)


def _project_rows() -> bool:
    one = ttc.project(T3, [1, 0, 0], O2, 5)
    path = ttc.project([T3] * 5, [1, 0, 0], O2)
    return bool(one["portfolio"].shape == (6, 3) and one["default_rate"].shape == (5,) and np.allclose(one["portfolio"].sum(axis=1), 1.0)
                and "ttc" in one and "ttc" not in path and np.allclose(one["portfolio"], path["portfolio"]))


def _bounds_order() -> bool:
    r = withdrawals.withdrawal_bounds(C4, W4)
    cohort_pd = estimators.cohort(C4, W4)["matrix"][:3, 3]
    return bool(np.all(np.diff(r["pd_by_k"], axis=1) >= 0) and np.allclose(r["pd_industry"], cohort_pd, atol=1e-15)
                and np.allclose(r["pd_unfollowed"], r["defaults"] / r["n"]) and np.allclose(r["pd_manski_upper"], (r["defaults"] + r["withdrawn"]) / r["n"]))


def _no_defaults_reason() -> bool:
    r = withdrawals.withdrawal_bounds([[90, 10, 0], [5, 90, 5], [0, 0, 0]], [4, 4, 0])
    return bool(r["reason"][0] == "no_observed_defaults" and r["pd_by_k"][0][1] == r["pd_by_k"][0][2] == 0.0
                and abs(r["pd_manski_upper"][0] - 4 / 104) < 1e-15)


def _homogeneity_p() -> bool:
    r = vt.rating_time_homogeneity(PERIODS)
    return abs(r.p_value - float(stats.chi2.sf(r.statistic, r.extras["dof"]))) < 1e-15 and r.extras["chi2"] == r.statistic


INVARIANTS = [
    ("estimators.cohort", "each row of `matrix` sums to 1", lambda: _rows_sum(estimators.cohort(C4, W4)["matrix"], 1.0)),
    ("estimators.cohort", "`state` keeps them", _cohort_state_matches_exclude),
    ("estimators.pooled_cohort", "equals `cohort` of the summed tables", _pooled_is_cohort_of_sum),
    ("estimators.duration_generator", "rows of `generator` sum to 0", lambda: _rows_sum(estimators.duration_generator(PATHS, 3)["generator"], 0.0)),
    ("em.em_generator", "does not decrease", _em_monotone),
    ("embedding.log_series", "exponential of `generator` is the input matrix", _series_exponentiates),
    ("embedding.generator", "`valid` is `is_generator` of `generator`", lambda: all(
        embedding.generator(P0, method=m)["valid"] is embedding.is_generator(embedding.generator(P0, method=m)["generator"]) for m in ("series", "diagonal", "weighted", "jlt"))),
    ("intervals.pd_wald", "symmetric about", _wald_symmetric),
    ("intervals.pd_agresti_coull", "centre is", _ac_centre),
    ("intervals.pd_jeffreys", "lower bound is 0 at no default and the upper bound 1", _jeffreys_ends),
    ("intervals.exact_coverage", "binomial count 0 to `n`", _coverage_by_hand),
    ("intervals.overlap_probability", "symmetric", _overlap_symmetric),
    ("mobility.svd_mobility", "closed form", _two_state_closed_forms),
    ("ttc.ttc_portfolio", "fixed point", _ttc_fixed_point),
    ("ttc.project", "`years + 1` rows", _project_rows),
    ("withdrawals.withdrawal_bounds", "nondecreasing in `k`", _bounds_order),
    ("withdrawals.withdrawal_bounds", "`no_observed_defaults`", _no_defaults_reason),
    ("transitions.rating_time_homogeneity", "`chi2.sf(statistic, dof)`", _homogeneity_p),
]


# --- the page -----------------------------------------------------------------------------------------------------------------------

def page_text() -> str:
    return PAGE.read_text(encoding="utf-8")


def sections(text: str) -> dict[str, str]:
    """The text of every section (heading to the next heading of level 2 or 3) by its dotted name."""
    out: dict[str, str] = {}
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = re.match(r"^### `(riskvalidation(?:\.\w+)+)`\s*$", lines[i])
        if not m:
            i += 1
            continue
        j = i + 1
        in_fence = False
        while j < len(lines):
            if lines[j].startswith(FENCE):
                in_fence = not in_fence
            if not in_fence and re.match(r"^#{2,3} ", lines[j]):
                break
            j += 1
        out[m.group(1)] = "\n".join(lines[i:j])
        i = j
    return out


def line_of(section: str, label: str) -> str:
    """The bullet `- <label>:` of a section with its continuation lines (indented by two spaces), or ''."""
    lines = section.split("\n")
    for i, ln in enumerate(lines):
        if ln.startswith(f"- {label}:"):
            j = i + 1
            while j < len(lines) and lines[j].startswith("  "):
                j += 1
            return " ".join(x.strip() for x in lines[i:j])  # a hard wrap inside a quoted message is not another text
    return ""


SHORT = {m.rsplit(".", 1)[-1]: m for m in MODULES}


def full(name: str) -> str:
    """`estimators.cohort` is `riskvalidation.transitions.estimators.cohort`: the module's last component names it."""
    short, _, leaf = name.partition(".")
    return f"{SHORT[short]}.{leaf}"


def section_findings(text: str) -> list[str]:
    secs = sections(text)
    out = []
    for dotted in NAMES:
        sec = secs.get(dotted)
        if sec is None:
            out.append(f"{dotted}: no section")
            continue
        short = dotted.rsplit(".", 1)[-1]
        block = re.search(rf"{FENCE}python\n(.*?)\n{FENCE}", sec, re.S)
        if block is None or not re.search(rf"^def {short}\(", block.group(1), re.M):
            out.append(f"{dotted}: no python block with its def")
        for label in ("Units", "Invariants", "Golden"):
            if not line_of(sec, label):
                out.append(f"{dotted}: no {label} line")
        if short in REGISTERED and not line_of(sec, "Registry"):
            out.append(f"{dotted}: a registered test with no Registry line")
    return out


def golden_findings(text: str) -> list[str]:
    secs = sections(text)
    out = []
    for name, shown, _ in GOLDENS:
        dotted = full(name)
        golden = line_of(secs.get(dotted, ""), "Golden")
        if shown not in golden:
            out.append(f"{dotted}: the Golden line does not show {shown}")
    return out


def standing_findings(text: str) -> list[str]:
    outside = re.sub(rf"{FENCE}.*?{FENCE}", "", text, flags=re.S)
    return [f"standing word: {m.group()}" for m in STANDING_WORDS.finditer(outside)] + \
           [f"line pointer: {m.group()}" for m in LINE_POINTER.finditer(outside)]


def refusal_findings(call: Callable[[], object], exc: type[BaseException], text: str, stated_in: str) -> list[str]:
    """What is wrong with one refusal: the call does not raise `exc` with `text`, or the section does not state it."""
    out = []
    try:
        call()
    except exc as e:  # noqa: PERF203
        if text not in str(e):
            out.append(f"raised {type(e).__name__}({e}) which lacks {text!r}")
    except BaseException as e:  # noqa: BLE001
        out.append(f"raised {type(e).__name__}, not {exc.__name__}")
    else:
        out.append(f"did not raise {exc.__name__}")
    if text not in stated_in:
        out.append(f"the Invariants line does not state {text!r}")
    return out


def mutated(text: str, old: str, new: str) -> str:
    assert text.count(old) >= 1, old
    return text.replace(old, new, 1)


# --- the tests ----------------------------------------------------------------------------------------------------------------------

def test_the_list_is_what_the_pipeline_uses_from_the_packages() -> None:
    """The 24 names of the page are the names the scan of the coverage guard finds in `data-pipeline/**/*.py` in these two packages."""
    used = set()
    for dotted in cover.scan(cover.pipeline_files()):
        obj = cover.resolve(dotted)
        if inspect.isfunction(obj) or inspect.isclass(obj):
            canonical = f"{obj.__module__}.{obj.__name__}"
            if cover.package_of(canonical) in PACKAGES and not obj.__name__.startswith("_"):
                used.add(canonical)
    assert len(NAMES) == SECTIONS_STATED
    assert sorted(used - set(NAMES)) == [], "names the pipeline uses that the list of this test lacks"
    assert sorted(set(NAMES) - used) == [], "names of the list that the pipeline no longer uses"


def test_the_page_heads_its_version_and_has_a_section_per_name_with_units_invariants_and_golden() -> None:
    text = page_text()
    assert engine_pages.heading_version(PAGE, CONTRACT) == engine_pages.catalog_version(CONTRACT)
    assert section_findings(text) == []
    assert len(sections(text)) >= len(NAMES)


def test_every_name_is_importable_from_its_defining_module() -> None:
    for dotted in NAMES:
        module, _, name = dotted.rpartition(".")
        obj = getattr(importlib.import_module(module), name)
        assert inspect.isfunction(obj) and obj.__module__ == module, dotted


@pytest.mark.parametrize("name", sorted(REGISTERED))
def test_a_registered_test_states_its_id_its_policy_key_and_the_direction_of_its_light(name: str) -> None:
    sec = sections(page_text())[full(f"transitions.{name}")]
    reg = line_of(sec, "Registry")
    test_id = REGISTERED[name]
    spec = registry_spec(test_id)
    assert f"test id `{test_id}`" in reg and f"policy key `{test_id}`" in reg, reg
    assert f"decision `{spec.decision}`" in reg, reg
    threshold = default_policy().thresholds.get(test_id)
    assert threshold is not None and threshold.kind == "p_value" == spec.decision, test_id
    assert f"red when p < {threshold.red}" in reg and f"amber when p < {threshold.amber}" in reg, reg
    assert "small p-value is the bad direction" in reg, reg


def test_the_conventions_state_the_policy_the_result_record_the_states_and_the_segment_table() -> None:
    text = page_text()
    assert default_policy().label in text, "the page names the packaged policy it states lights under"
    for field in ("test_id", "p_value", "metric", "policy_version", "alpha_amber", "alpha_red", "light", "inputs_hash", "extras"):
        assert f"`{field}`" in text, field
    for token in ("CENSORED_END", "WITHDRAWN", "`obligor`", "`start`", "`stop`", "`state`", "`to`"):
        assert token in text, token
    assert estimators.CENSORED_END == -1 and estimators.WITHDRAWN == -2, "the sentinels of the segment table the page states"


@pytest.mark.parametrize("name,shown,call", GOLDENS, ids=[f"{n}:{s}" for n, s, _ in GOLDENS])
def test_a_golden_of_the_page_recomputes_through_the_pinned_engine(name: str, shown: str, call: Callable[[], object]) -> None:
    value = call()
    assert value is not None, f"{name} {shown}: the call did not produce the value"
    assert value_findings(shown, value) == []
    assert golden_findings(page_text()) == []


def test_the_goldens_of_the_page_cover_every_section() -> None:
    covered = {full(n) for n, _, _ in GOLDENS}
    assert covered == set(NAMES), sorted(set(NAMES) - covered)


@pytest.mark.parametrize("name,call,exc,text", REFUSALS, ids=[f"{n}:{t[:40]}" for n, _, _, t in REFUSALS])
def test_each_refusal_the_invariants_line_states_is_raised_with_its_text(name: str, call, exc: type[BaseException], text: str) -> None:
    sec = sections(page_text())[full(name)]
    findings = refusal_findings(call, exc, text, line_of(sec, "Invariants"))
    assert findings == [], findings


def test_every_section_states_a_refusal_or_the_absence_of_one() -> None:
    refused = {full(n) for n, _, _, _ in REFUSALS}
    for dotted in sorted(set(NAMES) - refused):  # a total function of its inputs: the page says so
        inv = line_of(sections(page_text())[dotted], "Invariants")
        assert re.search(r"no refusal|never raises", inv), (dotted, inv)


@pytest.mark.parametrize("name,phrase,check", INVARIANTS, ids=[f"{n}:{p[:30]}" for n, p, _ in INVARIANTS])
def test_an_invariant_the_page_states_holds_through_the_pinned_engine(name: str, phrase: str, check: Callable[[], bool]) -> None:
    assert check() is True
    assert phrase in line_of(sections(page_text())[full(name)], "Invariants"), phrase


@pytest.mark.parametrize("name,call", UNDEFINED, ids=[n for n, _ in UNDEFINED])
def test_an_undefined_statistic_is_a_not_evaluated_row_never_a_number(name: str, call) -> None:
    result = call()
    assert result.light.value == "not_evaluated" and result.statistic is not None and math.isnan(result.statistic)
    assert result.to_dict()["statistic"] is None, "to_dict turns the NaN into null"
    inv = line_of(sections(page_text())[full(name)], "Invariants")
    assert "`not_evaluated`" in inv and "null" in inv and result.notes in inv.replace("\n", " "), inv


def test_the_same_seed_gives_the_same_draw_and_a_different_seed_another() -> None:
    for method in ("resample", "parametric"):
        a = intervals.pd_bootstrap(T10, 3, method=method, n_boot=50, seed=3)
        b = intervals.pd_bootstrap(T10, 3, method=method, n_boot=50, seed=3)
        c = intervals.pd_bootstrap(T10, 3, method=method, n_boot=50, seed=4)
        assert np.array_equal(a["lower"], b["lower"]) and np.array_equal(a["se"], b["se"]) and not np.array_equal(a["se"], c["se"]), method
    assert "same `seed`" in sections(page_text())["riskvalidation.transitions.intervals.pd_bootstrap"]
    # the other functions of the page draw nothing: they take no seed
    for fn in (estimators.cohort, estimators.duration_generator, em.em_generator, intervals.pd_wald, ttc.project, withdrawals.withdrawal_bounds,
               vt.rating_momentum):
        assert "seed" not in inspect.signature(fn).parameters, fn.__name__


def test_the_published_worked_example_of_schuermann_and_hanson_table_5() -> None:
    """Schuermann and Hanson (2004), Table 5, BB in 2002 by the cohort method, 531 obligors: the Wald and Agresti-Coull intervals in basis
    points, independent and with a default correlation of 1% and 2% (3.4). The count of defaults is not printed; 15 is the one count that
    gives every printed bound (the engine's own test says so)."""
    printed = {  # rho: (N-dagger, Wald (lower, upper, length), Agresti-Coull (lower, upper, length))
        0.0: (531, (141.56, 423.41, 281.84), (168.03, 464.71, 296.68)),
        0.01: (84.3, (0.00, 636.20, 636.20), (38.25, 938.00, 899.75)),
        0.02: (45.8, (0.00, 762.45, 762.45), (0.00, 1332.56, 1332.56)),
    }
    for rho, (n_dagger, wald, ac) in printed.items():
        w = intervals.pd_wald(15, 531, rho=rho)
        a = intervals.pd_agresti_coull(15, 531, rho=rho)
        assert round(w["n_effective"], 1) == n_dagger
        assert tuple(bp(w[k]) for k in ("lower", "upper", "length")) == wald, rho
        assert tuple(bp(a[k]) for k in ("lower", "upper", "length")) == ac, rho
    for d in (14, 16):
        assert bp(intervals.pd_wald(d, 531)["lower"]) != 141.56
    page = page_text()
    for shown in ("Table 5", "15 defaults among 531 obligors", "141.56", "1332.56", "899.75"):
        assert shown in page, shown


def _pdf_text(path: Path) -> str:
    from pypdf import PdfReader

    return "\n".join(p.extract_text() or "" for p in PdfReader(str(path)).pages).replace(" .", ".")


def _printed_matrix(text: str, anchor: str, n: int = 8) -> np.ndarray:
    seg = text[text.index(anchor):]
    return np.array([float(x) for x in re.findall(r"-?\d\.\d{3,6}", seg)[: n * n]]).reshape(n, n)


@needs_irw
def test_the_published_distances_of_israel_rosenthal_and_wei_reproduce_from_the_printed_matrices() -> None:
    """Israel, Rosenthal and Wei (2001), section 4: the printed matrices (read from the paper under the data root, never committed) give
    the printed L1 distances of the diagonal adjustment (2), the weighted adjustment (2') and the approximation (3)."""
    text = _pdf_text(IRW_PDF).replace("\u2212", "-")
    mats = {
        "jlt": _printed_matrix(text, "their Table 3"),
        "moodys": _printed_matrix(text, "we obtain the\nfollowing transition matrix"),
        "sp1999": _printed_matrix(text, "we obtain the following annual transition matrix"),
    }
    published = {"jlt": (0.116900, 0.002736, 0.002686), "moodys": (0.100047, 0.001401, 0.001371), "sp1999": (0.103516, 0.001096, 0.001088)}
    for name, p in mats.items():
        assert np.allclose(p.sum(axis=1), 1.0, atol=3e-4) and p[7, 7] == 1.0
        assert embedding.embedding_diagnostics(p)["theorem3_c"], name
        assert round(embedding.generator(p, method="diagonal")["l1_distance"], 6) == published[name][1], name
        assert round(embedding.generator(p, method="weighted")["l1_distance"], 6) == published[name][2], name
        if name != "jlt":
            assert round(embedding.l1_distance(p, embedding.jlt_generator(p)), 6) == published[name][0], name
    page = page_text()
    for shown in ("0.002736", "0.002686", "0.001401", "0.001371", "0.001096", "0.001088", "0.100047", "0.103516"):
        assert shown in page, shown


@needs_engelmann
def test_the_published_ttc_portfolio_and_projection_extremes_of_engelmann_reproduce() -> None:
    """Engelmann (2024), section 4: the TTC portfolio of the matrix (11) (read from the paper under the data root), its PD of 1.198%, the PD
    of three starting portfolios and the extremes of the projection over 50 years under the unstressed matrix."""
    text = _pdf_text(ENGELMANN_PDF)
    t = np.array([float(x) for x in re.findall(r"\d\.\d{4}", text[text.index("page 3, is used"):])[:64]]).reshape(8, 8)
    assert np.allclose(t.sum(axis=1), 1.0, atol=1e-4) and t[7, 7] == 1.0  # the print rounds to four digits
    o = [0.00, 0.20, 0.30, 0.30, 0.20, 0.00, 0.00, 0.00]
    r = ttc.ttc_portfolio(t, o)
    assert tuple(np.round(r["portfolio"], 4)) == (0.0183, 0.1423, 0.3379, 0.2633, 0.1321, 0.0911, 0.0150, 0.0)
    assert round(100 * r["default_rate"], 3) == 1.198
    starts = {  # (start, its printed PD in %, the printed extreme of its projection), each printed value with its decimals
        "W_init": ([0.00, 0.00, 0.20, 0.40, 0.30, 0.10, 0.00, 0.00], (1.161, 3), None),
        "W_init 2": ([0.70, 0.00, 0.00, 0.00, 0.00, 0.25, 0.05, 0.00], (2.725, 3), ("min", 0.722, 3)),
        "W tilde": ([0.01, 0.02, 0.10, 0.30, 0.41, 0.15, 0.01, 0.00], (1.83, 2), ("max", 2.14, 2)),
    }

    def prints_as(value: float, printed: float, decimals_: int) -> bool:
        return abs(value - printed) <= 0.5 * 10.0 ** -decimals_ + 1e-9

    for name, (w0, (pd0, dec0), extreme) in starts.items():
        rates = 100 * ttc.project(t, w0, o, 50)["default_rate"]
        assert prints_as(rates[0], pd0, dec0), (name, rates[0])
        if extreme:
            kind, printed, dec = extreme
            assert prints_as(rates.min() if kind == "min" else rates.max(), printed, dec), name
    page = page_text()
    for shown in ("1.198", "0.0183, 0.1423, 0.3379", "0.722", "2.14"):
        assert shown in page, shown


def test_the_page_states_no_standing_word_and_no_line_pointer_and_enough_equations() -> None:
    text = page_text()
    assert standing_findings(text) == []
    blocks = re.findall(rf"^{FENCE}math$", text, re.M)
    assert len(blocks) >= MIN_DISPLAY_EQUATIONS, len(blocks)


def test_the_page_lists_the_public_names_of_the_modules_it_does_not_show() -> None:
    """The names of the modules' `__all__` that have no section are listed once, by module, in the last section of the page."""
    text = page_text()
    tail = text.split("## Names of the modules this page does not show", 1)
    assert len(tail) == 2, "the closing section is missing"
    for module, names in MODULES.items():
        mod = importlib.import_module(module)
        public = [n for n in mod.__all__ if callable(getattr(mod, n))]
        for n in sorted(n for n in public if n not in names):
            assert f"`{n}`" in tail[1], f"{module}.{n}"


def test_the_catalog_row_the_history_row_and_the_producer_tests() -> None:
    catalog = engine_pages.CATALOG.read_text(encoding="utf-8")
    table, history = catalog.split("## Contracts", 1)[1].split("## History", 1)
    rows = [ln for ln in table.splitlines() if ln.startswith(f"| {CONTRACT} |")]
    assert len(rows) == 1, rows
    cells = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    assert cells[1] == engine_pages.catalog_version(CONTRACT)
    assert cells[3] == "docs/contracts/engine/transitions-api.md"
    assert f"| {CONTRACT} | 1.0.0 |" in history and re.search(rf"\| {CONTRACT} \| 1\.0\.0 \| \d{{4}}-\d\d-\d\d \| .* \| initial \|", history)
    node_ids = re.findall(rf"tests/contracts_w1/{re.escape(THIS)}::(\w+)", rows[0])
    assert node_ids, "the row names this file's tests as its producer and consumer tests"
    module_text = Path(__file__).read_text(encoding="utf-8")
    for node in node_ids:
        assert re.search(rf"^def {node}\(", module_text, re.M), node
    assert "ImportError" in cells[8], "the missing-data cell states what a bake does when the pinned engine lacks a function"


def test_the_coverage_guard_no_longer_excludes_these_packages() -> None:
    assert not set(PACKAGES) & set(cover.FIRST_WAVE_PACKAGES)
    measured = cover.measure(cover.pipeline_files())
    assert not [n for n in measured["first_wave"] if cover.package_of(n) in PACKAGES], measured["first_wave"]
    unshown = [n for n in measured["unshown"] if cover.package_of(n) in PACKAGES]
    assert unshown == [], unshown  # the names of other packages are the other pages' units


# --- the adversarial cases: each plant is found, the committed page is the control ------------------------------------------------------

def test_adversarial_the_committed_page_is_clean() -> None:
    text = page_text()
    assert section_findings(text) == [] and golden_findings(text) == [] and standing_findings(text) == []


def test_adversarial_a_section_removed_from_a_copy_of_the_page_is_found() -> None:
    text = page_text()
    planted = mutated(text, "### `riskvalidation.transitions.ttc.project`", "### `retired`")
    assert any("ttc.project: no section" in f for f in section_findings(planted)), section_findings(planted)
    renamed = mutated(text, "### `riskvalidation.transitions.intervals.pd_wald`", "### `riskvalidation.transitions.intervals.pd_waldx`")
    assert any("pd_wald: no section" in f for f in section_findings(renamed))


def test_adversarial_a_missing_def_line_or_golden_line_is_found() -> None:
    text = page_text()
    sec = sections(text)["riskvalidation.transitions.mobility.trace_mobility"]
    no_def = text.replace(sec, sec.replace("def trace_mobility(", "def trace_mobilitx(", 1), 1)
    assert any("trace_mobility: no python block with its def" in f for f in section_findings(no_def))
    no_golden = text.replace(sec, sec.replace("- Golden:", "- Gold:", 1), 1)
    assert any("trace_mobility: no Golden line" in f for f in section_findings(no_golden))


@pytest.mark.parametrize("name,shown", [("mobility.svd_mobility", "0.120605"), ("estimators.cohort", "0.761905"), ("ttc.ttc_portfolio", "0.022189")])
def test_adversarial_a_golden_changed_in_its_last_digit_is_found(name: str, shown: str) -> None:
    text = page_text()
    changed = shown[:-1] + str((int(shown[-1]) + 1) % 10)
    golden = line_of(sections(text)[full(name)], "Golden")
    assert shown in golden
    planted = text.replace(golden, golden.replace(shown, changed), 1)
    found = golden_findings(planted)
    assert any(shown in f for f in found), found
    value = next(call for n, s, call in GOLDENS if n == name and s == shown)()  # and the engine does not return the changed value
    assert value_findings(shown, value) == [] and value_findings(changed, value) != []


def test_adversarial_a_golden_follows_its_input_not_a_copied_literal() -> None:
    """A golden is computed: changing one input of a call moves the value away from the shown digits."""
    base = estimators.cohort(C4, W4, treatment="state")["matrix"][0][0]
    moved = estimators.cohort([[81, 15, 4, 1], *C4[1:]], W4, treatment="state")["matrix"][0][0]
    assert base == pytest.approx(0.761905, abs=5e-7) and abs(moved - base) > 1e-3
    assert mobility.svd_mobility(np.eye(7) * 0.8 + 0.2 / 7) != pytest.approx(0.120605, abs=5e-7)
    assert ttc.ttc_portfolio(T3, [0.6, 0.4])["default_rate"] != pytest.approx(0.022189, abs=5e-7)


def test_adversarial_a_refusal_that_does_not_raise_is_found() -> None:
    inv = "`ValueError` `level must lie in (0, 1)`"
    assert refusal_findings(lambda: intervals.pd_wald(1, 10, level=0.9), ValueError, "level must lie in (0, 1)", inv)[0].startswith("did not raise")
    assert refusal_findings(lambda: intervals.pd_wald(1, 10, level=1.0), ValueError, "level must lie in (0, 1)", inv) == []
    assert any("lacks" in f for f in refusal_findings(lambda: intervals.pd_wald(1, 10, level=1.0), ValueError, "level must lie in (0, 2)", inv))
    assert any("not ValueError" in f for f in refusal_findings(lambda: intervals.pd_wald(1, 10, level="x"), ValueError, "level", "level"))


def test_adversarial_a_standing_word_and_a_line_pointer_are_found() -> None:
    text = page_text()
    assert any("standing word" in f for f in standing_findings(text + "\nThe classical estimator of the state of the art.\n"))
    assert any("line pointer" in f for f in standing_findings(text + "\nSee ttc.py:123 for the loop.\n"))
    assert standing_findings(text + f"\n{FENCE}python\n# classical, ttc.py:1\n{FENCE}\n") == [], "a fenced block is not prose"


def test_adversarial_a_golden_flag_and_a_literal_are_compared_exactly() -> None:
    assert value_findings("`converged` `True`", True) == [] and value_findings("`converged` `True`", False) != []
    assert value_findings("`theorem3_c` `[(0, 2)]`", "[(0, 2)]") == [] and value_findings("`theorem3_c` `[(0, 2)]`", "[]") != []
    assert value_findings("`iterations` 13", 13) == [] and value_findings("`iterations` 13", 14) != []


def test_adversarial_the_coverage_guard_finds_a_section_of_this_page_removed() -> None:
    """The coverage guard, run on a copy of the pages without the section of `ttc_portfolio`, finds it unshown; on the committed pages it does not."""
    import shutil
    import tempfile

    folder = Path(tempfile.mkdtemp(prefix="w1-pages-", dir=os.environ.get("CAOS_TEMP_ROOT")))
    try:
        for page in cover.PAGES.glob("*.md"):
            text = page.read_text(encoding="utf-8")
            if page.name == PAGE.name:
                text = mutated(text, "### `riskvalidation.transitions.ttc.ttc_portfolio`", "### `retired`")
            (folder / page.name).write_bytes(text.encode("utf-8"))
        found = cover.measure(cover.pipeline_files(), folder)["unshown"]
        assert "riskvalidation.transitions.ttc.ttc_portfolio" in found, found
        assert "riskvalidation.transitions.ttc.ttc_portfolio" not in cover.measure(cover.pipeline_files())["unshown"]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
