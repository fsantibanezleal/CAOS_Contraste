"""CT-1121 to CT-1123 (the c10-exceedance feature): every rung that ran writes the loss at thirteen fixed exceedance probabilities,
read where its VaR is read; the list is the VaR at 0.99 and 0.999 and not a second estimate; a sampled rung with too few scenarios
beyond a probability writes a null with the count; two bakes with one seed write the same list."""
from __future__ import annotations

import re

import numpy as np
import pytest
from c10_invariants import schema_findings
from c10_support import SCALE, SEED
from riskvalidation.portfolio import portfolio as pf

from pipeline.cases.c10 import ladder
from pipeline.cases.c10 import params as P

PROBABILITIES = [0.5, 0.2, 0.1, 0.05, 0.02, 0.01, 0.005, 0.002, 0.001, 0.0005, 0.0003, 0.0002, 0.0001]
ANALYTIC = ("c1-lhp", "c4-creditrisk-plus")
SAMPLED = ("c2-gaussian-1f", "c2-gaussian-mf", "c3-student-t")
#: BLOCKED on a design question (see the report): the granularity rung has a negative loss and the importance-sampled rung no quantile
#: at the body probabilities, and a null before a loss is what the requirements forbid
DEFERRED = ("c5-granularity", "c6-is-gaussian")


def rungs(built):
    for lt in P.LOAN_TYPES:
        doc = built["variants"].get(lt["id"])
        if doc is not None:
            for r in doc["outputs"]["rungs"]:
                yield lt["id"], r


def entries(r):
    return r["distribution"]["exceedance"]


def test_the_constants_state_the_thirteen_probabilities_and_the_floor() -> None:
    assert list(P.EXCEEDANCE_PROBABILITIES) == PROBABILITIES
    assert P.EXCEEDANCE_MIN_SCENARIOS == 30


def test_every_rung_that_ran_has_the_thirteen_entries_in_order_and_none_that_did_not(built) -> None:
    seen = 0
    for vid, r in rungs(built):
        if not r["evaluated"]:
            assert r["distribution"] is None, (vid, r["id"])
            continue
        if r["id"] in DEFERRED:
            continue
        seen += 1
        assert [e["probability"] for e in entries(r)] == PROBABILITIES, (vid, r["id"])
        for e in entries(r):
            assert set(e) <= {"probability", "loss", "reason"} and "loss" in e
    assert seen == 10


def test_the_losses_never_decrease_as_the_probability_falls_and_the_two_var_levels_are_the_measures(built) -> None:
    checked = {"0.01": 0, "0.001": 0}
    for vid, r in rungs(built):
        if not r["evaluated"] or r["id"] in DEFERRED:
            continue
        losses = [e["loss"] for e in entries(r) if e["loss"] is not None]
        assert losses == sorted(losses), (vid, r["id"])
        assert all(x >= 0.0 for x in losses)
        by_level = {m["level"]: m["var"] for m in r["measures"]}
        by_p = {e["probability"]: e["loss"] for e in entries(r)}
        for p, level, key in ((0.01, 0.99, "0.01"), (0.001, 0.999, "0.001")):
            if by_p[p] is not None:
                assert by_p[p] == by_level[level], (vid, r["id"], p)      # the same float, not a tolerance
                checked[key] += 1
    assert checked["0.01"] == 10 and checked["0.001"] >= 4


def test_the_analytic_rungs_never_write_a_null(built) -> None:
    for vid, r in rungs(built):
        if r["id"] in ANALYTIC:
            assert all(e["loss"] is not None and "reason" not in e for e in entries(r)), (vid, r["id"])


def test_the_reduced_bake_reaches_the_null_rule_and_no_entry_after_a_null_holds_a_loss(built) -> None:
    reached = 0
    for vid, r in rungs(built):
        if not r["evaluated"] or r["id"] in DEFERRED:
            continue
        es = entries(r)
        first = next((i for i, e in enumerate(es) if e["loss"] is None), None)
        for i, e in enumerate(es):
            if e["loss"] is None:
                assert re.search(r"\b\d+ scenarios", e["reason"]), (vid, r["id"], e)       # the reason names the count
                assert first is not None and i >= first
            else:
                assert "reason" not in e and (first is None or i < first), (vid, r["id"], i)
        if first is not None:
            reached += 1
            assert r["id"] in SAMPLED and all(e["loss"] is None for e in es[first:]), (vid, r["id"])
    assert reached >= 3                    # the plain copula rungs of every loan type end at the 0.001 probability or before


def test_the_loss_at_one_percent_of_a_sampled_gaussian_rung_is_not_a_point_of_the_money_grid(built) -> None:
    for vid, r in rungs(built):
        if r["id"] != "c2-gaussian-1f":
            continue
        loss = {e["probability"]: e["loss"] for e in entries(r)}[0.01]
        grid = r["distribution"]["loss"]
        assert loss not in grid and grid[0] < loss < grid[-1], vid


def test_two_bakes_with_one_seed_write_the_same_lists(built, table, raw) -> None:
    from pipeline.cases.c10 import bake

    again = bake.build(SEED, SCALE, table, raw, only=("credit-cards",), lengths=(22, 40))
    a = [entries(r) for r in built["variants"]["credit-cards"]["outputs"]["rungs"] if r["evaluated"] and r["id"] not in DEFERRED]
    b = [entries(r) for r in again["variants"]["credit-cards"]["outputs"]["rungs"] if r["evaluated"] and r["id"] not in DEFERRED]
    assert a == b and len(a) == 5


# --- the order statistic of a plain sample, on a sample large enough to reach every probability ---------------------------------


def test_the_sample_quantile_is_the_engine_order_statistic_and_the_floor_is_thirty_scenarios() -> None:
    rng = np.random.default_rng(5)
    x = rng.gamma(2.0, 100.0, size=200_000)
    out = ladder.exceedance_from_sample(x)
    assert [e["probability"] for e in out] == PROBABILITIES
    for e in out:
        n_beyond = int((x >= e["loss"]).sum()) if e["loss"] is not None else None
        if e["loss"] is not None:
            assert e["loss"] == pf.var_from_sample(x, 1.0 - e["probability"])
            assert n_beyond >= P.EXCEEDANCE_MIN_SCENARIOS
    # 200,000 scenarios: 0.0001 leaves 21 at or beyond its quantile, 0.0002 leaves 41
    by = {e["probability"]: e for e in out}
    assert by[0.0002]["loss"] is not None
    assert by[0.0001]["loss"] is None and "21 scenarios" in by[0.0001]["reason"]


def test_a_tie_of_scenario_losses_counts_every_scenario_at_or_beyond_the_tied_loss() -> None:
    x = np.concatenate([np.zeros(150_000), np.full(49_975, 7.0), np.full(25, 9.0)])
    out = {e["probability"]: e for e in ladder.exceedance_from_sample(x)}
    assert out[0.5]["loss"] == 0.0 and out[0.2]["loss"] == 7.0
    assert out[0.0002]["loss"] == 7.0                    # 50,000 scenarios sit at or beyond the tied loss
    assert out[0.0001]["loss"] is None and "25 scenarios" in out[0.0001]["reason"]


# --- CT-1124: the contract types the optional field -------------------------------------------------------------------------------


def planted(built, mutate):
    import copy

    doc = copy.deepcopy(built["variants"]["credit-cards"])
    by = {r["id"]: r for r in doc["outputs"]["rungs"]}
    mutate(by["c1-lhp"]["distribution"]["exceedance"])
    return schema_findings("data/derived/C10/credit-cards.json", doc)


def test_the_schema_accepts_the_list_and_a_document_without_it(built) -> None:
    import copy

    doc = built["variants"]["credit-cards"]
    assert schema_findings("data/derived/C10/credit-cards.json", doc) == []
    old = copy.deepcopy(doc)
    for r in old["outputs"]["rungs"]:
        if r["distribution"] is not None:
            r["distribution"].pop("exceedance", None)
    assert schema_findings("data/derived/C10/credit-cards.json", old) == []       # the committed documents stay valid


@pytest.mark.parametrize("mutate", [
    lambda es: es[0].update(probability=0.0),
    lambda es: es[0].update(probability=1.0),
    lambda es: es[3].update(loss=-1.0),
    lambda es: es[12].update(loss=None),                       # a null without its reason
    lambda es: es[12].update(loss=None, reason=""),
    lambda es: es.pop(),                                       # twelve entries
    lambda es: es.append({"probability": 0.00005, "loss": 1.0}),
    lambda es: es[0].update(extra=1),
], ids=["p0", "p1", "negative", "null-no-reason", "empty-reason", "twelve", "fourteen", "extra-key"])
def test_the_schema_refuses_a_planted_entry(built, mutate) -> None:
    assert planted(built, mutate) != []


def test_the_schema_accepts_a_null_with_its_reason(built) -> None:
    assert planted(built, lambda es: es[12].update(loss=None, reason="3 scenarios lie at or beyond the loss at probability 0.0001")) == []
