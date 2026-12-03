"""E0-y F12: a prediction C06 did not make is never written as a number (the 1e-9 stand-in of ``backtest._row``)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from pipeline.cases.c06 import backtest

DERIVED = Path(__file__).resolve().parents[2] / "data" / "derived" / "C06"
PRED_PATHS = (("lifetime_backtest", "predicted_cumulative_pd"), ("decile_calibration", "predicted_cumulative_pd"))


def _rows(doc: dict, block: str):
    return doc["outputs"][block]["rows"]


def test_no_committed_c06_document_holds_the_stand_in_in_a_lifetime_or_decile_row():
    files = sorted(DERIVED.glob("rd-*.json"))
    assert len(files) == 6
    for path in files:
        doc = json.loads(path.read_text(encoding="utf-8"))
        for block, key in PRED_PATHS:
            rows = _rows(doc, block)
            assert rows, (path.name, block)
            assert [r for r in rows if r[key] == 1e-9] == [], (path.name, block)


def test_a_missing_lifetime_prediction_raises_with_the_row_named_and_writes_no_stand_in():
    with pytest.raises(ValueError, match=r"cohort 2018 at 24 months.*no stand-in"):
        backtest._row("2018", 24, None, None, None, None, "cohort not evaluated: 12 accounts")
    row = backtest._row("2018", 24, 0.031, 0.029, 0.002, 0.01, None)
    assert row["predicted_cumulative_pd"] == 0.031 and row["observed_cumulative_pd"] == 0.029
    # a prediction that is genuinely tiny is a number the case made: it is kept, not mistaken for a missing one
    assert backtest._row("2018", 12, 2e-9, None, None, None, "the horizon is beyond the file")["predicted_cumulative_pd"] == 2e-9


def test_an_empty_decile_raises_instead_of_writing_the_stand_in():
    with pytest.raises(ValueError, match="empty decile.*no stand-in"):
        backtest._no_prediction("decile calibration decile 3 at 12 months", "an empty decile")


def test_the_source_writes_no_one_e_minus_nine_as_a_prediction():
    text = Path(backtest.__file__).read_text(encoding="utf-8")
    assert "else 1e-9" not in text and "if pred is not None else" not in text
