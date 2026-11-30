"""The wiki figure generator (scripts/make_doc_figures.py, E16-0): each kind of figure on a small fixture built here, determinism,
the failures of the edge cases (each names the figure id and the reason and writes nothing), the theme blocks and the absence of a
colour or a shell variable outside them, and the stale-figure check."""
from __future__ import annotations

import importlib.util
import json
import re
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "make_doc_figures.py"
PALETTE = ROOT / "scripts" / "doc_figures_palette.json"
SVG = "{http://www.w3.org/2000/svg}"


def load():
    spec = importlib.util.spec_from_file_location("make_doc_figures", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


GEN = load()

DOC = {
    "provenance": {"licence_classes": {"uci-taiwan": "mirror-allowed"}},
    "rows": [{"k": "a", "x": 0.0, "y": 1.0}, {"k": "b", "x": 1.0, "y": 2.5}, {"k": "c", "x": 2.0, "y": None}, {"k": "d", "x": 3.0, "y": 4.0}],
    "grid": [10.0, 100.0, 1000.0, 10000.0],
    "tail": [1.0, 0.1, 0.01, 0.0011],
    "names": ["g1", "g2", "g3", "g4"],
    "counts": [5, 12, 7, 0],
    "a~b": {"c/d": [1.0, 2.0, 3.0, 4.0]},
}
DOC_REL = "data/derived/T/doc.json"
FIXTURE_SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 100" width="200" class="arch-svg" role="img" aria-label="Fixture">
  <!-- Hand-authored. -->
  <style>
    .arch-svg text { font-family: var(--font-sans); }
    .arch-svg .bx { fill: var(--color-surface-2); stroke: var(--color-border); stroke-width: 1; }
    .arch-svg .h { fill: var(--color-fg); font-size: 12px; }
    .arch-svg .ar { stroke: var(--color-accent); fill: none; marker-end: url(#a1); }
  </style>
  <defs><marker id="a1" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path class="tip" d="M0 0 L10 5 L0 10 z"/></marker></defs>
  <rect class="bx" x="10" y="10" width="80" height="40" rx="4"/>
  <text class="h l-en" x="14" y="30">Offline lane</text>
  <text class="h l-es" x="14" y="30">Carril fuera de línea</text>
  <path class="ar" d="M92 30 H140"/>
</svg>
"""


def chart(fid="c1", chart_kind="line", **over):
    fig = {
        "id": fid, "kind": "chart", "chart": chart_kind, "title": "A fixture chart", "alt": "A chart of a fixture series.",
        "x": {"label": "x axis"}, "y": {"label": "y axis"},
        "series": [{"label": "rows", "document": DOC_REL, "x": "/rows/*/x", "y": "/rows/*/y"}],
    }
    fig.update(over)
    return fig


def tree(tmp: Path, figures: list[dict], doc=DOC) -> Path:
    (tmp / "data/derived/T").mkdir(parents=True)
    (tmp / DOC_REL).write_text(json.dumps(doc), encoding="utf-8")
    (tmp / "scripts").mkdir()
    shutil.copy(PALETTE, tmp / "scripts" / "doc_figures_palette.json")
    (tmp / "docs/figures").mkdir(parents=True)
    (tmp / "docs/figures/figures.json").write_text(json.dumps({"figures": figures}), encoding="utf-8")
    (tmp / "frontend/src/architecture").mkdir(parents=True)
    (tmp / "frontend/src/architecture/01-x.svg").write_text(FIXTURE_SVG, encoding="utf-8")
    return tmp


def build(tmp: Path, only=None) -> dict[str, str]:
    return GEN.build_all(tmp, tmp / "docs/figures/figures.json", tmp / "scripts/doc_figures_palette.json", only)


def fail_of(tmp: Path) -> "GEN.FigureError":
    with pytest.raises(GEN.FigureError) as err:
        build(tmp)
    return err.value


def style_of(text: str) -> str:
    return re.search(r"<style>(.*?)</style>", text, re.S).group(1)


# ----------------------------------------------------------------------------------------------------- the four kinds

@pytest.mark.parametrize("kind", ["line", "step", "points"])
def test_a_numeric_chart_is_well_formed_with_title_description_legend_and_caption(tmp_path, kind):
    tree(tmp_path, [chart(chart_kind=kind)])
    text = build(tmp_path)["c1"]
    root = ET.fromstring(text)
    assert root.tag == f"{SVG}svg" and root.get("role") == "img"
    assert root.find(f"{SVG}title").text == "A fixture chart"
    assert "A chart of a fixture series." in root.find(f"{SVG}desc").text
    texts = [t.text for t in root.iter(f"{SVG}text")]
    assert "rows" in texts and "x axis" in texts and "y axis" in texts and "A fixture chart" in texts
    digest = GEN.hashlib.sha256((tmp_path / DOC_REL).read_bytes()).hexdigest()[:12]
    assert f"Source: {DOC_REL}, sha256 {digest}" in texts, texts


def test_a_bar_chart_draws_one_rect_per_value_with_category_labels(tmp_path):
    fig = chart(chart_kind="bar", series=[{"label": "counts", "document": DOC_REL, "x": "/names", "y": "/counts"}], x={"label": "grade"})
    tree(tmp_path, [fig])
    root = ET.fromstring(build(tmp_path)["c1"])
    bars = [r for r in root.iter(f"{SVG}rect") if (r.get("class") or "").startswith("fs")]
    assert len(bars) == 4 + 1  # four values and the legend swatch
    texts = [t.text for t in root.iter(f"{SVG}text")]
    assert all(name in texts for name in DOC["names"])


def test_a_line_chart_breaks_at_a_null_and_the_description_says_so(tmp_path):
    tree(tmp_path, [chart()])
    text = build(tmp_path)["c1"]
    path = re.search(r'<path class="ls0"[^>]* d="([^"]+)"', text).group(1)
    assert path.count("M") == 2, path
    assert "Series 'rows' has 1 missing value (null in the document); its line is broken there." in text


def test_a_step_chart_uses_horizontal_then_vertical_moves(tmp_path):
    tree(tmp_path, [chart(chart_kind="step")])
    path = re.search(r'<path class="ls0"[^>]* d="([^"]+)"', build(tmp_path)["c1"]).group(1)
    assert " H" in path and " V" in path and " L" not in path


def test_two_series_in_one_chart_get_two_classes_and_two_legend_entries(tmp_path):
    fig = chart(series=[{"label": "one", "document": DOC_REL, "x": "/grid", "y": "/tail"},
                        {"label": "two", "document": DOC_REL, "x": "/grid", "y": "/tail"}])
    tree(tmp_path, [fig])
    text = build(tmp_path)["c1"]
    assert 'class="ls0"' in text and 'class="ls1"' in text and ">one<" in text and ">two<" in text
    assert text.count("Source: ") == 1  # one document, one caption line


def test_a_diagonal_reference_shares_one_range_on_both_axes(tmp_path):
    fig = chart(series=[{"label": "p", "document": DOC_REL, "x": "/grid", "y": "/tail"}], diagonal="Perfect")
    tree(tmp_path, [fig])
    text = build(tmp_path)["c1"]
    assert 'class="rf"' in text and ">Perfect<" in text
    yl = re.findall(r'<text class="tk" x="66" [^>]*>([^<]+)<', text)
    xl = re.findall(r'<text class="tk" x="[0-9.]+" y="\d+" text-anchor="middle">([^<]+)<', text)
    assert yl and sorted(yl, key=float) == sorted(xl, key=float)


# ---------------------------------------------------------------------------------------------------- axes and numbers

def test_ticks_of_one_axis_share_one_precision():
    for lo, hi in [(0.0, 1.0), (0.043, 0.081), (0.0, 3101.0), (-2.5, 7.5), (0.0, 0.0012)]:
        a_lo, a_hi, step, dec = GEN.nice_axis(lo, hi)
        labels = [GEN.label_number(v, dec) for v in GEN.tick_values(a_lo, a_hi, step, dec)]
        assert len({len(l.split(".")[1]) if "." in l else 0 for l in labels}) == 1, labels
        assert a_lo <= lo and a_hi >= hi


def test_a_log_axis_uses_decades_and_refuses_a_value_that_is_not_positive(tmp_path):
    fig = chart(series=[{"label": "t", "document": DOC_REL, "x": "/grid", "y": "/tail"}], x={"label": "x", "scale": "log"}, y={"label": "y", "scale": "log"})
    tree(tmp_path, [fig])
    text = build(tmp_path)["c1"]
    assert ">1e1<" in text and ">1e4<" in text and ">1e-3<" in text
    bad = chart(fid="c2", series=[{"label": "r", "document": DOC_REL, "x": "/grid", "y": "/rows/*/x"}], y={"label": "y", "scale": "log"})
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [bad])
    err = fail_of(other)
    assert err.fid == "c2" and "log axis" in err.reason


def test_a_pointer_with_escapes_and_a_wildcard_resolves():
    assert GEN.resolve("f", DOC, "/a~0b/c~1d") == [1.0, 2.0, 3.0, 4.0]
    assert GEN.resolve("f", DOC, "/rows/*/k") == ["a", "b", "c", "d"]
    assert GEN.resolve("f", DOC, "/rows/1/y") == 2.5


# ------------------------------------------------------------------------------------------------------- the failures

@pytest.mark.parametrize("over,needle", [
    ({"series": [{"label": "r", "document": "data/derived/T/none.json", "x": "/grid", "y": "/tail"}]}, "does not exist"),
    ({"series": [{"label": "r", "document": "docs/README.md", "x": "/grid", "y": "/tail"}]}, "not a committed document under data/derived"),
    ({"series": [{"label": "r", "document": DOC_REL, "x": "/grid", "y": "/nowhere"}]}, "does not resolve"),
    ({"series": [{"label": "r", "document": DOC_REL, "x": "/grid", "y": "/names"}]}, "non-numeric value 'g1'"),
    ({"series": [{"label": "r", "document": DOC_REL, "x": "/grid", "y": "/provenance/*"}]}, "is not a list"),
    ({"series": [{"label": "r", "document": DOC_REL, "x": "/grid", "y": "tail"}]}, "must start with"),
    ({"series": [{"label": "r", "document": DOC_REL, "x": "/grid", "y": "/rows/*/y"}, {"label": "s", "document": DOC_REL, "x": "/grid", "y": "/names"}]}, "non-numeric"),
    ({"title": "x" * 71}, "limit is 70"),
    ({"alt": "A line " + chr(0x2014) + " with an em-dash."}, "em-dash"),
    ({"title": "A title " + chr(0x2192) + " with an arrow"}, "an arrow"),
    ({"chart": "pie"}, "chart must be one of"),
])
def test_each_failure_names_the_figure_and_the_reason(tmp_path, over, needle):
    fig = chart(fid="bad-1", **over)
    tree(tmp_path, [fig])
    err = fail_of(tmp_path)
    assert err.fid == "bad-1" and needle in err.reason, err


def test_series_of_unequal_length_fail_with_both_lengths(tmp_path):
    fig = chart(fid="len-1", series=[{"label": "r", "document": DOC_REL, "x": "/grid", "y": "/counts"}])
    tree(tmp_path, [fig], {**DOC, "counts": [1.0, 2.0, 3.0]})
    err = fail_of(tmp_path)
    assert err.fid == "len-1" and "unequal length" in err.reason and "x has 4 values and y has 3" in err.reason


def test_an_all_null_series_and_a_scalar_pointer_fail(tmp_path):
    doc = {**DOC, "nulls": [None, None]}
    tree(tmp_path, [chart(fid="n1", series=[{"label": "r", "document": DOC_REL, "x": "/nulls", "y": "/nulls"}])], doc)
    assert "no value to draw" in fail_of(tmp_path).reason
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [chart(fid="n2", series=[{"label": "r", "document": DOC_REL, "x": "/grid", "y": "/rows/1/y"}])])
    assert "non-empty list of numbers" in fail_of(other).reason


def test_a_boolean_a_string_and_a_non_finite_number_are_not_numbers(tmp_path):
    for i, bad in enumerate((True, "NaN", float("inf"))):
        sub = tmp_path / f"s{i}"
        sub.mkdir()
        tree(sub, [chart(series=[{"label": "r", "document": DOC_REL, "x": "/grid", "y": "/tail"}])], {**DOC, "tail": [1.0, bad, 0.5, 0.2]})
        assert "non-numeric" in fail_of(sub).reason, bad


def test_a_failing_figure_writes_nothing(tmp_path, capsys):
    tree(tmp_path, [chart(fid="ok-1"), chart(fid="bad-2", series=[{"label": "r", "document": DOC_REL, "x": "/grid", "y": "/nowhere"}])])
    code = GEN.main(["--root", str(tmp_path)])
    assert code == 1
    assert "bad-2" in capsys.readouterr().err
    assert list((tmp_path / "docs/figures").glob("*.svg")) == []


def test_a_document_of_a_barred_licence_class_is_refused_and_derived_only_needs_a_reason(tmp_path):
    for cls in ("link-only", "unusable"):
        doc = {**DOC, "provenance": {"licence_classes": {"src": cls}}}
        sub = tmp_path / cls
        sub.mkdir()
        tree(sub, [chart(fid="lic-1")], doc)
        err = fail_of(sub)
        assert err.fid == "lic-1" and cls in err.reason and "stay out of the repository" in err.reason
    doc = {**DOC, "provenance": {"licence_classes": {"src": "derived-only"}}}
    a = tmp_path / "d1"
    a.mkdir()
    tree(a, [chart(fid="lic-2")], doc)
    assert "derived_only" in fail_of(a).reason
    b = tmp_path / "d2"
    b.mkdir()
    tree(b, [chart(fid="lic-3", derived_only="aggregate results of 12 grades, reviewed for E16-0")], doc)
    assert "lic-3" in build(b)


def test_the_specification_itself_is_checked(tmp_path):
    tree(tmp_path, [chart(), chart()])
    assert "appears twice" in fail_of(tmp_path).reason
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [chart(fid="Bad Id")])
    assert "lowercase" in fail_of(other).reason


# ------------------------------------------------------------------------------- bytes, themes, colours and variables

def every_figure(tmp: Path) -> dict[str, str]:
    figs = [chart(fid=f"ch-{k}", chart_kind=k) if k != "bar" else
            chart(fid="ch-bar", chart_kind="bar", series=[{"label": "c", "document": DOC_REL, "x": "/names", "y": "/counts"}])
            for k in ("line", "step", "bar", "points")]
    figs.append({"id": "arch-1", "kind": "architecture", "source": "frontend/src/architecture/01-x.svg", "title": "A converted drawing", "alt": "A drawing with one box."})
    tree(tmp, figs)
    return build(tmp)


def test_two_builds_give_the_same_bytes_and_the_text_is_clean(tmp_path):
    first = every_figure(tmp_path)
    second = build(tmp_path)
    assert first == second
    for fid, text in first.items():
        data = text.encode("utf-8")
        assert b"\r" not in data and data.endswith(b"\n") and not data.endswith(b"\n\n"), fid
        assert all(line == line.rstrip() for line in text.splitlines()), fid
        assert not any(ord(c) == 0x2014 or 0x2190 <= ord(c) <= 0x21FF or ord(c) < 0x09 or 0x0B <= ord(c) <= 0x1F for c in text), fid
        ET.fromstring(text)


def test_every_figure_has_the_light_block_and_one_dark_block_and_no_colour_outside(tmp_path):
    palette = json.loads(PALETTE.read_text(encoding="utf-8"))
    allowed = {v.lower() for mode in ("light", "dark") for v in palette[mode].values()}
    for fid, text in every_figure(tmp_path).items():
        style = style_of(text)
        assert style.count("@media (prefers-color-scheme: dark)") == 1, fid
        light, dark = style.split("@media (prefers-color-scheme: dark)")
        assert re.search(r"#[0-9a-fA-F]{6}", light) and re.search(r"#[0-9a-fA-F]{6}", dark), fid
        outside = text.replace(style, "")
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b|rgb\(|hsl\(", outside), (fid, outside[:200])
        assert {c.lower() for c in re.findall(r"#[0-9a-fA-F]{6}", style)} <= allowed, fid
        assert "var(" not in text and "--color-" not in text and "--font-" not in text, fid
        assert "font-family" in style and "<font" not in text and "@font-face" not in text, fid


def test_every_figure_paints_its_own_background_first_in_both_themes(tmp_path):
    for fid, text in every_figure(tmp_path).items():
        root = ET.fromstring(text)
        hidden = {"title", "desc", "style", "defs", "clipPath"}
        first = next(c for c in root if c.tag.split("}")[-1] not in hidden)
        vb = [float(v) for v in root.get("viewBox").split()]
        assert first.tag == f"{SVG}rect" and first.get("class") == "bg", fid
        assert float(first.get("x")) <= 1 and float(first.get("width")) >= vb[2] - 2 and float(first.get("height")) >= vb[3] - 2, fid
        assert first.get("rx") == "6", fid
        light, dark = style_of(text).split("@media (prefers-color-scheme: dark)")
        assert re.search(r"\.bg\s*\{[^}]*fill: #", light) and re.search(r"\.bg\s*\{[^}]*fill: #", dark), fid


def test_the_dark_block_changes_only_colours_and_the_two_themes_differ(tmp_path):
    text = every_figure(tmp_path)["ch-line"]
    light, dark = style_of(text).split("@media (prefers-color-scheme: dark)")
    assert ".tt { fill: #1f2328; }" in light and ".tt { fill: #c9d1d9; }" in dark
    assert "font-size" not in dark and "stroke-width" not in dark


# --------------------------------------------------------------------------------------------------- architecture kind

def test_an_architecture_drawing_keeps_english_drops_spanish_and_embeds_the_palette(tmp_path):
    text = every_figure(tmp_path)["arch-1"]
    root = ET.fromstring(text)
    texts = [t.text for t in root.iter(f"{SVG}text")]
    assert texts == ["Offline lane"] and "Carril" not in text and "l-es" not in text and "l-en" not in text
    light, dark = style_of(text).split("@media (prefers-color-scheme: dark)")
    assert ".arch-svg .bx { fill: #f0f3f6; stroke: #d0d7de; stroke-width: 1; }" in light
    assert ".arch-svg .bx { fill: #1c2230; stroke: #30363d; }" in dark
    assert "ui-sans-serif" in light and "ui-sans-serif" not in dark
    assert root.find(f"{SVG}title").text == "A converted drawing" and root.get("height") == "100"
    assert root.find(f"{SVG}defs/{SVG}marker") is not None and 'aria-label="' not in text


def test_the_five_architecture_drawings_of_the_app_convert():
    palette = ROOT / "scripts" / "doc_figures_palette.json"
    pal = GEN.load_palette(palette)
    for src in sorted((ROOT / "frontend/src/architecture").glob("*.svg")):
        original = ET.parse(src).getroot()
        english = [t.text for t in original.iter(f"{SVG}text") if "l-es" not in (t.get("class") or "").split()]
        fig = {"id": src.stem, "kind": "architecture", "source": f"frontend/src/architecture/{src.name}", "title": "T", "alt": "A."}
        text, _ = GEN.convert_architecture(fig, ROOT, pal)
        converted = ET.fromstring(text)
        assert [t.text for t in converted.iter(f"{SVG}text")] == english, src.name
        assert "var(" not in text and "l-es" not in text, src.name
        outside = text.replace(style_of(text), "")
        assert not re.search(r"#[0-9a-fA-F]{3,8}\b", outside), src.name


# ------------------------------------------------------------------------------------------------------------- --check

def test_check_passes_after_a_write_and_fails_on_a_stale_missing_or_unlisted_figure(tmp_path, capsys):
    tree(tmp_path, [chart(fid="ck-1")])
    root = ["--root", str(tmp_path)]
    assert GEN.main(["--check", *root]) == 1  # not written yet: missing
    assert "ck-1.svg: missing" in capsys.readouterr().out
    assert GEN.main(root) == 0
    assert GEN.main(["--check", *root]) == 0
    out = tmp_path / "docs/figures/ck-1.svg"
    original = out.read_bytes()
    # a re-baked document: one value changes, the committed figure is stale
    doc = json.loads((tmp_path / DOC_REL).read_text(encoding="utf-8"))
    doc["rows"][1]["y"] = 3.5
    (tmp_path / DOC_REL).write_text(json.dumps(doc), encoding="utf-8")
    assert GEN.main(["--check", *root]) == 1
    assert "ck-1.svg: differs" in capsys.readouterr().out
    assert out.read_bytes() == original  # --check never writes
    assert GEN.main(root) == 0 and out.read_bytes() != original
    # one byte of the committed figure edited by hand
    out.write_bytes(out.read_bytes().replace(b"A fixture chart", b"A fixture chart "))
    assert GEN.main(["--check", *root]) == 1
    assert GEN.main(root) == 0
    (tmp_path / "docs/figures/orphan.svg").write_text("<svg/>\n", encoding="utf-8")
    assert GEN.main(["--check", *root]) == 1
    assert "orphan.svg: not in the specification" in capsys.readouterr().out


def test_the_hash_of_a_document_ignores_crlf(tmp_path):
    tree(tmp_path, [chart(fid="h-1")])
    lf_bytes = json.dumps(DOC, indent=1).encode("utf-8")
    assert b"\r" not in lf_bytes and b"\n" in lf_bytes
    (tmp_path / DOC_REL).write_bytes(lf_bytes)
    lf = build(tmp_path)["h-1"]
    (tmp_path / DOC_REL).write_bytes(lf_bytes.replace(b"\n", b"\r\n"))
    assert build(tmp_path)["h-1"] == lf


def test_the_committed_figures_equal_the_specification_today():
    assert GEN.main(["--check"]) == 0


# ------------------------------------------------------------------------------------------------------------- palette

def test_the_palette_equals_the_installed_shell_when_it_is_present():
    pal = json.loads(PALETTE.read_text(encoding="utf-8"))
    pkg = ROOT / "frontend/node_modules/@fasl-work/caos-app-shell"
    if not (pkg / "styles.css").is_file():
        pytest.skip("frontend/node_modules is absent: run npm ci in frontend/ to compare the palette with the installed shell")
    css = (pkg / "styles.css").read_text(encoding="utf-8")
    version = json.loads((pkg / "package.json").read_text(encoding="utf-8"))["version"]
    assert pal["shell"]["version"] == version

    def tokens(block: str) -> dict[str, str]:
        return {m.group(1): m.group(2).lower() for m in re.finditer(r"--color-([a-z0-9-]+):\s*(#[0-9a-fA-F]{6});", block)}

    dark = re.search(r':root,\s*\[data-theme="dark"\]\s*\{(.*?)\}', css, re.S).group(1)
    light = re.search(r'\[data-theme="light"\]\s*\{(.*?)\}', css, re.S).group(1)
    for name, block in (("dark", dark), ("light", light)):
        shell = tokens(block)
        mine = {k: v.lower() for k, v in pal[name].items()}
        assert mine == {k: v for k, v in shell.items() if k in mine}, name
        assert set(mine) == {k for k in shell}, f"the shell {name} theme has tokens the palette lacks"
    for font in ("sans", "mono"):
        assert re.search(rf"--font-{font}:\s*([^;]+);", css).group(1).strip() == pal["fonts"][font]
