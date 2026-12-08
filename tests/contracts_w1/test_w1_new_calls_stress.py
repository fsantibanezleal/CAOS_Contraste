"""W1 (E1-c4, BL-154): the engine contract `engine-stress-api` at 2.1.0, the section of the Minnesota Bayesian vector autoregression.

The page `docs/contracts/engine/stress-api.md` gains `riskvalidation.stress.scenario_models.bvar_posterior` and its record `BvarPosterior`, which the C18 stress
rungs (`data-pipeline/pipeline/cases/c18/stress_rungs.py`, `bvar_backcast`) call and read (`dof`, `n_rows`, `n_dummy` and `var_fit()`). These tests hold the new
sections from this side of the boundary, through the pinned engine (riskvalidation 1.5.1):

* the name the pipeline uses (the scan of the coverage guard, re-measured here) has a section with its signature, its Units, Invariants and Golden lines, and
  the record the pipeline reads has a section with its fields in order;
* every golden of the page recomputes through the pinned engine (the inputs and the seed are written here, the value shown on the page is the one the engine
  returns, never copied); the posterior is also recomputed by the dummy observations of Banbura, Giannone and Reichlin (2008, equations (5) to (7) and (9))
  stacked and solved here with `numpy.linalg.lstsq`, and its two limits (the OLS fit as the tightness grows, the prior mean as it falls) are measured;
* every refusal an Invariants line states is raised, with the exception type and the text the code raises;
* an adversarial case per kind: a section removed from a copy of the page, a golden changed in its last digit, a refusal that does not raise, a standing word
  and a line pointer: each is found, and the committed page is the control.
"""
from __future__ import annotations

import dataclasses
import inspect
import re
from pathlib import Path
from typing import Callable

import numpy as np
import pytest

pytest.importorskip("riskvalidation")

import engine_pages  # noqa: E402
import test_engine_pages_cover_pipeline_calls as cover  # noqa: E402
import w1_pages as W  # noqa: E402

from riskvalidation.stress import scenario_models as sm  # noqa: E402

PAGE = W.page("stress-api.md")
CONTRACT = "engine-stress-api"
THIS = Path(__file__).name
SM = "riskvalidation.stress.scenario_models"

FUNCTIONS = (f"{SM}.bvar_posterior",)
RECORDS = (f"{SM}.BvarPosterior",)
MEASURED = FUNCTIONS

# --- the inputs --------------------------------------------------------------------------------------------------------------------


def series() -> np.ndarray:
    """40 rows of a two-variable VAR(1) with A = [[0.5, 0], [0.2, 0.8]] and shocks of standard deviation 0.1, from zero (`default_rng(5)`)."""
    rng = np.random.default_rng(5)
    a = np.array([[0.5, 0.0], [0.2, 0.8]])
    y = np.zeros((40, 2))
    for t in range(1, 40):
        y[t] = a @ y[t - 1] + 0.1 * rng.standard_normal(2)
    return y


Y = series()
POST = sm.bvar_posterior(Y, 1, 0.2)
POST_SUM = sm.bvar_posterior(Y, 1, 0.2, delta=[0.0, 1.0], sum_coef_tau=2.0)
POST_P2 = sm.bvar_posterior(Y, 2, 0.5)


def G(name: str, shown: str, call: Callable[[], object]) -> tuple[str, str, Callable[[], object]]:
    return name, shown, call


NUMERIC = [
    G(f"{SM}.bvar_posterior", "39.000000", lambda: POST.n_rows),
    G(f"{SM}.bvar_posterior", "5.000000", lambda: POST.n_dummy),
    G(f"{SM}.bvar_posterior", "43.000000", lambda: POST.dof),
    G(f"{SM}.bvar_posterior", "0.780015", lambda: POST.b_mean[0, 0]),
    G(f"{SM}.bvar_posterior", "0.778872", lambda: POST.b_mean[1, 1]),
    G(f"{SM}.bvar_posterior", "-0.016171", lambda: POST.b_mean[2, 0]),
    G(f"{SM}.bvar_posterior", "0.343965", lambda: POST.scale[0, 0]),
    G(f"{SM}.bvar_posterior", "0.094071", lambda: POST.sigma_scale[0]),
    G(f"{SM}.BvarPosterior", "0.008599", lambda: POST.var_fit().sigma[0, 0]),
    G(f"{SM}.bvar_posterior", "7.000000", lambda: POST_SUM.n_dummy),
    G(f"{SM}.bvar_posterior", "45.000000", lambda: POST_SUM.dof),
    G(f"{SM}.bvar_posterior", "0.494458", lambda: POST_SUM.b_mean[0, 0]),
    G(f"{SM}.bvar_posterior", "-0.008227", lambda: POST_SUM.mu[0]),
    G(f"{SM}.bvar_posterior", "42.000000", lambda: POST_P2.dof),
    G(f"{SM}.BvarPosterior", "0.699282", lambda: sm.bvar_posterior(Y, 1, 1e9).var_fit().coefficients[0][0, 0]),
    G(f"{SM}.BvarPosterior", "0.300000", lambda: sm.bvar_posterior(Y, 1, 1e-6, delta=[0.3, 0.9]).var_fit().coefficients[0][0, 0]),
]
GOLDENS = NUMERIC


def numeric_of(shown: str) -> float:
    return float(re.search(r"-?\d+(?:\.\d+)?", shown).group())


def R(name: str, call: Callable[[], object], text: str) -> tuple[str, Callable[[], object], type[BaseException], str]:
    return name, call, ValueError, text


nan = float("nan")
CONSTANT = np.column_stack([np.ones(30), np.random.default_rng(1).standard_normal(30)])
BP = f"{SM}.bvar_posterior"
REFUSALS = [
    R(BP, lambda: sm.bvar_posterior(Y[:, 0], 1, 0.2), "y must be a finite (T, n) array, got shape (40,)"),
    R(BP, lambda: sm.bvar_posterior(np.where(np.arange(40)[:, None] == 3, nan, Y), 1, 0.2), "y must be a finite (T, n) array, got shape (40, 2)"),
    R(BP, lambda: sm.bvar_posterior(Y, 0, 0.2), "lags must be an integer of at least 1, got 0"),
    R(BP, lambda: sm.bvar_posterior(Y[:2], 1, 0.2), "y has T = 2 observations, fewer than lags + 2 = 3"),
    R(BP, lambda: sm.bvar_posterior(Y, 1, 0.0), "lam must be a finite number above 0, got 0.0"),
    R(BP, lambda: sm.bvar_posterior(Y, 1, nan), "lam must be a finite number above 0, got nan"),
    R(BP, lambda: sm.bvar_posterior(Y, 1, 0.2, delta=[1.0]), "delta must be a finite vector of length 2, got [1.0]"),
    R(BP, lambda: sm.bvar_posterior(Y, 1, 0.2, sum_coef_tau=0.0), "sum_coef_tau must be a finite number above 0, got 0.0"),
    R(BP, lambda: sm.bvar_posterior(Y, 1, 0.2, eps=0.0), "eps must be a finite number above 0, got 0.0"),
    R(BP, lambda: sm.bvar_posterior(Y, 1, 0.2, sigma_scale=[1.0, 0.0]), "sigma_scale must be a finite positive vector of length 2, got [1.0, 0.0]"),
    R(BP, lambda: sm.bvar_posterior(CONSTANT, 1, 0.2),
      "sigma_scale: the univariate AR(p) residual scale of a variable is zero (too few observations or a constant variable); pass sigma_scale"),
]


def page_text() -> str:
    return PAGE.read_text(encoding="utf-8")


def standing(text: str) -> list[str]:
    """The standing words of the page. The section of `fit_satellite` (not touched by this unit) says "classical standard errors", the statistical name of the
    ordinary least squares errors and not a method tier, as the report and the case page do; that one phrase is read as "ordinary" here, and any other hit,
    and any "classical" outside the phrase, is found."""
    return W.standing_findings(text.replace("classical standard errors", "ordinary standard errors"))


def findings(text: str) -> list[str]:
    return W.section_findings(text, FUNCTIONS, RECORDS)


# --- independent routes ------------------------------------------------------------------------------------------------------------

def stacked(y: np.ndarray, p: int, lam: float, delta: np.ndarray, sig: np.ndarray, eps: float = 1e-6, tau: float | None = None) -> tuple[np.ndarray, np.ndarray]:
    """The data and the dummy observations of Banbura, Giannone and Reichlin (2008), equations (5) and (9), written here from the paper: the n p rows of the
    prior on the autoregressive coefficients (J_p = diag(1, ..., p)), the n rows of the prior on the covariance, the one row of the prior on the intercept,
    and the n rows of the sum of coefficients with the sample means; X has the lags in order and then the intercept."""
    t, n = y.shape
    k = n * p + 1
    x = np.column_stack([y[p - j: t - j] for j in range(1, p + 1)] + [np.ones(t - p)])
    yy = y[p:]
    yd = np.vstack([np.diag(delta * sig) / lam, np.zeros((n * (p - 1), n)), np.diag(sig), np.zeros((1, n))])
    xd = np.vstack([
        np.hstack([np.kron(np.diag(np.arange(1.0, p + 1.0)), np.diag(sig)) / lam, np.zeros((n * p, 1))]),
        np.zeros((n, k)),
        np.hstack([np.zeros((1, n * p)), np.array([[eps]])]),
    ])
    if tau is not None:
        mu = y.mean(axis=0)
        scale = np.diag(delta * mu / tau)
        yd = np.vstack([yd, scale])
        xd = np.vstack([xd, np.hstack([np.tile(scale, (1, p)), np.zeros((n, 1))])])
    return np.vstack([x, xd]), np.vstack([yy, yd])


def ar_scale(y: np.ndarray, p: int) -> np.ndarray:
    """The residual standard deviation of a univariate AR(p) with an intercept per variable, sqrt(RSS / (T - p - (p + 1)))."""
    t, n = y.shape
    out = []
    for i in range(n):
        x = np.column_stack([y[p - j: t - j, i] for j in range(1, p + 1)] + [np.ones(t - p)])
        b = np.linalg.lstsq(x, y[p:, i], rcond=None)[0]
        r = y[p:, i] - x @ b
        out.append(np.sqrt(float(r @ r) / ((t - p) - (p + 1))))
    return np.array(out)


# --- the tests ----------------------------------------------------------------------------------------------------------------------

def test_the_name_the_pipeline_uses_has_a_section() -> None:
    used = set()
    for dotted in cover.scan(cover.pipeline_files()):
        obj = cover.resolve(dotted)
        if (inspect.isfunction(obj) or inspect.isclass(obj)) and obj.__module__ == SM and not obj.__name__.startswith("_"):
            used.add(f"{obj.__module__}.{obj.__name__}")
    secs = W.sections(page_text())
    assert [n for n in sorted(used) if n not in secs] == [], "names the pipeline uses from scenario_models that have no section"
    assert set(MEASURED) <= used, "the measured name is no longer used by the pipeline"
    for dotted in MEASURED:
        assert dotted in secs, f"{dotted}: no section"


def test_the_page_heads_its_version_and_has_a_section_per_name_with_units_invariants_and_golden() -> None:
    assert engine_pages.heading_version(PAGE, CONTRACT) == engine_pages.catalog_version(CONTRACT) == "2.2.0"
    assert findings(page_text()) == []


@pytest.mark.parametrize("dotted", FUNCTIONS + RECORDS)
def test_every_name_is_importable_from_its_defining_module(dotted: str) -> None:
    obj = cover.resolve(dotted)
    assert obj is not None and obj.__module__ == dotted.rpartition(".")[0], dotted
    assert inspect.isclass(obj) == (dotted in RECORDS)
    if dotted in RECORDS:
        assert dataclasses.is_dataclass(obj) and obj.__dataclass_params__.frozen, dotted


def test_the_record_states_its_fields_in_order_and_says_it_is_frozen() -> None:
    sec = W.sections(page_text())[f"{SM}.BvarPosterior"]
    block = re.search(rf"{W.FENCE}python\n(.*?)\n{W.FENCE}", sec, re.S).group(1)
    fields = [m.group(1) for m in re.finditer(r"^    (\w+): ", block, re.M)]
    assert fields == [f.name for f in dataclasses.fields(sm.BvarPosterior)], fields
    assert "frozen" in sec and "var_fit" in sec


@pytest.mark.parametrize("name,shown,call", NUMERIC, ids=[f"{n.rsplit('.', 1)[-1]}:{s}" for n, s, _ in NUMERIC])
def test_a_numeric_golden_of_the_page_recomputes_through_the_pinned_engine(name: str, shown: str, call: Callable[[], object]) -> None:
    value = float(call())
    d = W.decimals(shown)
    assert value == pytest.approx(numeric_of(shown), abs=0.5 * 10.0 ** -d + 1e-12), (name, shown, value)
    assert W.golden_findings(page_text(), [(name, shown, call)]) == []


def test_the_goldens_of_the_page_cover_every_function_section() -> None:
    assert {n for n, _, _ in GOLDENS} >= set(FUNCTIONS)


@pytest.mark.parametrize("name,call,exc,text", REFUSALS, ids=[f"{t[:56]}" for _, _, _, t in REFUSALS])
def test_each_refusal_the_invariants_line_states_is_raised_with_its_text(name: str, call, exc, text: str) -> None:
    stated = W.line_of(W.sections(page_text())[name], "Invariants")
    assert W.refusal_findings(call, exc, text, stated) == [], (name, text)


def test_the_posterior_is_the_one_of_the_stacked_dummy_observations_solved_apart() -> None:
    """B_tilde = (X*'X*)^-1 X*'Y* and Sigma_tilde = (Y* - X* B_tilde)'(Y* - X* B_tilde) on the data stacked with the dummies written from the paper, with the
    degrees of freedom T + T_d + 2 - k; the same with a second lag and with the sum-of-coefficients rows."""
    cases = [(Y, 1, 0.2, np.ones(2), None), (Y, 1, 0.2, np.array([0.0, 1.0]), 2.0), (Y, 2, 0.5, np.ones(2), None), (Y, 2, 0.35, np.array([1.0, 0.5]), 3.0)]
    for y, p, lam, delta, tau in cases:
        post = sm.bvar_posterior(y, p, lam, delta=list(delta), sum_coef_tau=tau)
        sig = ar_scale(y, p)
        x, target = stacked(y, p, lam, delta, sig, tau=tau)
        b = np.linalg.lstsq(x, target, rcond=None)[0]
        resid = target - x @ b
        k = y.shape[1] * p + 1
        np.testing.assert_allclose(post.sigma_scale, sig, rtol=1e-12)
        np.testing.assert_allclose(post.b_mean, b, rtol=1e-8, atol=1e-10)
        np.testing.assert_allclose(post.scale, resid.T @ resid, rtol=1e-8, atol=1e-12)
        np.testing.assert_allclose(post.xtx_inv, np.linalg.inv(x.T @ x), rtol=1e-8, atol=1e-12)
        assert post.dof == y.shape[0] - p + x.shape[0] - (y.shape[0] - p) + 2 - k
        assert (post.n_rows, post.n_dummy) == (y.shape[0] - p, x.shape[0] - (y.shape[0] - p))
        assert post.n_dummy == y.shape[1] * p + y.shape[1] + 1 + (y.shape[1] if tau is not None else 0)


def test_the_point_fit_is_the_posterior_mean_with_the_covariance_scale_over_the_mean_degrees_of_freedom() -> None:
    fit = POST.var_fit()
    n = POST.n_vars
    np.testing.assert_allclose(fit.coefficients[0], POST.b_mean[:n].T)
    np.testing.assert_allclose(fit.intercept, POST.b_mean[-1])
    np.testing.assert_allclose(fit.sigma, POST.scale / (POST.dof - n - 1.0), rtol=1e-12)
    assert np.allclose(fit.sigma, fit.sigma.T) and np.all(np.linalg.eigvalsh(fit.sigma) > 0.0)
    assert (POST.lags, POST.n_vars, POST.lam, POST.eps, POST.sum_coef_tau) == (1, 2, 0.2, 1e-6, None) and POST.mu is None
    assert POST_SUM.sum_coef_tau == 2.0 and POST_SUM.mu is not None and POST_SUM.mu.shape == (2,)
    np.testing.assert_allclose(POST_SUM.mu, Y.mean(axis=0))


def test_the_tightness_moves_the_fit_from_the_prior_mean_to_the_ols_fit() -> None:
    ols = sm.fit_var(Y, 1)
    loose = sm.bvar_posterior(Y, 1, 1e9).var_fit()
    np.testing.assert_allclose(loose.coefficients[0], ols.coefficients[0], atol=1e-6)
    np.testing.assert_allclose(loose.intercept, ols.intercept, atol=1e-6)
    tight = sm.bvar_posterior(Y, 1, 1e-6, delta=[0.3, 0.9]).var_fit()
    np.testing.assert_allclose(tight.coefficients[0], np.diag([0.3, 0.9]), atol=1e-6)
    gaps = [float(np.abs(sm.bvar_posterior(Y, 1, lam).var_fit().coefficients[0] - ols.coefficients[0]).max()) for lam in (0.01, 0.1, 1.0, 10.0)]
    assert gaps == sorted(gaps, reverse=True), gaps


def test_the_page_states_the_hyperparameter_defaults_the_pipeline_relies_on() -> None:
    sec = W.sections(page_text())[f"{SM}.bvar_posterior"]
    sig = inspect.signature(sm.bvar_posterior)
    assert [(n, p.default) for n, p in sig.parameters.items() if p.default is not inspect.Parameter.empty] == \
        [("delta", None), ("sum_coef_tau", None), ("eps", 1e-6), ("sigma_scale", None)]
    assert "eps: float = 1e-06" in sec or "eps: float = 1e-6" in sec


def test_the_page_states_no_standing_word_and_no_line_pointer_and_enough_equations() -> None:
    text = page_text()
    assert standing(text) == []
    assert W.equation_blocks(text) >= 12 + 2, W.equation_blocks(text)
    new = text.split("### `riskvalidation.stress.scenario_models.BvarPosterior`", 1)[1].split("### `riskvalidation.stress.scenario_models.var_conditional_forecast`", 1)[0] \
        if "BvarPosterior`" in text else ""
    for source in ("Banbura, Giannone and Reichlin", "Karlsson", "Litterman"):
        assert source in text, source
    assert W.equation_blocks(text.split("### `riskvalidation.stress.scenario_models.bvar_posterior`", 1)[1].split("\n## ", 1)[0]) >= 2
    assert new != ""


def test_the_catalog_row_the_history_row_and_the_producer_tests() -> None:
    cells, history = W.catalog_row(CONTRACT)
    assert cells[1] == engine_pages.catalog_version(CONTRACT) == "2.2.0"
    assert cells[3] == "docs/contracts/engine/stress-api.md"
    assert re.search(rf"\| {CONTRACT} \| 2\.1\.0 \| 2026-12-06 \| .* \| minor \|", history)
    assert f"| {CONTRACT} | 2.0.2 |" in history
    node_ids = re.findall(rf"tests/contracts_w1/{re.escape(THIS)}::(\w+)", " ".join(cells))
    assert node_ids, "the row names this file's tests as its producer and consumer tests"
    module_text = Path(__file__).read_text(encoding="utf-8")
    for node in node_ids:
        assert re.search(rf"^def {node}\(", module_text, re.M), node


def test_the_coverage_guard_finds_no_name_unshown() -> None:
    measured = cover.measure(cover.pipeline_files())
    assert [n for n in measured["unshown"] if cover.resolve(n).__module__ == SM] == []


# --- the adversarial cases: each plant is found, the committed page is the control ------------------------------------------------------

def test_adversarial_the_committed_page_is_clean() -> None:
    text = page_text()
    assert findings(text) == [] and W.golden_findings(text, NUMERIC) == [] and standing(text) == []


def test_adversarial_a_section_removed_from_a_copy_of_the_page_is_found() -> None:
    text = page_text()
    planted = W.mutated(text, f"### `{SM}.bvar_posterior`", "### `retired`")
    assert any("bvar_posterior: no section" in f for f in findings(planted)), findings(planted)
    renamed = W.mutated(text, f"### `{SM}.BvarPosterior`", f"### `{SM}.BvarPosteriorx`")
    assert any("BvarPosterior: no section" in f for f in findings(renamed))


def test_adversarial_a_missing_def_line_or_golden_line_is_found() -> None:
    text = page_text()
    sec = W.sections(text)[f"{SM}.bvar_posterior"]
    no_def = text.replace(sec, sec.replace("def bvar_posterior(", "def bvar_posteriorx(", 1), 1)
    assert any("bvar_posterior: no python block with its def" in f for f in findings(no_def))
    no_golden = text.replace(sec, sec.replace("- Golden", "- Gold", 1), 1)
    assert any("bvar_posterior: no Golden line" in f for f in findings(no_golden))


@pytest.mark.parametrize("shown", ["0.780015", "0.343965", "43.000000"])
def test_adversarial_a_golden_changed_in_its_last_digit_is_found(shown: str) -> None:
    text = page_text()
    changed = shown[:-1] + str((int(shown[-1]) + 1) % 10)
    golden = W.line_of(W.sections(text)[BP], "Golden")
    assert shown in golden
    planted = text.replace(golden, golden.replace(shown, changed), 1)
    found = W.golden_findings(planted, [g for g in NUMERIC if g[0] == BP and g[1] == shown])
    assert any(shown in f for f in found), found
    value = next(call for n, s, call in NUMERIC if n == BP and s == shown)()
    assert abs(float(value) - float(changed)) > 0.5e-6, "the engine does not return the changed value"


def test_adversarial_a_golden_follows_its_input_not_a_copied_literal() -> None:
    assert POST.b_mean[0, 0] == pytest.approx(0.780015, abs=5e-7)
    assert sm.bvar_posterior(Y, 1, 0.25).b_mean[0, 0] != pytest.approx(0.780015, abs=5e-7)
    assert sm.bvar_posterior(Y[:39], 1, 0.2).b_mean[0, 0] != pytest.approx(0.780015, abs=5e-7)
    assert sm.bvar_posterior(Y, 1, 0.2, delta=[0.5, 1.0]).b_mean[0, 0] != pytest.approx(0.780015, abs=5e-7)
    assert sm.bvar_posterior(Y[:39], 1, 0.2).dof != 43.0


def test_adversarial_a_refusal_that_does_not_raise_is_found() -> None:
    inv = "`ValueError` `lam must be a finite number above 0, got 0.0`"
    assert W.refusal_findings(lambda: sm.bvar_posterior(Y, 1, 0.2), ValueError, "lam must be a finite number above 0, got 0.0", inv)[0].startswith("did not raise")
    assert W.refusal_findings(lambda: sm.bvar_posterior(Y, 1, 0.0), ValueError, "lam must be a finite number above 0, got 0.0", inv) == []
    assert any("lacks" in f for f in W.refusal_findings(lambda: sm.bvar_posterior(Y, 1, 0.0), ValueError, "lam must be positive", inv))
    assert any("does not state" in f for f in W.refusal_findings(lambda: sm.bvar_posterior(Y, 1, 0.0), ValueError, "lam must be a finite number above 0, got 0.0", "no refusal"))
    assert any("not KeyError" in f for f in W.refusal_findings(lambda: sm.bvar_posterior(Y, 1, 0.0), KeyError, "lam", inv))


def test_adversarial_a_standing_word_and_a_line_pointer_are_found() -> None:
    text = page_text()
    assert any("standing word" in f for f in standing(text + "\nThe state of the art prior.\n"))
    assert any("standing word" in f for f in standing(text + "\nA classical estimator.\n"))
    assert any("line pointer" in f for f in standing(text + "\nSee `scenario_models.py:120`.\n"))
    assert standing(text + f"\n{W.FENCE}python\nx = 'scenario_models.py:120'\n{W.FENCE}\n") == []


def test_adversarial_the_coverage_guard_finds_a_section_of_this_page_removed() -> None:
    import os
    import shutil
    import tempfile

    folder = Path(tempfile.mkdtemp(prefix="w1-stress-", dir=os.environ.get("CAOS_TEMP_ROOT")))
    try:
        for page in cover.PAGES.glob("*.md"):
            text = page.read_text(encoding="utf-8")
            if page.name == PAGE.name:
                text = W.mutated(text, f"### `{SM}.bvar_posterior`", "### `retired`")
            (folder / page.name).write_bytes(text.encode("utf-8"))
        found = cover.measure(cover.pipeline_files(), folder)["unshown"]
        assert f"{SM}.bvar_posterior" in found, found
        assert f"{SM}.bvar_posterior" not in cover.measure(cover.pipeline_files())["unshown"]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
