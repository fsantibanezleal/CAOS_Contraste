"""The Chilean credit-risk satellites of C18 (CT-1843 to CT-1856; docs/design/features/c18/requirements.md): the grids of Tables 4 to 7 of WP 801 less LTV and
terms of trade, the fetch of the CMF and BDE files, the quarterly panel, OLS equation by equation, the projection under the stress paths, the panel quantile
satellite, the missing-data behaviour and the committed variant. The tests that read the raw files skip where the device data root lacks them; the tests of
the committed document and of the contract run everywhere."""
from __future__ import annotations

import copy
import json
import math
import os
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from c18_support import C18, ROOT, data_root, semantics

from pipeline.cases.c18 import bake, chile_document, chile_fetch, chile_fit, chile_panel
from pipeline.cases.c18 import chile_params as CP
from pipeline.cases.c18 import params as P
from pipeline.core.schemas import SchemaViolation, validate_document
from pipeline.io import bcch, cmf

VID = P.FILE_NAMES["chile"]


def _chile_root() -> Path | None:
    cand = os.environ.get("CONTRASTE_DATA") or str(data_root() or "")
    if cand and (Path(cand) / "raw" / CP.CMF_FOLDER / "provenance.json").exists() and (Path(cand) / "raw" / CP.BDE_FOLDER / "provenance.json").exists():
        return Path(cand)
    return None


_ROOT = _chile_root()
requires_chile = pytest.mark.skipif(_ROOT is None, reason="the CMF and BCCh Chilean-satellite raw files are not in the device data root")


def committed() -> dict:
    return json.loads((C18 / f"{VID}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def built():
    return chile_document.build(_ROOT, "test")


@pytest.fixture(scope="module")
def panel():
    return chile_panel.build(_ROOT)


# ------------------------------------------------------------------------------------------------ the grids (CT-1843)

#: Tables 5 to 7 of WP 801 as printed, less the loan-to-value row (and there is no terms-of-trade row in them), in the paper's names
PRINTED = {
    ("prov", "commercial"): ["own", "Delta%Colocaciones(M)", "Delta%IMACEC(A)", "STIR", "Delta%(TCO/UF)(A)"],
    ("prov", "consumer"): ["own", "Delta%Colocaciones(M)", "Delta%IMACEC(A)", "MTIR", "Delta%Desempleo(M)"],
    ("prov", "housing"): ["own", "Delta%Colocaciones(M)", "Delta%IMACEC(A)", "Delta%IPV(A)", "Ln(LTV)"],
    ("wo", "commercial"): ["own", "Delta%IMACEC(A)", "Desempleo"],
    ("wo", "consumer"): ["own", "Delta%IMACEC(A)", "Desempleo"],
    ("wo", "housing"): ["own", "Desempleo"],
    ("loans", "commercial"): ["own", "(Prov-Castigos)/Colocaciones(-1)", "Delta%IMACEC(M)", "STIR", "Delta%(TCO/UF)(A)"],
    ("loans", "consumer"): ["own", "(Prov-Castigos)/Colocaciones(-1)", "Delta%IMACEC(A)", "MTIR"],
    ("loans", "housing"): ["own", "(Prov-Castigos)/Colocaciones(-1)", "Delta%IMACEC(A)", "LTIR", "Delta%IPV(M)"],
}
NAME = {"own": "own", "Delta%Colocaciones(M)": "loans", "(Prov-Castigos)/Colocaciones(-1)": "prov", "Delta%IMACEC(A)": "d_imacec_a", "Delta%IMACEC(M)": "d_imacec_m",
        "STIR": "stir", "MTIR": "mtir", "LTIR": "ltir", "Delta%(TCO/UF)(A)": "d_fx_a", "Delta%Desempleo(M)": "d_unemployment_m", "Desempleo": "unemployment",
        "Delta%IPV(A)": "d_ipv_a", "Delta%IPV(M)": "d_ipv_m", "Ln(LTV)": None}


def test_the_grids_are_tables_5_to_7_as_printed_less_ltv_and_terms_of_trade() -> None:
    assert set(CP.GRID["prov"]) == set(CP.GRID["wo"]) == set(CP.GRID["loans"]) == {"commercial", "consumer", "housing"}
    for (var, port), printed in PRINTED.items():
        want = [NAME[p] for p in printed if NAME[p] is not None]
        assert CP.GRID[var][port]["regressors"] == want, (var, port)
        assert CP.GRID[var][port]["omitted"] == (["ln_ltv"] if "Ln(LTV)" in printed else []), (var, port)
        assert CP.GRID[var][port]["table"] == {"prov": 5, "wo": 6, "loans": 7}[var]
    every = {r for g in CP.GRID.values() for p in g.values() for r in p["regressors"]}
    assert not any("ltv" in r or "tot" in r or "terms" in r for r in every)
    assert len(CP.EQUATIONS) == 9


def test_adversarial_ct1843_a_dropped_regressor_or_an_added_ltv_term_no_longer_matches_the_printed_tables() -> None:
    import copy

    for var, port in PRINTED:
        dropped = copy.deepcopy(CP.GRID[var][port]["regressors"])[:-1]
        assert dropped != [NAME[p] for p in PRINTED[(var, port)] if NAME[p] is not None]
        added = [*CP.GRID[var][port]["regressors"], "ln_ltv"]
        assert added != [NAME[p] for p in PRINTED[(var, port)] if NAME[p] is not None]


def test_every_divergence_from_the_paper_is_stated_in_both_languages() -> None:
    ids = [i for i, _ in CP.DIVERGENCES]
    assert len(ids) == len(set(ids)) >= 10
    for _, s in CP.DIVERGENCES:
        assert s["en"].strip() and s["es"].strip() and s["en"] != s["es"]


# ------------------------------------------------------------------------------------------------ the fetch (CT-1844)

MES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"]


def listing_html(first: tuple[int, int], last: tuple[int, int], mislabel: dict[tuple[int, int], str] | None = None) -> str:
    """The page's links, newest first, from ``last`` down to ``first`` (year, month); ``mislabel`` replaces the printed label of a month."""
    out, (y, m) = [], last
    while (y, m) >= first:
        label = (mislabel or {}).get((y, m), f"{MES[m - 1]} {y}")
        out.append(f'<a href="x/{y}-{m:02d}_recurso_1.zip" class="d" aria-label="Descargar {label} (zip, 1 MB)">z</a>')
        y, m = (y, m - 1) if m > 1 else (y - 1, 12)
    return "".join(out)


HTML = listing_html((2019, 1), (2020, 4), {(2019, 3): "Marzo 2020"})


def test_the_listing_corrects_the_month_the_page_prints_twice_and_keeps_the_printed_label() -> None:
    listing, printed = cmf.parse_listing(HTML)
    assert sorted(listing) == [f"{y}-{m:02d}" for y, m in [(2019, k) for k in range(1, 13)] + [(2020, k) for k in range(1, 5)]]
    assert listing["2019-03"].endswith("2019-03_recurso_1.zip") and list(printed.values()) == ["Marzo 2020"]


def test_adversarial_ct1844_a_label_that_is_not_a_month_and_a_gap_the_neighbours_do_not_explain_are_refused() -> None:
    with pytest.raises(ValueError):
        cmf.parse_listing(HTML.replace("Abril 2020", "Trimestre 2020"))
    with pytest.raises(ValueError):                                          # a gap the neighbours do not explain is never read as a correction
        cmf.parse_listing(listing_html((2019, 1), (2020, 4), {(2019, 3): "Marzo 2020", (2019, 6): "Mayo 2018"}))


def test_the_cmf_fetch_writes_each_zip_with_its_record_keeps_a_present_one_and_refuses_a_gap(tmp_path: Path) -> None:
    html = listing_html((2021, 1), (2021, 3))
    calls: list[str] = []

    def download(url: str) -> bytes:
        calls.append(url)
        return html.encode() if url == cmf.PAGE else f"zip:{url}".encode()

    rows = cmf.fetch(tmp_path, "2021-03", "2021-01", today="2026-12-06", download=download)
    assert [r["name"] for r in rows] == ["balance-2021-01.zip", "balance-2021-02.zip", "balance-2021-03.zip"]
    assert all(len(r["sha256"]) == 64 and r["bytes"] > 0 and r["retrieved"] == "2026-12-06" for r in rows)
    n = len(calls)
    cmf.fetch(tmp_path, "2021-03", "2021-01", download=download)
    assert len(calls) == n + 1, "a month on disk and in the record is not downloaded again (only the listing page is)"
    with pytest.raises(ValueError, match="gap"):
        cmf.fetch(tmp_path, "2021-04", "2021-01", download=download)
    (tmp_path / "raw" / CP.CMF_FOLDER / "balance-2021-02.zip").write_bytes(b"changed")
    with pytest.raises(ValueError):
        cmf.load_provenance(tmp_path)


def test_adversarial_ct1844_the_bde_fetch_is_paced_records_no_credentials_and_names_the_series_it_stops_on(tmp_path: Path) -> None:
    sent: list[str] = []

    def transport(url: str) -> bytes:
        sent.append(url)
        return json.dumps({"Codigo": 0, "Descripcion": "ok", "Series": {"seriesId": "s", "descripEsp": "d", "descripIng": "d", "Obs": []}}).encode("latin-1")

    pauses: list[float] = []
    ticks = iter(np.arange(0.0, 100.0, 0.01))
    rows = chile_fetch.fetch_bde(tmp_path, "the-user", "the-secret", today="2026-12-06", transport=transport, sleep=pauses.append, clock=lambda: next(ticks))
    assert len(rows) == len(CP.BDE_SERIES) == len(sent)
    assert pauses and all(0 < p <= bcch.MIN_INTERVAL for p in pauses)
    text = (tmp_path / "raw" / CP.BDE_FOLDER / chile_fetch.PROVENANCE).read_text(encoding="utf-8")
    assert "the-user" not in text and "the-secret" not in text
    assert all(sent[0].split("?")[0] in r["url"] for r in rows)

    def refuse(url: str) -> bytes:
        return json.dumps({"Codigo": -50, "Descripcion": "no", "Series": {}}).encode("latin-1")

    with pytest.raises(bcch.BcchError) as exc:
        chile_fetch.fetch_bde(tmp_path / "b", "the-user", "the-secret", transport=refuse, sleep=lambda s: None)
    assert "the-secret" not in str(exc.value) and "the-user" not in str(exc.value) and next(iter(CP.BDE_SERIES)) in str(exc.value)


# ------------------------------------------------------------------------------------------------ missing data (CT-1855)


def test_adversarial_ct1855_without_its_raw_files_the_block_is_absent_with_the_reason(tmp_path: Path) -> None:
    with pytest.raises((chile_panel.Absent, FileNotFoundError)) as exc:
        chile_document.build(tmp_path / "empty", "test")
    assert "fetch" in str(exc.value) or "not" in str(exc.value)


@requires_chile
def test_adversarial_ct1844_a_raw_file_that_differs_from_its_record_stops_the_block(tmp_path: Path) -> None:
    import shutil

    for folder in (CP.BDE_FOLDER,):
        shutil.copytree(_ROOT / "raw" / folder, tmp_path / "raw" / folder)
    (tmp_path / "raw" / CP.CMF_FOLDER).mkdir(parents=True)
    shutil.copy(_ROOT / "raw" / CP.CMF_FOLDER / "provenance.json", tmp_path / "raw" / CP.CMF_FOLDER / "provenance.json")
    victim = next((tmp_path / "raw" / CP.BDE_FOLDER).glob("*.json"))
    if victim.name == chile_fetch.PROVENANCE:
        victim = [p for p in (tmp_path / "raw" / CP.BDE_FOLDER).glob("*.json") if p.name != chile_fetch.PROVENANCE][0]
    victim.write_bytes(victim.read_bytes() + b" ")
    with pytest.raises((chile_panel.Absent, ValueError, FileNotFoundError)):
        chile_document.build(tmp_path, "test")


def test_adversarial_ct1855_the_bake_leaves_the_chilean_variant_out_with_its_reason_when_the_block_is_absent(monkeypatch: pytest.MonkeyPatch) -> None:
    def absent(*a, **k):
        raise chile_panel.Absent("the CMF files are not in the data root")

    monkeypatch.setattr(chile_document, "build", absent)
    doc, prov, values, why = bake.chile_block("nowhere", "test", 42, {"lane": "precompute", "reasons": []})
    assert doc is None and prov == {} and values == {}
    assert "absent" in why and "chile_fetch" in why and "--cmf" in why


# ------------------------------------------------------------------------------------------------ the panel and the fits (CT-1846 to CT-1849)


@requires_chile
def test_the_provisions_variable_is_the_change_of_the_stock_over_the_lagged_loans_and_the_expense_is_the_cross_check(panel) -> None:
    for port in CP.PORTFOLIOS:
        s = panel.system[port]
        want = (s["stock"] - s["stock"].shift(1)) / s["loans"].shift(1)
        ok = want.notna() & s["prov"].notna()
        assert ok.sum() > 60
        assert np.allclose(s["prov"][ok], want[ok], rtol=1e-12, atol=1e-15), port
        wo = s["writeoffs"] / s["loans"].shift(1)
        k = wo.notna() & s["wo"].notna()
        assert np.allclose(s["wo"][k], wo[k], rtol=1e-12, atol=1e-15), port
    ident = [c for c in chile_document.cross_check_block(panel)]
    assert all(c["correlation"] > 0.5 and c["n_quarters"] >= 40 for c in ident)


@requires_chile
def test_the_panel_starts_where_the_cmf_reports_by_portfolio_and_never_fills_a_missing_quarter(panel) -> None:
    assert min(q for q in panel.quarters if q >= CP.CMF_PORTFOLIO_FIRST) == CP.CMF_PORTFOLIO_FIRST
    assert panel.macro["unemployment"].loc[:"2010-03-31"].isna().all()                      # the INE series starts in 2010-03: nothing before is invented
    assert panel.macro["unemployment"].loc["2010-06-30":].notna().all()
    assert panel.notes["cpi_splice"]["ratio_spread"] < 0.02


def test_adversarial_ct1847_ols_equals_statsmodels_and_a_rank_deficient_design_is_not_fitted() -> None:
    rng = np.random.default_rng(7)
    x = np.column_stack([np.ones(60), rng.normal(size=(60, 3))])
    y = x @ np.array([0.3, 1.0, -0.5, 0.2]) + rng.normal(scale=0.4, size=60)
    beta, se, sigma, r2, bic = chile_fit.ols(y, x)
    # the independent reference: the normal equations solved by a QR least squares, the classical covariance written out
    ref, *_ = np.linalg.lstsq(x, y, rcond=None)
    rss = float(((y - x @ ref) ** 2).sum())
    s2 = rss / (60 - 4)
    assert np.allclose(beta, ref, atol=1e-10) and np.allclose(se, np.sqrt(np.diag(s2 * np.linalg.inv(x.T @ x))), atol=1e-10)
    assert math.isclose(r2, 1 - rss / float(((y - y.mean()) ** 2).sum()), rel_tol=1e-10) and math.isclose(sigma, math.sqrt(s2), rel_tol=1e-10)
    assert math.isclose(bic, 60 * math.log(rss / 60) + 4 * math.log(60), rel_tol=1e-10)
    with pytest.raises(chile_fit.NotFitted):
        chile_fit.ols(y[:3], x[:3])


@requires_chile
def test_each_equation_equals_statsmodels_on_the_committed_design_and_the_own_lag_is_one_quarter(built, panel) -> None:
    assert len(built.outputs["equations"]) == 9
    for var, port in CP.EQUATIONS:
        eq = chile_fit.fit_equation(panel, var, port)
        ref, *_ = np.linalg.lstsq(eq.x, eq.y, rcond=None)
        s2 = float(((eq.y - eq.x @ ref) ** 2).sum()) / (len(eq.y) - eq.x.shape[1])
        assert np.allclose(eq.estimate, ref, atol=1e-9) and np.allclose(eq.std_error, np.sqrt(np.diag(s2 * np.linalg.inv(eq.x.T @ eq.x))), atol=1e-9), (var, port)
        assert eq.own_lag == 1 and "own" in eq.names and not any(n.startswith("own_") for n in eq.names)
        e = next(x for x in built.outputs["equations"] if x["equation_id"] == eq.key)
        assert [c["estimate"] for c in e["coefficients"]] == [float(b) for b in eq.estimate]
        lags = {b["own_lag"]: b for b in e["bic_by_own_lag"]}
        assert sorted(lags) == [1, 2, 3, 4] and sum(b["lowest"] for b in lags.values()) == 1
        assert len({b["n_obs"] for b in lags.values()}) == 1, "the BIC sensitivity compares the lags on one sample"


@requires_chile
def test_the_sign_checks_are_the_engines_and_a_wrong_sign_is_reported_not_tuned_away(built) -> None:
    rows = [t for t in built.tests if t["test_id"] == "stress.sensitivity_monotonicity"]
    assert sorted(t["segment"] for t in rows) == sorted(e["equation_id"] for e in built.outputs["equations"])
    for t, e in zip(sorted(rows, key=lambda t: t["segment"]), sorted(built.outputs["equations"], key=lambda e: e["equation_id"]), strict=True):
        assert t["statistic"] == e["sign_check"]["wrong_signs"] and t["light"] == e["sign_check"]["light"]
    assert all(c["expected_sign"] in ("positive", "negative", "none") for e in built.outputs["equations"] for c in e["coefficients"])


# ------------------------------------------------------------------------------------------------ the projection (CT-1850 to CT-1852)


@requires_chile
def test_the_credit_risk_figure_is_the_expense_over_eight_quarters_beside_the_base_and_it_is_deterministic(built, panel) -> None:
    pr = built.outputs["projection"]
    assert pr["horizon_quarters"] == 8 and len(pr["quarters"]) == 8
    for p in pr["portfolios"]:
        for side in ("base", "stress"):
            assert len(p[side]["provisions_expense_clp_m"]) == 8
            assert math.isclose(p[side]["cumulative_expense_clp_m"], sum(p[side]["provisions_expense_clp_m"]), rel_tol=1e-12)
    assert math.isclose(pr["total"]["stress_clp_m"], sum(p["cumulative"]["stress_clp_m"] for p in pr["portfolios"]), rel_tol=1e-12)
    eqs = {f"{v}-{pt}": chile_fit.fit_equation(panel, v, pt) for v, pt in CP.EQUATIONS}
    jump = chile_fit.jump_off(panel)
    paths = chile_fit.scenario_paths(panel, jump)
    a, b = (chile_fit.simulate(eqs, jump, paths["stress"]) for _ in range(2))
    assert all(np.array_equal(a[p][k], b[p][k]) for p in a for k in a[p])


@requires_chile
def test_the_stress_paths_are_the_ones_the_brief_names(built, panel) -> None:
    sc = {p["regressor"]: p for p in built.outputs["scenario"]["paths"]}
    last = {x["name"]: x["value"] for x in built.outputs["scenario"]["jump_off"]["last_observed"]}
    assert np.allclose(np.array(sc["stir"]["stress"]) - np.array(sc["stir"]["base"]), CP.SHORT_RATE_STEP_PP)
    assert np.allclose(np.array(sc["ltir"]["stress"]) - np.array(sc["ltir"]["base"]), CP.LONG_RATE_STEP_PP)
    assert np.allclose(sc["stir"]["base"], last["stir"]) and np.allclose(sc["unemployment"]["base"], last["unemployment"])
    assert np.allclose(sc["d_unemployment_m"]["base"], 0.0)                                  # the base holds the last observed value
    fx = np.array(sc["d_fx_a"]["stress"])
    assert fx[0] > sc["d_fx_a"]["base"][0] and np.allclose(fx[4:], sc["d_fx_a"]["base"][4:])  # the 20 percent depreciation lifts the annual change until its anniversary
    assert np.allclose(sc["mtir"]["stress"], sc["mtir"]["base"])                             # the medium rate is held under both paths


# ------------------------------------------------------------------------------------------------ the panel quantile satellite (CT-1853)


@requires_chile
def test_the_panel_quantile_is_the_engines_two_step_fit_with_the_entity_bootstrap_and_is_labelled_by_the_panel_shape(built, panel) -> None:
    from riskvalidation.stress import panel_quantile as pq_mod

    q = next(p for p in built.outputs["panel_quantile"] if p["portfolio"] == "housing")
    eq = chile_fit.fit_equation(panel, "prov", "housing")
    data = chile_fit.bank_panel(panel, eq)
    fit = pq_mod.fit_panel_quantile(data.y, data.x, data.entity, taus=tuple(q["taus"]), method="two_step")
    for k, t in enumerate(q["taus"]):
        assert np.allclose(q["coefficients"][k]["values"], fit.coef[k], atol=1e-10), t
    assert q["n_banks"] == fit.n and q["n_obs"] == fit.n_obs and q["method"] == "two_step"
    assert q["bootstrap"]["scheme"] == "entity" and q["bootstrap"]["n_boot"] == CP.PANEL_BOOT
    assert q["wide_panel"] == bool(fit.wide_panel)
    for p in built.outputs["panel_quantile"]:
        if p["wide_panel"]:
            assert p["bootstrap"]["heuristic"] is True


@requires_chile
def test_the_panel_excludes_aggregates_and_lists_each_reporting_break(built) -> None:
    for p in built.outputs["panel_quantile"]:
        assert not {"900", "970", "980", "999"} & {b["bank"] for b in p["banks"]}
        assert all(len(b["quarters"]) >= CP.PANEL_MIN_QUARTERS - len(p["exclusions"]["reporting_breaks"]) for b in p["banks"])
        assert abs(sum(w["weight"] for w in p["weights"]) - 1.0) < 1e-9


# ------------------------------------------------------------------------------------------------ the committed variant (CT-1854 to CT-1856)


def test_the_committed_variant_validates_against_its_schema_and_the_semantics() -> None:
    doc = committed()
    validate_document(f"data/derived/C18/{VID}.json", doc)
    assert semantics().violations(doc) == []
    o = doc["outputs"]
    assert o["kind"] == "chile" and o["label"] == "chilean-calibration" and doc["variant_id"] == VID
    assert len(o["equations"]) == 9 and len(o["panel_quantile"]) == 3 and o["projection"]["horizon_quarters"] == 8
    assert {i["source"] for i in doc["provenance"]["inputs"]} == {"bcch-bde", "cmf-web"}
    assert all(v["value"] is None for v in doc["impact"].values())


def test_the_committed_variant_carries_both_languages_in_every_statement_and_the_divergences() -> None:
    o = committed()["outputs"]
    assert len(o["divergences"]) == len(CP.DIVERGENCES)
    for d in o["divergences"]:
        assert d["statement"]["en"] and d["statement"]["es"]
    for f in committed()["findings"]:
        assert f["title"]["en"] and f["title"]["es"] and f["title"]["en"] != f["title"]["es"]


def test_the_committed_panel_gives_back_the_provisions_identity_without_the_raw_files() -> None:
    pn = committed()["outputs"]["panel"]
    for port, s in pn["system"].items():
        n = 0
        for t in range(1, len(pn["quarters"])):
            if None in (s["stock"][t], s["stock"][t - 1], s["loans"][t - 1], s["prov"][t]):
                continue
            assert math.isclose(s["prov"][t], (s["stock"][t] - s["stock"][t - 1]) / s["loans"][t - 1], rel_tol=1e-9, abs_tol=1e-12), (port, t)
            n += 1
        assert n > 60


def test_adversarial_a_planted_error_in_the_variant_is_refused_by_the_schema_or_the_semantics() -> None:
    base = committed()
    sem = semantics()
    wrong_sign = copy.deepcopy(base)
    e = wrong_sign["outputs"]["equations"][0]
    e["sign_check"]["wrong_signs"] += 1
    assert sem.violations(wrong_sign)
    total = copy.deepcopy(base)
    total["outputs"]["projection"]["total"]["stress_clp_m"] *= 1.1
    assert sem.violations(total)
    crossing = copy.deepcopy(base)
    qs = crossing["outputs"]["panel_quantile"][0]["projection"]["quantiles"]
    qs[0]["base"][0], qs[-1]["base"][0] = qs[-1]["base"][0] + 1.0, qs[0]["base"][0]
    assert sem.violations(crossing)
    extra = copy.deepcopy(base)
    extra["outputs"]["units"]["extra"] = "x"
    with pytest.raises(SchemaViolation):
        validate_document(f"data/derived/C18/{VID}.json", extra)
    cut = copy.deepcopy(base)
    del cut["outputs"]["equations"][0]["holdout"]
    with pytest.raises(SchemaViolation):
        validate_document(f"data/derived/C18/{VID}.json", cut)
    hold = copy.deepcopy(base)
    hold["outputs"]["equations"][0]["holdout"]["rmse"] *= 2
    assert sem.violations(hold), "CT-1849: the hold-out error is the error of its quarters"
    step = copy.deepcopy(base)
    next(p for p in step["outputs"]["scenario"]["paths"] if p["regressor"] == "stir")["stress"][0] += 1.0
    assert sem.violations(step), "CT-1850: the short rate steps up by the declared 300 basis points"
    ident = copy.deepcopy(base)
    ident["outputs"]["panel"]["system"]["commercial"]["stock"][-1] *= 1.01
    assert sem.violations(ident), "CT-1846: the provisions variable is the change of the stock over the lagged loans"
    heur = copy.deepcopy(base)
    heur["outputs"]["panel_quantile"][0]["wide_panel"] = True
    heur["outputs"]["panel_quantile"][0]["bootstrap"]["heuristic"] = False
    assert sem.violations(heur), "a wide panel's interval must be labelled heuristic"


def test_the_manifest_lists_the_variant_its_sources_and_its_ranges_and_the_unit_pair_judges_the_holdout() -> None:
    man = json.loads((ROOT / "data" / "derived" / "manifests" / "C18.json").read_text(encoding="utf-8"))
    assert VID in {v["variant_id"] for v in man["artifacts"]}
    assert {"bcch-bde", "cmf-web"} <= set(man["sources"])
    assert set(bake.CHILE_EXPECT) <= set(man["expect"])
    pairs = json.loads((ROOT / "data-pipeline" / "config" / "unit_pairs.json").read_text(encoding="utf-8"))
    rows = pairs["C18"]["pairs"]
    mine = [p for p in rows if p["file"].endswith(f"{VID}.json")]
    assert mine and all(p["kind"] == "series" and p["unit"] for p in mine)


@requires_chile
def test_adversarial_ct1852_the_committed_variant_is_what_the_raw_files_give(built) -> None:
    doc = committed()
    assert doc["outputs"]["projection"] == json.loads(json.dumps(built.outputs["projection"]))
    assert doc["outputs"]["equations"] == json.loads(json.dumps(built.outputs["equations"]))


def test_the_case_page_section_names_each_divergence_the_paper_tables_and_the_sources_with_their_attribution() -> None:
    from pipeline.cases.c18 import page
    from pipeline.io import sources as registry

    reg = registry.load()
    assert page.ATTRIBUTION == {k: reg[k].attribution for k in ("bcch-bde", "cmf-web")}
    text = "\n".join(page.chile_lines(committed()))
    for d in committed()["outputs"]["divergences"]:
        assert d["statement"]["en"] in text
    for needle in ("WP 801", "Tables 4 to 7", "Stress over base", "Fuente: Banco Central de Chile", "Fuente: Comisión para el Mercado Financiero", "heuristic"):
        assert needle in text, needle
    assert "C18" in reg["cmf-web"].cases


@requires_chile
def test_adversarial_ct1845_a_missing_quarter_stays_missing_and_is_never_filled(panel) -> None:
    pn = committed()["outputs"]["panel"]
    i = pn["quarters"].index("2010-06-30")
    assert all(v is None for v in pn["macro"]["unemployment"][:i]) and all(v is not None for v in pn["macro"]["unemployment"][i:])
    assert pn["quarters"][0] == CP.CMF_PORTFOLIO_FIRST
    assert all(pn["system"][p]["prov"][0] is None for p in pn["system"]), "the first quarter has no previous stock: its rate is missing, not zero"


def test_adversarial_ct1856_a_chilean_result_outside_its_declared_range_stops_the_bake() -> None:
    from pipeline.core import expect

    ok = {"chile_stress_over_base_expense": 1.01, "chile_base_expense_over_loans": 0.03}
    assert set(expect.check("C18", bake.CHILE_EXPECT, ok)) == set(bake.CHILE_EXPECT)
    for name, bad in (("chile_stress_over_base_expense", 7.0), ("chile_base_expense_over_loans", 0.9)):
        with pytest.raises(expect.ExpectationError):
            expect.check("C18", bake.CHILE_EXPECT, {**ok, name: bad})
