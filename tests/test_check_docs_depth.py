"""The documentation depth guard (scripts/check_docs_depth.py, E16-0): a page of each class at, above and below its thresholds, the
measures (display equations, figures), the image and equation checks, the theme-aware SVG check, the class table's own checks and
`--report`. Each test builds a throwaway tree; the real class table is read for the per-class cases."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_docs_depth.py"
TABLE = ROOT / "scripts" / "docs_depth_classes.json"


def load():
    spec = importlib.util.spec_from_file_location("check_docs_depth", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GUARD = load()
CLASSES = json.loads(TABLE.read_text(encoding="utf-8"))["classes"]

GOOD_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10" role="img">
  <style>
    .a { fill: #ffffff; }
    @media (prefers-color-scheme: dark) {
      .a { fill: #000000; }
    }
  </style>
  <rect class="a" width="10" height="10"/>
</svg>
"""
EQ = "```math\nx = 1\n```\n"


def sample_path(entry: dict) -> str:
    if "pages" in entry:
        return entry["pages"][0]
    return entry["glob"].replace("C*", "C01").replace("[0-9][0-9]_*/*", "01_riskvalidation/riskvalidation").replace("*", "api")


def page(equations: int, figures: int, extra: str = "", rel: str = "docs/cases/C01.md") -> str:
    """A page of ``rel`` with that many display equations and links to distinct figures (the link is relative to the page's folder)."""
    base = "../" * (len(rel.split("/")) - 2)
    figs = "".join(f"![alt text]({base}figures/f{i}.svg)\n\n" for i in range(figures))
    return "# A page\n\nSome words here.\n\n" + EQ * equations + "\n" + figs + extra


def tree(tmp: Path, pages: dict[str, str], table: dict | None = None, figures: dict[str, str] | None = None) -> Path:
    tmp.mkdir(parents=True, exist_ok=True)
    for rel, text in pages.items():
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp / rel).write_text(text, encoding="utf-8")
    (tmp / "docs/figures").mkdir(parents=True, exist_ok=True)
    for name, text in (figures if figures is not None else {f"f{i}.svg": GOOD_SVG for i in range(4)}).items():
        (tmp / "docs/figures" / name).write_text(text, encoding="utf-8")
    (tmp / "scripts").mkdir(exist_ok=True)
    (tmp / "scripts/docs_depth_classes.json").write_text(json.dumps(table or {"scope": {"folder": "docs", "out_of_scope": ["docs/design/"]}, "classes": [], "exempt": []}), encoding="utf-8")
    return tmp


def run(tmp: Path, capsys, *args: str) -> tuple[int, str]:
    code = GUARD.main(["--root", str(tmp), "--classes", str(tmp / "scripts/docs_depth_classes.json"), *args])
    return code, capsys.readouterr().out


def table_of(*entries: dict, exempt: list[dict] | None = None) -> dict:
    return {"scope": {"folder": "docs", "out_of_scope": ["docs/design/"]}, "classes": list(entries), "exempt": exempt or []}


# ---------------------------------------------------------------------------------- each class at, above and below

@pytest.mark.parametrize("entry", CLASSES, ids=[c["id"] for c in CLASSES])
def test_a_page_of_each_class_passes_at_and_above_its_thresholds_and_fails_below(tmp_path, capsys, entry):
    rel = sample_path(entry)
    entry = {**entry, "pages": [rel]} if "pages" in entry else entry
    me, mf = entry["min_equations"], entry["min_figures"]
    for k, (eq, fig, ok) in enumerate([(me, mf, True), (me + 2, mf + 2, True), (max(me - 1, 0), mf, me == 0), (me, max(mf - 1, 0), mf == 0)]):
        code, out = run(tree(tmp_path / f"t{k}", {rel: page(eq, fig, rel=rel)}, table_of(entry)), capsys)
        assert (code == 0) is ok, (entry["id"], eq, fig, out)
        if not ok:
            assert rel in out and "below" in out


def test_the_real_class_table_has_every_page_in_one_class_and_the_inventory_counts():
    classes = json.loads(TABLE.read_text(encoding="utf-8"))
    pages = [p for c in classes["classes"] for p in c.get("pages", [])]
    assert len(pages) == len(set(pages))
    assert len(classes["exempt"]) == 10 and all(e["reason"].strip() for e in classes["exempt"])
    assert {c["id"]: (c["min_equations"], c["min_figures"]) for c in classes["classes"]}["case"] == (3, 1)


# ------------------------------------------------------------------------------------------------------- measures

def test_display_equations_are_counted_as_fenced_math_blocks_only(tmp_path):
    """A display equation is a fenced math block (ADR-0056, BL-131): the legacy dollar forms are the mathematics guard's findings and count as none."""
    text = ("$$\na\n$$\n\n$$ b $$\n\n```math\nc\n```\n\n`$$ not $$`\n\n```text\n$$\nnot an equation\n$$\n```\n\n"
            "```math\nd \\\\\ne\n```\n\nInline $x$ and $`y`$ are not display.\n")
    m = GUARD.measure("docs/p.md", text, tmp_path, set())
    assert m.equations == 2 and not m.findings, m.findings


def test_a_figure_is_a_distinct_valid_link_to_an_svg_of_docs_figures(tmp_path):
    tree(tmp_path, {})
    text = "![a](../figures/f0.svg)\n![b](../figures/f0.svg#x)\n<img src=\"../figures/f1.svg\" alt=\"c\">\n"
    m = GUARD.measure("docs/cases/p.md", text, tmp_path, GUARD.figure_files(tmp_path))
    assert m.figures == 2 and not m.findings, m.findings


def test_words_are_counted(tmp_path):
    m = GUARD.measure("docs/p.md", "one two three\nfour\n", tmp_path, set())
    assert m.words == 4


# --------------------------------------------------------------------------------------------------- image targets

@pytest.mark.parametrize("target,needle", [
    ("../figures/missing.svg", "does not exist"),
    ("../figures/photo.png", "is not an SVG"),
    ("../other/x.svg", "not a file of docs/figures/"),
    ("https://example.org/x.svg", "not a file of docs/figures/"),
    ("../../README.md", "not a file of docs/figures/"),
])
def test_an_image_target_that_is_not_an_existing_svg_of_docs_figures_is_a_finding(tmp_path, capsys, target, needle):
    t = tree(tmp_path, {"docs/cases/C01.md": page(3, 1, f"![x]({target})\n")}, table_of({"id": "case", "glob": "docs/cases/C*.md", "min_equations": 3, "min_figures": 1}))
    (t / "docs/figures/photo.png").write_bytes(b"\x89PNG")
    (t / "docs/other").mkdir()
    (t / "docs/other/x.svg").write_text(GOOD_SVG, encoding="utf-8")
    code, out = run(t, capsys)
    assert code == 1 and needle in out and "docs/cases/C01.md:" in out, out


def test_a_reference_style_image_is_resolved_and_an_undefined_one_is_a_finding(tmp_path, capsys):
    ok = "![alt][fig]\n\n[fig]: ../figures/f0.svg\n"
    bad = "![alt][nope]\n"
    entry = {"id": "case", "glob": "docs/cases/C*.md", "min_equations": 0, "min_figures": 1}
    code, _ = run(tree(tmp_path / "a", {"docs/cases/C01.md": ok}, table_of(entry)), capsys)
    assert code == 0
    code, out = run(tree(tmp_path / "b", {"docs/cases/C01.md": bad}, table_of(entry)), capsys)
    assert code == 1 and "undefined image reference" in out


# ------------------------------------------------------------------------------------------------------ equations

def test_an_unclosed_math_fence_an_empty_one_and_an_unclosed_code_fence_are_findings_and_a_dollar_block_is_not_this_guards_business(tmp_path):
    cases = {"```math\nx\n": "code fence", "```math\n\n```\n": "empty math fence", "```text\nx\n": "code fence"}
    for text, needle in cases.items():
        m = GUARD.measure("docs/p.md", text, tmp_path, set())
        assert any(needle in f for f in m.findings), (text, m.findings)
    for text in ("$$\nx = 1\n", "$$\n\n$$\n", "text $$ x\n\nmore"):  # check_docs_math.py reports these
        assert not GUARD.measure("docs/p.md", text, tmp_path, set()).findings, text


# --------------------------------------------------------------------------------------------- standing words

def test_a_standing_word_in_a_heading_or_a_sentence_is_a_finding_and_a_reference_section_is_not(tmp_path):
    bad = "# The classical approach\n\nThis is the state of the art here, claim BS-3.\n"
    names = GUARD.internal_names(tmp_path)
    m = GUARD.measure("docs/p.md", bad, tmp_path, set(), names)
    assert any("classical" in f for f in m.findings) and any("state of the art" in f.lower() for f in m.findings)
    assert any("bs-3" in f.lower() for f in m.findings)
    ok = "# Method\n\nText.\n\n## References\n\n- A. Author, A state-of-the-art review, 2020.\n"
    assert not GUARD.measure("docs/p.md", ok, tmp_path, set(), names).findings
    domain = "# Governance: the model inventory, the tiers\n\n### Tier counts under the four readings\n\nTier 1 and Tier 2 capital.\n"
    assert not GUARD.measure("docs/p.md", domain, tmp_path, set(), names).findings
    for bad in ("# Classical methods\n", "The method tiers of the product.\n", "A SOTA engine.\n", "Three tiers of methods.\n"):
        assert GUARD.measure("docs/p.md", bad, tmp_path, set(), names).findings, bad
    marked = "This is a classical mechanics note about state of the art tools. internal-name-ok\n"
    assert not GUARD.measure("docs/p.md", marked, tmp_path, set(), names).findings


# --------------------------------------------------------------------------------------------------- svg files

@pytest.mark.parametrize("svg,needle", [
    ('<svg xmlns="http://www.w3.org/2000/svg"><style>.a{fill:var(--color-fg)}</style></svg>', "variable"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><style>.a{fill:#fff}</style></svg>', "no dark block"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><rect fill="#ff0000"/></svg>', "colour"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><rect fill="red"/></svg>', "colour"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><rect style="fill: rgb(1,2,3)"/></svg>', "colour"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><rect/></svg>', "not theme-aware"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><style>@media (prefers-color-scheme: dark){.a{fill:#000}}@media (prefers-color-scheme: dark){.b{fill:#111}}</style></svg>', "more than one dark block"),
    ('<svg xmlns="http://www.w3.org/2000/svg"><rect', "not well-formed"),
    ('<html/>', "not an SVG"),
])
def test_an_svg_that_is_not_theme_aware_or_holds_a_colour_outside_its_palette_blocks_is_a_finding(svg, needle):
    found = GUARD.svg_findings("docs/figures/x.svg", svg)
    assert any(needle in f for f in found), (svg, found)


def test_a_theme_aware_svg_and_a_currentcolor_svg_pass():
    assert GUARD.svg_findings("docs/figures/x.svg", GOOD_SVG) == []
    current = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path fill="none" stroke="currentColor" d="M0 0"/><use fill="url(#g)"/></svg>'
    # theme-aware by currentColor, but it paints no panel of its own: the panel rule is the only finding
    found = GUARD.svg_findings("docs/figures/x.svg", current)
    assert len(found) == 1 and "background rectangle" in found[0]


@pytest.mark.parametrize("change", [
    lambda s: s.replace('<rect class="a" width="10" height="10"/>', '<circle r="1"/><rect class="a" width="10" height="10"/>'),
    lambda s: s.replace('width="10" height="10"/>', 'width="4" height="4"/>'),
    lambda s: s.replace('<rect class="a"', '<rect class="z"'),
    lambda s: s.replace("      .a { fill: #000000; }\n", "      .b { fill: #000000; }\n"),
    lambda s: s.replace('<rect class="a" width="10" height="10"/>', '<path d="M0 0"/>'),
])
def test_an_svg_without_a_full_size_background_painted_in_both_themes_is_a_finding(change):
    found = GUARD.svg_findings("docs/figures/x.svg", change(GOOD_SVG))
    assert any("background rectangle" in f for f in found), found


def test_every_svg_of_docs_figures_is_checked_even_when_no_page_links_it(tmp_path, capsys):
    t = tree(tmp_path, {"docs/README.md": "# Docs\n"}, table_of(exempt=[{"page": "docs/README.md", "reason": "index"}]),
             figures={"loose.svg": '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="#123456"/></svg>'})
    code, out = run(t, capsys)
    assert code == 1 and "docs/figures/loose.svg" in out and "colour" in out


# ------------------------------------------------------------------------------------------ class table and scope

def test_an_unclassified_page_a_double_class_and_a_stale_page_name_are_findings(tmp_path, capsys):
    entry = {"id": "case", "glob": "docs/cases/C*.md", "min_equations": 0, "min_figures": 0}
    code, out = run(tree(tmp_path / "a", {"docs/cases/C01.md": "x\n", "docs/new/page.md": "x\n"}, table_of(entry)), capsys)
    assert code == 1 and "docs/new/page.md: not in any class" in out
    other = {"id": "again", "pages": ["docs/cases/C01.md"], "min_equations": 0, "min_figures": 0}
    code, out = run(tree(tmp_path / "b", {"docs/cases/C01.md": "x\n"}, table_of(entry, other)), capsys)
    assert code == 1 and "in two classes" in out
    stale = {"id": "gone", "pages": ["docs/gone.md"], "min_equations": 0, "min_figures": 0}
    code, out = run(tree(tmp_path / "c", {"docs/cases/C01.md": "x\n"}, table_of(entry, stale)), capsys)
    assert code == 1 and "docs/gone.md" in out and "does not exist" in out


def test_the_pages_under_docs_design_are_out_of_scope(tmp_path, capsys):
    t = tree(tmp_path, {"docs/design/features/x/design.md": "$$\nunclosed\n# The classical approach\n![x](nowhere.svg)\n"}, table_of())
    code, out = run(t, capsys)
    assert code == 0, out


def test_exempt_pages_owe_no_thresholds_but_their_links_are_still_checked(tmp_path, capsys):
    exempt = [{"page": "docs/README.md", "reason": "index"}]
    code, out = run(tree(tmp_path / "a", {"docs/README.md": "# Docs\n"}, table_of(exempt=exempt)), capsys, "--report")
    assert code == 0 and "docs/README.md" in out and "exempt" in out and "index" in out
    code, out = run(tree(tmp_path / "b", {"docs/README.md": "![x](figures/none.svg)\n"}, table_of(exempt=exempt)), capsys)
    assert code == 1 and "does not exist" in out


def test_a_bad_class_table_is_reported_not_raised(tmp_path, capsys):
    t = tree(tmp_path, {"docs/a.md": "x\n"}, table_of({"id": "x", "min_equations": 1, "min_figures": 1}))
    code, out = run(t, capsys)
    assert code == 1 and "class table" in out
    (t / "scripts/docs_depth_classes.json").write_text("{not json", encoding="utf-8")
    code, out = run(t, capsys)
    assert code == 1 and "class table" in out


# ----------------------------------------------------------------------------------------------------- --report

def test_report_lists_every_page_with_its_measures_and_names_every_exempt_page(tmp_path, capsys):
    entry = {"id": "case", "glob": "docs/cases/C*.md", "min_equations": 3, "min_figures": 1}
    exempt = [{"page": "docs/README.md", "reason": "index page"}]
    t = tree(tmp_path, {"docs/cases/C01.md": page(3, 1), "docs/cases/C02.md": page(1, 0), "docs/README.md": "# Docs\n"}, table_of(entry, exempt=exempt))
    code, out = run(t, capsys, "--report")
    assert code == 1
    rows = [ln for ln in out.splitlines() if ln.startswith("| docs/")]
    assert len(rows) == 3
    c1 = next(r for r in rows if "C01.md" in r)
    c2 = next(r for r in rows if "C02.md" in r)
    assert "| case |" in c1 and "3/3" in c1 and "1/1" in c1 and "ok" in c1
    assert "1/3" in c2 and "0/1" in c2 and "below" in c2
    assert "exempt: docs/README.md (index page)" in out
    assert "1 page(s) below" in out


def test_without_report_only_the_failures_are_printed(tmp_path, capsys):
    entry = {"id": "case", "glob": "docs/cases/C*.md", "min_equations": 3, "min_figures": 1}
    code, out = run(tree(tmp_path, {"docs/cases/C01.md": page(3, 1), "docs/cases/C02.md": page(0, 0)}, table_of(entry)), capsys)
    assert code == 1 and "C02.md" in out and "C01.md" not in out


def test_the_real_tree_is_reported_page_by_page(capsys):
    code = GUARD.main(["--report"])
    out = capsys.readouterr().out
    on_disk = [p for p in (ROOT / "docs").rglob("*.md") if "design" not in p.relative_to(ROOT / "docs").parts[:1]]
    rows = [ln for ln in out.splitlines() if ln.startswith("| docs/")]
    assert len(rows) == len(on_disk) and "not in any class" not in out
    assert out.count("exempt: ") == 10 and code in (0, 1)


# ---------------------------------------------------------------------------------- report labels with an internal id

def test_a_report_label_that_carries_an_internal_id_is_a_finding_and_a_label_without_one_a_file_name_a_fence_and_a_marked_line_are_not(tmp_path):
    for text in ("The equation `bs3-split` of the report.\n", "See bs12-iqr for the interval.\n", "Label (bs10-betabin) here.\n"):
        m = GUARD.measure("docs/p.md", text, tmp_path, set())
        assert any("bs" in f and "name the subsection by its title" in f and f.startswith("docs/p.md:1:") for f in m.findings), (text, m.findings)
    two = GUARD.measure("docs/p.md", "ok\n\nA `bs3-split` then bs4-roll.\n", tmp_path, set())
    assert [f.split(":")[1] for f in two.findings] == ["3", "3"], two.findings
    clean = ("The label `ratings-lra` and the file bs3-split.json and docs/figures/bs3-split.svg stay.\n\n"
             "```text\nbs3-split in a fence\n```\n\n~~~\nbs4-roll\n~~~\n\nA marked line bs3-split. internal-name-ok\n\nUpper BS-3 is the other rule and absbs3-x is no label.\n")
    m = GUARD.measure("docs/p.md", clean, tmp_path, set())
    assert not [f for f in m.findings if "name the subsection by its title" in f], m.findings
