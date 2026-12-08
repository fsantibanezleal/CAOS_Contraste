"""M15 T1: the unit gate (CONTRACT 3 of CAOS_MANAGE conventions/units-gate.md), on synthetic documents and pairs.

CT-2402 (the four target kinds) and CT-2403 (a constant prediction is advisory) are the requirements these tests gate;
the path expressions, the spec errors, the ordering and the standard-library rule are the module's own contract.
"""
from __future__ import annotations

import ast
import copy
import json
import pathlib
import random

import pytest

from pipeline.stages import unit_gate as ug

MODULE = pathlib.Path(ug.__file__)


def pair(**kw):
    base = {"id": "p", "file": "*.json", "prediction": "pred", "target": "target", "kind": "series", "unit": "USD"}
    base.update(kw)
    return base


def run(pair_spec, doc, case="CX", rel="a.json"):
    return ug.check_document(case, rel, doc, {case: {"pairs": [pair_spec]}})


def classes(result):
    return sorted(v["class"] for v in result.violations + result.advisories)


# ---- CT-2402: the four kinds ---------------------------------------------------------------------------------------

def test_target_kinds():
    # series: [lo - span, hi + span] = [10 - 10, 20 + 10] = [0, 30]
    series = pair(kind="series")
    assert run(series, {"pred": [29.0], "target": [10, 20]}).violations == []
    assert run(series, {"pred": [-0.5], "target": [10, 20]}).violations[0]["class"] == "prediction_outside_observable"
    assert run(series, {"pred": [30.5], "target": [10, 20]}).violations[0]["class"] == "prediction_outside_observable"
    v = run(series, {"pred": [100.0, 200.0], "target": [10, 20]}).violations[0]
    assert v["target_range"] == [0.0, 30.0] and v["prediction_range"] == [100.0, 200.0] and v["blocking"] is True
    assert v["unit"] == "USD" and v["pair"] == "p" and v["case"] == "CX" and v["file"] == "a.json" and v["method"] is None

    # binary: the label domain [0, 1] widened by its span is [-1, 2]; a PD written in percent fails, a fraction passes
    binary = pair(kind="binary")
    assert run(binary, {"pred": [0.22, 0.5], "target": [0.1, 0.2]}).violations == []
    assert run(binary, {"pred": [1.9], "target": [0.1, 0.2]}).violations == []
    pct = run(binary, {"pred": [22.0, 25.0], "target": [0.1, 0.2]}).violations
    assert [v["class"] for v in pct] == ["prediction_outside_observable"] and pct[0]["target_range"] == [-1.0, 2.0]
    # a binary pair needs no published target
    assert run(pair(kind="binary", target=None), {"pred": [0.3, 0.4]}).violations == []
    assert run(pair(kind="binary", target=None), {"pred": [22.0]}).violations != []

    # scalar: [t - |t|, t + |t|]
    scalar = pair(kind="scalar")
    assert run(scalar, {"pred": [1.9], "target": 1.0}).violations == []
    assert run(scalar, {"pred": [2.1], "target": 1.0}).violations[0]["target_range"] == [0.0, 2.0]
    assert run(scalar, {"pred": [-1.9], "target": -1.0}).violations == []  # t negative: [-2, 0]
    assert run(scalar, {"pred": [-2.5], "target": -1.0}).violations[0]["target_range"] == [-2.0, 0.0]
    # scalar 0: the pair's zero_scale, else a spec error
    assert run(pair(kind="scalar", zero_scale=0.5), {"pred": [0.4], "target": 0.0}).violations == []
    z = run(pair(kind="scalar", zero_scale=0.5), {"pred": [0.6], "target": 0.0}).violations[0]
    assert z["target_range"] == [-0.5, 0.5]
    with pytest.raises(ug.UnitGateError, match="zero_scale"):
        run(scalar, {"pred": [0.1], "target": 0.0})

    # bound: finite and inside the domain, an open end is null, never compared with a target
    bound = pair(kind="bound", domain=[0, 1], reason="an upper confidence bound after few defaults", target=None)
    assert run(bound, {"pred": [0.0, 0.4, 1.0]}).violations == []
    b = run(bound, {"pred": [0.4, 22.0]}).violations  # a bound is checked value by value
    assert [v["class"] for v in b] == ["prediction_outside_observable"] and b[0]["target_range"] == [0.0, 1.0]
    open_end = pair(kind="bound", domain=[0, None], reason="a non-negative amount", target=None)
    assert run(open_end, {"pred": [0.0, 1e12]}).violations == []
    assert run(open_end, {"pred": [-1.0]}).violations != []
    # a bound is never compared with a target even when one is declared
    with_target = pair(kind="bound", domain=[0, 1], reason="conservative by design")
    assert run(with_target, {"pred": [0.9], "target": [1000.0]}).violations == []


def test_a_prediction_partly_inside_the_widened_range_passes():
    for kind, doc in (("series", {"pred": [15.0, 500.0], "target": [10, 20]}),
                      ("scalar", {"pred": [1.5, 90.0], "target": 1.0}),
                      ("binary", {"pred": [0.2, 22.0], "target": [0.1, 0.2]})):
        assert run(pair(kind=kind), doc).violations == [], kind
    # every prediction outside, on both sides, still fails
    assert run(pair(kind="series"), {"pred": [-50.0, 500.0], "target": [10, 20]}).violations != []


def test_the_range_slack_is_one_full_range():
    assert ug.RANGE_SLACK == 1.0


def test_series_with_zero_span_needs_zero_scale():
    flat = {"pred": [10.5], "target": [10.0, 10.0]}
    with pytest.raises(ug.UnitGateError, match="zero_scale"):
        run(pair(kind="series"), flat)
    assert run(pair(kind="series", zero_scale=1.0), flat).violations == []
    assert run(pair(kind="series", zero_scale=1.0), {"pred": [12.0], "target": [10.0, 10.0]}).violations != []


# ---- CT-2403: a constant prediction ---------------------------------------------------------------------------------

def test_constant_prediction_is_advisory():
    r = run(pair(kind="series"), {"pred": [15.0, 15.0, 15.0], "target": [10, 20]})
    assert r.violations == []
    assert [a["class"] for a in r.advisories] == ["degenerate_constant_prediction"]
    assert r.advisories[0]["blocking"] is False
    assert ug.blocking(r.advisories) == []
    # a constant over a target that does not vary is no advisory (a scalar truth never varies)
    assert run(pair(kind="scalar"), {"pred": [1.0, 1.0], "target": 1.0}).advisories == []
    # one prediction is not constant over anything
    assert run(pair(kind="series"), {"pred": [15.0], "target": [10, 20]}).advisories == []
    # a constant that lies outside is the blocking class only
    assert classes(run(pair(kind="series"), {"pred": [99.0, 99.0], "target": [10, 20]})) == ["prediction_outside_observable"]


# ---- non-finite -----------------------------------------------------------------------------------------------------

def test_a_non_finite_prediction_blocks():
    for bad in (float("nan"), float("inf"), float("-inf")):
        r = run(pair(kind="series"), {"pred": [15.0, bad], "target": [10, 20]})
        assert [v["class"] for v in r.violations] == ["non_finite_prediction"], bad
        assert r.violations[0]["blocking"] is True
    # on a bound too
    b = pair(kind="bound", domain=[0, 1], reason="r", target=None)
    assert [v["class"] for v in run(b, {"pred": [float("nan")]}).violations] == ["non_finite_prediction"]


def test_booleans_and_text_are_not_numbers():
    with pytest.raises(ug.UnitGateError, match="not a number"):
        run(pair(), {"pred": [True], "target": [10, 20]})
    with pytest.raises(ug.UnitGateError, match="not a number"):
        run(pair(), {"pred": [1.0], "target": [True, 20]})
    with pytest.raises(ug.UnitGateError, match="not a number"):
        run(pair(), {"pred": ["0.2"], "target": [10, 20]})


def test_a_null_prediction_is_missing_recorded_and_never_checked():
    # the main session's ruling (2026-11-15): a null is a missing value, counted as an advisory, never range-checked, never
    # blocking; NaN and infinity, which the bake meets in memory before any null is written, stay non-finite and blocking
    r = run(pair(), {"pred": [15.0, None], "target": [10, 20]})
    assert r.violations == []
    assert [(a["class"], a["blocking"]) for a in r.advisories] == [("missing_prediction", False)]
    assert "1 of 2 predictions are null" in r.advisories[0]["detail"]
    only = run(pair(), {"pred": [None, None], "target": [10, 20]})
    assert only.violations == [] and [a["class"] for a in only.advisories] == ["missing_prediction"]
    outside = run(pair(), {"pred": [500.0, None], "target": [10, 20]})
    assert [v["class"] for v in outside.violations] == ["prediction_outside_observable"]
    assert [a["class"] for a in outside.advisories] == ["missing_prediction"]
    nan = run(pair(), {"pred": [float("nan"), None], "target": [10, 20]})
    assert [v["class"] for v in nan.violations] == ["non_finite_prediction"]


def test_adversarial_a_target_of_nulls_only_is_an_error_and_a_null_target_value_is_left_out():
    with pytest.raises(ug.UnitGateError, match="nulls only"):
        run(pair(), {"pred": [15.0], "target": [None, None]})
    r = run(pair(), {"pred": [15.0], "target": [10, None, 20]})
    assert r.violations == [] and r.advisories == []


# ---- path expressions -----------------------------------------------------------------------------------------------

def test_array_walk_and_method_binding():
    doc = {"outputs": {"rungs": {"m_a": {"reliability": [{"pd": 0.2}, {"pd": 0.3}]},
                                 "m_b": {"reliability": [{"pd": 22.0}, {"pd": 25.0}]}},
                       "obs": [{"rate": 0.1}, {"rate": 0.2}]}}
    p = pair(kind="binary", prediction="outputs.rungs.<m>.reliability[].pd", target="outputs.obs[].rate", unit="probability")
    r = run(p, doc)
    assert [(v["method"], v["class"]) for v in r.violations] == [("m_b", "prediction_outside_observable")]
    assert r.pairs_checked == 1


def test_method_binding_names_the_method_in_every_violation():
    doc = {"o": {f"m{i}": {"v": [900.0 + i]} for i in range(5)}, "t": [1.0, 2.0]}
    r = run(pair(prediction="o.<m>.v", target="t"), doc)
    assert [v["method"] for v in r.violations] == [f"m{i}" for i in range(5)]
    assert all(v["method"] is not None for v in r.violations)


def test_a_glob_segment_walks_the_matching_keys_and_names_them():
    doc = {"o": {"pd_a": {"mean": 5.0}, "pd_b": {"mean": 900.0}, "other": {"mean": 900.0}}, "t": 5.0}
    r = run(pair(kind="scalar", prediction="o.pd_*.mean", target="t"), doc)
    assert [(v["method"]) for v in r.violations] == ["pd_b"]  # `other` is not matched; `pd_a` is inside


def test_a_leaf_list_is_an_array_and_nested_arrays_flatten():
    doc = {"o": {"m": {"v": [0.1, 0.2]}}, "g": [{"v": [1.0, 2.0]}, {"v": [3.0]}]}
    assert run(pair(prediction="o.<m>.v", target="g[].v", kind="series"), doc).violations == []


def test_group_by_checks_each_element_as_its_own_pair():
    # C04 style: each rung carries its own truth; a pooled series would hide rung 1 inside rung 0's range
    doc = {"outputs": {"rungs": [
        {"truth": 1.0, "estimators": {"ml": {"mean": 150.0}, "mom": {"mean": 1.1}}},
        {"truth": 100.0, "estimators": {"ml": {"mean": 150.0}, "mom": {"mean": 130.0}}},
    ]}}
    p = pair(kind="scalar", group_by="outputs.rungs[]", prediction="outputs.rungs[].estimators.<m>.mean",
             target="outputs.rungs[].truth")
    r = run(p, doc)
    assert [(v["element"], v["method"]) for v in r.violations] == [(0, "ml")]  # 150 is inside rung 1's range only
    assert r.violations[0]["target_range"] == [0.0, 2.0] and r.violations[0]["prediction_range"] == [150.0, 150.0]
    assert r.pairs_checked == 1
    # the same pair without group_by sees one pooled target series of two scalars: a spec error for a scalar
    with pytest.raises(ug.UnitGateError, match="exactly one"):
        run(pair(kind="scalar", prediction="outputs.rungs[].estimators.<m>.mean", target="outputs.rungs[].truth"), doc)


def test_group_by_must_be_a_prefix_of_both_paths_and_end_in_an_array():
    doc = {"a": [{"p": 1.0, "t": 1.0}]}
    with pytest.raises(ug.UnitGateError, match="group_by"):
        run(pair(kind="scalar", group_by="a", prediction="a[].p", target="a[].t"), doc)
    with pytest.raises(ug.UnitGateError, match="group_by"):
        run(pair(kind="scalar", group_by="b[]", prediction="a[].p", target="a[].t"), doc)


# ---- spec errors ----------------------------------------------------------------------------------------------------

def test_a_path_that_resolves_to_nothing_is_a_spec_error_naming_pair_and_path():
    doc = {"pred": [1.0], "target": [1.0, 2.0]}
    with pytest.raises(ug.UnitGateError) as e:
        run(pair(id="the-pair", prediction="nope.x[]"), doc)
    assert "the-pair" in str(e.value) and "nope.x[]" in str(e.value)
    with pytest.raises(ug.UnitGateError) as e:
        run(pair(id="the-pair", target="gone"), doc)
    assert "the-pair" in str(e.value) and "gone" in str(e.value)
    with pytest.raises(ug.UnitGateError, match="<m>"):
        run(pair(prediction="pred.<m>.v"), doc)  # a map walk over a list finds nothing
    # an empty array resolves to nothing too
    with pytest.raises(ug.UnitGateError):
        run(pair(), {"pred": [], "target": [1.0, 2.0]})


def test_group_by_names_the_element_whose_path_resolves_to_nothing():
    doc = {"a": [{"p": 1.0, "t": 1.0}, {"t": 1.0}]}
    with pytest.raises(ug.UnitGateError, match=r"element 1"):
        run(pair(kind="scalar", group_by="a[]", prediction="a[].p", target="a[].t"), doc)


def test_pair_specification_errors():
    doc = {"pred": [1.0], "target": [1.0, 2.0]}
    with pytest.raises(ug.UnitGateError, match="kind"):
        run(pair(kind="ratio"), doc)
    with pytest.raises(ug.UnitGateError, match="reason"):
        run(pair(kind="bound", domain=[0, 1], target=None), doc)
    with pytest.raises(ug.UnitGateError, match="reason"):
        run(pair(kind="bound", domain=[0, 1], reason="  ", target=None), doc)
    with pytest.raises(ug.UnitGateError, match="domain"):
        run(pair(kind="bound", reason="r", target=None), doc)
    with pytest.raises(ug.UnitGateError, match="domain"):
        run(pair(kind="bound", reason="r", domain=[1, 0], target=None), doc)
    for missing in ("id", "file", "prediction", "kind", "unit"):
        bad = pair()
        del bad[missing]
        with pytest.raises(ug.UnitGateError, match=missing):
            run(bad, doc)
    with pytest.raises(ug.UnitGateError, match="target"):
        run(pair(target=None), doc)  # series and scalar need their target
    with pytest.raises(ug.UnitGateError, match="zero_scale"):
        run(pair(zero_scale=-1.0), doc)


def test_validate_spec_names_the_case_and_pair():
    good = {"C1": {"pairs": [pair()]}, "C2": {"not_applicable": "nothing is predicted"}}
    ug.validate_spec(good)
    bad = {"C1": {"pairs": [pair(kind="bound", domain=[0, 1], target=None)]}}
    with pytest.raises(ug.UnitGateError, match=r"C1.*p.*reason"):
        ug.validate_spec(bad)
    with pytest.raises(ug.UnitGateError, match="C3"):
        ug.validate_spec({"C3": {"unknown_key": 1}})
    with pytest.raises(ug.UnitGateError, match="C4"):
        ug.validate_spec({"C4": {"pairs": [pair(), pair()]}})  # duplicate pair id


# ---- the document, the case entry and the file glob -----------------------------------------------------------------

def test_a_case_without_pairs_checks_nothing_and_records_its_entry_kind():
    doc = {"pred": [999.0], "target": [1.0, 2.0]}
    spec = {"CB": {"bake_only": {"hook": "cases/c13/measure.py", "reason": "r"}},
            "CW": {"withheld": [pair()]},
            "CN": {"not_applicable": "nothing is predicted and scored against a target"},
            "CP": {"pairs": [pair(file="other.json")]}}
    for case, kind in (("CB", "bake_only"), ("CW", "withheld"), ("CN", "not_applicable"), ("CX", "none")):
        r = ug.check_document(case, "a.json", doc, spec)
        assert (r.violations, r.advisories, r.pairs_checked, r.entry) == ([], [], 0, kind), case
    # a file that matches no pair's glob checks nothing
    r = ug.check_document("CP", "a.json", doc, spec)
    assert (r.violations, r.pairs_checked, r.entry) == ([], 0, "pairs")


def test_the_file_glob_is_matched_against_the_relative_path():
    doc = {"pred": [999.0], "target": [1.0, 2.0]}
    spec = {"CX": {"pairs": [pair(file="xi-*.json")]}}
    assert ug.check_document("CX", "xi-0-96.json", doc, spec).violations != []
    assert ug.check_document("CX", "other.json", doc, spec).pairs_checked == 0
    assert ug.check_document("CX", "sub/xi-0-96.json", doc, spec).pairs_checked == 0


def test_check_pair_returns_the_violations_and_advisories_of_one_pair():
    out = ug.check_pair("CX", "a.json", {"pred": [15.0, 15.0], "target": [10, 20]}, pair())
    assert [v["class"] for v in out] == ["degenerate_constant_prediction"]


def test_the_input_document_is_not_modified():
    doc = {"o": {"m": {"v": [900.0]}}, "t": [1.0, 2.0]}
    before = copy.deepcopy(doc)
    run(pair(prediction="o.<m>.v", target="t"), doc)
    assert doc == before


# ---- determinism ----------------------------------------------------------------------------------------------------

def _shuffled(node, rng):
    if isinstance(node, dict):
        items = [(k, _shuffled(v, rng)) for k, v in node.items()]
        rng.shuffle(items)
        return dict(items)
    if isinstance(node, list):
        return [_shuffled(v, rng) for v in node]
    return node


def test_violations_are_ordered_by_pair_method_and_element_whatever_the_dict_order():
    doc = {"o": {f"m{i}": {"v": [900.0 + i]} for i in range(6)}, "q": {f"n{i}": {"v": [-900.0]} for i in range(3)},
           "t": [1.0, 2.0]}
    spec = {"CX": {"pairs": [pair(id="zeta", prediction="o.<m>.v", target="t"), pair(id="alpha", prediction="q.<m>.v", target="t")]}}
    base = ug.check_document("CX", "a.json", doc, spec)
    order = [(v["pair"], v["method"]) for v in base.violations]
    assert order == sorted(order) and order[0][0] == "alpha" and len(order) == 9
    for seed in range(8):
        shuffled = _shuffled(doc, random.Random(seed))
        again = ug.check_document("CX", "a.json", shuffled, spec)
        assert json.dumps(again.violations, sort_keys=False) == json.dumps(base.violations, sort_keys=False)


def test_group_by_elements_are_ordered_by_index():
    doc = {"a": [{"p": 900.0, "t": 1.0} for _ in range(4)]}
    r = run(pair(kind="scalar", group_by="a[]", prediction="a[].p", target="a[].t"), doc)
    assert [v["element"] for v in r.violations] == [0, 1, 2, 3]


# ---- blocking -------------------------------------------------------------------------------------------------------

def test_blocking_selects_the_blocking_subset():
    vs = [{"blocking": True, "class": "a"}, {"blocking": False, "class": "b"}, {"class": "c"}]
    assert [v["class"] for v in ug.blocking(vs)] == ["a", "c"]


# ---- the standard-library rule --------------------------------------------------------------------------------------

def test_the_module_imports_nothing_outside_the_standard_library_subset():
    allowed = {"math", "json", "fnmatch", "dataclasses", "typing", "re", "__future__"}
    tree = ast.parse(MODULE.read_text(encoding="utf-8"))
    seen: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            seen.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "a relative import reaches into the package"
            seen.add((node.module or "").split(".")[0])
    assert seen and seen <= allowed, sorted(seen - allowed)


def test_the_module_loads_by_path_without_the_package():
    import importlib.util

    spec = importlib.util.spec_from_file_location("unit_gate_by_path", MODULE)
    mod = importlib.util.module_from_spec(spec)
    import sys
    sys.modules["unit_gate_by_path"] = mod  # dataclasses resolve their module through sys.modules
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.modules.pop("unit_gate_by_path", None)
    r = mod.check_document("CX", "a.json", {"pred": [999.0], "target": [1.0, 2.0]},
                           {"CX": {"pairs": [pair()]}})
    assert [v["class"] for v in r.violations] == ["prediction_outside_observable"]


# ---- M15 T2 (CT-2405): the specification of every built case -----------------------------------------------------------

import fnmatch  # noqa: E402

from pipeline import registry  # noqa: E402

ROOT = MODULE.parents[3]
SPEC_PATH = ROOT / "data-pipeline" / "config" / "unit_pairs.json"
DERIVED = ROOT / "data" / "derived"


def _no_duplicate_keys(pairs):
    keys = [k for k, _ in pairs]
    dup = sorted({k for k in keys if keys.count(k) > 1})
    assert not dup, f"duplicate key(s) {dup} in {SPEC_PATH.name}"
    return dict(pairs)


def load_spec():
    return json.loads(SPEC_PATH.read_text(encoding="utf-8"), object_pairs_hook=_no_duplicate_keys)


def committed(case):
    return sorted(p.name for p in (DERIVED / case).glob("*.json"))


def pairs_of(spec, keys=("pairs", "withheld")):
    for case, entry in spec.items():
        for key in keys:
            for p in entry.get(key, []):
                yield case, key, p


def matched_files(case, p):
    return [f for f in committed(case) if fnmatch.fnmatchcase(f, p["file"])]


def read(case, rel):
    return json.loads((DERIVED / case / rel).read_text(encoding="utf-8"))


def test_every_built_case_is_covered():
    spec = load_spec()
    built = [c.id for c in registry.built_cases()] + ["regulatory"]  # the regulatory calculators document is judged as the case id "regulatory" (E0-y F2)
    assert sorted(spec) == sorted(built), (
        f"missing from unit_pairs.json: {sorted(set(built) - set(spec))}; not a built case: {sorted(set(spec) - set(built))}")
    for case, entry in spec.items():
        assert set(entry) <= set(ug.ENTRY_KINDS), case
        assert entry.keys() & {"pairs", "bake_only", "not_applicable"}, f"{case} has no pairs, bake_only or not_applicable"


def test_the_specification_is_valid():
    ug.validate_spec(load_spec())


def test_a_bound_pair_without_a_reason_is_invalid():
    bound = {"id": "b", "file": "*.json", "prediction": "x", "target": None, "kind": "bound", "unit": "probability", "domain": [0, 1]}
    with pytest.raises(ug.UnitGateError, match="reason"):
        ug.validate_spec({"CX": {"pairs": [bound]}})
    ug.validate_spec({"CX": {"pairs": [{**bound, "reason": "an upper bound is conservative by design"}]}})


def test_an_unknown_kind_and_an_unknown_field_are_invalid():
    base = {"id": "p", "file": "*.json", "prediction": "x", "target": "y", "kind": "series", "unit": "USD"}
    with pytest.raises(ug.UnitGateError, match="kind"):
        ug.validate_spec({"CX": {"pairs": [{**base, "kind": "ratio"}]}})
    with pytest.raises(ug.UnitGateError, match="unknown field"):
        ug.validate_spec({"CX": {"pairs": [{**base, "tolerance": 0.1}]}})


def test_every_bound_of_the_specification_has_its_reason_and_domain():
    bounds = [(c, p) for c, _, p in pairs_of(load_spec()) if p["kind"] == "bound"]
    assert bounds
    for case, p in bounds:
        assert p["reason"].strip().endswith("."), (case, p["id"])
        assert p["target"] is None and len(p["domain"]) == 2, (case, p["id"])


def test_a_case_missing_from_the_specification_is_detected():
    spec = load_spec()
    built = {c.id for c in registry.built_cases()}
    spec.pop("C01")
    assert built - set(spec) == {"C01"}


def test_every_file_glob_matches_a_committed_file():
    for case, key, p in pairs_of(load_spec()):
        assert matched_files(case, p), f"{case} {p['id']}: the glob {p['file']!r} matches no committed file"


def test_every_pair_resolves_on_every_committed_file_it_matches():
    for case, key, p in pairs_of(load_spec(), ("pairs",)):
        for rel in matched_files(case, p):
            try:
                ug.check_pair(case, rel, read(case, rel), p)
            except ug.UnitGateError as exc:
                pytest.fail(f"{case} {p['id']} on {rel}: {exc}")


def test_a_withheld_pair_resolves_its_prediction_on_the_committed_file_and_its_target_is_withheld():
    for case, key, p in pairs_of(load_spec(), ("withheld",)):
        for rel in matched_files(case, p):
            doc = read(case, rel)
            assert ug._collect(doc, p["prediction"], p["id"], "prediction", "", (None, None, ())), (rel, p["id"])
            with pytest.raises(ug.UnitGateError, match="nulls only"):
                ug.check_pair(case, rel, doc, p)  # the committed artifact never carries the withheld series


def test_a_path_that_resolves_to_nothing_on_its_committed_file_fails():
    spec = load_spec()
    case, p = "C03", next(p for c, _, p in pairs_of(spec) if p["id"] == "c03-vintage-5y")
    rel = matched_files(case, p)[0]
    doc = read(case, rel)
    del doc["outputs"]["vintage_summary"]["rows"][0]["predicted_5y_pd"]
    del doc["outputs"]["vintage_summary"]["rows"][1:]
    with pytest.raises(ug.UnitGateError, match="resolves to nothing"):
        ug.check_document(case, rel, doc, spec)


def test_the_committed_artifacts_pass_the_gate_and_every_pair_is_checked():
    spec = load_spec()
    checked = {p["id"]: 0 for _, _, p in pairs_of(spec, ("pairs",))}
    for case, entry in spec.items():
        for rel in committed(case):
            result = ug.check_document(case, rel, read(case, rel), spec)
            assert result.violations == [], (case, rel, result.violations)
            for p in entry.get("pairs", []):
                if fnmatch.fnmatchcase(rel, p["file"]):
                    checked[p["id"]] += 1
    assert all(n > 0 for n in checked.values()), [i for i, n in checked.items() if n == 0]
    assert ug.check_document("C21", "pair-2018-19.json", {}, spec).entry == "not_applicable"
    assert ug.check_document("C13", "none.json", {}, spec).entry == "bake_only"


# a defect planted in a committed document: every prediction of the pair is multiplied (a fraction written in percent)

def _scale_leaf(value, factor):
    if isinstance(value, list):
        return [_scale_leaf(v, factor) for v in value]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return value * factor
    return value


def _apply(node, depth, fn):
    if depth == 0:
        return fn(node)
    return [_apply(e, depth - 1, fn) for e in node] if isinstance(node, list) else node


def _scale(node, segments, i, factor):
    if i == len(segments):
        return _scale_leaf(node, factor)
    if not isinstance(node, dict):
        return node
    seg = segments[i]
    if seg.kind == "key":
        keys = [seg.name] if seg.name in node else []
    else:
        keys = [k for k in sorted(node, key=str) if seg.kind == "map" or fnmatch.fnmatchcase(str(k), seg.name)]
    for k in keys:
        node[k] = _apply(node[k], seg.depth, lambda x: _scale(x, segments, i + 1, factor))
    return node


def plant(doc, p, factor):
    out = copy.deepcopy(doc)
    _scale(out, ug._parse(p["prediction"], p["id"], "prediction"), 0, factor)
    return out


def _planted_ids():
    # an absent specification yields no parameters here; test_every_built_case_is_covered reports the absence
    return [(c, p["id"]) for c, _, p in pairs_of(load_spec(), ("pairs",))] if SPEC_PATH.exists() else []


# A percent-for-fraction defect (x100) is seen when the nonzero predictions all lie outside the widened range (an exact zero carries
# no evidence about scale, M15 T2b) or when one prediction lies outside the declared domain of a bounded observable (a probability,
# a share, a cumulative PD: [0, 1]). Only a bound whose values stay below 1/100 (c05 scaled central tendency, PDs near 0.005) stays
# inside [0, 1] at x100: no rule about units can see it, and the test pins the factor that does. The ladder is x100, x1000, x1e6;
# a sign flip is the defect of a non-negative bound.
NEEDS_MORE_THAN_PERCENT = {"c05-bound-scaled-central": 1000.0,
                           # a dynamic initial margin profile decays towards 0 at the end of the trade: at x100 and x1000 the tail values
                           # stay inside the widened range and "a prediction partly inside passes", so only x1e6 moves every nonzero value out
                           "c12-dim": 1e6,
                           # the conditional growth quantiles cross zero: at x100 the ones within about 0.2 points of zero stay inside the
                           # widened realised range ([-8.05, 4.25] plus one span each side), so x1000 is the first factor that moves all out
                           "c18-growth-at-risk": 1000.0}
ALL_NULL = {"c04-moodys-generators"}  # moodys.json ships null estimator vectors: nothing to plant, the pair stays for the day it ships values


def first_detecting_factor(case, p, spec):
    ladder = (-1.0,) if p["kind"] == "bound" and p["domain"][1] is None else (100.0, 1000.0, 1e6)
    for factor in ladder:
        for rel in matched_files(case, p):
            result = ug.check_document(case, rel, plant(read(case, rel), p, factor), spec)
            if any(v["pair"] == p["id"] and v["class"] in (ug.CLASS_OUTSIDE, ug.CLASS_DOMAIN) for v in result.violations):
                return factor
    return None


@pytest.mark.parametrize("case,pair_id", _planted_ids())
def test_a_percent_for_fraction_defect_planted_in_a_committed_document_fails_the_pair(case, pair_id):
    spec = load_spec()
    p = next(q for c, _, q in pairs_of(spec, ("pairs",)) if c == case and q["id"] == pair_id)
    if pair_id in ALL_NULL:
        assert all(plant(read(case, rel), p, 100.0) == read(case, rel) for rel in matched_files(case, p))
        return
    expected = -1.0 if p["kind"] == "bound" and p["domain"][1] is None else NEEDS_MORE_THAN_PERCENT.get(pair_id, 100.0)
    assert first_detecting_factor(case, p, spec) == expected, f"{case} {pair_id}"


def test_a_withheld_pair_fails_a_planted_defect_on_the_in_memory_document():
    spec = load_spec()
    for case, key, p in pairs_of(spec, ("withheld",)):
        for rel in matched_files(case, p):
            doc = read(case, rel)
            levels = doc["outputs"]["models"][0]["by_level"]
            doc["outputs"]["grid"]["realised_loss"]["loss"] = list(levels[0]["var"])  # the bake holds the series in memory (a stand-in in the unit of the forecasts)
            assert [v for v in ug.check_pair(case, rel, doc, p) if v["blocking"]] == [], (rel, p["id"])
            planted = [v for f in (100.0, 1000.0) for v in ug.check_pair(case, rel, plant(doc, p, f), p) if v["blocking"]]
            assert planted and {v["class"] for v in planted} == {ug.CLASS_OUTSIDE}, (rel, p["id"])


# ---- M15 T2b (CT-2402, CT-2410): an exact zero carries no evidence about scale; a bounded observable checks every prediction ----

def _pd_pair(**kw):
    return pair(kind="binary", target=None, unit="probability", **kw)


def test_a_percent_pd_vector_with_one_exact_zero_is_refused():
    # 0 is the same number in every unit, so the nonzero predictions judge: 22 and 25 lie outside [-1, 2]
    v = run(_pd_pair(), {"pred": [0.0, 22.0, 25.0]}).violations
    assert [x["class"] for x in v] == ["prediction_outside_observable"]
    assert run(pair(kind="series"), {"pred": [0.0, 5000.0], "target": [10, 20]}).violations != []  # thousands with a zero
    assert run(pair(kind="scalar"), {"pred": [0.0, 5000.0], "target": 1.0}).violations != []


def test_a_zero_with_an_honest_nonzero_prediction_passes():
    assert run(_pd_pair(), {"pred": [0.0, 0.3]}).violations == []
    assert run(_pd_pair(), {"pred": [0.0, 0.3, 22.0]}).violations == []  # partly inside still passes


def test_an_all_zero_prediction_stays_advisory_and_never_blocks():
    r = run(pair(kind="series"), {"pred": [0.0, 0.0, 0.0], "target": [10, 20]})
    assert r.violations == [] and [a["class"] for a in r.advisories] == ["degenerate_constant_prediction"]
    assert run(_pd_pair(), {"pred": [0.0]}).violations == []
    # zeros mixed with nulls: nothing nonzero to judge, the null is the advisory
    mixed = run(pair(kind="series"), {"pred": [0.0, None], "target": [10, 20]})
    assert mixed.violations == [] and [a["class"] for a in mixed.advisories] == ["missing_prediction"]


def test_the_nonzero_rule_judges_nonzero_values_among_nulls():
    assert run(_pd_pair(), {"pred": [0.0, None, 22.0]}).violations != []


def test_a_bounded_observable_checks_every_prediction_against_its_domain():
    p = _pd_pair(domain=[0, 1], domain_reason="A probability lies in [0, 1] by definition.")
    assert run(p, {"pred": [0.0, 0.5, 1.0]}).violations == []  # the edges are inside
    # a PD in percent whose smallest value is 0.01: the 0.01 stays inside [-1, 2] but 22 is outside the domain
    v = run(p, {"pred": [0.01, 22.0]}).violations
    assert [x["class"] for x in v] == ["prediction_outside_domain"] and v[0]["blocking"] is True
    assert v[0]["target_range"] == [0, 1] and v[0]["prediction_range"] == [0.01, 22.0]
    assert run(p, {"pred": [0.2, 1.0000001]}).violations != []
    assert run(p, {"pred": [-0.0001, 0.2]}).violations != []


def test_a_domain_with_an_open_end_and_the_element_by_element_check():
    p = pair(kind="series", domain=[0, None], domain_reason="An exposure is non-negative by definition.")
    assert run(p, {"pred": [0.0, 25.0], "target": [10, 20]}).violations == []
    assert run(p, {"pred": [15.0, -3.0], "target": [10, 20]}).violations[0]["class"] == "prediction_outside_domain"
    g = pair(kind="binary", target=None, group_by="rungs[]", prediction="rungs[].pd", domain=[0, 1],
             domain_reason="A probability lies in [0, 1] by definition.")
    doc = {"rungs": [{"pd": [0.1, 0.2]}, {"pd": [0.3, 40.0]}]}
    v = run(g, doc).violations
    assert [(x["class"], x["element"]) for x in v] == [("prediction_outside_domain", 1)]


def test_a_nan_is_not_finite_before_it_is_outside_a_domain():
    p = _pd_pair(domain=[0, 1], domain_reason="A probability lies in [0, 1] by definition.")
    assert [v["class"] for v in run(p, {"pred": [float("nan"), 0.2]}).violations] == ["non_finite_prediction"]


def test_domain_and_domain_reason_validity():
    base = {"id": "p", "file": "*.json", "prediction": "x", "target": "y", "kind": "series", "unit": "USD"}
    ok = {**base, "domain": [0, None], "domain_reason": "An exposure is non-negative by definition."}
    ug.validate_spec({"CX": {"pairs": [ok]}})
    with pytest.raises(ug.UnitGateError, match="domain_reason"):
        ug.validate_spec({"CX": {"pairs": [{**base, "domain": [0, 1]}]}})  # a domain without its reason
    with pytest.raises(ug.UnitGateError, match="domain_reason"):
        ug.validate_spec({"CX": {"pairs": [{**base, "domain_reason": "A reason alone."}]}})  # a reason without a domain
    with pytest.raises(ug.UnitGateError, match="domain_reason"):
        ug.validate_spec({"CX": {"pairs": [{**ok, "domain_reason": "  "}]}})
    with pytest.raises(ug.UnitGateError, match="domain"):
        ug.validate_spec({"CX": {"pairs": [{**ok, "domain": [1, 0]}]}})
    with pytest.raises(ug.UnitGateError, match="domain"):
        ug.validate_spec({"CX": {"pairs": [{**ok, "domain": [0]}]}})


def test_an_unknown_violation_class_is_not_in_the_gate():
    assert ug.CLASS_DOMAIN == "prediction_outside_domain"
    assert ug.CLASS_DOMAIN not in (ug.CLASS_OUTSIDE, ug.CLASS_NON_FINITE, ug.CLASS_CONSTANT, ug.CLASS_MISSING)


def test_every_domain_of_the_specification_has_its_reason_and_is_a_bounded_unit():
    declared = [(c, p) for c, _, p in pairs_of(load_spec()) if p["kind"] != "bound" and "domain" in p]
    assert declared
    for case, p in declared:
        assert p["domain_reason"].strip().endswith("."), (case, p["id"])
        assert p["unit"].split()[0] in ("probability", "cumulative", "share", "USD", "EUR", "defaults"), (case, p["id"], p["unit"])


def test_adversarial_ct2410_a_percent_defect_passes_when_the_domain_is_removed_and_fails_when_it_is_declared():
    # the plant of CT-2410 on a committed document: C03's calibration rows hold PDs below 0.01 beside larger ones, so written in
    # percent one prediction stays inside the widened range [-1, 2] and only the domain sees the error
    spec = load_spec()
    case, p = "C03", next(q for c, _, q in pairs_of(spec) if q["id"] == "c03-calibration-rows")
    stripped = {k: v for k, v in p.items() if k not in ("domain", "domain_reason")}
    for rel in matched_files(case, p):
        planted = plant(read(case, rel), p, 100.0)
        with_domain = ug.check_pair(case, rel, planted, p)
        without = ug.check_pair(case, rel, planted, stripped)
        assert [v["class"] for v in with_domain if v["blocking"]] == [ug.CLASS_DOMAIN], rel
        assert [v for v in without if v["blocking"]] == [], rel  # the defect ships when the domain check is removed
        assert [v for v in ug.check_pair(case, rel, read(case, rel), p) if v["blocking"]] == [], rel  # the clean copy passes


# ---- M15 T4 (CT-2404, CT-2409): the shipped check applies the bake's rule to the committed artifacts --------------------------

import shutil  # noqa: E402
import subprocess  # noqa: E402
import sys  # noqa: E402
import time  # noqa: E402

CHECK = ROOT / "scripts" / "check_units.py"
# runs the script as __main__ under -I and reports whether the pipeline package was imported by it
_WRAP = ("import runpy, sys\n"
         "sys.argv = sys.argv[1:]\n"
         "try:\n"
         "    runpy.run_path(sys.argv[0], run_name='__main__')\n"
         "except SystemExit as e:\n"
         "    code = e.code or 0\n"
         "else:\n"
         "    code = 0\n"
         "print('PIPELINE_IMPORTED=' + str(any(m == 'pipeline' or m.startswith('pipeline.') for m in sys.modules)))\n"
         "sys.exit(code)\n")


def run_check(repo_root, tmp_path, *extra):
    """The script under ``python -I`` from a temp folder: no PYTHONPATH, no cwd, no script directory on the path."""
    cwd = tmp_path / "cwd"
    cwd.mkdir(exist_ok=True)
    return subprocess.run([sys.executable, "-I", "-c", _WRAP, str(CHECK), str(repo_root), *extra], cwd=cwd,
                          capture_output=True, text=True, encoding="utf-8", timeout=120)


def planted_tree(tmp_path, case, rel, mutate):
    """A copy of what the script reads (the specification, the rule, ``data/derived/``) with one document changed."""
    root = tmp_path / "tree"
    (root / "data-pipeline" / "config").mkdir(parents=True)
    (root / "data-pipeline" / "pipeline" / "stages").mkdir(parents=True)
    shutil.copy(SPEC_PATH, root / "data-pipeline" / "config" / "unit_pairs.json")
    shutil.copy(MODULE, root / "data-pipeline" / "pipeline" / "stages" / "unit_gate.py")
    shutil.copytree(DERIVED, root / "data" / "derived")
    path = root / "data" / "derived" / case / rel
    doc = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(mutate(doc)), encoding="utf-8")
    return root


def test_shipped_check_loads_the_bake_rule_without_the_package(tmp_path):
    # CT-2404: no pipeline importable, the same function judges, and a planted copy fails with the class the bake raises
    spec = load_spec()
    case, p = "C03", next(q for c, _, q in pairs_of(spec) if q["id"] == "c03-calibration-rows")
    rel = matched_files(case, p)[0]
    root = planted_tree(tmp_path, case, rel, lambda doc: plant(doc, p, 100.0))
    bake = ug.check_document(case, rel, json.loads((root / "data" / "derived" / case / rel).read_text(encoding="utf-8")), spec)
    assert [v["class"] for v in bake.violations] == [ug.CLASS_DOMAIN]
    done = run_check(root, tmp_path)
    assert done.returncode == 1, done.stdout + done.stderr
    assert "PIPELINE_IMPORTED=False" in done.stdout
    assert ug.CLASS_DOMAIN in done.stdout and case in done.stdout and rel in done.stdout and p["id"] in done.stdout
    assert bake.violations[0]["detail"] in done.stdout  # the very message the bake raises


def test_the_shipped_check_reads_every_case_and_a_capital_in_the_wrong_unit_fails(tmp_path):
    # CT-2404, the plant of validation.md: one C17 capital quantile multiplied by 1,000 fails when every case is read
    spec = load_spec()
    p = next(q for c, _, q in pairs_of(spec, ("pairs",)) if c == "C17")
    rel = matched_files("C17", p)[0]
    root = planted_tree(tmp_path, "C17", rel, lambda doc: plant(doc, p, 1000.0))
    done = run_check(root, tmp_path)
    assert done.returncode == 1 and "C17" in done.stdout and rel in done.stdout, done.stdout
    for case in spec:  # every case of the specification is reported, none skipped silently
        assert f"{case} " in done.stdout, case


def test_committed_tree_passes_the_shipped_check(tmp_path):
    # CT-2409
    start = time.perf_counter()
    done = run_check(ROOT, tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert time.perf_counter() - start < 10  # the script alone reads the tree in under two seconds (measured in the report)
    assert "PIPELINE_IMPORTED=False" in done.stdout
    assert "BLOCKING" not in done.stdout
    assert "bake_only" in done.stdout and "not_applicable" in done.stdout


def test_a_glob_that_matches_no_committed_file_fails(tmp_path):
    root = planted_tree(tmp_path, "C01", next(iter(committed("C01"))), lambda d: d)
    spec_path = root / "data-pipeline" / "config" / "unit_pairs.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    spec["C01"]["pairs"][0]["file"] = "no-such-file-*.json"
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    done = run_check(root, tmp_path)
    assert done.returncode == 1 and "matches no committed file" in done.stdout, done.stdout


def test_a_case_folder_without_an_entry_fails(tmp_path):
    root = planted_tree(tmp_path, "C01", next(iter(committed("C01"))), lambda d: d)
    (root / "data" / "derived" / "C99").mkdir()
    (root / "data" / "derived" / "C99" / "a.json").write_text("{}", encoding="utf-8")
    done = run_check(root, tmp_path)
    assert done.returncode == 1 and "C99" in done.stdout and "no entry" in done.stdout, done.stdout


def test_a_withheld_verdict_recording_a_blocking_violation_fails(tmp_path):
    # the committed manifests carry the verdict of their bake: the clean tree reports it; a manifest without the block (one baked before the
    # gate) and a withheld case whose manifest records no withheld verdict are blocking findings (the block is required since
    # case-manifest 3.0.0); a recorded blocking violation fails
    root = planted_tree(tmp_path, "C01", next(iter(committed("C01"))), lambda d: d)
    clean = run_check(root, tmp_path)
    assert clean.returncode == 0 and "verdict recorded in the manifest" in clean.stdout and "no verdict recorded" not in clean.stdout, clean.stdout
    path = root / "data" / "derived" / "manifests" / "C11.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    block = manifest["contract"]["units"]
    del manifest["contract"]["units"]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    bare = run_check(root, tmp_path)
    assert bare.returncode == 1 and "BLOCKING C11 manifest contract.units: the block is absent" in bare.stdout, bare.stdout
    verdict = {"pairs_checked": 8, "blocking": 0, "advisories": []}
    manifest["contract"]["units"] = {**block, "withheld": verdict}
    path.write_text(json.dumps(manifest), encoding="utf-8")
    ok = run_check(root, tmp_path)
    assert ok.returncode == 0 and "verdict recorded" in ok.stdout and "no verdict recorded" not in ok.stdout, ok.stdout
    manifest["contract"]["units"] = {key: value for key, value in block.items() if key != "withheld"}
    path.write_text(json.dumps(manifest), encoding="utf-8")
    missing = run_check(root, tmp_path)
    assert missing.returncode == 1 and "contract.units.withheld: no verdict is recorded" in missing.stdout, missing.stdout
    verdict["violations"] = [{"class": ug.CLASS_OUTSIDE, "pair": "c11-withheld-var", "method": "historical"}]
    manifest["contract"]["units"] = {**block, "withheld": verdict}
    path.write_text(json.dumps(manifest), encoding="utf-8")
    bad = run_check(root, tmp_path)
    assert bad.returncode == 1 and "BLOCKING" in bad.stdout and "c11-withheld-var" in bad.stdout and "contract.units.withheld" in bad.stdout, bad.stdout


# ---- M15 T3 (CT-2401, CT-2406): the gate inside the bake ------------------------------------------------------------------------
# `write_artifact` judges the document as the case built it (before `compact`, which writes NaN as null) and before any byte is
# written; the bake-only hooks and the withheld windows judge their in-memory arrays with the same function; the case manifest
# records the verdict beside `expect`.

import numpy as np  # noqa: E402

from pipeline.cases.c11 import documents as c11_documents  # noqa: E402
from pipeline.core.schemas import SchemaViolation, validate_document  # noqa: E402
from pipeline.stages import export as ex  # noqa: E402

C01_PAIR = "c01-reliability-bins"
C01_EXACT = frozenset({"sample", "parity"})
NO_PAIRS = {"pairs_checked": 0, "blocking": 0, "advisories": []}


def _c01_pair():
    return next(q for c, _, q in pairs_of(load_spec(), ("pairs",)) if q["id"] == C01_PAIR)


def _write(root, rel, doc):
    return ex.write_artifact(root, rel, doc, exact=C01_EXACT, engines={"riskvalidation"}, run_ms=1.0)


def _nothing_written(root):
    return not any(root.rglob("*"))


def test_write_artifact_refuses_a_prediction_outside_its_observable(tmp_path):
    # CT-2401, the plant of validation.md: a C01 artifact whose reliability PDs are written in percent (22.1 for 0.221)
    doc = read("C01", "holdout.json")
    planted = plant(doc, _c01_pair(), 100.0)
    seen = ug.check_document("C01", "holdout.json", planted, load_spec()).violations
    assert seen and all(v["class"] in (ug.CLASS_OUTSIDE, ug.CLASS_DOMAIN) for v in seen)
    with pytest.raises(ug.UnitGateError) as raised:
        _write(tmp_path, "C01/holdout.json", planted)
    message = str(raised.value)
    v = seen[0]
    for part in ("C01", "holdout.json", C01_PAIR, f"method {v['method']}", v["class"],
                 f"{v['prediction_range'][0]:.6g}", f"{v['prediction_range'][1]:.6g}",
                 f"{v['target_range'][0]:.6g}", f"{v['target_range'][1]:.6g}"):
        assert part in message, (part, message)
    assert _nothing_written(tmp_path), "a refused document leaves no byte on disk"
    # the honest document is written, and its verdict is in the entry the bake keeps
    entry = _write(tmp_path, "C01/holdout.json", doc)
    assert (tmp_path / "C01" / "holdout.json").is_file()
    assert entry["units"]["blocking"] == 0 and entry["units"]["pairs_checked"] >= 3


def test_the_gate_runs_before_the_schema_so_a_unit_defect_the_schema_cannot_see_is_refused_too(tmp_path):
    # a C11 VaR a thousand times too large: the document schema declares no bound on it, so only the gate can refuse it
    doc = read("C11", "fx-2008.json")
    pair_ = next(q for c, _, q in pairs_of(load_spec(), ("pairs",)) if q["id"] == "c11-var")
    planted = plant(doc, pair_, 1000.0)
    validate_document("data/derived/C11/fx-2008.json", planted)
    with pytest.raises(ug.UnitGateError, match="c11-var"):
        ex.write_artifact(tmp_path, "C11/fx-2008.json", planted, engines={"riskvalidation"}, run_ms=1.0)
    assert _nothing_written(tmp_path)


def test_write_artifact_refuses_a_non_finite_prediction(tmp_path):
    # CT-2401 and the order: `compact` turns NaN into null, so a gate placed after it would read a deliberate missing value
    doc = read("C01", "holdout.json")
    rung = sorted(doc["outputs"]["rungs"])[0]
    doc["outputs"]["rungs"][rung]["reliability"][0]["pd"] = float("nan")
    assert ex.compact(doc)["outputs"]["rungs"][rung]["reliability"][0]["pd"] is None  # what a gate after compact would see
    with pytest.raises(ug.UnitGateError) as raised:
        _write(tmp_path, "C01/holdout.json", doc)
    message = str(raised.value)
    assert ug.CLASS_NON_FINITE in message and "C01" in message and "holdout.json" in message and C01_PAIR in message
    assert f"method {rung}" in message
    assert _nothing_written(tmp_path)
    # a NaN that reaches the document as a numpy scalar is seen as well
    doc["outputs"]["rungs"][rung]["reliability"][0]["pd"] = np.float32("nan")
    with pytest.raises(ug.UnitGateError, match=ug.CLASS_NON_FINITE):
        _write(tmp_path, "C01/holdout.json", doc)
    assert _nothing_written(tmp_path)


def test_write_artifact_records_a_null_as_an_advisory_and_a_file_without_a_pair_as_zero_pairs(tmp_path):
    doc = read("C11", "fx-2008.json")
    level = doc["outputs"]["models"][0]["by_level"][0]
    level["es"][0] = None  # a document that states a missing value (an ES undefined on a day, es_undefined_days)
    units = ex.write_artifact(tmp_path, "C11/fx-2008.json", doc, engines={"riskvalidation"}, run_ms=1.0)["units"]
    assert units["blocking"] == 0 and units["pairs_checked"] == 4  # c11-var, c11-es and the two conformal pairs
    assert {"class": ug.CLASS_MISSING, "pair": "c11-es", "method": None, "file": "fx-2008.json"} in units["advisories"]
    # no pair of C01 matches a models document
    assert _write(tmp_path, "C01/models-german.json", read("C01", "models-german.json"))["units"] == NO_PAIRS


def test_a_case_without_pairs_and_a_path_outside_a_case_are_written_as_before():
    spec = ex.unit_spec()
    assert ex.judge_file("C21", "pair-2018-19.json", {"anything": 1}, spec) == NO_PAIRS
    assert ex.judge_file("regulatory", "x.json", {"anything": 1}, spec) == NO_PAIRS
    assert ex.judge_file("C99", "x.json", {"anything": 1}, spec) == NO_PAIRS


def test_a_malformed_document_is_named_by_its_schema_and_a_wrong_answer_by_the_gate(tmp_path):
    bad = {"schema": "contraste.case/v1", "case_id": "C01", "variant_id": "holdout"}  # the pair's path finds nothing: malformed, not a wrong unit
    with pytest.raises(SchemaViolation, match="C01/holdout.json"):
        _write(tmp_path, "C01/holdout.json", bad)
    assert _nothing_written(tmp_path)
    with pytest.raises(ex.UnitGateRefusal):  # a well formed document with a wrong unit is a refusal of the gate, a UnitGateError
        _write(tmp_path, "C01/holdout.json", plant(read("C01", "holdout.json"), _c01_pair(), 100.0))
    assert issubclass(ex.UnitGateRefusal, ug.UnitGateError)


def test_the_specification_is_loaded_once_per_process_and_is_the_one_the_gate_checks():
    assert ex.unit_spec() is ex.unit_spec()
    assert ex.unit_spec() == load_spec()


# the bake-only hooks: the same function, a planted percent-for-fraction array

def test_the_c13_hook_raises_on_a_planted_percent_for_fraction_var():
    from pipeline.cases.c13 import generator, measure

    rng = np.random.default_rng(7)
    hpl = rng.normal(0.0, 0.01, 250)
    honest = {0.01: np.full(250, 0.025), 0.025: np.full(250, 0.02)}
    rep = generator.Replication("planted", 0, 1, hpl, hpl + rng.normal(0.0, 0.001, 250), honest)
    verdict = measure.check_units(rep)
    assert verdict["blocking"] == 0 and verdict["pairs_checked"] == 1  # one pair, a prediction per tail level (the map walk)
    percent = {a: v * 100.0 for a, v in honest.items()}
    with pytest.raises(ug.UnitGateError) as raised:
        measure.check_units(generator.Replication("planted", 1, 1, rep.hpl, rep.rtpl, percent))
    assert "C13" in str(raised.value) and "planted" in str(raised.value) and ug.CLASS_OUTSIDE in str(raised.value)
    nan = {0.01: np.full(250, np.nan), 0.025: honest[0.025]}
    with pytest.raises(ug.UnitGateError, match=ug.CLASS_NON_FINITE):
        measure.check_units(generator.Replication("planted", 2, 1, rep.hpl, rep.rtpl, nan))


def test_the_c20_hook_raises_on_a_planted_percent_for_fraction_pd():
    from pipeline.cases.c20 import fits

    rng = np.random.default_rng(11)
    y = (rng.random(400) < 0.2).astype(int)
    honest = {"P1-scorecard": np.clip(rng.normal(0.2, 0.05, 400), 0.01, 0.99), "P4-lightgbm": np.clip(rng.normal(0.2, 0.1, 400), 0.01, 0.99)}
    verdict = fits.check_units("taiwan", honest, y)
    assert verdict["blocking"] == 0 and verdict["pairs_checked"] == 1
    with pytest.raises(ug.UnitGateError) as raised:
        fits.check_units("taiwan", {**honest, "P4-lightgbm": honest["P4-lightgbm"] * 100.0}, y)
    assert "C20" in str(raised.value) and "P4-lightgbm" in str(raised.value) and ug.CLASS_DOMAIN in str(raised.value)
    with pytest.raises(ug.UnitGateError, match=ug.CLASS_NON_FINITE):
        fits.check_units("taiwan", {"P1-scorecard": np.where(np.arange(400) == 3, np.nan, honest["P1-scorecard"])}, y)


def test_the_hooks_name_the_hook_the_specification_declares():
    spec = load_spec()
    assert spec["C13"]["bake_only"]["hook"] == "cases/c13/measure.py"
    assert spec["C20"]["bake_only"]["hook"] == "cases/c20/fits.py"


# CT-2406: a withheld window's verdict and nothing of its series

def _withheld_doc(rel="calm-2004-06.json"):
    doc = read("C11", rel)
    loss = list(doc["outputs"]["models"][0]["by_level"][0]["var"])  # the bake holds the realised series in memory; a stand-in in the same unit
    assert doc["outputs"]["grid"]["realised_loss"]["loss"] is None
    return doc, loss


def test_withheld_target_records_the_verdict_only():
    doc, loss = _withheld_doc()
    before = json.dumps(doc, sort_keys=True)
    verdict = c11_documents.check_withheld(doc, loss)
    assert json.dumps(doc, sort_keys=True) == before, "the document keeps its withheld series as null"
    assert set(verdict) == {"pairs_checked", "blocking", "advisories"}
    assert verdict["pairs_checked"] == 4 and verdict["blocking"] == 0  # the two by_level pairs and the two conformal pairs
    assert all(set(a) == {"class", "pair", "method", "file"} for a in verdict["advisories"])
    text = json.dumps(verdict)
    for word in ("range", "min", "max", "loss", "target"):
        assert word not in text, word
    for value in loss[:5]:
        assert repr(value) not in text
    # the manifest block carries it under contract.units.withheld, again without any value of the series
    block = ex.units_block("C11", [])
    assert block["withheld"]["pairs_checked"] >= 4 and block["withheld"]["blocking"] == 0
    assert all(word not in json.dumps(block["withheld"]) for word in ("range", "min", "max"))
    # the planted defect: a percent-for-fraction realised loss is refused, naming the window and the pair
    with pytest.raises(ug.UnitGateError) as raised:
        c11_documents.check_withheld(doc, [x * 100.0 for x in loss])
    assert "calm-2004-06.json" in str(raised.value) and "c11-withheld" in str(raised.value)


def test_a_window_that_publishes_its_loss_is_judged_by_its_file_pairs_and_a_withheld_one_by_the_withheld_pairs():
    doc = read("C11", "fx-2008.json")
    assert doc["outputs"]["grid"]["realised_loss"]["loss"]  # published
    spec = ex.unit_spec()
    assert ex.judge_file("C11", "fx-2008.json", doc, spec)["pairs_checked"] == 4  # c11-var, c11-es and the two conformal pairs
    assert ex.judge_file("C11", "calm-2004-06.json", doc, spec) == NO_PAIRS  # the withheld pairs are not file pairs


# the manifest's required contract.units (case-manifest 3.0.0): two-sided

def _manifest():
    return json.loads((DERIVED / "manifests" / "C04.json").read_text(encoding="utf-8"))


def _block():
    return {"files_checked": 3, "files_written": 5, "pairs_checked": 4, "blocking": 0, "advisories": [], "withheld": {"pairs_checked": 8, "blocking": 0, "advisories": []}}


def test_a_manifest_without_the_units_block_fails_its_schema():
    # the block is required since case-manifest 3.0.0 (ADR-0080, a major step): every committed manifest carries it, so a manifest baked
    # before the gate, or one that lost its block, no longer validates; the same manifest with the block does
    m = _manifest()
    assert "units" in m["contract"]
    validate_document("data/derived/manifests/C04.json", m)
    del m["contract"]["units"]
    with pytest.raises(SchemaViolation, match="units"):
        validate_document("data/derived/manifests/C04.json", m)


def test_the_index_beside_the_manifests_is_not_a_case_manifest_and_needs_no_block():
    # data/derived/manifests/index.json is validated by case-index, never by case-manifest (its schema's x-location excludes it)
    index = json.loads((DERIVED / "manifests" / "index.json").read_text(encoding="utf-8"))
    assert "contract" not in index
    validate_document("data/derived/manifests/index.json", index)
    with pytest.raises(SchemaViolation):  # and the manifest schema would refuse it: it is a different contract
        validate_document("data/derived/manifests/C04.json", index)


def test_a_manifest_with_a_well_formed_units_block_passes_its_schema():
    m = _manifest()
    m["contract"]["units"] = _block()
    m["contract"]["units"]["advisories"] = [{"class": ug.CLASS_MISSING, "pair": "p", "method": None, "file": "a.json"}]
    validate_document("data/derived/manifests/C04.json", m)


@pytest.mark.parametrize("mutate", [
    lambda u: u.update(blocking=1),                       # a written artifact has no blocking violation
    lambda u: u.update(blocking="0"),
    lambda u: u.pop("pairs_checked"),
    lambda u: u.pop("files_written"),                     # E0-x F8: the block states every artifact written beside those judged
    lambda u: u.update(files_written=-1),
    lambda u: u.update(files_written="5"),
    lambda u: u.update(pairs_checked=-1),
    lambda u: u.update(extra=1),                          # a closed object
    lambda u: u["advisories"].append({"class": "made_up_class", "pair": "p", "method": None, "file": "a.json"}),
    lambda u: u["advisories"].append({"class": ug.CLASS_MISSING, "pair": "p", "method": None}),
    lambda u: u["advisories"].append({"class": ug.CLASS_MISSING, "pair": "p", "method": None, "file": "a.json", "range": [0, 1]}),
    lambda u: u["withheld"].update(range=[0.0, 1.0]),    # a withheld verdict never carries a range
    lambda u: u["withheld"].update(minimum=0.0),
    lambda u: u.update(withheld=[]),
])
def test_a_manifest_with_a_malformed_units_block_fails_its_schema(mutate):
    m = _manifest()
    m["contract"]["units"] = _block()
    validate_document("data/derived/manifests/C04.json", m)  # the block before the mutation is well formed: the failure below is the mutation's
    mutate(m["contract"]["units"])
    with pytest.raises(SchemaViolation):
        validate_document("data/derived/manifests/C04.json", m)


def test_build_case_manifest_states_the_verdict_of_the_files_it_lists(tmp_path):
    from pipeline.core.manifest import build_case_manifest

    entry = _write(tmp_path, "C01/holdout.json", read("C01", "holdout.json"))
    base = _manifest()
    art = {**base["artifacts"][0], "path": "C01/holdout.json", "bytes": entry["bytes"], "lane": entry["lane"], "gate": entry["gate"],
           "role": "variant", "variant_id": "holdout", "models_ref": "C01/models-german.json"}
    models = {**base["artifacts"][0], "path": "C01/models-german.json", "role": "models", "variant_id": "models-german"}
    models.pop("models_ref", None)
    manifest = build_case_manifest(case_id="C01", title=base["title"], category=base["category"], question=base["question"], sources=[],
                                   seed=1, variants=[models, art], default_variant="holdout", contract={}, expect={"x": (0, 1)},
                                   riskvalidation_version="1.1.0", depends_on=[])
    units = manifest["contract"]["units"]
    assert units["files_checked"] >= 1 and units["pairs_checked"] >= 3 and units["blocking"] == 0
    assert units["files_written"] >= units["files_checked"] and set(units) >= {"files_checked", "files_written"}
    assert "units" not in manifest["artifacts"][1], "the verdict is the manifest's block, not a field of an artifact entry"


# ---- E0-x F4: a non-finite value in a target is a refusal of its own class ----------------------------------------------------
# An absent target is a None the case writes on purpose, never a NaN: `compact` writes a NaN as null, so a gate that let a NaN target
# pass (or raised a plain error for it while the same target written as null passes) would read a failed computation as a stated gap.

@pytest.mark.parametrize("kind, doc", [
    ("series", {"pred": [15.0], "target": [10.0, float("nan"), 20.0]}),
    ("series", {"pred": [15.0], "target": [10.0, float("inf"), 20.0]}),
    ("scalar", {"pred": [1.5], "target": float("nan")}),
    ("binary", {"pred": [0.2], "target": [0.1, float("nan")]}),
])
def test_a_non_finite_target_value_is_a_blocking_violation_of_its_own_class(kind, doc):
    result = run(pair(kind=kind), doc)
    assert [v["class"] for v in result.violations] == [ug.CLASS_NON_FINITE_TARGET] == ["non_finite_target"]
    v = result.violations[0]
    assert v["blocking"] is True and v["pair"] == "p" and "target" in v["detail"] and "not finite" in v["detail"]
    assert v["target_range"] is None and v["prediction_range"] is not None
    # the same target with the value left out (a None the case writes on purpose) is judged as before
    absent = {**doc, "target": ([None if isinstance(t, float) and t != t or t == float("inf") else t for t in doc["target"]]
                                if isinstance(doc["target"], list) else None)}
    if kind != "scalar":
        assert run(pair(kind=kind), absent).violations == []


def test_a_non_finite_target_does_not_hide_the_other_methods_of_the_pair():
    p = pair(prediction="pred.<m>", target="target.<m>")
    doc = {"pred": {"a": [15.0], "b": [999.0]}, "target": {"a": [10.0, float("nan")], "b": [10.0, 20.0]}}
    got = sorted((v["method"], v["class"]) for v in run(p, doc).violations)
    assert got == [("a", "non_finite_target"), ("b", "prediction_outside_observable")]


def test_the_gate_names_the_path_of_a_non_finite_target(tmp_path):
    # the review's plant P7: C10 residential with a NaN where its annual loss rate is null; the same document with None is written
    doc = read("C10", "residential.json")
    doc["outputs"]["annual_rates"][0]["loss_rate"] = None
    assert _write(tmp_path, "C10/residential.json", doc)["units"]["pairs_checked"] >= 1
    (tmp_path / "C10" / "residential.json").unlink()
    doc["outputs"]["annual_rates"][0]["loss_rate"] = float("nan")
    with pytest.raises(ex.UnitGateRefusal) as raised:
        _write(tmp_path, "C10/residential.json", doc)
    message = str(raised.value)
    assert "non_finite_target" in message and "c10-backtest-quantiles" in message and "outputs.annual_rates[].loss_rate" in message
    assert "C10" in message and "residential.json" in message
    assert not (tmp_path / "C10" / "residential.json").exists()


# ---- E0-x F5: the domain and the bound are judged on the value as `compact` writes it ---------------------------------------------
# A rate of k/n cannot pass 1, but a probability computed as 1 - e (or a sum of clipped terms) can land one unit in the last place above
# it and `compact` writes it as 1.0: refusing it would refuse an artifact whose written value is inside its observable. A value that
# stays outside after the rounding, a value under a key the case leaves exact, and a non-finite value are judged as they are.

def _c22(rate):
    doc = read("C22", "broken-monotonicity.json")
    doc["outputs"]["simulations"][0]["rates"]["p<0.05"]["rate"] = rate
    return doc


@pytest.mark.parametrize("rate", [1.0000000000000002, np.float64(1.0000000000000002), 1.0 + 4e-10, 1.0])
def test_a_bound_value_that_compact_writes_inside_its_domain_passes_and_the_document_holds_the_rounded_value(tmp_path, rate):
    assert float(rate) > 1.0 or float(rate) == 1.0
    entry = _write(tmp_path, "C22/broken-monotonicity.json", _c22(rate))
    assert entry["units"]["blocking"] == 0
    written = json.loads((tmp_path / "C22" / "broken-monotonicity.json").read_text(encoding="utf-8"))
    assert written["outputs"]["simulations"][0]["rates"]["p<0.05"]["rate"] == 1.0


@pytest.mark.parametrize("rate", [1.00000001, 1.0000001, 1.001, 22.0, -1e-9, -0.5])
def test_a_bound_value_that_stays_outside_after_the_rounding_is_refused(tmp_path, rate):
    with pytest.raises(ex.UnitGateRefusal, match="prediction_outside_observable"):
        _write(tmp_path, "C22/broken-monotonicity.json", _c22(rate))
    assert _nothing_written(tmp_path)


def test_a_value_under_an_exact_key_is_judged_as_it_is_written_not_rounded(tmp_path):
    # `exact` keys are left untouched by compact: 1.0000000000000002 under one is written as it is, so it is outside the domain
    with pytest.raises(ex.UnitGateRefusal, match="prediction_outside_observable"):
        ex.write_artifact(tmp_path, "C22/broken-monotonicity.json", _c22(1.0000000000000002), exact=frozenset({"rates"}),
                          engines={"riskvalidation"}, run_ms=1.0)
    assert _nothing_written(tmp_path)


def test_a_prediction_one_ulp_above_a_domain_passes_and_a_clear_excess_is_refused():
    # the declared `domain` of a series, binary or scalar pair takes the same rounding (judged here through the hook door, which has no schema)
    p = pair(kind="series", domain=[0, 1], domain_reason="a probability")
    doc = {"pred": [0.2, 1.0000000000000002], "target": [0.1, 0.9]}
    assert ex.judge_pairs("CX", "label", doc, [p])["blocking"] == 0
    assert ex.judge_pairs("CX", "label", {**doc, "pred": [0.2, np.float64(1.0000000000000002)]}, [p])["blocking"] == 0
    with pytest.raises(ex.UnitGateRefusal, match="prediction_outside_domain"):
        ex.judge_pairs("CX", "label", {**doc, "pred": [0.2, 1.001]}, [p])
    with pytest.raises(ex.UnitGateRefusal, match="prediction_outside_domain"):
        ex.judge_pairs("CX", "label", {**doc, "pred": [0.2, 1.00000001]}, [p])


def test_the_non_finite_check_stays_on_the_raw_value(tmp_path):
    for bad in (float("nan"), float("inf"), np.float32("nan")):
        with pytest.raises(ex.UnitGateRefusal, match="non_finite_prediction"):
            _write(tmp_path, "C22/broken-monotonicity.json", _c22(bad))
    assert _nothing_written(tmp_path)


# ---- E0-x F6: the refusal of a withheld pair states the class and the prediction's range, never a number derived from the target ----

def test_a_withheld_refusal_message_leaks_no_number_of_the_withheld_series():
    doc, loss = _withheld_doc()
    planted = [x * 100.0 for x in loss]
    with pytest.raises(ex.UnitGateRefusal) as raised:
        c11_documents.check_withheld(doc, planted)
    message = str(raised.value)
    assert "calm-2004-06.json" in message and "c11-withheld" in message and ug.CLASS_OUTSIDE in message and "prediction range" in message
    lo, hi = min(planted), max(planted)
    span = hi - lo
    for secret in (lo, hi, lo - span, hi + span):  # the series' extremes and the widened range a reader could invert
        for digits in (4, 6):
            assert f"{secret:.{digits}g}" not in message, (secret, message)
    assert "target range" not in message and "widened" not in message
    # the blocking violations of an ordinary file keep both ranges: only the withheld message drops the target's
    bad = plant(read("C01", "holdout.json"), _c01_pair(), 100.0)
    with pytest.raises(ex.UnitGateRefusal, match="target range"):
        ex.judge_file("C01", "holdout.json", bad, ex.unit_spec())


# ---- E0-x F11: a document both wrong for one pair and malformed for another reports both ---------------------------------------------

def _wrong_and_malformed():
    doc = plant(read("C01", "holdout.json"), _c01_pair(), 100.0)  # reliability PDs in percent: wrong for c01-reliability-bins
    for rung in doc["outputs"]["rungs"].values():
        del rung["grades"]  # the path of c01-grade-bins resolves to nothing: malformed for that pair
    return doc


def test_the_gate_collects_the_refusals_of_the_pairs_it_can_read_before_it_raises_on_one_it_cannot():
    spec = load_spec()
    with pytest.raises(ug.UnitGateError) as raised:
        ug.check_document("C01", "holdout.json", _wrong_and_malformed(), spec)
    error = raised.value
    assert [v["class"] for v in error.violations if v["blocking"]] and all(v["pair"] == C01_PAIR for v in error.violations)
    assert [m for m in error.errors if "c01-grade-bins" in m] and "resolves to nothing" in str(error)
    assert C01_PAIR in str(error) and "c01-grade-bins" in str(error)
    # a document the gate cannot read and that no readable pair refuses is the same plain error as before, with nothing to collect
    clean = copy.deepcopy(read("C01", "holdout.json"))
    for rung in clean["outputs"]["rungs"].values():
        del rung["grades"]
    with pytest.raises(ug.UnitGateError) as plain:
        ug.check_document("C01", "holdout.json", clean, spec)
    assert not [v for v in plain.value.violations if v["blocking"]] and "c01-grade-bins" in str(plain.value)


def test_write_artifact_names_both_the_refusal_and_the_malformed_pair_and_writes_nothing(tmp_path):
    with pytest.raises(ex.UnitGateRefusal) as raised:
        _write(tmp_path, "C01/holdout.json", _wrong_and_malformed())
    message = str(raised.value)
    assert C01_PAIR in message and ug.CLASS_OUTSIDE in message or ug.CLASS_DOMAIN in message
    assert "c01-grade-bins" in message and "resolves to nothing" in message
    assert _nothing_written(tmp_path)
    # the document malformed alone is still named by its schema, as before
    clean = read("C01", "holdout.json")
    for rung in clean["outputs"]["rungs"].values():
        del rung["grades"]
    with pytest.raises(SchemaViolation, match="grades"):
        _write(tmp_path, "C01/holdout.json", clean)
    assert _nothing_written(tmp_path)


# ---- E0-y F1: a method no pair reads is reported, and every C17 capital method is bound -------------------------------------------------

C17_METHODS = {"lda_lognormal", "lda_lognormal_truncated", "lda_splice", "sla", "scenario", "sla_cvm", "sla_cvm_lognormal",
               "sla_mean_adjusted", "sla_mean_corrected", "sla_obre"}


def _bound_methods(case, rel, doc, spec):
    """The method ids some pair of the file reads a prediction for."""
    bound = set()
    for p in spec[case]["pairs"]:
        if fnmatch.fnmatchcase(rel, p["file"]) and "<m>" in p["prediction"]:
            bound |= set(ug._collect(doc, p["prediction"], p["id"], "prediction", "", (None, None, ())))
    return bound


def test_the_committed_c17_documents_bind_all_ten_capital_methods():
    spec = load_spec()
    files = [f for f in committed("C17") if fnmatch.fnmatchcase(f, "xi-*.json")]
    assert len(files) == 4
    for rel in files:
        doc = read("C17", rel)
        bound = _bound_methods("C17", rel, doc, spec)
        # xi-1-1 has an infinite-mean severity: the mean-corrected approximation states in every cell that it does not exist
        stated = {m for cell in doc["outputs"]["cells"] for m, v in cell["capital"].items() if "summary" in v and v["summary"] is None
                  and ug._states_its_absence(v)}
        assert bound == C17_METHODS, rel  # E0-y decision 3: a null summary is a stated absence, bound as a missing prediction
        values = ug._collect(doc, "outputs.cells[].capital.<m>.summary.capital_eur.*", "t", "prediction", "", (None, None, ()))
        assert (set(values["sla_mean_corrected"]) == {None}) == (rel == "xi-1-1.json"), rel
        assert stated == ({"sla_mean_corrected"} if rel == "xi-1-1.json" else set()), rel


def _moved_deeper():
    """A one-pair spec of the C17 shape and a document whose method `b` keeps its capital one level deeper, under `summary`."""
    spec = {"CX": {"pairs": [{"id": "cap", "file": "*.json", "prediction": "cells[].capital.<m>.capital_eur.*",
                              "target": "truth", "kind": "scalar", "unit": "EUR"}]}}
    doc = {"truth": 100.0, "cells": [{"capital": {"a": {"capital_eur": {"p50": 90.0}},
                                                  "b": {"summary": {"capital_eur": {"p50": 95.0}}, "reason": None}}}]}
    return spec, doc


def test_a_method_no_pair_reads_is_an_advisory_naming_the_pair_the_file_and_the_method():
    spec, doc = _moved_deeper()
    result = ug.check_document("CX", "xi.json", doc, spec)
    assert result.violations == [] and result.pairs_checked == 1
    gaps = [a for a in result.advisories if a["class"] == ug.CLASS_NO_PREDICTION]
    assert [(a["pair"], a["file"], a["method"], a["blocking"]) for a in gaps] == [("cap", "xi.json", "b", False)]
    assert "b" in gaps[0]["detail"] and "cap" in gaps[0]["detail"]
    assert ug.blocking(result.advisories) == []
    # the second path binds it: the advisory is gone
    spec["CX"]["pairs"].append({"id": "cap-deep", "file": "*.json", "prediction": "cells[].capital.<m>.summary.capital_eur.*",
                                "target": "truth", "kind": "scalar", "unit": "EUR"})
    assert [a for a in ug.check_document("CX", "xi.json", doc, spec).advisories if a["class"] == ug.CLASS_NO_PREDICTION] == []


def test_a_method_read_in_one_element_and_stated_absent_in_another_is_not_a_gap():
    spec, doc = _moved_deeper()
    doc["cells"].append({"capital": {"a": {"capital_eur": {"p50": 91.0}}, "b": {"capital_eur": {"p50": 96.0}}}})
    assert [a for a in ug.check_document("CX", "xi.json", doc, spec).advisories if a["class"] == ug.CLASS_NO_PREDICTION] == []


def test_a_method_stated_absent_is_not_a_method_without_a_prediction():
    spec, doc = _moved_deeper()
    # a rung that did not run: a null, or a map holding the reason the document states; both say so themselves
    for stated in (None, {"summary": None, "reason": "the tail index is 1 or more: the mean does not exist"}):
        doc["cells"][0]["capital"]["b"] = stated
        assert [a for a in ug.check_document("CX", "xi.json", doc, spec).advisories if a["class"] == ug.CLASS_NO_PREDICTION] == [], stated
    # a map whose capital moved one level deeper, with no reason, has moved shape in silence: reported (a null container is a stated absence)
    for unstated in ({"summary": {"capital_eur": {"p50": 95.0}}}, {"other": {"capital_eur": {"p50": 95.0}}}):
        doc["cells"][0]["capital"]["b"] = unstated
        gaps = [a for a in ug.check_document("CX", "xi.json", doc, spec).advisories if a["class"] == ug.CLASS_NO_PREDICTION]
        assert [g["method"] for g in gaps] == ["b"], unstated


def test_the_gap_report_only_judges_the_pairs_of_the_file_and_leaves_a_pair_without_a_method_walk_alone():
    spec, doc = _moved_deeper()
    spec["CX"]["pairs"][0]["file"] = "other.json"
    assert ug.check_document("CX", "xi.json", doc, spec).advisories == []
    plain = {"CX": {"pairs": [{"id": "flat", "file": "*.json", "prediction": "pred", "target": "target", "kind": "series", "unit": "USD"}]}}
    assert ug.check_document("CX", "a.json", {"pred": [1.0], "target": [1.0, 2.0], "other": {"x": 1}}, plain).advisories == []


def test_the_committed_tree_holds_no_method_without_a_prediction():
    spec = load_spec()
    found = []
    for case, entry in spec.items():
        if "pairs" not in entry:
            continue
        for rel in committed(case):
            result = ug.check_document(case, rel, read(case, rel), spec)
            found += [(case, rel, a["pair"], a["method"]) for a in result.advisories if a["class"] == ug.CLASS_NO_PREDICTION]
    assert found == [], found


def test_the_committed_tree_test_fails_when_the_second_c17_path_is_removed():
    spec = copy.deepcopy(load_spec())
    spec["C17"]["pairs"] = [p for p in spec["C17"]["pairs"] if "summary" not in p["prediction"]]
    assert spec["C17"]["pairs"], "the first C17 pair stays"
    rel = next(f for f in committed("C17") if fnmatch.fnmatchcase(f, "xi-*.json"))
    gaps = {a["method"] for a in ug.check_document("C17", rel, read("C17", rel), spec).advisories if a["class"] == ug.CLASS_NO_PREDICTION}
    assert gaps == C17_METHODS - {"lda_lognormal", "lda_lognormal_truncated", "lda_splice", "sla"}


# ---- E0-y F2: the pairs no entry declared, each judged on the committed documents it matches, and the regulatory document ----------------------

#: the pairs E0-y adds and the number of committed documents each one judges (a pair that binds no document would be a pair in name only)
E0Y_FILE_PAIRS = {
    "c03-sequential-defaults": 5, "c11-conformal-var": 2, "c11-conformal-es": 2, "c05-golden-published": 1, "c06-term-structure-cumulative": 6, "c06-term-structure-marginal": 6, "c06-term-structure-hazard": 6,
    "c06-account-origination": 6, "c06-account-current": 6, "c08-downturn-lgd": 6,
    "c12-discounted-expected-exposure": 5, "c12-eepe": 5, "c12-cva": 5, "c12-dim": 1, "c17-capital-quantile-summary": 4,
    "c17-calibration-fit": 4, "c18-rosenberg-schuermann": 1, "regulatory-official-examples": 1,
}
E0Y_WITHHELD_PAIRS = {"c11-withheld-conformal-var": 4, "c11-withheld-conformal-es": 4}


def test_every_pair_of_e0y_binds_the_committed_documents_it_matches():
    spec = load_spec()
    for key, expected in (("pairs", E0Y_FILE_PAIRS), ("withheld", E0Y_WITHHELD_PAIRS)):
        for pair_id, n_files in expected.items():
            case, p = next((c, q) for c, _, q in pairs_of(spec, (key,)) if q["id"] == pair_id)
            files = matched_files(case, p)
            assert len(files) == n_files, (pair_id, files)
            for rel in files:
                if key == "pairs":
                    ug.check_pair(case, rel, read(case, rel), p)  # raises when its path resolves to nothing
                    assert ug.check_document(case, rel, read(case, rel), spec).pairs_checked >= 1, (pair_id, rel)
                else:
                    found = ug._collect(read(case, rel), p["prediction"], pair_id, "prediction", "", (None, None, ()))
                    assert found and all(len(v) > 0 for v in found.values()), (pair_id, rel)


def test_the_regulatory_document_has_its_entry_and_the_shipped_check_judges_it(tmp_path):
    spec = load_spec()
    assert [p["id"] for p in spec["regulatory"]["pairs"]] == ["regulatory-official-examples"]
    assert committed("regulatory") == ["calculators.json"]
    clean = run_check(ROOT, tmp_path)
    assert clean.returncode == 0 and "regulatory pairs: 1 files, 1 pair checks" in clean.stdout, clean.stdout
    # the document's recomputed outputs written in thousands: the shipped check fails with the regulatory case named
    p = spec["regulatory"]["pairs"][0]
    planted = plant(read("regulatory", "calculators.json"), p, 1000.0)
    root = planted_tree(tmp_path, "regulatory", "calculators.json", lambda doc: plant(doc, p, 1000.0))
    done = run_check(root, tmp_path)
    assert done.returncode == 1 and "BLOCKING regulatory calculators.json regulatory-official-examples" in done.stdout, done.stdout
    assert ug.check_document("regulatory", "calculators.json", planted, spec).violations
    # the folder is a case of the shipped check: without its entry the check fails naming it (its pattern used to skip it)
    nameless = planted_tree(tmp_path / "nameless", "regulatory", "calculators.json", lambda doc: doc)
    spec_path = nameless / "data-pipeline" / "config" / "unit_pairs.json"
    pairs = json.loads(spec_path.read_text(encoding="utf-8"))
    del pairs["regulatory"]
    spec_path.write_text(json.dumps(pairs), encoding="utf-8")
    bad = run_check(nameless, tmp_path)
    assert bad.returncode == 1 and "regulatory: a case folder of data/derived/ with no entry" in bad.stdout, bad.stdout


def test_write_artifact_judges_the_regulatory_document_before_it_writes_it(tmp_path):
    from pipeline.regulatory import bake as regulatory_bake

    p = load_spec()["regulatory"]["pairs"][0]
    planted = plant(read("regulatory", "calculators.json"), p, 100.0)
    with pytest.raises(ex.UnitGateRefusal, match="regulatory-official-examples"):
        ex.write_artifact(tmp_path, "regulatory/calculators.json", planted, exact=regulatory_bake.EXACT, engines=regulatory_bake.ENGINES,
                          run_ms=regulatory_bake.RUN_MS)
    assert _nothing_written(tmp_path)
    honest = ex.write_artifact(tmp_path, "regulatory/calculators.json", read("regulatory", "calculators.json"), exact=regulatory_bake.EXACT,
                               engines=regulatory_bake.ENGINES, run_ms=regulatory_bake.RUN_MS)
    assert honest["units"]["pairs_checked"] == 1 and honest["units"]["blocking"] == 0


def test_each_regulatory_example_names_its_outputs_without_a_published_value():
    # the gate cannot join two lists by name: the outputs with no printed counterpart are the ones the pair judges only through the range
    doc = read("regulatory", "calculators.json")
    unpublished = {e["id"]: sorted({o["name"] for o in e["outputs"]} - {q["name"] for q in e["published"]}) for e in doc["official_examples"]}
    assert unpublished == {"cre99-netting-set-1": ["addon_eur", "addon_usd", "pfe"], "cre99-netting-set-2": ["pfe"],
                           "cre99-netting-set-3": ["pfe"], "cre99-netting-set-4": ["pfe"], "cre99-netting-set-5": ["maturity_factor", "pfe"],
                           "drc-basel-faq-mar22-15": ["net_long", "net_short"],
                           "rbc20-13-output-floor": [], "rbc20-13-output-floor-capped": []}
    assert all({q["name"] for q in e["published"]} <= {o["name"] for o in e["outputs"]} for e in doc["official_examples"])


# ---- E0-y F3: C04's case code no longer turns a failed computation into the null the gate records as a deliberate gap ------------------------

def _c04_write(root, name, doc):
    from pipeline.cases import c04_transitions as c04

    return ex.write_artifact(root, f"C04/{name}.json", doc, exact=c04.EXACT, engines={"riskvalidation"}, run_ms=1.0)


def _nan_at(doc, *path):
    node = doc
    for key in path[:-1]:
        node = node[key]
    node[path[-1]] = float("nan")
    return doc


@pytest.mark.parametrize("name, path", [
    ("sp", ("outputs", "pd", "d2", 3, 2)),                          # the yearly rate of a grade, outputs.pd.*[][]
    ("fitch", ("outputs", "generators", "em", "pd_5y", 1)),         # a failed matrix exponential, outputs.generators.<m>.pd_*
    ("sp", ("outputs", "generators", "diagonal", "pd_1y", 0)),
])
def test_a_non_finite_pd_at_a_c04_prediction_path_reaches_the_gate_and_is_refused(tmp_path, name, path):
    doc = _nan_at(read("C04", f"{name}.json"), *path)
    with pytest.raises(ex.UnitGateRefusal, match=ug.CLASS_NON_FINITE):
        _c04_write(tmp_path, name, doc)
    assert _nothing_written(tmp_path)


def test_the_committed_nulls_of_moodys_are_still_written_as_none_and_recorded_as_advisories(tmp_path):
    doc = read("C04", "moodys.json")

    def vectors(d):
        return [d["outputs"]["generators"][m][k] for m in ("diagonal", "weighted", "jlt", "em") for k in ("pd_1y", "pd_5y")]             + [d["outputs"]["generators"]["cohort_power"]["pd_5y"]]

    assert sum(v is None for vec in vectors(doc) for v in vec) == 63  # 9 vectors of 7 grades: Moody's page has no default category
    entry = _c04_write(tmp_path, "moodys", doc)
    written = json.loads((tmp_path / "C04" / "moodys.json").read_text(encoding="utf-8"))
    assert vectors(written) == vectors(doc) and sum(v is None for vec in vectors(written) for v in vec) == 63
    assert entry["units"]["blocking"] == 0
    assert {a["class"] for a in entry["units"]["advisories"] if a["pair"] == "c04-moodys-generators"} == {ug.CLASS_MISSING}


def test_a_manifest_takes_the_advisory_class_of_a_method_no_pair_reads():
    # E0-y decision 1: case-manifest 2.3.0 lists method_without_prediction beside the two earlier advisory classes
    m = _manifest()
    m["contract"]["units"] = _block()
    m["contract"]["units"]["advisories"] = [{"class": ug.CLASS_NO_PREDICTION, "pair": "c17-capital-quantile", "method": "sla_cvm", "file": "xi-0-6.json"}]
    validate_document("data/derived/manifests/C04.json", m)


# ---- E0-y decision 2: the declared slack of a pair ---------------------------------------------------------------------------------------

def _slack_pair(**kw):
    return pair(**{"kind": "scalar", "slack": 3, "slack_reason": "the size of the miss is the case's own finding", **kw})


@pytest.mark.parametrize("bad, match", [
    ({"slack": 0.5}, "slack"), ({"slack": 0}, "slack"), ({"slack": "3"}, "slack"), ({"slack": True}, "slack"),
    ({"slack": float("nan")}, "slack"), ({"slack": float("inf")}, "slack"),
    ({"slack_reason": None}, "slack_reason"), ({"slack_reason": "  "}, "slack_reason"),
    ({"kind": "binary", "target": None}, "slack"), ({"kind": "bound", "target": None, "domain": [0, 1], "reason": "r."}, "slack"),
])
def test_the_loader_refuses_a_malformed_slack(bad, match):
    spec = {"CX": {"pairs": [_slack_pair(**bad)]}}
    with pytest.raises(ug.UnitGateError, match=match):
        ug.validate_spec(spec)


def test_a_slack_above_one_needs_its_reason_and_a_reason_needs_a_slack_above_one():
    ug.validate_spec({"CX": {"pairs": [_slack_pair()]}})
    ug.validate_spec({"CX": {"pairs": [pair(kind="scalar", slack=1)]}})  # the default, spelled out, needs no reason
    without = _slack_pair()
    del without["slack_reason"]
    with pytest.raises(ug.UnitGateError, match="slack_reason"):
        ug.validate_spec({"CX": {"pairs": [without]}})
    with pytest.raises(ug.UnitGateError, match="slack_reason"):
        ug.validate_spec({"CX": {"pairs": [pair(kind="scalar", slack_reason="a reason with no slack")]}})
    with pytest.raises(ug.UnitGateError, match="slack_reason"):
        ug.validate_spec({"CX": {"pairs": [pair(kind="scalar", slack=1, slack_reason="slack 1 is the default")]}})


def test_slack_widens_a_scalar_and_a_series_by_hand_computed_ranges():
    sc = _slack_pair(kind="scalar", zero_scale=0.5)
    assert run(sc, {"pred": [39.0], "target": 10.0}).violations == []  # [10 - 3*10, 10 + 3*10] = [-20, 40]
    v = run(sc, {"pred": [41.0], "target": 10.0}).violations[0]
    assert v["target_range"] == [-20.0, 40.0]
    assert run(sc, {"pred": [-1.4], "target": 0.0}).violations == []  # [-0.5 * 3, 0.5 * 3]
    assert run(sc, {"pred": [1.6], "target": 0.0}).violations[0]["target_range"] == [-1.5, 1.5]
    se = _slack_pair(kind="series", slack=2)
    assert run(se, {"pred": [39.0], "target": [10, 20]}).violations == []  # [10 - 2*10, 20 + 2*10] = [-10, 40]
    assert run(se, {"pred": [41.0], "target": [10, 20]}).violations[0]["target_range"] == [-10.0, 40.0]
    flat = _slack_pair(kind="series", slack=2, zero_scale=0.25)
    assert run(flat, {"pred": [10.4], "target": [10.0, 10.0]}).violations == []  # [10 - 0.5, 10 + 0.5]
    assert run(flat, {"pred": [10.6], "target": [10.0, 10.0]}).violations[0]["target_range"] == [9.5, 10.5]


def test_without_a_slack_every_pair_is_judged_exactly_as_before():
    for kind, doc, wide in (("series", {"pred": [31.0], "target": [10, 20]}, [0.0, 30.0]), ("scalar", {"pred": [21.0], "target": 10.0}, [0.0, 20.0])):
        plain = run(pair(kind=kind), doc).violations
        one = run(pair(kind=kind, slack=1), doc).violations
        assert plain == one and plain[0]["target_range"] == wide
    assert not any("slack" in p for _, _, p in pairs_of(load_spec()) if not p["id"].startswith(("c03-", "c18-")))


def test_the_check_units_counts_move_only_by_the_checks_of_the_c03_pair():
    spec = load_spec()
    without = copy.deepcopy(spec)
    without["C03"]["pairs"] = [p for p in without["C03"]["pairs"] if p["id"] != "c03-sequential-defaults"]

    def totals(sp):
        n = adv = 0
        for case, entry in sp.items():
            if "pairs" in entry:
                for rel in committed(case):
                    r = ug.check_document(case, rel, read(case, rel), sp)
                    n += r.pairs_checked
                    adv += len(r.advisories)
        return n, adv

    (n0, a0), (n1, a1) = totals(without), totals(spec)
    assert n1 - n0 == 5 and a1 == a0  # the five fy documents of C03, and no other pair or advisory moves


def test_the_c03_sequential_pair_binds_every_vintage_of_the_committed_documents_and_declares_its_slack():
    spec = load_spec()
    p = next(q for _, _, q in pairs_of(spec) if q["id"] == "c03-sequential-defaults")
    assert p["kind"] == "scalar" and p["slack"] == 9 and p["slack_reason"].strip() and p["group_by"] == "outputs.sequential.vintages[]"
    total = 0
    for rel in matched_files("C03", p):
        doc = read("C03", rel)
        n = len(doc["outputs"]["sequential"]["vintages"])
        total += n
        found = ug.check_pair("C03", rel, doc, p)
        assert [v for v in found if v["blocking"]] == [] and n > 0, rel
        # every vintage is its own pair: the planted unit errors move each one out of its range
        for factor in (100.0, 1000.0):
            planted = ug.check_pair("C03", rel, plant(doc, p, factor), p)
            assert sorted(v["element"] for v in planted if v["blocking"]) == list(range(n)), (rel, factor)
    assert total == 15  # 2 + 3 + 4 + 3 + 3 vintages
    # with the default slack five honest vintages are refused: the model predicts between a third and 2.3 times the defaults
    tight = {k: v for k, v in p.items() if k not in ("slack", "slack_reason")}
    refused = {rel: sorted(v["element"] for v in ug.check_pair("C03", rel, read("C03", rel), tight) if v["blocking"]) for rel in matched_files("C03", p)}
    assert {r: e for r, e in refused.items() if e} == {"fy2011-14.json": [1, 2], "fy2015-17.json": [0, 1], "fy2018-20.json": [2]}


# ---- E0-y decision 3: a null container is a stated absence ------------------------------------------------------------------------------

def _cpair(**kw):
    return pair(**{"kind": "series", "prediction": "rows[].series.v[]", "target": "t", **kw})


ABSENT = {"absent_ok": True, "absent_reason": "a partial bake builds no rows and writes the block null"}


def test_a_null_container_on_the_way_to_a_prediction_is_an_advisory_and_judges_nothing_where_the_pair_declares_the_absence():
    # E0-z G2: with every binding null the pair raises unless it declares `absent_ok` (see the tests of that rule below)
    r = run(_cpair(**ABSENT), {"rows": None, "t": [1.0, 2.0]})
    assert r.violations == [] and [a["class"] for a in r.advisories] == [ug.CLASS_MISSING] and r.pairs_checked == 1
    r = run(_cpair(**ABSENT), {"rows": [{"series": None}], "t": [1.0, 2.0]})
    assert r.violations == [] and [a["class"] for a in r.advisories] == [ug.CLASS_MISSING]
    # the other elements are still judged, and a wrong unit among them still blocks
    mixed = {"rows": [{"series": None}, {"series": {"v": [1.5]}}], "t": [1.0, 2.0]}
    assert run(_cpair(), mixed).violations == [] and [a["class"] for a in run(_cpair(), mixed).advisories] == [ug.CLASS_MISSING]
    mixed["rows"][1]["series"]["v"] = [150.0]
    assert [v["class"] for v in run(_cpair(), mixed).violations] == [ug.CLASS_OUTSIDE]


def test_a_missing_key_still_raises_because_the_shape_moved():
    for doc in ({"rows": [{}], "t": [1.0, 2.0]}, {"rows": [{"series": {}}], "t": [1.0, 2.0]}, {"t": [1.0, 2.0]}):
        with pytest.raises(ug.UnitGateError, match="resolves to nothing"):
            run(_cpair(), doc)


def test_a_null_container_under_a_method_walk_is_no_method_without_a_prediction():
    p = pair(kind="scalar", prediction="cells[].capital.<m>.summary.v", target="t")
    doc = {"t": 10.0, "cells": [{"capital": {"a": {"summary": {"v": 9.0}}, "b": {"summary": None}}}]}
    r = ug.check_document("CX", "a.json", doc, {"CX": {"pairs": [p]}})
    assert r.violations == [] and [(a["class"], a["method"]) for a in r.advisories] == [(ug.CLASS_MISSING, "b")]
    doc["cells"][0]["capital"]["b"] = None  # the method itself null: also stated
    r = ug.check_document("CX", "a.json", doc, {"CX": {"pairs": [p]}})
    assert not [a for a in r.advisories if a["class"] == ug.CLASS_NO_PREDICTION]


def test_a_null_group_container_is_an_advisory_not_a_crash():
    g = pair(kind="scalar", prediction="rows[].p", target="rows[].t", group_by="rows[]", **ABSENT)
    r = run(g, {"rows": None})
    assert r.violations == [] and [a["class"] for a in r.advisories] == [ug.CLASS_MISSING]


def test_a_null_container_on_the_target_side_is_the_same_error_as_a_null_target():
    # every kind leaves a null target value out and refuses a target of nulls only: a null container is such a value
    for target in (None, {"v": None}):
        doc = {"pred": [1.0], "t": target}
        p = pair(prediction="pred", target="t" if target is None else "t.v")
        with pytest.raises(ug.UnitGateError, match="nulls only"):
            run(p, doc)


def test_the_conformal_pairs_judge_the_published_windows_and_the_withheld_windows_in_memory():
    spec = load_spec()
    for rel in ("fx-2008.json", "rates-2022.json"):
        r = ug.check_document("C11", rel, read("C11", rel), spec)
        assert r.violations == [] and r.pairs_checked == 4, rel
    doc, loss = _withheld_doc("equity-2007-09.json")
    verdict = c11_documents.check_withheld(doc, loss)
    assert verdict["pairs_checked"] == 4 and verdict["blocking"] == 0
    # a partial window (no conformal block) skips the conformal pairs and records the gap as an advisory
    partial = {**doc, "outputs": {**doc["outputs"], "conformal": None}}
    skipped = c11_documents.check_withheld(partial, loss)
    assert skipped["blocking"] == 0 and {a["pair"] for a in skipped["advisories"]} >= {"c11-withheld-conformal-var", "c11-withheld-conformal-es"}
    assert {a["class"] for a in skipped["advisories"] if "conformal" in a["pair"]} == {ug.CLASS_MISSING}
    fx = read("C11", "fx-2008.json")
    fx["outputs"]["conformal"] = None
    assert ug.check_document("C11", "fx-2008.json", fx, spec).violations == []


def test_a_withheld_conformal_refusal_holds_no_number_derived_from_the_realised_series():
    doc, loss = _withheld_doc("equity-2007-09.json")
    planted = copy.deepcopy(doc)
    for row in planted["outputs"]["conformal"]["rows"]:
        row["series"]["var"] = [x * 1000.0 for x in row["series"]["var"]]
    with pytest.raises(ug.UnitGateError) as raised:
        c11_documents.check_withheld(planted, loss)
    message = str(raised.value)
    assert "c11-withheld-conformal-var" in message and "withheld, its range is not stated" in message
    lo, hi = min(loss), max(loss)
    span = hi - lo
    for value in (lo, hi, lo - span, hi + span):
        for digits in (4, 6):
            assert f"{value:.{digits}g}" not in message, (value, digits)


# ---- E0-z G2: a null container is a stated absence only where the pair declares it ----------------------------------------------------------

C11_ABSENT_OK = ("c11-conformal-var", "c11-conformal-es", "c11-withheld-conformal-var", "c11-withheld-conformal-es")


def test_a_pair_whose_every_binding_is_a_null_container_raises_unless_it_declares_the_absence():
    for doc in ({"rows": None, "t": [1.0, 2.0]}, {"rows": [{"series": None}, {"series": None}], "t": [1.0, 2.0]}):
        with pytest.raises(ug.UnitGateError, match="resolves to nothing"):
            run(_cpair(), doc)
        ok = run(_cpair(**ABSENT), doc)
        assert ok.violations == [] and [a["class"] for a in ok.advisories] == [ug.CLASS_MISSING]


def test_a_pair_with_some_bindings_null_and_others_judged_records_the_null_ones_as_today():
    mixed = {"rows": [{"series": None}, {"series": {"v": [1.5]}}], "t": [1.0, 2.0]}
    r = run(_cpair(), mixed)
    assert r.violations == [] and [a["class"] for a in r.advisories] == [ug.CLASS_MISSING]


def test_the_all_null_rule_holds_per_method_map_and_per_group():
    m = pair(kind="scalar", prediction="cells[].capital.<m>.summary.v", target="t")
    one = {"t": 10.0, "cells": [{"capital": {"a": {"summary": {"v": 9.0}}, "b": {"summary": None}}}]}
    assert [(a["class"], a["method"]) for a in run(m, one).advisories] == [(ug.CLASS_MISSING, "b")]  # one of two null: an advisory
    every = {"t": 10.0, "cells": [{"capital": {"a": {"summary": None}, "b": {"summary": None}}}]}
    with pytest.raises(ug.UnitGateError, match="resolves to nothing"):
        run(m, every)
    assert [a["class"] for a in run(pair(**{**m, **ABSENT}), every).advisories] == [ug.CLASS_MISSING] * 2
    g = pair(kind="scalar", prediction="rows[].p", target="rows[].t", group_by="rows[]")
    with pytest.raises(ug.UnitGateError, match="resolves to nothing"):
        run(g, {"rows": None})
    some = {"rows": [{"p": None, "t": 1.0}, {"p": 1.5, "t": 1.0}]}
    assert run(g, some).violations == []  # a null leaf is a missing value, not a null container
    whole = {"rows": [{"p": {"x": None}, "t": 1.0}]}
    gx = pair(kind="scalar", prediction="rows[].p.x.y", target="rows[].t", group_by="rows[]")
    with pytest.raises(ug.UnitGateError, match="resolves to nothing"):
        run(gx, whole)


@pytest.mark.parametrize("bad", [{"absent_ok": True}, {"absent_reason": "why"}, {"absent_ok": True, "absent_reason": "  "},
                                 {"absent_ok": False, "absent_reason": "why"}, {"absent_ok": "yes", "absent_reason": "why"},
                                 {"absent_ok": 1, "absent_reason": "why"}])
def test_the_loader_refuses_one_absent_key_without_the_other(bad):
    with pytest.raises(ug.UnitGateError, match="absent_"):
        ug.validate_spec({"CX": {"pairs": [pair(**bad)]}})
    ug.validate_spec({"CX": {"pairs": [pair(**ABSENT)]}})


def test_the_planted_c04_sp_with_every_pd_definition_null_is_refused_and_nothing_is_written(tmp_path):
    # the review's plant E3b: a failed page reader leaves every definition null
    doc = read("C04", "sp.json")
    for definition in doc["outputs"]["pd"]:
        doc["outputs"]["pd"][definition] = None
    with pytest.raises(ug.UnitGateError, match="resolves to nothing"):
        ug.check_document("C04", "sp.json", doc, load_spec())
    with pytest.raises(ug.UnitGateError):
        _c04_write(tmp_path, "sp", doc)
    assert _nothing_written(tmp_path)
    one = read("C04", "sp.json")
    one["outputs"]["pd"]["d4"] = None  # one definition null among four: the advisory the committed Moody's carries
    assert ug.check_document("C04", "sp.json", one, load_spec()).violations == []


def test_the_four_c11_conformal_pairs_alone_declare_an_absence_and_the_planted_window_is_written_only_because_of_it(tmp_path):
    spec = load_spec()
    declared = sorted(p["id"] for _, _, p in pairs_of(spec) if p.get("absent_ok"))
    assert declared == sorted(C11_ABSENT_OK)
    for _, _, p in pairs_of(spec):
        if p.get("absent_ok"):
            assert "partial bake" in p["absent_reason"] and "full bake" in p["absent_reason"]
    fx = read("C11", "fx-2008.json")
    fx["outputs"]["conformal"] = None  # the review's plant B1
    assert ug.check_document("C11", "fx-2008.json", fx, spec).violations == []
    stripped = copy.deepcopy(spec)
    for _, _, p in pairs_of(stripped):
        p.pop("absent_ok", None), p.pop("absent_reason", None)
    with pytest.raises(ug.UnitGateError, match="resolves to nothing"):
        ug.check_document("C11", "fx-2008.json", fx, stripped)


def test_the_committed_tree_keeps_its_three_by_design_advisories_and_no_blocking():
    spec = load_spec()
    seen = set()
    for case in ("C04", "C17"):
        for rel in committed(case):
            r = ug.check_document(case, rel, read(case, rel), spec)
            assert r.violations == [], (case, rel)
            seen |= {(case, rel, a["pair"], a["method"]) for a in r.advisories if a["class"] == ug.CLASS_MISSING and a["pair"] in
                     ("c04-moodys-pd-matrices", "c17-capital-quantile-summary")}
    assert {(c, r, m) for c, r, _, m in seen} >= {("C04", "moodys.json", "d4"), ("C04", "moodys.json", "keep"),
                                                  ("C17", "xi-1-1.json", "sla_mean_corrected")}


# ---- E0-z G3, G4, G5: the bound on the slack, the C03 count domain, the one C18 pair ---------------------------------------------------------

SLACKS = {"c03-sequential-defaults": 9, "c18-bvar-minnesota": 10, "c18-rosenberg-schuermann": 2}


def test_a_slack_above_ten_does_not_load():
    for k in (10.0001, 11, 100, 1e12):
        with pytest.raises(ug.UnitGateError, match="slack"):
            ug.validate_spec({"CX": {"pairs": [_slack_pair(slack=k)]}})
    ug.validate_spec({"CX": {"pairs": [_slack_pair(slack=10)]}})


def test_every_pair_that_declares_a_slack_is_listed_with_its_value():
    declared = {p["id"]: p["slack"] for _, _, p in pairs_of(load_spec()) if "slack" in p}
    assert declared == SLACKS
    assert all(1 < k <= 10 for k in declared.values())


def test_the_c03_count_declares_its_domain_and_a_negative_count_is_refused():
    spec = load_spec()
    p = next(q for _, _, q in pairs_of(spec) if q["id"] == "c03-sequential-defaults")
    assert p["domain"] == [0, None] and p["domain_reason"].strip() and "count" in p["domain_reason"]
    for rel in matched_files("C03", p):
        doc = read("C03", rel)
        assert [v for v in ug.check_pair("C03", rel, doc, p) if v["blocking"]] == [], rel
        negative = copy.deepcopy(doc)
        negative["outputs"]["sequential"]["vintages"][0]["predicted_defaults"] = -1.0
        refused = [v for v in ug.check_pair("C03", rel, negative, p) if v["blocking"]]
        assert [(v["class"], v["element"]) for v in refused] == [(ug.CLASS_DOMAIN, 0)], rel


def test_c18_has_one_pair_against_the_high_end_of_the_published_range():
    spec = load_spec()
    ids = [q["id"] for _, _, q in pairs_of(spec) if q["id"].startswith("c18-rosenberg")]
    assert ids == ["c18-rosenberg-schuermann"]
    p = next(q for _, _, q in pairs_of(spec) if q["id"] == ids[0])
    assert p["target"].endswith("published_additive_overestimate.high") and p["slack"] == 2 and p["slack_reason"].strip()
    assert "domain" not in p and p["kind"] == "scalar"
    rel = "t-copula-baseline.json"
    doc = read("C18", rel)
    assert doc["outputs"]["rosenberg_schuermann"]["published_additive_overestimate"]["high"] == 0.4

    def judged(value):
        planted = copy.deepcopy(doc)
        planted["outputs"]["rosenberg_schuermann"]["case_additive_overestimate"] = value
        return ug.check_pair("C18", rel, planted, p)

    committed_value = doc["outputs"]["rosenberg_schuermann"]["case_additive_overestimate"]
    assert 0.33 < committed_value < 0.34 and judged(committed_value) == []
    assert judged(-0.1) == [] and judged(-0.39) == []        # a negative overestimate, which a heavy-tailed copula allows: a finding, not a unit error
    assert judged(1.0) == [] and judged(0.9) == []            # a value several times the published one: a finding too
    assert [v["class"] for v in judged(-0.5)] == [ug.CLASS_OUTSIDE] and [v["class"] for v in judged(1.3)] == [ug.CLASS_OUTSIDE]
    percent = judged(committed_value * 100)                    # a value written in percent is two orders away
    assert [v["class"] for v in percent] == [ug.CLASS_OUTSIDE] and percent[0]["target_range"] == pytest.approx([-0.4, 1.2])


# ---- T7: the units section of every case page is generated from the specification (scripts/make_unit_sections.py) ----

def _sections():
    import importlib.util
    path = ROOT / "scripts" / "make_unit_sections.py"
    spec = importlib.util.spec_from_file_location("make_unit_sections", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# the page of a case another unit is still changing holds that unit's uncommitted hunks: its section is generated when its page lands
PENDING_PAGES = {"C18"}


def test_every_case_page_holds_the_section_the_specification_generates():
    sections = _sections()
    entries = json.loads(sections.SPEC.read_text(encoding="utf-8"))
    drift = []
    for case, path, entry in sections.pages(None):
        text = path.read_bytes().decode("utf-8").replace("\r\n", "\n")
        if sections.apply(text, sections.block(case, entry)) != text:
            drift.append(case)
    assert sorted(set(drift) - PENDING_PAGES) == [], "run python scripts/make_unit_sections.py"
    assert all(c in entries for c in PENDING_PAGES)


def test_the_generated_section_is_deterministic_and_idempotent_and_follows_a_changed_specification():
    sections = _sections()
    entries = json.loads(sections.SPEC.read_text(encoding="utf-8"))
    case = next(c for c, e in sorted(entries.items()) if "pairs" in e)
    first = sections.block(case, entries[case])
    assert first == sections.block(case, entries[case]) and first.startswith(sections.MARK_START) and first.endswith("\n")
    page = "# Case\n\n## Validation anchor\n\nText.\n\n## Limits\n\nMore.\n"
    once = sections.apply(page, first)
    assert sections.apply(once, first) == once and once.index(sections.MARK_START) < once.index("## Limits")
    changed = json.loads(json.dumps(entries[case]))
    changed["pairs"][0]["unit"] = "a different unit"
    assert sections.apply(once, sections.block(case, changed)) != once
    for pair in entries[case]["pairs"]:
        assert pair["id"] in first and pair["file"] in first
