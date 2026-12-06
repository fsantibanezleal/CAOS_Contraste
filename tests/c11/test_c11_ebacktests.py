"""CT-616 to CT-622: the published e-backtests of VaR and of ES (Wang, Wang and Ziegel 2022; method M-39) run by the C11 bake on every model,
tail level and window. The document block is recomputed here from the document's own forecasts by the engine and by the loops of
``market_math`` (written from the paper's equations, independent of the engine); the licence rule, the missing-ES rule, the infinite form, the
never-crossing form and the contract are each planted and found. The committed documents run through the same checks as a bake of a small size."""
from __future__ import annotations

import copy
import json
import math
import os
from pathlib import Path

import numpy as np
import pytest
from riskvalidation.validation.sequential import e_backtest_es, e_backtest_var

from pipeline.cases.c11 import bake as _case, ebacktests as ebt
from pipeline.cases.c11.constants import LEVELS, WINDOWS
from pipeline.core import expect as expectations
from pipeline.core.schemas import validate_document
from producer_checks import c11_ebacktest_violations, c11_variant_violations
import market_math as mm
from test_c11_documents import CHEAP, DRAWS, _bake, declared_only

ROOT = Path(__file__).resolve().parents[2]
COMMITTED = ROOT / "data" / "derived" / "C11"
INCLUDED = ("fx-2008", "rates-2022")
WITHHELD = ("calm-2004-06", "equity-2007-09", "equity-2020", "mixed-2023")
NO_ES = ("cf-rolling", "caviar-sav", "caviar-as")
DATA_ROOT = os.environ.get("CONTRASTE_DATA", "")   # read at import: a conftest fixture clears the variable while a test runs


def committed(window: str) -> dict:
    return json.loads((COMMITTED / f"{window}.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def mini(tmp_path_factory, series, tiny):
    return _bake(tmp_path_factory.mktemp("c11-ebt"), series, tiny, "a")


def rows_of(doc: dict, **kw) -> list[dict]:
    return [r for r in doc["outputs"]["e_backtests"]["rows"] if all(r[k] == v for k, v in kw.items())]


def row_of(doc: dict, model: str, alpha: float, measure: str) -> dict:
    (r,) = rows_of(doc, model_id=model, alpha=alpha, measure=measure)
    return r


def engine(doc: dict, model: str, alpha: float, measure: str):
    o = doc["outputs"]
    loss = np.array(o["grid"]["realised_loss"]["loss"])
    lv = next(x for m in o["models"] if m["model_id"] == model for x in m["by_level"] if x["alpha"] == alpha)
    var = np.array(lv["var"])
    if measure == "var":
        return e_backtest_var(loss, var, alpha)
    return e_backtest_es(loss, var, np.array(lv["es"], dtype=float), alpha)


# --------------------------------------------------------------------------------------------------------------- the block against the engine

@pytest.mark.parametrize("window", INCLUDED)
def test_the_committed_block_equals_the_engine_recomputed_from_the_committed_forecasts(window):
    """CT-616: every evaluated row of a window that publishes its loss: the final and the largest e-value, the day of the largest, the first
    day at each threshold, the test row and the whole daily path equal the engine's result on the document's own arrays."""
    doc = committed(window)
    n_checked = 0
    for r in doc["outputs"]["e_backtests"]["rows"]:
        if r["status"] != "evaluated":
            continue
        res = engine(doc, r["model_id"], r["alpha"], r["measure"])
        assert r["final"] == ebt.reading(float(res.log_e[-1])), r
        assert r["maximum"] == ebt.reading(float(res.log_e.max())), r
        assert r["maximum_day"] == int(np.argmax(res.log_e)) + 1
        assert [c["day"] for c in r["crossings"]] == [res.rejection_time if k == 20 else ebt.detection_time(res.log_e, 1.0 / k) for k in ebt.THRESHOLDS]
        assert r["path"]["log_e"] == [ebt.r9(float(x)) for x in res.log_e]
        assert r["n_hits"] == res.extras["n_hits"]
        n_checked += 1
    assert n_checked == 18 * 2 + 15 * 2          # 18 models at two levels for the VaR, 15 forecast an ES


@pytest.mark.parametrize("window", INCLUDED)
def test_the_committed_block_agrees_with_the_loops_written_from_the_papers_equations(window):
    """CT-616: the independent check, no engine call: a handful of rows of each measure against ``market_math.e_backtest_log_path``."""
    doc = committed(window)
    o = doc["outputs"]
    loss = o["grid"]["realised_loss"]["loss"]
    for model, alpha, measure in (("hs-250", 0.01, "var"), ("dn-rolling", 0.025, "var"), ("garch-t", 0.01, "es"), ("gas-fz-1", 0.025, "es"), ("nn-fz", 0.01, "es")):
        lv = next(x for m in o["models"] if m["model_id"] == model for x in m["by_level"] if x["alpha"] == alpha)
        again = mm.e_backtest_log_path(loss, lv["var"], lv["es"] if measure == "es" else None, alpha)
        stored = row_of(doc, model, alpha, measure)["path"]["log_e"]
        assert max(abs(a - b) for a, b in zip(again, stored)) < 1e-7, (model, alpha, measure)


def test_the_committed_documents_pass_the_producer_check_of_the_block():
    for w in WINDOWS:
        assert c11_ebacktest_violations(committed(w.window_id)) == [], w.window_id


# ----------------------------------------------------------------------------------------------------------- the licence rule and the missing ES

@pytest.mark.parametrize("window", WITHHELD)
def test_a_withheld_window_commits_the_readings_and_no_daily_path_or_loss(window):
    """CT-617 (must refute: a withheld window's document carries a daily series or a loss magnitude)."""
    doc = committed(window)
    eb = doc["outputs"]["e_backtests"]
    assert doc["outputs"]["grid"]["realised_loss"]["status"] == "withheld-derived-only" and doc["outputs"]["grid"]["realised_loss"]["loss"] is None
    assert eb["paths"]["status"] == "withheld-derived-only" and eb["paths"]["reason"]
    assert all(r["path"] is None for r in eb["rows"])
    assert any(r["status"] == "evaluated" and r["final"] for r in eb["rows"]), "the summary readings are committed"
    text = json.dumps(eb)
    assert '"path": {' not in text and '"loss"' not in text


@pytest.mark.skipif(not DATA_ROOT or not (Path(DATA_ROOT) / "raw").exists(),
                    reason="the device data root with the raw series is not configured")
@pytest.mark.parametrize("window", WITHHELD)
def test_a_withheld_windows_readings_recompute_from_the_portfolio_in_the_data_root(window):
    """CT-617: the loss of a withheld window never enters the repository, so the readings are recomputed from the portfolio the bake rebuilds
    from the raw files in the data root (the check is skipped on a device without them)."""
    from pipeline.cases.c11 import portfolio as pf
    from pipeline.cases.c11.documents import r9

    doc = committed(window)
    p = pf.build(window, _case.load_series(Path(DATA_ROOT)))
    pos = pf.forecast_positions(p, None)
    loss = np.array([r9(-x) for x in p.returns[pos]])
    o = doc["outputs"]
    assert [str(d) for d in p.dates[pos]] == o["grid"]["dates"]
    for r in o["e_backtests"]["rows"]:
        if r["status"] != "evaluated" or r["model_id"] not in ("hs-250", "garch-t", "gas-fz-1"):
            continue
        lv = next(x for m in o["models"] if m["model_id"] == r["model_id"] for x in m["by_level"] if x["alpha"] == r["alpha"])
        res = (e_backtest_var(loss, lv["var"], r["alpha"]) if r["measure"] == "var"
               else e_backtest_es(loss, lv["var"], np.array(lv["es"], dtype=float), r["alpha"]))
        assert r["final"] == ebt.reading(float(res.log_e[-1])) and r["maximum"] == ebt.reading(float(res.log_e.max()))
        assert [c["day"] for c in r["crossings"]] == [ebt.detection_time(res.log_e, 1.0 / k) for k in ebt.THRESHOLDS]


@pytest.mark.parametrize("window", [w.window_id for w in WINDOWS])
def test_a_model_without_an_es_has_no_es_e_backtest_and_the_document_says_why(window):
    """CT-618 (must refute: an expected shortfall e-backtest exists for a model that forecasts none)."""
    doc = committed(window)
    for model in NO_ES:
        for a in LEVELS:
            r = row_of(doc, model, a, "es")
            assert r["status"] == "not-evaluated" and r["final"] is None and r["path"] is None and r["crossings"] == []
            assert "forecasts no expected shortfall" in r["reason"]["en"] and "no pronostica" in r["reason"]["es"]
            t = next(t for t in doc["tests"] if t["test_id"] == "sequential.e_backtest_es" and t["model_id"] == model and t["segment"] == f"alpha={a}")
            assert t["light"] == "not_evaluated" and t["statistic"] is None and t["p_value"] is None and t["notes"].startswith("not evaluated")
            assert row_of(doc, model, a, "var")["status"] == "evaluated"
    assert len(rows_of(doc, measure="es", status="evaluated")) == 15 * 2


def test_the_test_rows_sit_beside_the_classical_back_tests_with_their_definition_and_policy():
    """CT-619: the two test rows of each model and level carry the engine's definition (h0, alternative, reference, policy), are listed by the
    level result and light red exactly when the process reached the monitor's threshold."""
    doc = committed("rates-2022")
    by_level = {(m["model_id"], lv["alpha"]): lv for m in doc["outputs"]["models"] for lv in m["by_level"]}
    for (model, a), lv in by_level.items():
        assert lv["test_ids"][-2:] == ["sequential.e_backtest_var", "sequential.e_backtest_es"]
        for meas in ("var", "es"):
            t = next(t for t in doc["tests"] if t["test_id"] == f"sequential.e_backtest_{meas}" and t["model_id"] == model and t["segment"] == f"alpha={a}")
            assert t["h0"] and t["alternative"] and t["policy_version"] == "contraste-sequential-monitors 1.0.0" and t["alpha_red"] == 0.05
            assert t["reference"].startswith("Wang, Wang and Ziegel (2022)") and t["extras"]["reference_text"]["es"].startswith("Wang, Wang y Ziegel (2022)")
            r = row_of(doc, model, a, meas)
            if r["status"] == "evaluated":
                assert t["light"] == ("red" if r["crossings"][-1]["day"] is not None else "green")
                assert t["statistic"] == r["maximum"]["e_value"] and t["metric"] == r["final"]["e_value"] and t["n_events"] == r["n_hits"]
                assert t["p_value"] == r["anytime_p_value"] and t["extras"]["rejection_time"] == r["crossings"][-1]["day"]
    assert c11_variant_violations(doc) == []


def test_the_method_states_its_betting_rule_thresholds_and_null_in_both_languages():
    """CT-620: the options the engine ran with, the thresholds of the paper and the null of each measure are in every window document."""
    m = committed("fx-2008")["outputs"]["e_backtests"]["method"]
    assert m["betting"] == {"method": "GREM", "solver": "taylor", "gamma": 0.5, "window": None, "weights": "equal"}
    assert [(t["threshold"], t["alpha_level"]) for t in m["thresholds"]] == [(2, 0.5), (5, 0.2), (10, 0.1), (20, 0.05)] and m["decision_threshold"] == 20
    assert m["source"].startswith("Wang, Wang and Ziegel (2022)") and m["engine_ids"] == ["sequential.e_backtest_var", "sequential.e_backtest_es"]
    for text in (m["title"], m["description"], m["conventions"], m["null"]["var"], m["null"]["es"], *[t["label"] for t in m["thresholds"]]):
        assert text["en"] and text["es"]
    blob = json.dumps(m, ensure_ascii=False)
    for word in ("classical", "state of the art", "beyond the state", "sota", "BS-", "M-39", "clásico", "estado del arte"):
        assert word not in blob, word


# ---------------------------------------------------------------------------------------------------------------------------- the edge cases

def _arrays(n: int = 40):
    rng = np.random.default_rng(3)
    loss = np.abs(rng.normal(0.0, 0.01, n))
    var = np.full(n, 0.02)
    es = np.full(n, 0.03)
    return loss, var, es, [f"2022-01-{(i % 28) + 1:02d}" for i in range(n)]


def test_an_infinite_e_value_is_written_as_an_infinite_reading_never_as_a_number():
    """CT-621 (must refute: an infinite e-value is written as a number): an ES forecast equal to the VaR forecast and a loss above it is the paper's
    1/0 = infinity; the bet of the next day is the cap, so the process is infinite from the day after."""
    loss, var, es, dates = _arrays()
    es = var.copy()
    loss[:] = 0.01
    loss[5:] = 0.05           # a hit on day 6 with ES = VaR: the e-statistic is infinite, no bet is on it yet; the bet of day 7 is gamma and its e-statistic infinite again
    row, test = ebt.evaluate("m", 0.025, "es", loss, var, es, dates, forecasts_es=True, with_path=True)
    assert row["final"] == {"e_value": None, "log_e": None, "kind": "infinite"} and row["maximum"]["kind"] == "infinite"
    assert row["path"]["n_infinite_days"] > 0 and None in row["path"]["log_e"]
    assert test["statistic"] is None and test["metric"] is None and "beyond what a double holds or infinite" in test["notes"]
    assert test["p_value"] == 0.0 and test["light"] == "red"
    assert [c["day"] for c in row["crossings"]] == [7, 7, 7, 7]
    json.dumps({"row": row, "test": test}, allow_nan=False)
    assert ebt.reading(math.inf)["kind"] == "infinite" and ebt.reading(800.0) == {"e_value": None, "log_e": 800.0, "kind": "beyond-double"}


def test_a_process_that_never_reaches_a_threshold_records_no_day_with_the_reason():
    """CT-622: never the last day: the crossing is null with its reason and the date is null."""
    loss, var, es, dates = _arrays()
    row, test = ebt.evaluate("m", 0.025, "var", loss * 0.1, var, es, dates, forecasts_es=True, with_path=True)
    assert row["status"] == "evaluated" and row["n_hits"] == 0 and row["bets_from_day"] is None and row["n_bet_days"] == 0
    assert all(c["day"] is None and c["date"] is None and c["reason"]["en"] and c["reason"]["es"] for c in row["crossings"])
    assert row["final"]["e_value"] == 1.0 and row["maximum_day"] == 1 and test["light"] == "green"


def test_an_empty_window_says_so_with_the_engines_message_and_a_partial_es_is_not_run():
    row, test = ebt.evaluate("m", 0.01, "var", np.empty(0), np.empty(0), np.empty(0), [], forecasts_es=True, with_path=True)
    assert row["status"] == "not-evaluated" and "not evaluated: no observation" in row["reason"]["en"] and test["notes"] == "not evaluated: no observation"
    loss, var, es, dates = _arrays()
    es[3:6] = np.nan
    row, test = ebt.evaluate("m", 0.025, "es", loss, var, es, dates, forecasts_es=True, with_path=True)
    assert row["status"] == "not-evaluated" and "undefined on 3 days" in row["reason"]["en"] and test["light"] == "not_evaluated"
    row, _ = ebt.evaluate("m", 0.025, "var", loss, var, es, dates, forecasts_es=True, with_path=True)
    assert row["status"] == "evaluated" and row["n_days"] == 40


# ------------------------------------------------------------------------------------------------------------------- a bake of a small size

def test_a_bake_of_a_small_size_writes_the_block_validates_and_is_the_same_for_the_same_seed(mini, tmp_path, series, tiny):
    root, _ = mini
    for w in WINDOWS:
        doc = json.loads((root / "C11" / f"{w.window_id}.json").read_text(encoding="utf-8"))
        validate_document(f"data/derived/C11/{w.window_id}.json", doc)
        assert c11_ebacktest_violations(doc) == [] and c11_variant_violations(doc) == []
        eb = doc["outputs"]["e_backtests"]
        assert len(eb["rows"]) == 8 * 2 * 2 and eb["paths"]["status"] == ("included" if w.window_id in INCLUDED else "withheld-derived-only")
        assert {r["model_id"] for r in eb["rows"] if r["measure"] == "es" and r["status"] != "evaluated"} == {"cf-rolling"}
    again, _ = _bake(tmp_path, series, tiny, "b")
    for p in sorted((root / "C11").glob("*.json")):
        assert p.read_bytes() == (again / "C11" / p.name).read_bytes(), p.name


# ------------------------------------------------------------------------------------------------------------------ planted defects are found

def test_adversarial_a_changed_e_value_a_filled_es_a_path_in_a_withheld_window_and_an_infinite_number_are_found():
    clean = committed("rates-2022")
    assert c11_ebacktest_violations(clean) == []
    bent = copy.deepcopy(clean)
    r = row_of(bent, "hs-250", 0.01, "var")
    r["path"]["log_e"][-1] += 0.01        # a path that differs from the paper's e-process by one percent of the wealth
    assert any("differs from the paper's e-process" in x or "does not follow the path" in x for x in c11_ebacktest_violations(bent))
    filled = copy.deepcopy(clean)
    r = row_of(filled, "caviar-sav", 0.01, "es")
    r.update(status="evaluated", reason=None, final=row_of(filled, "hs-250", 0.01, "es")["final"])
    assert any("no complete ES forecast" in x for x in c11_ebacktest_violations(filled))
    leaky = copy.deepcopy(committed("equity-2020"))
    assert c11_ebacktest_violations(leaky) == []
    r = row_of(leaky, "hs-250", 0.01, "var")
    r["path"] = {"log_e": [0.0] * leaky["outputs"]["window"]["n_forecast_days"], "n_infinite_days": 0}
    assert any("withheld realised loss carries a daily path" in x for x in c11_ebacktest_violations(leaky))
    clipped = copy.deepcopy(clean)
    r = row_of(clipped, "hs-250", 0.01, "var")
    r["final"] = {"e_value": 1.0e304, "log_e": None, "kind": "infinite"}
    assert any("an infinite e-value is written with a number" in x for x in c11_ebacktest_violations(clipped))
    short = copy.deepcopy(clean)
    short["outputs"]["e_backtests"]["rows"] = short["outputs"]["e_backtests"]["rows"][1:]
    assert any("not one per model" in x for x in c11_ebacktest_violations(short))


def test_adversarial_the_schema_refuses_each_planted_shape():
    clean = committed("fx-2008")
    validate_document("data/derived/C11/fx-2008.json", clean)

    def refused(edit) -> bool:
        doc = copy.deepcopy(clean)
        edit(doc["outputs"]["e_backtests"])
        try:
            validate_document("data/derived/C11/fx-2008.json", doc)
        except Exception:
            return True
        return False

    ev = lambda eb: next(r for r in eb["rows"] if r["status"] == "evaluated")           # noqa: E731
    skipped = lambda eb: next(r for r in eb["rows"] if r["status"] == "not-evaluated")   # noqa: E731
    crossed = lambda eb: next(c for r in eb["rows"] if r["status"] == "evaluated" for c in r["crossings"] if c["day"] is not None)   # noqa: E731
    assert refused(lambda eb: ev(eb)["final"].update(kind="infinite"))                  # an infinite reading that keeps a number
    assert refused(lambda eb: ev(eb)["final"].update(e_value=None))                     # a finite reading with no value
    assert refused(lambda eb: ev(eb).update(path=None))                                 # an included window with an evaluated row and no path
    assert refused(lambda eb: crossed(eb).update(day=None))                             # a missing day without its date and reason
    assert refused(lambda eb: crossed(eb).update(reason={"en": "x", "es": "y"}))        # a crossing day that states a reason
    assert refused(lambda eb: skipped(eb).update(final=ev(eb)["final"]))                # a row that was not run with a reading
    assert refused(lambda eb: skipped(eb).update(reason=None))                          # a row that was not run without its reason
    assert refused(lambda eb: eb["paths"].update(status="withheld-derived-only"))       # the status of the paths against the loss
    assert refused(lambda eb: eb["rows"][0].update(measure="cvar"))
    assert refused(lambda eb: eb["method"]["betting"].update(gamma=1.5))
    withheld = copy.deepcopy(committed("equity-2020"))
    withheld["outputs"]["e_backtests"]["rows"][0]["path"] = {"log_e": [0.0], "n_infinite_days": 0}
    with pytest.raises(Exception):
        validate_document("data/derived/C11/equity-2020.json", withheld)


# ------------------------------------------------------------------------------------------------------ a red e-backtest row has a name and a finding

def test_a_red_e_backtest_row_is_named_and_gets_its_finding_in_both_languages():
    """CT-619 (must refute: a red e-backtest row has no name, so the bake stops after hours of work): both test ids have a name in the names
    file, and a red row of each makes a finding that cites it."""
    from pipeline.core.red_findings import red_findings, row_id

    models = [{"id": "hs-250", "title": {"en": "Historical simulation, 250 days", "es": "Simulación histórica, 250 días"}}]
    tests = [{"test_id": ebt.TEST_IDS[m], "model_id": "hs-250", "segment": "alpha=0.01", "light": "red"} for m in ebt.MEASURES]
    found = red_findings("C11", tests, [], models)
    assert [f["evidence"] for f in found] == [[row_id(t)] for t in sorted(tests, key=lambda t: t["test_id"])]
    for f in found:
        assert f["title"]["en"].startswith("E-backtest of the") and f["title"]["es"].startswith("Prueba retrospectiva-e")
