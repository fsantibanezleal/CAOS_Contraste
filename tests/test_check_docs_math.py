"""The mathematics guard of the wiki (scripts/check_docs_math.py, ADR-0056, BL-131): the two forms GitHub's Markdown leaves alone
(a fenced `math` block, the dollar-backtick inline span), the findings on every other way of writing mathematics, and the fixer
that rewrites a page into the two forms without touching a formula beyond its delimiters and its bare less-than and greater-than
signs. Each test builds a throwaway tree and runs the script's own `main`, as the CI step does."""
from __future__ import annotations

import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "check_docs_math.py"


def load():
    spec = importlib.util.spec_from_file_location("check_docs_math", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


GUARD = load()

PREAMBLE = "\\newcommand{\\PD}{\\mathrm{PD}}\n\\DeclareMathOperator{\\Gini}{Gini}\n\\newcommand{\\E}{\\mathbb{E}}\n"
REPORT = "\\documentclass{article}\n\\newcommand{\\LE}[1]{#1}\n\\begin{document}\n\\newcommand{\\NotPreamble}{x}\n\\end{document}\n"
FENCE = "`" * 3


def tree(tmp: Path, pages: dict[str, str], preambles: bool = True) -> Path:
    tmp.mkdir(parents=True, exist_ok=True)
    for rel, text in pages.items():
        (tmp / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp / rel).write_bytes(text.encode("utf-8"))
    if preambles:
        (tmp / "manuscripts/_shared").mkdir(parents=True, exist_ok=True)
        (tmp / "manuscripts/_shared/preamble.tex").write_text(PREAMBLE, encoding="utf-8")
        (tmp / "manuscripts/contraste-technical-report").mkdir(parents=True, exist_ok=True)
        (tmp / "manuscripts/contraste-technical-report/main.tex").write_text(REPORT, encoding="utf-8")
    return tmp


def run(tmp: Path, capsys, *args: str) -> tuple[int, str]:
    code = GUARD.main(["--root", str(tmp), *args])
    return code, capsys.readouterr().out


def check(tmp_path, capsys, text: str, name: str = "docs/p.md", *args: str, preambles: bool = True) -> tuple[int, str]:
    return run(tree(tmp_path, {name: text}, preambles), capsys, *args)


def fixed(tmp_path, capsys, text: str, name: str = "docs/p.md") -> tuple[str, str]:
    t = tree(tmp_path, {name: text})
    _, out = run(t, capsys, "--fix", name)
    return (t / name).read_bytes().decode("utf-8"), out


def fence(formula: str, prefix: str = "") -> str:
    return f"{prefix}{FENCE}math\n{prefix}{formula}\n{prefix}{FENCE}\n"


# ------------------------------------------------------------------------------------------- the two accepted forms

def test_the_fenced_math_block_and_the_dollar_backtick_span_pass(tmp_path, capsys):
    text = "# P\n\n" + fence("a\\,b \\;c \\\\ d \\{x\\} k^{*}") + "\nInline $`m^{*} \\lt 3`$ and $`x_1`$ then $`y_2`$.\n"
    code, out = check(tmp_path, capsys, text)
    assert code == 0 and "finding(s)" in out and ": " not in out.replace("docs math: ", ""), out


def test_a_page_without_mathematics_passes_and_is_left_alone(tmp_path, capsys):
    text = "# P\n\nPlain prose with `code` and a table:\n\n| a | b |\n|---|---|\n| 1 | 2 |\n"
    t = tree(tmp_path, {"docs/p.md": text})
    before = (t / "docs/p.md").read_bytes()
    assert run(t, capsys)[0] == 0
    assert run(t, capsys, "--fix")[0] == 0
    assert (t / "docs/p.md").read_bytes() == before


# ------------------------------------------------------------------------------------------------------ legacy forms

@pytest.mark.parametrize("text,needle", [
    ("$$\nx = 1\n$$\n", "legacy display"),
    ("$$ x = 1 $$\n", "legacy display"),
    ("Text then\n\n$$x = 1\ny = 2$$\n", "legacy display"),
    ("Inline $x = 1$ here.\n", "legacy inline"),
    ("Two $a$ and $b$ spans.\n", "legacy inline"),
    ("A wrapped $a +\nb$ span.\n", "legacy inline"),
])
def test_a_legacy_display_block_and_a_legacy_inline_span_are_findings(tmp_path, capsys, text, needle):
    code, out = check(tmp_path, capsys, text)
    assert code == 1 and "docs/p.md:" in out and needle in out, out


def test_a_finding_names_the_page_and_the_line(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "one\n\ntwo\n\nthen $x$ here\n")
    assert code == 1 and "docs/p.md:5: " in out, out


def test_a_dollar_sign_that_is_money_is_a_finding_and_an_escaped_dollar_is_not(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "The loss is $3.87 million, then $4.2 million.\n")
    assert code == 1 and "USD" in out and "docs/p.md:1:" in out, out
    code, out = check(tmp_path / "b", capsys, "The loss is \\$3 and \\$4 here.\n")
    assert code == 0, out


def test_money_is_never_rewritten_as_mathematics(tmp_path, capsys):
    text = "Between $3.87 million and $4.2 million, and $5 or $6 each; also $x$ is a span.\n"
    new, out = fixed(tmp_path, capsys, text)
    assert new == "Between $3.87 million and $4.2 million, and $5 or $6 each; also $`x`$ is a span.\n", new
    assert "USD" in out


def test_dollars_inside_code_are_ignored_by_the_check_and_the_fixer(tmp_path, capsys):
    text = ("# P\n\n" + FENCE + "bash\necho $HOME $$ $x$\n$$\nnot math\n$$\n" + FENCE + "\n\n"
            + "    indented $x$ code\n\nA span `$x$ and $$ y $$` and ``a ` $b$ c`` stay.\n\n"
            + "~~~\n$$\nraw\n$$\n~~~\n\n<!-- a comment with $x$ -->\n")
    code, out = check(tmp_path, capsys, text)
    assert code == 0, out
    new, _ = fixed(tmp_path / "b", capsys, text)
    assert new == text


def test_a_dollar_pair_inside_a_fenced_block_with_another_info_string_is_code(tmp_path, capsys):
    text = FENCE + "latex\n$$\nx\n$$\n" + FENCE + "\n"
    assert check(tmp_path, capsys, text)[0] == 0


# ------------------------------------------------------------------------------------------------------------ fixer

def test_a_legacy_display_block_becomes_a_fenced_math_block(tmp_path, capsys):
    new, out = fixed(tmp_path, capsys, "Before\n\n$$\nx = 1\ny = 2\n$$\n\nAfter\n")
    assert new == "Before\n\n" + FENCE + "math\nx = 1\ny = 2\n" + FENCE + "\n\nAfter\n"
    assert "docs/p.md" in out and "1 display" in out


def test_a_one_line_dollar_block_and_a_block_with_text_on_the_delimiter_lines_convert(tmp_path, capsys):
    new, _ = fixed(tmp_path, capsys, "$$ x = 1 $$\n\n$$a = 2\nb = 3$$\n")
    assert new == fence("x = 1") + "\n" + FENCE + "math\na = 2\nb = 3\n" + FENCE + "\n"


def test_a_display_block_inside_a_list_item_keeps_the_item_indentation(tmp_path, capsys):
    text = "1. First item:\n\n   $$\n   a \\\\ b\n   $$\n\n2. Second\n\n- bullet\n\n  $$ c = d $$\n"
    new, _ = fixed(tmp_path, capsys, text)
    assert new == ("1. First item:\n\n   " + FENCE + "math\n   a \\\\ b\n   " + FENCE + "\n\n2. Second\n\n- bullet\n\n  "
                   + FENCE + "math\n  c = d\n  " + FENCE + "\n")


def test_a_display_block_inside_a_block_quote_keeps_the_quote_prefix(tmp_path, capsys):
    new, _ = fixed(tmp_path, capsys, "> Note:\n>\n> $$\n> a = b\n> $$\n")
    assert new == "> Note:\n>\n> " + FENCE + "math\n> a = b\n> " + FENCE + "\n"


def test_a_legacy_inline_span_becomes_the_dollar_backtick_form(tmp_path, capsys):
    new, out = fixed(tmp_path, capsys, "Let $x_1$ and $\\alpha^{*}$ be given; $a\\,b$ too.\n")
    assert new == "Let $`x_1`$ and $`\\alpha^{*}`$ be given; $`a\\,b`$ too.\n"
    assert "3 inline" in out


def test_an_inline_span_that_wraps_a_line_break_is_joined_and_the_other_breaks_stay(tmp_path, capsys):
    text = "First line of the paragraph with $a +\nb = c$ inside,\nand a last line $d$.\n"
    new, _ = fixed(tmp_path, capsys, text)
    assert new == "First line of the paragraph with $`a + b = c`$ inside,\nand a last line $`d`$.\n"


def test_a_wrapped_span_in_a_list_item_and_in_a_quote_joins_without_the_prefix(tmp_path, capsys):
    new, _ = fixed(tmp_path, capsys, "- item with $a +\n  b$ done\n\n> quote $c +\n> d$ done\n")
    assert new == "- item with $`a + b`$ done\n\n> quote $`c + d`$ done\n"


def test_a_wrapped_span_already_in_the_inline_form_is_joined_too(tmp_path, capsys):
    new, _ = fixed(tmp_path, capsys, "Text $`a +\nb`$ end.\n")
    assert new == "Text $`a + b`$ end.\n"


def test_bare_signs_become_lt_and_gt_in_every_form_and_left_right_stay(tmp_path, capsys):
    text = ("$$\na<b \\quad c > d \\quad x<=y \\quad p < q\n\\left< u, v \\right> \\; \\left\\langle w \\right\\rangle\n$$\n\n"
            + fence("m<n") + "\nInline $a<b$ and $`c>d`$ and $`\\left<x\\right>`$.\n")
    new, out = fixed(tmp_path, capsys, text)
    assert "a\\lt b \\quad c \\gt d \\quad x\\lt =y \\quad p \\lt q" in new
    assert "\\left< u, v \\right>" in new and "m\\lt n" in new
    assert "$`a\\lt b`$" in new and "$`c\\gt d`$" in new and "$`\\left<x\\right>`$" in new
    assert "sign" in out
    code, out = run(tmp_path, capsys)
    assert code == 0, out


def test_a_sign_inside_text_mode_and_an_html_entity_are_left_for_a_person(tmp_path, capsys):
    text = fence("\\text{if } x \\text{ a<b} y") + "\n" + fence("a &lt; b")
    new, out = fixed(tmp_path, capsys, text)
    assert new == text
    assert "text mode" in out and "entity" in out


def test_the_fixer_never_changes_a_formula_beyond_its_delimiters_and_the_two_signs(tmp_path, capsys):
    formulas = ["a\\,b \\;c \\!d \\\\ e \\{x\\} k^{*} + m^{*} \\# \\% \\| x_1 y_2 = z < 3", "\\begin{aligned} a &= b \\\\ c &> d \\end{aligned}",
                "x_{i}^{(k)} \\le y_{*} \\cdot_{*} z", "\\frac{a}{b} \\lt c \\_ d \\sum_{i=1}^{n}",
                "\\begin{aligned} a &= b \\\\\n c &> d \\\\\n \\\\\n e &= f \\\\\n\\end{aligned}"]
    page = ""
    for k, f in enumerate(formulas):
        page += f"Paragraph {k}:\n\n$$\n{f}\n$$\n\nand inline ${f.replace(chr(10), ' ')}$ span.\n\n"
    new, _ = fixed(tmp_path, capsys, page)
    blocks_before = re.findall(r"^\$\$\n(.*?)\n\$\$$", page, re.S | re.M)
    blocks_after = re.findall(r"^" + FENCE + r"math\n(.*?)\n" + FENCE + r"$", new, re.S | re.M)
    inline_before = re.findall(r"inline \$(.+?)\$ span", page)
    inline_after = re.findall(r"inline \$`(.+?)`\$ span", new)

    def norm(s: str) -> str:
        """The formula with its two signs written bare and every blank removed: what must be equal before and after."""
        return re.sub(r"\s+", "", s.replace("\\lt", "<").replace("\\gt", ">"))

    assert [norm(b) for b in blocks_after] == [norm(b) for b in blocks_before] and len(blocks_after) == 5
    assert [norm(b) for b in inline_after] == [norm(b) for b in inline_before] and len(inline_after) == 5
    # a formula without a bare sign is identical character for character
    assert blocks_after[2] == blocks_before[2] and inline_after[2] == inline_before[2]
    assert "$$" not in new.replace("\\$", "")


def test_the_fixer_is_idempotent(tmp_path, capsys):
    text = ("# P\n\n$$\na<b\n$$\n\n- item:\n\n  $$ x<y $$\n\nInline $a$ and wrapped $b +\nc$ and money $5 and $6.\n\n"
            + fence("u<v") + "\n> $$\n> q\n> $$\n")
    once, _ = fixed(tmp_path, capsys, text)
    t = tmp_path
    _, out = run(t, capsys, "--fix", "docs/p.md")
    assert (t / "docs/p.md").read_bytes().decode("utf-8") == once
    assert "docs/p.md:" not in out.replace("USD", "") or "USD" in out


def test_crlf_files_stay_crlf(tmp_path, capsys):
    text = "Line\r\n\r\n$$\r\nx<y\r\n$$\r\n\r\nInline $a$ and $b +\r\nc$.\r\n"
    t = tree(tmp_path, {"docs/p.md": text})
    run(t, capsys, "--fix", "docs/p.md")
    new = (t / "docs/p.md").read_bytes().decode("utf-8")
    assert new == "Line\r\n\r\n" + FENCE.replace("\n", "") + "math\r\nx\\lt y\r\n" + FENCE + "\r\n\r\nInline $`a`$ and $`b + c`$.\r\n"
    assert new.count("\n") == new.count("\r\n")


def test_a_page_with_a_mix_is_fixed_and_the_findings_left_remain_and_exit_1(tmp_path, capsys):
    text = "$$\nx\n$$\n\nCosts $5 and $6; a span with a tick $a`b$ here.\n"
    t = tree(tmp_path, {"docs/p.md": text})
    code, out = run(t, capsys, "--fix", "docs/p.md")
    assert code == 1 and "USD" in out and "backtick" in out
    assert (t / "docs/p.md").read_text(encoding="utf-8").startswith(FENCE + "math\nx\n" + FENCE)
    assert "$a`b$" in (t / "docs/p.md").read_text(encoding="utf-8")


# ------------------------------------------------------------------------------------------- findings in the formula

@pytest.mark.parametrize("formula,needle", [
    ("a < b", "less-than"),
    ("a > b", "greater-than"),
    ("a &lt; b", "entity"),
    ("a &amp; b", "entity"),
    ("\\frac{a}{b", "brace"),
    ("a} b", "brace"),
    ("\\begin{aligned} a &= b", "\\begin{aligned}"),
    ("a \\end{cases}", "\\end{cases}"),
    ("a ` b", "backtick"),
    ("\\PD \\cdot x", "\\PD"),
    ("\\Gini + \\E[x]", "\\Gini"),
])
def test_a_formula_defect_is_a_finding_in_both_forms(tmp_path, capsys, formula, needle):
    code, out = check(tmp_path / "d", capsys, "Text\n\n" + FENCE + "math\n" + formula + "\n" + FENCE + "\n")
    if "`" in formula:
        assert code == 1, out
    else:
        assert code == 1 and needle in out and "docs/p.md:" in out, out
    if "`" not in formula:
        code, out = check(tmp_path / "i", capsys, f"Text $`{formula}`$ here.\n")
        assert code == 1 and needle in out, out


def test_the_macros_of_the_report_preambles_are_read_at_run_time_and_main_tex_after_begin_document_is_not_read(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "Text $`\\LE{1} + \\NotPreamble`$.\n")
    assert code == 1 and "\\LE" in out and "\\NotPreamble" not in out, out


def test_without_the_preamble_files_the_macro_rule_is_skipped_and_the_guard_says_so(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "Text $`\\PD`$.\n", preambles=False)
    assert code == 0 and "macro rule is skipped" in out, out


def test_a_bare_sign_after_left_right_or_middle_is_not_a_finding(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "Text $`\\left< x \\middle> y \\right>`$.\n")
    assert code == 0, out


def test_a_bar_inside_inline_mathematics_on_a_table_row_is_a_finding_that_names_the_alternatives(tmp_path, capsys):
    table = "| a | b |\n|---|---|\n| $`x \\mid y`$ | $`|x|`$ |\n| $`\\|v\\|`$ | z |\n"
    code, out = check(tmp_path, capsys, table)
    assert code == 1 and "\\vert" in out and "\\mid" in out and "docs/p.md:3:" in out and "docs/p.md:4:" in out, out
    assert "docs/p.md:1:" not in out and "docs/p.md:2:" not in out and out.count("splits the cell") == 2
    code, out = check(tmp_path / "b", capsys, "Prose $`|x|`$ is fine outside a table.\n")
    assert code == 0, out


def test_a_blank_line_inside_a_display_block_is_a_finding(tmp_path, capsys):
    code, out = check(tmp_path, capsys, FENCE + "math\na\n\nb\n" + FENCE + "\n")
    assert code == 1 and "blank line" in out and "docs/p.md:1:" in out, out


def test_an_unclosed_block_is_a_finding_and_is_not_rewritten(tmp_path, capsys):
    code, out = check(tmp_path / "a", capsys, "text\n\n" + FENCE + "math\nx\n")
    assert code == 1 and "never closed" in out and "docs/p.md:3:" in out, out
    text = "$$\nx = 1\n\nmore prose\n"
    new, out = fixed(tmp_path / "b", capsys, text)
    assert new == text and "never closed" in out


def test_a_legacy_span_that_holds_a_backtick_and_a_dd_inside_a_paragraph_are_findings_not_rewrites(tmp_path, capsys):
    text = "A $a`b$ span and a mid-paragraph $$x$$ display.\n"
    new, out = fixed(tmp_path, capsys, text)
    assert new == text and "backtick" in out and "inside a paragraph" in out, out


def test_a_dollar_inside_mathematics_is_a_finding_and_an_escaped_one_is_not(tmp_path, capsys):
    code, out = check(tmp_path / "a", capsys, fence("\\text{location $m$}"))
    assert code == 1 and "dollar sign inside mathematics" in out and "docs/p.md:1:" in out, out
    code, out = check(tmp_path / "b", capsys, fence("\\text{price \\$5}"))
    assert code == 0, out


def test_a_span_glued_to_two_letters_is_a_finding_and_one_after_a_space_a_digit_or_one_letter_is_not(tmp_path, capsys):
    code, out = check(tmp_path / "a", capsys, "The prior Beta$`(1/2,1/2)`$ here.\n")
    assert code == 1 and "glued" in out, out
    code, out = check(tmp_path / "b", capsys, "Beta $`x`$ and x$`y`$ and ab12$`z`$ and ($`w`$) and 2$`v`$.\n")
    assert code == 0, out
    code, out = check(tmp_path / "c", capsys, "The prior Beta$(1/2)$ here.\n")
    assert "glued" in out and "legacy inline" in out, out
    new, _ = fixed(tmp_path / "d", capsys, "The prior Beta$(1/2)$ here.\n")
    assert new == "The prior Beta$`(1/2)`$ here.\n"


# ----------------------------------------------------------------------------------------------------------- row breaks

RB = "\\\\"


def test_a_row_break_at_the_end_of_a_line_of_a_display_block_is_a_finding_and_one_at_the_start_or_with_a_spacing_argument_is_not(tmp_path, capsys):
    code, out = check(tmp_path / "a", capsys, fence("a &= b " + RB + "\nc &= d"))
    assert code == 1 and "a row break at the end of a line" in out and "start the next line with it" in out, out
    for k, ok in enumerate([fence("a &= b\n" + RB + " c &= d"), fence("a &= b " + RB + "[2pt]\nc &= d"),
                            fence("\\begin{aligned} a " + RB + " b \\end{aligned}"), fence("a \\" + RB + " x")]):
        code, out = check(tmp_path / f"ok{k}", capsys, ok)
        assert code == 0, (ok, out)
    code, out = check(tmp_path / "legacy", capsys, "$$\na " + RB + "\nb\n$$\n")
    assert out.count("a row break at the end of a line") == 1


def test_the_fixer_moves_a_line_final_row_break_to_the_start_of_the_next_line(tmp_path, capsys):
    new, out = fixed(tmp_path, capsys, fence("a &= b " + RB + "\nc &= d " + RB + "  \ne &= f"))
    assert new == fence("a &= b\n" + RB + " c &= d\n" + RB + " e &= f"), new
    assert "2 row break(s)" in out


def test_a_line_that_holds_only_a_row_break_merges_into_the_start_of_the_next_line(tmp_path, capsys):
    new, _ = fixed(tmp_path, capsys, fence("a\n" + RB + "\n  b"))
    assert new == fence("a\n  " + RB + " b"), new


def test_a_row_break_skips_blank_lines_keeps_the_prefix_and_converts_a_legacy_block(tmp_path, capsys):
    new, _ = fixed(tmp_path / "a", capsys, "- item\n\n  $$\n  a " + RB + "\n  b " + RB + "\n  c\n  $$\n")
    assert new == "- item\n\n  " + FENCE + "math\n  a\n  " + RB + " b\n  " + RB + " c\n  " + FENCE + "\n", new
    new, _ = fixed(tmp_path / "b", capsys, "> $$\n> a " + RB + "\n> b\n> $$\n")
    assert new == "> " + FENCE + "math\n> a\n> " + RB + " b\n> " + FENCE + "\n", new


def test_a_row_break_ending_the_last_line_of_a_block_is_left_and_stays_a_finding(tmp_path, capsys):
    t = tree(tmp_path, {"docs/p.md": fence("a " + RB + "\nb " + RB)})
    code, out = run(t, capsys, "--fix", "docs/p.md")
    assert (t / "docs/p.md").read_text(encoding="utf-8") == fence("a\n" + RB + " b " + RB)
    assert code == 1 and "a row break at the end of a line" in out


def test_the_row_break_fix_is_idempotent_and_changes_only_where_the_lines_break(tmp_path, capsys):
    f = "\\begin{aligned}\na &= b " + RB + "\n&= c " + RB + "[3pt]\nd &= e " + RB + "\ng\n\\end{aligned}"
    once, _ = fixed(tmp_path, capsys, fence(f))
    code, out = run(tmp_path, capsys, "--fix", "docs/p.md")
    assert (tmp_path / "docs/p.md").read_text(encoding="utf-8") == once and code == 0, out
    body = re.search(FENCE + r"math\n(.*?)\n" + FENCE, once, re.S).group(1)
    assert re.sub(r"\s+", "", body) == re.sub(r"\s+", "", f)
    assert not any(ln.rstrip().endswith(RB) for ln in body.split("\n"))


# ---------------------------------------------------------------------------------------------------- generated blocks

def test_mathematics_inside_a_generated_block_is_a_finding_that_names_it_and_is_never_rewritten(tmp_path, capsys):
    text = "Before $x$.\n\n<!-- c02-results:start -->\n\nValue $y$ and\n\n$$\nz\n$$\n\n<!-- c02-results:end -->\n\nAfter $w$.\n"
    t = tree(tmp_path, {"docs/p.md": text})
    code, out = run(t, capsys, "--fix", "docs/p.md")
    new = (t / "docs/p.md").read_text(encoding="utf-8")
    assert code == 1 and "generated block c02-results" in out, out
    assert "Before $`x`$." in new and "After $`w`$." in new
    assert "Value $y$ and" in new and "\n$$\nz\n$$\n" in new


def test_a_generated_block_without_mathematics_is_fine(tmp_path, capsys):
    code, out = check(tmp_path, capsys, "<!-- c02-results:start -->\n\n| a | b |\n|---|---|\n| 1 | 2 |\n\n<!-- c02-results:end -->\n")
    assert code == 0, out


# -------------------------------------------------------------------------------------------------- command line

def test_the_default_pages_are_the_docs_pages_and_the_root_readme_and_a_named_page_limits_the_run(tmp_path, capsys):
    t = tree(tmp_path, {"docs/a.md": "$x$\n", "docs/sub/b.md": "$y$\n", "README.md": "$z$\n", "other/c.md": "$w$\n"})
    code, out = run(t, capsys)
    assert code == 1 and "docs/a.md:" in out and "docs/sub/b.md:" in out and "README.md:1:" in out and "other/c.md" not in out
    code, out = run(t, capsys, "docs/a.md")
    assert code == 1 and "docs/a.md:" in out and "docs/sub/b.md" not in out


def test_fix_prints_what_it_changed_per_page_and_a_clean_run_prints_the_summary(tmp_path, capsys):
    t = tree(tmp_path, {"docs/a.md": "$$\nx\n$$\n\n$y$\n", "docs/b.md": "plain\n"})
    code, out = run(t, capsys, "--fix")
    assert code == 0 and "docs/a.md: 1 display block(s), 1 inline span(s), 0 sign(s), 0 row break(s) rewritten" in out and "docs/b.md" not in out.split("docs math:")[0], out
    code, out = run(t, capsys)
    assert code == 0 and "0 finding(s)" in out, out


def test_the_script_runs_as_a_process_with_the_standard_library_only(tmp_path):
    t = tree(tmp_path, {"docs/a.md": "$x$\n"})
    r = subprocess.run([sys.executable, "-I", "-S", str(SCRIPT), "--root", str(t)], capture_output=True, encoding="utf-8", timeout=60)
    assert r.returncode == 1 and "docs/a.md:1:" in r.stdout and "Traceback" not in r.stderr, r.stdout + r.stderr


def test_the_real_checkout_runs_without_a_crash(capsys):
    code = GUARD.main([])
    out = capsys.readouterr().out
    assert code in (0, 1) and "Traceback" not in out and "finding(s)" in out
