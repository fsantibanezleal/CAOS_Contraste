"""K-11 (BL-119, benchmark of methods compared, question 9): the planted histories of the behavioural breach test as a C14 document.

``planted-histories`` is a variant of C14 computed by the bake from known seeds (no raw file): paired arms of simulated histories of a stated
parameter, every rule scored on the same histories. The tests run the design at a small size; the committed document is the manuscript's size and is
compared with the manuscript's own run of the same experiment (a test may read the manuscript, the producer never does)."""
from __future__ import annotations

import copy
import inspect
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "contracts"))
sys.path.insert(0, str(ROOT / "tests" / "contracts_e10c"))
import contract_schemas as cs  # noqa: E402

SMALL = dict(per_block=24, n_cal=60)
DOC = ROOT / "data" / "derived" / "C14" / "planted-histories.json"
MANUSCRIPT = ROOT / "manuscripts" / "behavioural-assumption-test-at-a-limit-breach" / "experiments" / "results_stated.json"


@pytest.fixture(scope="module")
def doc():
    from pipeline.cases.c14 import bake

    return bake.planted_variant(workers=1, cells=(0, 4), **SMALL)


def _schema_errors(d: dict) -> list[str]:
    return cs.errors(cs.schema_for_document(DOC, d), d)


def test_the_histories_of_the_two_arms_are_paired_and_differ_only_where_a_change_is_planted():
    from pipeline.cases.c14 import planted as p

    rng = np.random.default_rng([p.SEED, 0, 0, 0])
    b = p.breach_chain(rng, p.T_QUARTERS, 0.25)
    draws = p.stated_draws(rng, p.T_QUARTERS, 0.10)
    plant = p.plant_dates(rng, b, 0.5)
    null, alt = p.stated_history(draws, None), p.stated_history(draws, plant)
    assert plant.any() and not plant[0] and bool(np.all(b[plant]))            # a planted date is a breach date after the first
    assert np.array_equal(null[: int(np.argmax(plant))], alt[: int(np.argmax(plant))])   # identical until the first planted date
    assert int(b[1:].sum()) >= 1 and null[0] == alt[0] == 4.0 and null.min() >= 0.5


def test_the_engine_statistic_is_the_engines_call_and_the_closed_form_count_agrees():
    from riskvalidation.validation import irrbb as rv

    from pipeline.cases.c14 import planted as p

    for i in range(30):
        rng = np.random.default_rng([p.SEED, 3, 0, i])
        b = p.breach_chain(rng, p.T_QUARTERS, 0.25)
        th = p.stated_history(p.stated_draws(rng, p.T_QUARTERS, 0.2), p.plant_dates(rng, b, 0.5))
        got = p.scores(th, b)
        want = rv.behavioural_change_at_breach(th, p.dates(th.size), b)
        assert got["engine_count"] == float(want.statistic) == float(np.sum((th[1:] != th[:-1]) & b[1:]))


def test_the_published_tests_are_scipys_calls_on_the_flag_counts_and_the_changes():
    from pipeline.cases.c14 import planted as p

    rng = np.random.default_rng([p.SEED, 5, 1, 7])
    b = p.breach_chain(rng, p.T_QUARTERS, 0.5)
    th = p.stated_history(p.stated_draws(rng, p.T_QUARTERS, 0.2), p.plant_dates(rng, b, 0.5))
    sc = p.scores(th, b)
    d = np.diff(th)
    chg, bb = np.abs(d) > 0, b[1:]
    tab = [[int((chg & bb).sum()), int((chg & ~bb).sum())], [int((~chg & bb).sum()), int((~chg & ~bb).sum())]]
    assert sc["fisher_p"] == stats.fisher_exact(tab, alternative="greater")[1]
    assert sc["mannwhitney_p"] == stats.mannwhitneyu(np.abs(d)[bb], np.abs(d)[~bb], alternative="greater", method="asymptotic")[1]


def test_the_shift_statistic_is_the_supremum_t_of_a_single_break_on_a_series_with_one_step():
    from pipeline.cases.c14 import planted as p

    th = np.r_[np.full(6, 4.0), np.full(6, 6.0)] + np.array([0.01, -0.01] * 6)
    stat, at = p.shift_statistic(th)
    assert at == 6 and stat > 20
    assert p.shift_statistic(np.zeros(5)) == (0.0, -1)               # too short for two segments
    stat_b, _ = p.shift_scores(th, np.array([False] * 6 + [True] * 6))
    assert stat_b == stat and p.shift_scores(th, np.zeros(12, dtype=bool))[1] == 0.0


def test_the_conformal_threshold_is_the_quantile_and_infinite_when_the_sample_is_too_small():
    from pipeline.cases.c14 import planted as p

    s = np.arange(1.0, 101.0)
    assert p.conformal_threshold(s, 0.05) == 96.0                    # ceil(101 * 0.95) = 96
    assert p.conformal_threshold(np.arange(10.0), 0.05) == float("inf")
    with pytest.raises(ValueError, match="calibration"):
        p.run_cell((p.SEED, 0, 0.05, 0.1, 0.5, 5, 10))


def test_the_wilson_interval_is_the_published_one():
    from pipeline.cases.c14 import planted as p

    for k, n in ((0, 200), (7, 200), (100, 200), (200, 200)):
        ci = stats.binomtest(k, n).proportion_ci(confidence_level=0.95, method="wilson")
        _, lo, hi = p.wilson(k, n)
        assert lo == pytest.approx(ci.low, abs=2e-4) and hi == pytest.approx(ci.high, abs=2e-4)     # the 1.96 against the exact normal quantile


def test_a_cell_is_deterministic_and_does_not_depend_on_the_number_of_workers():
    from pipeline.cases.c14 import planted as p

    a = p.run_design(per_block=10, n_cal=40, workers=1, cells=(0, 1))
    b = p.run_design(per_block=10, n_cal=40, workers=2, cells=(0, 1))
    assert json.dumps(a, sort_keys=True) == json.dumps(b, sort_keys=True)


def test_the_document_validates_and_every_rule_of_every_cell_is_scored_on_the_same_histories(doc):
    assert _schema_errors(doc) == []
    import e10c_semantics as sem

    assert sem.check_planted(doc) == []
    o = doc["outputs"]
    assert o["kind"] == "planted-histories" and doc["case_id"] == "C14" and doc["variant_id"] == "planted-histories"
    assert doc["provenance"]["truth_status"] == "synthetic-known-truth" and doc["provenance"]["generators"] and doc["provenance"]["inputs"] == []
    assert [c["cell"] for c in o["cells"]] == [0, 4]
    for c in o["cells"]:
        assert set(c["rates"]["null"]) == set(c["rates"]["alt"]) == {r["id"] for r in o["rules"]}
        assert c["n_per_arm"] == o["design"]["histories_per_arm"] == 24 * 5
        # the engine's statistic flags only a change that falls on a breach, so it never flags more than the plain "any change" reading
        for arm in ("null", "alt"):
            assert c["rates"][arm]["engine"]["k"] <= c["rates"][arm]["any_change"]["k"]
        # the planted arm is flagged at least as often as the null arm by the engine's test (the planted dates are breach dates)
        assert c["rates"]["alt"]["engine"]["k"] >= c["rates"]["null"]["engine"]["k"]


def test_the_checker_refuses_a_count_that_is_not_its_rate_an_interval_that_is_not_wilson_and_a_rule_flagging_more_than_any_change(doc):
    import e10c_semantics as sem

    bad = copy.deepcopy(doc)
    bad["outputs"]["cells"][0]["rates"]["null"]["fisher"]["k"] += 3
    assert any("rate is not k over n" in f for f in sem.check_planted(bad))
    bad = copy.deepcopy(doc)
    bad["outputs"]["cells"][0]["rates"]["alt"]["welch"]["hi"] = min(1.0, bad["outputs"]["cells"][0]["rates"]["alt"]["welch"]["hi"] + 0.05)
    assert any("Wilson" in f for f in sem.check_planted(bad))
    bad = copy.deepcopy(doc)
    c = bad["outputs"]["cells"][0]["rates"]["null"]
    assert c["any_change"]["k"] < bad["outputs"]["cells"][0]["n_per_arm"]
    c["engine"] = {**c["engine"], "k": c["any_change"]["k"] + 1, "rate": (c["any_change"]["k"] + 1) / bad["outputs"]["cells"][0]["n_per_arm"]}
    assert any("more than the plain change" in f for f in sem.check_planted(bad))
    bad = copy.deepcopy(doc)
    bad["outputs"]["cells"][1]["auc"]["engine"]["auc"] = 1.4
    assert _schema_errors(bad)


def test_the_producer_reads_no_manuscript_result():
    from pipeline.cases.c14 import planted

    src = inspect.getsource(planted)
    assert "manuscripts" not in src and "results_" not in src and "import core" not in src


@pytest.mark.skipif(not DOC.exists(), reason="the committed planted-histories document is not baked yet")
def test_the_committed_document_validates_and_reproduces_the_manuscripts_stated_experiment_cell_by_cell():
    """The same design and the same seeds as the manuscript's own run: every committed number equals its counterpart there."""
    import e10c_semantics as sem

    d = json.loads(DOC.read_text(encoding="utf-8"))
    assert _schema_errors(d) == [] and sem.check_planted(d) == []
    ms = json.loads(MANUSCRIPT.read_text(encoding="utf-8"))
    assert d["outputs"]["design"]["seed"] == ms["seed"] and d["outputs"]["design"]["histories_per_block"] == ms["per_block"]
    mine = {(c["lam"], c["prevalence"], c["pi_m"]): c for c in d["outputs"]["cells"]}
    for c in ms["cells"]:
        got = mine[(c["lam"], c["prevalence"], c["pi_m"])]
        for arm in ("null", "alt"):
            for rule, r in c["rates"][arm].items():
                assert got["rates"][arm][rule]["k"] == r["k"], (c["lam"], c["prevalence"], arm, rule)
                assert got["rates"][arm][rule]["rate"] == pytest.approx(r["rate"], abs=1e-12)
        for rule, a in c["auc"].items():
            assert got["auc"][rule]["auc"] == pytest.approx(a["auc"], abs=1e-12)
        assert got["shift_delta"]["shift"] == pytest.approx(c["shift_delta"]["shift"], abs=1e-12)
