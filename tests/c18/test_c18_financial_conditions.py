"""BL-092 and BL-106: the growth-at-risk rung of C18 on the Chicago Fed National Financial Conditions Index.

The registered source and its terms, the reader and its quarterly aggregation on a fixed fixture (the weekly index is averaged within each quarter by the
Friday that ends the week, the convention of the paper), the rung on the index (known truth on a synthetic history first, no look-ahead), the series the
committed document carries (only as far as the licence class allows) and the finding rewritten from the numbers.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from c18_support import C18, ROOT, data_root

from pipeline.cases.c18 import fed
from pipeline.cases.c18 import params as P
from pipeline.cases.c18 import stress_rungs as sr
from pipeline.io import nfci, sba
from pipeline.io import sources as registry

GFC, COVID = sr.WINDOWS
HEADER = "Friday_of_Week,NFCI,ANFCI,Risk,Credit,Leverage,Nonfinancial_Leverage\n"
EM_DASH = chr(0x2014)


def weekly_csv(path: Path, first: str, n: int, values: list[float] | None = None, skip: set[int] | None = None) -> Path:
    """A weekly file in the publisher's layout: Fridays from ``first``, one row per week (``skip`` leaves a week out)."""
    days = pd.date_range(first, periods=n, freq="7D")
    rows = []
    for i, d in enumerate(days):
        if skip and i in skip:
            continue
        v = float(i) if values is None else values[i]
        rows.append(f"{d.strftime('%m/%d/%Y')},{v},0.1,0.2,0.3,0.4,0.5\n")
    path.write_text(HEADER + "".join(rows), encoding="utf-8")
    return path


# ------------------------------------------------------------------------------------------------ the source and its terms


def test_the_index_is_registered_derived_only_with_its_terms_and_a_fetch_specification() -> None:
    reg = registry.load()
    s = reg[nfci.SOURCE_ID]
    assert s.klass == "derived-only" and not s.mirrorable and s.readable
    assert s.cases == ("C18",) and s.publisher == "Federal Reserve Bank of Chicago"
    assert "copyright" in s.licence.lower() and "Citation required" in s.licence and "2026-12-06" in s.licence
    assert s.landing == "https://www.chicagofed.org/research/data/nfci/current-data" and "Chicago" in s.attribution
    assert s.fetch_kind == "http" and [f.name for f in s.files] == [nfci.NAME] and s.files[0].url == nfci.URL
    assert registry.assert_case_inputs("C18", [nfci.SOURCE_ID], reg)


def test_the_manifest_row_pins_the_hash_of_the_file_in_the_data_root() -> None:
    row = json.loads((ROOT / "data" / "sources" / "manifest.json").read_text(encoding="utf-8"))["sources"][nfci.SOURCE_ID]
    assert row["class"] == "derived-only" and row["files"][0]["name"] == nfci.NAME and len(row["files"][0]["sha256"]) == 64
    root = data_root()
    if root is None:
        pytest.skip("the device data root is not set")
    path = Path(root) / "raw" / nfci.FOLDER / nfci.NAME
    assert hashlib.sha256(path.read_bytes()).hexdigest() == row["files"][0]["sha256"] and path.stat().st_size == row["files"][0]["bytes"]


# ------------------------------------------------------------------------------------------------ the reader and the aggregation


def test_the_weekly_file_is_read_by_the_friday_that_ends_each_week(tmp_path: Path) -> None:
    w = nfci.read_weekly(weekly_csv(tmp_path / "n.csv", "2020-01-03", 14))
    assert list(w.columns) == ["friday", "nfci"] and len(w) == 14
    assert w["friday"].iloc[0] == "2020-01-03" and w["friday"].iloc[-1] == "2020-04-03" and w["nfci"].iloc[3] == 3.0


def test_a_week_belongs_to_the_quarter_of_the_friday_that_ends_it_and_the_quarter_is_the_mean_of_its_weeks(tmp_path: Path) -> None:
    # Fridays 2019-12-27 to 2020-07-10 (28 weeks), value = the week number: 2020 Q1 holds Jan 3 to Mar 27 (13 weeks), Q2 holds Apr 3 to Jun 26 (13 weeks)
    w = nfci.read_weekly(weekly_csv(tmp_path / "n.csv", "2019-12-27", 28))
    q = nfci.quarterly(w)
    t = q.table.set_index("quarter_end")
    assert list(t.index) == ["2020-03-31", "2020-06-30"]
    assert t.loc["2020-03-31", "weeks"] == 13 and t.loc["2020-03-31", "value"] == pytest.approx(np.mean(range(1, 14)))     # Jan 3 is week 1
    assert t.loc["2020-06-30", "weeks"] == 13 and t.loc["2020-06-30", "value"] == pytest.approx(np.mean(range(14, 27)))    # Apr 3 is week 14, a week that started in Q1
    # the quarters at the two ends of the file are incomplete and listed with the reason, never averaged over what is there
    assert [d["quarter_end"] for d in q.dropped] == ["2019-12-31", "2020-09-30"]
    assert all("incomplete" in d["reason"] for d in q.dropped)


def test_a_quarter_with_fourteen_fridays_is_complete_at_fourteen(tmp_path: Path) -> None:
    w = nfci.read_weekly(weekly_csv(tmp_path / "n.csv", "2019-01-04", 70))          # 2019 Q1 has 13 Fridays, Q2 13, Q3 13, Q4 13 ... 2019-12-27 is the last of Q4
    q = nfci.quarterly(w)
    got = dict(zip(q.table["quarter_end"], q.table["weeks"], strict=True))
    assert got["2019-03-31"] == 13 and got["2019-09-30"] == 13
    w14 = nfci.read_weekly(weekly_csv(tmp_path / "m.csv", "2020-10-02", 40))        # 2020 Q4 has Oct 2 to Dec 25: 13 Fridays; 2021 Q1 has Jan 1 to Mar 26: 13
    assert nfci.quarterly(w14).table.iloc[0]["weeks"] == 13
    w_long = nfci.read_weekly(weekly_csv(tmp_path / "l.csv", "2021-06-25", 40))     # 2021 Q3 holds Jul 2 to Sep 24: 13; 2021 Q4 holds Oct 1 to Dec 31: 14 Fridays
    qq = nfci.quarterly(w_long).table.set_index("quarter_end")
    assert qq.loc["2021-12-31", "weeks"] == 14


def test_the_quarterly_mean_never_reads_a_week_after_the_quarter_end(tmp_path: Path) -> None:
    vals = [float(i) for i in range(28)]
    a = nfci.quarterly(nfci.read_weekly(weekly_csv(tmp_path / "a.csv", "2019-12-27", 28, vals)))
    later = [v + (100.0 if i >= 14 else 0.0) for i, v in enumerate(vals)]          # every week from Apr 3 on moves
    b = nfci.quarterly(nfci.read_weekly(weekly_csv(tmp_path / "b.csv", "2019-12-27", 28, later)))
    assert a.table.iloc[0].to_dict() == b.table.iloc[0].to_dict() and a.table.iloc[1]["value"] != b.table.iloc[1]["value"]


def test_a_missing_week_a_non_friday_and_a_bad_layout_are_refused_with_what_is_wrong(tmp_path: Path) -> None:
    with pytest.raises(nfci.NfciError, match="2020-01-24"):
        nfci.read_weekly(weekly_csv(tmp_path / "g.csv", "2020-01-03", 10, skip={3}))
    bad = tmp_path / "d.csv"
    bad.write_text(HEADER + "01/02/2020,0.1,0,0,0,0,0\n01/09/2020,0.2,0,0,0,0,0\n", encoding="utf-8")        # Thursdays
    with pytest.raises(nfci.NfciError, match="not a Friday"):
        nfci.read_weekly(bad)
    bad.write_text("date,value\n01/03/2020,1\n", encoding="utf-8")
    with pytest.raises(nfci.NfciError, match="layout"):
        nfci.read_weekly(bad)
    bad.write_text(HEADER + "01/03/2020,,0,0,0,0,0\n", encoding="utf-8")
    with pytest.raises(nfci.NfciError, match="2020-01-03"):
        nfci.read_weekly(bad)


def test_a_file_that_is_not_in_the_data_root_refuses_with_the_path_and_the_url(tmp_path: Path) -> None:
    with pytest.raises(sba.SourceUnavailable) as exc:
        nfci.read(tmp_path)
    assert nfci.NAME in str(exc.value) and "chicagofed.org" in str(exc.value)


# ------------------------------------------------------------------------------------------------ the rung on the index


def quarters_from(first: str, last: str) -> list[str]:
    out, q = [first], first
    while q != last:
        q = P.next_quarters(q, 1)[0]
        out.append(q)
    return out


def synthetic_history(seed: int = 3) -> pd.DataFrame:
    """Growth that falls with tighter conditions (the index) and rises with the term spread, from known coefficients."""
    qs = quarters_from("1976-03-31", "2025-12-31")
    n = len(qs)
    rng = np.random.default_rng(seed)
    fc, spread = np.zeros(n), np.zeros(n)
    for t in range(1, n):
        fc[t] = 0.8 * fc[t - 1] + rng.normal(0, 0.5)
        spread[t] = 0.8 * spread[t - 1] + rng.normal(0, 0.5)
    g = np.zeros(n)
    for t in range(1, n):
        g[t] = 2.0 - 0.9 * fc[t - 1] + 0.3 * spread[t - 1] + rng.normal(0, 1.0)
    return pd.DataFrame({"quarter_end": qs, "real_gdp_growth": g, "unemployment_rate": 6.0, "prime_rate": 8.0, "treasury_10y": 8.0 + spread, "financial_conditions": fc})


def test_the_declared_sign_of_the_index_is_negative_and_of_the_stand_in_positive() -> None:
    assert sr.GAR_EXPECTED_SIGN["financial_conditions"] == "negative" and sr.GAR_EXPECTED_SIGN["term_spread"] == "positive"
    assert sr.GAR_REGRESSORS == ("real_gdp_growth", "financial_conditions") and sr.GAR_STAND_IN_REGRESSORS == ("real_gdp_growth", "term_spread")


def test_growth_at_risk_on_the_index_recovers_a_known_negative_slope_and_is_scored_beside_the_unconditional_quantiles() -> None:
    h = synthetic_history()
    g = sr.gar_window(h, GFC)
    assert g["variable"] == "financial_conditions"
    median = next(c for c in g["coefficients"] if c["tau"] == 0.5)
    slope = next(t for t in median["terms"] if t["name"] == "financial_conditions")
    assert [t["name"] for t in median["terms"]] == ["intercept", "real_gdp_growth", "financial_conditions"] and slope["expected_sign"] == "negative"
    assert -1.6 < slope["estimate"] < -0.2 and median["sign_check"]["wrong_signs"] == len(median["sign_check"]["offending"])
    assert g["mean_pinball_ratio"] < 1.05 and [o["origin"] for o in g["origins"]][0] == "2007-12-31"
    s = sr.gar_window(h, GFC, variable="term_spread")
    assert s["variable"] == "term_spread" and [t["name"] for t in s["coefficients"][0]["terms"]] == ["intercept", "real_gdp_growth", "term_spread"]


def test_the_index_rung_reads_the_train_span_only_and_never_a_later_quarter() -> None:
    h = synthetic_history()
    a = sr.gar_window(h, GFC)
    h2 = h.copy()
    i = list(h2["quarter_end"]).index("2007-12-31") + 1
    h2.loc[i:, "financial_conditions"] += 3.0
    h2.loc[i:, "real_gdp_growth"] += 4.0
    b = sr.gar_window(h2, GFC)
    assert a["coefficients"] == b["coefficients"] and a["unconditional_quantiles"] == b["unconditional_quantiles"] and a["train_origins"] == b["train_origins"]
    assert a["origins"][1]["quantiles"] != b["origins"][1]["quantiles"]          # the episode's own index does drive the forecast
    # the origin 2007 Q4 uses the index of 2007 Q4, whatever follows
    assert a["origins"][0]["quantiles"] == b["origins"][0]["quantiles"]


def test_a_history_quarter_without_the_index_is_refused_never_filled() -> None:
    h = synthetic_history()
    q = pd.DataFrame({"quarter_end": h["quarter_end"].iloc[1:], "value": 0.0, "weeks": 13})
    with pytest.raises(ValueError, match="1976-03-31"):
        sr.with_financial_conditions(h.drop(columns=["financial_conditions"]), q)


def test_a_skewed_t_at_the_engines_upper_bound_of_the_degrees_of_freedom_says_so_and_a_failed_fit_stays_not_fitted(monkeypatch: pytest.MonkeyPatch) -> None:
    ok = sr.skewed_t_record(np.array([-1.5, 0.5, 2.5, 4.0, 5.5]), sr.GAR_TAUS)
    assert ok["status"] == "fitted" and ok["nu_at_upper_bound"] == (ok["nu"] >= sr.NU_UPPER_BOUND * (1 - 1e-6))

    def boom(*_a, **_k):
        raise OverflowError("math range error")

    monkeypatch.setattr(sr.rv_sm, "fit_skewed_t_to_quantiles", boom)
    bad = sr.skewed_t_record(np.array([-1.5, 0.5, 2.5, 4.0, 5.5]), sr.GAR_TAUS)
    assert bad == {"status": "not-fitted", "reason": "OverflowError: math range error"}


# ------------------------------------------------------------------------------------------------ the committed document


def committed() -> dict:
    return json.loads((C18 / "models-banco-andino.json").read_text(encoding="utf-8"))


def gar_block() -> dict:
    return next(m for m in committed()["model"] if m["id"] == sr.GAR_MODEL_ID)["details"]["growth_at_risk"]


def test_the_document_carries_the_index_quarterly_averages_and_no_weekly_row() -> None:
    fc = gar_block()["financial_conditions"]
    assert fc["source"] == nfci.SOURCE_ID and fc["source_class"] == "derived-only" and len(fc["sha256"]) == 64 and fc["retrieved"] >= "2026-12-06"
    assert fc["aggregation"]["en"] != fc["aggregation"]["es"] and "Friday" in fc["aggregation"]["en"] and "viernes" in fc["aggregation"]["es"]
    assert fc["vintage"]["en"] != fc["vintage"]["es"] and "real-time" in fc["vintage"]["en"]
    qs = fc["quarters"]
    assert qs[0]["quarter_end"] == "1976-03-31" and qs[-1]["quarter_end"] == P.JUMP_OFF and len(qs) == 200
    assert all(set(r) == {"quarter_end", "value", "weeks"} and 12 <= r["weeks"] <= 14 for r in qs)
    assert fc["incomplete_quarters_dropped"] and all(d["quarter_end"] not in {r["quarter_end"] for r in qs} for d in fc["incomplete_quarters_dropped"])
    assert "weekly" not in json.dumps(fc["quarters"])


def test_the_committed_quarters_are_the_quarterly_means_of_the_file_the_manifest_pins() -> None:
    root = data_root()
    if root is None:
        pytest.skip("the device data root is not set")
    series = nfci.read(root)
    fc = gar_block()["financial_conditions"]
    assert fc["sha256"] == series.sha256
    got = series.table.set_index("quarter_end")
    for r in fc["quarters"]:
        assert r["value"] == pytest.approx(got.loc[r["quarter_end"], "value"], rel=1e-9, abs=1e-9) and r["weeks"] == got.loc[r["quarter_end"], "weeks"]


def test_the_rung_in_the_document_is_the_index_and_the_stand_in_is_a_labelled_comparison() -> None:
    g = gar_block()
    assert g["regressors"] == ["real_gdp_growth", "financial_conditions"] and g["stand_in_regressors"] == ["real_gdp_growth", "term_spread"]
    for w in g["windows"]:
        assert w["variable"] == "financial_conditions" and w["stand_in"]["variable"] == "term_spread" and "stand_in" not in w["stand_in"]
        assert [t["name"] for t in w["coefficients"][0]["terms"]] == ["intercept", "real_gdp_growth", "financial_conditions"]
        assert [t["name"] for t in w["stand_in"]["coefficients"][0]["terms"]] == ["intercept", "real_gdp_growth", "term_spread"]
        assert w["train_origins"]["first"] == "1976-03-31" and w["train_origins"]["last"] < w["fit_end"]
        for k in ("skewed_t_at_first_origin",):
            st = w[k]
            assert st["status"] in ("fitted", "not-fitted") and (st["status"] == "not-fitted" or "nu_at_upper_bound" in st)
    for s, w in zip(g["summary"], g["windows"], strict=True):
        assert s["mean_pinball_ratio"] == pytest.approx(w["mean_pinball_ratio"]) and s["stand_in_mean_pinball_ratio"] == pytest.approx(w["stand_in"]["mean_pinball_ratio"])


def test_the_document_never_prints_a_raw_id_or_a_dash_and_names_the_index_by_its_name() -> None:
    text = json.dumps(gar_block(), ensure_ascii=False)
    assert EM_DASH not in text and "NFCI" not in json.dumps(gar_block()["financial_conditions"]["aggregation"])
    rec = next(m for m in committed()["model"] if m["id"] == sr.GAR_MODEL_ID)
    assert "Chicago Fed National Financial Conditions Index" in rec["title"]["en"] and "Índice Nacional de Condiciones Financieras" in rec["title"]["es"]


def test_the_finding_on_growth_at_risk_is_written_from_the_measured_numbers() -> None:
    block = gar_block()
    stmt = sr.gar_finding({"growth_at_risk": block})
    for lang in ("en", "es"):
        for w, s in zip(block["windows"], block["summary"], strict=True):
            r = f"{s['mean_pinball_ratio']:.2f}".replace(".", "," if lang == "es" else ".")
            assert r in stmt[lang], (lang, r)
        assert EM_DASH not in stmt[lang] and "->" not in stmt[lang]
    assert stmt["en"] != stmt["es"]
    var = next(m for m in committed()["model"] if m["id"] == sr.VAR_MODEL_ID)["details"]
    assert sr.gar_finding({"growth_at_risk": block})["en"] in var["statement"]["en"]
