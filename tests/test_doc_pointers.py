"""scripts/check_doc_pointers.py fails on a stale or line-based pointer into a documentation page and passes on a
section anchor that resolves (BL-131, the reader's finding F4). Each test builds a throwaway repository with
`git init` in tmp_path, plants the case and runs the real script on it.

The bad pointers these tests plant are assembled from pieces (`LINE`, `page(...)`), so that this file holds no
literal line pointer of its own and the guard needs no exclusion of `tests/`."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "scripts" / "check_doc_pointers.py"


def colon(n: str) -> str:
    return ":" + n


def page(name: str = "a") -> str:
    return "docs/" + name + ".md"


def make(tmp: Path, files: dict[str, str | bytes]) -> Path:
    repo = tmp / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    for rel, body in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body if isinstance(body, bytes) else body.encode("utf-8"))
    return repo


def run(repo: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(GUARD), str(repo)], capture_output=True, text=True)


def clean(res: subprocess.CompletedProcess) -> None:
    assert res.returncode == 0, res.stdout + res.stderr


def refused(res: subprocess.CompletedProcess, *needles: str) -> None:
    assert res.returncode == 1, res.stdout + res.stderr
    for n in needles:
        assert n in res.stdout, res.stdout


# ---------------------------------------------------------------- rule 1: the anchor resolves

def test_anchor_resolves(tmp_path):
    repo = make(tmp_path, {page("a"): "# Title\n\n## The first section\n", "notes.txt": "see " + page("a") + "#the-first-section.\n"})
    clean(run(repo))


def test_missing_page_refused(tmp_path):
    repo = make(tmp_path, {page("a"): "# T\n", "notes.txt": "see " + page("gone") + "#t\n"})
    refused(run(repo), "notes.txt:1:", "no such page")


def test_missing_anchor_refused(tmp_path):
    repo = make(tmp_path, {page("a"): "# T\n", "notes.txt": "see " + page("a") + "#nowhere\n"})
    refused(run(repo), "notes.txt:1:", "nowhere")


def test_duplicate_headings_take_numeric_suffixes(tmp_path):
    body = "# Page\n\n## Results\n\ntext\n\n## Results\n\ntext\n\n## Results\n"
    ok = make(tmp_path, {page("a"): body, "n.txt": "".join(f"{page('a')}#{s}\n" for s in ("results", "results-1", "results-2"))})
    clean(run(ok))


def test_duplicate_suffix_beyond_count_refused(tmp_path):
    body = "# Page\n\n## Results\n\n## Results\n"
    repo = make(tmp_path, {page("a"): body, "n.txt": page("a") + "#results-2\n"})
    refused(run(repo), "results-2")


def test_heading_in_fenced_block_is_not_an_anchor(tmp_path):
    body = "# Page\n\n```\n## Hidden heading\n```\n\n~~~python\n# Tilde hidden\n~~~\n"
    repo = make(tmp_path, {page("a"): body, "n.txt": page("a") + "#hidden-heading\n" + page("a") + "#tilde-hidden\n"})
    refused(run(repo), "n.txt:1:", "n.txt:2:")


def test_heading_after_a_closed_fence_counts(tmp_path):
    body = "```\n## Inside\n```\n\n## After the fence\n"
    repo = make(tmp_path, {page("a"): body, "n.txt": page("a") + "#after-the-fence\n"})
    clean(run(repo))


def test_slug_of_code_link_trailing_hashes_and_unicode(tmp_path):
    body = ("## The `pd` rung (v1.2) ##\n\n## See [the report](x.md) now\n\n## **Bold** and *em* text\n\n"
            "## Cobertura: capital y crédito\n\n## Under_score and-hyphen\n")
    pointers = ["the-pd-rung-v12", "see-the-report-now", "bold-and-em-text", "cobertura-capital-y-crédito", "under_score-and-hyphen"]
    repo = make(tmp_path, {page("a"): body, "n.txt": "".join(f"{page('a')}#{s}\n" for s in pointers)})
    clean(run(repo))


def test_pointer_followed_by_punctuation_and_several_in_one_string(tmp_path):
    body = "## One\n\n## Two\n"
    text = f"(see {page('a')}#one), and {page('a')}#two; also `{page('a')}#one`.\n"
    clean(run(make(tmp_path, {page("a"): body, "n.txt": text})))


def test_one_bad_among_several_is_reported_once(tmp_path):
    body = "## One\n"
    text = f"{page('a')}#one and {page('a')}#zero\n"
    res = run(make(tmp_path, {page("a"): body, "n.txt": text}))
    refused(res, "zero")
    assert res.stdout.count("n.txt:1:") == 1


def test_crlf_page_and_pointer_file(tmp_path):
    repo = make(tmp_path, {page("a"): b"# T\r\n\r\n## Crlf section\r\n", "n.txt": (page("a") + "#crlf-section\r\n").encode()})
    clean(run(repo))


def test_binary_and_non_utf8_files_are_skipped(tmp_path):
    repo = make(tmp_path, {page("a"): "# T\n", "img.bin": b"\x00\x01" + page("gone").encode() + b"#x\x00",
                           "latin.txt": b"caf\xe9 " + page("gone").encode() + b"#x\n"})
    clean(run(repo))


def test_pointer_ok_marker_in_markdown(tmp_path):
    repo = make(tmp_path, {page("a"): "# T\n", "n.md": "bad " + page("a") + "#nowhere <!-- pointer-ok: a quoted bad pointer -->\n"})
    clean(run(repo))


def test_marker_does_not_work_outside_markdown(tmp_path):
    repo = make(tmp_path, {page("a"): "# T\n", "n.txt": "bad " + page("a") + "#nowhere <!-- pointer-ok: x -->\n"})
    refused(run(repo), "n.txt:1:")


# ---------------------------------------------------------------- rule 2: no line pointer into a page

def test_line_pointer_in_json_refused_with_anchor_form(tmp_path):
    repo = make(tmp_path, {page("a"): "# T\n", "gov/edges.json": '{"source": "' + page("a") + colon("70") + ' (claim)"}\n'})
    refused(run(repo), "gov/edges.json:1:", "docs/<page>.md#<anchor>")


def test_line_pointer_range_and_comma_list_refused(tmp_path):
    text = page("a") + colon("70, 157-158, 180") + "\n"
    refused(run(make(tmp_path, {page("a"): "# T\n", "src/x.py": "# " + text})), "src/x.py:1:")


def test_line_pointer_after_a_backtick_refused(tmp_path):
    refused(run(make(tmp_path, {page("a"): "# T\n", "src/x.py": "# `" + page("a") + colon("5") + "`\n"})), "src/x.py:1:")


def test_line_pointer_in_tests_is_refused_too(tmp_path):
    refused(run(make(tmp_path, {page("a"): "# T\n", "tests/t.py": "X = '" + page("a") + colon("5") + "'\n"})), "tests/t.py:1:")


def test_line_pointer_allowed_in_docs_changes_changelog_and_baked_trees(tmp_path):
    line = page("a") + colon("5") + "\n"
    repo = make(tmp_path, {page("a"): "# T\n" * 9, "docs/b.md": line, "changes/x.md": "- " + line, "CHANGELOG.md": line,
                           "data/derived/g/inv.json": line, "docs/contracts/fixtures/f.json": line})
    clean(run(repo))


def test_finding_format_is_not_a_pointer(tmp_path):
    clean(run(make(tmp_path, {page("a"): "# T\n", "tests/t.py": "assert '" + page("a") + colon("1") + ": names x'\n"})))


def test_line_pointer_marker_in_markdown_outside_allowed_trees(tmp_path):
    repo = make(tmp_path, {page("a"): "# T\n", "README.md": page("a") + colon("5") + " <!-- pointer-ok: shown as a bad example -->\n"})
    clean(run(repo))


# ---------------------------------------------------------------- rule 3: no line of a .tex file in a page

def tex_page(line: str) -> dict[str, str]:
    return {"docs/c.md": "# C\n\n" + line + "\n"}


def test_tex_colon_line_refused(tmp_path):
    refused(run(make(tmp_path, tex_page("the report `sections/11-market.tex" + colon("310") + "`"))), "docs/c.md:3:", ".tex")


def test_tex_line_word_refused_with_and_without_backticks(tmp_path):
    for i, text in enumerate(["report `sections/11-market.tex` line 310", "report sections/11-market.tex line 310",
                              "report sections/11-market.tex lines 310 to 320",
                              "(report `sections/17-proposed.tex`, equation at line 987)"]):
        sub = tmp_path / f"r{i}"
        sub.mkdir()
        refused(run(make(sub, tex_page(text))), "docs/c.md:3:")


def test_tex_cited_by_section_title_passes(tmp_path):
    clean(run(make(tmp_path, tex_page("the report (`sections/11-market.tex`, subsection \"Quantile network\") states it. Line 3 of a table is another matter."))))


def test_tex_line_inside_generated_block_is_ignored(tmp_path):
    body = "# C\n\n<!-- c99-results:begin -->\nsee x.tex line 5\n<!-- c99-results:end -->\n\nafter\n"
    clean(run(make(tmp_path, {"docs/c.md": body})))


def test_tex_line_after_generated_block_refused(tmp_path):
    body = "# C\n\n<!-- c99-results:begin -->\nok\n<!-- c99-results:end -->\n\nsee x.tex line 5\n"
    refused(run(make(tmp_path, {"docs/c.md": body})), "docs/c.md:7:")


def test_tex_line_outside_docs_is_not_checked(tmp_path):
    clean(run(make(tmp_path, {"README.md": "see x.tex line 5\n", "src/a.py": "# x.tex" + colon("5") + "\n"})))


def test_tex_marker(tmp_path):
    clean(run(make(tmp_path, tex_page("x.tex line 5 <!-- pointer-ok: quoted -->"))))


# ---------------------------------------------------------------- rule 4: a pointer into a tracked file lies inside it

SRC = "".join(f"line {i}\n" for i in range(1, 11))


def test_in_range_pointer_passes(tmp_path):
    clean(run(make(tmp_path, {"src/m.py": SRC, "docs/c.md": "# C\n\nsee `src/m.py" + colon("10") + "` and src/m.py" + colon("2-10") + "\n"})))


def test_pointer_past_the_end_refused(tmp_path):
    res = run(make(tmp_path, {"src/m.py": SRC, "docs/c.md": "# C\n\nsee `src/m.py" + colon("11") + "`\n"}))
    refused(res, "docs/c.md:3:", "10 lines")


def test_range_end_past_the_end_refused(tmp_path):
    refused(run(make(tmp_path, {"src/m.py": SRC, "docs/c.md": "# C\n\nsee src/m.py" + colon("8-12") + "\n"})), "docs/c.md:3:")


def test_pointer_to_untracked_name_is_ignored(tmp_path):
    clean(run(make(tmp_path, {"docs/c.md": "# C\n\nsee src/gone.py" + colon("400") + " and https://example.org/a/b.py" + colon("9") + "\n"})))


def test_module_cited_from_its_package_resolves_when_unique(tmp_path):
    files = {"pkg/sub/m.py": SRC, "docs/c.md": "# C\n\nsee `m.py" + colon("11") + "`\n"}
    refused(run(make(tmp_path, files)), "docs/c.md:3:", "10 lines")
    twin = tmp_path / "twin"
    twin.mkdir()
    clean(run(make(twin, {**files, "other/m.py": SRC})))


def test_symbol_pointer_is_not_a_line_pointer(tmp_path):
    clean(run(make(tmp_path, {"src/m.py": SRC, "docs/c.md": "# C\n\nsee src/m.py :: name and src/m.py::name\n"})))


def test_pointer_into_binary_target_is_skipped(tmp_path):
    clean(run(make(tmp_path, {"img/p.png": b"\x89PNG\x00\x00", "docs/c.md": "# C\n\nsee img/p.png" + colon("400") + "\n"})))


def test_pointer_in_crlf_target_counts_lines(tmp_path):
    src = "a\r\nb\r\nc\r\n"
    clean(run(make(tmp_path, {"src/m.py": src, "docs/c.md": "# C\n\nsee src/m.py" + colon("3") + "\n"})))
    sub = tmp_path / "again"
    sub.mkdir()
    refused(run(make(sub, {"src/m.py": src, "docs/c.md": "# C\n\nsee src/m.py" + colon("4") + "\n"})))


def test_range_pointer_marker(tmp_path):
    clean(run(make(tmp_path, {"src/m.py": SRC, "docs/c.md": "# C\n\nsee src/m.py" + colon("99") + " <!-- pointer-ok: removed on purpose -->\n"})))


def test_rule4_applies_only_to_pages_under_docs(tmp_path):
    clean(run(make(tmp_path, {"src/m.py": SRC, "README.md": "see src/m.py" + colon("99") + "\n"})))


# ---------------------------------------------------------------- rule 5: an engine page cites symbols, never lines

def engine(line: str, name: str = "x-api") -> dict[str, str]:
    return {f"docs/contracts/engine/{name}.md": "# X\n\n" + line + "\n"}


def test_adversarial_engine_line_pointer_refused_with_symbol_form(tmp_path):
    res = run(make(tmp_path, engine("Source: `ml/robustness.py" + colon("25-47") + "`.")))
    refused(res, "docs/contracts/engine/x-api.md:3:", "ml/robustness.py:25-47", "<path>.py :: <symbol>")


def test_adversarial_engine_line_pointer_range_comma_list_test_path_and_table_cell_refused(tmp_path):
    lines = ["a `scope.py" + colon("35") + "`", "b [code, `inventory.py" + colon("44-107, 120") + "`]; c",
             "| row | `CAOS_RiskValidation/tests/ml/test_a.py" + colon("120") + "` |", "d; `core/result.py" + colon("78-81") + "` end"]
    res = run(make(tmp_path, {"docs/contracts/engine/x-api.md": "# X\n\n" + "\n".join(lines) + "\n"}))
    refused(res, "x-api.md:3:", "x-api.md:4:", "x-api.md:5:", "x-api.md:6:")
    assert res.stdout.count("x-api.md:") == 4


def test_adversarial_engine_continuation_of_a_line_pointer_refused(tmp_path):
    text = "Source: `ml/a.py" + colon("12") + "`, " + "`" + colon("30-40") + "` and `" + colon("55") + "`."
    res = run(make(tmp_path, engine(text)))
    refused(res, "continuation")
    assert res.stdout.count("x-api.md:3:") == 3


def test_adversarial_engine_symbol_form_passes(tmp_path):
    text = ("Source: `ml/robustness.py :: perturb_features`, `validation/ml.py :: robustness, _cut_matches`, "
            "`CAOS_RiskValidation/tests/ml/test_a.py :: test_name`, `x.py::name`, `governance/report.py :: module docstring`, "
            "and a file without a symbol (`core/result.py`).")
    clean(run(make(tmp_path, engine(text))))


def test_adversarial_engine_dossier_reference_by_line_is_not_a_pointer(tmp_path):
    text = "Sources: dossier 06 (`wip/contraste/06-model-risk.md`, C.7 l.979-1058, I.1 l.1184-1200), dossier 05 line 476; 3:1 odds at 12:30."
    clean(run(make(tmp_path, engine(text))))


def test_adversarial_engine_fenced_block_is_not_scanned(tmp_path):
    body = "# X\n\n```text\nFile x.py" + colon("12") + ", in f\n```\n\n~~~\nsee y.py" + colon("7") + " and `" + colon("9") + "` in z.py\n~~~\n"
    clean(run(make(tmp_path, {"docs/contracts/engine/x-api.md": body})))
    after = "# X\n\n```\nok.py" + colon("1") + "\n```\n\nbad `b.py" + colon("2") + "`\n"
    (tmp_path / "again").mkdir()
    refused(run(make(tmp_path / "again", {"docs/contracts/engine/x-api.md": after})), "x-api.md:7:")


def test_adversarial_engine_pointer_ok_comment_excepts_the_line(tmp_path):
    clean(run(make(tmp_path, engine("quoted `ml/a.py" + colon("12") + "` <!-- pointer-ok: a quoted old pointer -->"))))


def test_adversarial_engine_pointer_into_a_tracked_file_is_left_to_rule_4(tmp_path):
    files = {"src/m.py": SRC, **engine("see `src/m.py" + colon("10") + "`")}
    clean(run(make(tmp_path, files)))
    past = {"src/m.py": SRC, **engine("see `src/m.py" + colon("11") + "`")}
    (tmp_path / "past").mkdir()
    res = run(make(tmp_path / "past", past))
    refused(res, "10 lines")
    assert res.stdout.count("x-api.md:3:") == 1


def test_adversarial_rule5_applies_only_to_engine_pages(tmp_path):
    clean(run(make(tmp_path, {"docs/other.md": "# O\n\nsee `ml/a.py" + colon("12") + "`\n", "docs/contracts/schemas/s.md": "see b.py" + colon("3") + "\n"})))


# ---------------------------------------------------------------- the repository

def test_repository_is_clean():
    res = subprocess.run([sys.executable, str(GUARD), str(ROOT)], capture_output=True, text=True)
    assert res.returncode == 0, res.stdout + res.stderr


def test_template_script_is_unchanged():
    """scripts/check_doc_paths.py is the product template's own script, adopted byte for byte."""
    res = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "scripts/check_doc_paths.py"], cwd=ROOT)
    assert res.returncode == 0
