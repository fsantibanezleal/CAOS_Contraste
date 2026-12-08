"""E10c (BL-119, cells K-11 and K-12): the three variant contracts that carry the experiments of the benchmark of methods compared.

The fixtures validate by discovery against exactly one schema; the schemas are closed (an added or a removed key fails); the semantic checkers refuse a planted
defect; the catalog carries a row and an ``initial`` History row for each contract, the lock a digest of each schema."""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

import contract_schemas as cs
import e10c_semantics as sem

ROOT = cs.ROOT
FIXTURES = ROOT / "docs" / "contracts" / "fixtures"
DOCS = [
    ("c14/variant-planted-histories", FIXTURES / "c14" / "variant-planted-histories-fixture.json", sem.check_planted),
    ("c20/variant-corrections", FIXTURES / "c20" / "variant-corrections-fixture.json", sem.check_corrections),
    ("c21/variant-situation-cut", FIXTURES / "c21" / "variant-situation-cut-fixture.json", sem.check_situation),
]
CONTRACTS = ("c14-outputs-planted", "c20-outputs-corrections", "c21-outputs-situation")
IDS = [d[0] for d in DOCS]


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("ref,path,check", DOCS, ids=IDS)
def test_the_fixture_exists_and_is_discovered_by_exactly_one_schema(ref, path, check) -> None:
    assert path.is_file(), path
    doc = load(path)
    assert cs.schema_for_document(path, doc) == ref
    assert cs.errors(ref, doc) == []
    assert doc["provenance"]["generators"] == ["fixture:e10c-contracts"]
    assert check(doc) == []


@pytest.mark.parametrize("ref,path,check", DOCS, ids=IDS)
def test_the_schema_is_closed_an_added_key_and_a_removed_key_fail(ref, path, check) -> None:
    doc = load(path)
    added = copy.deepcopy(doc)
    added["outputs"]["unexpected"] = 1
    assert cs.errors(ref, added)
    removed = copy.deepcopy(doc)
    del removed["outputs"]["statement"]
    assert cs.errors(ref, removed)
    wrong = copy.deepcopy(doc)
    wrong["outputs"]["kind"] = "other"
    assert cs.errors(ref, wrong)


def test_a_rate_outside_the_unit_interval_fails_the_schema_of_each_document() -> None:
    d = load(DOCS[0][1])
    d["outputs"]["cells"][0]["rates"]["null"]["engine"]["rate"] = 1.5
    assert cs.errors(DOCS[0][0], d)
    d = load(DOCS[1][1])
    d["outputs"]["coverage"]["cells"][0]["rates"]["bb"]["rate"] = -0.1
    assert cs.errors(DOCS[1][0], d)
    d = load(DOCS[2][1])
    d["outputs"]["cells"][0]["rules"]["bonferroni_any"]["rate"] = 2.0
    assert cs.errors(DOCS[2][0], d)


@pytest.mark.parametrize("ref,path,check", DOCS, ids=IDS)
def test_a_planted_count_defect_is_refused_by_the_schema_or_the_checker(ref, path, check) -> None:
    doc = load(path)
    o = doc["outputs"]
    if "cells" in o and "rates" in o["cells"][0]:
        o["cells"][0]["rates"]["alt"]["fisher"]["k"] += 1
    elif "coverage" in o:
        o["coverage"]["cells"][0]["rates"]["bb"]["rate"] += 0.25
    else:
        o["cells"][0]["rules"]["count_binomial"]["se"] += 0.2
    assert cs.errors(ref, doc) or check(doc)


def test_the_catalog_has_a_row_and_an_initial_history_row_and_the_lock_a_digest_for_each_contract() -> None:
    cat = (ROOT / "docs" / "contracts" / "catalog.md").read_text(encoding="utf-8")
    lock = json.loads((ROOT / "docs" / "contracts" / "versions.lock.json").read_text(encoding="utf-8"))
    for c in CONTRACTS:
        assert f"| {c} | 1.0.0 | data-pipeline/pipeline/cases/" in cat, c
        assert f"| {c} | 1.0.0 | 2026-12-06 | first schema of the contract | initial |" in cat, c
        assert lock[c]["version"] == "1.0.0" and len(lock[c]["sha256"]) == 64
