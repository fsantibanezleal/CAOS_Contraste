"""K-12 (BL-119, benchmark of methods compared, question 11): the error rates of the situation-testing light at each cut point as a C21 document.

``situation-cut`` is a variant of C21 computed by the bake from known seeds (no raw file) on datasets of the engine threshold-bias plant. The tests run the
design at a small size; the committed document is the manuscript's size and is compared with the manuscript's own run (a test may read the manuscript)."""
from __future__ import annotations

import copy
import inspect
import json
import sys
from pathlib import Path

import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests" / "contracts"))
sys.path.insert(0, str(ROOT / "tests" / "contracts_e10c"))
import contract_schemas as cs  # noqa: E402

DOC = ROOT / "data" / "derived" / "C21" / "situation-cut.json"
MANUSCRIPT = ROOT / "manuscripts" / "measured-corrections-of-validation-tests" / "experiments" / "results" / "situation.json"


@pytest.fixture(scope="module")
def doc():
    from pipeline.cases.c21 import bake

    return bake.situation_variant(reps_null=12, reps_gap=8, workers=1, ns=(400,), gaps=(0.0, 0.8))


def _schema_errors(d: dict) -> list[str]:
    return cs.errors(cs.schema_for_document(DOC, d), d)


def test_the_document_validates_is_synthetic_and_scores_every_rule_on_the_same_datasets(doc):
    import e10c_semantics as sem

    assert _schema_errors(doc) == [] and sem.check_situation(doc) == []
    assert doc["case_id"] == "C21" and doc["variant_id"] == "situation-cut" and doc["outputs"]["kind"] == "situation-cut"
    assert doc["provenance"]["truth_status"] == "synthetic-known-truth" and doc["provenance"]["generators"] and doc["provenance"]["inputs"] == []
    cells = {c["gap"]: c for c in doc["outputs"]["cells"]}
    assert set(cells) == {0.0, 0.8} and cells[0.0]["reps"] == 12 and cells[0.8]["reps"] == 8
    for c in cells.values():
        assert set(c["rules"]) == set(doc["outputs"]["design"]["rules"])
    assert cells[0.8]["mean_share"] > cells[0.0]["mean_share"]               # the planted gap raises the share of significant complainants


def test_a_replication_is_the_engines_test_and_the_binomial_rule_is_scipys():
    from pipeline.cases.c21 import situation as s

    row = s.replication((400, 0.8, 0, s.BASE_SEED))
    assert row[0] >= row[2] >= row[3] >= 0 and row[1] > 0
    assert s.replication((400, 0.8, 0, s.BASE_SEED)) == row                   # deterministic
    cell = s.summarise(400, 0.8, [row, row])
    want = stats.binomtest(row[2], row[0], 0.05, alternative="greater").pvalue < 0.05
    assert cell["rules"]["count_binomial"]["rate"] == float(want)


def test_the_checker_refuses_a_higher_cut_that_rejects_more_and_a_rate_that_is_not_its_standard_error(doc):
    import e10c_semantics as sem

    bad = copy.deepcopy(doc)
    r = bad["outputs"]["cells"][0]["rules"]
    r["cut_0.3"] = {**r["cut_0.05"], "rate": min(1.0, r["cut_0.05"]["rate"] + 0.3)}
    assert sem.check_situation(bad)
    bad = copy.deepcopy(doc)
    bad["outputs"]["cells"][0]["rules"]["bonferroni_any"]["se"] += 0.1
    assert sem.check_situation(bad)


def test_the_producer_reads_no_manuscript_result():
    from pipeline.cases.c21 import situation

    src = inspect.getsource(situation)
    assert "manuscripts" not in src and "results/" not in src and "import common" not in src


@pytest.mark.skipif(not DOC.exists(), reason="the committed situation-cut document is not baked yet")
def test_the_committed_document_validates_and_reproduces_the_manuscripts_situation_cells():
    import e10c_semantics as sem

    d = json.loads(DOC.read_text(encoding="utf-8"))
    assert _schema_errors(d) == [] and sem.check_situation(d) == []
    ms = json.loads(MANUSCRIPT.read_text(encoding="utf-8"))
    assert d["outputs"]["design"]["seed"] == ms["meta"]["base_seed"]
    mine = {(c["n"], c["gap"]): c for c in d["outputs"]["cells"]}
    common = [c for c in ms["cells"] if (c["n"], c["gap"]) in mine]
    assert common
    for c in common:
        got = mine[(c["n"], c["gap"])]
        assert got["reps"] == c["reps"] and got["mean_share"] == pytest.approx(c["mean_share"], abs=1e-12)
        for rid, r in c["rules"].items():
            assert got["rules"][rid]["rate"] == pytest.approx(r["rate"], abs=1e-12), (c["n"], c["gap"], rid)
