"""Adversarial rows of the wiki figure generator (scripts/make_doc_figures.py, requirements RP-034 to RP-037): each test plants one
defect in a copy of the real specification, documents and drawings, or reads the committed figures, and runs the real script as a
subprocess; the unplanted copy is the control. The claims they try to break: the bytes differ between two runs, a figure still
depends on a variable of the shell or holds a colour outside its palette blocks, `--check` passes on a stale figure, a script imports
a third-party package, a figure draws a series its licence class keeps out of the repository."""
from __future__ import annotations

import ast
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = "scripts/make_doc_figures.py"
SPEC = ROOT / "docs/figures/figures.json"


def _documents(node: object) -> set[str]:
    """Every committed document an entry names, whatever its form: a series, a point of `each`, a reference line, a matrix."""
    if isinstance(node, dict):
        found = {node["document"]} if isinstance(node.get("document"), str) else set()
        for value in node.values():
            found |= _documents(value)
        return found
    if isinstance(node, list):
        found = set()
        for value in node:
            found |= _documents(value)
        return found
    return set()


def spec_files() -> list[str]:
    """The files the real specification reads: its documents and its architecture drawings."""
    figures = json.loads(SPEC.read_text(encoding="utf-8"))["figures"]
    rels = {f["source"] for f in figures if f["kind"] == "architecture"}
    rels |= {d for f in figures if f["kind"] not in ("architecture", "diagram") for d in _documents(f)}
    rels |= {s for f in figures if f["kind"] == "diagram" for s in f.get("sources", [])}
    return sorted(rels)


def copy_tree(dest: Path) -> Path:
    for rel in [SCRIPT, "scripts/doc_figures_palette.json", "docs/figures/figures.json", *spec_files()]:
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest / rel)
    return dest


def run(repo: Path, *args: str, isolated: bool = False) -> subprocess.CompletedProcess:
    cmd = [sys.executable, *(["-I", "-S"] if isolated else []), str(repo / SCRIPT), *args]
    r = subprocess.run(cmd, capture_output=True, encoding="utf-8", errors="replace", cwd=repo, timeout=120)
    assert isinstance(r.returncode, int) and (r.stdout.strip() or r.stderr.strip()), f"the script printed nothing (exit {r.returncode})"
    return r


def test_two_runs_give_the_same_bytes_and_they_are_the_committed_bytes(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    assert run(ROOT, "--out", str(a)).returncode == 0
    assert run(ROOT, "--out", str(b)).returncode == 0
    names = sorted(p.name for p in a.glob("*.svg"))
    assert names and names == sorted(p.name for p in b.glob("*.svg"))
    for name in names:
        assert (a / name).read_bytes() == (b / name).read_bytes() == (ROOT / "docs/figures" / name).read_bytes(), name


def test_check_fails_on_a_stale_figure_after_a_document_is_rebaked(tmp_path):
    repo = copy_tree(tmp_path)
    assert run(repo).returncode == 0 and run(repo, "--check").returncode == 0  # the control: a fresh copy is current
    doc_rel = next(r for r in spec_files() if r.startswith("data/derived/"))
    path = repo / doc_rel

    def shift(node):
        if isinstance(node, float):
            return node + 0.0123
        if isinstance(node, list):
            return [shift(v) for v in node]
        if isinstance(node, dict):
            return {k: shift(v) for k, v in node.items()}
        return node

    path.write_text(json.dumps(shift(json.loads(path.read_text(encoding="utf-8")))), encoding="utf-8")
    r = run(repo, "--check")
    assert r.returncode == 1 and "differs from what the specification and the documents give today" in r.stdout, r.stdout
    # the check wrote nothing: the committed bytes are still the old ones
    assert run(repo).returncode == 0 and run(repo, "--check").returncode == 0


def test_a_series_whose_licence_class_keeps_it_out_of_the_repository_is_refused_and_nothing_is_written(tmp_path):
    repo = copy_tree(tmp_path)
    doc_rel = next(r for r in spec_files() if "C01" in r)
    path = repo / doc_rel
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["provenance"]["licence_classes"] = {"some-source": "link-only"}
    path.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / "out"
    r = run(repo, "--out", str(out))
    assert r.returncode == 1 and "link-only" in r.stderr and "nothing was written" in r.stdout
    assert not out.exists() or not list(out.glob("*.svg"))
    assert not any(p.name != "figures.json" for p in (repo / "docs/figures").glob("*"))


@pytest.mark.parametrize("field,value,needle", [
    ("document", "data/derived/C01/none.json", "does not exist"),
    ("y", "/outputs/rungs/nowhere/reliability/*/dr", "does not resolve"),
    ("y", "/outputs/rungs/P1-scorecard/grades/*/grade", "non-numeric value"),
    ("y", "/outputs/rungs/P1-scorecard/roc/tpr", "series of unequal length"),
    ("y", "/provenance/seed", "non-empty list of numbers"),
])
def test_a_planted_edge_case_fails_naming_the_figure_and_writes_nothing(tmp_path, field, value, needle):
    repo = copy_tree(tmp_path)
    spec_path = repo / "docs/figures/figures.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    fig = next(f for f in spec["figures"] if f["id"] == "c01-reliability-holdout")
    fig["series"][0][field] = value
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    out = tmp_path / "out"
    r = run(repo, "--out", str(out))
    assert r.returncode == 1 and "c01-reliability-holdout" in r.stderr and needle in r.stderr, r.stderr
    assert not out.exists() or not list(out.glob("*.svg"))


def test_a_drawing_that_uses_a_variable_the_palette_lacks_is_refused(tmp_path):
    repo = copy_tree(tmp_path)
    src = next(r for r in spec_files() if r.startswith("frontend/"))
    path = repo / src
    text = path.read_text(encoding="utf-8")
    assert "var(--color-border)" in text
    path.write_text(text.replace("var(--color-border)", "var(--color-nowhere)", 1), encoding="utf-8")
    r = run(repo, "--out", str(tmp_path / "o"))
    assert r.returncode == 1 and "--color-nowhere" in r.stderr


def test_the_committed_figures_use_no_variable_and_no_colour_outside_their_two_palette_blocks():
    figures = sorted((ROOT / "docs/figures").glob("*.svg"))
    assert len(figures) >= 8
    for path in figures:
        data = path.read_bytes()
        text = data.decode("utf-8")
        assert b"\r" not in data and data.endswith(b"\n") and all(ln == ln.rstrip() for ln in text.splitlines()), path.name
        ET.fromstring(text)
        style = re.search(r"<style>(.*?)</style>", text, re.S).group(1)
        assert style.count("@media (prefers-color-scheme: dark)") == 1, path.name
        outside = text.replace(style, "")
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(|var\(", outside), path.name
        assert "var(" not in text and "--color-" not in text and "--font-" not in text, path.name
        # the Spanish labels of an architecture drawing carry the class l-es; a file name of a source line may hold the same
        # letters ("commercial-real-estate"), so the class is looked for where a class is written
        assert not re.search(r'class="[^"]*\bl-es\b[^"]*"', text), path.name
        assert not any(0x2190 <= ord(c) <= 0x21FF or ord(c) == 0x2014 for c in text), path.name


def test_the_generator_imports_only_the_standard_library_and_runs_without_site_packages():
    tree = ast.parse((ROOT / SCRIPT).read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module and n.level == 0}
    assert imported and imported <= set(sys.stdlib_module_names), sorted(imported - set(sys.stdlib_module_names))
    r = subprocess.run([sys.executable, "-I", "-S", str(ROOT / SCRIPT), "--check"], capture_output=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


# ----------------------------------------------------------------------------------- the diagram kind (RP-044, E16-0b)

GATE_PY = ROOT / "data-pipeline/pipeline/core/gate.py"


def diagram_spec(fid: str) -> dict:
    return next(f for f in json.loads(SPEC.read_text(encoding="utf-8"))["figures"] if f["id"] == fid)


@pytest.mark.parametrize("plant,needle,named", [
    (lambda fig: next(n for n in fig["nodes"] if n["id"] == "d-trace").update(label=["Trace at most 256 KiB, and no more, ever?"]), "does not fit", "d-trace"),
    (lambda fig: next(n for n in fig["nodes"] if n["id"] == "r-wheels").update(x=340, y=160), "overlaps", "r-wheels"),
    (lambda fig: fig["edges"][0].update(to="nowhere"), "unknown node 'nowhere'", "nowhere"),
])
def test_a_planted_label_overflow_overlap_or_dangling_edge_in_the_gate_diagram_is_refused_and_nothing_is_written(tmp_path, plant, needle, named):
    repo = copy_tree(tmp_path)
    assert run(repo, "--out", str(tmp_path / "control")).returncode == 0  # the control: the unplanted copy draws
    spec_path = repo / "docs/figures/figures.json"
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    plant(next(f for f in spec["figures"] if f["id"] == "lane-gate-decision"))
    spec_path.write_text(json.dumps(spec), encoding="utf-8")
    out = tmp_path / "out"
    r = run(repo, "--out", str(out))
    assert r.returncode == 1 and "lane-gate-decision" in r.stderr and needle in r.stderr and named in r.stderr, r.stderr
    assert "nothing was written" in r.stdout
    assert not out.exists() or not list(out.glob("*.svg"))


def test_the_gate_diagram_states_the_tests_the_order_and_the_thresholds_that_gate_py_defines():
    source = GATE_PY.read_text(encoding="utf-8")
    consts: dict[str, object] = {}
    for stmt in ast.parse(source).body:
        if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.target.id == "LIVE_WHEELS":
            consts["LIVE_WHEELS"] = ast.literal_eval(stmt.value)
        elif isinstance(stmt, ast.Assign) and isinstance(stmt.targets[0], ast.Name) and stmt.targets[0].id in ("RUN_MS_GATE", "TRACE_BYTES_GATE"):
            consts[stmt.targets[0].id] = eval(compile(ast.Expression(stmt.value), "gate.py", "eval"), {"__builtins__": {}})  # noqa: S307
    assert set(consts) == {"LIVE_WHEELS", "RUN_MS_GATE", "TRACE_BYTES_GATE"}
    fig = diagram_spec("lane-gate-decision")
    text = {n["id"]: " ".join(n["label"]) for n in fig["nodes"]}
    # the four decisions, in the order gate.py tests them (every test always runs: there is no early return)
    order = ["not pure_python:", "if extra:", "if run_ms > RUN_MS_GATE:", "if trace_bytes > TRACE_BYTES_GATE:"]
    positions = [source.index(o) for o in order]
    assert positions == sorted(positions) and "return" not in source[source.index("def classify_lane"):source.index("return {")]
    decisions = ["d-pure", "d-wheels", "d-run", "d-trace"]
    nodes = {n["id"]: n for n in fig["nodes"]}
    assert [nodes[d]["y"] for d in decisions] == sorted(nodes[d]["y"] for d in decisions) and all(nodes[d]["role"] == "decision" for d in decisions)
    # the thresholds and the wheels, as the module states them
    assert f"{consts['RUN_MS_GATE']:.0f} ms" in text["d-run"] and f"{consts['RUN_MS_GATE']:.0f}ms" in text["r-run"]
    assert f"{consts['TRACE_BYTES_GATE'] // 1024} KiB" in text["d-trace"] and str(consts["TRACE_BYTES_GATE"]) in text["r-trace"]
    assert all(w in text["r-wheels"] for w in consts["LIVE_WHEELS"])
    # the reasons the module appends, word for word
    assert "not pure-python" in text["r-pure"] and "wheels outside the live set" in text["r-wheels"]
    assert "runtime exceeds the" in text["r-run"] and "trace_bytes" in text["r-trace"]
    # the verdict dictionary lists the keys the module returns
    for key in ("lane", "pure_python", "wheels", "trace_bytes", "run_ms_budget", "trace_bytes_budget", "reasons"):
        assert key in text["verdict-dict"], key
    assert "run_ms" not in text["verdict-dict"].replace("run_ms_budget", "")  # the measured run time is deliberately not stored


# ------------------------------------------------------------------- selectors and kinds (E16-0c, BL-131): one plant per reason

D1, D2 = "data/derived/P/doc.json", "data/derived/P/doc2.json"
PDOC = {
    "provenance": {"licence_classes": {"src": "mirror-allowed"}},
    "names": ["g1", "g2", "g3"], "vals": [1.0, 2.0, 3.0], "total": 2.5, "list": [1.0, 2.0],
    "long_names": ["A-label-of-very-many-characters-%d-extends-far-beyond-the-margin" % i for i in range(14)], "many_vals": [1.0] * 14,
    "lo": [0.5, 1.5, 2.5], "hi": [1.5, 2.5, 3.5], "gt": [2.0, 3.0, 4.0],
    "dups": ["a", "b", "a"], "groups": ["x", "x", "y"], "levels": [1, 2, 1],
    "zeros": [1.0, 0.0, 3.0],
    "wide_names": ["x" * 60, "b", "c"],
    "edges": [0.0, 1.0, 2.0, 3.0], "cnt": [1.0, 2.0, 3.0], "cnt_short": [1.0, 2.0], "edges_back": [0.0, 2.0, 1.0, 3.0],
    "dates": ["2020-01-01", "2020-06", "2021"], "dates_bad": ["2020-01-01", "2020/06/01", "2021"], "dates_back": ["2020-01-01", "2021-01-01", "2020-06-01"],
    "bx": [{"c": "A", "mn": 1.0, "q1": 2.0, "md": 3.0, "q3": 4.0, "mx": 6.0}, {"c": "B", "mn": 0.5, "q1": 1.5, "md": 2.0, "q3": 3.0, "mx": 4.0}],
    "mrows": ["r1", "r2"], "mcols": ["c1", "c2"], "mcells": [[1.0, 2.0], [3.0, 4.0]], "mlong": [[0.123456789] * 40], "mcols40": [str(i) for i in range(40)],
    "holes": [{"v": 1.0}, None, {"v": 3.0}], "xs": [0.0, 1.0, 2.0],
    "rungs": [{"rung": "P1", "x": 0.0, "v": 1.0}, {"rung": "P4", "x": 1.0, "v": 2.0}, {"rung": "P4", "x": 2.0, "v": 3.0}],
}
PDOC2 = {"provenance": {"licence_classes": {"src": "mirror-allowed"}}, "total": 4.5}


def pchart(kind, **over):
    fig = {"id": "p1", "kind": "chart", "chart": kind, "title": "A planted chart", "alt": "A chart used to plant one defect.",
           "x": {"label": "x axis"}, "y": {"label": "y axis"}}
    fig.update(over)
    return fig


BASES = {
    "matrix": {"id": "p1", "kind": "chart", "chart": "matrix", "title": "A planted matrix", "alt": "A matrix used to plant one defect.", "x": {"label": "columns"}, "y": {"label": "rows"},
               "document": D1, "rows": "/mrows", "cols": "/mcols", "cells": "/mcells", "levels": [2.5]},
    "box": pchart("box", series=[{"label": "m", "document": D1, "x": "/bx/*/c", "min": "/bx/*/mn", "q1": "/bx/*/q1", "median": "/bx/*/md", "q3": "/bx/*/q3", "max": "/bx/*/mx"}]),
    "line-dates": pchart("line", x={"label": "Date", "scale": "date"}, series=[{"label": "v", "document": D1, "x": "/dates", "y": "/vals"}]),
    "histogram": pchart("histogram", series=[{"label": "h", "document": D1, "edges": "/edges", "counts": "/cnt"}]),
    "line-factor": pchart("line", y={"label": "Provision (CLP thousand million)", "tick_factor": 1e-9}, series=[{"label": "r", "document": D1, "x": "/xs", "y": "/vals"}]),
    "bar-h": pchart("bar", orient="h", series=[{"label": "v", "document": D1, "x": "/names", "y": "/vals"}]),
    "bar-log": pchart("bar", y={"label": "y axis", "scale": "log"}, series=[{"label": "v", "document": D1, "x": "/names", "y": "/vals"}]),
    "bar-composite": pchart("bar", series=[{"label": "v", "document": D1, "x": ["/groups", "/levels"], "y": "/vals"}]),
    "bar-interval": pchart("bar", series=[{"label": "v", "document": D1, "x": "/names", "y": "/vals", "lo": "/lo", "hi": "/hi"}]),
    "line-refs": pchart("line", series=[{"label": "r", "document": D1, "x": "/xs", "y": "/vals"}], refs=[{"axis": "y", "value": 2.0, "label": "Target"}]),
    "bar-labels": pchart("bar", series=[{"label": "v", "document": D1, "x": "/names", "y": "/vals"}]),
    "line-null": pchart("line", series=[{"label": "r", "document": D1, "x": "/xs", "y": "/holes/*/v"}]),
    "line-select": pchart("line", series=[{"label": "P4", "document": D1, "x": "/rungs/*[rung=P4]/x", "y": "/rungs/*[rung=P4]/v"}]),
    "each-bar": pchart("bar", series=[{"label": "loss", "each": [{"document": D1, "x": "Model A", "y": "/total"},
                                                                   {"document": D2, "x": "Model B", "y": "/total"}]}]),
}

# (name, base, patch, needle): the patch replaces keys of the base figure; "@doc" and "@doc2" replace a document
PLANTS = [
    ("each-mixed-with-document", "each-bar", {"series": [{"label": "m", "document": D1, "x": "/names", "y": "/vals", "each": [{"document": D1, "x": "A", "y": "/total"}]}]}, "mixes 'each'"),
    ("each-barred-licence", "each-bar", {"@doc2": {**PDOC2, "provenance": {"licence_classes": {"src": "link-only"}}}}, "link-only"),
    ("each-pointer-with-a-wildcard", "each-bar", {"series": [{"label": "m", "each": [{"document": D1, "x": "A", "y": "/list/*"}]}]}, "one number"),
    ("each-duplicate-category", "each-bar", {"series": [{"label": "m", "each": [{"document": D1, "x": "A", "y": "/total"}, {"document": D2, "x": "A", "y": "/total"}]}]}, "duplicate"),
    ("selector-matches-nothing", "line-select", {"series": [{"label": "P4", "document": D1, "x": "/rungs/*[rung=P9]/x", "y": "/rungs/*[rung=P9]/v"}]}, "matches no item"),
    ("selector-typo-in-the-field", "line-select", {"series": [{"label": "P4", "document": D1, "x": "/rungs/*[rong=P4]/x", "y": "/rungs/*[rong=P4]/v"}]}, "matches no item"),
    ("selector-malformed", "line-select", {"series": [{"label": "P4", "document": D1, "x": "/rungs/*[rung]/x", "y": "/rungs/*[rung]/v"}]}, "malformed selector"),
    ("selection-of-unequal-length", "line-select", {"series": [{"label": "P4", "document": D1, "x": "/rungs/*[rung=P4]/x", "y": "/rungs/*[rung=P1]/v"}]}, "unequal length"),
    ("missing-key-stays-a-failure-beside-a-null-item", "line-null", {"series": [{"label": "r", "document": D1, "x": "/xs", "y": "/holes/*/w"}]}, "no key 'w'"),
    ("category-label-that-fits-nowhere", "bar-labels", {"series": [{"label": "v", "document": D1, "x": "/long_names", "y": "/many_vals"}]}, "A-label-of-very-many"),
    ("reference-axis-unknown", "line-refs", {"refs": [{"axis": "z", "value": 2.0, "label": "Target"}]}, "axis must be"),
    ("reference-value-null-in-its-document", "line-refs", {"refs": [{"axis": "y", "value": {"document": D2, "pointer": "/missing_total"}, "label": "Target"}], "@doc2": {**PDOC2, "missing_total": None}}, "null in the document"),
    ("reference-on-a-category-chart-x-axis", "bar-labels", {"refs": [{"axis": "x", "value": 1.0, "label": "Target"}]}, "axis 'y' only"),
    ("reference-with-a-diagonal", "line-refs", {"diagonal": "Perfect"}, "takes no refs"),
    ("reference-not-positive-on-a-log-axis", "line-refs", {"y": {"label": "y axis", "scale": "log"}, "refs": [{"axis": "y", "value": 0.0, "label": "Target"}]}, "log axis"),
    ("interval-lo-above-y-draws-no-whisker", "bar-interval", {"series": [{"label": "v", "document": D1, "x": "/names", "y": "/vals", "lo": "/gt", "hi": "/hi"}]}, "above y"),
    ("interval-hi-below-y", "bar-interval", {"series": [{"label": "v", "document": D1, "x": "/names", "y": "/vals", "lo": "/lo", "hi": "/lo"}]}, "below y"),
    ("interval-with-lo-only", "bar-interval", {"series": [{"label": "v", "document": D1, "x": "/names", "y": "/vals", "lo": "/lo"}]}, "go together"),
    ("interval-of-unequal-length", "bar-interval", {"series": [{"label": "v", "document": D1, "x": "/names", "y": "/vals", "lo": "/lo", "hi": "/list"}]}, "unequal length"),
    ("duplicate-category-drawn-twice", "bar-composite", {"series": [{"label": "v", "document": D1, "x": "/dups", "y": "/vals"}]}, "duplicate category 'a'"),
    ("composite-that-still-repeats", "bar-composite", {"series": [{"label": "v", "document": D1, "x": ["/groups"], "y": "/vals"}]}, "duplicate category 'x'"),
    ("composite-of-unequal-lists", "bar-composite", {"series": [{"label": "v", "document": D1, "x": ["/groups", "/list"], "y": "/vals"}]}, "unequal length"),
    ("log-bar-with-a-zero-value", "bar-log", {"series": [{"label": "v", "document": D1, "x": "/names", "y": "/zeros"}]}, "log axis needs positive"),
    ("log-bar-with-a-zero-bound", "bar-log", {"y": {"label": "y axis", "scale": "log", "min": 0}}, "log axis needs positive"),
    ("log-bar-with-a-negative-reference", "bar-log", {"refs": [{"axis": "y", "value": -1.0, "label": "Ref"}]}, "log axis needs positive"),
    ("horizontal-label-over-45-percent-of-the-width", "bar-h", {"series": [{"label": "v", "document": D1, "x": "/wide_names", "y": "/vals"}]}, "45 percent"),
    ("orient-unknown", "bar-h", {"orient": "diagonal"}, "orient must be"),
    ("orient-on-a-line-chart", "bar-h", {"chart": "line"}, "orient applies to bar charts only"),
    ("histogram-with-unequal-lists", "histogram", {"series": [{"label": "h", "document": D1, "edges": "/edges", "counts": "/cnt_short"}]}, "edges has 4 values and counts 2"),
    ("histogram-with-edges-out-of-order", "histogram", {"series": [{"label": "h", "document": D1, "edges": "/edges_back", "counts": "/cnt"}]}, "strictly increasing"),
    ("date-that-is-not-iso", "line-dates", {"series": [{"label": "v", "document": D1, "x": "/dates_bad", "y": "/vals"}]}, "not an ISO date"),
    ("dates-out-of-order-for-a-line", "line-dates", {"series": [{"label": "v", "document": D1, "x": "/dates_back", "y": "/vals"}]}, "out of order"),
    ("box-with-q1-above-q3", "box", {"series": [{"label": "m", "document": D1, "x": "/bx/*/c", "min": "/bx/*/mn", "q1": "/bx/*/q3", "median": "/bx/*/md", "q3": "/bx/*/q1", "max": "/bx/*/mx"}]}, "not ordered"),
    ("box-with-a-median-above-the-maximum", "box", {"series": [{"label": "m", "document": D1, "x": "/bx/*/c", "min": "/bx/*/mn", "q1": "/bx/*/q1", "median": "/bx/*/mx", "q3": "/bx/*/q3", "max": "/bx/*/md"}]}, "not ordered"),
    ("box-without-its-q3-pointer", "box", {"series": [{"label": "m", "document": D1, "x": "/bx/*/c", "min": "/bx/*/mn", "q1": "/bx/*/q1", "median": "/bx/*/md", "max": "/bx/*/mx"}]}, "needs a 'q3' pointer"),
    ("box-with-an-outlier-that-is-not-a-number", "box", {"series": [{"label": "m", "document": D1, "x": "/bx/*/c", "min": "/bx/*/mn", "q1": "/bx/*/q1", "median": "/bx/*/md", "q3": "/bx/*/q3", "max": "/bx/*/mx", "points": "/names"}]}, "outlier"),
    ("matrix-whose-shape-does-not-fit-its-labels", "matrix", {"cols": ["c1", "c2", "c3"]}, "cells has 2 rows and 2 columns"),
    ("matrix-with-a-repeated-row-label", "matrix", {"rows": ["r1", "r1"]}, "duplicate row label"),
    ("matrix-with-thresholds-out-of-order", "matrix", {"levels": [3.0, 1.0]}, "strictly increasing"),
    ("matrix-with-more-than-five-distinct-values-and-no-levels", "matrix", {"cells": "/mfive", "levels": None, "@doc": {**PDOC, "mfive": [[1.0, 2.0], [3.0, 4.0], [5.0, 6.0]]}, "rows": ["a", "b", "c"]}, "more than five distinct values"),
    ("matrix-cell-value-wider-than-its-cell", "matrix", {"rows": ["r"], "cols": "/mcols40", "cells": "/mlong"}, "does not fit its cell"),
    ("matrix-cell-pointer-names-no-such-row", "matrix", {"cells": {"row": "/names", "col": "/names", "value": "/vals"}}, "no row"),
    ("tick-factor-without-a-unit-in-the-axis-label", "line-factor", {"y": {"label": "Provision", "tick_factor": 1e-9}}, "must state the unit in parentheses"),
    ("tick-factor-not-positive", "line-factor", {"y": {"label": "Provision (CLP)", "tick_factor": 0}}, "positive number"),
    ("tick-factor-on-a-log-axis", "line-factor", {"y": {"label": "Provision (CLP)", "tick_factor": 1e-3, "scale": "log"}}, "linear axis"),
]


def planted_tree(dest: Path, fig: dict, doc2: dict, doc: dict) -> Path:
    for rel in (SCRIPT, "scripts/doc_figures_palette.json"):
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, dest / rel)
    for rel, body in ((D1, doc), (D2, doc2)):
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        (dest / rel).write_text(json.dumps(body), encoding="utf-8")
    (dest / "docs/figures").mkdir(parents=True, exist_ok=True)
    (dest / "docs/figures/figures.json").write_text(json.dumps({"figures": [fig]}), encoding="utf-8")
    return dest


@pytest.mark.parametrize("name,base,patch,needle", PLANTS, ids=[p[0] for p in PLANTS])
def test_a_planted_defect_of_a_new_form_is_refused_naming_the_figure_and_the_reason_and_nothing_is_written(tmp_path, name, base, patch, needle):
    control = planted_tree(tmp_path / "control", json.loads(json.dumps(BASES[base])), PDOC2, PDOC)
    assert run(control, "--out", str(tmp_path / "control-out")).returncode == 0, "the control must draw"
    fig = {**json.loads(json.dumps(BASES[base])), **{k: v for k, v in patch.items() if not k.startswith("@")}}
    fig = {k: v for k, v in fig.items() if v is not None}
    planted = planted_tree(tmp_path / "plant", fig, patch.get("@doc2", PDOC2), patch.get("@doc", PDOC))
    out = tmp_path / "out"
    r = run(planted, "--out", str(out))
    assert r.returncode == 1 and "p1" in r.stderr and needle in r.stderr, r.stderr
    assert "nothing was written" in r.stdout
    assert not out.exists() or not list(out.glob("*.svg"))
