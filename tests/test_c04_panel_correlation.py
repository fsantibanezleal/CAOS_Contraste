"""C04's default correlation estimated from each agency's panel (CT-417, BL-058).

On synthetic cohorts built by hand: the block carries the engine's likelihood and moment estimates and flags verbatim (an
independent build of the panel from the cohorts' own fields, compared with ``fit_panel_asrf`` called directly), the baked
intervals equal ``transitions.intervals`` at each grade's DEFAULT correlation (never at the asset correlation), a short panel
is flagged beside its numbers, a grade without a default shows no number with the engine's reason, a panel the engine
refuses carries its message and no number, and two calls give the same block. On the committed artifacts: each agency
carries the block, the block's intervals recompute from its own numbers, and (where the CEREP answers are in the data
root) the block recomputes from them."""
from __future__ import annotations

import copy
import datetime as dt
import json
import os
from pathlib import Path

import numpy as np
import pytest
from riskvalidation.portfolio.panel_fit import PanelFitError, fit_panel_asrf, fit_panel_moments
from riskvalidation.transitions import intervals

from pipeline.cases import c04_agency as base
from pipeline.cases import c04_correlation as pc
from pipeline.cases import c04_transitions as c04
from pipeline.io import cerep
from pipeline.stages.export import compact

ROOT = Path(__file__).resolve().parents[1]
DERIVED = ROOT / "data" / "derived" / "C04"
DATA = os.environ.get("CONTRASTE_DATA")
needs_cerep = pytest.mark.skipif(not (DATA and (Path(DATA) / "raw" / "esma-cerep").exists()),
                                 reason="the CEREP answers are fetched into the device data root (CONTRASTE_DATA)")
AGENCIES = {v["id"]: v["code"] for v in c04.AGENCY_VARIANTS}

# a common factor per year moves every grade's default rate together: the panel has excess dispersion
SIZES = np.array([300, 900, 1500, 2200, 1800, 1200, 400])
PD = np.array([0.0, 0.001, 0.004, 0.012, 0.04, 0.12, 0.30])


def _cohorts(years: int = 24, never_default: tuple[int, ...] = (0,), seed: int = 5) -> list[cerep.Cohort]:
    rng = np.random.default_rng(seed)
    out = []
    for t in range(years):
        z = rng.standard_normal()
        p = np.clip(PD * np.exp(0.6 * z), 0, 0.9)
        d = rng.binomial(SIZES, p).astype(float)
        d[list(never_default)] = 0.0
        counts = np.zeros((7, 8))
        counts[np.arange(7), np.arange(7)] = SIZES - d
        counts[:, 7] = d
        out.append(cerep.Cohort("STPGB", dt.date(2000 + t, 1, 1), dt.date(2000 + t, 12, 31), counts, np.zeros(7), d, d,
                                SIZES.astype(float), True, SIZES.astype(float), 0.0))
    return out


def _arrays(cohorts):
    """The panel built from the cohorts' own fields, independently of the module under test."""
    return (np.array([c.defaulted for c in cohorts]), np.array([c.defaulted_cohort for c in cohorts]))


def test_the_block_carries_the_engines_estimate_and_flags_verbatim():
    cohorts = _cohorts()
    b = pc.panel_correlation(cohorts)
    d, n = _arrays(cohorts)
    fit, mom = fit_panel_asrf(d, n), fit_panel_moments(d, n)
    assert b["status"] == "fitted" and b["definition"] == "d2" and b["cohorts"] == 24
    assert b["flags"] == list(fit.flags) and b["converged"] == fit.converged
    assert (b["n_years"], b["n_cells"], b["n_missing"]) == (fit.n_years, fit.n_cells, fit.n_missing)
    ac = b["asset_correlation"]
    assert ac["estimate"] == pytest.approx(fit.asset_correlation, abs=1e-12)
    assert (ac["lower"], ac["upper"]) == pytest.approx(fit.rho_interval, abs=1e-12) and ac["level"] == 0.95
    used = list(fit.grades)
    for g, row in enumerate(b["by_grade"]):
        assert row["grade"] == g and row["moments_status"] == mom.status[g]
        if g in used:
            k = used.index(g)
            assert row["status"] == "estimated" and row["reason"] is None
            assert row["default_correlation"] == pytest.approx(fit.default_correlation[k], abs=1e-12)
            assert row["pd_fit"] == pytest.approx(fit.pd[k], abs=1e-12)
        if np.isfinite(mom.default_correlation[g]):
            assert row["default_correlation_moments"] == pytest.approx(mom.default_correlation[g], abs=1e-12)
        else:
            assert row["default_correlation_moments"] is None


def test_a_grade_without_a_default_is_dropped_with_the_engines_reason_and_shows_no_number():
    b = pc.panel_correlation(_cohorts())
    row = b["by_grade"][0]
    assert row["status"] == "not_identified" and row["reason"] == "no_defaults"
    assert row["default_correlation"] is None and row["pd_fit"] is None and row["intervals"] is None
    assert b["by_grade"][3]["status"] == "estimated"


def test_the_baked_intervals_equal_the_engines_at_each_grades_default_correlation():
    b = pc.panel_correlation(_cohorts())
    assert b["levels"] == [0.9, 0.95, 0.99]
    for row in b["by_grade"]:
        if row["status"] != "estimated":
            continue
        assert [i["level"] for i in row["intervals"]] == [0.9, 0.95, 0.99]
        for i in row["intervals"]:
            args = (np.array([row["defaults"]]), np.array([row["n"]]))
            w = intervals.pd_wald(*args, level=i["level"], rho=row["default_correlation"])
            a = intervals.pd_agresti_coull(*args, level=i["level"], rho=row["default_correlation"])
            assert i["wald"] == {"lower": pytest.approx(float(w["lower"][0]), abs=1e-12), "upper": pytest.approx(float(w["upper"][0]), abs=1e-12)}
            assert i["agresti_coull"]["upper"] == pytest.approx(float(a["upper"][0]), abs=1e-12)
            assert i["n_effective"] == pytest.approx(float(w["n_effective"][0]), abs=1e-9)


def test_the_asset_correlation_is_never_the_one_fed_to_the_effective_number():
    b = pc.panel_correlation(_cohorts())
    w2 = b["asset_correlation"]["estimate"]
    row = b["by_grade"][5]
    at_asset = intervals.pd_wald(np.array([row["defaults"]]), np.array([row["n"]]), level=0.95, rho=w2)["n_effective"][0]
    baked = next(i for i in row["intervals"] if i["level"] == 0.95)["n_effective"]
    assert row["default_correlation"] != pytest.approx(w2, rel=1e-3)
    assert baked != pytest.approx(float(at_asset), rel=1e-3)
    assert "default_correlation" not in b["asset_correlation"] and "asset_correlation" not in row


def test_a_short_panel_is_flagged_beside_the_number_it_shows():
    b = pc.panel_correlation(_cohorts(years=12))
    assert b["status"] == "fitted" and "short_panel" in b["flags"]
    assert b["by_grade"][5]["default_correlation"] is not None and b["n_years"] == 12


def test_a_panel_the_engine_refuses_carries_its_message_and_no_number():
    cohorts = _cohorts(years=2)
    with pytest.raises(PanelFitError) as e:
        fit_panel_asrf(*_arrays(cohorts))
    b = pc.panel_correlation(cohorts)
    assert b["status"] == "failed" and b["error"] == str(e.value)
    assert b["by_grade"] is None and b["asset_correlation"] is None and b["quadrature"] is None


def test_an_agency_without_the_default_rate_page_has_no_panel_and_says_so():
    cohorts = [cerep.Cohort(c.cra, c.begin, c.end, c.counts, c.withdrawn, None, None, c.size, True) for c in _cohorts(6)]
    b = pc.panel_correlation(cohorts)
    assert b["status"] == "unavailable" and b["by_grade"] is None and "tab 2" in b["error"]


def test_a_fit_the_engine_does_not_call_converged_shows_no_number(monkeypatch):
    real = pc.fit_panel_asrf

    def not_converged(*a, **k):
        import dataclasses
        f = real(*a, **k)
        return dataclasses.replace(f, converged=False, flags=(*f.flags, "optimiser_not_converged"))

    monkeypatch.setattr(pc, "fit_panel_asrf", not_converged)
    b = pc.panel_correlation(_cohorts())
    assert b["status"] == "not_converged" and "optimiser_not_converged" in b["flags"] and b["by_grade"] is None
    assert "optimiser_not_converged" in b["error"]


def test_the_block_is_deterministic_and_json_safe():
    one, two = pc.panel_correlation(_cohorts()), pc.panel_correlation(_cohorts())
    assert json.dumps(one, sort_keys=True, allow_nan=False) == json.dumps(two, sort_keys=True, allow_nan=False)


def test_a_grade_year_without_ratings_is_a_missing_cell_never_filled():
    cohorts = _cohorts()
    size = cohorts[3].size.copy(); size[6] = 0.0
    d = cohorts[3].defaulted.copy(); d[6] = 0.0
    import dataclasses
    cohorts[3] = dataclasses.replace(cohorts[3], size=size, defaulted=d, defaulted_cohort=size)
    b = pc.panel_correlation(cohorts)
    assert b["n_missing"] == 1 and b["status"] == "fitted"


# ---------------------------------------------------------------------------------------------------------------------
# the committed documents


def _doc(vid: str) -> dict:
    return json.loads((DERIVED / f"{vid}.json").read_text(encoding="utf-8"))["outputs"]


@pytest.mark.parametrize("vid", sorted(AGENCIES))
def test_every_committed_agency_carries_the_block_and_its_intervals_recompute(vid):
    o = _doc(vid)
    b = o["panel_correlation"]
    assert b["status"] == "fitted" and b["definition"] == "d2" and b["by_grade"] and len(b["by_grade"]) == 7
    assert b["n_years"] == len(o["cohorts"]) == b["cohorts"]
    lra = o["lra"]["d2"]
    for row in b["by_grade"]:
        assert (row["defaults"], row["n"]) == (lra["defaults"][row["grade"]], lra["n"][row["grade"]])
        if row["status"] == "not_identified":
            assert row["default_correlation"] is None and row["intervals"] is None and row["reason"]
            continue
        assert 0.0 <= row["default_correlation"] <= 1.0
        for i in row["intervals"]:
            w = intervals.pd_wald(np.array([row["defaults"]]), np.array([row["n"]]), level=i["level"], rho=row["default_correlation"])
            # the document holds ten significant digits (``compact``), the engine's call here its full ones
            assert i["wald"]["lower"] == pytest.approx(float(w["lower"][0]), rel=1e-8, abs=1e-12)
            assert i["wald"]["upper"] == pytest.approx(float(w["upper"][0]), rel=1e-8, abs=1e-12)


@needs_cerep
@pytest.mark.parametrize("vid", ["fitch"])
def test_the_committed_block_recomputes_from_the_cerep_answers(vid):
    got = cerep.read_agency(Path(DATA), AGENCIES[vid], c04.YEARS, c04.SEMESTER_YEARS, source_id=c04.CEREP_SOURCE, windows=())
    years = base._checked(AGENCIES[vid], got["annual"], "annual")
    assert compact(pc.panel_correlation(years)) == _doc(vid)["panel_correlation"]


# ---------------------------------------------------------------------------------------------------------------------
# the finding and the case page, from the baked numbers (decision 5 of the unit)


@pytest.mark.parametrize("vid", sorted(AGENCIES))
def test_the_finding_names_what_the_estimate_changes_from_the_baked_numbers(vid):
    doc = json.loads((DERIVED / f"{vid}.json").read_text(encoding="utf-8"))
    changes = pc.conclusion_changes(doc["outputs"])
    found = [f for f in doc["findings"] if f["id"] == "F-PANEL-CORR"]
    assert len(found) == 1 and found[0]["evidence"] == ["design:panel_correlation"]
    en, es = found[0]["title"]["en"], found[0]["title"]["es"]
    assert changes is not None
    for z in changes["wald_lower"]:
        if z["estimated"] == 0:
            assert c04.GRADES[z["grade"]] in en and c04.GRADES[z["grade"]] in es
    assert ("falls to 0" in en) == bool(changes["wald_lower"]) and ("cae a 0" in es) == bool(changes["wald_lower"])
    assert "divided by the correlation" in en and "dividido por la correlación" in es


def test_the_case_pages_panel_block_is_the_generated_one():
    from pipeline.cases import c04_page

    text = (ROOT / "docs" / "cases" / "C04.md").read_text(encoding="utf-8")
    a, b = text.index(c04_page.PANEL_START) + len(c04_page.PANEL_START), text.index(c04_page.PANEL_END)
    assert text[a:b].replace("\r\n", "\n") == "\n" + c04_page.panel_block(ROOT / "data" / "derived")
