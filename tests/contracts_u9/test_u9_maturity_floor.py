"""The SA-CCR maturity factor of an unmargined transaction floors the remaining maturity at ten business days (CRE52.48).

The engine did not hold the floor until riskvalidation 1.5.1 (its issue 70): below 0.04 years it returned ``sqrt(M)``, half the rule's
factor at 0.01 years. The product's semantic checker (``tests/contracts_u9/semantics.py``), which recomputes every committed SA-CCR
term without the engine, is held here against the rule and against the pinned engine, below, at and above the floor.
"""
from __future__ import annotations

import math

import pytest
from riskvalidation.regulatory import sa_ccr

import semantics as sm

FLOOR_YEARS = 10 / 250


@pytest.mark.parametrize("maturity", [0.0, 0.01, 0.02, FLOOR_YEARS])
def test_below_and_at_the_floor_the_factor_is_the_one_of_the_floor(maturity: float) -> None:
    assert sm.maturity_factor(maturity, None) == pytest.approx(math.sqrt(FLOOR_YEARS), abs=1e-15)
    assert sm.maturity_factor(maturity, None) == pytest.approx(0.2, abs=1e-15)


@pytest.mark.parametrize("maturity", [FLOOR_YEARS + 1e-9, 0.05, 0.25, 0.5, 0.999, 1.0, 5.0, 30.0])
def test_above_the_floor_the_factor_is_what_it_was(maturity: float) -> None:
    assert sm.maturity_factor(maturity, None) == math.sqrt(min(maturity, 1.0))


@pytest.mark.parametrize("maturity", [0.0, 0.01, FLOOR_YEARS, 0.05, 0.25, 0.5, 1.0, 5.0])
def test_the_checker_and_the_pinned_engine_agree_on_both_sides_of_the_floor(maturity: float) -> None:
    assert sm.maturity_factor(maturity, None) == pytest.approx(sa_ccr.maturity_factor(maturity), abs=1e-15)


@pytest.mark.parametrize("mpor", [1, 5, 10, 14, 20, 60])
def test_the_margined_factor_has_no_maturity_floor(mpor: int) -> None:
    for maturity in (0.01, 0.25, 7.0):
        assert sm.maturity_factor(maturity, mpor) == 1.5 * math.sqrt(mpor / 250.0)
        assert sm.maturity_factor(maturity, mpor) == pytest.approx(sa_ccr.maturity_factor(maturity, mpor), abs=1e-15)


def test_the_floor_doubles_the_factor_the_earlier_formula_gave_at_one_hundredth_of_a_year() -> None:
    assert sm.maturity_factor(0.01, None) == pytest.approx(2 * math.sqrt(0.01), abs=1e-15)


def test_adversarial_a_checker_without_the_floor_disagrees_with_the_pinned_engine_below_it() -> None:
    """Planted: the formula before the floor. The agreement the tests above hold breaks below ten business days and nowhere above."""
    def before(maturity: float) -> float:
        return math.sqrt(min(maturity, 1.0))

    def differs(maturity: float) -> bool:
        return abs(before(maturity) - sa_ccr.maturity_factor(maturity)) > 1e-12

    assert [m for m in (0.0, 0.01, 0.02) if differs(m)] == [0.0, 0.01, 0.02]
    assert [m for m in (FLOOR_YEARS, 0.05, 0.25, 1.0, 5.0) if differs(m)] == []
