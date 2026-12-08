"""K-7 on C06: the decile calibration gap of every rung of the lifetime ladder, on the same out-of-time accounts.

``outputs.rung_comparison[*].decile_gap`` is the mean absolute gap between the predicted and the observed cumulative PD per
predicted-risk decile (12, 24 and 36 months), against Aalen-Johansen and against Kaplan-Meier, for each of the four rungs; before
this field only L1 had its deciles in ``outputs`` and Cox and PC-Hazard in the models document. The field is checked against the
rows the case already writes for each rung (the S-4 evaluation's deciles, the L1 decile table of ``outputs``), on the committed
sample, and on the committed documents."""
from __future__ import annotations

import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from pipeline.cases.c06 import backtest as bt

DERIVED = Path(__file__).resolve().parents[2] / "data" / "derived" / "C06"
RUNGS = ("L0-km", "L1-dth", "L2-cox", "L3-pch")
HORIZONS = [12, 24, 36]


def _cmp(variant) -> dict[str, dict]:
    return {r["rung_id"]: r for r in variant.document["outputs"]["rung_comparison"]}


def _mean(xs: list[float | None]) -> float | None:
    seen = [x for x in xs if x is not None]
    return float(np.mean(seen)) if seen else None


def test_every_rung_of_the_comparison_carries_a_decile_gap(variant) -> None:
    cmp = _cmp(variant)
    assert list(cmp) == list(RUNGS)
    for rid, row in cmp.items():
        g = row["decile_gap"]
        assert set(g) == {"months", "aalen_johansen", "kaplan_meier", "reason"}, rid
        assert g["months"] == HORIZONS
        for est in ("aalen_johansen", "kaplan_meier"):
            assert set(g[est]) == {"per_horizon", "mean"} and len(g[est]["per_horizon"]) == 3


def test_the_gap_of_cox_and_pc_hazard_is_the_s4_evaluations(variant) -> None:
    # the S-4 summary is built by its own path from the same deciles: the two must agree to the last digit
    ev = {m["id"]: m for m in variant.models["model"]}["L3-pch"]["details"]["evaluation"]
    aj, km = ev["mean_abs_decile_gap_aalen_johansen"], ev["mean_abs_decile_gap_kaplan_meier"]
    cmp = _cmp(variant)
    for rid, tag in (("L3-pch", "pch"), ("L2-cox", "cox")):
        g = cmp[rid]["decile_gap"]
        assert g["aalen_johansen"]["per_horizon"] == aj[tag] and g["aalen_johansen"]["mean"] == aj[f"{tag}_mean"]
        assert g["kaplan_meier"]["per_horizon"] == km[tag] and g["kaplan_meier"]["mean"] == km[f"{tag}_mean"]


def test_the_gap_of_l1_is_the_gap_of_the_decile_table_already_in_the_outputs(variant) -> None:
    rows = variant.document["outputs"]["decile_calibration"]["rows"]
    g = _cmp(variant)["L1-dth"]["decile_gap"]
    for j, k in enumerate(HORIZONS):
        ok = [abs(r["predicted_cumulative_pd"] - r["observed_cumulative_pd"]) for r in rows
              if r["months"] == k and r["observed_cumulative_pd"] is not None]
        want = float(np.mean(ok)) if ok else None
        got = g["kaplan_meier"]["per_horizon"][j]
        assert (got is None) == (want is None)
        if want is not None:
            assert got == pytest.approx(want, rel=1e-6)


def test_a_gap_is_a_mean_of_absolute_gaps_so_it_is_never_negative(variant) -> None:
    for row in _cmp(variant).values():
        for est in ("aalen_johansen", "kaplan_meier"):
            for v in (*row["decile_gap"][est]["per_horizon"], row["decile_gap"][est]["mean"]):
                assert v is None or (math.isfinite(v) and v >= 0.0)


def test_an_undefined_horizon_says_why_and_a_defined_one_does_not(variant) -> None:
    for rid, row in _cmp(variant).items():
        g = row["decile_gap"]
        undefined = [v is None for v in g["aalen_johansen"]["per_horizon"]]
        if any(undefined):
            assert g["reason"]["en"] and g["reason"]["es"], rid
        else:
            assert g["reason"] is None, rid
        assert (g["aalen_johansen"]["mean"] is None) == all(undefined)


def test_the_gap_is_the_mean_over_horizons_of_the_mean_over_deciles(variant, tables) -> None:
    # the definition, from the rows of a rung computed apart from the comparison: mean over deciles per horizon, then over horizons
    run = variant.run
    follow = bt.follow_up(tables["loans"], run)
    for rid in RUNGS:
        rows = bt.decile_calibration_rows(rid, run, follow)
        per = []
        for k in HORIZONS:
            gaps = [abs(r["gap_aalen_johansen"]) for r in rows if r["months"] == k and r["gap_aalen_johansen"] is not None]
            per.append(float(np.mean(gaps)) if gaps else None)
        g = _cmp(variant)[rid]["decile_gap"]["aalen_johansen"]
        assert g["per_horizon"] == per and g["mean"] == _mean(per)


def test_an_unevaluated_rung_has_no_gap() -> None:
    def status(ok: bool) -> SimpleNamespace:
        return SimpleNamespace(status=SimpleNamespace(evaluated=ok))

    ladder = SimpleNamespace(km=status(False), dth=status(False), cox=status(False), pch=status(False))
    row = {"rung_id": "L3-pch", "c_index": None, "integrated_brier": None, "calibration_gap_12m": None,
           "reason": {"en": "x", "es": "y"}}
    out = bt.attach_decile_gaps([row], SimpleNamespace(ladder=ladder), None)
    assert out[0]["decile_gap"] is None and out[0]["reason"] == row["reason"]
    assert "decile_gap" not in row, "the input rows are not changed in place"


# ---------------------------------------------------------------------------------------------------------------------
# the committed documents


def test_every_committed_reporting_date_carries_the_gap_for_every_evaluated_rung() -> None:
    files = sorted(DERIVED.glob("rd-*.json"))
    assert len(files) == 6
    for path in files:
        doc = json.loads(path.read_text(encoding="utf-8"))
        for row in doc["outputs"]["rung_comparison"]:
            g = row["decile_gap"]
            if row["integrated_brier"] is None and row["c_index"] is None and g is None:
                continue  # a rung not evaluated at the date (the row says why)
            assert g is not None, (path.name, row["rung_id"])
            assert g["months"] == HORIZONS
            if g["aalen_johansen"]["mean"] is None:
                assert g["reason"]["en"], (path.name, row["rung_id"])


def test_the_committed_gap_of_cox_and_pc_hazard_is_the_one_of_the_models_document() -> None:
    for path in sorted(DERIVED.glob("rd-*.json")):
        doc = json.loads(path.read_text(encoding="utf-8"))
        models = json.loads((DERIVED / f"models-{path.name}").read_text(encoding="utf-8"))
        pch = next(m for m in models["model"] if m["id"] == "L3-pch")
        ev = pch["details"].get("evaluation")
        if ev is None:
            continue
        cmp = {r["rung_id"]: r for r in doc["outputs"]["rung_comparison"]}
        for rid, tag in (("L3-pch", "pch"), ("L2-cox", "cox")):
            g = cmp[rid]["decile_gap"]["aalen_johansen"]
            # the variant document carries nine significant digits, the models document's details are written exactly
            assert g["per_horizon"] == pytest.approx(ev["mean_abs_decile_gap_aalen_johansen"][tag], rel=1e-8, abs=0), (path.name, rid)
            assert g["mean"] == pytest.approx(ev["mean_abs_decile_gap_aalen_johansen"][f"{tag}_mean"], rel=1e-8, abs=0), (path.name, rid)
