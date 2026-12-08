"""K-9 on C06: the incurred-loss allowance (IAS 39), the comparator of the expected-credit-loss engine, on the same book.

``outputs.incurred_loss`` carries the allowance of the performing accounts (EAD x LGD x the PD of the rung's own term structure over
the loss emergence period, the macro held at the last observed quarter: no scenario, no lifetime horizon), the charge-offs of the
window (the amounts the roll-forward writes off, Stage 3), and the expected-credit-loss lines beside them. The allowance is checked
against an independent recomputation through the engine's term structure, against the roll-forward's own write-off line, and for
what the rule must not depend on (the scenario weights)."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np
import pytest
from riskvalidation.provisions import ecl as rv_ecl
from riskvalidation.provisions import term_structure as rv_ts

from pipeline.cases.c06 import incurred as inc
from pipeline.cases.c06.run import CAP_Q, CONVENTION, PERIOD_MONTHS

DERIVED = Path(__file__).resolve().parents[2] / "data" / "derived" / "C06"
KEYS = {"rule", "emergence", "macro", "currency", "lines", "defaulted", "comparison"}


def _block(variant) -> dict:
    return variant.document["outputs"]["incurred_loss"]


def _line(block: dict, months: int) -> dict:
    return next(r for r in block["lines"] if r["emergence_months"] == months)


def _independent(run, loans, months: int) -> float:
    """The allowance by a second route: the hazard of each horizon group under the last observed macro, the engine's term structure and
    its ``ecl_scenario`` over the emergence period."""
    model = run.ladder.dth
    lp = model.lp_strata()
    age_q = run.age_m // PERIOD_MONTHS
    age_eff = model.age_effect(int(age_q.max()) + CAP_Q + 1)
    last = run.history.at(run.history.last)
    from pipeline.cases.c06.panel import balance_fraction

    total = 0.0
    for h_q in np.unique(run.horizon_q):
        m = np.flatnonzero(run.horizon_q == h_q)
        mon = PERIOD_MONTHS * np.arange(1, h_q + 1)
        lag = np.repeat(last[None, :], h_q, axis=0)
        hz = model.hazard_path(run.stratum[m], age_q[m], lag, lp=lp, age_eff=age_eff)
        ts = rv_ts.from_hazard(hz, mon)
        steps = run.age_m[m, None] + PERIOD_MONTHS * np.arange(0, h_q)[None, :]
        i = run.idx[m]
        ead_t = loans.amount[i][:, None] * balance_fraction(steps, loans.term[i][:, None], run.eir[m, None], loans.revolver[i][:, None])
        total += float(rv_ecl.ecl_scenario(ts.marginal, run.lgd[m], ead_t, run.eir[m], mon, int(min(months, mon[-1])), CONVENTION).sum())
    return total


def test_the_block_names_the_rule_its_paragraphs_and_the_emergence_period(variant) -> None:
    b = _block(variant)
    assert set(b) == KEYS
    assert b["rule"]["label"]["en"] == "Incurred-loss allowance (IAS 39)"
    assert b["rule"]["label"]["es"]
    assert {"IAS 39.58-59", "IAS 39.63-64", "IAS 39.AG84-AG92"} <= set(b["rule"]["paragraphs"])
    assert b["emergence"] == {"base_months": 12, "sensitivity_months": 6, "declared": True}
    assert [r["role"] for r in b["lines"]] == ["base", "sensitivity"]
    assert [r["emergence_months"] for r in b["lines"]] == [12, 6]
    assert "no scenario" in b["macro"]["en"] and b["macro"]["es"]


def test_the_allowance_is_positive_and_grows_with_the_emergence_period(variant) -> None:
    b = _block(variant)
    base, sens = _line(b, 12), _line(b, 6)
    assert 0 < sens["allowance"] < base["allowance"]
    gca = float(variant.run.gca.sum())
    for r in (base, sens):
        assert r["accounts"] == variant.run.a
        assert r["coverage"] == pytest.approx(r["allowance"] / gca, rel=1e-9)


def test_the_allowance_is_the_engines_term_structure_under_the_last_observed_macro(variant, tables) -> None:
    b = _block(variant)
    for months in (12, 6):
        assert _line(b, months)["allowance"] == pytest.approx(_independent(variant.run, tables["loans"], months), rel=1e-6)


def test_the_allowance_does_not_read_the_scenarios(variant, tables) -> None:
    """No forward-looking scenario enters: weights and paths of the scenarios change, the allowance does not."""
    run = variant.run
    other = dataclasses.replace(run, weights=np.array([0.1, 0.1, 0.8]), paths={k: v + 5.0 for k, v in run.paths.items()})
    a, b = inc.performing_allowance(tables["loans"], run, 12), inc.performing_allowance(tables["loans"], other, 12)
    assert np.array_equal(a, b)


def test_no_lifetime_horizon_enters_the_allowance(variant, tables) -> None:
    """An account's allowance cannot exceed its allowance over the whole life: the emergence period cuts the horizon, the life does not extend it."""
    run = variant.run
    loans = tables["loans"]
    short, base = inc.performing_allowance(loans, run, 6), inc.performing_allowance(loans, run, 12)
    long = inc.performing_allowance(loans, run, 120)
    assert np.all(short <= base + 1e-9) and np.all(base <= long + 1e-9)
    assert long.sum() > base.sum()


def test_the_charge_offs_of_the_window_are_the_roll_forwards_write_off(variant) -> None:
    d = _block(variant)["defaulted"]
    written = [r for r in variant.document["outputs"]["waterfall"]["lines"] if r["id"] == "write-off"][0]["amount"]
    assert d["amount"] == pytest.approx(-written, rel=1e-9)
    assert d["accounts"] >= 0 and d["basis"]["en"] and d["basis"]["es"]
    assert d["from_date"] < d["to_date"]


def test_the_comparison_lines_are_the_expected_credit_loss_of_the_same_book(variant) -> None:
    c = _block(variant)["comparison"]
    run = variant.run
    assert c["ecl_12_month"] == pytest.approx(float(run.weighted(run.ecl12).sum()), rel=1e-9)
    assert c["ecl_lifetime"] == pytest.approx(float(run.weighted(run.ecl_life).sum()), rel=1e-9)
    stage = {r["stage"]: r["ecl"] for r in variant.document["outputs"]["stage_summary"]["rows"]}
    assert c["ecl_staged"] == pytest.approx(sum(stage.values()), rel=1e-9)
    base = _line(_block(variant), 12)["allowance"]
    assert c["incurred_to_12_month"] == pytest.approx(base / c["ecl_12_month"], rel=1e-9)
    assert c["incurred_to_staged"] == pytest.approx(base / c["ecl_staged"], rel=1e-9)
    assert c["incurred_to_lifetime"] == pytest.approx(base / c["ecl_lifetime"], rel=1e-9)


def test_an_emergence_period_that_is_not_a_whole_number_of_periods_is_refused(variant, tables) -> None:
    for bad in (0, -3, 4, 7):
        with pytest.raises(ValueError, match="emergence"):
            inc.performing_allowance(tables["loans"], variant.run, bad)


def test_the_result_is_plain_json(variant) -> None:
    b = _block(variant)
    assert json.loads(json.dumps(b)) == b


# ---------------------------------------------------------------------------------------------------------------------
# the committed documents


def test_every_committed_reporting_date_carries_the_block() -> None:
    files = sorted(DERIVED.glob("rd-*.json"))
    assert len(files) == 6
    for path in files:
        b = json.loads(path.read_text(encoding="utf-8"))["outputs"]["incurred_loss"]
        assert set(b) == KEYS, path.name
        base, sens = _line(b, 12), _line(b, 6)
        assert 0 < sens["allowance"] < base["allowance"], path.name
        assert b["comparison"]["ecl_lifetime"] >= b["comparison"]["ecl_12_month"] > 0, path.name
