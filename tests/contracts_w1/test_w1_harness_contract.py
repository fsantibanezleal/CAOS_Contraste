"""W1 (E1-c3, BL-154): the engine contract `engine-harness-api`, the page of the test harness packages of `riskvalidation`.

The page `docs/contracts/engine/harness-api.md` governs the packages `riskvalidation.core` (the result record, the policy and the registry),
`riskvalidation.generators` (the known-truth generators and the size and power studies), `riskvalidation.harness` (the rates, the exact
rejection probabilities, the estimator performance and the simulation) and `riskvalidation.validation.sequential` (the e-process monitors).
These tests hold it from this side of the boundary, through the pinned engine:

* every name the pipeline uses from those packages (the scan of the coverage guard, re-measured here) has a section with its signature, its
  Units, Invariants and Golden lines; a registered monitor states its registry id, its policy key and the direction of its light;
* every golden of the page recomputes through the pinned engine (the inputs are written here, the value shown on the page is the one the
  engine returns, never copied), and the closed forms the engine claims are recomputed here by an independent route (scipy);
* every refusal the Invariants line states is raised, with the exception type and the text the code raises;
* a seed gives the same draw, and a different seed another one;
* an adversarial case per kind: a section removed from a copy of the page, a golden changed in its last digit, a refusal that does not
  raise, a standing word and a line pointer: each is found, and the committed page is the control.
"""
from __future__ import annotations

import dataclasses
import importlib
import inspect
import math
import os
import pkgutil
import re
from pathlib import Path
from typing import Callable

import numpy as np
import pytest

pytest.importorskip("riskvalidation")

import engine_pages  # noqa: E402  (tests/engine_pages.py: the catalog version and the page heading)
import test_engine_pages_cover_pipeline_calls as cover  # noqa: E402  (tests/contracts: the scan of the pipeline's engine names)
from scipy import integrate, stats  # noqa: E402
from scipy.linalg import expm  # noqa: E402

import riskvalidation.core.policy as pol  # noqa: E402
import riskvalidation.core.registry as reg  # noqa: E402
import riskvalidation.generators as gn  # noqa: E402
import riskvalidation.harness as hn  # noqa: E402
import riskvalidation.validation.sequential as sq  # noqa: E402
from riskvalidation.core.result import Light, TestResult  # noqa: E402
from riskvalidation.generators import size_studies as ss  # noqa: E402
from riskvalidation.generators.paths import RatingPaths  # noqa: E402

ROOT = engine_pages.ROOT
PAGE = ROOT / "docs" / "contracts" / "engine" / "harness-api.md"
CONTRACT = "engine-harness-api"
FENCE = "`" * 3
THIS = Path(__file__).name

PACKAGES = (
    "riskvalidation.core", "riskvalidation.generators", "riskvalidation.harness", "riskvalidation.validation.sequential",
)
MODULES: dict[str, tuple[str, ...]] = {
    "riskvalidation.core.policy": ("default_policy",),
    "riskvalidation.core.registry": ("spec", "catalogue", "TestSpec"),
    "riskvalidation.core.result": ("TestResult",),
    "riskvalidation.generators._base": ("jsonable",),
    "riskvalidation.generators.counts": ("DefaultCounts", "feed_cell", "feed_grades", "feed_series"),
    "riskvalidation.generators.ratings": ("GradeFrequencies", "Migrations", "break_monotonicity", "concentrate", "decaying_matrix"),
    "riskvalidation.generators.scores": ("BinormalScores", "LogisticPortfolio"),
    "riskvalidation.generators.framingham": ("NestedLda",),
    "riskvalidation.generators.drift": ("TwoSample",),
    "riskvalidation.generators.hits": ("VarHits",),
    "riskvalidation.generators.paths": ("RatingPaths",),
    "riskvalidation.generators.size_studies": ("simulate_study", "Study"),
    "riskvalidation.harness.rates": ("Rate", "agrees", "agrees_with_published", "size_bound", "within_size", "wilson_interval"),
    "riskvalidation.harness.exact": ("rejection_probability", "traffic_lights_rejection_probability", "wp14_true_confidence"),
    "riskvalidation.harness.performance": ("estimator_performance",),
    "riskvalidation.harness.run": ("metric_above", "simulate", "Rule", "Simulation"),
    "riskvalidation.validation.sequential.monitor": ("detection_time", "EProcessResult", "GradeEProcessResult"),
    "riskvalidation.validation.sequential.e_backtest": ("e_backtest_var", "e_backtest_es", "EBacktestResult"),
    "riskvalidation.validation.sequential.battery": ("eprocess_battery",),
    "riskvalidation.validation.sequential.pd_grades": ("pd_grade_eprocess",),
    "riskvalidation.validation.sequential.var_hits": ("var_hit_clustering_eprocess", "var_hit_eprocess"),
}
NAMES = tuple(f"{m}.{n}" for m, ns in MODULES.items() for n in ns)
CLASSES = {"TestSpec", "TestResult", "DefaultCounts", "GradeFrequencies", "Migrations", "BinormalScores", "LogisticPortfolio", "NestedLda",
           "TwoSample", "VarHits", "RatingPaths", "Study", "Rate", "Rule", "Simulation", "EProcessResult", "GradeEProcessResult",
           "EBacktestResult"}
# classes the pipeline does not construct and whose fields it reads through a result (a record returned by a function it calls)
READ_NOT_USED = {"riskvalidation.core.registry.TestSpec", "riskvalidation.generators.size_studies.Study", "riskvalidation.harness.run.Rule",
                 "riskvalidation.harness.run.Simulation", "riskvalidation.validation.sequential.monitor.EProcessResult",
                 "riskvalidation.validation.sequential.monitor.GradeEProcessResult",
                 "riskvalidation.validation.sequential.e_backtest.EBacktestResult"}
LIGHT = "riskvalidation.core.result.Light"  # an enumeration: shown in the block of the TestResult section
VALUES = ("GH_NODES", "GH_WEIGHTS")  # values of generators._base the pipeline reads: shown in one values section
REGISTERED = {
    "eprocess_battery": "sequential.battery", "pd_grade_eprocess": "sequential.pd_grades",
    "var_hit_eprocess": "sequential.var_hits", "var_hit_clustering_eprocess": "sequential.var_hit_clustering",
    "e_backtest_var": "sequential.e_backtest_var", "e_backtest_es": "sequential.e_backtest_es",
}
STANDING_WORDS = re.compile(r"\b(classical|state[- ]of[- ]the[- ]art|SOTA|BS-\d+|beyond the state)\b", re.I)
LINE_POINTER = re.compile(r"\w+\.py:\d")
MIN_DISPLAY_EQUATIONS = 14

# --- the inputs the goldens are computed on -----------------------------------------------------------------------------------------

Q3 = np.array([[-0.2, 0.15, 0.05], [0.1, -0.3, 0.2], [0.0, 0.0, 0.0]])  # a three-state generator, default last and absorbing
PANEL = {"n": np.array([[1000, 500], [1000, 500]]), "d": np.array([[7, 15], [8, 9]]), "pd": np.array([[0.01, 0.02], [0.01, 0.02]])}
HITS30 = np.zeros(30)
HITS30[[5, 10, 12]] = 1.0
HITS60 = np.zeros(60)
HITS60[10:16] = 1.0  # six hits in a row
D6 = np.array([[2, 0], [3, 0], [3, 0], [4, 0], [3, 0], [4, 0]])  # defaults of two grades over six steps
N6 = np.full((6, 2), 100)
LOSS60 = np.where(HITS60 == 1.0, 3.0, 1.0)  # a loss of 3 on a hit day, 1 otherwise: a VaR forecast of 2 is exceeded on the six hit days
VAR60, ES60 = np.full(60, 2.0), np.full(60, 3.5)
NESTED_EFFECTS = (0.65, -0.47, 0.48, 0.62)


def mk_result(**kw) -> TestResult:
    base = dict(test_id="t", h0="h", reference="r", policy_version="v", light=Light.GREEN)
    base.update(kw)
    return TestResult(**base)


def pct(x: float) -> float:
    return round(100.0 * x, 2)


def eprocess_by_formula(hits, alpha, multipliers):
    """The e-process of the report, `E_t = sum_m w_m prod_s ((m a)^h (1 - m a)^(1 - h)) / (a^h (1 - a)^(1 - h))`, by a direct product."""
    h = np.asarray(hits, dtype=float)
    out = np.zeros(h.size)
    for t in range(1, h.size + 1):
        e = 0.0
        for m in multipliers:
            p = m * alpha
            e += np.prod((p ** h[:t]) * ((1 - p) ** (1 - h[:t])) / ((alpha ** h[:t]) * ((1 - alpha) ** (1 - h[:t])))) / len(multipliers)
        out[t - 1] = e
    return np.log(out)


# --- the goldens: (engine name, the string the section's Golden line shows, the call that returns that value) ---------------------------
# A numeric golden states its decimals in its shown string and the value must agree to half a unit of the last digit; a text golden (S) is
# shown in backticks and equals the value's text. The calls are the inputs.

def G(name: str, shown: str, call: Callable[[], object]) -> tuple[str, str, Callable[[], object]]:
    return name, shown, call


def S(name: str, shown: str, call: Callable[[], object]) -> tuple[str, str, Callable[[], object]]:
    return name, shown, call


GOLDENS = [
    # core.policy
    S("policy.default_policy", "riskvalidation-default 2026.10.1", lambda: pol.default_policy().label),
    S("policy.default_policy", "48", lambda: len(pol.default_policy().thresholds)),
    S("policy.default_policy", "('p_value', 0.05, 0.01)", lambda: (pol.default_policy().thresholds["pd.binomial"].kind, pol.default_policy().thresholds["pd.binomial"].amber,
                                              pol.default_policy().thresholds["pd.binomial"].red)),
    S("policy.default_policy", "amber", lambda: pol.default_policy().classify("pd.binomial", p_value=0.03)[0].value),
    S("policy.default_policy", "True", lambda: pol.default_policy() is pol.default_policy()),
    # core.registry
    S("registry.spec", "('pd-calibration', 'Binomial test', 'p_value')", lambda: (reg.spec("pd.binomial").family, reg.spec("pd.binomial").name, reg.spec("pd.binomial").decision)),
    S("registry.spec", "pd_binomial", lambda: reg.spec("pd.binomial").func.__name__),
    S("registry.catalogue", "['sequential.battery', 'sequential.e_backtest_es', 'sequential.e_backtest_var', 'sequential.pd_grades', 'sequential.var_hit_clustering', 'sequential.var_hits']", lambda: [s.test_id for s in reg.catalogue("sequential")]),
    S("registry.catalogue", "True", lambda: [s.test_id for s in reg.catalogue()] == sorted(s.test_id for s in reg.catalogue())),
    S("registry.catalogue", "['metric', 'p_value']", lambda: sorted({s.decision for s in reg.catalogue()})),
    S("registry.TestSpec", "True", lambda: dataclasses.is_dataclass(reg.TestSpec) and reg.TestSpec.__dataclass_params__.frozen),
    S("registry.TestSpec", "['test_id', 'family', 'name', 'h0', 'reference', 'decision', 'func']", lambda: [f.name for f in dataclasses.fields(reg.TestSpec)]),
    # core.result
    S("result.TestResult", "['green', 'amber', 'red', 'not_evaluated', 'error']", lambda: [m.value for m in Light]),
    S("result.TestResult", "{'a': [1.0, None]}", lambda: mk_result(p_value=0.5, extras={"a": np.array([1.0, float("nan")])}).to_dict()["extras"]),
    S("result.TestResult", "None", lambda: mk_result(light=Light.NOT_EVALUATED, statistic=float("nan")).to_dict()["statistic"]),
    S("result.TestResult", "['alpha_amber', 'alpha_red', 'alternative', 'extras', 'h0', 'inputs_hash', 'light', 'metric', 'model_id', 'n', 'n_events', 'notes', 'p_value', 'policy_version', 'reference', 'segment', 'statistic', 'test_id']", lambda: sorted(mk_result(metric=1.0).to_dict())),
    S("result.TestResult", "AMBER", lambda: Light("amber").name),
    # generators._base
    S("_base.jsonable", "[1.0, None, None]", lambda: gn.jsonable(np.array([1.0, np.nan, np.inf]))),
    S("_base.jsonable", "{'a': 3, 'b': [1, 2.5], 'c': True}", lambda: gn.jsonable({"a": np.int64(3), "b": (1, np.float64(2.5)), "c": np.bool_(True)})),
    G("_base.GH_NODES", "1.000000", lambda: float(np.sum(gn._base.GH_WEIGHTS))),
    G("_base.GH_NODES", "1.000000", lambda: float(gn._base.GH_WEIGHTS @ gn._base.GH_NODES**2)),
    G("_base.GH_NODES", "3.000000", lambda: float(gn._base.GH_WEIGHTS @ gn._base.GH_NODES**4)),
    S("_base.GH_NODES", "(256,)", lambda: gn._base.GH_NODES.shape),
    # generators.counts
    G("counts.DefaultCounts", "0.41", lambda: pct(gn.DefaultCounts(1000, 0.01, rho=0.05).truth()["default_correlation"][0][0])),
    G("counts.DefaultCounts", "0.94", lambda: pct(gn.DefaultCounts(1000, 0.01, rho=0.10).truth()["default_correlation"][0][0])),
    G("counts.DefaultCounts", "1.60", lambda: pct(gn.DefaultCounts(1000, 0.01, rho=0.15).truth()["default_correlation"][0][0])),
    G("counts.DefaultCounts", "2.41", lambda: pct(gn.DefaultCounts(1000, 0.01, rho=0.20).truth()["default_correlation"][0][0])),
    G("counts.DefaultCounts", "50.475438", lambda: gn.DefaultCounts(1000, 0.01, rho=0.05).truth()["variance_defaults"][0][0]),
    G("counts.DefaultCounts", "9.900000", lambda: gn.DefaultCounts(1000, 0.01).truth()["variance_defaults"][0][0]),
    S("counts.DefaultCounts", "[[0, 1, 10]]", lambda: gn.DefaultCounts((300, 800, 1500), (0.002, 0.01, 0.05), rho=0.12).draw(np.random.default_rng(3))["d"].tolist()),
    S("counts.DefaultCounts", "[[1, 17, 89]]", lambda: gn.DefaultCounts((300, 800, 1500), (0.002, 0.01, 0.05), rho=0.12).draw(np.random.default_rng(4))["d"].tolist()),
    G("counts.DefaultCounts", "2.040919", lambda: gn.DefaultCounts((300, 800, 1500), (0.002, 0.01, 0.05), rho=0.12).draw(np.random.default_rng(3))["factor"][0]),
    S("counts.DefaultCounts", "(3, 1)", lambda: gn.DefaultCounts.over_years([1000] * 3, [0.01, 0.02, 0.03]).shape),
    S("counts.DefaultCounts", "True", lambda: gn.DefaultCounts(1000, 0.01, 0.02).truth()["calibration_null_holds"]),
    S("counts.DefaultCounts", "False", lambda: gn.DefaultCounts(1000, 0.02, 0.01).truth()["calibration_null_holds"]),
    G("counts.DefaultCounts", "0.250000", lambda: gn.DefaultCounts(((1000,), (1000,), (1000,)), 0.01, theta=0.5).truth()["factor_correlation"][0][2]),
    S("counts.feed_cell", "{'n': 500, 'd': 9, 'pd': 0.02}", lambda: gn.feed_cell(1, 1)(PANEL)),
    S("counts.feed_series", "{'n': [1000, 1000], 'd': [7, 8], 'pd': [0.01, 0.01], 'default_rates': [0.007, 0.008]}", lambda: {k: v.tolist() for k, v in gn.feed_series(0)(PANEL).items()}),
    S("counts.feed_grades", "{'n': [1000, 500], 'd': [8, 9], 'pd': [0.01, 0.02]}", lambda: {k: v.tolist() for k, v in gn.feed_grades(1)(PANEL).items()}),
    # generators.ratings
    G("ratings.decaying_matrix", "0.133333", lambda: gn.decaying_matrix(3, 0.8, 0.5)[0][1]),
    G("ratings.decaying_matrix", "0.066667", lambda: gn.decaying_matrix(3, 0.8, 0.5)[0][2]),
    G("ratings.decaying_matrix", "0.114286", lambda: gn.decaying_matrix(4)[0][1]),
    G("ratings.decaying_matrix", "1.000000", lambda: gn.decaying_matrix(4).sum(axis=1)[2]),
    G("ratings.break_monotonicity", "0.228571", lambda: gn.break_monotonicity(gn.decaying_matrix(4), 3, 1, 2.0)[3][1]),
    G("ratings.break_monotonicity", "0.628571", lambda: gn.break_monotonicity(gn.decaying_matrix(4), 3, 1, 2.0)[3][3]),
    S("ratings.break_monotonicity", "{'inside': 11, 'boundary': 0, 'outside': 1}", lambda: gn.ratings.monotone_cells(gn.break_monotonicity(gn.decaying_matrix(4), 3, 1, 2.0))),
    S("ratings.break_monotonicity", "{'inside': 11, 'boundary': 1, 'outside': 0}", lambda: gn.ratings.monotone_cells(gn.break_monotonicity(gn.decaying_matrix(4), 3, 1, 1.0))),
    G("ratings.concentrate", "0.750000", lambda: gn.concentrate([0.1, 0.2, 0.5, 0.2], 0.5)[2]),
    G("ratings.concentrate", "0.050000", lambda: gn.concentrate([0.1, 0.2, 0.5, 0.2], 0.5)[0]),
    G("ratings.GradeFrequencies", "0.600000", lambda: gn.GradeFrequencies(1000, [0.1, 0.2, 0.5, 0.2], [0.25] * 4).truth()["cv_current"]),
    G("ratings.GradeFrequencies", "0.221803", lambda: gn.GradeFrequencies(1000, [0.1, 0.2, 0.5, 0.2], [0.25] * 4).truth()["hi_current"]),
    S("ratings.GradeFrequencies", "False", lambda: gn.GradeFrequencies(1000, [0.1, 0.2, 0.5, 0.2], [0.25] * 4).truth()["null_holds"]),
    S("ratings.GradeFrequencies", "True", lambda: gn.GradeFrequencies(1000, [0.25] * 4).truth()["null_holds"]),
    S("ratings.GradeFrequencies", "[111, 190, 486, 213]", lambda: gn.GradeFrequencies(1000, [0.1, 0.2, 0.5, 0.2]).draw(np.random.default_rng(5))["freq_current"].tolist()),
    S("ratings.GradeFrequencies", "['actual_counts', 'expected_counts', 'freq_current', 'freq_initial']", lambda: sorted(gn.GradeFrequencies(1000, [0.25] * 4, development_obligors=500).draw(np.random.default_rng(5)))),
    S("ratings.Migrations", "[[900.0, 100.0], [100.0, 400.0]]", lambda: gn.Migrations((1000, 500), [[0.9, 0.1], [0.2, 0.8]]).truth()["expected_counts"]),
    S("ratings.Migrations", "[[889, 111], [96, 404]]", lambda: gn.Migrations((1000, 500), [[0.9, 0.1], [0.2, 0.8]]).draw(np.random.default_rng(5))["counts"].tolist()),
    S("ratings.Migrations", "False", lambda: gn.Migrations((100, 100, 100, 100), gn.break_monotonicity(gn.decaying_matrix(4), 3, 1, 2.0)).truth()["null_holds"]),
    # generators.scores
    G("scores.BinormalScores", "0.760250", lambda: gn.BinormalScores(50, 450, separation=1.0).truth()["auc_current"]),
    G("scores.BinormalScores", "0.001241", lambda: gn.BinormalScores(50, 450, separation=1.0).truth()["auc_variance_current"]),
    G("scores.BinormalScores", "0.500000", lambda: gn.BinormalScores(50, 450, separation=0.0).truth()["auc_current"]),
    G("scores.BinormalScores", "0.841345", lambda: gn.BinormalScores(50, 450, leak=1.0).truth()["auc_development"]),
    S("scores.BinormalScores", "50", lambda: int(gn.BinormalScores(50, 450).draw(np.random.default_rng(7))["defaults"].sum())),
    G("scores.BinormalScores", "1.001230", lambda: gn.BinormalScores(50, 450).draw(np.random.default_rng(7))["risk"][0]),
    G("scores.BinormalScores", "0.760250", lambda: gn.BinormalScores(50, 450).draw(np.random.default_rng(7))["auc_initial"]),
    G("scores.LogisticPortfolio", "0.052232", lambda: gn.LogisticPortfolio(n=2000).truth()["mean_pd_true"]),
    G("scores.LogisticPortfolio", "0.792279", lambda: gn.LogisticPortfolio(n=2000).truth()["auc_model"]),
    G("scores.LogisticPortfolio", "1.205819", lambda: gn.LogisticPortfolio(n=2000).truth()["linear_predictor_sd"]),
    G("scores.LogisticPortfolio", "0.033582", lambda: gn.LogisticPortfolio(n=2000, calibration_intercept=-0.5).truth()["mean_pd_model"]),
    S("scores.LogisticPortfolio", "91", lambda: int(gn.LogisticPortfolio(n=2000).draw(np.random.default_rng(7))["defaults"].sum())),
    G("scores.LogisticPortfolio", "0.031897", lambda: gn.LogisticPortfolio(n=2000).draw(np.random.default_rng(7))["pd"][0]),
    # generators.framingham
    G("framingham.NestedLda", "0.808390", lambda: gn.NestedLda().truth()["auc_full"]),
    G("framingham.NestedLda", "0.813191", lambda: gn.NestedLda(added_effect=0.25).truth()["auc_full"]),
    G("framingham.NestedLda", "0.808390", lambda: gn.NestedLda(added_effect=0.25).truth()["auc_reduced"]),
    S("framingham.NestedLda", "True", lambda: gn.NestedLda().truth()["null_holds"]),
    S("framingham.NestedLda", "((330,), 30)", lambda: (gn.NestedLda(n_cases=30, n_noncases=300).draw(np.random.default_rng(2))["risk_1"].shape,
                                             int(gn.NestedLda(n_cases=30, n_noncases=300).draw(np.random.default_rng(2))["defaults"].sum()))),
    # generators.drift
    G("drift.TwoSample", "0.237749", lambda: gn.TwoSample(100, 100, shift=0.5).truth()["population_psi"]),
    G("drift.TwoSample", "4.000000", lambda: gn.TwoSample(100, 100, shift=0.5).truth()["wasserstein_1"]),
    G("drift.TwoSample", "0.000000", lambda: gn.TwoSample(100, 100).truth()["population_psi"]),
    S("drift.TwoSample", "[8, 8, 15, 9, 11, 12, 9, 8, 12, 8]", lambda: gn.TwoSample(100, 100, shift=0.5).draw(np.random.default_rng(2))["expected_counts"].tolist()),
    S("drift.TwoSample", "[10, 10, 10, 10, 10, 10, 10, 10, 10, 10]", lambda: gn.TwoSample(100, 100, shift=0.5, binning="sample").draw(np.random.default_rng(2))["expected_counts"].tolist()),
    # generators.hits
    G("hits.VarHits", "0.065000", lambda: gn.VarHits(250, 0.05, rate_factor=1.3).truth()["hit_rate"]),
    G("hits.VarHits", "0.200000", lambda: gn.VarHits(250, 0.05, cluster=0.2).truth()["p_hit_after_hit"]),
    S("hits.VarHits", "True", lambda: gn.VarHits(250, 0.05).truth()["null_holds"]),
    S("hits.VarHits", "False", lambda: gn.VarHits(250, 0.05, cluster=0.2).truth()["null_holds"]),
    S("hits.VarHits", "16", lambda: int(gn.VarHits(250, 0.05).draw(np.random.default_rng(11))["hits"].sum())),
    G("hits.VarHits", "-0.025907", lambda: gn.VarHits(250, 0.05).draw(np.random.default_rng(11))["var"][0]),
    S("hits.VarHits", "['alpha', 'exceedances', 'hits']", lambda: sorted(gn.VarHits(250, 0.05, with_var=False).draw(np.random.default_rng(11)))),
    # generators.paths
    G("paths.RatingPaths", "0.824679", lambda: RatingPaths(Q3, (100, 50), horizon=2.0).truth()["one_year_matrix"][0][0]),
    G("paths.RatingPaths", "0.058160", lambda: RatingPaths(Q3, (100, 50), horizon=2.0).truth()["pd_by_grade"]["1"][0]),
    G("paths.RatingPaths", "0.310753", lambda: RatingPaths(Q3, (100, 50), horizon=2.0).truth()["pd_by_grade"]["2"][1]),
    S("paths.RatingPaths", "[[81.0, 10.0, 9.0], [1.0, 43.0, 6.0], [0.0, 0.0, 0.0]]", lambda: RatingPaths(Q3, (100, 50), horizon=2.0, snapshots=(0.0, 1.0, 2.0)).draw(np.random.default_rng(3))["steps"][0]["counts"].tolist()),
    S("paths.RatingPaths", "(True, False)", lambda: (RatingPaths(Q3, (100, 50)).truth()["markov"], RatingPaths(Q3, (100, 50), regimes=((1.0, Q3 * 2.0),)).truth()["time_homogeneous"])),
    # generators.size_studies
    S("size_studies.simulate_study", "3", lambda: ss.simulate_study(ss.study("market.kupiec_pof"), "null", n_rep=60, seed=7).rates["red"].rejections),
    S("size_studies.simulate_study", "41", lambda: ss.simulate_study(ss.study("market.kupiec_pof"), "alternative", n_rep=60).rates["red"].rejections),
    S("size_studies.simulate_study", "5311", lambda: ss.simulate_study(ss.study("market.kupiec_pof"), "alternative", n_rep=60).seed),
    S("size_studies.simulate_study", "40", lambda: ss.simulate_study(ss.study("fair.two_proportion_z"), "null", n_rep=40).n_rep),
    S("size_studies.simulate_study", "['p<0.05', 'p<0.01']", lambda: list(ss.simulate_study(ss.study("fair.two_proportion_z"), "null", n_rep=40).rates)),
    S("size_studies.Study", "(700, 2000, 'red')", lambda: (ss.study("market.kupiec_pof").n_rep, ss.study("market.kupiec_pof").power_n_rep, ss.study("market.kupiec_pof").rule)),
    S("size_studies.Study", "('p', 'p_le', 'red', 'alarm')", lambda: ss.RULES),
    # harness.rates
    G("rates.wilson_interval", "0.277533", lambda: hn.wilson_interval(0, 10)[1]),
    G("rates.wilson_interval", "0.038130", lambda: hn.wilson_interval(50, 1000)[0]),
    G("rates.wilson_interval", "0.065314", lambda: hn.wilson_interval(50, 1000)[1]),
    G("rates.wilson_interval", "0.722467", lambda: hn.wilson_interval(10, 10)[0]),
    G("rates.wilson_interval", "0.033991", lambda: hn.wilson_interval(5, 50, 2.5758293035489)[0]),
    S("rates.wilson_interval", "(0.0, 1.0)", lambda: (hn.wilson_interval(0, 10)[0], hn.wilson_interval(10, 10)[1])),
    G("rates.Rate", "0.006892", lambda: hn.Rate(50, 1000).se),
    G("rates.Rate", "0.065314", lambda: hn.Rate(50, 1000).interval[1]),
    S("rates.Rate", "['n', 'rate', 'rejections', 'se', 'undefined', 'wilson_high', 'wilson_low']", lambda: sorted(hn.Rate(50, 1000).to_dict())),
    S("rates.Rate", "(0.07, 3)", lambda: (hn.Rate(7, 100, 3).rate, hn.Rate(7, 100, 3).undefined)),
    G("rates.size_bound", "0.060649", lambda: hn.size_bound(0.05, 4000)),
    G("rates.size_bound", "0.014862", lambda: hn.size_bound(0.01, 4000)),
    G("rates.size_bound", "0.050000", lambda: hn.size_bound(0.05, 4000, 0.0)),
    S("rates.within_size", "True", lambda: hn.within_size(hn.Rate(200, 4000), 0.05)),
    S("rates.within_size", "False", lambda: hn.within_size(hn.Rate(300, 4000), 0.05)),
    S("rates.agrees", "True", lambda: hn.agrees(hn.Rate(50, 1000), 0.05)),
    S("rates.agrees", "False", lambda: hn.agrees(hn.Rate(80, 1000), 0.05)),
    S("rates.agrees", "(True, False)", lambda: (hn.agrees(hn.Rate(0, 100), 0.0), hn.agrees(hn.Rate(1, 100), 0.0))),
    S("rates.agrees_with_published", "(True, 0.0)", lambda: hn.agrees_with_published(hn.Rate(500, 10000), 0.05, 10000)),
    G("rates.agrees_with_published", "1.893753", lambda: hn.agrees_with_published(hn.Rate(560, 10000), 0.05, 10000)[1]),
    G("rates.agrees_with_published", "3.101614", lambda: hn.agrees_with_published(hn.Rate(600, 10000), 0.05, 10000)[1]),
    S("rates.agrees_with_published", "True", lambda: hn.agrees_with_published(hn.Rate(600, 10000), 0.05, 10000)[0]),
    # harness.exact
    G("exact.rejection_probability", "0.006905", lambda: hn.rejection_probability("pd.binomial", 1000, 0.01, 0.01)["probability"]),
    G("exact.rejection_probability", "0.111", lambda: hn.rejection_probability("pd.binomial", 1000, 0.01, 0.01, rho_true=0.05)["probability"]),
    G("exact.rejection_probability", "0.144", lambda: hn.rejection_probability("pd.binomial", 1000, 0.01, 0.01, rho_true=0.10)["probability"]),
    G("exact.rejection_probability", "0.154", lambda: hn.rejection_probability("pd.binomial", 1000, 0.01, 0.01, rho_true=0.15)["probability"]),
    G("exact.rejection_probability", "0.155", lambda: hn.rejection_probability("pd.binomial", 1000, 0.01, 0.01, rho_true=0.20)["probability"]),
    S("exact.rejection_probability", "19", lambda: hn.rejection_probability("pd.binomial", 1000, 0.01, 0.01)["critical_count"]),
    S("exact.rejection_probability", "16", lambda: hn.rejection_probability("pd.jeffreys", 1000, 0.01, 0.05)["critical_count"]),
    G("exact.rejection_probability", "0.047871", lambda: hn.rejection_probability("pd.jeffreys", 1000, 0.01, 0.05)["probability"]),
    G("exact.rejection_probability", "0.144827", lambda: hn.rejection_probability("pd.binomial_vasicek", 1000, 0.01, 0.05, pd_true=0.015, rho_true=0.05, rho=0.05)["probability"]),
    G("exact.traffic_lights_rejection_probability", "0.037882", lambda: hn.traffic_lights_rejection_probability([1000] * 5, [0.03] * 5, 0.05)["probability"]),
    G("exact.traffic_lights_rejection_probability", "0.620079", lambda: hn.traffic_lights_rejection_probability(
        [1000] * 5, [0.01, 0.02, 0.03, 0.04, 0.06], 0.05, pd_true=[0.015, 0.025, 0.035, 0.045, 0.065], ties="upper")["probability"]),
    S("exact.traffic_lights_rejection_probability", "(5, 4)", lambda: np.asarray(hn.traffic_lights_rejection_probability([1000] * 5, [0.03] * 5, 0.05)["colour_probabilities"]).shape),
    G("exact.wp14_true_confidence", "0.884026", lambda: hn.wp14_true_confidence(0.01, 1000, 0.05, 0.99)),
    G("exact.wp14_true_confidence", "0.835659", lambda: hn.wp14_true_confidence(0.01, 1000, 0.20, 0.99)),
    G("exact.wp14_true_confidence", "0.986413", lambda: hn.wp14_true_confidence(0.005, 100, 0.12, 0.999)),
    # harness.performance
    S("performance.estimator_performance", "(0.0, 0.0)", lambda: (hn.estimator_performance([0.3, 0.3, 0.3], 0.3)["mse"], hn.estimator_performance([0.3, 0.3, 0.3], 0.3)["rmse_mcse"])),
    G("performance.estimator_performance", "0.129099", lambda: hn.estimator_performance([0.1, 0.2, 0.3, 0.4], 0.25)["empirical_se"]),
    G("performance.estimator_performance", "0.111803", lambda: hn.estimator_performance([0.1, 0.2, 0.3, 0.4], 0.25)["rmse"]),
    G("performance.estimator_performance", "0.025820", lambda: hn.estimator_performance([0.1, 0.2, 0.3, 0.4], 0.25)["rmse_mcse"]),
    G("performance.estimator_performance", "-22.540333", lambda: hn.estimator_performance(
        [0.1, 0.2, 0.3, 0.4], 0.25, model_se=[0.1] * 4, lower=[0, 0.1, 0.2, 0.3], upper=[0.2, 0.3, 0.4, 0.5])["model_se_relative_error_pct"]),
    G("performance.estimator_performance", "0.500000", lambda: hn.estimator_performance(
        [0.1, 0.2, 0.3, 0.4], 0.25, model_se=[0.1] * 4, lower=[0, 0.1, 0.2, 0.3], upper=[0.2, 0.3, 0.4, 0.5])["coverage"]),
    # harness.run
    S("run.metric_above", "('metric>0.1', 'psi')", lambda: (hn.metric_above(0.1).label, hn.metric_above(0.3, "psi").label)),
    S("run.metric_above", "(True, False, None)", lambda: (hn.metric_above(0.1).decide(mk_result(metric=0.2)), hn.metric_above(0.3).decide(mk_result(metric=0.2)),
                                         hn.metric_above(0.3).decide(mk_result(p_value=0.3)))),
    S("run.Rule", "('p<0.05', True, True)", lambda: (hn.p_below(0.05).label, hn.p_below(0.05).decide(mk_result(p_value=0.04)), hn.light_not_green().decide(mk_result(light=Light.AMBER, p_value=0.04)))),
    S("run.simulate", "(2, 0)", lambda: (hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=50, seed=99, feed=gn.feed_cell()).rate(0.05).rejections,
                                     hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=50, seed=99, feed=gn.feed_cell()).rate(0.01).rejections)),
    G("run.simulate", "0.416959", lambda: hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=50, seed=99, feed=gn.feed_cell()).p_values[17]),
    S("run.simulate", "[7, 7, 14, 8, 14]", lambda: hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=50, seed=99, feed=gn.feed_cell()).p_histogram(5)),
    S("run.simulate", "False", lambda: hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=50, seed=99, feed=gn.feed_cell()).seed_injected),
    S("run.simulate", "True", lambda: hn.simulate("pd.default_profile", gn.DefaultCounts((300, 800, 1500), (0.002, 0.01, 0.05)), n_rep=6, seed=1,
                                                feed=gn.feed_grades(), test_kwargs={"n_sim": 1000}).seed_injected),
    S("run.simulate", "['p<0.05', 'p<0.01', 'metric>0.1']", lambda: list(hn.simulate("stability.psi", gn.TwoSample(100, 100), n_rep=200, seed=3, rules=(hn.metric_above(0.10),)).rates)),
    S("run.simulate", "174", lambda: hn.simulate("stability.psi", gn.TwoSample(100, 100), n_rep=200, seed=3, rules=(hn.metric_above(0.10),)).rates["metric>0.1"].rejections),
    S("run.Simulation", "['test_id', 'generator', 'truth', 'n_rep', 'seed', 'test_kwargs', 'rates', 'p_values', 'metrics', 'statistics', 'seed_injected', 'extras']", lambda: [f.name for f in dataclasses.fields(hn.Simulation)]),
    S("run.Simulation", "['extras', 'generator', 'n_rep', 'p_histogram', 'rates', 'seed', 'seed_injected', 'test_id', 'test_kwargs', 'truth', 'undefined']", lambda: sorted(hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=20, seed=1, feed=gn.feed_cell()).to_dict())),
    # validation.sequential.monitor
    S("monitor.detection_time", "3", lambda: sq.detection_time(np.log([2, 10, 30, 5]), 0.05)),
    S("monitor.detection_time", "None", lambda: sq.detection_time(np.log([2, 10, 30, 5]), 0.0025)),
    S("monitor.detection_time", "1", lambda: sq.detection_time(np.log([25, 2]), 0.05)),
    G("monitor.EProcessResult", "0.001236", lambda: sq.var_hit_eprocess(HITS60, 0.05, direction="upper").anytime_p_value),
    G("monitor.EProcessResult", "1.599538", lambda: sq.var_hit_eprocess(HITS30, 0.05).max_log_e),
    G("monitor.EProcessResult", "20.000000", lambda: sq.var_hit_eprocess(HITS60, 0.05, direction="upper").threshold),
    S("monitor.EProcessResult", "14", lambda: sq.var_hit_eprocess(HITS60, 0.05, direction="upper").rejection_time),
    S("monitor.EProcessResult", "(False, 30)", lambda: (sq.var_hit_eprocess(HITS30, 0.05).rejected, sq.var_hit_eprocess(HITS30, 0.05).n)),
    S("monitor.EProcessResult", "red", lambda: sq.var_hit_eprocess(HITS60, 0.05, direction="upper").to_test_result().light.value),
    S("monitor.EProcessResult", "not_evaluated", lambda: sq.var_hit_eprocess([], 0.05).to_test_result().light.value),
    G("monitor.EProcessResult", "808.742505", lambda: sq.var_hit_eprocess(HITS60, 0.05, direction="upper").to_test_result().statistic),
    S("monitor.EProcessResult", "(None, None)", lambda: (sq.var_hit_eprocess([], 0.05).anytime_p_value, sq.var_hit_eprocess([], 0.05).rejection_time)),
    G("monitor.GradeEProcessResult", "8.249203", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], grades=["A", "B"], direction="upper").grade_log_e[-1, 0]),
    S("monitor.GradeEProcessResult", "{'A': 4, 'B': None}", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], grades=["A", "B"], direction="upper").grade_rejection_times()),
    S("monitor.GradeEProcessResult", "(6, 2)", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], grades=["A", "B"], direction="upper").grade_log_e.shape),
    # validation.sequential.var_hits
    G("var_hits.var_hit_eprocess", "-0.319448", lambda: sq.var_hit_eprocess(HITS30, 0.05).log_e[-1]),
    G("var_hits.var_hit_eprocess", "0.328430", lambda: sq.var_hit_eprocess(HITS60, 0.05, direction="upper").log_e[-1]),
    S("var_hits.var_hit_eprocess", "[1.5, 2.0, 3.0, 4.0, 6.0, 10.0]", lambda: sq.var_hit_eprocess(HITS60, 0.05, direction="upper").extras["multipliers"]),
    S("var_hits.var_hit_eprocess", "[0.1, 0.2]", lambda: sq.var_hit_eprocess(HITS30, 0.05, multipliers=[2.0, 4.0]).extras["hit_rates"]),
    S("var_hits.var_hit_eprocess", "14", lambda: sq.var_hit_eprocess(HITS60, 0.05, direction="upper").rejection_time),
    G("var_hits.var_hit_clustering_eprocess", "10.516134", lambda: sq.var_hit_clustering_eprocess(HITS60, 0.05).log_e[-1]),
    G("var_hits.var_hit_clustering_eprocess", "0.000012", lambda: sq.var_hit_clustering_eprocess(HITS60, 0.05).anytime_p_value),
    S("var_hits.var_hit_clustering_eprocess", "13", lambda: sq.var_hit_clustering_eprocess(HITS60, 0.05).rejection_time),
    S("var_hits.var_hit_clustering_eprocess", "[3.0, 6.0, 12.0]", lambda: sq.var_hit_clustering_eprocess(HITS60, 0.05).extras["multipliers"]),
    S("var_hits.var_hit_clustering_eprocess", "True", lambda: sq.var_hit_clustering_eprocess(np.tile([1.0, 0.0], 30), 0.05).max_log_e <= 0.0),
    # validation.sequential.e_backtest
    G("e_backtest.e_backtest_var", "1.094761", lambda: sq.e_backtest_var(LOSS60, VAR60, 0.05).log_e[-1]),
    G("e_backtest.e_backtest_var", "1.094761", lambda: sq.e_backtest_var(LOSS60, VAR60, 0.05, method="GREE").log_e[-1]),
    G("e_backtest.e_backtest_var", "0.061984", lambda: sq.e_backtest_var(LOSS60, VAR60, 0.05).anytime_p_value),
    S("e_backtest.e_backtest_var", "(None, 6)", lambda: (sq.e_backtest_var(LOSS60, VAR60, 0.05).rejection_time, sq.e_backtest_var(LOSS60, VAR60, 0.05).extras["n_hits"])),
    S("e_backtest.e_backtest_var", "None", lambda: sq.e_backtest_var(np.ones(30), np.full(30, 2.0), 0.05).rejection_time),
    S("e_backtest.e_backtest_var", "6", lambda: sq.e_backtest_var(np.full(30, 3.0), np.full(30, 2.0), 0.05).rejection_time),
    G("e_backtest.e_backtest_es", "0.298680", lambda: sq.e_backtest_es(LOSS60, VAR60, ES60, 0.05).log_e[-1]),
    G("e_backtest.e_backtest_es", "13.333333", lambda: sq.e_backtest_es(LOSS60, VAR60, ES60, 0.05).e_statistic.max()),
    S("e_backtest.e_backtest_es", "None", lambda: sq.e_backtest_es(LOSS60, VAR60, ES60, 0.05).rejection_time),
    S("e_backtest.e_backtest_es", "sequential.e_backtest_es", lambda: sq.e_backtest_es(LOSS60, VAR60, ES60, 0.05).to_test_result().test_id),
    G("e_backtest.EBacktestResult", "20.000000", lambda: sq.e_backtest_var(LOSS60, VAR60, 0.05).e_statistic.max()),
    G("e_backtest.EBacktestResult", "0.000000", lambda: sq.e_backtest_var(LOSS60, VAR60, 0.05).betting[0]),
    S("e_backtest.EBacktestResult", "['GREE', 'GREL']", lambda: sorted(sq.e_backtest_var(LOSS60, VAR60, 0.05).component_log_e)),
    S("e_backtest.EBacktestResult", "[]", lambda: sorted(sq.e_backtest_var(LOSS60, VAR60, 0.05, method="GREE").component_log_e)),
    S("e_backtest.EBacktestResult", "['alpha', 'gamma', 'measure', 'method', 'n_hits', 'solver', 'window']", lambda: sorted(sq.e_backtest_var(LOSS60, VAR60, 0.05).extras)),
    # validation.sequential.battery
    G("battery.eprocess_battery", "9.823024", lambda: sq.eprocess_battery({"rate": sq.var_hit_eprocess(HITS60, 0.05, direction="upper"),
                                                                       "cluster": sq.var_hit_clustering_eprocess(HITS60, 0.05)}).log_e[-1]),
    G("battery.eprocess_battery", "10.844563", lambda: sq.eprocess_battery({"rate": sq.var_hit_eprocess(HITS60, 0.05, direction="upper"),
                                                                       "cluster": sq.var_hit_clustering_eprocess(HITS60, 0.05)}, combine="product").log_e[-1]),
    S("battery.eprocess_battery", "13", lambda: sq.eprocess_battery({"rate": sq.var_hit_eprocess(HITS60, 0.05, direction="upper"),
                                                                       "cluster": sq.var_hit_clustering_eprocess(HITS60, 0.05)}).rejection_time),
    S("battery.eprocess_battery", "['cluster', 'rate']", lambda: sorted(sq.eprocess_battery({"rate": sq.var_hit_eprocess(HITS60, 0.05, direction="upper"),
                                                                       "cluster": sq.var_hit_clustering_eprocess(HITS60, 0.05)}).extras["components"])),
    # validation.sequential.pd_grades
    G("pd_grades.pd_grade_eprocess", "3.580116", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], direction="upper").log_e[-1]),
    G("pd_grades.pd_grade_eprocess", "7.556058", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], direction="upper", combine="average").log_e[-1]),
    S("pd_grades.pd_grade_eprocess", "6", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], direction="upper").rejection_time),
    S("pd_grades.pd_grade_eprocess", "4", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], direction="upper", combine="average").rejection_time),
    G("pd_grades.pd_grade_eprocess", "0.089885", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], direction="upper").extras["weights"][0][0]),
    S("pd_grades.pd_grade_eprocess", "(16, ('A', 'B'))", lambda: (len(sq.pd_grade_eprocess(D6, N6, [0.01, 0.02]).extras["multipliers"][0]),
                                                    sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], grades=["A", "B"]).grades)),
]


def decimals(shown: str) -> int | None:
    m = re.fullmatch(r"-?\d+(?:\.(\d+))?", shown)
    return None if m is None else len(m.group(1) or "")


def numeric_of(shown: str) -> float | None:
    m = re.search(r"-?\d+(?:\.\d+)?", shown)
    return None if m is None else float(m.group())


def text_of(value: object) -> str:
    return str(value)


# --- the refusals: (engine name, the call, the exception, the text of the message the Invariants line states) --------------------------

def R(name: str, call: Callable[[], object], exc: type[BaseException], text: str) -> tuple[str, Callable[[], object], type[BaseException], str]:
    return name, call, exc, text


DC = gn.DefaultCounts
GD = {"n": 100, "d": 5}
REFUSALS = [
    R("registry.spec", lambda: reg.spec("nope"), KeyError, "no registered test 'nope'"),
    R("registry.TestSpec", lambda: reg.TestSpec("a", "b", "c", "d", "e", "x", lambda: None), ValueError, "decision must be one of ('p_value', 'metric'), got 'x'"),
    R("result.TestResult", lambda: mk_result(test_id=" ", metric=1.0), ValueError, "TestResult.test_id must be a non-empty string"),
    R("result.TestResult", lambda: mk_result(p_value=1.5), ValueError, "TestResult.p_value must lie in [0, 1], got 1.5"),
    R("result.TestResult", lambda: mk_result(), ValueError, "a non-error TestResult needs a statistic, a p-value or a metric"),
    R("result.TestResult", lambda: mk_result(light="green", metric=1.0), TypeError, "TestResult.light must be a Light"),
    R("result.TestResult", lambda: Light("x"), ValueError, "'x' is not a valid Light"),
    R("counts.DefaultCounts", lambda: DC(0, 0.01), ValueError, "obligors must be positive integers"),
    R("counts.DefaultCounts", lambda: DC(10, 1.0), ValueError, "pd_true must lie in (0, 1)"),
    R("counts.DefaultCounts", lambda: DC(10, 0.01, rho=1.0), ValueError, "asset correlation must lie in [0, 1)"),
    R("counts.DefaultCounts", lambda: DC(10, 0.01, theta=1.0), ValueError, "factor correlation theta must lie in (-1, 1)"),
    R("counts.DefaultCounts", lambda: DC([[1, 2], [3, 4]], 0.01, rho=[0.1, 0.2, 0.3]), ValueError, "rho needs one value, or one per year"),
    R("counts.DefaultCounts", lambda: DC(np.ones((2, 2, 2)), 0.01), ValueError, "obligors and PDs must broadcast to (years, grades)"),
    R("ratings.decaying_matrix", lambda: gn.decaying_matrix(1), ValueError, "k >= 2, stay in (0, 1) and decay in (0, 1] are required"),
    R("ratings.break_monotonicity", lambda: gn.break_monotonicity(gn.decaying_matrix(4), 0, 1, 2.0), ValueError, "the planted cell must be at least two notches from the diagonal"),
    R("ratings.break_monotonicity", lambda: gn.break_monotonicity(gn.decaying_matrix(4), 3, 1, 50.0), ValueError, "the ratio leaves a negative probability"),
    R("ratings.concentrate", lambda: gn.concentrate([0.5, 0.5], 1.5), ValueError, "share must lie in [0, 1]"),
    R("ratings.GradeFrequencies", lambda: gn.GradeFrequencies(100, [0.5, 0.6]), ValueError, "probabilities must be a probability vector over at least two grades"),
    R("ratings.GradeFrequencies", lambda: gn.GradeFrequencies(100, [0.5, 0.5], [1.0]), ValueError, "initial must be a probability vector over at least two grades"),
    R("ratings.GradeFrequencies", lambda: gn.GradeFrequencies(0, [0.5, 0.5]), ValueError, "at least one obligor is required"),
    R("ratings.Migrations", lambda: gn.Migrations((10,), [[0.5, 0.5], [0.5, 0.5]]), ValueError, "matrix must be square with one obligor count per starting grade"),
    R("ratings.Migrations", lambda: gn.Migrations((10, 10), [[0.5, 0.6], [0.5, 0.5]]), ValueError, "every row of the matrix must be a probability vector"),
    R("scores.BinormalScores", lambda: gn.BinormalScores(1, 10), ValueError, "at least two defaulters and two survivors are required"),
    R("scores.BinormalScores", lambda: gn.BinormalScores(10, 10, development_size=0.0), ValueError, "development_size must be positive"),
    R("scores.BinormalScores", lambda: gn.BinormalScores(10, 10, challenger_correlation=1.0), ValueError, "challenger_correlation must lie in (-1, 1)"),
    R("scores.LogisticPortfolio", lambda: gn.LogisticPortfolio(coefficients=()), ValueError, "at least one coefficient is required"),
    R("scores.LogisticPortfolio", lambda: gn.LogisticPortfolio(n=1), ValueError, "at least two obligors are required"),
    R("scores.LogisticPortfolio", lambda: gn.LogisticPortfolio(rho=1.0), ValueError, "rho must lie in [0, 1)"),
    R("scores.LogisticPortfolio", lambda: gn.LogisticPortfolio(correlation=-0.9, coefficients=(1.0, 1.0, 1.0)),
      ValueError, "the equicorrelation must keep the covariance positive definite"),
    R("framingham.NestedLda", lambda: gn.NestedLda(correlation=[[1.0, 0.0], [0.0, 1.0]]), ValueError, "correlation must be a positive definite matrix matching the effects"),
    R("framingham.NestedLda", lambda: gn.NestedLda(n_cases=2), ValueError, "at least three cases and three non-cases are required"),
    R("drift.TwoSample", lambda: gn.TwoSample(1, 100), ValueError, "both samples need at least two observations"),
    R("drift.TwoSample", lambda: gn.TwoSample(10, 10, scale=0.0), ValueError, "scale and sd must be positive"),
    R("drift.TwoSample", lambda: gn.TwoSample(10, 10, bins=1), ValueError, "at least two bins are required"),
    R("drift.TwoSample", lambda: gn.TwoSample(10, 10, binning="x"), ValueError, "binning is 'population' or 'sample'"),
    R("hits.VarHits", lambda: gn.VarHits(10, 0.05), ValueError, "t must be an integer of at least 20"),
    R("hits.VarHits", lambda: gn.VarHits(250, 1.5), ValueError, "alpha must lie strictly between 0 and 1, got 1.5"),
    R("hits.VarHits", lambda: gn.VarHits(250, 0.05, rate_factor=30.0), ValueError, "rate_factor must be positive and keep the hit rate below 1"),
    R("hits.VarHits", lambda: gn.VarHits(250, 0.05, cluster=0.01), ValueError, "cluster is the probability of a hit after a hit: it must lie in [alpha, 1)"),
    R("paths.RatingPaths", lambda: RatingPaths(np.ones((2, 3)), (1,)), ValueError, "a generator must be square, got shape (2, 3)"),
    R("paths.RatingPaths", lambda: RatingPaths(np.array([[-1.0, 2.0], [0.0, 0.0]]), (1,)), ValueError, "a generator has non-negative off-diagonal entries and rows summing to 0"),
    R("paths.RatingPaths", lambda: RatingPaths(np.array([[-1.0, 1.0], [1.0, -1.0]]), (1,)), ValueError, "the last state (default) must be absorbing"),
    R("paths.RatingPaths", lambda: RatingPaths(Q3, (1, 1, 1)), ValueError, "obligors must give 2 non-negative counts, one per non-default state"),
    R("paths.RatingPaths", lambda: RatingPaths(Q3, (1, 1), horizon=0.0), ValueError, "horizon must be positive"),
    R("paths.RatingPaths", lambda: RatingPaths(Q3, (1, 1), snapshots=(1.0, 0.5)), ValueError, "snapshots must increase within [0, horizon]"),
    R("paths.RatingPaths", lambda: RatingPaths(Q3, (1, 1), momentum=((1.0, 1.0), (1.0, 1.0))), ValueError, "momentum needs investment_grades, the number of investment grades"),
    R("size_studies.simulate_study", lambda: ss.simulate_study(ss.study("market.kupiec_pof"), "x"), ValueError, "which is 'null' or 'alternative'"),
    R("size_studies.Study", lambda: ss.Study(test_id="x", label="l", null=gn.VarHits(30, 0.05), alternative=gn.VarHits(30, 0.05), alternative_text="a", seed=1,
                                             power_seed=2, rule="x"), ValueError, "rule is one of ('p', 'p_le', 'red', 'alarm'), got 'x'"),
    R("rates.wilson_interval", lambda: hn.wilson_interval(1, 0), ValueError, "n must be positive"),
    R("rates.wilson_interval", lambda: hn.wilson_interval(5, 3), ValueError, "k must lie in [0, n]"),
    R("rates.Rate", lambda: hn.Rate(5, 3), ValueError, "invalid counts"),
    R("exact.rejection_probability", lambda: hn.rejection_probability("nope", 100, 0.01, 0.05), KeyError, "no registered test 'nope'"),
    R("exact.wp14_true_confidence", lambda: hn.wp14_true_confidence(0.999, 10, 0.1, 0.999), ValueError, "the critical default rate leaves (0, 1)"),
    R("performance.estimator_performance", lambda: hn.estimator_performance([1.0], 1.0), ValueError, "at least two estimates are required"),
    R("run.simulate", lambda: hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=0, seed=1, feed=gn.feed_cell()), ValueError, "n_rep must be positive"),
    R("run.simulate", lambda: hn.simulate("nope", gn.DefaultCounts(1000, 0.01), n_rep=2, seed=1), KeyError, "no registered test 'nope'"),
    R("monitor.detection_time", lambda: sq.detection_time([1.0], 1.5), ValueError, "alpha_level must lie strictly between 0 and 1, got 1.5"),
    R("monitor.detection_time", lambda: sq.detection_time([[1.0]]), ValueError, "log_e must be one-dimensional"),
    R("monitor.EProcessResult", lambda: sq.monitor.EProcessResult("m", np.zeros((2, 2)), 0.05, "h", "r"), ValueError, "log_e must be one-dimensional"),
    R("monitor.EProcessResult", lambda: sq.monitor.EProcessResult("m", np.zeros(2), 0.0, "h", "r"), ValueError, "alpha_level must lie strictly between 0 and 1, got 0.0"),
    R("var_hits.var_hit_eprocess", lambda: sq.var_hit_eprocess([0, 1, 2], 0.05), ValueError, "hits must hold flags (0, 1, False or True)"),
    R("var_hits.var_hit_eprocess", lambda: sq.var_hit_eprocess([0, float("nan")], 0.05), ValueError, "hits holds a NaN or an infinite value: a missing observation is not a non-hit"),
    R("var_hits.var_hit_eprocess", lambda: sq.var_hit_eprocess([[0, 1]], 0.05), ValueError, "hits must be one-dimensional, got shape (1, 2)"),
    R("var_hits.var_hit_eprocess", lambda: sq.var_hit_eprocess([0, 1], 1.0), ValueError, "alpha must lie strictly between 0 and 1, got 1.0"),
    R("var_hits.var_hit_eprocess", lambda: sq.var_hit_eprocess([0, 1], 0.05, alpha_level=0), ValueError, "alpha_level must lie strictly between 0 and 1, got 0"),
    R("var_hits.var_hit_eprocess", lambda: sq.var_hit_eprocess([0, 1], 0.05, direction="x"), ValueError, "direction must be 'upper', 'lower' or 'two-sided', got 'x'"),
    R("var_hits.var_hit_eprocess", lambda: sq.var_hit_eprocess([0, 1], 0.05, multipliers=[1.0]), ValueError, "multipliers must be a non-empty list of positive numbers different from 1"),
    R("var_hits.var_hit_eprocess", lambda: sq.var_hit_eprocess([0, 1], 0.05, multipliers=[30.0]), ValueError, "no alternative hit rate below 1 for alpha = 0.05: lower the multipliers"),
    R("var_hits.var_hit_clustering_eprocess", lambda: sq.var_hit_clustering_eprocess([0, 1], 0.5, multipliers=[3.0]), ValueError,
      "no alternative P(hit | hit) below 1 for alpha = 0.5: lower the multipliers"),
    R("var_hits.var_hit_clustering_eprocess", lambda: sq.var_hit_clustering_eprocess([0, 2], 0.05), ValueError, "hits must hold flags (0, 1, False or True)"),
    R("e_backtest.e_backtest_var", lambda: sq.e_backtest_var([1.0, 2.0], [1.0], 0.05), ValueError, "loss, var must have the same length"),
    R("e_backtest.e_backtest_var", lambda: sq.e_backtest_var([1.0, float("nan")], [1.0, 1.0], 0.05), ValueError, "loss holds a NaN or an infinite value"),
    R("e_backtest.e_backtest_var", lambda: sq.e_backtest_var([1.0], [1.0], 1.0), ValueError, "alpha must lie strictly between 0 and 1, got 1.0"),
    R("e_backtest.e_backtest_var", lambda: sq.e_backtest_var([1.0], [1.0], 0.05, method="x"), ValueError, "method must be one of ('GREE', 'GREL', 'GREM'), got 'x'"),
    R("e_backtest.e_backtest_var", lambda: sq.e_backtest_var([1.0], [1.0], 0.05, solver="x"), ValueError, "solver must be one of ('taylor', 'exact'), got 'x'"),
    R("e_backtest.e_backtest_var", lambda: sq.e_backtest_var([1.0], [1.0], 0.05, window=0), ValueError, "window must be None or a positive whole number of days, got 0"),
    R("e_backtest.e_backtest_var", lambda: sq.e_backtest_var([1.0], [1.0], 0.05, gamma=1.0), ValueError, "gamma must lie strictly between 0 and 1, got 1.0"),
    R("e_backtest.e_backtest_es", lambda: sq.e_backtest_es([1.0], [2.0], [1.0], 0.05), ValueError, "es must not be below var: an ES forecast below the VaR forecast of the same level is invalid"),
    R("e_backtest.e_backtest_es", lambda: sq.e_backtest_es([1.0, 2.0], [1.0, 1.0], [2.0], 0.05), ValueError, "loss, var, es must have the same length"),
    R("e_backtest.EBacktestResult", lambda: sq.e_backtest.EBacktestResult("m", np.zeros((2, 2)), 0.05, "h", "r"), ValueError, "log_e must be one-dimensional"),
    R("battery.eprocess_battery", lambda: sq.eprocess_battery({}), ValueError, "a battery needs at least one component"),
    R("battery.eprocess_battery", lambda: sq.eprocess_battery({"a": sq.var_hit_eprocess(HITS30, 0.05)}, combine="x"), ValueError, "combine must be 'average' or 'product', got 'x'"),
    R("battery.eprocess_battery", lambda: sq.eprocess_battery({"a": 1}), TypeError, "component 'a' must be an EProcessResult, got int"),
    R("battery.eprocess_battery", lambda: sq.eprocess_battery({"a": sq.var_hit_eprocess(HITS30, 0.05), "b": sq.var_hit_eprocess(HITS60, 0.05)}),
      ValueError, "the components must cover the same steps, got lengths [30, 60]"),
    R("pd_grades.pd_grade_eprocess", lambda: sq.pd_grade_eprocess(D6, N6, [0.0, 0.02]), ValueError, "predicted_pd must lie strictly between 0 and 1 for every grade"),
    R("pd_grades.pd_grade_eprocess", lambda: sq.pd_grade_eprocess(D6, N6[:3], [0.01, 0.02]), ValueError, "defaults (6, 2) and exposures (3, 2) must have the same shape"),
    R("pd_grades.pd_grade_eprocess", lambda: sq.pd_grade_eprocess(D6 + 1000, N6, [0.01, 0.02]), ValueError, "a grade has more defaults than obligors"),
    R("pd_grades.pd_grade_eprocess", lambda: sq.pd_grade_eprocess(D6, N6, [0.01]), ValueError, "predicted_pd must hold one PD per grade (2) or one per step and grade (6, 2), got shape (1,)"),
    R("pd_grades.pd_grade_eprocess", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], grades=["A"]), ValueError, "grades must name every column"),
    R("pd_grades.pd_grade_eprocess", lambda: sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], combine="x"), ValueError, "combine must be 'product' or 'average', got 'x'"),
    R("pd_grades.pd_grade_eprocess", lambda: sq.pd_grade_eprocess(D6 * 0.5, N6, [0.01, 0.02]), ValueError, "defaults must hold non-negative whole numbers"),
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
        m = re.match(r"^### (?:.*?)?`(riskvalidation(?:\.\w+)+)`.*$", lines[i])
        if not m or (not lines[i].startswith("### `") and "GH_NODES" not in lines[i]):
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
            return " ".join(x.strip() for x in lines[i:j])
    return ""


SHORT = {m.rsplit(".", 1)[-1]: m for m in MODULES}


def full(name: str) -> str:
    """`rates.size_bound` is `riskvalidation.harness.rates.size_bound`: the module's last component names it."""
    short, _, leaf = name.partition(".")
    return f"{SHORT[short]}.{leaf}"


def section_key(name: str) -> str:
    """The key of the section a golden or a refusal belongs to: the values of `_base` have one section of their own."""
    dotted = full(name)
    return "riskvalidation.generators._base.GH_NODES" if dotted.endswith(VALUES) else dotted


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
        kind = "class" if short in CLASSES else "def"
        if block is None or not re.search(rf"^(?:{kind}) {short}\b", block.group(1), re.M):
            out.append(f"{dotted}: no python block with its {kind}")
        for label in ("Units", "Invariants", "Golden"):
            if not line_of(sec, label):
                out.append(f"{dotted}: no {label} line")
        if short in REGISTERED and not line_of(sec, "Registry"):
            out.append(f"{dotted}: a registered test with no Registry line")
    values = secs.get("riskvalidation.generators._base.GH_NODES")
    if values is None:
        out.append("the values GH_NODES and GH_WEIGHTS: no section")
    else:
        for label in ("Units", "Invariants", "Golden"):
            if not line_of(values, label):
                out.append(f"the values GH_NODES and GH_WEIGHTS: no {label} line")
        if "`GH_WEIGHTS`" not in values:
            out.append("the values section does not name GH_WEIGHTS")
    return out


def golden_findings(text: str) -> list[str]:
    secs = sections(text)
    out = []
    for name, shown, _ in GOLDENS:
        golden = line_of(secs.get(section_key(name), ""), "Golden")
        needle = shown if re.fullmatch(r"-?\d+\.\d+", shown) else f"`{shown}`"
        if needle not in golden:
            out.append(f"{full(name)}: the Golden line does not show {shown}")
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
        if text not in (str(e.args[0]) if isinstance(e, KeyError) and e.args else str(e)):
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
    """The names of the page are the names the scan of the coverage guard finds in `data-pipeline/**/*.py` in these four packages, plus the
    six records whose fields the pipeline reads through a function's result; `Light` is shown in the block of `TestResult`."""
    used = set()
    for dotted in cover.scan(cover.pipeline_files()):
        obj = cover.resolve(dotted)
        if inspect.isfunction(obj) or inspect.isclass(obj):
            canonical = f"{obj.__module__}.{obj.__name__}"
            if cover.package_of(canonical) in PACKAGES and not obj.__name__.startswith("_"):
                used.add(canonical)
    assert len(NAMES) == 47
    assert sorted(used - set(NAMES) - {LIGHT}) == [], "names the pipeline uses that the list of this test lacks"
    assert sorted(set(NAMES) - used) == sorted(READ_NOT_USED), "names of the list that the pipeline neither uses nor reads through a result"
    assert LIGHT in used


def test_the_page_heads_its_version_and_has_a_section_per_name_with_units_invariants_and_golden() -> None:
    text = page_text()
    assert engine_pages.heading_version(PAGE, CONTRACT) == engine_pages.catalog_version(CONTRACT)
    assert section_findings(text) == []
    assert len(sections(text)) >= len(NAMES) + 1


def test_every_name_is_importable_from_its_defining_module() -> None:
    for dotted in NAMES:
        module, _, name = dotted.rpartition(".")
        obj = getattr(importlib.import_module(module), name)
        assert (inspect.isclass(obj) if name in CLASSES else inspect.isfunction(obj)) and obj.__module__ == module, dotted
    assert [m.value for m in Light] == ["green", "amber", "red", "not_evaluated", "error"]


def test_the_package_re_exports_the_page_names_and_the_page_says_so() -> None:
    """A name the pipeline imports through a package `__init__` is documented once, under its defining module, and the page names the package."""
    text = page_text()
    for package in ("riskvalidation.generators", "riskvalidation.harness", "riskvalidation.validation.sequential"):
        mod = importlib.import_module(package)
        exported = [n for n, o in vars(mod).items() if (inspect.isfunction(o) or inspect.isclass(o)) and o.__module__.startswith(package + ".")
                    and f"{o.__module__}.{o.__name__}" in NAMES]
        assert exported, package
        assert f"`{package}`" in text, package


@pytest.mark.parametrize("name", sorted(REGISTERED))
def test_a_registered_monitor_states_its_id_its_policy_key_and_the_direction_of_its_light(name: str) -> None:
    module = next(m for m, ns in MODULES.items() if name in ns)
    reg_line = line_of(sections(page_text())[f"{module}.{name}"], "Registry")
    test_id = REGISTERED[name]
    spec = reg.spec(test_id)
    assert f"test id `{test_id}`" in reg_line and f"policy key `{test_id}`" in reg_line, reg_line
    assert f"decision `{spec.decision}`" in reg_line, reg_line
    assert pol.default_policy().thresholds.get(test_id) is None, "the packaged default policy holds no row for a monitor"
    assert "holds no row" in reg_line and "`not_evaluated`" in reg_line and "larger" in reg_line, reg_line


def test_the_conventions_state_the_policy_and_the_result_record() -> None:
    text = page_text()
    assert pol.default_policy().label in text, "the page names the packaged policy it states lights under"
    for field in ("test_id", "p_value", "metric", "policy_version", "alpha_amber", "alpha_red", "light", "inputs_hash", "extras"):
        assert f"`{field}`" in text, field
    for f in dataclasses.fields(TestResult):
        assert f"`{f.name}`" in sections(text)["riskvalidation.core.result.TestResult"], f.name


@pytest.mark.parametrize("name,shown,call", GOLDENS, ids=[f"{n}:{i}" for i, (n, s, _) in enumerate(GOLDENS)])
def test_a_golden_of_the_page_recomputes_through_the_pinned_engine(name: str, shown: str, call: Callable[[], object]) -> None:
    value = call()
    assert value is not None or shown == "None", f"{name} {shown}: the call did not produce the value"
    d = decimals(shown)
    if d is None:  # a text golden: shown in backticks, equal to the text of the value
        assert text_of(value) == shown, (name, shown, text_of(value))
    else:
        assert float(value) == pytest.approx(float(shown), abs=0.5 * 10.0 ** -d + 1e-12), (name, shown, float(value))
    assert golden_findings(page_text()) == []


def test_the_goldens_of_the_page_cover_every_section() -> None:
    covered = {section_key(n) for n, _, _ in GOLDENS}
    assert covered == set(NAMES) | {"riskvalidation.generators._base.GH_NODES"}, sorted((set(NAMES) | {"riskvalidation.generators._base.GH_NODES"}) ^ covered)


@pytest.mark.parametrize("name,call,exc,text", REFUSALS, ids=[f"{n}:{t[:40]}" for n, _, _, t in REFUSALS])
def test_each_refusal_the_invariants_line_states_is_raised_with_its_text(name: str, call, exc, text: str) -> None:
    sec = sections(page_text())[full(name)]
    findings = refusal_findings(call, exc, text, line_of(sec, "Invariants"))
    assert findings == [], findings


def test_every_section_states_its_refusals_or_the_absence_of_one() -> None:
    refused = {full(n) for n, _, _, _ in REFUSALS}
    for dotted in sorted(set(NAMES) - refused):
        inv = line_of(sections(page_text())[dotted], "Invariants")
        assert re.search(r"no refusal|never raises", inv), (dotted, inv)


def test_a_frozen_record_refuses_an_assignment() -> None:
    for obj, field in ((mk_result(metric=1.0), "n"), (hn.Rate(1, 2), "n"), (hn.metric_above(0.1), "label"), (gn.VarHits(250, 0.05), "t")):
        with pytest.raises(dataclasses.FrozenInstanceError):
            setattr(obj, field, 3)
    assert "`FrozenInstanceError`" in page_text()


def test_the_same_seed_gives_the_same_draw_and_a_different_seed_another() -> None:
    gens = [
        gn.DefaultCounts((300, 800, 1500), (0.002, 0.01, 0.05), rho=0.12), gn.GradeFrequencies(1000, [0.1, 0.2, 0.5, 0.2]),
        gn.Migrations((1000, 500), [[0.9, 0.1], [0.2, 0.8]]), gn.BinormalScores(50, 450), gn.LogisticPortfolio(n=300),
        gn.NestedLda(n_cases=40, n_noncases=300), gn.TwoSample(100, 100, shift=0.5), gn.VarHits(250, 0.05),
        RatingPaths(Q3, (100, 50), horizon=2.0, snapshots=(0.0, 1.0, 2.0)),
    ]
    for g in gens:
        a = gn.jsonable(g.draw(np.random.default_rng(5)))
        b = gn.jsonable(g.draw(np.random.default_rng(5)))
        c = gn.jsonable(g.draw(np.random.default_rng(6)))
        assert a == b, type(g).__name__
        assert a != c, type(g).__name__
    sim = hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=50, seed=99, feed=gn.feed_cell())
    again = hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=50, seed=99, feed=gn.feed_cell())
    other = hn.simulate("pd.binomial", gn.DefaultCounts(1000, 0.01), n_rep=50, seed=100, feed=gn.feed_cell())
    assert np.array_equal(sim.p_values, again.p_values) and not np.array_equal(sim.p_values, other.p_values)
    # each repetition has its own stream: repetition 17 re-run alone gives the same p-value
    child = np.random.SeedSequence(99).spawn(50)[17]
    from riskvalidation.validation.calibration import pd_binomial

    alone = pd_binomial(**gn.feed_cell()(gn.DefaultCounts(1000, 0.01).draw(np.random.default_rng(child))))
    assert alone.p_value == sim.p_values[17]
    page = page_text()
    for dotted in ("riskvalidation.generators.counts.DefaultCounts", "riskvalidation.generators.paths.RatingPaths", "riskvalidation.harness.run.simulate"):
        assert "same seed gives the same draw" in sections(page)[dotted] or "same `seed` gives the same draw" in sections(page)[dotted], dotted
    assert "seed" not in inspect.signature(hn.wilson_interval).parameters
    assert "same stream" in page or "same seed" in page


def test_the_closed_forms_the_engine_claims_recompute_by_an_independent_route() -> None:
    """The goldens are computed by the engine; these are the same quantities by scipy, never the engine's own code path."""
    for k, n in ((0, 10), (50, 1000), (10, 10), (7, 31)):
        ci = stats.binomtest(k, n).proportion_ci(confidence_level=0.95, method="wilson")
        lo, hi = hn.wilson_interval(k, n)
        assert lo == pytest.approx(ci.low, abs=1e-9) and hi == pytest.approx(ci.high, abs=1e-9), (k, n)
    assert hn.rates.Z_SIZE == pytest.approx(stats.norm.ppf(0.999), abs=1e-9) and hn.rates.Z_AGREE == pytest.approx(stats.norm.ppf(0.9995), abs=1e-9)
    assert hn.size_bound(0.05, 4000) == pytest.approx(0.05 + stats.norm.ppf(0.999) * math.sqrt(0.05 * 0.95 / 4000), abs=1e-9)
    # the exact rejection probability of the binomial test with independent defaults is a binomial tail at the critical count 19
    assert hn.rejection_probability("pd.binomial", 1000, 0.01, 0.01)["probability"] == pytest.approx(stats.binom.sf(18, 1000, 0.01), abs=1e-12)
    # and with a correlation by a quadrature of the conditional binomial tail over the systematic factor
    for rho in (0.05, 0.20):
        def tail(x: float, rho: float = rho) -> float:
            p = stats.norm.cdf((stats.norm.ppf(0.01) - math.sqrt(rho) * x) / math.sqrt(1 - rho))
            return stats.binom.sf(18, 1000, p) * stats.norm.pdf(x)

        quad, _ = integrate.quad(tail, -10, 10, epsabs=1e-12, limit=400)
        assert hn.rejection_probability("pd.binomial", 1000, 0.01, 0.01, rho_true=rho)["probability"] == pytest.approx(quad, abs=5e-8)
    # the binormal AUC and its exact variance (Hanley and McNeil): Phi(delta / sqrt 2) and the bivariate normal at (a, a) with correlation 1/2
    delta, n1, n0 = 1.0, 50, 450
    a = delta / math.sqrt(2.0)
    auc = stats.norm.cdf(a)
    q = stats.multivariate_normal(mean=[0, 0], cov=[[1, 0.5], [0.5, 1]]).cdf([a, a])
    truth = gn.BinormalScores(n1, n0, separation=delta).truth()
    assert truth["auc_current"] == pytest.approx(auc, abs=1e-12)
    assert truth["auc_variance_current"] == pytest.approx((auc * (1 - auc) + (n1 - 1) * (q - auc**2) + (n0 - 1) * (q - auc**2)) / (n1 * n0), abs=1e-7)
    # the variance of a default count in the one-factor model: n p (1 - p) + n (n - 1) (pi_2 - p^2), pi_2 the bivariate normal at (c, c)
    c = stats.norm.ppf(0.01)
    pi2 = stats.multivariate_normal(mean=[0, 0], cov=[[1, 0.05], [0.05, 1]]).cdf([c, c])
    assert gn.DefaultCounts(1000, 0.01, rho=0.05).truth()["variance_defaults"][0][0] == pytest.approx(1000 * 0.01 * 0.99 + 1000 * 999 * (pi2 - 0.01**2), rel=1e-6)
    assert gn.DefaultCounts(1000, 0.01, rho=0.05).truth()["default_correlation"][0][0] == pytest.approx((pi2 - 0.0001) / (0.01 * 0.99), rel=1e-5)
    # the population stability index of two normal samples binned at the deciles of the base population
    edges = np.concatenate([[-np.inf], stats.norm.ppf(np.arange(1, 10) / 10.0) * 8.0, [np.inf]])
    pb = np.diff(stats.norm.cdf(edges / 8.0))
    pt = np.diff(stats.norm.cdf((edges - 0.5 * 8.0) / 8.0))
    assert gn.TwoSample(100, 100, shift=0.5).truth()["population_psi"] == pytest.approx(float(np.sum((pt - pb) * np.log(pt / pb))), abs=1e-12)
    # the one-year matrix of a rating path generator is the matrix exponential of the generator
    assert RatingPaths(Q3, (100, 50)).truth()["one_year_matrix"] == pytest.approx(expm(Q3), abs=1e-12)
    assert RatingPaths(Q3, (100, 50)).truth()["pd_by_grade"]["2"] == pytest.approx(expm(2 * Q3)[:2, 2], abs=1e-12)
    # the population AUC of the linear discriminant: Phi(sqrt(d' R^-1 d / 2))
    r = np.array(gn.framingham.FRAMINGHAM_CORRELATION)
    d = np.array(NESTED_EFFECTS)
    assert gn.NestedLda().truth()["auc_full"] == pytest.approx(stats.norm.cdf(math.sqrt(d @ np.linalg.solve(r, d) / 2.0)), abs=1e-12)
    # the mean true PD of the logistic portfolio: the integral of expit(m + s x) against the normal density
    lp = gn.LogisticPortfolio(n=2000)
    t = lp.truth()
    mean_pd, _ = integrate.quad(lambda x: stats.norm.pdf(x) / (1 + math.exp(-(t["linear_predictor_mean"] + t["linear_predictor_sd"] * x))), -12, 12, epsabs=1e-13)
    assert t["mean_pd_true"] == pytest.approx(mean_pd, abs=1e-9)
    # the Gauss-Hermite rule integrates the standard normal moments
    w, x = gn._base.GH_WEIGHTS, gn._base.GH_NODES
    assert (w.sum(), w @ x**2, w @ x**4) == pytest.approx((1.0, 1.0, 3.0), abs=1e-9)


def test_the_e_process_monitors_equal_the_product_formula_of_the_report() -> None:
    """The mixtures of the monitors against a direct product of likelihood ratios, the formula of the report, never the engine's log-space code."""
    r = sq.var_hit_eprocess(HITS60, 0.05, direction="upper")
    assert r.log_e == pytest.approx(eprocess_by_formula(HITS60, 0.05, r.extras["multipliers"]), abs=1e-9)
    r2 = sq.var_hit_eprocess(HITS30, 0.05)
    assert r2.log_e == pytest.approx(eprocess_by_formula(HITS30, 0.05, r2.extras["multipliers"]), abs=1e-9)
    # the clustering monitor: a day after a hit contributes the ratio of the Markov alternative to the null, every other day contributes 1
    c = sq.var_hit_clustering_eprocess(HITS60, 0.05)
    out = np.zeros(60)
    for t in range(60):
        e = 0.0
        for m in c.extras["multipliers"]:
            q = m * 0.05
            f = 1.0
            for s in range(1, t + 1):
                if HITS60[s - 1] == 1.0:
                    f *= (q ** HITS60[s]) * ((1 - q) ** (1 - HITS60[s])) / ((0.05 ** HITS60[s]) * (0.95 ** (1 - HITS60[s])))
            e += f / len(c.extras["multipliers"])
        out[t] = e
    assert c.log_e == pytest.approx(np.log(out), abs=1e-9)
    # the battery: the mean of the e-processes, or their product
    b = sq.eprocess_battery({"rate": r, "cluster": c})
    assert b.log_e == pytest.approx(np.log((np.exp(r.log_e) + np.exp(c.log_e)) / 2.0), abs=1e-9)
    bp = sq.eprocess_battery({"rate": r, "cluster": c}, combine="product")
    assert bp.log_e == pytest.approx(r.log_e + c.log_e, abs=1e-9)
    # the grades: the binomial likelihood ratio mixture per grade with the Jeffreys-type weights, the product over grades
    g = sq.pd_grade_eprocess(D6, N6, [0.01, 0.02], direction="upper")
    for j, p in enumerate((0.01, 0.02)):
        m = np.array(g.extras["multipliers"][j])
        wts = np.sqrt(m * p / (1 - m * p))
        wts = wts / wts.sum()
        assert wts == pytest.approx(g.extras["weights"][j], abs=1e-12)
        expect = np.zeros(6)
        for t in range(1, 7):
            e = 0.0
            for mk, wk in zip(m, wts):
                lr = np.prod((mk * p) ** D6[:t, j] * (1 - mk * p) ** (N6[:t, j] - D6[:t, j]) / (p ** D6[:t, j] * (1 - p) ** (N6[:t, j] - D6[:t, j])))
                e += wk * lr
            expect[t - 1] = np.log(e)
        assert g.grade_log_e[:, j] == pytest.approx(expect, abs=1e-9)
    assert g.log_e == pytest.approx(g.grade_log_e.sum(axis=1), abs=1e-12)
    # Ville: the anytime-valid p-value is min(1, 1 / sup E)
    assert r.anytime_p_value == pytest.approx(min(1.0, 1.0 / np.exp(r.log_e).max()), abs=1e-12)


def test_the_e_backtest_equals_the_bet_and_the_product_of_the_report() -> None:
    """The e-backtest of Wang, Wang and Ziegel (2022), method GREE with the closed-form bet, against a direct loop of the report's equations:
    the e-statistic of a hit is 1 / alpha, the bet is min(gamma, max(0, (H / alpha - t') / (H (1 / alpha - 1)^2 + t' - H))) with t' the days
    before and H the hits before, and the wealth is the product of 1 - lambda + lambda e."""
    alpha, gamma = 0.05, 0.5
    r = sq.e_backtest_var(LOSS60, VAR60, alpha, method="GREE")
    log_m, hits_before = 0.0, 0
    expect = []
    for t in range(60):
        past = t
        den = hits_before * (1 / alpha - 1) ** 2 + (past - hits_before)
        lam = 0.0 if past == 0 or den == 0 else min(gamma, max(0.0, (hits_before / alpha - past) / den))
        e = (1 / alpha) if LOSS60[t] > VAR60[t] else 0.0
        log_m += math.log(1 - lam + lam * e)
        expect.append(log_m)
        hits_before += int(LOSS60[t] > VAR60[t])
    assert r.log_e == pytest.approx(expect, abs=1e-9)
    # the e-statistic of the expected shortfall: (loss - var)+ / (alpha (es - var)), 0 / 0 = 1 and 1 / 0 = infinity
    es = sq.e_backtest_es(LOSS60, VAR60, ES60, alpha)
    assert es.e_statistic.max() == pytest.approx((3.0 - 2.0) / (alpha * (3.5 - 2.0)), abs=1e-12)
    assert sq.es_backtest_e_statistic([3.0, 1.0, 2.0], [2.0, 2.0, 2.0], [2.0, 2.0, 2.0], alpha).tolist() == [math.inf, 1.0, 1.0]
    assert sq.var_backtest_e_statistic([3.0, 1.0], [2.0, 2.0], alpha).tolist() == [20.0, 0.0]


def test_a_published_worked_example_the_wp14_binomial_test_is_much_larger_than_its_nominal_level() -> None:
    """BCBS WP14, Example 3 (PD 1 percent, 1,000 obligors, 99 percent confidence: reject from 19 defaults): the true size is 11 to 15 percent
    under an asset correlation of 5 to 20 percent. The page states the printed 0.111, 0.144, 0.154 and 0.155."""
    sizes = [hn.rejection_probability("pd.binomial", 1000, 0.01, 0.01, rho_true=r)["probability"] for r in (0.05, 0.10, 0.15, 0.20)]
    assert [round(s, 3) for s in sizes] == [0.111, 0.144, 0.154, 0.155]
    printed = {0.01: (0.41, 0.94, 1.60, 2.41), 0.005: (0.25, 0.58, 1.03, 1.60), 0.05: (1.20, 2.55, 4.08, 5.78)}
    for pd_, col in printed.items():
        assert [round(100 * gn.DefaultCounts(1000, pd_, rho=r).truth()["default_correlation"][0][0], 2) for r in (0.05, 0.10, 0.15, 0.20)] == list(col)
    # Wilson (1927) as printed by the engine's tests: 0 of 10 gives an upper limit of 0.27753, 50 of 1000 a lower limit of 0.03813
    assert round(hn.wilson_interval(0, 10)[1], 5) == 0.27753 and round(hn.wilson_interval(50, 1000)[0], 5) == 0.03813
    page = page_text()
    for shown in ("0.111, 0.144, 0.154 and 0.155", "0.41, 0.94, 1.60 and 2.41", "0.27753", "0.03813"):
        assert shown in page, shown


def test_the_page_states_no_standing_word_and_no_line_pointer_and_enough_equations() -> None:
    text = page_text()
    assert standing_findings(text) == []
    blocks = re.findall(rf"^{FENCE}math$", text, re.M)
    assert len(blocks) >= MIN_DISPLAY_EQUATIONS, len(blocks)


def test_the_page_lists_the_public_names_of_the_packages_it_does_not_show() -> None:
    """The public callables of the modules this page shows, and every other module of the four packages, are listed once in the last section."""
    text = page_text()
    tail = text.split("## Names this page does not show", 1)
    assert len(tail) == 2, "the closing section is missing"
    for module, names in MODULES.items():
        mod = importlib.import_module(module)
        public = [n for n in getattr(mod, "__all__", []) if callable(getattr(mod, n))]
        for n in sorted(n for n in public if n not in names):
            assert f"`{n}`" in tail[1], f"{module}.{n}"
    shown_modules = set(MODULES)
    for package in PACKAGES:
        pkg = importlib.import_module(package)
        for info in pkgutil.iter_modules(pkg.__path__):
            dotted = f"{package}.{info.name}"
            if dotted not in shown_modules and not info.ispkg:
                assert f"`{dotted}`" in tail[1], f"module {dotted} is not listed"


def test_the_catalog_row_the_history_row_and_the_producer_tests() -> None:
    catalog = engine_pages.CATALOG.read_text(encoding="utf-8")
    table, history = catalog.split("## Contracts", 1)[1].split("## History", 1)
    rows = [ln for ln in table.splitlines() if ln.startswith(f"| {CONTRACT} |")]
    assert len(rows) == 1, rows
    cells = [c.strip() for c in rows[0].strip().strip("|").split("|")]
    assert cells[1] == engine_pages.catalog_version(CONTRACT)
    assert cells[3] == "docs/contracts/engine/harness-api.md"
    assert re.search(rf"\| {CONTRACT} \| 1\.0\.0 \| \d{{4}}-\d\d-\d\d \| .* \| initial \|", history)
    node_ids = re.findall(rf"tests/contracts_w1/{re.escape(THIS)}::(\w+)", rows[0])
    assert node_ids, "the row names this file's tests as its producer and consumer tests"
    module_text = Path(__file__).read_text(encoding="utf-8")
    for node in node_ids:
        assert re.search(rf"^def {node}\(", module_text, re.M), node
    assert "ImportError" in cells[8], "the missing-data cell states what a bake does when the pinned engine lacks a function"


def test_the_coverage_guard_no_longer_excludes_these_packages() -> None:
    assert not set(PACKAGES) & set(cover.FIRST_WAVE_PACKAGES)
    names = [n for n in cover.measure(cover.pipeline_files())["first_wave"]]
    assert not [n for n in names if cover.package_of(n) in PACKAGES], names
    unshown = [n for n in cover.measure(cover.pipeline_files())["unshown"] if cover.package_of(n) in PACKAGES]
    assert unshown == [], unshown


def test_a_value_section_and_an_optional_extra_are_stated() -> None:
    """The page states that the functions of these packages need `numpy` and `scipy` only, and that `simulate_study` imports the fairness and
    machine-learning pipelines of the engine (which need their own dependencies, none of them an extra of this page's functions)."""
    text = page_text()
    assert "`numpy` and `scipy`" in text
    for module in ("riskvalidation.fairness.metrics", "riskvalidation.ml.plants"):
        importlib.import_module(module)
    assert "riskvalidation.fairness" in sections(text)["riskvalidation.generators.size_studies.simulate_study"]


# --- the adversarial cases: each plant is found, the committed page is the control ------------------------------------------------------

def test_adversarial_the_committed_page_is_clean() -> None:
    text = page_text()
    assert section_findings(text) == [] and golden_findings(text) == [] and standing_findings(text) == []


def test_adversarial_a_section_removed_from_a_copy_of_the_page_is_found() -> None:
    text = page_text()
    planted = mutated(text, "### `riskvalidation.harness.rates.size_bound`", "### `retired`")
    assert any("size_bound: no section" in f for f in section_findings(planted)), section_findings(planted)
    renamed = mutated(text, "### `riskvalidation.validation.sequential.monitor.detection_time`", "### `riskvalidation.validation.sequential.monitor.detection_timex`")
    assert any("detection_time: no section" in f for f in section_findings(renamed))


def test_adversarial_a_missing_def_line_or_golden_line_is_found() -> None:
    text = page_text()
    sec = sections(text)["riskvalidation.harness.rates.agrees"]
    no_def = text.replace(sec, sec.replace("def agrees(", "def agreex(", 1), 1)
    assert any("agrees: no python block with its def" in f for f in section_findings(no_def))
    no_golden = text.replace(sec, sec.replace("- Golden:", "- Gold:", 1), 1)
    assert any("agrees: no Golden line" in f for f in section_findings(no_golden))
    cls = sections(text)["riskvalidation.harness.rates.Rate"]
    no_class = text.replace(cls, cls.replace("class Rate", "class Rat", 1), 1)
    assert any("Rate: no python block with its class" in f for f in section_findings(no_class))


@pytest.mark.parametrize("name,shown", [("rates.size_bound", "0.060649"), ("rates.wilson_interval", "0.277533"), ("var_hits.var_hit_eprocess", "-0.319448")])
def test_adversarial_a_golden_changed_in_its_last_digit_is_found(name: str, shown: str) -> None:
    text = page_text()
    changed = shown[:-1] + str((int(shown[-1]) + 1) % 10)
    sec = sections(text)[full(name)]
    golden = line_of(sec, "Golden")
    assert shown in golden, (name, shown)
    planted = text.replace(golden, golden.replace(shown, changed), 1)
    found = golden_findings(planted)
    assert any(shown in f for f in found), found
    value = next(call for n, s, call in GOLDENS if n == name and s == shown)()
    assert abs(float(value) - float(changed)) > 0.5e-6


def test_adversarial_a_golden_follows_its_input_not_a_copied_literal() -> None:
    """A golden is computed: changing one input of a call moves the value away from the shown digits."""
    assert hn.size_bound(0.05, 4000) == pytest.approx(0.060649, abs=5e-7) and hn.size_bound(0.05, 4001) != pytest.approx(0.060649, abs=5e-7)
    assert hn.wilson_interval(0, 11)[1] != pytest.approx(0.277533, abs=5e-7)
    assert sq.var_hit_eprocess(HITS30, 0.05).log_e[-1] == pytest.approx(-0.319448, abs=5e-7)
    moved = HITS30.copy()
    moved[0] = 1.0
    assert sq.var_hit_eprocess(moved, 0.05).log_e[-1] != pytest.approx(-0.319448, abs=5e-7)
    assert gn.NestedLda(added_effect=0.3).truth()["auc_full"] != pytest.approx(0.813191, abs=5e-7)


def test_adversarial_a_refusal_that_does_not_raise_is_found() -> None:
    inv = "`ValueError` `n must be positive`"
    assert refusal_findings(lambda: hn.wilson_interval(1, 2), ValueError, "n must be positive", inv)[0].startswith("did not raise")
    assert refusal_findings(lambda: hn.wilson_interval(1, 0), ValueError, "n must be positive", inv) == []
    assert any("lacks" in f for f in refusal_findings(lambda: hn.wilson_interval(1, 0), ValueError, "k must lie in [0, n]", inv))
    assert any("does not state" in f for f in refusal_findings(lambda: hn.wilson_interval(1, 0), ValueError, "n must be positive", "no refusal"))
    assert any("not KeyError" in f for f in refusal_findings(lambda: hn.wilson_interval(1, 0), KeyError, "n must be positive", inv))


def test_adversarial_a_standing_word_and_a_line_pointer_are_found() -> None:
    text = page_text()
    assert any("standing word" in f for f in standing_findings(text + "\nThe classical estimator.\n"))
    assert any("standing word" in f for f in standing_findings(text + "\nA BS-2 method.\n"))
    assert any("line pointer" in f for f in standing_findings(text + "\nSee `rates.py:120`.\n"))
    assert standing_findings(text + f"\n{FENCE}python\nx = 'rates.py:120'\n{FENCE}\n") == []


def test_adversarial_the_coverage_guard_finds_a_section_of_this_page_removed() -> None:
    """The coverage guard, run on a copy of the pages without the section of `simulate`, finds it unshown; on the committed pages it does not."""
    import shutil
    import tempfile

    folder = Path(tempfile.mkdtemp(prefix="w1-pages-", dir=os.environ.get("CAOS_TEMP_ROOT")))
    try:
        for page in cover.PAGES.glob("*.md"):
            text = page.read_text(encoding="utf-8")
            if page.name == PAGE.name:
                text = mutated(text, "### `riskvalidation.harness.run.simulate`", "### `retired`")
            (folder / page.name).write_bytes(text.encode("utf-8"))
        found = cover.measure(cover.pipeline_files(), folder)["unshown"]
        assert "riskvalidation.harness.simulate" in found or "riskvalidation.harness.run.simulate" in found, found
        assert not [n for n in cover.measure(cover.pipeline_files())["unshown"] if n.endswith(".simulate")]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
