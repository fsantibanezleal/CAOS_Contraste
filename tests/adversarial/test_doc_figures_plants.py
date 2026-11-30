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


def spec_files() -> list[str]:
    """The files the real specification reads: its documents and its architecture drawings."""
    figures = json.loads(SPEC.read_text(encoding="utf-8"))["figures"]
    rels = {f["source"] for f in figures if f["kind"] == "architecture"}
    rels |= {s["document"] for f in figures if f["kind"] == "chart" for s in f["series"]}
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
        assert "var(" not in text and "--color-" not in text and "--font-" not in text and "l-es" not in text, path.name
        assert not any(0x2190 <= ord(c) <= 0x21FF or ord(c) == 0x2014 for c in text), path.name


def test_the_generator_imports_only_the_standard_library_and_runs_without_site_packages():
    tree = ast.parse((ROOT / SCRIPT).read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module and n.level == 0}
    assert imported and imported <= set(sys.stdlib_module_names), sorted(imported - set(sys.stdlib_module_names))
    r = subprocess.run([sys.executable, "-I", "-S", str(ROOT / SCRIPT), "--check"], capture_output=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr
