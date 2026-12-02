"""Adversarial rows of the documentation depth guard (scripts/check_docs_depth.py, requirements RP-038 to RP-042): each test plants
one defect in a throwaway copy that holds the real script, its class table and the committed figures, and runs the script as a
subprocess as CI would. The unplanted copy (a page that meets its class) is the control and exits 0."""
from __future__ import annotations

import ast
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOOD = (ROOT / "docs/figures/c01-grades-holdout.svg").read_text(encoding="utf-8")
CASE = "docs/cases/C01.md"
BODY = "# C01\n\nWords of the page.\n\n" + "```math\nx = 1\n```\n\n" * 3 + "![The grades](../figures/c01-grades-holdout.svg)\n"


def repo(tmp: Path, pages: dict[str, str] | None = None, *, table: dict | None = None) -> Path:
    for rel in ("scripts/check_docs_depth.py", "scripts/check_internal_names.py", "scripts/docs_depth_classes.json"):
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / rel, tmp / rel)
    (tmp / "docs/figures").mkdir(parents=True, exist_ok=True)
    (tmp / "docs/figures/c01-grades-holdout.svg").write_text(GOOD, encoding="utf-8")
    table = table or {
        "scope": {"folder": "docs", "out_of_scope": ["docs/design/"]},
        "classes": [{"id": "case", "glob": "docs/cases/C*.md", "min_equations": 3, "min_figures": 1}],
        "exempt": [{"page": "docs/README.md", "reason": "index page"}],
    }
    (tmp / "scripts/docs_depth_classes.json").write_text(json.dumps(table), encoding="utf-8")
    for rel, text in {"docs/README.md": "# Docs\n", CASE: BODY, **(pages or {})}.items():
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp / rel).write_text(text, encoding="utf-8")
    return tmp


def guard(tmp: Path, *args: str) -> subprocess.CompletedProcess:
    r = subprocess.run([sys.executable, "-I", "-S", str(tmp / "scripts/check_docs_depth.py"), "--root", str(tmp), *args],
                       capture_output=True, encoding="utf-8", errors="replace", cwd=tmp, timeout=120)
    assert isinstance(r.returncode, int) and r.stdout.strip(), f"the guard printed nothing (exit {r.returncode}): {r.stderr[-400:]}"
    return r


def test_the_control_page_that_meets_its_class_exits_0(tmp_path):
    r = guard(repo(tmp_path))
    assert r.returncode == 0, r.stdout


def test_an_image_link_to_a_file_that_does_not_exist_fails_naming_page_line_and_target(tmp_path):
    r = guard(repo(tmp_path, {CASE: BODY + "\n![gone](../figures/gone.svg)\n"}))
    assert r.returncode == 1 and f"{CASE}:" in r.stdout and "../figures/gone.svg" in r.stdout and "does not exist" in r.stdout


def test_an_image_link_to_a_file_that_is_not_an_svg_fails(tmp_path):
    t = repo(tmp_path, {CASE: BODY + "\n![chart](../figures/chart.png)\n"})
    (t / "docs/figures/chart.png").write_bytes(b"\x89PNG\r\n")
    r = guard(t)
    assert r.returncode == 1 and "chart.png" in r.stdout and "is not an SVG" in r.stdout


def test_an_svg_with_a_hard_coded_colour_outside_the_palette_blocks_fails_even_when_it_is_linked(tmp_path):
    t = repo(tmp_path)
    (t / "docs/figures/c01-grades-holdout.svg").write_text(GOOD.replace('<rect class="bg"', '<rect fill="#ff0000" class="bg"', 1), encoding="utf-8")
    r = guard(t)
    assert r.returncode == 1 and "docs/figures/c01-grades-holdout.svg" in r.stdout and "colour #ff0000" in r.stdout


def test_a_figure_without_its_own_background_rectangle_fails(tmp_path):
    t = repo(tmp_path)
    path = t / "docs/figures/c01-grades-holdout.svg"
    text = GOOD
    start = text.index('<rect class="bg"')
    path.write_text(text[:start] + text[text.index("/>", start) + 2:], encoding="utf-8")
    r = guard(t)
    assert r.returncode == 1 and "background rectangle" in r.stdout and "c01-grades-holdout.svg" in r.stdout


def test_an_svg_that_still_reads_a_variable_of_the_shell_fails(tmp_path):
    t = repo(tmp_path)
    (t / "docs/figures/c01-grades-holdout.svg").write_text(GOOD.replace("fill: #ffffff;", "fill: var(--color-surface);", 1), encoding="utf-8")
    r = guard(t)
    assert r.returncode == 1 and "variable" in r.stdout


def test_an_unclosed_equation_block_fails_naming_the_line(tmp_path):
    r = guard(repo(tmp_path, {CASE: BODY + "\nThen\n\n```math\ny = 2\n"}))
    assert r.returncode == 1 and "never closed" in r.stdout and f"{CASE}:" in r.stdout


def test_a_standing_word_in_a_heading_fails(tmp_path):
    r = guard(repo(tmp_path, {CASE: BODY + "\n## The classical approach\n"}))
    assert r.returncode == 1 and "classical" in r.stdout and f"{CASE}:" in r.stdout


def test_the_exempt_pages_owe_nothing_and_are_named_in_the_report(tmp_path):
    r = guard(repo(tmp_path), "--report")
    assert r.returncode == 0 and "exempt: docs/README.md (index page)" in r.stdout


def test_a_page_below_its_class_fails_and_the_report_shows_its_measures(tmp_path):
    t = repo(tmp_path, {CASE: "# C01\n\n```math\nx\n```\n"})
    r = guard(t, "--report")
    assert r.returncode == 1 and "1/3" in r.stdout and "0/1" in r.stdout and "below" in r.stdout


def test_the_guard_imports_only_the_standard_library_and_runs_without_site_packages():
    tree = ast.parse((ROOT / "scripts/check_docs_depth.py").read_text(encoding="utf-8"))
    imported = {a.name.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    imported |= {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module and n.level == 0}
    assert imported and imported <= set(sys.stdlib_module_names), sorted(imported - set(sys.stdlib_module_names))
    r = subprocess.run([sys.executable, "-I", "-S", str(ROOT / "scripts/check_docs_depth.py"), "--report"], capture_output=True,
                       encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    assert r.returncode in (0, 1) and "| page | class |" in r.stdout and "Traceback" not in r.stderr, r.stdout[-400:] + r.stderr[-400:]


def test_the_pages_under_docs_design_never_fail_the_guard(tmp_path):
    r = guard(repo(tmp_path, {"docs/design/features/x/design.md": "$$\nunclosed\n![x](nowhere.png)\n# The state of the art\n"}))
    assert r.returncode == 0, r.stdout


def test_a_report_label_with_an_internal_id_planted_in_a_passing_page_fails_naming_the_line_and_the_control_passes(tmp_path):
    control = guard(repo(tmp_path / "c"))
    assert control.returncode == 0, control.stdout
    plant = BODY + "\nThe equation is labelled `bs3-split` in the report.\n"
    r = guard(repo(tmp_path / "p", {CASE: plant}))
    line = len(plant.splitlines())
    assert r.returncode == 1 and f"{CASE}:{line}:" in r.stdout and "bs3-split" in r.stdout and "name the subsection by its title" in r.stdout, r.stdout
    fenced = guard(repo(tmp_path / "f", {CASE: BODY + "\n```text\nbs3-split\n```\n\nThe label `ratings-lra` is fine.\n"}))
    assert fenced.returncode == 0, fenced.stdout
