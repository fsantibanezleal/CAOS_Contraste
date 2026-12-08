"""Guard: the goldens and the refusals of the `stress.panel_quantile` sections of `engine-stress-api` 2.2.0 are the pinned engine's (1.03.001).

The panel of the page (``default_rng(11)``, 6 entities of 12 periods) is rebuilt here, each golden the page shows is the value the engine returns, and each
refusal the Invariants lines state is raised with its text. The committed page is the control: a golden changed in its last digit is found.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pytest

pytest.importorskip("riskvalidation")

from riskvalidation.stress import panel_quantile as pq  # noqa: E402

PAGE = Path(__file__).resolve().parents[2] / "docs" / "contracts" / "engine" / "stress-api.md"
TAUS = (0.25, 0.5, 0.75)


def panel() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    rng = np.random.default_rng(11)
    n, t = 6, 12
    entity = np.repeat(np.arange(n), t)
    x1 = rng.standard_normal(n * t)
    alpha = np.linspace(-0.5, 0.5, n)
    y = alpha[entity] + 0.8 * x1 + 0.3 * rng.standard_normal(n * t)
    return y, np.column_stack([np.ones(n * t), x1]), entity


Y, X, E = panel()
FIT = pq.fit_panel_quantile(Y, X, E, TAUS)
BOOT = pq.panel_quantile_bootstrap(Y, X, E, TAUS, n_boot=20, seed=3)
PROJ = pq.project_panel_quantiles(FIT, np.array([[1.0, 0.0], [1.0, 1.0]]), bootstrap=BOOT)

GOLDENS = [
    ("12.000000", FIT.T), ("0.500000", FIT.n_over_t), ("3.000000", FIT.n2_over_t), ("0.000000", abs(FIT.alpha.sum())),
    ("-0.448630", FIT.alpha[0]), ("0.775890", FIT.gamma[1]), ("0.788748", FIT.coef[0, 1]), ("0.760382", FIT.coef[1, 1]), ("0.744502", FIT.coef[2, 1]),
    ("0.639488", BOOT.lower[1, 1]), ("0.842949", BOOT.upper[1, 1]),
    ("-0.631767", PROJ.quantiles[0, 0, 0]), ("-0.400620", PROJ.quantiles[0, 0, 1]), ("-0.234950", PROJ.quantiles[0, 0, 2]),
    ("-0.530204", PROJ.lower[0, 0, 1]), ("-0.268422", PROJ.upper[0, 0, 1]),
]


def section(name: str) -> str:
    text = PAGE.read_text(encoding="utf-8")
    head = f"### `riskvalidation.stress.panel_quantile.{name}`"
    return text.split(head, 1)[1].split("\n### ", 1)[0].split("\n## ", 1)[0]


@pytest.mark.parametrize("shown,value", GOLDENS, ids=[g[0] for g in GOLDENS])
def test_a_golden_the_page_shows_is_the_engines_value(shown: str, value: float) -> None:
    goldens = " ".join(section(n) for n in ("fit_panel_quantile", "panel_quantile_bootstrap", "project_panel_quantiles"))
    assert shown in goldens, shown
    assert f"{value:.6f}" == shown or abs(value - float(shown)) < 5e-7


def test_the_counts_and_the_shapes_the_page_states() -> None:
    assert (FIT.n, FIT.n_obs, FIT.wide_panel, FIT.converged, FIT.lam, FIT.weights) == (6, 72, False, True, None, None)
    assert np.isnan(FIT.gamma[0]) and BOOT.coef_draws.shape == (20, 3, 2) and BOOT.alpha_draws is None and not BOOT.heuristic
    assert PROJ.quantiles.shape == (6, 2, 3) and PROJ.crossings == 0
    assert BOOT.label in section("panel_quantile_bootstrap")


REFUSALS = [
    ("fit_panel_quantile", lambda: pq.fit_panel_quantile(Y, X, E, [0.5, 1.0]), "taus must be a non-empty vector with each tau in (0, 1)"),
    ("fit_panel_quantile", lambda: pq.fit_panel_quantile(Y, X, E, [0.5, 0.5]), "taus must be distinct"),
    ("fit_panel_quantile", lambda: pq.fit_panel_quantile(Y[:5], X, E, TAUS), "must agree"),
    ("fit_panel_quantile", lambda: pq.fit_panel_quantile(Y, X, E, TAUS, method="x"), "method must be one of ('two_step', 'penalized'), got 'x'"),
    ("fit_panel_quantile", lambda: pq.fit_panel_quantile(Y, X, E, TAUS, method="penalized", lam=-1.0), "lam must be a finite number of 0 or more"),
    ("fit_panel_quantile", lambda: pq.fit_panel_quantile(Y, np.column_stack([X, X[:, 1]]), E, TAUS), "x does not have full column rank"),
    ("fit_panel_quantile", lambda: pq.fit_panel_quantile(Y[:61], X[:61], E[:61] + (np.arange(61) == 60) * 9, TAUS),
     "the two-step estimator needs at least 2 periods for every entity"),
    ("panel_quantile_bootstrap", lambda: pq.panel_quantile_bootstrap(Y, X, E, TAUS, scheme="x"), "scheme must be one of ('entity', 'stationary'), got 'x'"),
    ("panel_quantile_bootstrap", lambda: pq.panel_quantile_bootstrap(Y, X, E, TAUS, n_boot=0), "n_boot must be a positive integer, got 0"),
    ("panel_quantile_bootstrap", lambda: pq.panel_quantile_bootstrap(Y, X, E, TAUS, mean_block=0.5), "mean_block must be a number of 1 or more, got 0.5"),
    ("panel_quantile_bootstrap", lambda: pq.panel_quantile_bootstrap(Y, X, E, TAUS, level=1.0), "level must lie in (0, 1), got 1.0"),
    ("panel_quantile_bootstrap", lambda: pq.panel_quantile_bootstrap(Y, X, E, TAUS, time=np.arange(5)), "time must have one period per row"),
    ("project_panel_quantiles", lambda: pq.project_panel_quantiles(FIT, np.ones((2, 3))), "x_future must have 2 columns"),
    ("project_panel_quantiles", lambda: pq.project_panel_quantiles(FIT, np.ones((4, 2, 2))), "x_future must hold one path per entity (6), got 4"),
    ("project_panel_quantiles", lambda: pq.project_panel_quantiles(FIT, np.full((2, 2), np.nan)), "x_future contains non-finite values"),
    ("project_panel_quantiles", lambda: pq.project_panel_quantiles(pq.fit_panel_quantile(Y, X, E, [0.5]), np.ones((2, 2)), bootstrap=BOOT),
     "bootstrap does not belong to this fit"),
]


@pytest.mark.parametrize("name,call,text", REFUSALS, ids=[f"{n}:{t[:40]}" for n, _, t in REFUSALS])
def test_each_refusal_the_invariants_line_states_is_raised_with_its_text(name: str, call, text: str) -> None:
    with pytest.raises(ValueError) as caught:
        call()
    assert text in str(caught.value)
    invariants = next(ln for ln in section(name).split("\n") if ln.startswith("- Invariants:"))
    assert re.split(r"\d", text)[0].strip()[:20] in invariants, text


def test_adversarial_a_golden_changed_in_its_last_digit_is_found() -> None:
    sec = section("fit_panel_quantile")
    assert "0.788748" in sec
    assert "0.788749" not in sec
