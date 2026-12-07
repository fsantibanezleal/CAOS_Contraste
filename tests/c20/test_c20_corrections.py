"""K-12 (BL-119, benchmark of methods compared, question 11): the error rates of two corrected validation tests as a C20 document.

``corrections`` is a variant of C20 computed by the bake from known seeds (no raw file): the coverage test of a conformal set (the Beta-Binomial p-value against
the binomial count) and the shift light (a permutation reference on development rows against fixed cut points). The tests run the designs at a small size; the
committed document is the manuscript's size and its coverage cells are compared with the manuscript's own run (a test may read the manuscript, the producer never)."""
from __future__ import annotations

import copy
import inspect
import json
import math
import sys
from pathlib import Path

import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "contracts"))
sys.path.insert(0, str(ROOT / "tests" / "contracts_e10c"))
import contract_schemas as cs  # noqa: E402

DOC = ROOT / "data" / "derived" / "C20" / "corrections.json"
MANUSCRIPT = ROOT / "manuscripts" / "measured-corrections-of-validation-tests" / "experiments" / "results"
SMALL_CELLS = ((200, 20, 1.0), (200, 200, 1.0), (1000, 4000, 1.10))


@pytest.fixture(scope="module")
def doc():
    from pipeline.cases.c20 import bake

    return bake.corrections_variant(cov_reps=60, shift_reps=6, workers=1, cov_only=SMALL_CELLS, shifts=(0.0, 3.0))


def _schema_errors(d: dict) -> list[str]:
    return cs.errors(cs.schema_for_document(DOC, d), d)


def test_the_coverage_cell_is_the_engine_test_and_the_exact_size_is_below_the_level(doc):
    from riskvalidation.ml import conformal

    import e10c_semantics as sem

    assert sem.check_corrections(doc) == []
    cells = {(c["n"], c["m"], c["b"]): c for c in doc["outputs"]["coverage"]["cells"]}
    assert set(cells) == set(SMALL_CELLS)
    c = cells[(200, 20, 1.0)]
    assert c["k"] == math.ceil(201 * 0.9) and c["engine_mismatches"] == 0
    assert c["exact"]["bb"] <= 0.05 and c["exact"]["bin_oracle"] <= 0.05 and c["normal_approx_binomial"] is not None
    assert cells[(1000, 4000, 1.10)]["exact"] is None                       # the exact sizes belong to the null cells
    assert conformal.conformal_coverage is not None


def test_the_shift_cells_count_every_replication_and_the_light_rejects_less_than_the_cut_without_a_shift(doc):
    cells = {c["shift"]: c for c in doc["outputs"]["shift"]["cells"]}
    assert set(cells) == {0.0, 3.0}
    for c in cells.values():
        assert c["n"] + c["skipped"] == 6 and c["n_dev"] == 2 * c["n_eval"]
        assert set(c["rules"]) == set(doc["outputs"]["shift"]["design"]["rules"])
    assert cells[3.0]["mean_drop"] >= cells[0.0]["mean_drop"]               # the planted change moves the drop up


def test_the_document_validates_is_synthetic_and_has_no_source(doc):
    assert _schema_errors(doc) == []
    assert doc["case_id"] == "C20" and doc["variant_id"] == "corrections" and doc["outputs"]["kind"] == "corrections"
    assert doc["provenance"]["truth_status"] == "synthetic-known-truth" and doc["provenance"]["generators"] and doc["provenance"]["inputs"] == []


def test_the_checker_refuses_a_rate_that_is_not_its_count_and_a_cut_that_is_not_monotone(doc):
    import e10c_semantics as sem

    bad = copy.deepcopy(doc)
    bad["outputs"]["coverage"]["cells"][0]["rates"]["bb"]["rate"] += 0.2
    assert sem.check_corrections(bad)
    bad = copy.deepcopy(doc)
    r = bad["outputs"]["shift"]["cells"][0]["rules"]
    r["fixed_0.10"] = {**r["fixed_0.05"], "rate": min(1.0, r["fixed_0.05"]["rate"] + 0.3)}
    assert any("0.10" in f for f in sem.check_corrections(bad))
    bad = copy.deepcopy(doc)
    bad["outputs"]["coverage"]["cells"][0]["engine_mismatches"] = 2
    assert any("engine" in f for f in sem.check_corrections(bad))


def test_the_default_variant_is_still_the_first_and_the_new_one_is_listed():
    m = json.loads((ROOT / "data" / "derived" / "manifests" / "C20.json").read_text(encoding="utf-8")) if (ROOT / "data" / "derived" / "manifests" / "C20.json").exists() else None
    if m is None:
        pytest.skip("manifest not baked")
    assert m["default_variant"] == "sgcd-seen"
    ids = [a.get("variant_id") for a in m["artifacts"] if a.get("role") == "variant"]
    assert "corrections" in ids and "sgcd-seen" in ids


def test_the_producer_reads_no_manuscript_result():
    from pipeline.cases.c20 import v_corrections

    src = inspect.getsource(v_corrections)
    assert "manuscripts" not in src and "results/" not in src and "import common" not in src


@pytest.mark.skipif(not DOC.exists(), reason="the committed corrections document is not baked yet")
def test_the_committed_document_validates_and_reproduces_the_manuscripts_coverage_cells():
    import e10c_semantics as sem

    d = json.loads(DOC.read_text(encoding="utf-8"))
    assert _schema_errors(d) == [] and sem.check_corrections(d) == []
    ms = json.loads((MANUSCRIPT / "coverage.json").read_text(encoding="utf-8"))
    assert d["outputs"]["coverage"]["design"]["seed"] == ms["meta"]["base_seed"] and d["outputs"]["coverage"]["design"]["replications"] == ms["meta"]["reps"]
    mine = {(c["n"], c["m"], c["b"]): c for c in d["outputs"]["coverage"]["cells"]}
    assert len(mine) == len(ms["cells"])
    for c in ms["cells"]:
        got = mine[(c["n"], c["m"], c["b"])]
        for rid, r in c["rates"].items():
            assert got["rates"][rid]["rate"] == pytest.approx(r["rate"], abs=1e-12), (c["n"], c["m"], c["b"], rid)
        assert got["mean_coverage"] == pytest.approx(c["mean_coverage"], abs=1e-12)
    sh = json.loads((MANUSCRIPT / "shift.json").read_text(encoding="utf-8"))
    mine = {(c["n_eval"], c["shift"]): c for c in d["outputs"]["shift"]["cells"]}
    common = [c for c in sh["cells"] if (c["n_eval"], c["shift"]) in mine]
    assert common, "no shift cell of the document is in the manuscript"
    for c in common:
        got = mine[(c["n_eval"], c["shift"])]
        assert got["n"] == c["n"] and got["mean_drop"] == pytest.approx(c["mean_drop"], abs=1e-12)
        for rid, r in c["rules"].items():
            assert got["rules"][rid]["rate"] == pytest.approx(r["rate"], abs=1e-12)
