"""K-8 (BL-119, benchmark of methods compared, question 10): the run-off multiplier at which the fast-run base reproduces the labelled run.

``outputs.labelled_run`` of the reverse-stress document: every segment's daily rate scaled by one multiplier (the engine's rule,
``min(m q, 1)``) until the modelled outflow of the event horizon (2 days) equals the share the Board stated (0.85), solved with the
refusal logic of the engine's own solve (a target not bracketed is refused with its reason, never a number). The tests run on the
committed samples; no test reads a manuscript result file."""
from __future__ import annotations

import copy
import inspect

import numpy as np
import pytest

from .helpers import REVERSE, VARIANTS, committed, problems, schema_errors, semantics


def _block(built):
    return built.reverse["outputs"]["labelled_run"]


def _fast_path(built):
    from riskvalidation.liquidity.scenarios import Scenario, ScenarioSegment

    lad = built.variants["fast-run"]["outputs"]["path"]["ladder"]
    h = len(lad["nlp"])
    segs = tuple(ScenarioSegment(s["segment"], s["list_class"], s["opening_balance"],
                                 np.full(h, 1.0) if s["daily_rates"] is None else np.array(s["daily_rates"], dtype=float)) for s in lad["segments"])
    return Scenario("idiosyncratic", "protracted", h, segs), lad


def _share(scn, m: float, days: int) -> float:
    from riskvalidation.liquidity import ladder

    out = ladder.behavioural_outflows(scn.opening, np.minimum(m * scn.rates(), 1.0))
    return float(out[:, :days].sum() / scn.opening.sum())


def test_the_labelled_run_block_is_in_the_reverse_document_and_solves_the_observed_share(built):
    b = _block(built)
    assert b["base_id"] == "fast-run" and b["anchor_id"] == "board-stated-share"
    assert b["observed_share"] == 0.85 and b["event_horizon_days"] == 2
    s = b["solved"]
    assert s["status"] == "solved" and s["refusal_reason"] is None
    scn, _ = _fast_path(built)
    assert s["multiplier"] > 1.0
    # the engine's threshold multiplier (rounded up to six decimals): the share there is the observed one to the rounding of the multiplier
    assert _share(scn, s["multiplier"], 2) == pytest.approx(0.85, abs=1e-6)
    assert s["share_at_multiplier"] == pytest.approx(_share(scn, s["multiplier"], 2), rel=1e-12)
    assert s["round_trip_error"] == pytest.approx(s["share_at_multiplier"] - 0.85, abs=1e-15) and s["round_trip_error"] >= 0.0
    # the threshold: one step of the rounding below, the base does not reach the observed share
    assert _share(scn, round(s["multiplier"] - 1e-6, 6), 2) < 0.85


def test_the_base_share_is_the_one_the_fast_run_document_scores(built):
    b = _block(built)
    sc = built.variants["fast-run"]["outputs"]["scoring"]
    assert b["modelled_share_at_base"] == pytest.approx(sc["modelled_outflow"]["at_event_horizon"]["share_of_model_base"], rel=1e-12)
    den = next(d for d in sc["denominators"] if d["id"] == b["anchor_id"])
    assert b["observed_share"] == den["realised_share"]


def test_the_survival_at_the_multiplier_is_the_engines_and_the_survival_threshold_is_its_solve(built):
    from riskvalidation.liquidity import ladder
    from riskvalidation.liquidity import reverse as ereverse

    from pipeline.cases.c16 import reverse as rev

    b = _block(built)
    scn, lad = _fast_path(built)
    eff = rev.effective_cbc(lad)
    m = b["solved"]["multiplier"]
    out = ladder.behavioural_outflows(scn.opening, np.minimum(m * scn.rates(), 1.0)).sum(axis=0)
    sv = ladder.survival_period(ladder.net_liquidity_position(eff, out, np.zeros_like(out)))
    got = b["solved"]["survival_at_multiplier"]
    assert got["kind"] == ("survives-horizon" if sv.survives else "day") and got["day"] == (None if sv.survives else int(sv.day))
    want = ereverse.solve_multiplier(scn, eff, 2)
    t = b["survival_threshold"]
    assert want.status == "solved" and t["status"] == "solved" and t["target_days"] == 2
    assert t["multiplier"] == want.multiplier and "survival_just_below" not in t
    assert b["ratio_to_survival_threshold"] == pytest.approx(b["solved"]["multiplier"] / want.multiplier, rel=1e-12)


def test_the_labelled_multiplier_is_the_engines_solve_on_a_flat_capacity_equal_to_the_observed_amount(built):
    from riskvalidation.liquidity import reverse as ereverse

    scn, _ = _fast_path(built)
    want = ereverse.solve_multiplier(scn, np.full(scn.horizon, 0.85 * scn.opening.sum()), 2)
    assert want.status == "solved" and _block(built)["solved"]["multiplier"] == want.multiplier


def _two_segment(rate_a: float, opening_a: float, opening_b: float, rate_b: float = 0.0):
    from riskvalidation.liquidity.scenarios import Scenario, ScenarioSegment

    h = 6
    return Scenario("idiosyncratic", "acute", h, (
        ScenarioSegment("retail-insured", "other-retail", opening_a, np.full(h, rate_a)),
        ScenarioSegment("operational", "operational", opening_b, np.full(h, rate_b))))


def test_a_share_the_base_already_reaches_is_refused_with_its_reason_never_a_number():
    from pipeline.cases.c16 import reverse as rev

    scn = _two_segment(0.6, 1000.0, 1000.0, 0.6)             # 2-day share 0.84 at m = 1
    blk = rev.share_solved_block(scn, 0.5, 2)
    assert blk["status"] == "refused" and blk["multiplier"] is None and blk["share_at_multiplier"] is None and blk["round_trip_error"] is None
    assert "already" in blk["refusal_reason"]["en"] and blk["refusal_reason"]["es"]


def test_a_share_no_multiplier_under_the_cap_reaches_is_refused():
    from pipeline.cases.c16 import reverse as rev

    scn = _two_segment(0.01, 1000.0, 9000.0)                 # at the cap the first segment is gone, the second never runs: 0.1 at most
    blk = rev.share_solved_block(scn, 0.5, 2)
    assert blk["status"] == "refused" and blk["multiplier"] is None
    assert "cap" in blk["refusal_reason"]["en"] and "tope" in blk["refusal_reason"]["es"]


def test_an_event_horizon_beyond_the_ladder_is_refused():
    from pipeline.cases.c16 import reverse as rev

    blk = rev.share_solved_block(_two_segment(0.01, 1000.0, 1000.0, 0.01), 0.5, 7)
    assert blk["status"] == "refused" and "horizon" in blk["refusal_reason"]["en"]


def test_a_solvable_share_is_solved_on_a_planted_scenario():
    from pipeline.cases.c16 import reverse as rev

    scn = _two_segment(0.05, 1000.0, 1000.0, 0.02)
    blk = rev.share_solved_block(scn, 0.4, 2)
    assert blk["status"] == "solved"
    assert _share(scn, blk["multiplier"], 2) == pytest.approx(0.4, abs=1e-6)
    assert blk["round_trip_error"] == pytest.approx(blk["share_at_multiplier"] - 0.4, abs=1e-15) and blk["round_trip_error"] >= 0.0


def test_the_committed_producer_reads_no_manuscript_result():
    from pipeline.cases.c16 import reverse as rev

    src = inspect.getsource(rev)
    assert "manuscripts" not in src and "results_" not in src


def test_the_document_validates_and_the_checker_refuses_a_labelled_run_that_is_not_the_solve(built):
    doc = copy.deepcopy(built.reverse)
    assert problems(doc, REVERSE) == [], problems(doc, REVERSE)[:3]
    bad = copy.deepcopy(built.reverse)
    bad["outputs"]["labelled_run"]["solved"]["multiplier"] *= 1.5
    assert any("labelled run" in f for f in semantics.check_document(bad)), semantics.check_document(bad)
    missing = copy.deepcopy(built.reverse)
    del missing["outputs"]["labelled_run"]
    assert schema_errors(missing, REVERSE)


def test_the_committed_documents_carry_the_block_after_the_rebake():
    doc = committed(REVERSE)
    assert doc["outputs"]["labelled_run"]["solved"]["status"] in ("solved", "refused")
    assert set(VARIANTS) >= {"fast-run"}
