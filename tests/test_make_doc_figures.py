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


def node(nid, role, x, y, w, h, *label):
    return {"id": nid, "role": role, "x": x, "y": y, "w": w, "h": h, "label": list(label)}


def diagram(fid="dg-1", **over):
    """A flow on a grid: a step, a decision, a result, a store, a straight edge, a vertical-then-horizontal elbow and a
    horizontal-then-vertical elbow, with edge labels."""
    fig = {
        "id": fid, "kind": "diagram", "title": "A fixture diagram", "alt": "A diagram of a fixture flow.", "height": 380,
        "nodes": [
            node("s1", "step", 20, 50, 200, 44, "Read the input"),
            node("d1", "decision", 20, 118, 200, 60, "Is it valid?"),
            node("r1", "result", 300, 126, 200, 44, "Accept", "write the record"),
            node("st", "store", 20, 218, 200, 44, "The record"),
            node("t2", "step", 560, 200, 140, 44, "Second step"),
            node("t3", "step", 300, 300, 200, 44, "Third step"),
        ],
        "edges": [
            {"from": "s1", "to": "d1", "label": "next"},
            {"from": "d1", "to": "r1", "label": "yes"},
            {"from": "d1", "to": "st", "label": "no"},
            {"from": "r1", "to": "t2", "route": "vh"},
            {"from": "st", "to": "t3", "route": "hv", "label": "then"},
        ],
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
        nonzero = [l for l in labels if l != "0"]      # zero prints "0" whatever the precision of the others
        assert len({len(l.split(".")[1]) if "." in l else 0 for l in nonzero}) == 1, labels
        assert a_lo <= lo and a_hi >= hi


def test_a_log_axis_uses_decades_and_refuses_a_value_that_is_not_positive(tmp_path):
    fig = chart(series=[{"label": "t", "document": DOC_REL, "x": "/grid", "y": "/tail"}], x={"label": "x", "scale": "log"}, y={"label": "y", "scale": "log"})
    tree(tmp_path, [fig])
    text = build(tmp_path)["c1"]
    assert ">10<" in text and ">10000<" in text and ">0.001<" in text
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
    figs.append(diagram())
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


# ---------------------------------------------------------------------------------------- diagram kind (E16-0b, RP-044)

def by_id(fig: dict, nid: str) -> dict:
    return next(n for n in fig["nodes"] if n["id"] == nid)


def test_a_diagram_is_well_formed_with_title_description_every_label_and_every_edge_label(tmp_path):
    tree(tmp_path, [diagram()])
    root = ET.fromstring(build(tmp_path)["dg-1"])
    assert root.tag == f"{SVG}svg" and root.get("role") == "img" and root.get("viewBox") == "0 0 720 380"
    assert root.find(f"{SVG}title").text == "A fixture diagram"
    assert root.find(f"{SVG}desc").text == "A diagram of a fixture flow."
    texts = [t.text for t in root.iter(f"{SVG}text")]
    for want in ("A fixture diagram", "Read the input", "Is it valid?", "Accept", "write the record", "The record", "next", "yes", "no", "then"):
        assert want in texts, (want, texts)


def test_a_diagram_draws_each_role_its_own_shape_and_one_head_per_edge(tmp_path):
    tree(tmp_path, [diagram()])
    root = ET.fromstring(build(tmp_path)["dg-1"])
    by_class: dict[str, list[ET.Element]] = {}
    for el in root.iter():
        for c in (el.get("class") or "").split():
            by_class.setdefault(c, []).append(el)
    assert [e.tag for e in by_class["nd-decision"]] == [f"{SVG}polygon"]
    assert len(by_class["nd-decision"][0].get("points").split()) == 4  # a diamond
    for role in ("step", "result", "store"):
        assert all(e.tag == f"{SVG}rect" for e in by_class[f"nd-{role}"]), role
    assert len(by_class["nd-step"]) == 3 and len(by_class["nd-result"]) == 1 and len(by_class["nd-store"]) == 1
    assert len(by_class["ed"]) == 5 and len(by_class["eh"]) == 5  # five edges, each with a drawn head


def test_a_straight_edge_and_both_elbows_are_drawn_between_the_anchors_of_their_nodes(tmp_path):
    tree(tmp_path, [diagram()])
    text = build(tmp_path)["dg-1"]
    ds = re.findall(r'<path class="ed" d="([^"]+)"', text)
    assert "M120 94 L120 118" in ds  # s1 bottom centre to d1 top centre
    assert "M220 148 L300 148" in ds  # d1 right vertex to r1 left side
    assert "M400 170 L400 222 L560 222" in ds  # vertical first, then horizontal into the left side of t2
    assert "M220 240 L400 240 L400 300" in ds  # horizontal first, then vertical into the top of t3


def test_a_diagram_with_sources_prints_one_caption_line_per_source(tmp_path):
    tree(tmp_path, [diagram(sources=["scripts/doc_figures_palette.json"])])
    texts = [t.text for t in ET.fromstring(build(tmp_path)["dg-1"]).iter(f"{SVG}text")]
    assert "Source: scripts/doc_figures_palette.json" in texts


def test_two_diagram_builds_give_the_same_bytes(tmp_path):
    tree(tmp_path, [diagram()])
    first = build(tmp_path)["dg-1"]
    assert first == build(tmp_path)["dg-1"]
    assert first.endswith("</svg>\n") and "\r" not in first


def moved(nid, **kw):
    def fn(fig):
        by_id(fig, nid).update(kw)
    return fn


def relabel(nid, label):
    return moved(nid, label=label)


def edge0(**kw):
    def fn(fig):
        fig["edges"][0].update(kw)
    return fn


def add_edge(**e):
    def fn(fig):
        fig["edges"].append(e)
    return fn


LONG = "A label far too long for its box"
REFUSALS = [
    (moved("d1", role="oval"), "role 'oval'", "d1"),
    (moved("r1", x=600), "outside the canvas", "r1"),
    (moved("r1", y=360), "outside the canvas", "r1"),
    (moved("s1", y=10), "title", "s1"),
    (moved("r1", x=100, y=130), "overlaps", "r1"),
    (moved("t3", w=0), "w must be", "t3"),
    (moved("t3", w=200.5), "w must be", "t3"),
    (moved("t3", id="s1"), "appears twice", "s1"),
    (moved("t3", id="Bad Id"), "node id", "Bad Id"),
    (relabel("s1", [LONG]), "does not fit", "s1"),
    (relabel("d1", ["Is this value a valid one?"]), "does not fit", "d1"),
    (relabel("r1", ["one", "two", "three", "four"]), "does not fit", "r1"),
    (relabel("s1", []), "label is missing", "s1"),
    (relabel("s1", [""]), "label is missing", "s1"),
    (relabel("s1", "a string"), "label is missing", "s1"),
    (relabel("s1", ["Next " + chr(0x2192) + " step"]), "an arrow", "s1"),
    (relabel("s1", ["Dash " + chr(0x2014) + " here"]), "em-dash", "s1"),
    (edge0(to="nowhere"), "unknown node 'nowhere'", "nowhere"),
    (edge0(**{"from": "nowhere"}), "unknown node 'nowhere'", "nowhere"),
    (edge0(route="arc"), "route", "s1"),
    (edge0(label=LONG * 3), "label", "s1"),
    (edge0(label=""), "label is missing", "s1"),
    (edge0(to="r1"), "not straight", "r1"),
    (add_edge(**{"from": "s1", "to": "st"}), "goes through the node d1", "d1"),
    (add_edge(**{"from": "s1", "to": "s1"}), "itself", "s1"),
    (add_edge(**{"from": "s1", "to": "d1", "label": "again"}), "twice", "d1"),
    (add_edge(**{"from": "r1", "to": "d1", "route": "hv"}), "elbow", "d1"),
    (moved("d1", y=102), "too short", "d1"),
    ({"height": 200}, "outside the canvas", "st"),
    ({"height": 5000}, "height", "dg-1"),
    ({"nodes": []}, "nodes", "dg-1"),
    ({"edges": "x"}, "edges", "dg-1"),
    ({"sources": ["docs/nowhere.py"]}, "does not exist", "docs/nowhere.py"),
    ({"sources": ["../escape.py"]}, "repository", "../escape.py"),
]


@pytest.mark.parametrize("change,needle,named", REFUSALS)
def test_a_diagram_that_cannot_be_drawn_names_the_figure_the_node_and_the_reason_and_writes_nothing(tmp_path, change, needle, named, capsys):
    fig = diagram()
    if callable(change):
        change(fig)
    else:
        fig.update(change)
    tree(tmp_path, [fig])
    err = fail_of(tmp_path)
    assert err.fid == "dg-1" and needle in err.reason and named in str(err), err
    assert GEN.main(["--root", str(tmp_path)]) == 1
    assert not list((tmp_path / "docs/figures").glob("*.svg"))
    assert "nothing was written" in capsys.readouterr().out


def test_the_control_of_the_refusals_is_a_valid_diagram(tmp_path):
    tree(tmp_path, [diagram()])
    assert "dg-1" in build(tmp_path)


def test_a_diagram_label_that_just_fits_is_drawn_and_one_character_more_is_refused(tmp_path):
    # a step box of width 200 holds (200 - 12) / (12 * 0.6) = 26 characters
    fits = diagram()
    by_id(fits, "s1")["label"] = ["x" * 26]
    tree(tmp_path, [fits])
    assert "dg-1" in build(tmp_path)
    over = diagram()
    by_id(over, "s1")["label"] = ["x" * 27]
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [over])
    assert "s1" in fail_of(other).reason


def test_the_existing_kinds_are_unchanged_by_the_third_kind(tmp_path):
    figs = [chart(), {"id": "arch-1", "kind": "architecture", "source": "frontend/src/architecture/01-x.svg", "title": "T", "alt": "A."}]
    tree(tmp_path, figs)
    alone = build(tmp_path)
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [*figs, diagram()])
    assert {k: v for k, v in build(other).items() if k != "dg-1"} == alone
    assert GEN.main(["--check"]) == 0  # the committed figures (every kind) still equal what the specification gives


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


# ------------------------------------------------------------------- selectors and kinds (E16-0c, BL-131, ADR-0056)

DOC2_REL = "data/derived/T/doc2.json"
DOC2 = {"provenance": {"licence_classes": {"uci-taiwan": "mirror-allowed"}}, "total": 7.5, "none": None, "list": [1.0, 2.0]}


def add_doc(tmp: Path, rel: str, doc: object) -> None:
    path = tmp / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc), encoding="utf-8")


def each_bar(fid="e1", **over):
    fig = chart(fid=fid, chart_kind="bar", x={"label": "model"}, series=[{"label": "loss", "each": [
        {"document": DOC_REL, "x": "Model A", "y": "/rows/1/y"},
        {"document": DOC2_REL, "x": "Model B", "y": "/total"}]}])
    fig.update(over)
    return fig


def test_each_draws_one_value_from_each_of_several_documents_with_a_caption_and_a_licence_check_per_document(tmp_path):
    tree(tmp_path, [each_bar()])
    add_doc(tmp_path, DOC2_REL, DOC2)
    text = build(tmp_path)["e1"]
    root = ET.fromstring(text)
    texts = [t.text for t in root.iter(f"{SVG}text")]
    assert "Model A" in texts and "Model B" in texts
    bars = [r for r in root.iter(f"{SVG}rect") if (r.get("class") or "") == "fs0"]
    assert len(bars) == 2 + 1  # two values and the legend swatch
    for rel in (DOC_REL, DOC2_REL):
        digest = GEN.hashlib.sha256((tmp_path / rel).read_bytes()).hexdigest()[:12]
        assert f"Source: {rel}, sha256 {digest}" in texts, texts
    assert build(tmp_path)["e1"] == text


def test_each_refuses_a_document_of_a_barred_licence_class_and_a_missing_one(tmp_path):
    tree(tmp_path, [each_bar()])
    add_doc(tmp_path, DOC2_REL, {**DOC2, "provenance": {"licence_classes": {"s": "link-only"}}})
    err = fail_of(tmp_path)
    assert err.fid == "e1" and "link-only" in err.reason and DOC2_REL in err.reason
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [each_bar()])
    assert "does not exist" in fail_of(other).reason and DOC2_REL in fail_of(other).reason


@pytest.mark.parametrize("series,needle", [
    ({"label": "m", "document": DOC_REL, "x": "/names", "y": "/counts", "each": [{"document": DOC_REL, "x": "A", "y": "/total"}]}, "mixes 'each'"),
    ({"label": "m", "each": []}, "non-empty list"),
    ({"label": "m", "each": [{"document": DOC_REL, "x": 3, "y": "/total"}]}, "category"),
    ({"label": "m", "each": [{"document": DOC_REL, "x": "A", "y": "/list/*"}]}, "one number"),
    ({"label": "m", "each": [{"document": DOC_REL, "x": "A", "y": "/names/0"}]}, "non-numeric"),
    ({"label": "m", "each": [{"document": DOC_REL, "x": "A", "y": "/total"}, {"document": DOC_REL, "x": "A", "y": "/total"}]}, "duplicate"),
])
def test_each_failures_name_the_figure_and_the_reason(tmp_path, series, needle):
    doc = {**DOC, "total": 2.0, "list": [1.0]}
    tree(tmp_path, [each_bar(fid="e2", series=[series])], doc)
    err = fail_of(tmp_path)
    assert err.fid == "e2" and needle in err.reason, err


def test_each_with_a_null_value_leaves_no_bar_and_says_so(tmp_path):
    doc = {**DOC, "total": 2.0}
    tree(tmp_path, [each_bar(series=[{"label": "m", "each": [{"document": DOC_REL, "x": "A", "y": "/total"}, {"document": DOC_REL, "x": "B", "y": "/rows/2/y"}]}])], doc)
    text = build(tmp_path)["e1"]
    assert "Series 'm' has 1 missing value (null in the document); no bar is drawn there." in text


SEL = {"provenance": {"licence_classes": {}}, "rungs": [
    {"rung": "P1", "bucket": 1, "fit": {"kind": "a"}, "v": 1.0, "x": 0.0},
    {"rung": "P4", "bucket": 3, "fit": {"kind": "b"}, "v": 2.0, "x": 1.0},
    {"rung": "P4", "bucket": 3.0, "fit": {"kind": "a"}, "v": 3.0, "x": 2.0},
    {"rung": "P4", "bucket": 4, "fit": {"kind": "a"}, "v": 4.0, "x": 3.0},
    {"other": 1}, {"rung": "a/b", "bucket": 9, "fit": {"kind": "c"}, "v": 5.0, "x": 4.0}]}


@pytest.mark.parametrize("pointer,expected", [
    ("/rungs/*[rung=P4]/v", [2.0, 3.0, 4.0]),
    ("/rungs/*[rung=P4][bucket=3]/v", [2.0, 3.0]),        # a number equals its number: 3 and 3.0
    ("/rungs/*[fit.kind=a]/v", [1.0, 3.0, 4.0]),           # a nested path with dots
    ("/rungs/*[rung=P4][fit.kind=a][bucket=4]/v", [4.0]),
    ("/rungs/*[bucket=3.0]/v", [2.0, 3.0]),
    ("/rungs/*[rung=a~1b]/v", [5.0]),                      # a pointer escape inside a value
])
def test_a_selector_maps_over_the_matching_items_only_in_document_order(pointer, expected):
    assert GEN.resolve("f", SEL, pointer) == expected


@pytest.mark.parametrize("pointer,needle", [
    ("/rungs/*[rung=P9]/v", "matches no item"),
    ("/rungs/*[rong=P4]/v", "matches no item"),            # a typo in the field is an empty selection, never a silent one
    ("/rungs/*[bucket=three]/v", "matches no item"),
    ("/rungs/*[rung=P4/v", "malformed selector"),
    ("/rungs/*[rung]/v", "malformed selector"),
    ("/rungs/*[]/v", "malformed selector"),
    ("/rungs/x*[rung=P4]/v", "does not resolve"),
])
def test_a_selector_that_matches_nothing_or_is_malformed_fails_naming_the_filter(pointer, needle):
    with pytest.raises(GEN.FigureError) as err:
        GEN.resolve("f1", SEL, pointer)
    assert err.value.fid == "f1" and needle in err.value.reason, err.value.reason
    assert pointer in err.value.reason


def test_a_selector_fed_chart_draws_the_subset_and_x_and_y_must_carry_the_same_selection(tmp_path):
    fig = chart(chart_kind="line", series=[{"label": "P4", "document": DOC_REL, "x": "/rungs/*[rung=P4]/x", "y": "/rungs/*[rung=P4]/v"}])
    tree(tmp_path, [fig], SEL)
    text = build(tmp_path)["c1"]
    path = re.search(r'<path class="ls0"[^>]* d="([^"]+)"', text).group(1)
    assert path.count("L") == 2 and text.count("<circle") == 3
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [chart(fid="c2", series=[{"label": "P4", "document": DOC_REL, "x": "/rungs/*[rung=P4]/x", "y": "/rungs/*[rung=P1]/v"}])], SEL)
    err = fail_of(other)
    assert err.fid == "c2" and "x has 3 values and y has 1" in err.reason


NULLS = {"provenance": {"licence_classes": {}}, "names": ["a", "b", "c", "d"], "xs": [0.0, 1.0, 2.0, 3.0],
         "rows": [{"v": 1.0, "fit": {"v": 1.5}}, None, {"v": 3.0, "fit": None}, {"v": 4.0, "fit": {"v": 4.5}}]}


def test_a_null_item_or_a_null_inside_an_item_is_a_null_value_but_a_missing_key_stays_a_failure():
    assert GEN.resolve("f", NULLS, "/rows/*/v") == [1.0, None, 3.0, 4.0]
    assert GEN.resolve("f", NULLS, "/rows/*/fit/v") == [1.5, None, None, 4.5]
    with pytest.raises(GEN.FigureError) as err:
        GEN.resolve("f", NULLS, "/rows/*/nowhere")
    assert "no key 'nowhere'" in err.value.reason
    with pytest.raises(GEN.FigureError):  # a null outside any '*' is still a pointer that does not resolve
        GEN.resolve("f", NULLS, "/rows/1/v")


def test_a_null_item_breaks_a_line_and_leaves_no_bar_and_the_description_counts_them(tmp_path):
    line = chart(fid="n1", series=[{"label": "r", "document": DOC_REL, "x": "/xs", "y": "/rows/*/fit/v"}])
    bar = chart(fid="n2", chart_kind="bar", series=[{"label": "r", "document": DOC_REL, "x": "/names", "y": "/rows/*/v"}])
    tree(tmp_path, [line, bar], NULLS)
    built = build(tmp_path)
    assert "Series 'r' has 2 missing values (null in the document); its line is broken there." in built["n1"]
    assert "Series 'r' has 1 missing value (null in the document); no bar is drawn there." in built["n2"]
    bars = re.findall(r'<rect class="fs0" x="[^"]+" y="[^"]+" width="[^"]+" height="[^"]+"/>', built["n2"])
    assert len(bars) == 3 + 1  # three bars and the legend swatch


# ---- capability 4: every category is labelled; wrap, then rotate, then fail

def cat_chart(names, fid="l1", **over):
    doc = {"provenance": {"licence_classes": {}}, "names": names, "vals": [float(i + 1) for i in range(len(names))]}
    fig = chart(fid=fid, chart_kind="bar", x={"label": "category"}, series=[{"label": "v", "document": DOC_REL, "x": "/names", "y": "/vals"}])
    fig.update(over)
    return fig, doc


def category_labels(text: str) -> list[ET.Element]:
    """The category labels of a bar chart: the tick texts below the plot (its bottom is at y 350; the y axis labels sit at x 66)."""
    root = ET.fromstring(text)
    out = []
    for t in root.iter(f"{SVG}text"):
        y = t.get("y") or next(iter(t)).get("y")
        if t.get("class") == "tk" and float(y) > 350 and float(t.get("x") or next(iter(t)).get("x")) > 70:
            out.append(t)
    return out


def label_text(el: ET.Element) -> str:
    return " ".join(part.strip() for part in el.itertext() if part.strip())


def svg_height(text: str) -> int:
    return int(re.search(r'viewBox="0 0 \d+ (\d+)"', text).group(1))


def test_labels_that_fit_on_one_line_are_one_plain_text_each_and_nothing_else_changes(tmp_path):
    fig, doc = cat_chart(["Alpha", "Beta", "Gamma", "Delta"])
    tree(tmp_path, [fig], doc)
    text = build(tmp_path)["l1"]
    labels = category_labels(text)
    assert [label_text(t) for t in labels] == ["Alpha", "Beta", "Gamma", "Delta"]
    assert all(t.get("text-anchor") == "middle" and t.get("transform") is None and len(t) == 0 for t in labels)
    assert 'y="388"' in text and svg_height(text) == 454   # the x title at the plot bottom + 38, as before the rule


@pytest.mark.parametrize("fid", ["c10-var-by-rung-credit-cards", "c01-grades-holdout"])
def test_a_committed_figure_whose_labels_fit_keeps_its_bytes(fid):
    built = GEN.build_all(ROOT, ROOT / "docs/figures/figures.json", PALETTE, [fid])
    assert built[fid].encode("utf-8") == (ROOT / "docs/figures" / f"{fid}.svg").read_bytes()


def test_labels_that_do_not_fit_wrap_on_spaces_into_at_most_three_lines_and_none_is_dropped(tmp_path):
    names = ["Gaussian copula one factor", "Student-t copula", "Credit risk plus model", "Large homogeneous portfolio", "Granularity adjustment", "Importance sampling run"]
    fig, doc = cat_chart(names)
    tree(tmp_path, [fig], doc)
    text = build(tmp_path)["l1"]
    labels = category_labels(text)
    assert [label_text(t) for t in labels] == names
    assert all(t.get("transform") is None and 2 <= len(t) <= 3 for t in labels), [len(t) for t in labels]
    assert all(len(t) >= 2 for t in labels) and max(len(t) for t in labels) <= 3
    flat, flat_doc = cat_chart(["Alpha", "Beta"])
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [flat], flat_doc)
    assert svg_height(text) > svg_height(build(other)["l1"])        # the margin below the plot holds the extra lines
    assert build(tmp_path)["l1"] == text


def test_labels_that_still_do_not_fit_are_all_rotated_by_one_angle_with_the_anchor_at_the_end(tmp_path):
    names = [f"Observation-{i:02d}-long" for i in range(14)]
    fig, doc = cat_chart(names)
    tree(tmp_path, [fig], doc)
    text = build(tmp_path)["l1"]
    labels = category_labels(text)
    assert [label_text(t) for t in labels] == names
    angles = {re.match(r"rotate\((-?\d+)", t.get("transform")).group(1) for t in labels}
    assert len(angles) == 1 and all(t.get("text-anchor") == "end" for t in labels)
    root = ET.fromstring(text)
    xs = [float(t.get("x")) for t in labels]
    assert xs == sorted(xs) and min(xs) - 20 * 0.7 > 0
    # the figure grows by the room the rotated labels need: the x title and the legend lie below the longest label
    title = next(t for t in root.iter(f"{SVG}text") if label_text(t) == "category")
    assert float(title.get("y")) > 350 + len(names[0]) * 11 * 0.6 * 0.7


@pytest.mark.parametrize("names,needle", [
    ([f"A-label-of-very-many-characters-{i}-extends-far-beyond-the-margin" for i in range(14)], "A-label-of-very-many"),
    ([f"c{i}" for i in range(60)], "c0"),
])
def test_a_label_that_cannot_fit_even_rotated_fails_naming_it_and_nothing_is_drawn(tmp_path, names, needle):
    fig, doc = cat_chart(names, fid="l2")
    tree(tmp_path, [fig], doc)
    err = fail_of(tmp_path)
    assert err.fid == "l2" and needle in err.reason and "does not fit" in err.reason, err


# ---- capability 5: reference lines

def ref_lines(text: str) -> list[ET.Element]:
    return [e for e in ET.fromstring(text).iter(f"{SVG}line") if e.get("class") == "rf"]


def test_a_reference_line_is_dashed_across_the_plot_and_named_in_the_legend_on_every_chart_kind(tmp_path):
    figs = [
        chart(fid="r-line", refs=[{"axis": "y", "value": 2.0, "label": "Target"}, {"axis": "x", "value": 1.5, "label": "Cutoff"}]),
        chart(fid="r-bar", chart_kind="bar", series=[{"label": "c", "document": DOC_REL, "x": "/names", "y": "/counts"}], refs=[{"axis": "y", "value": 6.0, "label": "Limit"}]),
        chart(fid="r-pts", chart_kind="points", refs=[{"axis": "y", "value": 3.0, "label": "Level"}]),
        chart(fid="r-step", chart_kind="step", refs=[{"axis": "x", "value": 2.0, "label": "Break"}]),
    ]
    tree(tmp_path, figs)
    built = build(tmp_path)
    for fid, labels in (("r-line", ["Target", "Cutoff"]), ("r-bar", ["Limit"]), ("r-pts", ["Level"]), ("r-step", ["Break"])):
        root = ET.fromstring(built[fid])
        texts = [t.text for t in root.iter(f"{SVG}text")]
        assert all(lab in texts for lab in labels), fid
        # one dashed line per reference in the plot, one in the legend
        assert len([e for e in root.iter() if e.get("class") == "rf"]) == 2 * len(labels), fid
    vertical = [e for e in ref_lines(built["r-line"]) if e.get("x1") == e.get("x2")]
    horizontal = [e for e in ref_lines(built["r-line"]) if e.get("y1") == e.get("y2") and float(e.get("x2")) - float(e.get("x1")) > 100]
    assert len(vertical) == 1 and len(horizontal) == 1 and float(horizontal[0].get("x2")) - float(horizontal[0].get("x1")) == 622
    assert build(tmp_path) == built


def test_a_reference_value_outside_the_axis_grows_the_axis_even_when_the_specification_fixes_it(tmp_path):
    fig = chart(fid="r-out", refs=[{"axis": "y", "value": 40.0, "label": "High"}], y={"label": "y axis", "min": 0, "max": 5})
    tree(tmp_path, [fig])
    text = build(tmp_path)["r-out"]
    ticks = [t.text for t in ET.fromstring(text).iter(f"{SVG}text") if t.get("class") == "tk" and t.get("x") == "66"]
    assert float(ticks[-1]) >= 40.0, ticks


def test_a_reference_value_may_be_read_from_a_document_with_its_caption_and_licence_check(tmp_path):
    tree(tmp_path, [chart(fid="r-doc", refs=[{"axis": "y", "value": {"document": DOC2_REL, "pointer": "/total"}, "label": "Documented"}])])
    add_doc(tmp_path, DOC2_REL, DOC2)
    text = build(tmp_path)["r-doc"]
    digest = GEN.hashlib.sha256((tmp_path / DOC2_REL).read_bytes()).hexdigest()[:12]
    assert f"Source: {DOC2_REL}, sha256 {digest}" in text and "Documented" in text
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [chart(fid="r-doc", refs=[{"axis": "y", "value": {"document": DOC2_REL, "pointer": "/total"}, "label": "Documented"}])])
    add_doc(other, DOC2_REL, {**DOC2, "provenance": {"licence_classes": {"s": "unusable"}}})
    assert "unusable" in fail_of(other).reason


@pytest.mark.parametrize("over,needle", [
    ({"refs": [{"axis": "z", "value": 1.0, "label": "L"}]}, "axis must be"),
    ({"refs": [{"axis": "y", "value": "1", "label": "L"}]}, "a number or"),
    ({"refs": [{"axis": "y", "value": 1.0}]}, "label"),
    ({"refs": [{"axis": "y", "value": {"document": DOC2_REL, "pointer": "/none"}, "label": "L"}]}, "null"),
    ({"refs": [{"axis": "y", "value": 1.0, "label": "L"}] * 2}, "twice"),
    ({"refs": "y=1"}, "list of"),
    ({"refs": [{"axis": "y", "value": 1.0, "label": "L"}], "diagonal": "Perfect"}, "diagonal"),
    ({"chart": "bar", "series": [{"label": "c", "document": DOC_REL, "x": "/names", "y": "/counts"}], "refs": [{"axis": "x", "value": 1.0, "label": "L"}]}, "categories on x"),
    ({"y": {"label": "y", "scale": "log"}, "series": [{"label": "t", "document": DOC_REL, "x": "/grid", "y": "/tail"}], "refs": [{"axis": "y", "value": 0.0, "label": "L"}]}, "log axis"),
    ({"x": {"label": "x", "scale": "log"}, "series": [{"label": "t", "document": DOC_REL, "x": "/grid", "y": "/tail"}], "refs": [{"axis": "x", "value": -1.0, "label": "L"}]}, "log axis"),
])
def test_a_bad_reference_fails_naming_the_figure_and_the_reason(tmp_path, over, needle):
    tree(tmp_path, [chart(fid="r-bad", **over)])
    add_doc(tmp_path, DOC2_REL, DOC2)
    err = fail_of(tmp_path)
    assert err.fid == "r-bad" and needle in err.reason, err


def test_several_reference_lines_differ_in_pattern_so_the_legend_tells_them_apart(tmp_path):
    refs = [{"axis": "y", "value": float(v), "label": f"Level {v}"} for v in (1, 2, 3)]
    tree(tmp_path, [chart(fid="r-many", refs=refs)])
    lines = ref_lines(build(tmp_path)["r-many"])
    patterns = [e.get("style") for e in lines[:3]]
    assert len(set(patterns)) == 3, patterns
    assert [e.get("style") for e in lines[3:]] == patterns   # the legend repeats the pattern of its line


# ---- capability 6: intervals

IDOC = {"provenance": {"licence_classes": {}}, "names": ["a", "b", "c", "d"], "xs": [0.0, 1.0, 2.0, 3.0],
        "y": [2.0, 3.0, None, 4.0], "lo": [1.5, 2.0, None, 3.0], "hi": [2.5, 4.0, None, 6.5], "tot": 3.0, "tlo": 2.0, "thi": 3.5}


def interval_chart(kind, fid="i1", **series_over):
    s = {"label": "v", "document": DOC_REL, "y": "/y", "lo": "/lo", "hi": "/hi", **({"x": "/names"} if kind == "bar" else {"x": "/xs"}), **series_over}
    return chart(fid=fid, chart_kind=kind, series=[s])


def tree_i(tmp, fig, doc=IDOC):
    tree(tmp, [fig], doc)


@pytest.mark.parametrize("kind", ["bar", "points"])
def test_whiskers_on_bars_and_points_run_from_lo_to_hi_in_the_style_blocks_colour(tmp_path, kind):
    tree_i(tmp_path, interval_chart(kind))
    text = build(tmp_path)["i1"]
    root = ET.fromstring(text)
    whiskers = [p for p in root.iter(f"{SVG}path") if p.get("class") == "wk"]
    assert len(whiskers) == 3            # the null value has none
    style = style_of(text)
    light = style.split("@media")[0]
    assert re.search(r"\.wk \{ stroke: #[0-9a-f]{6}; \}", light) and "stroke-width" in style
    assert not re.search(r"stroke=\"#|style=\"[^\"]*stroke:", text.replace(style, ""))
    assert "Series 'v' has 1 missing value" in text


def test_a_band_on_a_line_and_a_step_uses_the_series_colour_at_the_opacity_of_the_style_block(tmp_path):
    for kind in ("line", "step"):
        sub = tmp_path / kind
        sub.mkdir()
        longer = {**IDOC, "xs": [0.0, 1.0, 2.0, 3.0, 4.0], "y": [2.0, 3.0, None, 4.0, 5.0], "lo": [1.5, 2.0, None, 3.0, 4.0], "hi": [2.5, 4.0, None, 6.5, 6.0]}
        tree_i(sub, interval_chart(kind), longer)
        text = build(sub)["i1"]
        bands = [p for p in ET.fromstring(text).iter(f"{SVG}path") if p.get("class") == "fs0 bd"]
        assert len(bands) == 2, kind     # the null value breaks the band as it breaks the line
        assert re.search(r"\.bd \{[^}]*fill-opacity: 0\.\d+", style_of(text)) and "fill-opacity" not in text.replace(style_of(text), "")
        assert all(b.get("d").endswith("Z") for b in bands)


def test_the_axis_grows_to_hold_the_intervals_and_a_figure_without_them_keeps_its_style_block(tmp_path):
    tree_i(tmp_path, interval_chart("bar"))
    ticks = [float(t.text) for t in ET.fromstring(build(tmp_path)["i1"]).iter(f"{SVG}text") if t.get("class") == "tk" and t.get("x") == "66"]
    assert max(ticks) >= 6.5
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [chart()])
    plain = build(other)["c1"]
    assert ".wk" not in plain and ".bd" not in plain


def test_each_points_may_carry_an_interval_too(tmp_path):
    fig = chart(fid="i2", chart_kind="bar", series=[{"label": "m", "each": [
        {"document": DOC_REL, "x": "A", "y": "/tot", "lo": "/tlo", "hi": "/thi"}, {"document": DOC_REL, "x": "B", "y": "/tot", "lo": "/tlo", "hi": "/thi"}]}])
    tree_i(tmp_path, fig)
    root = ET.fromstring(build(tmp_path)["i2"])
    assert len([p for p in root.iter(f"{SVG}path") if p.get("class") == "wk"]) == 2


@pytest.mark.parametrize("over,doc,needle", [
    ({"lo": "/hi", "hi": "/lo"}, IDOC, "above"),                                   # lo above y: no whisker is drawn, the figure fails
    ({"hi": "/lo"}, IDOC, "below"),                                                # hi below y
    ({"lo": "/names"}, IDOC, "non-numeric"),
    ({"hi": "/xs"}, {**IDOC, "xs": [0.0, 1.0, 2.0]}, "unequal length"),
    ({"hi": None}, IDOC, "'lo' and 'hi' go together"),
    ({"lo": None}, IDOC, "'lo' and 'hi' go together"),
    ({}, {**IDOC, "hi": [2.5, None, None, 6.5]}, "one side"),
])
def test_a_bad_interval_fails_naming_the_figure_and_the_reason(tmp_path, over, doc, needle):
    s = {"label": "v", "document": DOC_REL, "x": "/names", "y": "/y", "lo": "/lo", "hi": "/hi"}
    for k, v in over.items():
        if v is None:
            s.pop(k)
        else:
            s[k] = v
    tree(tmp_path, [chart(fid="i3", chart_kind="bar", series=[s])], doc)
    err = fail_of(tmp_path)
    assert err.fid == "i3" and needle in err.reason, err


def test_an_interval_on_a_log_axis_needs_a_positive_bound(tmp_path):
    fig = interval_chart("points", fid="i4", lo="/lo")
    fig["y"] = {"label": "y", "scale": "log"}
    tree_i(tmp_path, fig, {**IDOC, "lo": [0.0, 2.0, None, 3.0]})
    err = fail_of(tmp_path)
    assert err.fid == "i4" and "log axis" in err.reason


# ---- capability 7: composite categories and duplicate categories

CDOC = {"provenance": {"licence_classes": {}}, "rows": [
    {"rung": "P1", "level": 0.99, "v": 1.0}, {"rung": "P1", "level": 0.999, "v": 2.0},
    {"rung": "P2", "level": 0.99, "v": 3.0}, {"rung": "P2", "level": 0.999, "v": 4.0}]}


def test_a_composite_category_joins_the_values_of_its_pointers_with_a_comma_and_a_space(tmp_path):
    fig = chart(fid="k1", chart_kind="bar", x={"label": "rung and level"}, series=[{"label": "v", "document": DOC_REL, "x": ["/rows/*/rung", "/rows/*/level"], "y": "/rows/*/v"}])
    tree(tmp_path, [fig], CDOC)
    text = build(tmp_path)["k1"]
    assert [label_text(t) for t in category_labels(text)] == ["P1, 0.99", "P1, 0.999", "P2, 0.99", "P2, 0.999"] or \
        sorted(label_text(t) for t in category_labels(text)) == sorted(["P1, 0.99", "P1, 0.999", "P2, 0.99", "P2, 0.999"])
    assert build(tmp_path)["k1"] == text


def test_a_composite_that_joins_a_selection_and_a_literal_free_pointer_list_works_with_each_series_sharing_categories(tmp_path):
    two = [{"label": s, "document": DOC_REL, "x": ["/rows/*[rung=" + r + "]/level"], "y": "/rows/*[rung=" + r + "]/v"} for s, r in (("P1", "P1"), ("P2", "P2"))]
    tree(tmp_path, [chart(fid="k2", chart_kind="bar", series=two)], CDOC)
    text = build(tmp_path)["k2"]
    assert [label_text(t) for t in category_labels(text)] == ["0.99", "0.999"]


@pytest.mark.parametrize("x,needle", [
    (["/rows/*/rung"], "duplicate category 'P1'"),                         # a plain duplicate: two bars overlapped silently before
    ("/rows/*/rung", "duplicate category 'P1'"),
    (["/rows/*/rung", "/rows/*/nowhere"], "does not resolve"),
    (["/rows/*/rung", "/rows/*[rung=P1]/level"], "unequal"),
    ([], "non-empty list of pointers"),
    (["/rows/*/rung", 3], "must start with"),
    (["/rows/*/v_null", "/rows/*/level"], "names"),
])
def test_a_duplicate_or_malformed_composite_category_fails_naming_the_figure(tmp_path, x, needle):
    doc = {**CDOC, "rows": [{**r, "v_null": None} for r in CDOC["rows"]]}
    tree(tmp_path, [chart(fid="k3", chart_kind="bar", series=[{"label": "v", "document": DOC_REL, "x": x, "y": "/rows/*/v"}])], doc)
    err = fail_of(tmp_path)
    assert err.fid == "k3" and needle in err.reason, err


# ---- capability 8: bars on a log axis

LDOC = {"provenance": {"licence_classes": {}}, "names": ["a", "b", "c"], "v": [0.5, 20.0, 3000.0], "zero": [0.5, 0.0, 3.0], "neg": [0.5, -2.0, 3.0]}


def log_bar(fid="g1", y=None, ref=None, v="/v"):
    fig = chart(fid=fid, chart_kind="bar", x={"label": "c"}, y=y or {"label": "value", "scale": "log"}, series=[{"label": "v", "document": DOC_REL, "x": "/names", "y": v}])
    if ref is not None:
        fig["refs"] = [{"axis": "y", "value": ref, "label": "Ref"}]
    return fig


def test_bars_on_a_log_axis_rise_from_the_lower_bound_of_the_axis(tmp_path):
    tree(tmp_path, [log_bar()], LDOC)
    text = build(tmp_path)["g1"]
    bars = [r for r in ET.fromstring(text).iter(f"{SVG}rect") if r.get("class") == "fs0"][:3]
    assert len(bars) == 3
    for b in bars:
        assert float(b.get("y")) + float(b.get("height")) == pytest.approx(350.0, abs=0.01)   # the bottom of the plot, the axis bound
    heights = [float(b.get("height")) for b in bars]
    assert heights == sorted(heights)
    assert ">0.1<" in text and ">10000<" in text   # decades on the axis, plain numbers
    assert build(tmp_path)["g1"] == text


def test_a_log_bar_chart_with_a_reference_line_inside_or_outside_the_decades_draws(tmp_path):
    tree(tmp_path, [log_bar(ref=10.0), log_bar(fid="g2", ref=1e6)], LDOC)
    built = build(tmp_path)
    assert len(ref_lines(built["g1"])) == 2 and ">1000000<" in built["g2"]


@pytest.mark.parametrize("kw,needle", [
    ({"v": "/zero"}, "log axis needs positive values"),
    ({"v": "/neg"}, "log axis needs positive values"),
    ({"y": {"label": "value", "scale": "log", "min": 0}}, "log axis needs positive values"),
    ({"y": {"label": "value", "scale": "log", "min": -1}}, "log axis needs positive values"),
    ({"ref": 0.0}, "log axis needs positive values"),
    ({"ref": -5.0}, "log axis needs positive values"),
])
def test_a_log_bar_chart_fails_on_a_value_a_bound_or_a_reference_that_is_not_positive(tmp_path, kw, needle):
    tree(tmp_path, [log_bar(fid="g3", **kw)], LDOC)
    err = fail_of(tmp_path)
    assert err.fid == "g3" and needle in err.reason, err


# ---- capability 14: horizontal bars (orient "h")

HDOC = {"provenance": {"licence_classes": {}},
        "names": ["Native Hawaiian or Other Pacific Islander", "American Indian or Alaska Native", "Asian", "White"],
        "v": [0.64, 0.54, 1.0, 1.0], "w": [0.3, 0.4, 0.5, 0.6], "lo": [0.5, 0.4, 0.9, 0.9], "hi": [0.7, 0.6, 1.1, 1.1]}


def hbar(fid="h1", **over):
    fig = chart(fid=fid, chart_kind="bar", orient="h", x={"label": "Race group"}, y={"label": "Ratio"},
                series=[{"label": "v", "document": DOC_REL, "x": "/names", "y": "/v"}])
    fig.update(over)
    return fig


def test_horizontal_bars_write_every_label_in_full_right_aligned_to_the_axis_with_the_margin_sized_to_the_longest(tmp_path):
    tree(tmp_path, [hbar()], HDOC)
    text = build(tmp_path)["h1"]
    root = ET.fromstring(text)
    labels = [t for t in root.iter(f"{SVG}text") if t.get("class") == "tk" and t.get("text-anchor") == "end" and t.get("x") != "66"]
    assert [t.text for t in labels] == HDOC["names"]
    xs = {t.get("x") for t in labels}
    assert len(xs) == 1 and len(set(t.get("y") for t in labels)) == 4 and all(len(t) == 0 and t.get("transform") is None for t in labels)
    left = float(xs.pop()) + 8
    assert left == pytest.approx(GEN.math.ceil(len(HDOC["names"][0]) * 11 * 0.6) + 36)
    axis = [l for l in root.iter(f"{SVG}line") if l.get("class") == "ax"]
    assert any(float(l.get("x1")) == left == float(l.get("x2")) for l in axis)      # the vertical axis stands at the margin
    bars = [r for r in root.iter(f"{SVG}rect") if r.get("class") == "fs0"][:4]
    widths = [float(b.get("width")) for b in bars]
    assert widths[2] == widths[3] > widths[0] > widths[1] and all(float(b.get("x")) == pytest.approx(left) for b in bars)
    assert build(tmp_path)["h1"] == text


def test_horizontal_grouped_bars_sit_side_by_side_inside_a_category_and_refs_and_intervals_follow_the_orientation(tmp_path):
    fig = hbar(series=[{"label": "v", "document": DOC_REL, "x": "/names", "y": "/v", "lo": "/lo", "hi": "/hi"}, {"label": "w", "document": DOC_REL, "x": "/names", "y": "/w"}],
               refs=[{"axis": "y", "value": 0.8, "label": "Four fifths"}])
    tree(tmp_path, [fig], HDOC)
    root = ET.fromstring(build(tmp_path)["h1"])
    a = [r for r in root.iter(f"{SVG}rect") if r.get("class") == "fs0"][:4]
    b = [r for r in root.iter(f"{SVG}rect") if r.get("class") == "fs1"][:4]
    assert all(float(y.get("y")) == pytest.approx(float(x.get("y")) + float(x.get("height")) + 1) for x, y in zip(a, b))
    refs = [e for e in root.iter(f"{SVG}line") if e.get("class") == "rf" and e.get("x1") == e.get("x2")]
    assert len(refs) == 1 and float(refs[0].get("y2")) - float(refs[0].get("y1")) > 100
    whiskers = [p for p in root.iter(f"{SVG}path") if p.get("class") == "wk"]
    assert len(whiskers) == 4 and all(" H" in p.get("d") for p in whiskers)   # a horizontal stem


def test_horizontal_bars_on_a_log_axis_start_at_the_lower_bound(tmp_path):
    fig = hbar(y={"label": "Ratio", "scale": "log"}, series=[{"label": "v", "document": DOC_REL, "x": "/names", "y": "/big"}])
    tree(tmp_path, [fig], {**HDOC, "big": [2.0, 30.0, 400.0, 5000.0]})
    root = ET.fromstring(build(tmp_path)["h1"])
    bars = [r for r in root.iter(f"{SVG}rect") if r.get("class") == "fs0"][:4]
    assert len({b.get("x") for b in bars}) == 1


@pytest.mark.parametrize("over,doc,needle", [
    ({}, {**HDOC, "names": ["x" * 60] + HDOC["names"][1:]}, "45 percent"),
    ({"orient": "x"}, HDOC, "orient must be"),
    ({"chart": "line"}, HDOC, "orient"),
    ({"series": [{"label": "v", "document": DOC_REL, "x": "/names", "y": "/zero"}], "y": {"label": "r", "scale": "log"}}, {**HDOC, "zero": [1.0, 0.0, 1.0, 1.0]}, "log axis"),
])
def test_a_horizontal_chart_that_cannot_be_drawn_fails_naming_the_figure_and_the_reason(tmp_path, over, doc, needle):
    tree(tmp_path, [hbar(fid="h2", **over)], doc)
    err = fail_of(tmp_path)
    assert err.fid == "h2" and needle in err.reason, err


# ---- capability 15: rotation only for moderate labels, otherwise the figure says to use orient "h"

def test_long_category_names_are_not_rotated_into_a_tall_margin_the_figure_fails_and_names_orient_h(tmp_path):
    names = ["American Indian or Alaska Native", "Asian", "Black or African American", "Native Hawaiian or Other Pacific Islander", "White", "2 or more minority races"]
    fig, doc = cat_chart(names, fid="l3")
    tree(tmp_path, [fig], doc)
    err = fail_of(tmp_path)
    assert err.fid == "l3" and "Native Hawaiian or Other Pacific Islander" in err.reason and 'orient: "h"' in err.reason and "40 percent" in err.reason, err
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [{**fig, "orient": "h"}], doc)
    assert "l3" in build(other)


def test_rotated_labels_take_at_most_forty_percent_of_the_plot_height(tmp_path):
    for count, label in ((14, "Observation-{:02d}-long"), (10, "Quarterly-obs-{:02d}")):
        sub = tmp_path / str(count)
        sub.mkdir()
        fig, doc = cat_chart([label.format(i) for i in range(count)], fid="l4")
        tree(sub, [fig], doc)
        text = build(sub)["l4"]
        title = next(t for t in ET.fromstring(text).iter(f"{SVG}text") if label_text(t) == "category")
        assert float(title.get("y")) - 350 <= 0.4 * 300 + 16 + 22 + 14   # the rotated labels, the gap and the x title


# ---- capability 13: tick labels

def y_ticks(text: str) -> list[str]:
    return [t.text for t in ET.fromstring(text).iter(f"{SVG}text") if t.get("class") == "tk" and t.get("text-anchor") == "end"]


def scaled(values, fid="t1", y=None, kind="points", **over):
    doc = {"provenance": {"licence_classes": {}}, "xs": [float(i) for i in range(len(values))], "ys": values}
    fig = chart(fid=fid, chart_kind=kind, y=y or {"label": "value"}, series=[{"label": "s", "document": DOC_REL, "x": "/xs", "y": "/ys"}], **over)
    return fig, doc


def test_zero_prints_as_zero_on_every_axis_and_plain_digits_below_one_thousand_million(tmp_path):
    for i, (values, expected) in enumerate((
        ([0.0, 1.0], ["0", "0.2", "0.4", "0.6", "0.8", "1.0"]),
        ([0.0, 5e7], ["0", "10000000", "20000000", "30000000", "40000000", "50000000"]),
        ([-2e8, 5e7], ["-200000000", "-150000000", "-100000000", "-50000000", "0", "50000000"]),
        ([0.0, 25000.0], ["0", "5000", "10000", "15000", "20000", "25000"]),
    )):
        sub = tmp_path / str(i)
        sub.mkdir()
        fig, doc = scaled(values)
        tree(sub, [fig], doc)
        assert y_ticks(build(sub)["t1"]) == expected, values


def test_from_one_thousand_million_the_exponent_form_has_one_mantissa_format_and_never_prints_0e0(tmp_path):
    for i, (values, expected) in enumerate((
        ([0.0, 5e10], ["0", "1e10", "2e10", "3e10", "4e10", "5e10"]),
        ([-5e10, 5e10], ["-5e10", "0", "5e10"]),
        ([0.0, 3e9], None),
    )):
        sub = tmp_path / str(i)
        sub.mkdir()
        fig, doc = scaled(values)
        tree(sub, [fig], doc)
        labels = y_ticks(build(sub)["t1"])
        assert "0e0" not in labels and "0" in labels, labels
        assert len({len(l.split("e")[0].split(".")[1]) if "." in l.split("e")[0] else 0 for l in labels if l != "0"}) == 1, labels   # one mantissa format
        assert all("e" in l or l == "0" for l in labels), labels


def test_a_log_axis_prints_plain_numbers_from_0_0001_to_1000000_and_the_exponent_form_beyond():
    assert [GEN.decade_label(e) for e in range(-4, 7)] == ["0.0001", "0.001", "0.01", "0.1", "1", "10", "100", "1000", "10000", "100000", "1000000"]
    assert GEN.decade_label(-5) == "1e-5" and GEN.decade_label(7) == "1e7" and GEN.decade_label(10) == "1e10"


def test_a_tick_factor_scales_the_labels_only_and_the_geometry_does_not_change(tmp_path):
    plain, doc = scaled([0.0, 5e10], fid="t1", kind="line")
    factor, _ = scaled([0.0, 5e10], fid="t2", kind="line", y={"label": "Provision (CLP thousand million)", "tick_factor": 1e-9})
    tree(tmp_path, [plain, factor], doc)
    built = build(tmp_path)
    assert y_ticks(built["t2"]) == ["0", "10", "20", "30", "40", "50"]
    strip = lambda s: re.sub(r"<text[^>]*>[^<]*</text>|<title.*?</desc>", "", s, flags=re.S)
    assert strip(built["t1"]) == strip(built["t2"])
    assert build(tmp_path) == built


@pytest.mark.parametrize("y,needle", [
    ({"label": "Provision", "tick_factor": 1e-9}, "must state the unit in parentheses"),
    ({"label": "Provision (CLP)", "tick_factor": 0}, "positive number"),
    ({"label": "Provision (CLP)", "tick_factor": "1e-9"}, "positive number"),
    ({"label": "Provision (CLP)", "tick_factor": -1.0}, "positive number"),
    ({"label": "Provision (CLP)", "tick_factor": 1e-3, "scale": "log"}, "linear axis"),
])
def test_a_tick_factor_needs_a_positive_number_a_linear_axis_and_a_unit_in_the_axis_label(tmp_path, y, needle):
    fig, doc = scaled([1.0, 5.0], fid="t3", y=y)
    tree(tmp_path, [fig], doc)
    err = fail_of(tmp_path)
    assert err.fid == "t3" and needle in err.reason, err


def test_the_left_margin_grows_for_wide_tick_labels_and_stays_for_the_others(tmp_path):
    wide, wide_doc = scaled([-2e8, 5e7], fid="t4")
    narrow, narrow_doc = scaled([0.0, 1.0], fid="t5")
    other = tmp_path / "o"
    other.mkdir()
    tree(tmp_path, [wide], wide_doc)
    tree(other, [narrow], narrow_doc)
    axis_x = lambda text: int(re.search(r'<line class="ax" x1="(\d+)"', text).group(1))
    assert axis_x(build(tmp_path)["t4"]) > 74 and axis_x(build(other)["t5"]) == 74


# ---- capability 10: histogram

HIST = {"provenance": {"licence_classes": {}}, "edges": [0.0, 1.0, 2.0, 4.0, 5.0], "counts": [2.0, 6.0, 9.0, 1.0], "counts2": [1.0, 4.0, 8.0, None],
        "short": [1.0, 2.0, 3.0], "back": [0.0, 2.0, 1.0, 3.0, 4.0]}


def hist_chart(fid="hi1", series=None, **over):
    fig = chart(fid=fid, chart_kind="histogram", x={"label": "value"}, y={"label": "count"},
                series=series or [{"label": "h", "document": DOC_REL, "edges": "/edges", "counts": "/counts"}])
    fig.update(over)
    return fig


def test_a_histogram_draws_adjoining_bars_on_a_numeric_axis_and_the_second_series_is_outlined(tmp_path):
    two = [{"label": "h", "document": DOC_REL, "edges": "/edges", "counts": "/counts"}, {"label": "g", "document": DOC_REL, "edges": "/edges", "counts": "/counts2"}]
    tree(tmp_path, [hist_chart(series=two)], HIST)
    text = build(tmp_path)["hi1"]
    root = ET.fromstring(text)
    filled = [r for r in root.iter(f"{SVG}rect") if "fs0" in (r.get("class") or "")][:4]
    assert len(filled) == 4
    xs = [(float(r.get("x")), float(r.get("x")) + float(r.get("width"))) for r in filled]
    assert all(a[1] == pytest.approx(b[0], abs=0.02) for a, b in zip(xs, xs[1:]))            # adjoining
    assert xs[2][1] - xs[2][0] > 1.9 * (xs[1][1] - xs[1][0])                                  # the wide bin is as wide as two narrow ones, on a numeric axis
    outlined = [r for r in root.iter(f"{SVG}rect") if r.get("class") == "ls1" and r.get("fill") == "none"]
    assert len(outlined) == 3 + 1 and not [r for r in root.iter(f"{SVG}rect") if "fs1" in (r.get("class") or "")]   # three bars and the legend swatch
    assert "Series 'g' has 1 missing value (null in the document); no bar is drawn there." in text
    assert build(tmp_path)["hi1"] == text


@pytest.mark.parametrize("series,needle", [
    ({"label": "h", "document": DOC_REL, "edges": "/edges", "counts": "/short"}, "edges has 5 values and counts 3"),
    ({"label": "h", "document": DOC_REL, "edges": "/short", "counts": "/counts"}, "edges has 3 values and counts 4"),
    ({"label": "h", "document": DOC_REL, "edges": "/back", "counts": "/counts"}, "strictly increasing"),
    ({"label": "h", "document": DOC_REL, "edges": "/edges"}, "counts"),
])
def test_a_histogram_with_unequal_lists_or_edges_out_of_order_fails_naming_the_figure(tmp_path, series, needle):
    tree(tmp_path, [hist_chart(fid="hi2", series=[series])], HIST)
    err = fail_of(tmp_path)
    assert err.fid == "hi2" and needle in err.reason, err


# ---- capability 9: dates

DATES = {"provenance": {"licence_classes": {}}, "v": [1.0, 2.0, 3.0, 2.5, 4.0],
         "years": ["2010", "2012", "2013", "2016", "2021"],
         "months": ["2020-01", "2020-02", "2020-03", "2020-05", "2020-08"],
         "days": ["2019-01-15", "2019-06-30", "2020-03-01", "2021-01-01", "2022-07-04"],
         "mixed": ["2020", "2020-07", "2020-07-01", "2021-01-01", "2021-07"],
         "back": ["2020-01-01", "2021-01-01", "2020-06-01", "2022-01-01", "2023-01-01"],
         "bad": ["2020-01-01", "2020/02/01", "2020-03-01", "2020-04-01", "2020-05-01"]}


def dated(fid="dt1", x="/days", kind="line", **over):
    fig = chart(fid=fid, chart_kind=kind, x={"label": "date", "scale": "date"}, series=[{"label": "v", "document": DOC_REL, "x": x, "y": "/v"}])
    fig.update(over)
    return fig


def x_ticks(text: str) -> list[str]:
    return [t.text for t in ET.fromstring(text).iter(f"{SVG}text") if t.get("class") == "tk" and t.get("text-anchor") == "middle"]


@pytest.mark.parametrize("key,expected", [
    ("years", ["2010", "2012", "2014", "2016", "2018", "2020", "2022"]),                      # a span of years: year starts
    ("days", ["2019-01", "2019-07", "2020-01", "2020-07", "2021-01", "2021-07", "2022-01", "2022-07", "2023-01"]),   # half years by the span
    ("months", ["2020-01", "2020-02", "2020-03", "2020-04", "2020-05", "2020-06", "2020-07", "2020-08"]),
])
def test_a_date_axis_has_ticks_at_year_quarter_or_month_starts_chosen_by_the_span_and_labelled_in_iso_form(tmp_path, key, expected):
    tree(tmp_path, [dated(x=f"/{key}")], DATES)
    labels = x_ticks(build(tmp_path)["dt1"])
    assert labels == expected, labels
    assert build(tmp_path)["dt1"] == build(tmp_path)["dt1"]


def test_dates_are_placed_in_proportion_to_the_days_between_them_whatever_their_form(tmp_path):
    tree(tmp_path, [dated(x="/mixed", kind="points")], DATES)
    root = ET.fromstring(build(tmp_path)["dt1"])
    cx = [float(c.get("cx")) for c in root.iter(f"{SVG}circle") if c.get("class") == "fs0"][:5]
    # 2020, 2020-07 and 2020-07-01 are 2020-01-01, 2020-07-01 and 2020-07-01: the last two coincide; 2021-01-01 and 2021-07 follow
    assert cx[1] == pytest.approx(cx[2]) and cx[0] < cx[1] < cx[3] < cx[4]
    assert (cx[1] - cx[0]) / (cx[3] - cx[0]) == pytest.approx(182 / 366, abs=0.001)


def test_a_date_axis_takes_iso_bounds_and_an_iso_reference_and_each_takes_an_iso_category(tmp_path):
    fig = dated(x="/days")
    fig["x"] = {"label": "date", "scale": "date", "min": "2018-01-01", "max": "2024"}
    fig["refs"] = [{"axis": "x", "value": "2020-06-30", "label": "Break"}]
    tree(tmp_path, [fig], DATES)
    labels = x_ticks(build(tmp_path)["dt1"])
    assert labels[0].startswith("2018") and labels[-1].startswith("2024")
    each = chart(fid="dt2", chart_kind="points", x={"label": "date", "scale": "date"},
                 series=[{"label": "m", "each": [{"document": DOC_REL, "x": "2020-01-01", "y": "/total"}, {"document": DOC_REL, "x": "2021-01", "y": "/total"}]}])
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [each], {**DATES, "total": 2.0})
    assert "dt2" in build(other)


def test_a_null_date_is_a_missing_point_and_dates_out_of_order_are_fine_for_points(tmp_path):
    tree(tmp_path, [dated(x="/back", kind="points")], {**DATES, "back": ["2020-01-01", None, "2020-06-01", "2022-01-01", "2019-01-01"]})
    assert "has 1 missing value" in build(tmp_path)["dt1"]


@pytest.mark.parametrize("x,kind,needle", [
    ("/bad", "line", "not an ISO date"),
    ("/v", "line", "not an ISO date"),                       # numbers are not dates
    ("/back", "line", "out of order"),
    ("/back", "step", "out of order"),
])
def test_a_date_that_is_not_iso_or_out_of_order_for_a_line_fails_naming_the_figure(tmp_path, x, kind, needle):
    tree(tmp_path, [dated(fid="dt3", x=x, kind=kind)], DATES)
    err = fail_of(tmp_path)
    assert err.fid == "dt3" and needle in err.reason, err


@pytest.mark.parametrize("bad", ["2020-13-01", "2020-02-30", "Jan 2020", "20200101", "2020-1-1", "2020-01-01T00:00", ""])
def test_the_iso_forms_are_exact(tmp_path, bad):
    tree(tmp_path, [dated(fid="dt4", kind="points")], {**DATES, "days": ["2019-01-15", bad, "2020-03-01", "2021-01-01", "2022-07-04"]})
    err = fail_of(tmp_path)
    assert err.fid == "dt4" and "not an ISO date" in err.reason, err


# ---- capability 11: box

BOX = {"provenance": {"licence_classes": {}}, "rows": [
    {"c": "A", "mn": 1.0, "q1": 2.0, "md": 3.0, "q3": 4.0, "mx": 6.0, "out": [7.5, 8.0]},
    {"c": "B", "mn": 0.5, "q1": 1.5, "md": 2.0, "q3": 3.0, "mx": 4.0, "out": []},
    {"c": "C", "mn": 2.0, "q1": 3.0, "md": 4.5, "q3": 5.0, "mx": 5.5, "out": [0.5]}],
    "hole": [{"c": "A", "mn": 1.0, "q1": 2.0, "md": 3.0, "q3": 4.0, "mx": 6.0}, {"c": "B", "mn": None, "q1": None, "md": None, "q3": None, "mx": None}]}


def box_series(prefix="/rows/*", **over):
    s = {"label": "m", "document": DOC_REL, "x": prefix + "/c", "min": prefix + "/mn", "q1": prefix + "/q1", "median": prefix + "/md", "q3": prefix + "/q3", "max": prefix + "/mx"}
    s.update(over)
    return s


def box_chart(fid="bx1", series=None, **over):
    fig = chart(fid=fid, chart_kind="box", x={"label": "group"}, y={"label": "value"}, series=series or [box_series(points="/rows/*/out")])
    fig.update(over)
    return fig


def classes(root, tag, cls):
    return [e for e in root.iter(f"{SVG}{tag}") if e.get("class") == cls]


def test_a_box_chart_draws_the_five_committed_numbers_and_the_committed_outliers_and_computes_nothing(tmp_path):
    tree(tmp_path, [box_chart()], BOX)
    text = build(tmp_path)["bx1"]
    root = ET.fromstring(text)
    assert len(classes(root, "rect", "fs0 bd")) == 3 and len(classes(root, "rect", "ls0")) == 3      # the outlines
    assert len(classes(root, "path", "wk")) == 3                                                          # the medians
    assert len(classes(root, "circle", "fs0")) == 3                                                       # 7.5, 8.0 and 0.5
    assert [label_text(t) for t in category_labels(text)] == ["A", "B", "C"]
    box_a = classes(root, "rect", "fs0 bd")[0]
    median_a = classes(root, "path", "wk")[0]
    top, bottom = float(box_a.get("y")), float(box_a.get("y")) + float(box_a.get("height"))
    assert top < float(re.search(r"M[\d.]+ ([\d.]+)", median_a.get("d")).group(1)) < bottom
    ticks = [float(t.text) for t in root.iter(f"{SVG}text") if t.get("class") == "tk" and t.get("x") == "66"]
    assert max(ticks) >= 8.0 and min(ticks) <= 0.5                                                        # the axis holds the outliers
    assert build(tmp_path)["bx1"] == text


def test_a_box_may_be_given_point_by_point_through_each_and_grouped_series_sit_side_by_side(tmp_path):
    each = {"label": "m", "each": [{"document": DOC_REL, "x": "Model A", "min": "/rows/0/mn", "q1": "/rows/0/q1", "median": "/rows/0/md", "q3": "/rows/0/q3", "max": "/rows/0/mx", "points": "/rows/0/out"},
                                   {"document": DOC2_REL, "x": "Model B", "min": "/b/mn", "q1": "/b/q1", "median": "/b/md", "q3": "/b/q3", "max": "/b/mx"}]}
    other = box_series(label="n")
    fig = box_chart(series=[each, {**each, "label": "n"}])
    tree(tmp_path, [fig], BOX)
    add_doc(tmp_path, DOC2_REL, {**DOC2, "b": {"mn": 0.0, "q1": 1.0, "md": 2.0, "q3": 3.0, "mx": 4.0}})
    text = build(tmp_path)["bx1"]
    root = ET.fromstring(text)
    a, b = classes(root, "rect", "fs0 bd"), classes(root, "rect", "fs1 bd")
    assert len(a) == len(b) == 2 and float(b[0].get("x")) > float(a[0].get("x"))
    assert f"sha256" in text and DOC2_REL in text
    assert other["label"] == "n"


def test_boxes_follow_orient_h_and_a_null_box_is_absent_and_counted(tmp_path):
    tree(tmp_path, [box_chart(orient="h", series=[box_series(points="/rows/*/out")])], BOX)
    root = ET.fromstring(build(tmp_path)["bx1"])
    labels = [t for t in root.iter(f"{SVG}text") if t.get("text-anchor") == "end" and t.get("class") == "tk"]
    assert [t.text for t in labels] == ["A", "B", "C"]
    boxes = classes(root, "rect", "fs0 bd")
    assert len(boxes) == 3 and float(boxes[0].get("width")) > float(boxes[0].get("height"))
    other = tmp_path / "o"
    other.mkdir()
    tree(other, [box_chart(series=[box_series("/hole/*")])], BOX)
    text = build(other)["bx1"]
    assert len(classes(ET.fromstring(text), "rect", "fs0 bd")) == 1 and "has 1 missing value (null in the document); no box is drawn there." in text


@pytest.mark.parametrize("series,doc,needle", [
    (box_series(q1="/rows/*/q3", q3="/rows/*/q1"), BOX, "not ordered"),                       # q1 above q3
    (box_series(median="/rows/*/mx"), BOX, "not ordered"),
    (box_series(min="/rows/*/mx", max="/rows/*/mn"), BOX, "not ordered"),
    ({k: v for k, v in box_series().items() if k != "q3"}, BOX, "needs a 'q3' pointer"),
    (box_series(points="/rows/*/c"), BOX, "outlier"),
    (box_series(), {**BOX, "rows": BOX["rows"] + [{**BOX["rows"][0]}]}, "duplicate category 'A'"),
    (box_series(min="/rows/*[c=A]/mn"), BOX, "unequal length"),
])
def test_a_box_that_cannot_be_drawn_fails_naming_the_figure_the_category_and_the_reason(tmp_path, series, doc, needle):
    tree(tmp_path, [box_chart(fid="bx2", series=[series])], doc)
    err = fail_of(tmp_path)
    assert err.fid == "bx2" and needle in err.reason, err


def test_a_box_on_a_log_axis_needs_positive_numbers(tmp_path):
    tree(tmp_path, [box_chart(fid="bx3", y={"label": "v", "scale": "log"}, series=[box_series("/rows/*", min="/rows/*/mn")])], {**BOX, "rows": [{**r, "mn": 0.0} for r in BOX["rows"]]})
    err = fail_of(tmp_path)
    assert err.fid == "bx3" and "log axis" in err.reason


# ---- capability 12: matrix

MAT = {"provenance": {"licence_classes": {}}, "rows": ["r1", "r2", "r3"], "cols": ["c1", "c2", "c3", "c4"],
       "cells": [[0.1, 0.2, 0.35, 0.9], [0.5, None, 0.05, 0.4], [0.8, 0.6, 0.3, 0.15]],
       "flat": [{"r": "r1", "c": "c2", "v": 1}, {"r": "r2", "c": "c1", "v": 2}, {"r": "r3", "c": "c4", "v": 3}, {"r": "r1", "c": "c1", "v": 1}],
       "wide": [[0.123456789 * (i + 1) for i in range(20)]], "many": [[0.1, 0.2, 0.3, 0.4], [0.5, 0.6, 0.7, 0.8], [0.9, 1.0, 1.1, 1.2]]}


def matrix(fid="mx1", **over):
    fig = {"id": fid, "kind": "chart", "chart": "matrix", "title": "A fixture matrix", "alt": "A matrix of fixture values.",
           "x": {"label": "columns"}, "y": {"label": "rows"}, "document": DOC_REL, "rows": "/rows", "cols": "/cols", "cells": "/cells", "levels": [0.2, 0.5]}
    fig.update(over)
    return fig


def mx_cells(text: str):
    """(class, text) of every cell in row order: a rect of class m1..m5 or me, and the text drawn at its centre."""
    root = ET.fromstring(text)
    rects = [r for r in root.iter(f"{SVG}rect") if re.fullmatch(r"m[1-5e]", r.get("class") or "") and float(r.get("height")) == 28]
    texts = [t for t in root.iter(f"{SVG}text") if t.get("class") in ("mt", "tk me-t")]
    out = []
    for r in rects:
        cx, cy = float(r.get("x")) + float(r.get("width")) / 2, float(r.get("y")) + float(r.get("height")) / 2
        hit = [t.text for t in texts if abs(float(t.get("x")) - cx) < 0.6 and abs(float(t.get("y")) - cy) < 8]
        out.append((r.get("class"), hit[0] if len(hit) == 1 else None))
    return out


def test_a_matrix_fills_each_cell_from_a_ramp_by_its_level_and_every_cell_carries_its_value_as_text(tmp_path):
    tree(tmp_path, [matrix()], MAT)
    text = build(tmp_path)["mx1"]
    cells = mx_cells(text)
    assert len(cells) == 12
    assert [c for c, _ in cells] == ["m1", "m2", "m2", "m3", "m3", "me", "m1", "m2", "m3", "m3", "m2", "m1"]
    assert all(t is not None for _, t in cells), cells                            # colour is never the only carrier
    assert [t for _, t in cells][:4] == ["0.1", "0.2", "0.35", "0.9"] and cells[5][1] == "n/a"
    style = style_of(text)
    light = style.split("@media")[0]
    palette = json.loads(PALETTE.read_text(encoding="utf-8"))["light"]
    for j in (1, 2, 3):
        assert f".m{j} {{ fill: {palette[f'step-{j}']}" in light
    assert "1 cell" in text and "n/a" in text                                      # the description says one cell has no value
    texts = [t.text for t in ET.fromstring(text).iter(f"{SVG}text")]
    assert "below 0.2" in texts and "0.2 to below 0.5" in texts and "0.5 or more" in texts      # the legend names the levels
    assert [t for t in texts if t in ("r1", "r2", "r3")] == ["r1", "r2", "r3"] and all(c in texts for c in MAT["cols"])
    assert build(tmp_path)["mx1"] == text


def test_without_levels_the_distinct_committed_values_are_the_levels_when_there_are_at_most_five(tmp_path):
    fig = matrix(cells="/small", levels=None)
    del fig["levels"]
    tree(tmp_path, [fig], {**MAT, "small": [[1, 2, 3, 1], [2, 3, 1, 2], [3, 1, 2, 3]]})
    text = build(tmp_path)["mx1"]
    assert [c for c, _ in mx_cells(text)][:3] == ["m1", "m2", "m3"]
    texts = [t.text for t in ET.fromstring(text).iter(f"{SVG}text")]
    assert "1" in texts and "2" in texts and "3" in texts


def test_cells_may_be_given_as_row_col_value_pointers_over_one_list_and_a_missing_cell_is_n_a(tmp_path):
    fig = matrix(cells={"row": "/flat/*/r", "col": "/flat/*/c", "value": "/flat/*/v"}, levels=[2])
    tree(tmp_path, [fig], {**MAT, "flat": MAT["flat"][:3]})
    cells = mx_cells(build(tmp_path)["mx1"])
    assert cells[1] == ("m1", "1") and cells[4] == ("m2", "2") and cells[11] == ("m2", "3") and cells[0] == ("me", "n/a")
    assert sum(1 for c, _ in cells if c == "me") == 9


def test_rows_and_columns_may_be_literal_lists(tmp_path):
    tree(tmp_path, [matrix(rows=["a", "b", "c"], cols=[1, 2, 3, 4])], MAT)
    texts = [t.text for t in ET.fromstring(build(tmp_path)["mx1"]).iter(f"{SVG}text")]
    assert "a" in texts and "4" in texts


@pytest.mark.parametrize("over,doc,needle", [
    ({"levels": [0.1, 0.2, 0.3, 0.4, 0.5]}, MAT, "at most 4"),
    ({"levels": [0.5, 0.2]}, MAT, "strictly increasing"),
    ({"levels": ["a"]}, MAT, "numbers"),
    ({"cells": "/many", "levels": None}, MAT, "more than five distinct values"),
    ({"cells": "/cells", "rows": "/cols"}, MAT, "3 rows"),
    ({"rows": ["a", "a", "b"]}, MAT, "duplicate row label 'a'"),
    ({"cols": "/cols", "cells": {"row": "/flat/*/r", "col": "/flat/*/c", "value": "/flat/*/v"}, "rows": "/rows"}, {**MAT, "flat": MAT["flat"] + [MAT["flat"][0]]}, "twice"),
    ({"cells": {"row": "/flat/*/r", "col": "/flat/*/c", "value": "/flat/*/v"}}, {**MAT, "flat": [{"r": "zz", "c": "c1", "v": 1}]}, "no row 'zz'"),
    ({"cells": {"row": "/flat/*/r", "col": "/flat/*/c"}}, MAT, "needs row, col and value"),
    ({"rows": ["r"], "cells": "/wide", "cols": "/wide0"}, {**MAT, "wide0": [str(i) for i in range(20)]}, "does not fit its cell"),
    ({"cells": "/nowhere"}, MAT, "does not resolve"),
    ({"cells": "/rows"}, MAT, "rows of numbers"),
])
def test_a_matrix_that_cannot_be_drawn_fails_naming_the_figure_and_the_reason(tmp_path, over, doc, needle):
    fig = matrix(fid="mx2", **over)
    if fig.get("levels") is None:
        fig.pop("levels", None)
    tree(tmp_path, [fig], doc)
    err = fail_of(tmp_path)
    assert err.fid == "mx2" and needle in err.reason, err


# ---- rule 13(e) corrected: one form per log axis

def log_ticks(text: str, axis: str) -> list[str]:
    anchor = "end" if axis == "y" else "middle"
    return [t.text for t in ET.fromstring(text).iter(f"{SVG}text") if t.get("class") == "tk" and t.get("text-anchor") == anchor]


def log_chart(values, fid="lg1"):
    doc = {"provenance": {"licence_classes": {}}, "xs": [float(i + 1) for i in range(len(values))], "ys": values}
    fig = chart(fid=fid, chart_kind="points", y={"label": "y", "scale": "log"}, series=[{"label": "s", "document": DOC_REL, "x": "/xs", "y": "/ys"}])
    return fig, doc


@pytest.mark.parametrize("values,expected", [
    ([0.001, 1.0, 1000.0], ["0.001", "0.01", "0.1", "1", "10", "100", "1000"]),                 # every tick inside 0.0001 to 1000000: plain
    ([0.0001, 1000000.0], ["0.0001", "0.001", "0.01", "0.1", "1", "10", "100", "1000", "10000", "100000", "1000000"]),
    ([0.001, 1.0, 1e7], ["1e-3", "1e-2", "1e-1", "1e0", "1e1", "1e2", "1e3", "1e4", "1e5", "1e6", "1e7"]),      # one tick above: all in the exponent form, 1 as "1e0"
    ([1e-5, 1.0, 100.0], ["1e-5", "1e-4", "1e-3", "1e-2", "1e-1", "1e0", "1e1", "1e2"]),       # one tick below
])
def test_a_log_axis_has_one_form_plain_when_every_tick_is_within_0_0001_and_1000000_else_the_exponent_form_for_all(tmp_path, values, expected):
    fig, doc = log_chart(values)
    tree(tmp_path, [fig], doc)
    text = build(tmp_path)["lg1"]
    labels = log_ticks(text, "y")
    stride = len(labels)
    assert labels == expected or labels == expected[::2] or labels == expected[::3], labels      # a long axis may skip decades, never mix forms
    plain = [l for l in labels if "e" not in l]
    assert len(plain) in (0, len(labels)), labels
