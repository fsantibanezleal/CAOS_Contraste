"""CT-1124 at c10-outputs 3.0.0 (the major step of the c10-exceedance feature, E13-C10b): the exceedance list is required in the loss
distribution of every rung that ran. Both sides of the contract: every committed loan-type document carries it and validates, and a document
without it, or with a list that breaks the shape, fails the schema the document selects."""
from __future__ import annotations

import copy
import json

import pytest
from c10_invariants import DERIVED, schema_findings

from pipeline.cases.c10 import params as P

LOAN_TYPES = [lt["id"] for lt in P.LOAN_TYPES]


def load(variant: str) -> dict:
    return json.loads((DERIVED / "C10" / f"{variant}.json").read_text(encoding="utf-8"))


def findings(variant: str, doc: dict) -> list[str]:
    return schema_findings(f"data/derived/C10/{variant}.json", doc)


def ran(doc: dict) -> list[dict]:
    return [r for r in doc["outputs"]["rungs"] if r["evaluated"]]


@pytest.mark.parametrize("variant", LOAN_TYPES)
def test_every_rung_that_ran_carries_the_list_and_the_document_validates(variant: str) -> None:
    doc = load(variant)
    assert findings(variant, doc) == []
    for r in ran(doc):
        assert len(r["distribution"]["exceedance"]) == 13, (variant, r["id"])


@pytest.mark.parametrize("variant", LOAN_TYPES)
def test_a_document_without_the_list_fails_validation(variant: str) -> None:
    for i, r in enumerate(load(variant)["outputs"]["rungs"]):
        if not r["evaluated"]:
            continue
        doc = load(variant)
        del doc["outputs"]["rungs"][i]["distribution"]["exceedance"]
        found = findings(variant, doc)
        assert found and any(f"rungs/{i}/distribution" in f for f in found), (variant, r["id"])


def test_a_rung_that_did_not_run_has_no_distribution_and_the_document_still_validates() -> None:
    doc = load("residential")
    skipped = [r for r in doc["outputs"]["rungs"] if not r["evaluated"]]
    assert skipped and all(r["distribution"] is None for r in skipped)
    assert findings("residential", doc) == []


PLANTS = {
    "twelve entries": lambda ex: ex.pop(),
    "a probability of zero": lambda ex: ex[0].update(probability=0),
    "a probability of one": lambda ex: ex[0].update(probability=1),
    "a negative loss": lambda ex: ex[-1].update(loss=-1.0),
    "a null loss without its reason": lambda ex: ex[-1].update(loss=None),
}


@pytest.mark.parametrize("plant", sorted(PLANTS))
def test_a_list_that_breaks_the_shape_fails_validation(plant: str) -> None:
    doc = copy.deepcopy(load("commercial-industrial"))
    ex = doc["outputs"]["rungs"][1]["distribution"]["exceedance"]
    PLANTS[plant](ex)
    assert findings("commercial-industrial", doc), plant
