"""Adversarial gates of the c10-exceedance feature (docs/design/features/c10-exceedance/validation.md): each plants the defect of its row in a
copy of a committed document and asserts the check finds it, and that the clean documents hold the check. CT-1121 to CT-1123 are the list's
checks (`c10_invariants.exceedance_findings`), CT-1124 the contract at 3.0.0, CT-1132 the figure generator."""
from __future__ import annotations

import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest
from c10_invariants import DERIVED, ROOT, exceedance_findings, schema_findings

from pipeline.cases.c10 import params as P

LOAN_TYPES = [lt["id"] for lt in P.LOAN_TYPES]


def load(variant: str) -> dict:
    return json.loads((DERIVED / "C10" / f"{variant}.json").read_text(encoding="utf-8"))


def rung(doc: dict, rid: str) -> dict:
    return next(r for r in doc["outputs"]["rungs"] if r["id"] == rid)


@pytest.mark.parametrize("variant", LOAN_TYPES)
def test_adversarial_the_clean_documents_hold_the_list_checks(variant: str) -> None:
    assert exceedance_findings(load(variant)) == []


def test_adversarial_a_rung_without_its_list_twelve_entries_and_probabilities_out_of_order_are_found() -> None:
    doc = load("commercial-industrial")
    del rung(doc, "c2-gaussian-1f")["distribution"]["exceedance"]
    assert any("no exceedance list" in f for f in exceedance_findings(doc))
    doc = load("commercial-industrial")
    rung(doc, "c2-gaussian-1f")["distribution"]["exceedance"].pop()
    assert any("thirteen probabilities in order" in f for f in exceedance_findings(doc))
    doc = load("commercial-industrial")
    ex = rung(doc, "c2-gaussian-1f")["distribution"]["exceedance"]
    ex[0]["probability"], ex[1]["probability"] = ex[1]["probability"], ex[0]["probability"]
    assert any("thirteen probabilities in order" in f for f in exceedance_findings(doc))


def test_adversarial_a_list_built_from_the_money_grid_is_found() -> None:
    doc = load("residential")
    d = rung(doc, "c2-gaussian-1f")["distribution"]
    for e in d["exceedance"]:
        i = next((k for k, c in enumerate(d["cdf"]) if c >= 1 - e["probability"]), len(d["cdf"]) - 1)
        e["loss"] = d["loss"][i]
    assert any("reads the money grid" in f for f in exceedance_findings(doc))


def test_adversarial_a_second_estimate_of_the_var_swapped_entries_and_a_missing_var_level_are_found() -> None:
    doc = load("commercial-industrial")
    ex = rung(doc, "c3-student-t")["distribution"]["exceedance"]
    at = next(e for e in ex if e["probability"] == 0.001)
    at["loss"] = round(at["loss"] * (1 + 1e-6), 2)          # differs from the VaR in the sixth digit
    assert any("is not the VaR at 0.999" in f for f in exceedance_findings(doc))
    doc = load("commercial-industrial")
    ex = rung(doc, "c2-gaussian-1f")["distribution"]["exceedance"]
    ex[3]["loss"], ex[4]["loss"] = ex[4]["loss"], ex[3]["loss"]
    assert any("decrease as the probability falls" in f for f in exceedance_findings(doc))
    for rid in ("c5-granularity", "c6-is-gaussian"):
        doc = load("commercial-industrial")
        ex = rung(doc, rid)["distribution"]["exceedance"]
        at = next(e for e in ex if e["probability"] == 0.01)
        at.update(loss=None, reason="no quantile")
        assert exceedance_findings(doc), rid


def test_adversarial_a_null_between_losses_a_null_without_reason_a_clamped_loss_and_a_list_without_a_loss_are_found() -> None:
    doc = load("commercial-industrial")
    rung(doc, "c2-gaussian-1f")["distribution"]["exceedance"][5].update(loss=None, reason="a hole")
    assert any("between two losses" in f for f in exceedance_findings(doc))
    doc = load("commercial-industrial")
    ex = rung(doc, "c5-granularity")["distribution"]["exceedance"]
    assert ex[0]["loss"] is None
    ex[0].pop("reason")
    assert any("without its reason" in f for f in exceedance_findings(doc))
    doc = load("commercial-industrial")
    rung(doc, "c5-granularity")["distribution"]["exceedance"][0].update(loss=0.0)       # clamped where the adjusted loss is negative
    assert any("clamped to zero" in f for f in exceedance_findings(doc))
    doc = load("commercial-industrial")
    ex = rung(doc, "c2-gaussian-1f")["distribution"]["exceedance"]
    ex[12].update(loss=None, reason="3 scenarios")
    assert exceedance_findings(doc) == []               # a trailing null with a count is the allowed shape ...
    ex[12]["reason"] = "too few"
    assert any("names no count" in f for f in exceedance_findings(doc))      # ... one that names no count is not
    for e in ex:
        e.update(loss=None, reason="3 scenarios")
    assert any("no loss at all" in f for f in exceedance_findings(doc))


@pytest.mark.parametrize("variant", LOAN_TYPES)
def test_adversarial_a_document_without_the_list_fails_the_contract_at_the_major_step(variant: str) -> None:
    doc = load(variant)
    assert schema_findings(f"data/derived/C10/{variant}.json", doc) == []
    for r in doc["outputs"]["rungs"]:
        if r["distribution"] is not None:
            r["distribution"].pop("exceedance")
    assert schema_findings(f"data/derived/C10/{variant}.json", doc) != []


def test_adversarial_a_figure_pointing_to_a_field_the_document_does_not_hold_is_refused(tmp_path: Path) -> None:
    spec = json.loads((ROOT / "docs" / "figures" / "figures.json").read_text(encoding="utf-8"))
    entry = copy.deepcopy(next(f for f in spec["figures"] if f["id"] == "c10-exceedance-commercial-industrial"))
    assert entry["series"][0]["y"].endswith("/exceedance/*/probability")
    entry["series"][0]["y"] = entry["series"][0]["y"].replace("/probability", "/probabilty")
    bad = tmp_path / "figures.json"
    bad.write_text(json.dumps({**spec, "figures": [entry]}), encoding="utf-8")
    run = subprocess.run([sys.executable, str(ROOT / "scripts" / "make_doc_figures.py"), "--spec", str(bad), "--out", str(tmp_path / "out"), "--only", entry["id"]],
                         capture_output=True, text=True, cwd=ROOT)
    assert run.returncode != 0 and entry["id"] in run.stderr + run.stdout
    assert not list((tmp_path / "out").glob("*.svg")) if (tmp_path / "out").exists() else True
