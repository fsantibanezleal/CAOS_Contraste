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
TAIL_ONLY = ("c5-granularity", "c6-is-gaussian")       # their two VaR levels lie in the tail the method resolves: always present


def rungs(built):
    for lt in P.LOAN_TYPES:
        doc = built["variants"].get(lt["id"])
        if doc is not None:
            for r in doc["outputs"]["rungs"]:
                yield lt["id"], r


def entries(r):
    return r["distribution"]["exceedance"]


def shape_findings(es) -> list[str]:
    """CT-1123: leading nulls, then one or more losses, then trailing nulls, each null with its reason, no null between two losses."""
    bad = []
    at = [i for i, e in enumerate(es) if e["loss"] is not None]
    if not at:
        return ["no loss at all"]
    for i, e in enumerate(es):
        if e["loss"] is None and not e.get("reason"):
            bad.append(f"entry {i}: a null without its reason")
        if at[0] < i < at[-1] and e["loss"] is None:
            bad.append(f"entry {i}: a null between two losses")
        if e["loss"] is not None and "reason" in e:
            bad.append(f"entry {i}: a loss with a reason")
    return bad


def test_the_constants_state_the_thirteen_probabilities_and_the_floor() -> None:
    assert list(P.EXCEEDANCE_PROBABILITIES) == PROBABILITIES
    assert P.EXCEEDANCE_MIN_SCENARIOS == 30


def test_every_rung_that_ran_has_the_thirteen_entries_in_order_and_none_that_did_not(built) -> None:
    seen = 0
    for vid, r in rungs(built):
        if not r["evaluated"]:
            assert r["distribution"] is None, (vid, r["id"])
            continue
        seen += 1
        assert [e["probability"] for e in entries(r)] == PROBABILITIES, (vid, r["id"])
        for e in entries(r):
            assert set(e) <= {"probability", "loss", "reason"} and "loss" in e
    assert seen == 14


def test_the_losses_never_decrease_as_the_probability_falls_and_the_two_var_levels_are_the_measures(built) -> None:
    checked = {"0.01": 0, "0.001": 0}
    for vid, r in rungs(built):
        if not r["evaluated"]:
            continue
        losses = [e["loss"] for e in entries(r) if e["loss"] is not None]
        assert losses == sorted(losses), (vid, r["id"])
        assert all(x >= 0.0 for x in losses)
        by_level = {m["level"]: m["var"] for m in r["measures"]}
        by_p = {e["probability"]: e["loss"] for e in entries(r)}
        for p, level, key in ((0.01, 0.99, "0.01"), (0.001, 0.999, "0.001")):
            if r["id"] in TAIL_ONLY:
                assert by_p[p] is not None, (vid, r["id"], p)        # the list must show what the rung's own measures state
            if by_p[p] is not None:
                assert by_p[p] == by_level[level], (vid, r["id"], p)      # the same float, not a tolerance
                checked[key] += 1
    assert checked["0.01"] == 14 and checked["0.001"] >= 8


def test_the_analytic_rungs_never_write_a_null(built) -> None:
    for vid, r in rungs(built):
        if r["id"] in ANALYTIC:
            assert all(e["loss"] is not None and "reason" not in e for e in entries(r)), (vid, r["id"])


def test_every_list_has_leading_nulls_then_losses_then_trailing_nulls_each_null_with_its_kind_of_reason(built) -> None:
    trailing = leading_c5 = leading_c6 = 0
    for vid, r in rungs(built):
        if not r["evaluated"]:
            continue
        es = entries(r)
        assert shape_findings(es) == [], (vid, r["id"])
        first = next(i for i, e in enumerate(es) if e["loss"] is not None)
        last = max(i for i, e in enumerate(es) if e["loss"] is not None)
        for i, e in enumerate(es):
            if e["loss"] is not None:
                continue
            if i < first:
                if r["id"] == "c5-granularity":
                    leading_c5 += 1
                    assert "expansion at tail levels" in e["reason"] and "negative" in e["reason"], e
                else:
                    assert r["id"] == "c6-is-gaussian", (vid, r["id"])
                    leading_c6 += 1
                    assert re.search(r"weights carry 0\.\d{4} of the scenario count", e["reason"]), e
            else:
                trailing += 1
                assert i > last and re.search(r"\b\d+ scenarios", e["reason"]), (vid, r["id"], e)    # the trailing reason names the count
    assert trailing >= 3 and leading_c6 >= 1 and leading_c5 >= 1      # the reduced bake reaches all three kinds of null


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
    a = [entries(r) for r in built["variants"]["credit-cards"]["outputs"]["rungs"] if r["evaluated"]]
    b = [entries(r) for r in again["variants"]["credit-cards"]["outputs"]["rungs"] if r["evaluated"]]
    assert a == b and len(a) == 7


# --- the planted defects of the shape rule and the two rungs whose body is not resolved ------------------------------------------


def loss(x, p=0.1):
    return {"probability": p, "loss": x}


def null(why="a reason", p=0.1):
    return {"probability": p, "loss": None, **({"reason": why} if why else {})}


def test_the_shape_rule_finds_a_null_between_two_losses_a_null_without_reason_and_a_list_without_a_loss() -> None:
    assert shape_findings([null(), loss(1.0), loss(2.0), null()]) == []
    assert any("between" in f for f in shape_findings([loss(1.0), null(), loss(2.0)]))
    assert any("without its reason" in f for f in shape_findings([null(None), loss(1.0)]))
    assert shape_findings([null(), null()]) == ["no loss at all"]


def test_a_loss_that_decreases_as_the_probability_falls_is_an_error_of_the_bake() -> None:
    with pytest.raises(ladder.LadderError):
        ladder.exceedance_entries([5.0, 4.0, *[6.0] * 11])


def test_a_sample_too_small_for_the_floor_at_every_probability_has_no_list() -> None:
    assert ladder.exceedance_from_sample(np.arange(40.0)) is None


def adjust_of(neg_until: float):
    return lambda q: -1e12 if q <= neg_until else 1.0e3


def test_the_granularity_list_is_null_where_the_adjusted_loss_is_negative_never_clamped() -> None:
    total, pd, rho = 100e6, 0.03, 0.12
    out = ladder.exceedance_from_granularity(total, pd, rho, adjust_of(0.8))
    lhp = pf.lhp_measures(total, P.LGD, pd, rho, P.EXCEEDANCE_LEVELS)
    for e, m in zip(out, lhp, strict=True):
        if m.level <= 0.8:
            assert e["loss"] is None and "expansion at tail levels" in e["reason"] and "negative" in e["reason"], e
        else:
            assert e["loss"] == m.var + 1.0e3 and e["loss"] > 0.0, e         # LHP quantile plus the adjustment, as the VaR is built
    assert shape_findings(out) == []
    assert out[5]["loss"] is not None and out[8]["loss"] is not None


def test_a_granularity_list_without_the_tail_levels_stops_the_bake() -> None:
    with pytest.raises(ladder.LadderError):
        ladder.exceedance_from_granularity(100e6, 0.03, 0.12, adjust_of(0.9995))


def weighted(mass: float):
    from riskvalidation.portfolio import importance

    rng = np.random.default_rng(3)
    n = 20_000
    return importance.ImportanceResult(losses=rng.gamma(2.0, 100.0, size=n), weights=np.full(n, mass), factor_shift=np.zeros(1),
                                       n_scenarios=n, seed=0, chunk_scenarios=1000)


def test_the_importance_list_is_null_above_the_weight_mass_and_the_engine_is_not_asked_there(monkeypatch) -> None:
    from riskvalidation.portfolio import importance

    asked: list[float] = []
    real = importance.weighted_var_es

    def spy(res, q):
        asked.append(q)
        return real(res, q)

    monkeypatch.setattr(ladder.importance, "weighted_var_es", spy)
    res = weighted(0.25)
    out = ladder.exceedance_from_weighted(res)
    assert [e["probability"] for e in out] == PROBABILITIES
    assert out[0]["loss"] is None and "weights carry 0.2500 of the scenario count" in out[0]["reason"]
    assert out[1]["loss"] is not None                                    # 0.2 is below the mass of 0.25
    assert all(1.0 - q <= 0.25 for q in asked) and len(asked) == 12      # never a level the engine refuses
    assert out[1]["loss"] == real(res, P.EXCEEDANCE_LEVELS[1])[0]
    # constant weights of 0.25: the tail mass p holds 4 p S scenarios, 8 at the last probability, below the floor of 30
    assert out[-1]["loss"] is None and re.search(r"\b\d+ scenarios", out[-1]["reason"])
    assert shape_findings(out) == []


def test_an_importance_list_whose_tail_levels_are_null_stops_the_bake() -> None:
    with pytest.raises(ladder.LadderError):
        ladder.exceedance_from_weighted(weighted(0.005))       # the mass reaches 0.005 only: the 0.01 level has no quantile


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


def test_the_schema_accepts_the_list_and_refuses_a_document_without_it(built) -> None:
    import copy

    doc = built["variants"]["credit-cards"]
    assert schema_findings("data/derived/C10/credit-cards.json", doc) == []
    old = copy.deepcopy(doc)
    for r in old["outputs"]["rungs"]:
        if r["distribution"] is not None:
            r["distribution"].pop("exceedance", None)
    # c10-outputs 3.0.0 (the major step, E13-C10b) makes the list required: a document without it no longer validates
    assert schema_findings("data/derived/C10/credit-cards.json", old) != []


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
