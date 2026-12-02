"""Adversarial rows of the documentation tooling (requirements RP-046 to RP-062 and RP-076 of the repository feature): each test plants one
defect in a throwaway tree and runs the REAL guard as a process, as CI would; the unplanted tree is the control and exits 0. The
guards are the mathematics guard (`scripts/check_docs_math.py`), the pointers guard (`scripts/check_doc_pointers.py`) and, through
vitest, the parse test of every formula (`frontend/src/docs-math.test.ts`, whose own `DOCS_MATH_ROOT` points it at a planted copy)
and the two detectors of the methodology pages (`frontend/src/pages/methodology-caption-math.test.tsx`, run for the test that plants
a damaged caption, a damaged label and a damaged TeX string).

The pointer texts planted here are assembled from pieces (`colon`), so that this file holds no literal line pointer of its own."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
MATH = ROOT / "scripts" / "check_docs_math.py"
POINTERS = ROOT / "scripts" / "check_doc_pointers.py"
FRONTEND = ROOT / "frontend"
VITEST = FRONTEND / "node_modules" / "vitest" / "vitest.mjs"
NODE = shutil.which("node")
FENCE = "`" * 3
PREAMBLE = "\\newcommand{\\PD}{\\mathrm{PD}}\n"
REPORT = "\\documentclass{article}\n\\newcommand{\\LE}[1]{#1}\n\\begin{document}\n\\end{document}\n"


def colon(n: str) -> str:
    return ":" + n


def math_tree(tmp: Path, page: str) -> Path:
    (tmp / "docs").mkdir(parents=True)
    (tmp / "docs/p.md").write_bytes(page.encode("utf-8"))
    (tmp / "manuscripts/_shared").mkdir(parents=True)
    (tmp / "manuscripts/_shared/preamble.tex").write_text(PREAMBLE, encoding="utf-8")
    (tmp / "manuscripts/contraste-technical-report").mkdir(parents=True)
    (tmp / "manuscripts/contraste-technical-report/main.tex").write_text(REPORT, encoding="utf-8")
    return tmp


def math_guard(tmp: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, "-I", "-S", str(MATH), "--root", str(tmp), *args], capture_output=True,
                          encoding="utf-8", errors="replace", timeout=120)


CONTROL = "# P\n\nText $`a_1 \\lt b`$ here.\n\n" + FENCE + "math\nx = \\frac{a}{b}\n\\\\ \\quad + c\n" + FENCE + "\n"


def test_the_accepted_forms_are_the_control_and_each_planted_form_is_refused_naming_the_page_and_the_line(tmp_path):
    assert math_guard(math_tree(tmp_path / "c", CONTROL)).returncode == 0
    plants = {
        "legacy display block": ("$$\nx = 1\n$$\n", "legacy display"),
        "legacy inline span": ("Then $x = 1$ here.\n", "legacy inline"),
        "money": ("The loss is $3.87 million.\n", "USD"),
        "a bare sign": ("Text $`a < b`$.\n", "less-than"),
        "a macro of the report preamble": ("Text $`\\PD`$.\n", "\\PD"),
        "a span glued to a word": ("Beta$`(1/2,1/2)`$ here.\n", "glued"),
        "a row break at the end of a line": (FENCE + "math\nx \\\\\ny\n" + FENCE + "\n", "row break"),
        "a bar in a table cell": ("| a |\n|---|\n| $`|x|`$ |\n", "splits the cell"),
    }
    for name, (text, needle) in plants.items():
        r = math_guard(math_tree(tmp_path / name.replace(" ", "-"), CONTROL + "\n" + text))
        assert r.returncode == 1 and "docs/p.md:" in r.stdout and needle in r.stdout, (name, r.stdout, r.stderr)


def test_a_mathematics_inside_a_generated_block_is_refused_and_the_fixer_leaves_it_alone(tmp_path):
    text = "Before.\n\n<!-- c02-results:start -->\n\nValue $y$ here.\n\n<!-- c02-results:end -->\n"
    t = math_tree(tmp_path, text)
    r = math_guard(t, "--fix")
    assert r.returncode == 1 and "generated block c02-results" in r.stdout, r.stdout
    assert (t / "docs/p.md").read_text(encoding="utf-8") == text


def test_the_fixer_rewrites_the_delimiters_the_two_signs_and_the_row_breaks_only_and_a_second_run_changes_nothing(tmp_path):
    old = "# P\n\n$$\na < b \\\\\nc > d\n$$\n\nInline $x_1$ and money $5 and $6.\n"
    t = math_tree(tmp_path, old)
    first = math_guard(t, "--fix")
    new = (t / "docs/p.md").read_text(encoding="utf-8")
    assert new == "# P\n\n" + FENCE + "math\na \\lt b\n\\\\ c \\gt d\n" + FENCE + "\n\nInline $`x_1`$ and money $5 and $6.\n", (new, first.stdout)
    assert first.returncode == 1 and "USD" in first.stdout, "the money stays a finding for a person"
    math_guard(t, "--fix")
    assert (t / "docs/p.md").read_text(encoding="utf-8") == new


def test_the_guard_flags_nothing_in_code(tmp_path):
    code = "# P\n\n" + FENCE + "text\n$$\nx\n$$\n$y$\n" + FENCE + "\n\nA span `$z$` stays.\n"
    r = math_guard(math_tree(tmp_path, code))
    assert r.returncode == 0, r.stdout


# ------------------------------------------------------------------------------------------------ the pointers guard

def pointer_repo(tmp: Path, files: dict[str, str]) -> Path:
    repo = tmp / "repo"
    repo.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    for rel, body in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_bytes(body.encode("utf-8"))
    return repo


def pointer_guard(repo: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(POINTERS), str(repo)], capture_output=True, encoding="utf-8", errors="replace", timeout=120)


TARGET = "# Target\n\n## The first section\n\ntext\n"


def test_a_planted_pointer_of_each_rule_is_refused_naming_the_file_and_the_control_passes(tmp_path):
    page = "docs/a.md"
    lines = "\n".join(f"line {i}" for i in range(1, 6)) + "\n"
    control = {page: TARGET, "docs/b.md": "See " + page + "#the-first-section and src/mod.py" + colon("3") + ".\n", "src/mod.py": lines}
    r = pointer_guard(pointer_repo(tmp_path / "c", control))
    assert r.returncode == 0, r.stdout + r.stderr
    plants = {
        "an anchor that is no heading": ({"docs/b.md": "See " + page + "#no-such-section.\n"}, "docs/b.md:1:"),
        "a page that does not exist": ({"docs/b.md": "See docs/missing" + ".md#x.\n"}, "docs/b.md:1:"),
        "a line pointer outside the docs": ({"notes.md": "See " + page + colon("12") + ".\n"}, "notes.md:1:"),
        "a tex citation by line": ({"docs/b.md": "The report, main.tex" + colon("40") + ".\n"}, "docs/b.md:1:"),
        "a pointer past the end of its file": ({"docs/b.md": "See src/mod.py" + colon("99") + ".\n"}, "docs/b.md:1:"),
    }
    for name, (extra, needle) in plants.items():
        files = {**control, **extra}
        r = pointer_guard(pointer_repo(tmp_path / name.replace(" ", "-"), files))
        assert r.returncode == 1 and needle in r.stdout, (name, r.stdout, r.stderr)


def test_the_marker_exempts_a_markdown_line_and_nothing_else(tmp_path):
    bad = "See docs/a" + ".md#no-such-section."
    ok = pointer_guard(pointer_repo(tmp_path / "md", {"docs/a.md": TARGET, "docs/b.md": bad + " <!-- pointer-ok: quoted on purpose -->\n"}))
    assert ok.returncode == 0, ok.stdout
    no = pointer_guard(pointer_repo(tmp_path / "json", {"docs/a.md": TARGET, "data.json": '{"p": "' + bad + ' <!-- pointer-ok: x -->"}\n'}))
    assert no.returncode == 1 and "data.json" in no.stdout, no.stdout


# --------------------------------------------------------------------------------------- the two vitest tests of the web

needs_vitest = pytest.mark.skipif(NODE is None or not VITEST.is_file(), reason="node or the frontend's vitest is not installed")


def vitest(*args: str, env: dict[str, str] | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([NODE, str(VITEST), "run", *args], cwd=FRONTEND, capture_output=True, encoding="utf-8", errors="replace",
                          timeout=600, env={**os.environ, **(env or {})})


@needs_vitest
def test_the_parse_test_of_the_wiki_fails_on_a_planted_formula_and_on_a_wiki_without_mathematics_and_passes_on_the_control(tmp_path):
    def run_on(name: str, page: str) -> subprocess.CompletedProcess:
        docs = tmp_path / name / "docs"
        docs.mkdir(parents=True)
        (docs / "p.md").write_text(page, encoding="utf-8")
        return vitest("src/docs-math.test.ts", env={"DOCS_MATH_ROOT": str(docs)})

    assert run_on("control", "# P\n\n" + FENCE + "math\n\\frac{a}{b}\n" + FENCE + "\n\nInline $`x_1`$.\n").returncode == 0
    broken = run_on("broken", "# P\n\n" + FENCE + "math\n\\frac{a}{b\n" + FENCE + "\n")
    assert broken.returncode != 0 and "docs/p" + ".md" + colon("3") in broken.stdout + broken.stderr
    empty = run_on("empty", "# P\n\nNo mathematics here.\n")
    assert empty.returncode != 0 and "holds no mathematics" in empty.stdout + empty.stderr
    legacy = run_on("legacy", "# P\n\n$$\nx\n$$\n\n" + FENCE + "math\nx\n" + FENCE + "\n")
    assert legacy.returncode != 0 and "legacy" in legacy.stdout + legacy.stderr


@needs_vitest
@pytest.mark.parametrize("title", ["refuses a caption and a label written in ASCII", "the detectors see a damaged string"])
def test_the_detectors_of_the_methodology_pages_see_the_planted_ascii_mathematics_and_the_damaged_tex(title):
    r = vitest("src/pages/methodology-caption-math.test.tsx", "-t", title)
    out = r.stdout + r.stderr
    assert r.returncode == 0 and "1 passed" in out, out[-600:]
