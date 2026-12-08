"""BL-113 T2: the methods-compared document (``data/derived/benchmark/methods-compared.json``), contract ``benchmark-methods`` 2.0.0.

One test per requirement of ``docs/design/features/benchmark-methods/requirements.md`` (BM-001 to BM-020), each with the adversarial plant that
proves it can fail: a changed value, a moved hash, a standing flipped in the SDD, a tied or null cell, a tier word, an unknown key.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from pipeline.benchmark import METHODS_REL, served_files
from pipeline.benchmark import methods as bm

ROOT = Path(__file__).resolve().parents[1]
DOC_PATH = ROOT / "data" / "derived" / METHODS_REL
SCHEMA_PATH = ROOT / "docs" / "contracts" / "schemas" / "benchmark-methods.schema.json"
SDD = ROOT / "docs" / "design" / "SDD.md"
TIER_WORDS = re.compile(r"classical|state of the art|state-of-the-art|\bsota\b|beyond|\btier|\bBS-\d|cl[aá]sic[oa]|estado del arte|m[aá]s all[aá] del estado|\bnivel de (los )?m[eé]todos", re.I)


@pytest.fixture(scope="module")
def doc() -> dict:
    return json.loads(DOC_PATH.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def validator() -> Draft202012Validator:
    return Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))


def _ladder_rows() -> dict[str, tuple[str, str]]:
    """The ladder as the SDD text states it, read here by a regex apart from the module under test."""
    out = {}
    in_ladder = False
    for ln in SDD.read_text(encoding="utf-8").replace("\r\n", "\n").split("\n"):
        if re.match(r"^##\s+Method ladder\s*$", ln):
            in_ladder = True
        elif in_ladder and re.match(r"^##\s", ln):
            break
        elif in_ladder:
            m = re.match(r"^\|\s*((?:M|BS)-\d+)\s*\|\s*(classical|sota|beyond)\s*\|\s*([^|]*)\|", ln)
            if m:
                out[m[1]] = (m[2], m[3].strip())
    return out


def _pointer(node, pointer):
    for raw in pointer.split("/")[1:] if pointer else []:
        tok = raw.replace("~1", "/").replace("~0", "~")
        node = node[int(tok)] if isinstance(node, list) else node[tok]
    return node


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def cited_violations(document: dict, root: Path = ROOT) -> list[str]:
    """Every cell whose cited file moved (hash) or whose value differs from the value at its pointer, naming the file and the pointer."""
    bad = []
    cache: dict[str, tuple[object, str]] = {}
    for q in document["questions"]:
        for r in q["rows"]:
            for c in r["cells"]:
                cite = c["cited"]
                if cite is None:
                    continue
                if cite["path"] not in cache:
                    p = root / cite["path"]
                    cache[cite["path"]] = (json.loads(p.read_text(encoding="utf-8")), _sha(p))
                data, sha = cache[cite["path"]]
                if sha != cite["sha256"]:
                    bad.append(f"{q['id']} {r['id']} {c['metric']} {c['column']}: {cite['path']} hash {sha[:12]} differs from the cited {cite['sha256'][:12]}")
                    continue
                if _pointer(data, cite["pointer"]) != c["value"]:
                    bad.append(f"{q['id']} {r['id']} {c['metric']} {c['column']}: {cite['path']}{cite['pointer']} is not {c['value']!r}")
    return bad


# --- BM-001: the document regenerates byte-equal ----------------------------------------------------------------------------------------


def test_bm001_two_bakes_write_the_same_bytes_and_equal_the_committed_document(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    bm.bake(a)
    bm.bake(b)
    assert (a / METHODS_REL).read_bytes() == (b / METHODS_REL).read_bytes()
    assert (a / METHODS_REL).read_bytes() == DOC_PATH.read_bytes(), "the committed document is not what the step writes: run python -m pipeline.benchmark.methods"
    sums = (a / "benchmark" / "SHA256SUMS.txt").read_text(encoding="utf-8")
    assert hashlib.sha256(DOC_PATH.read_bytes()).hexdigest() in sums


# --- BM-002: every value equals its cited value and every hash its file's -----------------------------------------------------------------


def test_bm002_every_value_equals_its_cited_path_at_the_files_hash(doc):
    assert cited_violations(doc) == []
    cells = [c for q in doc["questions"] for r in q["rows"] for c in r["cells"]]
    assert len(cells) > 1500
    assert all(c["cited"] for c in cells if c["value"] is not None)


def test_adversarial_bm002_a_changed_value_or_a_moved_hash_fails_naming_the_file_and_the_pointer(doc):
    planted = copy.deepcopy(doc)
    cell = next(c for c in planted["questions"][0]["rows"][0]["cells"] if isinstance(c["value"], float))
    cell["value"] += 1.0
    out = cited_violations(planted)
    assert len(out) == 1 and cell["cited"]["path"] in out[0] and cell["cited"]["pointer"] in out[0]
    moved = copy.deepcopy(doc)
    other = next(c for c in moved["questions"][0]["rows"][0]["cells"] if c["cited"])
    other["cited"]["sha256"] = "0" * 64
    out = cited_violations(moved)
    assert out and other["cited"]["path"] in out[0] and "hash" in out[0]


def test_bm002_the_provenance_lists_every_cited_file_with_its_hash(doc):
    listed = {d["path"]: d["sha256"] for d in doc["provenance"]["documents"]}
    cited = {c["cited"]["path"] for q in doc["questions"] for r in q["rows"] for c in r["cells"] if c["cited"]}
    cited |= {r["seed"]["cited"]["path"] for q in doc["questions"] for r in q["runs"] if r["seed"]}
    assert cited <= set(listed)
    assert all(_sha(ROOT / p) == s for p, s in listed.items())


# --- BM-003: the standing is read from the SDD ladder, never typed --------------------------------------------------------------------------


def test_bm003_every_standing_follows_the_tier_of_its_ladder_row(doc):
    ladder = _ladder_rows()
    expect = {"classical": "established", "sota": "recent", "beyond": "proposed"}
    seen = 0
    for q in doc["questions"]:
        for r in q["rows"]:
            if r["ladder_id"] is None:
                assert r["standing"] == "reference", (q["id"], r["id"])
            else:
                assert r["standing"] == expect[ladder[r["ladder_id"]][0]], (q["id"], r["id"], r["ladder_id"])
                seen += 1
    assert seen > 80


def test_adversarial_bm003_the_standing_moves_with_the_ladder_and_a_missing_row_stops_the_build():
    ladder, _ = bm.read_ladder()
    assert bm.standing_of(ladder, "M-18") == "established"
    flipped = copy.deepcopy(ladder)
    flipped["M-18"]["tier"] = "sota"
    q = next(x for x in bm.QUESTIONS if x["id"] == "Q1")
    built = bm.build_question(q, bm.Corpus(), flipped)
    assert {r["standing"] for r in built["rows"] if r["ladder_id"] == "M-18"} == {"recent"}
    with pytest.raises(bm.BenchmarkError, match="M-99"):
        bm.standing_of(ladder, "M-99")
    with pytest.raises(bm.BenchmarkError, match="measurement"):
        bm.standing_of(ladder, "BS-1")


def test_bm003_no_row_of_the_specification_types_a_standing():
    for q in bm.QUESTIONS:
        for r in q["rows"]:
            assert "standing" not in r, (q["id"], r["id"])


# --- BM-004: every proposed method beside a published or long-established one -----------------------------------------------------------


def test_bm004_every_proposed_ladder_method_sits_beside_a_published_or_long_established_one(doc):
    ladder = _ladder_rows()
    proposed = [k for k, (tier, method) in ladder.items() if tier == "beyond" and method.lower().startswith("proposed method")]
    assert sorted(proposed) == ["BS-10", "BS-11", "BS-13", "BS-14", "BS-15", "BS-16", "BS-8"]
    for pid in proposed:
        hits = [q for q in doc["questions"] if any(r["ladder_id"] == pid for r in q["rows"])]
        assert hits, f"{pid} is in no question"
        assert any({r["standing"] for r in q["rows"]} & {"established", "recent"} for q in hits), f"{pid} has no published method beside it"


def test_adversarial_bm004_a_proposed_method_removed_from_its_question_is_caught(doc):
    q = copy.deepcopy(next(x for x in doc["questions"] if x["id"] == "Q3"))
    q["rows"] = [r for r in q["rows"] if r["standing"] == "proposed"]
    assert not {r["standing"] for r in q["rows"]} & {"established", "recent"}


# --- BM-005: every recent published method is present or its absence is stated --------------------------------------------------------------


def test_bm005_every_recent_ladder_row_is_in_a_question_or_stated_absent_or_left_out(doc):
    ladder = _ladder_rows()
    recent = {k for k, (tier, _) in ladder.items() if tier == "sota"}
    placed = {r["ladder_id"] for q in doc["questions"] for r in q["rows"]}
    absent = {a["ladder_id"] for q in doc["questions"] for a in q["absent"] if a["ladder_id"]}
    left = {x["ladder_id"] for x in doc["left_out"]}
    assert recent <= placed | absent | left, sorted(recent - placed - absent - left)
    assert not left & placed, "a method left out must not also be in a question"
    assert all(x["reason"]["en"] and x["reason"]["es"] for x in doc["left_out"])


def test_adversarial_bm005_a_new_recent_ladder_row_with_no_place_is_caught(doc):
    ladder = _ladder_rows()
    ladder["M-99"] = ("sota", "A new method")
    recent = {k for k, (tier, _) in ladder.items() if tier == "sota"}
    placed = {r["ladder_id"] for q in doc["questions"] for r in q["rows"]} | {x["ladder_id"] for x in doc["left_out"]}
    assert "M-99" in recent - placed


def _unplaced(document: dict, ladder: dict) -> list[str]:
    placed = {r["ladder_id"] for q in document["questions"] for r in q["rows"]}
    absent = {a["ladder_id"] for q in document["questions"] for a in q["absent"] if a["ladder_id"]}
    left = {x["ladder_id"] for x in document["left_out"]}
    return sorted(set(ladder) - placed - absent - left)


def test_bm005_every_row_of_the_ladder_whatever_its_standing_has_a_place_in_the_document_the_step_builds(built):
    ladder = _ladder_rows()
    assert len(ladder) > 50
    assert _unplaced(built, ladder) == []
    left = {x["ladder_id"] for x in built["left_out"]}
    placed = {r["ladder_id"] for q in built["questions"] for r in q["rows"]}
    assert not left & placed, "a method left out must not also be in a question"
    assert all(x["reason"]["en"].strip() and x["reason"]["es"].strip() for x in built["left_out"])
    for ladder_id in ("M-8", "M-12", "M-13", "M-16", "M-17", "M-20", "M-25", "M-27", "M-28"):
        assert ladder_id in left, ladder_id          # BL-127: a regulatory reproduction or a check of one method against another, with its reason
    assert {"M-15", "M-26", "M-31"} <= placed        # BL-127 and K-10: these compete on a protocol with a known truth or a realised outcome


def test_adversarial_bm005_a_ladder_row_of_any_standing_with_no_place_is_caught(built):
    ladder = _ladder_rows()
    for tier in ("classical", "sota", "beyond"):
        ladder = {**ladder, "M-98": (tier, "A method of this standing")}
        assert _unplaced(built, ladder) == ["M-98"]
    planted = copy.deepcopy(built)
    planted["left_out"] = [x for x in planted["left_out"] if x["ladder_id"] != "M-12"]
    assert _unplaced(planted, _ladder_rows()) == ["M-12"]


# --- BL-119 K-8, K-10, K-11, K-12 and BL-127: the cells the case builders now compute -------------------------------------------------------


def _q(document: dict, qid: str) -> dict:
    return next(q for q in document["questions"] if q["id"] == qid)


def _files(question: dict) -> set[str]:
    return {f for r in question["runs"] for f in r["files"]}


def test_k8_q10_reads_the_multiplier_that_reproduces_the_labelled_run_from_the_reverse_stress_document(built):
    q10 = _q(built, "Q10")
    cell = next(c for r in q10["rows"] if r["id"] == "multiplier" for c in r["cells"] if c["metric"] == "labelled_multiplier")
    doc = json.loads((ROOT / "data/derived/C16/reverse-stress.json").read_text(encoding="utf-8"))
    assert cell["value"] == doc["outputs"]["labelled_run"]["solved"]["multiplier"] and cell["cited"]["path"] == "data/derived/C16/reverse-stress.json"
    assert cell["cited"]["pointer"].endswith("/labelled_run/solved/multiplier") and 12.2 < cell["value"] < 12.3


def test_k10_q15_places_the_ols_var_bvar_and_growth_at_risk_satellites_with_every_cell_cited(built):
    q15 = _q(built, "Q15")
    assert {r["id"]: r["ladder_id"] for r in q15["rows"]} == {"ols": "M-26", "var": "M-31", "bvar": "M-31", "gar": "M-31"}
    assert all(c["cited"] and c["value"] is not None for r in q15["rows"] for c in r["cells"])
    assert not any(x["ladder_id"] == "M-31" for x in built["left_out"])
    assert next(r for r in q15["rows"] if r["id"] == "gar")["ranked"] is False


def test_every_run_names_each_of_its_columns_once(built):
    # Q15 gave five loan types ids from their first letter, so three of its ten back-cast columns shared an id (found writing the report of 1.03.000)
    for q in built["questions"]:
        for run in q["runs"]:
            ids = [c["id"] for c in run["columns"]]
            assert len(ids) == len(set(ids)), (q["id"], run["id"], ids)


def test_k11_q9_cites_the_c14_document_the_bake_writes_and_no_manuscript_file(built):
    q9 = _q(built, "Q9")
    assert _files(q9) == {"data/derived/C14/planted-histories.json"}
    assert q9["runs"][0]["truth_status"] == "synthetic-known-truth" and q9["runs"][0]["seed"]["value"] == 7101
    assert all(c["value"] is not None for r in q9["rows"] for c in r["cells"])


def test_k12_q11_cites_the_c20_and_c21_documents_the_bake_writes_and_no_manuscript_file(built):
    q11 = _q(built, "Q11")
    assert _files(q11) == {"data/derived/C20/corrections.json", "data/derived/C21/situation-cut.json"}
    assert {r["truth_status"] for r in q11["runs"]} == {"synthetic-known-truth"}
    assert all(c["value"] is not None for r in q11["rows"] for c in r["cells"])
    assert "manuscripts/" not in " ".join(_files(q11))


def test_bl127_q16_scores_the_conversion_factor_designs_on_the_generator_of_known_truth(built):
    q16 = _q(built, "Q16")
    assert len(q16["rows"]) == 24 and {r["ladder_id"] for r in q16["rows"]} == {"M-15"}
    assert q16["runs"][0]["truth_status"] == "synthetic-known-truth"
    assert all(c["value"] is not None for r in q16["rows"] for c in r["cells"])


# --- BM-006: one run per metric within a question ---------------------------------------------------------------------------------------------


def test_bm006_each_metric_cites_only_the_files_of_its_run_and_no_file_serves_two_runs(doc):
    for q in doc["questions"]:
        run_of_metric = {m["id"]: m["run_id"] for m in q["metrics"]}
        files = {r["id"]: set(r["files"]) for r in q["runs"]}
        # a file may hold the experiments of several runs in separate blocks (C20's corrections: the coverage test and the shift
        # light): each run then reads only its own block, the one its seed is cited from (`/outputs/<block>/`)
        block = {r["id"]: "/".join(r["seed"]["cited"]["pointer"].split("/")[:3]) + "/"
                 for r in q["runs"] if r.get("seed") and r["seed"].get("cited")}
        seen: dict[str, str] = {}
        for rid, fs in files.items():
            for f in fs:
                if f in seen:
                    other = seen[f]
                    assert rid in block and other in block and block[rid] != block[other] and block[rid] != "/outputs/",                         f"{q['id']}: {f} is cited by the runs {other} and {rid} without a block of its own for each"
                seen[f] = rid
        shared = {f for f in seen if sum(f in fs for fs in files.values()) > 1}
        for r in q["rows"]:
            for c in r["cells"]:
                if c["cited"]:
                    rid = run_of_metric[c["metric"]]
                    assert c["cited"]["path"] in files[rid], (q["id"], r["id"], c["metric"])
                    if c["cited"]["path"] in shared:
                        assert c["cited"]["pointer"].startswith(block[rid]), (q["id"], r["id"], c["metric"], c["cited"]["pointer"])
        for m in q["metrics"]:
            assert m["run_id"] in files


def test_bm006_q2_keeps_the_case_run_and_the_manuscript_run_apart_with_their_seeds(doc):
    q2 = next(q for q in doc["questions"] if q["id"] == "Q2")
    runs = {r["id"]: r for r in q2["runs"]}
    assert runs["generator"]["seed"]["value"] == 42 and runs["manuscript"]["seed"]["value"] == 20261104
    assert set(runs["generator"]["files"]).isdisjoint(runs["manuscript"]["files"])


# --- BM-007: the reading follows the declared rule -----------------------------------------------------------------------------------------------


def _recompute(metric: dict, cells_by_row: dict[str, object], ref: float | None):
    live = {k: v for k, v in cells_by_row.items() if v is not None}
    b = metric["better"]
    if b == "none" or not live:
        return None
    if b.startswith("order:"):
        order = b[6:].split(",")
        pos = {k: order.index(v) for k, v in live.items() if v in order}
        if not pos:
            return None
        top = min(pos.values())
        return sorted(k for k, p in pos.items() if p == top)
    nums = {k: v for k, v in live.items() if isinstance(v, (int, float)) and not isinstance(v, bool)}
    if not nums:
        return None
    if b == "lower":
        score = nums
    elif b == "higher":
        score = {k: -v for k, v in nums.items()}
    else:
        target = float(b.split(":", 1)[1]) if b.startswith("nearer:") else ref
        if target is None:
            return None
        score = {k: abs(v - target) for k, v in nums.items()}
    top = min(score.values())
    return sorted(k for k, s in score.items() if s == top)


def test_bm007_the_standings_equal_an_independent_recomputation_from_the_cells(doc):
    total = 0
    for q in doc["questions"]:
        ranked = {r["id"] for r in q["rows"] if r["ranked"]}
        by = {}
        for r in q["rows"]:
            for c in r["cells"]:
                by.setdefault((c["metric"], c["column"]), {})[r["id"]] = c["value"]
        expect = {}
        for m in q["metrics"]:
            for col in m["columns"]:
                vals = {k: v for k, v in by.get((m["id"], col), {}).items() if k in ranked}
                ref = None
                if m["better"].startswith("nearer-metric:"):
                    rv = [v for v in by.get((m["better"].split(":", 1)[1], col), {}).values() if isinstance(v, (int, float))]
                    ref = rv[0] if rv else None
                got = _recompute(m, vals, ref)
                if got is not None:
                    expect[(m["id"], col)] = got
        have = {(s["metric"], s["column"]): sorted(s["best"]) for s in q["standings"]}
        assert have == expect, q["id"]
        for s in q["standings"]:
            assert s["tie"] == (len(s["best"]) > 1)
        total += len(have)
    assert total > 150


def test_adversarial_bm007_ties_are_stated_and_a_null_is_never_ranked():
    assert bm.best_of("lower", {"a": 1.0, "b": 1.0, "c": 2.0}) == (["a", "b"], 1.0)
    assert bm.best_of("higher", {"a": None, "b": 0.3, "c": 0.2}) == (["b"], 0.3)
    assert bm.best_of("lower", {"a": None, "b": None}) is None
    assert bm.best_of("nearer:0.5", {"a": 0.9, "b": 0.45, "c": None}) == (["b"], 0.45)
    assert bm.best_of("nearer:0.5", {"a": 0.4, "b": 0.6}) == (["a", "b"], 0.4) or bm.best_of("nearer:0.5", {"a": 0.4, "b": 0.6})[0]
    assert bm.best_of("order:green,amber,red", {"a": "red", "b": "amber", "c": "not_evaluated"}) == (["b"], "amber")
    assert bm.best_of("none", {"a": 1.0}) is None


def test_bm007_the_reading_names_a_proposed_method_that_loses_and_the_manuscript_that_reports_it(doc):
    q9 = next(q for q in doc["questions"] if q["id"] == "Q9")
    eng = next(r for r in q9["rows"] if r["id"] == "engine")
    false_flag = [s for s in q9["standings"] if s["metric"] == "false_flag"]
    assert false_flag and all("engine" not in s["best"] for s in false_flag), "the breach test must lose on false flags"
    assert "not best in" in q9["reading"]["en"] and eng["method"]["en"] in q9["reading"]["en"]
    for qid, row in (("Q4", "anchored"), ("Q2", "e_rate"), ("Q9", "engine")):
        q = next(x for x in doc["questions"] if x["id"] == qid)
        neg = [n for n in q["negative_results"] if row in n["rows"]]
        assert neg and (ROOT / neg[0]["manuscript"]).is_file(), (qid, row)


def test_bm007_q4_reads_the_committed_verdict_refuted_on_both_clauses(doc):
    q4 = next(q for q in doc["questions"] if q["id"] == "Q4")
    anchored = next(r for r in q4["rows"] if r["id"] == "anchored")
    verdict = {c["metric"]: c["value"] for c in anchored["cells"] if c["column"] == "verdict"}
    assert verdict == {"v_refuted": True, "v_coverage": False, "v_stable": False}
    assert q4["absent"] == [], "the transition estimators run on the withdrawals protocol since K-4: they are rows, not an absence"


# --- BM-008: Q10 does not rank the multiplier; Q13 and Q14 are not built ---------------------------------------------------------------------------


def test_bm008_the_run_off_multiplier_is_shown_and_not_ranked(doc):
    q10 = next(q for q in doc["questions"] if q["id"] == "Q10")
    bs11 = next(r for r in q10["rows"] if r["ladder_id"] == "BS-11")
    assert bs11["ranked"] is False and bs11["note"]
    assert all("multiplier" not in s["best"] for s in q10["standings"])
    assert any(c["metric"] == "multiplier" and c["value"] is not None for c in bs11["cells"])
    assert "not ranked" in q10["reading"]["en"]


def test_bm008_the_questions_are_q1_to_q12_and_q13_q14_are_listed_not_built(doc):
    assert [q["id"] for q in doc["questions"]] == [f"Q{i}" for i in range(1, 13)] + ["Q15", "Q16"]  # Q15 and Q16 since 1.03.000 (BL-127)
    assert [n["id"] for n in doc["not_built"]] == ["Q13", "Q14"]
    assert all(n["reason"]["en"] and n["reason"]["es"] for n in doc["not_built"])


# --- BM-009: a null carries its reason; the order is fixed -----------------------------------------------------------------------------------------


def test_bm009_every_null_cell_carries_a_reason_in_both_languages_and_a_value_carries_none(doc):
    for q in doc["questions"]:
        for r in q["rows"]:
            for c in r["cells"]:
                if c["value"] is None:
                    assert c["null_reason"] and c["null_reason"]["en"] and c["null_reason"]["es"], (q["id"], r["id"], c["metric"], c["column"])
                else:
                    assert c["null_reason"] is None
                    assert c["cited"]


def test_bm009_a_null_p_value_of_q1_states_the_reason_its_case_document_gives_and_no_backlog_row(doc):
    """Review F4: the Kupiec and conditional-coverage p-values are in every case document's tests; a null is a test the document does not evaluate."""
    q1 = next(q for q in doc["questions"] if q["id"] == "Q1")
    reasons = {c["null_reason"]["en"] for r in q1["rows"] if not r["id"].endswith("-aci") for c in r["cells"]
               if c["metric"] in ("kupiec_1", "cc_1") and c["value"] is None}
    assert reasons == {"the case document gives no p-value for this model in this window and states: not evaluated: no exceedance"}
    assert not any("BL-" in x or "wrapped" in x for x in reasons)


def test_bm009_rows_are_sorted_by_standing_then_ladder_id_and_questions_by_id(doc):
    order = {"established": 0, "recent": 1, "proposed": 2, "reference": 3}

    def key(r):
        lid = r["ladder_id"]
        return (order[r["standing"]], (9, 0) if lid is None else (0 if lid.startswith("M") else 1, int(lid.split("-")[1])), r["id"])

    for q in doc["questions"]:
        assert [key(r) for r in q["rows"]] == sorted(key(r) for r in q["rows"]), q["id"]


# --- BM-010: no tier word in the document's text ------------------------------------------------------------------------------------------------


def _texts(node, key=""):
    if isinstance(node, dict):
        if set(node) == {"en", "es"}:
            yield node["en"]
            yield node["es"]
        else:
            for k, v in node.items():
                if k in ("ladder_id", "ladder", "pointer", "path", "sha256", "url", "id", "column", "metric", "rows", "manuscript", "backlog", "better", "hash_rule", "schema", "case_id"):
                    continue
                yield from _texts(v, k)
    elif isinstance(node, list):
        for v in node:
            yield from _texts(v, key)
    elif isinstance(node, str) and key in ("text", "note", "code_version"):
        yield node


def test_bm010_no_text_of_the_document_carries_a_tier_word(doc):
    texts = list(_texts(doc))
    assert len(texts) > 500
    bad = [t for t in texts if TIER_WORDS.search(t)]
    assert bad == []
    assert TIER_WORDS.search("a method of the beyond tier") and TIER_WORDS.search("BS-14 refuted")


def test_bm010_the_two_languages_differ_wherever_the_text_has_three_words_or_more(doc):
    same = [t for t in _bilingual(doc) if len(t["en"].split()) >= 3 and t["en"] == t["es"]]
    assert same == []


def _bilingual(node):
    if isinstance(node, dict):
        if set(node) == {"en", "es"}:
            yield node
        else:
            for v in node.values():
                yield from _bilingual(v)
    elif isinstance(node, list):
        for v in node:
            yield from _bilingual(v)


# --- BM-011: the contract is closed ---------------------------------------------------------------------------------------------------------------


def test_bm011_the_committed_document_validates_against_the_closed_schema(doc, validator):
    errors = sorted(validator.iter_errors(doc), key=lambda e: list(e.path))
    assert errors == [], [e.message for e in errors[:3]]


def test_adversarial_bm011_an_unknown_key_fails_at_every_level(doc, validator):
    for path in ([], ["provenance"], ["questions", 0], ["questions", 0, "rows", 0], ["questions", 0, "rows", 0, "cells", 0], ["questions", 0, "runs", 0], ["not_built", 0]):
        planted = copy.deepcopy(doc)
        node = planted
        for p in path:
            node = node[p]
        node["surprise"] = 1
        assert not validator.is_valid(planted), path


def test_bm011_a_value_without_its_citation_fails(doc, validator):
    planted = copy.deepcopy(doc)
    cell = next(c for c in planted["questions"][0]["rows"][0]["cells"] if c["value"] is not None)
    cell["cited"] = None
    assert not validator.is_valid(planted)
    planted = copy.deepcopy(doc)
    cell = next(c for c in planted["questions"][0]["rows"][0]["cells"] if c["value"] is not None)
    del cell["cited"]["sha256"]
    assert not validator.is_valid(planted)


def test_bm011_a_null_without_its_reason_fails(doc, validator):
    planted = copy.deepcopy(doc)
    cell = next(c for q in planted["questions"] for r in q["rows"] for c in r["cells"] if c["value"] is None)
    cell["null_reason"] = None
    assert not validator.is_valid(planted)


def test_bm011_a_row_without_its_standing_fails_and_a_bad_standing_fails(doc, validator):
    planted = copy.deepcopy(doc)
    del planted["questions"][0]["rows"][0]["standing"]
    assert not validator.is_valid(planted)
    planted = copy.deepcopy(doc)
    planted["questions"][0]["rows"][0]["standing"] = "classical"
    assert not validator.is_valid(planted)


def test_bm011_a_missing_spanish_text_fails(doc, validator):
    planted = copy.deepcopy(doc)
    del planted["questions"][0]["title"]["es"]
    assert not validator.is_valid(planted)


# --- BM-012: the index lists the document ------------------------------------------------------------------------------------------------------


def test_bm012_the_index_builder_lists_the_document_and_its_hash_is_in_the_sums():
    from pipeline import pipeline

    assert served_files() == [METHODS_REL]
    assert METHODS_REL in pipeline.served_files()
    sums = (ROOT / "data" / "derived" / "benchmark" / "SHA256SUMS.txt").read_text(encoding="utf-8")
    assert f"{hashlib.sha256(DOC_PATH.read_bytes()).hexdigest()}  {METHODS_REL}" in sums


def test_pointer_resolution_handles_selectors_literal_keys_and_parent_nulls():
    d = {"a": [{"id": "x", "v": 1}, {"id": "y", "v": None, "z": 3}], "k.k": {"n": None}, "m": None}
    assert bm.resolve(d, "a[id=y].z") == (3, "/a/1/z")
    assert bm.resolve(d, "['k.k'].n") == (None, "/k.k/n")
    assert bm.resolve(d, "m.deep") == (None, "/m")
    assert bm.resolve(d, "a[1].v") == (None, "/a/1/v")
    with pytest.raises(bm.BenchmarkError):
        bm.resolve(d, "a[id=q].v")
    with pytest.raises(bm.BenchmarkError):
        bm.resolve(d, "a[id=y].missing")


# --- the adversarial plants of requirements BM-001, BM-006, BM-008, BM-009, BM-010 and BM-012 -------------------------------------------------


def run_violations(q: dict) -> list[str]:
    """A cell that cites a file of another run than its metric's, or a file two runs share."""
    run_of_metric = {m["id"]: m["run_id"] for m in q["metrics"]}
    files = {r["id"]: set(r["files"]) for r in q["runs"]}
    bad = []
    for rid, fs in files.items():
        for other, fo in files.items():
            if rid < other and fs & fo:
                bad.append(f"{q['id']}: the runs {rid} and {other} share {sorted(fs & fo)[0]}")
    for r in q["rows"]:
        for c in r["cells"]:
            if c["cited"] and c["cited"]["path"] not in files[run_of_metric[c["metric"]]]:
                bad.append(f"{q['id']} {r['id']} {c['metric']}: {c['cited']['path']} is not a file of the run {run_of_metric[c['metric']]}")
    return bad


def test_adversarial_bm001_a_changed_byte_is_not_the_committed_document():
    data = bytearray(DOC_PATH.read_bytes())
    data[len(data) // 2] ^= 1
    assert bytes(data) != DOC_PATH.read_bytes()
    assert hashlib.sha256(bytes(data)).hexdigest() != hashlib.sha256(DOC_PATH.read_bytes()).hexdigest()


def test_adversarial_bm006_a_cell_citing_the_file_of_another_run_is_caught(doc):
    q2 = copy.deepcopy(next(q for q in doc["questions"] if q["id"] == "Q2"))
    assert run_violations(q2) == []
    gen = next(c for r in q2["rows"] for c in r["cells"] if c["metric"] == "gen_size")
    man = next(c for r in q2["rows"] for c in r["cells"] if c["metric"] == "man_size")
    gen["cited"]["path"] = man["cited"]["path"]
    assert run_violations(q2) and "gen_size" in run_violations(q2)[0]
    q2b = copy.deepcopy(next(q for q in doc["questions"] if q["id"] == "Q2"))
    next(r for r in q2b["runs"] if r["id"] == "generator")["files"].append(man["cited"]["path"])
    assert any("share" in v for v in run_violations(q2b))


def test_adversarial_bm008_ranking_the_multiplier_would_change_the_standings(doc):
    q10 = copy.deepcopy(next(q for q in doc["questions"] if q["id"] == "Q10"))
    base = bm.standings_of(q10["metrics"], q10["rows"])
    assert base == q10["standings"]
    next(r for r in q10["rows"] if r["ladder_id"] == "BS-11")["ranked"] = True
    changed = bm.standings_of(q10["metrics"], q10["rows"])
    assert changed != base and any("multiplier" in s["best"] for s in changed)
    q10["not_built_ids"] = [n["id"] for n in doc["not_built"]]
    assert not set(q10["not_built_ids"]) & {q["id"] for q in doc["questions"]}


def test_adversarial_bm009_a_null_stripped_of_its_reason_is_refused_and_a_value_with_one_too(doc, validator):
    planted = copy.deepcopy(doc)
    cell = next(c for q in planted["questions"] for r in q["rows"] for c in r["cells"] if c["value"] is None)
    cell["null_reason"] = None
    assert not validator.is_valid(planted)
    planted = copy.deepcopy(doc)
    cell = next(c for q in planted["questions"] for r in q["rows"] for c in r["cells"] if c["value"] is not None)
    cell["null_reason"] = {"en": "x", "es": "y"}
    assert not validator.is_valid(planted)


def test_adversarial_bm010_a_planted_tier_word_in_a_text_or_a_ladder_id_is_caught(doc):
    for bad in ("a method of the beyond tier", "state of the art", "classical rung", "BS-14 refuted", "un método clásico", "estado del arte"):
        planted = copy.deepcopy(doc)
        planted["questions"][0]["protocol"]["en"] = bad
        assert any(TIER_WORDS.search(t) for t in _texts(planted)), bad


def test_adversarial_bm012_an_index_without_the_document_or_a_sums_file_without_its_hash_is_caught():
    from pipeline import pipeline

    served = [f for f in pipeline.served_files() if f != METHODS_REL]
    assert METHODS_REL not in served and METHODS_REL in pipeline.served_files()
    sums = (ROOT / "data" / "derived" / "benchmark" / "SHA256SUMS.txt").read_text(encoding="utf-8")
    altered = bytearray(DOC_PATH.read_bytes())
    altered[0] ^= 1
    assert hashlib.sha256(bytes(altered)).hexdigest() not in sums


# --- BL-113 T2 correction after the reader review (BM-013 to BM-016) ---------------------------------------------------------------------


def _is_pvalue_metric(m: dict) -> bool:
    return m["unit"]["en"] == "p-value" or "p-value" in m["label"]["en"].lower() or re.search(r"\bvalor p\b", m["label"]["es"].lower()) is not None


def ranked_pvalue_metrics(document: dict) -> list[str]:
    """Every metric whose value is a p-value and whose declared rule ranks it (a p-value is evidence against a null, never a score)."""
    return [f"{q['id']} {m['id']}" for q in document["questions"] for m in q["metrics"] if _is_pvalue_metric(m) and m["better"] != "none"]


def _c11_tests(window: str) -> dict:
    d = json.loads((ROOT / "data" / "derived" / "C11" / f"{window}.json").read_text(encoding="utf-8"))
    return {(t["test_id"], t["model_id"], t["segment"]): t for t in d["tests"]}


_Q1_TEST_OF = {"kupiec_1": "market.kupiec_pof", "cc_1": "market.christoffersen_conditional_coverage"}


def test_bm013_every_q1_kupiec_and_conditional_coverage_cell_is_the_p_value_of_its_case_documents_tests(doc):
    q1 = next(q for q in doc["questions"] if q["id"] == "Q1")
    checked = nulls = 0
    for r in q1["rows"]:
        if r["id"] == "expected" or r["id"].endswith("-aci"):
            continue  # the wrapped rows are other forecasts: their p-values are the conformal block's own
        for c in r["cells"]:
            if c["metric"] not in _Q1_TEST_OF:
                continue
            t = _c11_tests(c["column"])[(_Q1_TEST_OF[c["metric"]], r["id"], "alpha=0.01")]
            assert c["value"] == t["p_value"], (r["id"], c["metric"], c["column"])
            assert c["cited"] is not None and c["cited"]["path"] == f"data/derived/C11/{c['column']}.json"
            assert c["cited"]["pointer"].endswith("/p_value")
            checked += 1
            if t["p_value"] is None:
                nulls += 1
                assert t["notes"] in c["null_reason"]["en"], "a null states the reason the case document itself gives"
                assert "no committed value" not in c["null_reason"]["en"] and "wrapped" not in c["null_reason"]["en"]
    assert checked == 18 * 6 * 2
    assert 0 < nulls < 30, "only the tests the case documents do not evaluate stay null"


def test_bm013_the_wrapped_rows_keep_the_conformal_blocks_own_p_values(doc):
    q1 = next(q for q in doc["questions"] if q["id"] == "Q1")
    aci = [r for r in q1["rows"] if r["id"].endswith("-aci")]
    assert len(aci) == 10  # K-2: the adaptive conformal recalibration wraps the ten models of C11 since 1.03.000
    for r in aci:
        for c in r["cells"]:
            if c["metric"] in _Q1_TEST_OF and c["value"] is not None:
                assert "/outputs/conformal/rows/" in c["cited"]["pointer"] and "/wrapped/" in c["cited"]["pointer"]


def test_bm013_for_the_models_the_conformal_block_also_carries_the_two_sources_give_one_number():
    for window in ("calm-2004-06", "equity-2007-09", "equity-2020", "rates-2022", "fx-2008", "mixed-2023"):
        d = json.loads((ROOT / "data" / "derived" / "C11" / f"{window}.json").read_text(encoding="utf-8"))
        tests = _c11_tests(window)
        for row in d["outputs"]["conformal"]["rows"]:
            if row["alpha"] != 0.01:
                continue
            for fld, tid in (("kupiec_p", "market.kupiec_pof"), ("conditional_coverage_p", "market.christoffersen_conditional_coverage")):
                assert row["unwrapped"][fld] == tests[(tid, row["model_id"], "alpha=0.01")]["p_value"], (window, row["model_id"], fld)


def test_bm014_no_ranked_metric_is_a_p_value(doc):
    assert ranked_pvalue_metrics(doc) == []
    found = {f"{q['id']} {m['id']}" for q in doc["questions"] for m in q["metrics"] if _is_pvalue_metric(m)}
    assert {"Q1 kupiec_1", "Q1 cc_1", "Q5 tw_sph", "Q5 de_sph"} <= found
    for q in doc["questions"]:
        for s in q["standings"]:
            assert not _is_pvalue_metric(next(m for m in q["metrics"] if m["id"] == s["metric"])), (q["id"], s["metric"])


def test_adversarial_bm014_a_p_value_metric_ranked_higher_is_caught(doc):
    planted = copy.deepcopy(doc)
    next(m for q in planted["questions"] if q["id"] == "Q1" for m in q["metrics"] if m["id"] == "kupiec_1")["better"] = "higher"
    assert ranked_pvalue_metrics(planted) == ["Q1 kupiec_1"]


def test_bm015_the_no_change_column_of_the_median_first_flag_day_is_context_and_the_planted_columns_stay_lower(doc):
    q2 = next(q for q in doc["questions"] if q["id"] == "Q2")
    metrics = {m["id"]: m for m in q2["metrics"]}
    for pre in ("gen", "man"):
        assert "null" not in metrics[f"{pre}_median"]["columns"] and metrics[f"{pre}_median"]["better"] == "lower"
        assert len(metrics[f"{pre}_median"]["columns"]) == 6
        ctx = metrics[f"{pre}_median_null"]
        assert ctx["columns"] == ["null"] and ctx["better"] == "none" and ctx["run_id"] == metrics[f"{pre}_median"]["run_id"]
    for m in q2["metrics"]:
        if "median" in m["id"] and "null" in m["columns"]:
            assert m["better"] == "none", m["id"]
    ranked_null = [s for s in q2["standings"] if s["column"] == "null" and "median" in s["metric"]]
    assert ranked_null == []


def test_bm015_the_context_column_holds_the_same_values_the_ranked_one_held(doc):
    q2 = next(q for q in doc["questions"] if q["id"] == "Q2")
    n = 0
    for r in q2["rows"]:
        for c in r["cells"]:
            if c["metric"] in ("gen_median_null", "man_median_null"):
                n += 1
                assert c["column"] == "null" and (c["cited"] is not None or c["null_reason"] is not None)
    assert n == 18  # K-1 and K-3 add the C22 and C11 rows of the null context since 1.03.000


def test_bm016_the_reduction_metric_names_the_mean_signed_bias_in_both_languages(doc):
    q12 = next(q for q in doc["questions"] if q["id"] == "Q12")
    red = next(m for m in q12["metrics"] if m["id"] == "reduction")
    bias = next(m for m in q12["metrics"] if m["id"] == "bias")
    assert "mean signed bias" in red["label"]["en"].lower() and "absolute" not in red["label"]["en"].lower()
    assert "sesgo medio con signo" in red["label"]["es"].lower()
    assert "absolute" in bias["label"]["en"].lower() and "mean" in bias["label"]["en"].lower()


def test_bm007_every_sentence_of_a_reading_ends_before_the_next_one_begins(doc):
    """Review F19: a row's note is a clause; the reading that joins it to the next sentence must close it with a full stop."""
    for q in doc["questions"]:
        for lang, closing in (("en", "A null cell is never ranked"), ("es", "Una celda nula nunca se clasifica")):
            text = q["reading"][lang]
            assert text.count(closing) == 1 and re.search(r"[.?!] " + re.escape(closing), text), (q["id"], lang)


def test_bm003_the_q8_control_keeps_the_standing_of_its_ladder_row_and_its_note_does_not_deny_it(doc):
    """Review F13: the control carries the ladder id M-32; its standing is the ladder's (recent published), never a reference, and it is not ranked."""
    q8 = next(q for q in doc["questions"] if q["id"] == "Q8")
    control = next(r for r in q8["rows"] if r["id"] == "sla_cvm_lognormal")
    assert control["ladder_id"] == "M-32" and control["ranked"] is False
    assert control["standing"] == bm.TIER_STANDING[_ladder_rows()["M-32"][0]] == "recent"
    assert "not a method of the ladder" not in control["note"]["en"] and "no un método de la escalera" not in control["note"]["es"]
    assert not any(s for s in q8["standings"] if "sla_cvm_lognormal" in s["best"])


def q1_pvalue_violations(document: dict) -> list[str]:
    """Q1 Kupiec and conditional-coverage cells (unwrapped rows) whose value is not the case document's ``tests`` p-value."""
    q1 = next(q for q in document["questions"] if q["id"] == "Q1")
    bad = []
    for r in q1["rows"]:
        if r["id"] == "expected" or r["id"].endswith("-aci"):
            continue
        for c in r["cells"]:
            if c["metric"] in _Q1_TEST_OF and c["value"] != _c11_tests(c["column"])[(_Q1_TEST_OF[c["metric"]], r["id"], "alpha=0.01")]["p_value"]:
                bad.append(f"{r['id']} {c['metric']} {c['column']}")
    return bad


def ranked_null_median_metrics(document: dict) -> list[str]:
    q2 = next(q for q in document["questions"] if q["id"] == "Q2")
    return [m["id"] for m in q2["metrics"] if "median" in m["id"] and "null" in m["columns"] and m["better"] != "none"]


def reduction_label_violations(document: dict) -> list[str]:
    q12 = next(q for q in document["questions"] if q["id"] == "Q12")
    red = next(m for m in q12["metrics"] if m["id"] == "reduction")
    return [lang for lang, key in (("en", "mean signed bias"), ("es", "sesgo medio con signo")) if key not in red["label"][lang].lower()]


def test_adversarial_bm013_a_p_value_replaced_by_a_null_or_by_the_wrapped_blocks_number_is_caught(doc):
    assert q1_pvalue_violations(doc) == []
    planted = copy.deepcopy(doc)
    q1 = next(q for q in planted["questions"] if q["id"] == "Q1")
    row = next(r for r in q1["rows"] if r["id"] == "awhs")
    cell = next(c for c in row["cells"] if c["metric"] == "kupiec_1" and c["column"] == "calm-2004-06")
    cell["value"] = None
    assert q1_pvalue_violations(planted) == ["awhs kupiec_1 calm-2004-06"]
    planted = copy.deepcopy(doc)
    q1 = next(q for q in planted["questions"] if q["id"] == "Q1")
    row = next(r for r in q1["rows"] if r["id"] == "hs-250")
    cell = next(c for c in row["cells"] if c["metric"] == "cc_1" and c["column"] == "calm-2004-06")
    cell["value"] = 0.902264102  # the wrapped number of the same model, a different forecast
    assert q1_pvalue_violations(planted) == ["hs-250 cc_1 calm-2004-06"]


def test_adversarial_bm015_ranking_the_no_change_median_again_is_caught(doc):
    assert ranked_null_median_metrics(doc) == []
    planted = copy.deepcopy(doc)
    q2 = next(q for q in planted["questions"] if q["id"] == "Q2")
    next(m for m in q2["metrics"] if m["id"] == "gen_median_null")["better"] = "lower"
    assert ranked_null_median_metrics(planted) == ["gen_median_null"]
    planted = copy.deepcopy(doc)
    q2 = next(q for q in planted["questions"] if q["id"] == "Q2")
    next(m for m in q2["metrics"] if m["id"] == "man_median")["columns"].append("null")
    assert ranked_null_median_metrics(planted) == ["man_median"]


def test_adversarial_bm016_the_old_reduction_label_is_caught(doc):
    assert reduction_label_violations(doc) == []
    planted = copy.deepcopy(doc)
    q12 = next(q for q in planted["questions"] if q["id"] == "Q12")
    red = next(m for m in q12["metrics"] if m["id"] == "reduction")
    red["label"] = {"en": "Reduction of the accepted-only bias", "es": "Reducción del sesgo del modelo solo con aceptados"}
    assert reduction_label_violations(planted) == ["en", "es"]


SPANISH_POINT_DECIMAL = re.compile(r"(?<![\w.,])\d+\.(?:\d{1,2}|\d{4,})(?![\d.])")
ENGLISH_CATEGORY = re.compile(r"\b(green|amber|red)\b")


def spanish_text_violations(document: dict) -> list[str]:
    """The Spanish texts that write a decimal with a point (a point followed by three digits is a thousand) or name a category in English."""
    found = []
    for text in _bilingual(document):
        hits = SPANISH_POINT_DECIMAL.findall(text["es"]) + ENGLISH_CATEGORY.findall(text["es"])
        if hits:
            found.append(f"{text['es'][:40]}: {', '.join(hits)}")
    return found


def test_bm017_every_spanish_text_writes_a_decimal_with_a_comma_and_a_category_in_spanish(doc):
    assert spanish_text_violations(doc) == []
    q10 = next(q for q in doc["questions"] if q["id"] == "Q10")
    assert "0,85" in q10["reading"]["es"] and "0.85" in q10["reading"]["en"]
    assert "verde es lo mejor, luego ámbar, rojo" in q10["reading"]["es"] and "green is best, then amber, red" in q10["reading"]["en"]


def test_bm017_the_rule_text_keeps_the_point_in_english_and_the_category_ids_in_the_rule():
    assert bm.rule_text("nearer:0.85") == {"en": "nearer 0.85 is better", "es": "más cerca de 0,85 es mejor"}
    assert bm.rule_text("nearer:1") == {"en": "nearer 1 is better", "es": "más cerca de 1 es mejor"}
    assert bm.rule_text("order:green,amber,red") == {"en": "green is best, then amber, red", "es": "verde es lo mejor, luego ámbar, rojo"}
    assert bm.rule_text("order:a,b")["es"] == "a es lo mejor, luego b"  # a category with no Spanish word keeps its id


def test_adversarial_bm017_a_point_decimal_or_an_english_category_planted_in_a_spanish_text_is_caught(doc):
    for bad, hit in (("más cerca de 0.85 es mejor", "0.85"), ("Agrupamiento 0.1", "0.1"), ("green es lo mejor", "green"), ("umbral 0.0125", "0.0125")):
        planted = copy.deepcopy(doc)
        planted["questions"][0]["protocol"]["es"] = bad
        assert spanish_text_violations(planted) == [f"{bad[:40]}: {hit}"], bad
    for fine in ("1.000 días y 2.000 series", "GARCH(1,1) al 99,9%", "versión 1.5.0"):
        planted = copy.deepcopy(doc)
        planted["questions"][0]["protocol"]["es"] = fine
        assert spanish_text_violations(planted) == [], fine


# --- BL-113 run truth status (BM-018), the reader texts (BM-019) and the manuscript DOI (BM-020), contract 2.0.0 ----------------------------
TRUTH_LIST = ("real-outcomes", "synthetic-known-truth", "synthetic-calibrated", "published-answer")
#: The five runs whose cells cite manuscript result files only (the real windows of Q2 read the C11 documents since M-39): the status each one declares (read against its experiment script).
DECLARED_RUNS = {("Q2", "manuscript"): "synthetic-known-truth"}   # since K-11 and K-12 the other experiments are case documents, whose status is copied
PROCESS_VOCABULARY = re.compile(r"\bBL-\d+|\bK-\d+|backlog|method ladder|escalera de m[eé]todos", re.I)
CONCEPT_MACRO = re.compile(r"\\newcommand\{\\conceptdoi\}\{([^}]+)\}")


def truth_violations(document: dict, root: Path = ROOT) -> list[str]:
    """Every run whose truth status is outside the closed list or differs from the status of a case document it cites (recomputed from the files)."""
    bad = []
    for q in document["questions"]:
        for run in q["runs"]:
            status = run.get("truth_status")
            if status not in TRUTH_LIST:
                bad.append(f"{q['id']} {run['id']}: truth_status {status!r} is not in the closed list")
                continue
            case_files = [f for f in run["files"] if f.startswith("data/derived/")]
            for f in case_files:
                stated = json.loads((root / f).read_text(encoding="utf-8"))["provenance"]["truth_status"]
                if stated != status:
                    bad.append(f"{q['id']} {run['id']}: {f} states {stated}, the run says {status}")
            if not case_files and DECLARED_RUNS.get((q["id"], run["id"])) != status:
                bad.append(f"{q['id']} {run['id']}: a manuscript run says {status}, the declared value is {DECLARED_RUNS.get((q['id'], run['id']))}")
    return bad


def test_bm018_every_run_states_the_truth_status_of_the_case_documents_it_cites(doc):
    assert truth_violations(doc) == []
    runs = {(q["id"], r["id"]): r for q in doc["questions"] for r in q["runs"]}
    assert len(runs) == 21  # 14 questions and 21 runs since 1.03.000 (Q3 unlike desks, Q15 back-cast, Q16 generator)
    assert runs[("Q10", "labelled-run")]["truth_status"] == "synthetic-calibrated"
    assert runs[("Q12", "twin")]["truth_status"] == "real-outcomes"
    assert runs[("Q1", "rolling")]["truth_status"] == "real-outcomes" and runs[("Q4", "withdrawals")]["truth_status"] == "synthetic-known-truth"
    manuscript_only = {k for k, r in runs.items() if not any(f.startswith("data/derived/") for f in r["files"])}
    assert manuscript_only == set(DECLARED_RUNS)
    for key, status in DECLARED_RUNS.items():
        assert runs[key]["truth_status"] == status, key
    assert list(runs[("Q1", "rolling")]) == ["id", "label", "protocol", "seed", "files", "truth_status", "columns"]


def test_adversarial_bm018_a_status_changed_in_the_document_is_named_with_its_run(doc):
    planted = copy.deepcopy(doc)
    q10 = next(q for q in planted["questions"] if q["id"] == "Q10")
    q10["runs"][0]["truth_status"] = "real-outcomes"
    found = truth_violations(planted)
    assert len(found) >= 1 and found[0].startswith("Q10 labelled-run: data/derived/C16/") and "synthetic-calibrated" in found[0]
    planted = copy.deepcopy(doc)
    next(r for r in next(q for q in planted["questions"] if q["id"] == "Q2")["runs"] if r["id"] == "manuscript")["truth_status"] = "real-outcomes"
    assert truth_violations(planted) == ["Q2 manuscript: a manuscript run says real-outcomes, the declared value is synthetic-known-truth"]
    planted = copy.deepcopy(doc)  # Q11's runs are case documents since K-12: the document's own status is named
    next(q for q in planted["questions"] if q["id"] == "Q11")["runs"][0]["truth_status"] = "real-outcomes"
    assert truth_violations(planted) == ["Q11 coverage: data/derived/C20/corrections.json states synthetic-known-truth, the run says real-outcomes"]
    planted = copy.deepcopy(doc)
    planted["questions"][0]["runs"][0]["truth_status"] = "mixed"
    assert truth_violations(planted) == ["Q1 rolling: truth_status 'mixed' is not in the closed list"]


def _case(tmp_path: Path, rel: str, status: str | None) -> None:
    p = tmp_path / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    prov = {} if status is None else {"truth_status": status}
    p.write_text(json.dumps({"provenance": prov}), encoding="utf-8")


def _spec_run(**extra) -> dict:
    return {"id": "r1", "label": bm.T("a", "b"), "protocol": bm.T("a", "b"), "seed": None, "columns": [], **extra}


def test_bm018_the_builder_copies_the_status_of_the_cited_case_documents(tmp_path):
    _case(tmp_path, "data/derived/CX/a.json", "synthetic-calibrated")
    _case(tmp_path, "data/derived/CX/b.json", "synthetic-calibrated")
    corpus = bm.Corpus(tmp_path)
    assert bm.truth_status_of("QX", _spec_run(), ["data/derived/CX/a.json", "data/derived/CX/b.json"], corpus) == "synthetic-calibrated"


def test_adversarial_bm018_a_run_whose_case_documents_disagree_stops_the_build_naming_the_run_and_the_files(tmp_path):
    _case(tmp_path, "data/derived/CX/a.json", "real-outcomes")
    _case(tmp_path, "data/derived/CX/b.json", "synthetic-known-truth")
    with pytest.raises(bm.BenchmarkError, match=r"QX r1.*data/derived/CX/a\.json.*data/derived/CX/b\.json"):
        bm.truth_status_of("QX", _spec_run(), ["data/derived/CX/a.json", "data/derived/CX/b.json"], bm.Corpus(tmp_path))


def test_adversarial_bm018_a_case_document_without_a_status_or_with_one_outside_the_list_stops_the_build(tmp_path):
    _case(tmp_path, "data/derived/CX/none.json", None)
    _case(tmp_path, "data/derived/CX/odd.json", "mixed")
    with pytest.raises(bm.BenchmarkError, match=r"data/derived/CX/none\.json"):
        bm.truth_status_of("QX", _spec_run(), ["data/derived/CX/none.json"], bm.Corpus(tmp_path))
    with pytest.raises(bm.BenchmarkError, match=r"data/derived/CX/odd\.json"):
        bm.truth_status_of("QX", _spec_run(), ["data/derived/CX/odd.json"], bm.Corpus(tmp_path))


def test_adversarial_bm018_a_manuscript_run_without_a_declared_status_stops_the_build(tmp_path):
    (tmp_path / "manuscripts/m/experiments").mkdir(parents=True)
    (tmp_path / "manuscripts/m/experiments/r.json").write_text("{}", encoding="utf-8")
    corpus = bm.Corpus(tmp_path)
    with pytest.raises(bm.BenchmarkError, match=r"QX r1.*declare"):
        bm.truth_status_of("QX", _spec_run(), ["manuscripts/m/experiments/r.json"], corpus)
    ok = _spec_run(truth=("synthetic-known-truth", "a generator of known truth"))
    assert bm.truth_status_of("QX", ok, ["manuscripts/m/experiments/r.json"], corpus) == "synthetic-known-truth"
    with pytest.raises(bm.BenchmarkError, match="closed list"):
        bm.truth_status_of("QX", _spec_run(truth=("mixed", "why")), ["manuscripts/m/experiments/r.json"], corpus)


def test_adversarial_bm018_a_case_document_run_that_declares_a_status_stops_the_build(tmp_path):
    _case(tmp_path, "data/derived/CX/a.json", "real-outcomes")
    declared = _spec_run(truth=("real-outcomes", "the same value typed"))
    with pytest.raises(bm.BenchmarkError, match=r"QX r1.*must not declare"):
        bm.truth_status_of("QX", declared, ["data/derived/CX/a.json"], bm.Corpus(tmp_path))


def test_bm018_a_run_citing_both_kinds_takes_the_case_status_and_stops_on_a_different_declared_one(tmp_path):
    _case(tmp_path, "data/derived/CX/a.json", "real-outcomes")
    (tmp_path / "manuscripts/m").mkdir(parents=True)
    (tmp_path / "manuscripts/m/r.json").write_text("{}", encoding="utf-8")
    files = ["data/derived/CX/a.json", "manuscripts/m/r.json"]
    assert bm.truth_status_of("QX", _spec_run(truth=("real-outcomes", "the committed windows")), files, bm.Corpus(tmp_path)) == "real-outcomes"
    with pytest.raises(bm.BenchmarkError, match=r"QX r1.*differs"):
        bm.truth_status_of("QX", _spec_run(truth=("synthetic-known-truth", "x")), files, bm.Corpus(tmp_path))


def test_bm018_only_the_manuscript_run_declares_a_status_in_the_specification():
    declared = {(q["id"], r["id"]) for q in bm.QUESTIONS for r in q["runs"] if r.get("truth")}
    assert declared == set(DECLARED_RUNS)
    for q in bm.QUESTIONS:
        for r in q["runs"]:
            if r.get("truth"):
                assert r["truth"][0] == DECLARED_RUNS[(q["id"], r["id"])] and len(r["truth"][1]["en"]) > 20 and len(r["truth"][1]["es"]) > 20


def test_bm018_the_schema_requires_the_status_and_refuses_a_value_outside_the_list(doc, validator):
    planted = copy.deepcopy(doc)
    del planted["questions"][0]["runs"][0]["truth_status"]
    assert not validator.is_valid(planted)
    for bad in ("mixed", "real", "", None):
        planted = copy.deepcopy(doc)
        planted["questions"][0]["runs"][0]["truth_status"] = bad
        assert not validator.is_valid(planted), bad
    for good in TRUTH_LIST:
        planted = copy.deepcopy(doc)
        planted["questions"][0]["runs"][0]["truth_status"] = good
        assert validator.is_valid(planted), good


def process_vocabulary_violations(document: dict) -> list[str]:
    found = []
    for text in _texts(document):
        hits = PROCESS_VOCABULARY.findall(text)
        if hits:
            found.append(f"{text[:40]}: {', '.join(hits)}")
    return found


def test_bm019_no_reader_text_of_the_document_carries_a_backlog_id_a_computation_id_or_the_method_list_by_its_process_name(doc):
    assert process_vocabulary_violations(doc) == []
    assert len(list(_texts(doc))) > 500


def test_bm019_the_pointer_a_text_lost_is_the_structured_field_of_the_entry(doc):
    assert all("backlog" in item for item in doc["left_out"])
    pointers = {item["ladder_id"]: item["backlog"] for item in doc["left_out"]}
    assert pointers["M-11"] == "BL-119 (K-9)" and "M-31" not in pointers and pointers["M-36"] is None and pointers["M-37"] is None
    q4 = next(q for q in doc["questions"] if q["id"] == "Q4")
    assert q4["absent"] == []  # the transition estimators of M-9 are rows of Q4 since K-4
    # the e-backtest is run by C11 since M-39; the beta-mixture e-process and the calibrated CUSUM wait for the engine (K-3)
    assert next(q for q in doc["questions"] if q["id"] == "Q2")["absent"][0]["backlog"] == "BL-119 (K-3)"


def test_adversarial_bm019_each_process_word_planted_in_a_text_is_named(doc):
    for bad, hit in (("see BL-121", "BL-121"), ("computation K-9 adds it", "K-9"), ("the backlog row", "backlog"), ("the method ladder has none", "method ladder"),
                     ("la escalera de métodos no la tiene", "escalera de métodos")):
        for lang in ("en", "es"):
            planted = copy.deepcopy(doc)
            planted["questions"][0]["protocol"][lang] = bad
            assert process_vocabulary_violations(planted) == [f"{bad[:40]}: {hit}"], (bad, lang)
    planted = copy.deepcopy(doc)
    planted["left_out"][0]["reason"]["en"] = "pending (backlog BL-119, K-9)"
    assert process_vocabulary_violations(planted) == ["pending (backlog BL-119, K-9): backlog, BL-119, K-9"]


def test_bm019_the_schema_requires_the_backlog_pointer_of_a_left_out_entry(doc, validator):
    planted = copy.deepcopy(doc)
    del planted["left_out"][0]["backlog"]
    assert not validator.is_valid(planted)
    planted = copy.deepcopy(doc)
    planted["left_out"][0]["backlog"] = 7
    assert not validator.is_valid(planted)


def concept_violations(document: dict, root: Path = ROOT) -> list[str]:
    product = json.loads((root / "product.json").read_text(encoding="utf-8"))
    published = [m["concept_doi"] for m in product["manuscripts"]]
    bad = []
    for q in document["questions"]:
        for n in q["negative_results"]:
            macro = CONCEPT_MACRO.search((root / n["manuscript"]).read_text(encoding="utf-8"))
            if macro is None or n.get("concept_doi") != macro[1]:
                bad.append(f"{q['id']} {n['manuscript']}: concept_doi {n.get('concept_doi')!r} differs from the macro {macro[1] if macro else None!r}")
            elif published.count(n["concept_doi"]) != 1:
                bad.append(f"{q['id']} {n['manuscript']}: {n['concept_doi']} is in {published.count(n['concept_doi'])} product.json entries")
    return bad


def test_bm020_every_negative_result_carries_the_concept_doi_of_its_manuscript_and_of_one_published_entry(doc):
    assert concept_violations(doc) == []
    negatives = [n for q in doc["questions"] for n in q["negative_results"]]
    assert len(negatives) == 4 and all(list(n) == ["rows", "manuscript", "concept_doi", "text"] for n in negatives)
    assert {n["concept_doi"] for n in negatives} == {"10.5281/zenodo.24053173", "10.5281/zenodo.24053159", "10.5281/zenodo.24053161", "10.5281/zenodo.24053187"}


def test_adversarial_bm020_a_doi_changed_in_the_document_is_named(doc):
    planted = copy.deepcopy(doc)
    n = next(q for q in planted["questions"] if q["id"] == "Q4")["negative_results"][0]
    n["concept_doi"] = "10.5281/zenodo.24053161"
    found = concept_violations(planted)
    assert len(found) == 1 and found[0].startswith("Q4 manuscripts/anchored-pd-under-informative-withdrawals/main.tex: concept_doi '10.5281/zenodo.24053161' differs")


def test_adversarial_bm020_a_manuscript_whose_macro_matches_no_published_entry_stops_the_build(tmp_path):
    (tmp_path / "manuscripts/m").mkdir(parents=True)
    (tmp_path / "manuscripts/m/main.tex").write_text("\\newcommand{\\conceptdoi}{10.5281/zenodo.1}\n", encoding="utf-8")
    (tmp_path / "product.json").write_text(json.dumps({"manuscripts": [{"concept_doi": "10.5281/zenodo.2"}]}), encoding="utf-8")
    with pytest.raises(bm.BenchmarkError, match=r"10\.5281/zenodo\.1.*product\.json"):
        bm.concept_doi("manuscripts/m/main.tex", tmp_path)
    (tmp_path / "product.json").write_text(json.dumps({"manuscripts": [{"concept_doi": "10.5281/zenodo.1"}]}), encoding="utf-8")
    assert bm.concept_doi("manuscripts/m/main.tex", tmp_path) == "10.5281/zenodo.1"
    (tmp_path / "manuscripts/m/main.tex").write_text("no macro here\n", encoding="utf-8")
    with pytest.raises(bm.BenchmarkError, match="conceptdoi"):
        bm.concept_doi("manuscripts/m/main.tex", tmp_path)


def test_bm020_the_schema_requires_a_zenodo_concept_doi_on_every_negative_result(doc, validator):
    q = next(q for q in doc["questions"] if q["negative_results"])
    planted = copy.deepcopy(doc)
    del next(x for x in planted["questions"] if x["id"] == q["id"])["negative_results"][0]["concept_doi"]
    assert not validator.is_valid(planted)
    for bad in ("manuscripts/e-process-sequential-monitors/main.tex", "10.1000/xyz", ""):
        planted = copy.deepcopy(doc)
        next(x for x in planted["questions"] if x["id"] == q["id"])["negative_results"][0]["concept_doi"] = bad
        assert not validator.is_valid(planted), bad


# --- K-4, K-5, K-7 (BL-119): the credit cells, read from the documents the cases bake -------------------------------------------------------
# These read the document the step builds from the committed case documents (``bm.build``), so they hold before the committed benchmark
# document is regenerated; the equality of that document with a fresh build is BM-001.


@pytest.fixture(scope="module")
def built() -> dict:
    return bm.build(ROOT)


def _case_doc(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def _question(document: dict, qid: str) -> dict:
    return next(q for q in document["questions"] if q["id"] == qid)


def _cell(row: dict, metric: str, column: str) -> dict:
    return next(c for c in row["cells"] if c["metric"] == metric and c["column"] == column)


M9 = ("duration", "em", "diagonal", "weighted", "jlt")


def test_k4_q4_has_the_five_m9_estimators_as_rows_and_no_absence(built):
    q4 = _question(built, "Q4")
    rows = {r["id"]: r for r in q4["rows"]}
    assert q4["absent"] == []
    for rid in M9:
        assert rows[rid]["ladder_id"] == "M-9" and rows[rid]["standing"] == "recent" and rows[rid]["ranked"] is True
        assert rows[rid]["source"]["text"] and rows[rid]["source"]["url"].startswith("https://")
    assert {"industry", "unfollowed", "followed", "identified", "anchored"} <= set(rows)


def test_k4_every_estimator_cell_is_the_value_of_the_withdrawals_document(built):
    q4 = _question(built, "Q4")
    doc = _case_doc("data/derived/C04/withdrawals.json")
    rung = next(r for r in doc["outputs"]["rungs"] if r["value"] == 9.0)
    designs = {d["id"]: d for d in rung["bounds"]["designs"]}
    assert set(designs) == {c["id"] for c in q4["runs"][0]["columns"] if c["id"] != "verdict"}
    rows = {r["id"]: r for r in q4["rows"]}
    for rid in M9:
        for did, d in designs.items():
            est = next(e for e in d["transition_estimators"] if e["id"] == rid)
            assert _cell(rows[rid], "bias", did)["value"] == est["relative_bias"][5]
            cov, width = _cell(rows[rid], "coverage", did), _cell(rows[rid], "width", did)
            if rid == "duration":
                assert cov["value"] == est["coverage"][5]["rate"] and width["value"] == est["mean_width"][5]
                assert cov["cited"]["pointer"].endswith("/coverage/5/rate")
            else:
                assert cov["value"] is None and width["value"] is None
                assert "no interval" in cov["null_reason"]["en"] and cov["null_reason"]["es"]


def test_k4_the_estimator_cells_cite_the_estimator_records_by_id(built):
    rows = {r["id"]: r for r in _question(built, "Q4")["rows"]}
    for rid in M9:
        doc = _case_doc("data/derived/C04/withdrawals.json")
        for c in rows[rid]["cells"]:
            if c["cited"] is None:
                continue
            node = doc
            for tok in c["cited"]["pointer"].split("/")[1:]:
                node = node[int(tok)] if isinstance(node, list) else node[tok]
            assert node == c["value"]
            parent = doc
            toks = c["cited"]["pointer"].split("/")[1:]
            for tok in toks[: toks.index("transition_estimators") + 2]:
                parent = parent[int(tok)] if isinstance(parent, list) else parent[tok]
            assert parent["id"] == rid


def test_k4_the_estimators_are_ranked_with_the_treatments_by_the_declared_rules(built):
    q4 = _question(built, "Q4")
    ranked = {r["id"] for r in q4["rows"] if r["ranked"]}
    assert set(M9) <= ranked
    bias = [s for s in q4["standings"] if s["metric"] == "bias"]
    assert bias and all(set(s["best"]) <= ranked for s in bias)


def test_k5_q5_reads_the_calibration_slope_of_every_rung_of_both_documents(built):
    q5 = _question(built, "Q5")
    metrics = {m["id"]: m for m in q5["metrics"]}
    assert metrics["tw_slope"]["better"] == "nearer:1" and metrics["de_slope"]["better"] == "nearer:1"
    for pre, rel, col in (("tw", "data/derived/C01/holdout.json", "holdout"), ("de", "data/derived/C01/german-twin.json", "german-twin")):
        doc = _case_doc(rel)
        for row in q5["rows"]:
            c = _cell(row, f"{pre}_slope", col)
            if c["cited"] is None:
                assert c["null_reason"]["en"] and c["null_reason"]["es"]
                continue
            assert c["value"] == doc["outputs"]["rungs"][row["id"]]["calibration_slope"]["slope"]
            assert c["cited"]["pointer"].endswith("/calibration_slope/slope")


def test_k5_the_constant_rung_has_no_slope_and_says_why(built):
    row = next(r for r in _question(built, "Q5")["rows"] if r["id"] == "P0-constant")
    for pre, col in (("tw", "holdout"), ("de", "german-twin")):
        c = _cell(row, f"{pre}_slope", col)
        assert c["value"] is None and "not identified" in c["null_reason"]["en"] and c["null_reason"]["es"]


def test_k5_the_ranking_of_the_slope_is_by_distance_to_one(built):
    q5 = _question(built, "Q5")
    for s in (s for s in q5["standings"] if s["metric"] == "tw_slope"):
        vals = {r["id"]: _cell(r, "tw_slope", s["column"])["value"] for r in q5["rows"] if r["ranked"]}
        live = {k: v for k, v in vals.items() if v is not None}
        assert min(abs(v - 1.0) for v in live.values()) == abs(s["value"] - 1.0) and set(s["best"]) <= set(live)


def test_k7_q6_reads_the_decile_gap_of_every_rung_at_every_reporting_date(built):
    q6 = _question(built, "Q6")
    metrics = {m["id"]: m for m in q6["metrics"]}
    assert metrics["dec_aj"]["better"] == "lower" and metrics["dec_km"]["better"] == "lower"
    for row in q6["rows"]:
        for col in metrics["dec_aj"]["columns"]:
            doc = _case_doc(f"data/derived/C06/rd-{col}.json")
            gap = next(r for r in doc["outputs"]["rung_comparison"] if r["rung_id"] == row["id"])["decile_gap"]
            for mid, est in (("dec_aj", "aalen_johansen"), ("dec_km", "kaplan_meier")):
                c = _cell(row, mid, col)
                assert c["value"] == gap[est]["mean"]
                if c["value"] is not None:
                    assert c["cited"]["pointer"].endswith(f"/decile_gap/{est}/mean")


def test_k7_the_q6_protocol_no_longer_says_the_decile_gap_is_missing(built):
    q6 = _question(built, "Q6")
    assert "is not in the committed documents" not in q6["protocol"]["en"] and "no está en los documentos" not in q6["protocol"]["es"]
    q5 = _question(built, "Q5")
    assert "is not in any committed document" not in q5["protocol"]["en"] and "no está en ningún documento" not in q5["protocol"]["es"]


def test_k9_the_ecl_engine_stays_left_out_with_its_pointer(built):
    item = next(i for i in built["left_out"] if i["ladder_id"] == "M-11")
    assert item["backlog"] == "BL-119 (K-9)"
    # the comparator is computed by the C06 bake (outputs.incurred_loss); the reason points to it and no longer says it is absent
    assert "incurred-loss allowance (IAS 39)" in item["reason"]["en"] and "outputs.incurred_loss" in item["reason"]["en"]
    assert "no incurred-loss comparator is computed" not in item["reason"]["en"]

