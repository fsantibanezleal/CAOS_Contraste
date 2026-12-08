"""E0-y F10: every PD the C20 bake scores against a target goes through the unit gate, not only the base fit.

The ladder's holdout PDs were judged by ``fits.check_units`` (M15 T3); the leaky rung, the seed refits and the PDs under shifted, shocked and
perturbed inputs are scored against their labels as well, so ``fits.judge`` judges each of them on the labels it is scored against and
records the verdict in the ``bake_only`` section of the manifest. The attribution refits (bootstrap SHAP) are not scored against a target
and the engine's own perturbation curve computes its PDs inside the engine: neither is a prediction the bake can hold.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from c20_support import SEED, SUBSAMPLE, Paths

from pipeline.cases.c20 import bake, fits
from pipeline.stages import export as ex
from pipeline.stages import unit_gate as ug

LABELS = np.array([0, 1, 0, 0, 1, 0, 1, 0])
HONEST = np.array([0.1, 0.8, 0.2, 0.1, 0.7, 0.3, 0.9, 0.2])


def test_judge_records_the_verdict_under_its_label_and_refuses_a_wrong_unit_or_a_non_finite_pd():
    ex.clear_case("C20")
    fits.judge("unit-test seed refits", {"m-seed-1": HONEST, "m-seed-2": HONEST[::-1]}, LABELS)
    block = ex.units_block("C20", [])["bake_only"]
    assert block["pairs_checked"] == 1 and block["blocking"] == 0
    for planted in (HONEST * 100.0, np.where(np.arange(8) == 3, np.nan, HONEST), np.where(np.arange(8) == 3, 1.0 + 1e-3, HONEST)):
        with pytest.raises(ug.UnitGateError):
            fits.judge("unit-test planted", {"m-seed-3": planted}, LABELS)
    assert ("C20", "bake_only", "unit-test planted") not in ex._LEDGER  # a refusal records nothing
    ex.clear_case("C20")


def test_a_sample_bake_judges_the_leaky_rung_the_seed_refits_and_the_shifted_shocked_and_perturbed_pds(root, tmp_path: Path) -> None:
    ex.clear_case("C20")
    bake.bake_case(SEED, Paths(tmp_path), root, max_rows=SUBSAMPLE, experiments=False)
    labels = sorted(k[2] for k in ex._LEDGER if k[0] == "C20" and k[1] == "bake_only")
    ex.clear_case("C20")
    assert any(label.endswith("planted-leak") for label in labels), labels
    assert any("seed refits" in label for label in labels), labels
    assert any(" shipped:" in label for label in labels) and any(" applied:" in label for label in labels), labels
    assert any(" fed-" in label for label in labels), labels
    assert any(label.startswith("zeros-kept eps=") for label in labels), labels
    assert any(label in ("taiwan", "polish") or label.startswith("sgcd") for label in labels), labels  # the base fit, as before
