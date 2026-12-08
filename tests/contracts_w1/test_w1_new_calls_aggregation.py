"""W1 (E1-c4, BL-154): the engine contract `engine-aggregation-api` at 1.2.0, the sections of the Clayton and the vine aggregates.

The page `docs/contracts/engine/aggregation-api.md` gains `riskvalidation.aggregation.copulas.{clayton_theta_from_tau, clayton_aggregate}` (with the record
`ClaytonAggregate`) and `riskvalidation.aggregation.vines.{fit_vine, vine_aggregate}` (with the records `VineFit` and `VineAggregate`), which the C18 bake
(`data-pipeline/pipeline/cases/c18/aggregation.py`) calls for its two rows beside the dependence band. These tests hold the new sections from this side of the
boundary, through the pinned engine (riskvalidation 1.5.1, pyvinecopulib 1.0.1):

* every name the pipeline uses from the two modules (the scan of the coverage guard, re-measured here) has a section with its signature, its Units,
  Invariants and Golden lines; every record the pipeline reads has a section with its fields;
* every golden of the page recomputes through the pinned engine (the inputs and the seeds are written here, the value shown on the page is the one the
  engine returns, never copied); the Clayton aggregate is also recomputed by a Marshall-Olkin sampler written here with another stream, and the
  log-likelihood of the fitted vine by the pair-copula densities and h-functions of Aas et al. (2009) written here with scipy;
* every refusal an Invariants line states is raised, with the exception type and the text the code raises, and the missing extra `vine` raises ImportError
  naming it;
* a seed gives the same draw, another seed another one, and the chunk size never changes a Clayton draw;
* an adversarial case per kind: a section removed from a copy of the page, a golden changed in its last digit, a refusal that does not raise, a standing
  word and a line pointer: each is found, and the committed page is the control.
"""
from __future__ import annotations

import dataclasses
import inspect
import math
import re
import sys
from pathlib import Path
from typing import Callable

import numpy as np
import pytest

pytest.importorskip("riskvalidation")
pytest.importorskip("pyvinecopulib")

import engine_pages  # noqa: E402  (tests/engine_pages.py: the catalog version and the page heading)
import test_engine_pages_cover_pipeline_calls as cover  # noqa: E402  (tests/contracts: the scan of the pipeline's engine names)
import w1_pages as W  # noqa: E402  (tests/contracts_w1: the page as sections and the findings)
from scipy import stats  # noqa: E402

from riskvalidation.aggregation import copulas as cp  # noqa: E402
from riskvalidation.aggregation import vines as vn  # noqa: E402

PAGE = W.page("aggregation-api.md")
CONTRACT = "engine-aggregation-api"
THIS = Path(__file__).name
CP, VN = "riskvalidation.aggregation.copulas", "riskvalidation.aggregation.vines"

FUNCTIONS = (f"{CP}.clayton_theta_from_tau", f"{CP}.clayton_aggregate", f"{VN}.fit_vine", f"{VN}.vine_aggregate")
RECORDS = (f"{CP}.ClaytonAggregate", f"{VN}.VineFit", f"{VN}.VineAggregate")
MEASURED = FUNCTIONS  # the four functions the coverage guard measured on 2026-12-06
MODULES = (CP, VN)

# --- the inputs --------------------------------------------------------------------------------------------------------------------

P1 = lambda u: 100.0 * u  # noqa: E731  two uniform marginals: L1 on (0, 100), L2 on (0, 200); the comonotonic VaR at 0.99 is 99 + 198 = 297
P2 = lambda u: 200.0 * u  # noqa: E731
PPFS = [P1, P2]
EL, LEVEL, N, SEED = 150.0, 0.99, 20_000, 7


def agg(theta: float = 2.0, **kw) -> cp.ClaytonAggregate:
    args = dict(ppfs=PPFS, theta=theta, el=EL, level=LEVEL, n_draws=N, seed=SEED)
    args.update(kw)
    return cp.clayton_aggregate(**args)


def pseudo_observations() -> np.ndarray:
    """400 draws of three Gaussian-dependent variables (correlations 0.6, 0.3, 0.5), as ranks over n + 1: the pseudo-observations of the vine goldens."""
    rng = np.random.default_rng(11)
    cov = np.array([[1.0, 0.6, 0.3], [0.6, 1.0, 0.5], [0.3, 0.5, 1.0]])
    x = rng.multivariate_normal(np.zeros(3), cov, size=400)
    return stats.rankdata(x, axis=0) / (x.shape[0] + 1.0)


U = pseudo_observations()
THREE = [lambda w: 100.0 * w] * 3  # three uniform marginals on (0, 100)
FIT = vn.fit_vine(U, seed=3)


def vagg(seed: int = 5) -> vn.VineAggregate:
    return vn.vine_aggregate(THREE, FIT, EL, LEVEL, N, seed)


def G(name: str, shown: str, call: Callable[[], object]) -> tuple[str, str, Callable[[], object]]:
    return name, shown, call


NUMERIC = [
    G(f"{CP}.clayton_theta_from_tau", "1.000000", lambda: cp.clayton_theta_from_tau(1 / 3)),
    G(f"{CP}.clayton_theta_from_tau", "2.000000", lambda: cp.clayton_theta_from_tau(0.5)),
    G(f"{CP}.clayton_theta_from_tau", "4.000000", lambda: cp.clayton_theta_from_tau(2 / 3)),
    G(f"{CP}.clayton_theta_from_tau", "0.666667", lambda: cp.clayton_theta_from_tau(0.25)),
    G(f"{CP}.clayton_aggregate", "296.5898", lambda: agg().var),
    G(f"{CP}.clayton_aggregate", "298.3503", lambda: agg().es),
    G(f"{CP}.clayton_aggregate", "146.5898", lambda: agg().ec),
    G(f"{CP}.clayton_aggregate", "0.2239", lambda: agg().var_se),
    G(f"{CP}.clayton_aggregate", "288.0594", lambda: agg(survival=False).var),
    G(f"{CP}.clayton_aggregate", "296.6779", lambda: agg(method="conditional").var),
    G(f"{CP}.clayton_aggregate", "296.0956", lambda: agg(seed=8).var),
    G(f"{CP}.clayton_aggregate", "297.000000", lambda: P1(LEVEL) + P2(LEVEL)),
    G(f"{CP}.ClaytonAggregate", "0.1599", lambda: agg().es_se),
    G(f"{VN}.fit_vine", "179.0608", lambda: FIT.loglik),
    G(f"{VN}.fit_vine", "-352.1217", lambda: FIT.aic),
    G(f"{VN}.fit_vine", "0.5298", lambda: FIT.description["trees"][0][0]["parameters"][0]),
    G(f"{VN}.fit_vine", "0.6658", lambda: FIT.description["trees"][0][1]["parameters"][0]),
    G(f"{VN}.fit_vine", "0.0992", lambda: FIT.description["trees"][1][0]["parameters"][0]),
    G(f"{VN}.fit_vine", "-351.2663", lambda: vn.fit_vine(U, family_set=["gaussian", "clayton"], trunc_lvl=1, structure="d_vine", seed=3).aic),
    G(f"{VN}.VineFit", "400.000000", lambda: FIT.n_obs),
    G(f"{VN}.VineFit", "3.000000", lambda: FIT.n_params),
    G(f"{VN}.vine_aggregate", "287.8118", lambda: vagg().var),
    G(f"{VN}.vine_aggregate", "292.9426", lambda: vagg().es),
    G(f"{VN}.vine_aggregate", "137.8118", lambda: vagg().ec),
    G(f"{VN}.vine_aggregate", "0.6294", lambda: vagg().var_se),
    G(f"{VN}.vine_aggregate", "287.2207", lambda: vagg(6).var),
    G(f"{VN}.VineAggregate", "0.3232", lambda: vagg().es_se),
]
LABELS = [
    G(f"{VN}.fit_vine", "gaussian", lambda: FIT.description["trees"][0][0]["family"]),
    G(f"{VN}.fit_vine", "clayton", lambda: FIT.description["trees"][1][0]["family"]),
    G(f"{VN}.fit_vine", "selected", lambda: FIT.description["structure"]),
    G(f"{VN}.fit_vine", "d_vine", lambda: vn.fit_vine(U, family_set=["gaussian", "clayton"], trunc_lvl=1, structure="d_vine", seed=3).description["structure"]),
    G(f"{VN}.VineFit", "[3, 2, 1]", lambda: str(FIT.description["order"])),
]
GOLDENS = NUMERIC + LABELS


def numeric_of(shown: str) -> float:
    return float(re.search(r"-?\d+(?:\.\d+)?", shown).group())


nan = float("nan")


def R(name: str, call: Callable[[], object], exc: type[BaseException], text: str) -> tuple[str, Callable[[], object], type[BaseException], str]:
    return name, call, exc, text


def bad_ppfs(n: int):
    return [P1, lambda u: np.full(u.shape, nan)][:n] if n == 2 else [lambda u: np.full(u.shape, nan)] * 3


VE = ValueError
REFUSALS = [
    R(f"{CP}.clayton_theta_from_tau", lambda: cp.clayton_theta_from_tau(1.0), VE, "tau must lie in (0, 1), got 1.0"),
    R(f"{CP}.clayton_theta_from_tau", lambda: cp.clayton_theta_from_tau(0.0), VE, "tau must lie in (0, 1), got 0.0"),
    R(f"{CP}.clayton_theta_from_tau", lambda: cp.clayton_theta_from_tau(nan), VE, "tau must lie in (0, 1)"),
    R(f"{CP}.clayton_aggregate", lambda: agg(level=1.5), VE, "level must lie in (0, 1), got 1.5"),
    R(f"{CP}.clayton_aggregate", lambda: agg(el=nan), VE, "el must be finite"),
    R(f"{CP}.clayton_aggregate", lambda: agg(ppfs=[P1]), VE, "ppfs must hold at least 2 quantile functions (one per risk), got 1"),
    R(f"{CP}.clayton_aggregate", lambda: agg(theta=0.0), VE, "theta must be a finite number above 0, got 0.0"),
    R(f"{CP}.clayton_aggregate", lambda: agg(n_draws=0), VE, "n must be a positive integer, got 0"),
    R(f"{CP}.clayton_aggregate", lambda: agg(method="gibbs"), VE, "method must be 'marshall_olkin' or 'conditional', got 'gibbs'"),
    R(f"{CP}.clayton_aggregate", lambda: agg(ppfs=[P1, P1, P1], method="conditional"), VE, "the conditional method is the bivariate one (d = 2), got d = 3"),
    R(f"{CP}.clayton_aggregate", lambda: agg(survival=1), VE, "survival must be a bool, got 1"),
    R(f"{CP}.clayton_aggregate", lambda: agg(chunk_size=0), VE, "chunk_size must be a positive integer, got 0"),
    R(f"{CP}.clayton_aggregate", lambda: agg(ppfs=[P1, lambda u: np.full(u.shape, nan)]), VE, "ppfs[1] must return 20000 finite losses"),
    R(f"{VN}.fit_vine", lambda: vn.fit_vine(U, family_set=[]), VE, "family_set must name at least one family"),
    R(f"{VN}.fit_vine", lambda: vn.fit_vine(U, family_set=["nofam"]), VE, "family_set holds an unknown family 'nofam'"),
    R(f"{VN}.fit_vine", lambda: vn.fit_vine(U, tree_criterion="x"), VE, "tree_criterion must be one of ('tau', 'rho', 'hoeffd', 'mcor'), got 'x'"),
    R(f"{VN}.fit_vine", lambda: vn.fit_vine(U, selection_criterion="x"), VE, "selection_criterion must be one of ('loglik', 'aic', 'bic'), got 'x'"),
    R(f"{VN}.fit_vine", lambda: vn.fit_vine(U, trunc_lvl=0), VE, "trunc_lvl must be an integer of at least 1 or None, got 0"),
    R(f"{VN}.fit_vine", lambda: vn.fit_vine(U, structure="r_vine"), VE, "structure must be None, 'd_vine' or 'c_vine', got 'r_vine'"),
    R(f"{VN}.fit_vine", lambda: vn.fit_vine(U[:1]), VE, "u must be an (n, d) array with n and d of at least 2, got shape (1, 3)"),
    R(f"{VN}.fit_vine", lambda: vn.fit_vine(U * 2.0), VE, "u must hold pseudo-observations strictly inside (0, 1) (the ranks over n + 1)"),
    R(f"{VN}.vine_aggregate", lambda: vn.vine_aggregate(THREE, FIT, EL, 1.5, N, 5), VE, "level must lie in (0, 1), got 1.5"),
    R(f"{VN}.vine_aggregate", lambda: vn.vine_aggregate(THREE, FIT, nan, LEVEL, N, 5), VE, "el must be finite"),
    R(f"{VN}.vine_aggregate", lambda: vn.vine_aggregate(THREE[:2], FIT, EL, LEVEL, N, 5), VE, "ppfs must hold one quantile function per variable: got 2 for a 3-dimensional vine"),
    R(f"{VN}.vine_aggregate", lambda: vn.vine_aggregate(THREE, FIT, EL, LEVEL, 0, 5), VE, "n must be a positive integer, got 0"),
    R(f"{VN}.vine_aggregate", lambda: vn.vine_aggregate([lambda u: np.full(u.shape, nan)] * 3, FIT, EL, LEVEL, N, 5), VE, "ppfs[0] must return 20000 finite losses"),
]
NO_REFUSAL = "no refusal"


def page_text() -> str:
    return PAGE.read_text(encoding="utf-8")


def findings(text: str) -> list[str]:
    return W.section_findings(text, FUNCTIONS, RECORDS)


# --- independent routes ------------------------------------------------------------------------------------------------------------

def marshall_olkin(theta: float, n: int, seed: int) -> np.ndarray:
    """Hofert (2008), Algorithm 1: V ~ Gamma(1 / theta, 1), U_j = (1 + E_j / V)^(-1 / theta) with E_j the exponential of an independent uniform; written here
    with numpy's `default_rng` (the engine draws from `PCG64` in blocks), so the two streams share nothing but the law."""
    rng = np.random.default_rng(seed)
    v = rng.gamma(1.0 / theta, size=n)
    e = -np.log(rng.random((n, 2)))
    return (1.0 + e / v[:, None]) ** (-1.0 / theta)


def quantile(sample: np.ndarray, level: float) -> float:
    return float(np.quantile(sample, level, method="inverted_cdf"))


def hg(u1: np.ndarray, u2: np.ndarray, rho: float) -> np.ndarray:
    return stats.norm.cdf((stats.norm.ppf(u1) - rho * stats.norm.ppf(u2)) / math.sqrt(1.0 - rho * rho))


def lg(u1: np.ndarray, u2: np.ndarray, rho: float) -> np.ndarray:
    z1, z2 = stats.norm.ppf(u1), stats.norm.ppf(u2)
    return -0.5 * math.log(1.0 - rho * rho) - (rho * rho * (z1 * z1 + z2 * z2) - 2.0 * rho * z1 * z2) / (2.0 * (1.0 - rho * rho))


def lc(u1: np.ndarray, u2: np.ndarray, th: float) -> np.ndarray:
    return math.log1p(th) - (1.0 + th) * (np.log(u1) + np.log(u2)) - (2.0 + 1.0 / th) * np.log(u1 ** -th + u2 ** -th - 1.0)


# --- the tests ----------------------------------------------------------------------------------------------------------------------

def test_the_names_the_pipeline_uses_are_the_measured_four_and_each_has_a_section() -> None:
    used = set()
    for dotted in cover.scan(cover.pipeline_files()):
        obj = cover.resolve(dotted)
        if (inspect.isfunction(obj) or inspect.isclass(obj)) and obj.__module__ in MODULES and not obj.__name__.startswith("_"):
            used.add(f"{obj.__module__}.{obj.__name__}")
    secs = W.sections(page_text())
    others = sorted(used - set(MEASURED) - set(RECORDS))
    assert [n for n in others if n not in secs] == [], "names the pipeline uses that have no section and are not in this test's list"
    assert sorted(set(MEASURED) - used) == [], "names of the measured list the pipeline no longer uses"
    for dotted in MEASURED:
        assert dotted in secs, f"{dotted}: no section"


def test_the_page_heads_its_version_and_has_a_section_per_name_with_units_invariants_and_golden() -> None:
    assert engine_pages.heading_version(PAGE, CONTRACT) == engine_pages.catalog_version(CONTRACT) == "1.2.0"
    assert findings(page_text()) == []


@pytest.mark.parametrize("dotted", FUNCTIONS + RECORDS)
def test_every_name_is_importable_from_its_defining_module(dotted: str) -> None:
    obj = cover.resolve(dotted)
    assert obj is not None and obj.__module__ == dotted.rpartition(".")[0], dotted
    assert inspect.isclass(obj) == (dotted in RECORDS)
    if dotted in RECORDS:
        assert dataclasses.is_dataclass(obj) and obj.__dataclass_params__.frozen, dotted


@pytest.mark.parametrize("dotted", RECORDS)
def test_a_record_states_its_fields_in_order(dotted: str) -> None:
    sec = W.sections(page_text())[dotted]
    block = re.search(rf"{W.FENCE}python\n(.*?)\n{W.FENCE}", sec, re.S).group(1)
    fields = [m.group(1) for m in re.finditer(r"^    (\w+): ", block, re.M)]
    assert fields == [f.name for f in dataclasses.fields(cover.resolve(dotted))], (dotted, fields)
    assert "frozen" in sec, f"{dotted}: the section does not say the record is frozen"


@pytest.mark.parametrize("name,shown,call", NUMERIC, ids=[f"{n.rsplit('.', 1)[-1]}:{s}" for n, s, _ in NUMERIC])
def test_a_numeric_golden_of_the_page_recomputes_through_the_pinned_engine(name: str, shown: str, call: Callable[[], object]) -> None:
    value = float(call())
    d = W.decimals(shown)
    assert value == pytest.approx(numeric_of(shown), abs=0.5 * 10.0 ** -d + 1e-12), (name, shown, value)
    assert W.golden_findings(page_text(), [(name, shown, call)]) == []


@pytest.mark.parametrize("name,shown,call", LABELS, ids=[f"{n.rsplit('.', 1)[-1]}:{s}" for n, s, _ in LABELS])
def test_a_label_golden_of_the_page_recomputes_through_the_pinned_engine(name: str, shown: str, call: Callable[[], object]) -> None:
    assert call() == shown
    assert W.golden_findings(page_text(), [(name, shown, call)]) == []


def test_the_goldens_of_the_page_cover_every_function_section() -> None:
    assert {n for n, _, _ in GOLDENS} >= set(FUNCTIONS), sorted(set(FUNCTIONS) - {n for n, _, _ in GOLDENS})


@pytest.mark.parametrize("name,call,exc,text", REFUSALS, ids=[f"{n.rsplit('.', 1)[-1]}:{t[:48]}" for n, _, _, t in REFUSALS])
def test_each_refusal_the_invariants_line_states_is_raised_with_its_text(name: str, call, exc, text: str) -> None:
    stated = W.line_of(W.sections(page_text())[name], "Invariants")
    assert W.refusal_findings(call, exc, text, stated) == [], (name, text)


def test_the_missing_extra_vine_raises_import_error_naming_it(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without pyvinecopulib a vine call raises ImportError naming the extra; the core of the engine stays importable (the page states both)."""
    monkeypatch.setitem(sys.modules, "pyvinecopulib", None)
    for call in (lambda: vn.fit_vine(U), lambda: vn.vine_aggregate(THREE, FIT, EL, LEVEL, N, 5)):
        with pytest.raises(ImportError, match=re.escape("the vine functions need pyvinecopulib, the optional extra `vine`")):
            call()
    inv = W.line_of(W.sections(page_text())[f"{VN}.fit_vine"], "Invariants")
    assert "ImportError" in inv and "the vine functions need pyvinecopulib, the optional extra `vine`" in inv and "pip install riskvalidation[vine]" in inv


def test_every_function_section_states_a_refusal_or_the_absence_of_one() -> None:
    secs = W.sections(page_text())
    with_refusal = {n for n, _, _, _ in REFUSALS}
    for dotted in FUNCTIONS:
        if dotted not in with_refusal:
            assert NO_REFUSAL in W.line_of(secs[dotted], "Invariants"), dotted


def test_the_kendall_tau_inverse_round_trips_and_the_clayton_draw_has_the_tau_the_page_states() -> None:
    for tau in (0.05, 0.25, 1 / 3, 0.5, 2 / 3, 0.9):
        theta = cp.clayton_theta_from_tau(tau)
        assert theta == pytest.approx(2.0 * tau / (1.0 - tau), rel=1e-15)
        assert theta / (theta + 2.0) == pytest.approx(tau, rel=1e-12)
        assert cp.clayton_kendall_tau(theta) == pytest.approx(tau, rel=1e-12)
    # the sampler written here has the tau theta / (theta + 2) (Genest and MacKay 1986), so it is a fair route to compare the engine's aggregate with
    u = marshall_olkin(2.0, 20_000, 3)
    assert stats.kendalltau(u[:, 0], u[:, 1])[0] == pytest.approx(0.5, abs=0.02)


def test_the_clayton_aggregate_agrees_with_an_independent_marshall_olkin_sampler() -> None:
    """The survival Clayton copula at theta 2 with two uniform marginals: the VaR of the engine (400,000 draws) and of the sampler written here (another
    stream, 400,000 draws) agree within five of the engine's own batch-means standard errors; the lower-tail form (survival False) is the reflection."""
    n = 400_000
    engine = agg(n_draws=n, seed=21)
    mine = 100.0 * (1.0 - marshall_olkin(2.0, n, 22)[:, 0]) + 200.0 * (1.0 - marshall_olkin(2.0, n, 22)[:, 1])
    assert engine.var == pytest.approx(quantile(mine, LEVEL), abs=5.0 * engine.var_se)
    assert engine.ec == pytest.approx(engine.var - EL, abs=1e-9 * max(1.0, engine.var))
    lower = agg(n_draws=n, seed=21, survival=False)
    reflected = 100.0 * marshall_olkin(2.0, n, 23)[:, 0] + 200.0 * marshall_olkin(2.0, n, 23)[:, 1]
    assert lower.var == pytest.approx(quantile(reflected, LEVEL), abs=5.0 * lower.var_se)
    assert lower.var < engine.var  # the dependence sits in the joint small-loss tail, so the large-loss quantile is smaller


def test_the_clayton_aggregate_lies_between_the_independent_and_the_comonotonic_totals_and_follows_theta() -> None:
    comonotonic = P1(LEVEL) + P2(LEVEL)
    independent = quantile(100.0 * np.random.default_rng(1).random(400_000) + 200.0 * np.random.default_rng(2).random(400_000), LEVEL)
    weak, mid, strong = agg(theta=0.001).var, agg(theta=2.0).var, agg(theta=1000.0).var
    assert weak == pytest.approx(independent, abs=1.5) and strong == pytest.approx(comonotonic, abs=0.5)
    assert weak < mid < strong <= comonotonic + 1e-9


def test_the_same_seed_gives_the_same_draw_another_seed_another_one_and_the_chunk_never_changes_it() -> None:
    assert agg().var == agg().var and agg().es == agg().es
    assert agg().var != agg(seed=8).var
    assert agg(chunk_size=777).var == agg().var and agg(chunk_size=777).es == agg().es  # Clayton draws are fixed blocks of rows: (seed, n) only
    assert agg(chunk_size=777).chunk_size == 777 and agg().chunk_size == 100_000
    assert vagg().var == vagg().var and vagg(5).var != vagg(6).var
    assert vn.fit_vine(U, seed=3).loglik == vn.fit_vine(U, seed=3).loglik


def test_the_standard_errors_are_none_below_two_hundred_draws_and_never_a_number() -> None:
    few, enough = agg(n_draws=199), agg(n_draws=200)
    assert few.var_se is None and few.es_se is None
    assert enough.var_se is not None and enough.es_se is not None and enough.var_se > 0.0


def test_the_fitted_vine_has_the_structure_and_the_log_likelihood_of_the_pair_copulas_recomputed_with_scipy() -> None:
    d = FIT.description
    assert (d["dim"], d["structure"], d["order"], d["trunc_lvl"]) == (3, "selected", [3, 2, 1], 2)
    e0, e1 = d["trees"][0]
    (c0,) = d["trees"][1]
    assert (e0["conditioned"], e0["family"], e0["rotation"]) == ([3, 2], "gaussian", 0)
    assert (e1["conditioned"], e1["family"], e1["rotation"]) == ([2, 1], "gaussian", 0)
    assert (c0["conditioned"], c0["conditioning"], c0["family"], c0["rotation"]) == ([3, 1], [2], "clayton", 0)
    u1, u2, u3 = U[:, 0], U[:, 1], U[:, 2]
    r1, r2, th = e0["parameters"][0], e1["parameters"][0], c0["parameters"][0]
    ll = lg(u3, u2, r1).sum() + lg(u2, u1, r2).sum() + lc(hg(u3, u2, r1), hg(u1, u2, r2), th).sum()
    assert FIT.loglik == pytest.approx(float(ll), rel=1e-6)
    assert FIT.aic == pytest.approx(-2.0 * float(ll) + 2.0 * FIT.n_params, rel=1e-6)
    assert (FIT.dim, FIT.n_obs, FIT.n_params) == (3, 400, 3.0)
    # a restricted fit: a D-vine of Gaussian and Clayton pair copulas truncated after the first tree has two parameters
    f2 = vn.fit_vine(U, family_set=["gaussian", "clayton"], trunc_lvl=1, structure="d_vine", seed=3)
    assert (f2.description["structure"], f2.description["trunc_lvl"], f2.n_params, f2.dim) == ("d_vine", 1, 2.0, 3)


def test_the_vine_aggregate_lies_between_the_independent_and_the_comonotonic_totals() -> None:
    comonotonic = 3 * 100.0 * LEVEL
    independent = quantile(100.0 * np.random.default_rng(4).random((400_000, 3)).sum(axis=1), LEVEL)
    v = vn.vine_aggregate(THREE, FIT, EL, LEVEL, 200_000, 9)
    assert independent < v.var < comonotonic
    assert v.ec == pytest.approx(v.var - EL, abs=1e-9 * max(1.0, v.var)) and v.es >= v.var - 1e-9 and v.dim == 3


def test_the_page_states_no_standing_word_and_no_line_pointer_and_enough_equations() -> None:
    text = page_text()
    assert W.standing_findings(text) == []
    assert W.equation_blocks(text) >= 17 + 4, W.equation_blocks(text)  # the 17 display equations that were there, and the new ones
    new = text.split("### `riskvalidation.aggregation.copulas.clayton_theta_from_tau`", 1)[1]
    for source in ("Hofert", "Aas, Czado, Frigessi and Bakken", "Dissmann", "Marshall and Olkin", "Joe"):
        assert source in text, source
    assert W.equation_blocks(new) >= 4


def test_the_catalog_row_the_history_row_and_the_producer_tests() -> None:
    cells, history = W.catalog_row(CONTRACT)
    assert cells[1] == engine_pages.catalog_version(CONTRACT) == "1.2.0"
    assert cells[3] == "docs/contracts/engine/aggregation-api.md"
    assert re.search(rf"\| {CONTRACT} \| 1\.2\.0 \| 2026-12-06 \| .* \| minor \|", history)
    assert f"| {CONTRACT} | 1.1.2 |" in history
    node_ids = re.findall(rf"tests/contracts_w1/{re.escape(THIS)}::(\w+)", " ".join(cells))
    assert node_ids, "the row names this file's tests as its producer and consumer tests"
    module_text = Path(__file__).read_text(encoding="utf-8")
    for node in node_ids:
        assert re.search(rf"^def {node}\(", module_text, re.M), node
    assert "ImportError" in cells[8] or "pinned engine" in cells[8]


def test_the_coverage_guard_finds_no_name_of_these_modules_unshown_and_the_private_name_is_asserted() -> None:
    measured = cover.measure(cover.pipeline_files())
    assert [n for n in measured["unshown"] if cover.resolve(n).__module__ in MODULES] == []
    assert "riskvalidation.aggregation.vines._pv" in measured["private"], "the pipeline probes the extra through the engine's private import helper"
    assert "riskvalidation.aggregation.vines._pv" in cover.PRIVATE_NAMES_USED, "the guard's asserted list names it"
    page = page_text()
    assert "`riskvalidation.aggregation.vines._pv`" in page, "the page states the private helper the pipeline calls and why it is not a contract name"


# --- the adversarial cases: each plant is found, the committed page is the control ------------------------------------------------------

def test_adversarial_the_committed_page_is_clean() -> None:
    text = page_text()
    assert findings(text) == [] and W.golden_findings(text, NUMERIC) == [] and W.standing_findings(text) == []


def test_adversarial_a_section_removed_from_a_copy_of_the_page_is_found() -> None:
    text = page_text()
    planted = W.mutated(text, f"### `{VN}.fit_vine`", "### `retired`")
    assert any("fit_vine: no section" in f for f in findings(planted)), findings(planted)
    renamed = W.mutated(text, f"### `{CP}.ClaytonAggregate`", f"### `{CP}.ClaytonAggregatex`")
    assert any("ClaytonAggregate: no section" in f for f in findings(renamed))


def test_adversarial_a_missing_def_line_or_golden_line_is_found() -> None:
    text = page_text()
    sec = W.sections(text)[f"{CP}.clayton_theta_from_tau"]
    no_def = text.replace(sec, sec.replace("def clayton_theta_from_tau(", "def clayton_theta_from_taux(", 1), 1)
    assert any("clayton_theta_from_tau: no python block with its def" in f for f in findings(no_def))
    no_golden = text.replace(sec, sec.replace("- Golden", "- Gold", 1), 1)
    assert any("clayton_theta_from_tau: no Golden line" in f for f in findings(no_golden))


@pytest.mark.parametrize("name,shown", [(f"{CP}.clayton_aggregate", "296.5898"), (f"{VN}.fit_vine", "179.0608"), (f"{VN}.vine_aggregate", "287.8118")])
def test_adversarial_a_golden_changed_in_its_last_digit_is_found(name: str, shown: str) -> None:
    text = page_text()
    changed = shown[:-1] + str((int(shown[-1]) + 1) % 10)
    golden = W.line_of(W.sections(text)[name], "Golden")
    assert shown in golden
    planted = text.replace(golden, golden.replace(shown, changed), 1)
    found = W.golden_findings(planted, [g for g in NUMERIC if g[0] == name and g[1] == shown])
    assert any(shown in f for f in found), found
    value = next(call for n, s, call in NUMERIC if n == name and s == shown)()
    assert abs(float(value) - float(changed)) > 0.5e-4, "the engine does not return the changed value"


def test_adversarial_a_golden_follows_its_input_not_a_copied_literal() -> None:
    """A golden is computed: changing one input of a call moves the value away from the shown digits."""
    assert agg().var == pytest.approx(296.5898, abs=5e-5) and agg(theta=2.5).var != pytest.approx(296.5898, abs=5e-5)
    assert agg(seed=9).var != pytest.approx(296.5898, abs=5e-5) and agg(n_draws=15_000).var != pytest.approx(296.5898, abs=5e-5)
    assert FIT.loglik == pytest.approx(179.0608, abs=5e-5)
    assert vn.fit_vine(U[:399], seed=3).loglik != pytest.approx(179.0608, abs=5e-5)
    assert vn.vine_aggregate(THREE, FIT, EL, LEVEL, N, 5).var == pytest.approx(287.8118, abs=5e-5)
    assert vn.vine_aggregate(THREE, FIT, EL, 0.98, N, 5).var != pytest.approx(287.8118, abs=5e-5)


def test_adversarial_a_refusal_that_does_not_raise_is_found() -> None:
    inv = "`ValueError` `tau must lie in (0, 1), got 1.0`"
    assert W.refusal_findings(lambda: cp.clayton_theta_from_tau(0.5), VE, "tau must lie in (0, 1), got 1.0", inv)[0].startswith("did not raise")
    assert W.refusal_findings(lambda: cp.clayton_theta_from_tau(1.0), VE, "tau must lie in (0, 1), got 1.0", inv) == []
    assert any("lacks" in f for f in W.refusal_findings(lambda: cp.clayton_theta_from_tau(1.0), VE, "tau must lie in [0, 1]", inv))
    assert any("does not state" in f for f in W.refusal_findings(lambda: cp.clayton_theta_from_tau(1.0), VE, "tau must lie in (0, 1), got 1.0", "no refusal"))
    assert any("not ImportError" in f for f in W.refusal_findings(lambda: cp.clayton_theta_from_tau(1.0), ImportError, "tau", inv))


def test_adversarial_a_standing_word_and_a_line_pointer_are_found() -> None:
    text = page_text()
    assert any("standing word" in f for f in W.standing_findings(text + "\nThe classical estimator.\n"))
    assert any("standing word" in f for f in W.standing_findings(text + "\nA BS-2 method.\n"))
    assert any("line pointer" in f for f in W.standing_findings(text + "\nSee `vines.py:120`.\n"))
    assert W.standing_findings(text + f"\n{W.FENCE}python\nx = 'vines.py:120'\n{W.FENCE}\n") == []


def test_adversarial_the_coverage_guard_finds_a_section_of_this_page_removed() -> None:
    """The guard, run on a copy of the pages without the section of `vine_aggregate`, finds it unshown; on the committed pages it does not."""
    import os
    import shutil
    import tempfile

    folder = Path(tempfile.mkdtemp(prefix="w1-agg-", dir=os.environ.get("CAOS_TEMP_ROOT")))
    try:
        for page in cover.PAGES.glob("*.md"):
            text = page.read_text(encoding="utf-8")
            if page.name == PAGE.name:
                text = W.mutated(text, f"### `{VN}.vine_aggregate`", "### `retired`")
            (folder / page.name).write_bytes(text.encode("utf-8"))
        found = cover.measure(cover.pipeline_files(), folder)["unshown"]
        assert f"{VN}.vine_aggregate" in found, found
        assert f"{VN}.vine_aggregate" not in cover.measure(cover.pipeline_files())["unshown"]
    finally:
        shutil.rmtree(folder, ignore_errors=True)
