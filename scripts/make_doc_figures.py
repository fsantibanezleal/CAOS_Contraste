#!/usr/bin/env python3
"""The figures of the documentation wiki (ADR-0056 section 3): one specification, one generator, one SVG per figure.

``docs/figures/figures.json`` lists every wiki figure (its id, kind, sources, title and alternative text); this script writes
``docs/figures/<id>.svg`` for each. A wiki page links the file (``![alt](../figures/<id>.svg)``); GitHub renders a standalone SVG
without the shell's stylesheet, so every file is self-contained: the light palette in a ``<style>`` block, the dark palette in one
``@media (prefers-color-scheme: dark)`` block, real text, a generic font family, no variable of the shell and no colour anywhere else.

Two kinds of figure:

- ``architecture``: one of the app's architecture drawings (``frontend/src/architecture/*.svg``) made standalone: the shell's tokens
  (``var(--color-*)``, ``var(--font-*)``) become the embedded palette (``scripts/doc_figures_palette.json``, the token values of the
  shell's two themes with the shell version they were read from), the English labels stay and the Spanish ones (``l-es``) are
  dropped, since the wiki is English.
- ``chart``: a ``line``, ``step``, ``bar`` or ``points`` chart of values read by JSON pointer from committed documents under
  ``data/derived/`` (a ``*`` segment maps over a list: ``/outputs/rungs/P1/reliability/*/pd``), with axes, ticks (one precision per
  axis, linear or log), a legend and one caption line per document naming it and its SHA-256 (over its bytes with LF endings).
  A null in a series breaks the line (the point is left out) and the figure's description says so. A figure fails, naming its id
  and the reason, and nothing is written, when a document is missing, a pointer does not resolve, a value is not a finite number,
  a series has unequal lengths, a log axis meets a value that is not positive, or a document's licence class keeps it out of the
  repository (``link-only``, ``unusable``; ``derived-only`` only with a ``derived_only`` reason written in the specification).

The output is deterministic: UTF-8, LF endings, no trailing space, the same bytes on every run and machine. ``--check`` writes
nothing and fails (exit 1) when a committed figure differs from what the specification and the documents give today, when one is
missing, or when ``docs/figures/`` holds an SVG the specification does not list: a re-baked document cannot leave a stale figure.

Standard library only (Python 3.11 or later). Usage:
    python scripts/make_doc_figures.py [--check] [--root DIR] [--spec FILE] [--palette FILE] [--out DIR] [--only ID ...]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
SVG_NS = "http://www.w3.org/2000/svg"
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
TOKEN_RE = re.compile(r"var\(\s*--([a-z0-9-]+)\s*\)")
BARRED_CLASSES = {"link-only", "unusable"}
CHART_KINDS = ("line", "step", "bar", "points")
TOKENS = ("bg", "surface", "surface-2", "border", "fg", "fg-subtle", "fg-faint", "accent", "accent-fg", "accent-soft", "accent-2",
          "magenta", "good", "warn", "bad", "step-1", "step-2", "step-3", "step-4", "step-5")
DASHES = ("", "7 4", "2 3", "8 3 2 3", "12 4")
MAX_TITLE = 70
MAX_ALT = 700
# text the content standards refuse (ADR-0067): controls, the em-dash, arrows, pictographs
BAD_RANGES = ((0x00, 0x08), (0x0B, 0x1F), (0x7F, 0x9F), (0x2014, 0x2014), (0x2190, 0x21FF), (0x2600, 0x27BF), (0x2B00, 0x2BFF), (0x1F000, 0x1FAFF))

ET.register_namespace("", SVG_NS)


class FigureError(Exception):
    """A figure that cannot be drawn: its id and the reason."""

    def __init__(self, fid: str, reason: str) -> None:
        super().__init__(f"{fid}: {reason}")
        self.fid = fid
        self.reason = reason


# ------------------------------------------------------------------------------------------------------------ inputs

def load_json(path: Path, what: str, fid: str = "specification"):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise FigureError(fid, f"{what} {path.as_posix()} does not exist") from None
    except (OSError, ValueError) as exc:
        raise FigureError(fid, f"{what} {path.as_posix()} cannot be read as JSON: {exc}") from None


def load_palette(path: Path) -> dict:
    pal = load_json(path, "the palette file", "palette")
    if not isinstance(pal, dict):
        raise FigureError("palette", "the palette file is not an object")
    for mode in ("light", "dark"):
        block = pal.get(mode)
        if not isinstance(block, dict):
            raise FigureError("palette", f"the {mode} palette is missing")
        for token in TOKENS:
            if not isinstance(block.get(token), str) or not HEX_RE.match(block[token]):
                raise FigureError("palette", f"the {mode} palette has no #rrggbb value for the token {token}")
    for key in ("sans", "mono"):
        if not isinstance((pal.get("fonts") or {}).get(key), str):
            raise FigureError("palette", f"the font stack {key} is missing")
    series = pal.get("series")
    if not isinstance(series, list) or not 1 <= len(series) <= 5 or any(s not in TOKENS for s in series):
        raise FigureError("palette", "series must list 1 to 5 palette tokens")
    layout = pal.get("layout") or {}
    for key in ("width", "plot_height", "left", "right", "top", "legend_row", "caption_row"):
        if not isinstance(layout.get(key), int) or layout[key] <= 0:
            raise FigureError("palette", f"layout.{key} must be a positive integer")
    if layout["width"] - layout["left"] - layout["right"] < 200:
        raise FigureError("palette", "layout leaves a plot narrower than 200")
    return pal


def check_text(fid: str, label: str, value: object, limit: int) -> str:
    if not isinstance(value, str) or not value.strip():
        raise FigureError(fid, f"{label} is missing")
    if len(value) > limit:
        raise FigureError(fid, f"{label} is {len(value)} characters, the limit is {limit}")
    if any(lo <= ord(c) <= hi for c in value for lo, hi in BAD_RANGES):
        raise FigureError(fid, f"{label} holds a control character, an em-dash, an arrow or a pictograph (ADR-0067)")
    return value.strip()


def read_spec(path: Path) -> list[dict]:
    spec = load_json(path, "the specification")
    figures = spec.get("figures") if isinstance(spec, dict) else None
    if not isinstance(figures, list) or not figures:
        raise FigureError("specification", "'figures' must be a non-empty list")
    seen: set[str] = set()
    for i, fig in enumerate(figures):
        fid = fig.get("id") if isinstance(fig, dict) else None
        if not isinstance(fid, str) or not ID_RE.match(fid):
            raise FigureError(f"figures[{i}]", "the id must be lowercase letters, digits and hyphens")
        if fid in seen:
            raise FigureError(fid, "the id appears twice")
        seen.add(fid)
        if fig.get("kind") not in ("architecture", "chart"):
            raise FigureError(fid, "kind must be 'architecture' or 'chart'")
        check_text(fid, "title", fig.get("title"), MAX_TITLE)
        check_text(fid, "alt", fig.get("alt"), MAX_ALT)
    return figures


class Documents:
    """The committed documents under data/derived/, read once each; their hash is over the bytes with LF endings."""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.cache: dict[str, tuple[object, str]] = {}

    def get(self, fid: str, rel: str) -> tuple[object, str]:
        if not isinstance(rel, str) or not rel.startswith("data/derived/") or ".." in rel.split("/"):
            raise FigureError(fid, f"document {rel!r} is not a committed document under data/derived/")
        if rel not in self.cache:
            path = self.root / rel
            if not path.is_file():
                raise FigureError(fid, f"document {rel} does not exist")
            raw = path.read_bytes().replace(b"\r\n", b"\n")
            try:
                doc = json.loads(raw.decode("utf-8"))
            except ValueError as exc:
                raise FigureError(fid, f"document {rel} is not JSON: {exc}") from None
            self.cache[rel] = (doc, hashlib.sha256(raw).hexdigest())
        return self.cache[rel]


def licence_check(fid: str, rel: str, doc: object, fig: dict) -> None:
    classes = ((doc.get("provenance") or {}).get("licence_classes") or {}) if isinstance(doc, dict) else {}
    if not isinstance(classes, dict):
        return
    for source, cls in sorted(classes.items()):
        if cls in BARRED_CLASSES:
            raise FigureError(fid, f"document {rel} carries the source {source} of class {cls}: its values stay out of the repository and of a figure")
        if cls == "derived-only" and not str(fig.get("derived_only", "")).strip():
            raise FigureError(fid, f"document {rel} carries the derived-only source {source}: the specification needs a 'derived_only' reason that a reviewer wrote")


def resolve(fid: str, doc: object, pointer: str) -> object:
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise FigureError(fid, f"pointer {pointer!r} must start with '/'")
    segs = [s.replace("~1", "/").replace("~0", "~") for s in pointer.split("/")[1:]]

    def walk(node: object, rest: list[str], trail: str) -> object:
        if not rest:
            return node
        seg, tail = rest[0], rest[1:]
        if seg == "*":
            if not isinstance(node, list):
                raise FigureError(fid, f"pointer {pointer} does not resolve: '*' at {trail or '/'} is not a list")
            return [walk(item, tail, f"{trail}/{i}") for i, item in enumerate(node)]
        if isinstance(node, dict):
            if seg not in node:
                raise FigureError(fid, f"pointer {pointer} does not resolve: no key '{seg}' at {trail or '/'}")
            return walk(node[seg], tail, f"{trail}/{seg}")
        if isinstance(node, list) and seg.isdigit() and int(seg) < len(node):
            return walk(node[int(seg)], tail, f"{trail}/{seg}")
        raise FigureError(fid, f"pointer {pointer} does not resolve: '{seg}' at {trail or '/'}")

    return walk(doc, segs, "")


def number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def numeric_list(fid: str, label: str, pointer: str, value: object) -> list[float | None]:
    if not isinstance(value, list) or not value:
        raise FigureError(fid, f"{label} pointer {pointer} does not resolve to a non-empty list of numbers")
    out: list[float | None] = []
    for i, v in enumerate(value):
        if v is None:
            out.append(None)
        elif number(v):
            out.append(float(v))
        else:
            raise FigureError(fid, f"{label} pointer {pointer} holds a non-numeric value {v!r} at index {i}")
    return out


# ---------------------------------------------------------------------------------------------------------- formatting

def n(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def tw(text: str, size: float) -> float:
    return len(text) * size * 0.6


def decade(v: float) -> int:
    e = math.floor(math.log10(v))
    while 10.0 ** (e + 1) <= v:
        e += 1
    while 10.0 ** e > v:
        e -= 1
    return e


def nice_axis(lo: float, hi: float, target: int = 5) -> tuple[float, float, float, int]:
    """(axis low, axis high, step, decimals) with the step 1, 2 or 5 times a power of ten."""
    if hi <= lo:
        pad = abs(lo) * 0.5 or 1.0
        lo, hi = lo - pad, hi + pad
    raw = (hi - lo) / target
    mag = 10.0 ** decade(raw)
    step = next(m * mag for m in (1, 2, 5, 10) if raw <= m * mag * (1 + 1e-12))
    decimals = max(0, -decade(step))
    return math.floor(lo / step + 1e-9) * step, math.ceil(hi / step - 1e-9) * step, step, decimals


def tick_values(lo: float, hi: float, step: float, decimals: int) -> list[float]:
    count = int(round((hi - lo) / step))
    return [round(lo + k * step, decimals + 3) for k in range(count + 1)]


def label_number(v: float, decimals: int) -> str:
    s = f"{v:.{decimals}f}"
    return s[1:] if s.startswith("-") and float(s) == 0 else s


def science_digits(values: list[float]) -> int:
    for p in range(4):
        if all(v == 0 or abs(float(f"{v:.{p}e}") - v) <= 1e-9 * abs(v) for v in values):
            return p
    return 3


class Axis:
    """A value axis: linear (nice ticks, one precision) or log (decades), mapped onto a pixel interval."""

    def __init__(self, fid: str, name: str, spec: dict, values: list[float], force_zero: bool = False) -> None:
        self.log = spec.get("scale", "linear") == "log"
        if spec.get("scale", "linear") not in ("linear", "log"):
            raise FigureError(fid, f"axis {name}: scale must be 'linear' or 'log'")
        if not values:
            raise FigureError(fid, f"axis {name}: no value to draw")
        lo = spec["min"] if number(spec.get("min")) else min(values)
        hi = spec["max"] if number(spec.get("max")) else max(values)
        if force_zero and not number(spec.get("min")):
            lo = min(lo, 0.0)
        if force_zero and not number(spec.get("max")):
            hi = max(hi, 0.0)
        if self.log:
            if lo <= 0 or hi <= 0 or any(v <= 0 for v in values):
                raise FigureError(fid, f"axis {name}: a log axis needs positive values, found {min(values):g}")
            self.lo_e, self.hi_e = decade(lo), decade(hi) + (0 if 10.0 ** decade(hi) == hi else 1)
            if self.hi_e == self.lo_e:
                self.hi_e += 1
            stride = max(1, math.ceil((self.hi_e - self.lo_e) / 7))
            self.ticks = [10.0 ** e for e in range(self.lo_e, self.hi_e + 1, stride)]
            self.labels = [f"1e{e}" for e in range(self.lo_e, self.hi_e + 1, stride)]
            self.lo, self.hi = 10.0 ** self.lo_e, 10.0 ** self.hi_e
        else:
            self.lo, self.hi, step, decimals = nice_axis(lo, hi)
            self.ticks = tick_values(self.lo, self.hi, step, decimals)
            if max(abs(self.lo), abs(self.hi)) >= 1e6 or (0 < max(abs(self.lo), abs(self.hi)) < 1e-4):
                p = science_digits(self.ticks)
                self.labels = [f"{v:.{p}e}".replace("e+0", "e").replace("e-0", "e-").replace("e+", "e") for v in self.ticks]
            else:
                self.labels = [label_number(v, decimals) for v in self.ticks]
        self.span = (math.log10(self.hi) - math.log10(self.lo)) if self.log else (self.hi - self.lo)

    def frac(self, v: float) -> float:
        if self.log:
            return (math.log10(v) - math.log10(self.lo)) / self.span
        return (v - self.lo) / self.span


# ------------------------------------------------------------------------------------------------------------ the chart

def css_rules(pal: dict, mode: str) -> list[str]:
    p = pal[mode]
    rules = [
        f".bg {{ fill: {p['surface']}; stroke: {p['border']}; }}",
        f".gr {{ stroke: {p['border']}; }}",
        f".ax {{ stroke: {p['fg-subtle']}; }}",
        f".tt {{ fill: {p['fg']}; }}",
        f".tk {{ fill: {p['fg-subtle']}; }}",
        f".lb {{ fill: {p['fg']}; }}",
        f".cp {{ fill: {p['fg-subtle']}; }}",
        f".rf {{ stroke: {p['fg-subtle']}; }}",
    ]
    for i, token in enumerate(pal["series"]):
        rules.append(f".ls{i} {{ stroke: {p[token]}; }}")
        rules.append(f".fs{i} {{ fill: {p[token]}; }}")
    return rules


STATIC_RULES = [
    "svg { font-family: %(sans)s; }",
    ".bg { stroke-width: 1; }",
    ".gr { stroke-width: 0.6; }",
    ".ax { stroke-width: 1; }",
    ".tt { font-size: 15px; font-weight: 700; }",
    ".tk { font-size: 11px; }",
    ".lb { font-size: 12px; }",
    ".lg { font-size: 11px; }",
    ".cp { font-size: 10px; font-family: %(mono)s; }",
    ".rf { stroke-width: 1.2; stroke-dasharray: 3 4; fill: none; }",
]


def style_block(pal: dict) -> str:
    fonts = {"sans": pal["fonts"]["sans"], "mono": pal["fonts"]["mono"]}
    lines = ["    " + r % fonts for r in STATIC_RULES]
    lines += ["    " + r for r in css_rules(pal, "light")]
    lines.append("    @media (prefers-color-scheme: dark) {")
    lines += ["      " + r for r in css_rules(pal, "dark")]
    lines.append("    }")
    return "\n".join(lines)


def marker(shape: int, cx: float, cy: float, cls: str) -> str:
    r = 4.2
    if shape == 0:
        return f'<circle class="{cls}" cx="{n(cx)}" cy="{n(cy)}" r="{n(r)}"/>'
    if shape == 1:
        return f'<rect class="{cls}" x="{n(cx - r)}" y="{n(cy - r)}" width="{n(2 * r)}" height="{n(2 * r)}"/>'
    if shape == 2:
        d = f"M{n(cx)} {n(cy - r - 1)} L{n(cx + r + 1)} {n(cy)} L{n(cx)} {n(cy + r + 1)} L{n(cx - r - 1)} {n(cy)} Z"
        return f'<path class="{cls}" d="{d}"/>'
    d = f"M{n(cx)} {n(cy - r - 1)} L{n(cx + r + 1)} {n(cy + r)} L{n(cx - r - 1)} {n(cy + r)} Z"
    return f'<path class="{cls}" d="{d}"/>'


class Series:
    def __init__(self, fid: str, idx: int, spec: dict, docs: Documents, fig: dict, categorical: bool) -> None:
        if not isinstance(spec, dict):
            raise FigureError(fid, f"series {idx + 1} is not an object")
        self.label = check_text(fid, f"series {idx + 1} label", spec.get("label"), 60)
        self.doc_rel = spec.get("document")
        doc, digest = docs.get(fid, self.doc_rel)
        licence_check(fid, self.doc_rel, doc, fig)
        self.digest = digest
        self.idx = idx
        xp, yp = spec.get("x"), spec.get("y")
        if categorical:
            cats = resolve(fid, doc, xp)
            if not isinstance(cats, list) or not cats or any(c is None or isinstance(c, (bool, list, dict)) for c in cats):
                raise FigureError(fid, f"series {self.label}: categories {xp} must resolve to a non-empty list of names")
            self.cats = [str(c) for c in cats]
        else:
            self.xs = numeric_list(fid, f"series {self.label} x", xp, resolve(fid, doc, xp))
        self.ys = numeric_list(fid, f"series {self.label} y", yp, resolve(fid, doc, yp))
        xn = len(self.cats) if categorical else len(self.xs)
        if xn != len(self.ys):
            raise FigureError(fid, f"series {self.label}: x has {xn} values and y has {len(self.ys)} (series of unequal length)")
        if not categorical:
            self.points = [(x, y) for x, y in zip(self.xs, self.ys)]
            self.missing = sum(1 for x, y in self.points if x is None or y is None)
        else:
            self.points = []
            self.missing = sum(1 for y in self.ys if y is None)


def build_chart(fig: dict, docs: Documents, pal: dict) -> tuple[str, str]:
    """(the SVG text, the description with its notes)."""
    fid, kind = fig["id"], fig.get("chart")
    if kind not in CHART_KINDS:
        raise FigureError(fid, f"chart must be one of {', '.join(CHART_KINDS)}")
    sspecs = fig.get("series")
    if not isinstance(sspecs, list) or not 1 <= len(sspecs) <= len(pal["series"]):
        raise FigureError(fid, f"series must list 1 to {len(pal['series'])} entries")
    cat = kind == "bar"
    series = [Series(fid, i, s, docs, fig, cat) for i, s in enumerate(sspecs)]
    xspec, yspec = fig.get("x") or {}, fig.get("y") or {}
    xlabel = check_text(fid, "x.label", xspec.get("label"), 90)
    ylabel = check_text(fid, "y.label", yspec.get("label"), 90)
    if cat:
        if any(s.cats != series[0].cats for s in series):
            raise FigureError(fid, "the series of a bar chart must share the same categories in the same order")
        if xspec.get("scale", "linear") != "linear":
            raise FigureError(fid, "a bar chart has categories on x: scale applies to y only")
    diagonal = fig.get("diagonal")
    if diagonal is not None:
        diagonal = check_text(fid, "diagonal", diagonal, 60)
        if cat:
            raise FigureError(fid, "a diagonal needs a numeric x axis")
    ydata = [v for s in series for v in s.ys if v is not None]
    xdata = [] if cat else [x for s in series for x, y in s.points if x is not None and y is not None]
    if not ydata or (not cat and not xdata):
        raise FigureError(fid, "no value to draw: every value is null")
    if not cat:
        ydata = [y for s in series for x, y in s.points if x is not None and y is not None]
    L = pal["layout"]
    W, left, right, top, ph = L["width"], L["left"], L["right"], L["top"], L["plot_height"]
    pw = W - left - right
    if diagonal is not None:
        # one range on both axes, so the reference line y = x runs from corner to corner of the plot
        if xspec.get("scale", "linear") != "linear" or yspec.get("scale", "linear") != "linear":
            raise FigureError(fid, "a diagonal is drawn on linear axes")
        both = xdata + ydata
        first = Axis(fid, "x", {**xspec, "min": min(both), "max": max(both)}, both)
        xaxis = Axis(fid, "x", {**xspec, "min": first.lo, "max": first.hi}, xdata)
        yaxis = Axis(fid, "y", {**yspec, "min": first.lo, "max": first.hi}, ydata)
    else:
        xaxis = None if cat else Axis(fid, "x", xspec, xdata)
        yaxis = Axis(fid, "y", yspec, ydata, force_zero=cat)

    def px(v: float) -> float:
        return left + xaxis.frac(v) * pw

    def py(v: float) -> float:
        return top + ph - yaxis.frac(v) * ph

    # legend rows, then caption lines, decide the height
    entries = [(s.label, "bar" if cat else kind, s.idx) for s in series]
    if diagonal is not None:
        entries.append((diagonal, "ref", 0))
    rows: list[list[tuple[str, str, int, float]]] = [[]]
    cursor = 0.0
    for label, ekind, idx in entries:
        width = 32 + tw(label, 11)
        if rows[-1] and cursor + width > pw:
            rows.append([])
            cursor = 0.0
        rows[-1].append((label, ekind, idx, cursor))
        cursor += width + 18
    docs_used: list[tuple[str, str]] = []
    for s in series:
        if (s.doc_rel, s.digest) not in docs_used:
            docs_used.append((s.doc_rel, s.digest))
    captions = [f"Source: {rel}, sha256 {digest[:12]}" for rel, digest in docs_used]
    for c in captions:
        if tw(c, 10) > W - left - 12:
            raise FigureError(fid, f"the caption line {c!r} does not fit the figure width")
    if tw(fig["title"], 15) > W - 32:
        raise FigureError(fid, "the title does not fit the figure width")
    plot_bottom = top + ph
    legend_top = plot_bottom + 56
    caption_top = legend_top + len(rows) * L["legend_row"] + 8
    height = caption_top + len(captions) * L["caption_row"] + 8

    out: list[str] = []
    add = out.append
    add(f'<rect class="bg" x="0.5" y="0.5" width="{W - 1}" height="{height - 1}" rx="6"/>')
    add(f'<text class="tt" x="16" y="26">{escape(fig["title"])}</text>')
    # the clip is a few pixels wider than the plot so a mark on an edge (a probability of 1) is not cut in half
    add(f'<clipPath id="pl"><rect x="{left - 5}" y="{top - 5}" width="{pw + 10}" height="{ph + 10}"/></clipPath>')
    # gridlines and tick labels
    for v, lab in zip(yaxis.ticks, yaxis.labels):
        y = py(v)
        add(f'<line class="gr" x1="{left}" y1="{n(y)}" x2="{left + pw}" y2="{n(y)}"/>')
        add(f'<text class="tk" x="{left - 8}" y="{n(y + 3.5)}" text-anchor="end">{escape(lab)}</text>')
    if cat:
        ncat = len(series[0].cats)
        band = pw / ncat
        every = max(1, math.ceil(max(tw(c, 11) for c in series[0].cats) * ncat / (pw * 0.92)))
        for i, name in enumerate(series[0].cats):
            if i % every == 0:
                add(f'<text class="tk" x="{n(left + (i + 0.5) * band)}" y="{plot_bottom + 16}" text-anchor="middle">{escape(name)}</text>')
    else:
        for v, lab in zip(xaxis.ticks, xaxis.labels):
            x = px(v)
            add(f'<line class="gr" x1="{n(x)}" y1="{top}" x2="{n(x)}" y2="{plot_bottom}"/>')
            add(f'<text class="tk" x="{n(x)}" y="{plot_bottom + 16}" text-anchor="middle">{escape(lab)}</text>')
    add(f'<line class="ax" x1="{left}" y1="{top}" x2="{left}" y2="{plot_bottom}"/>')
    add(f'<line class="ax" x1="{left}" y1="{plot_bottom}" x2="{left + pw}" y2="{plot_bottom}"/>')
    add(f'<text class="lb" x="{n(left + pw / 2)}" y="{plot_bottom + 38}" text-anchor="middle">{escape(xlabel)}</text>')
    add(f'<text class="lb" x="16" y="{n(top + ph / 2)}" text-anchor="middle" transform="rotate(-90 16 {n(top + ph / 2)})">{escape(ylabel)}</text>')
    # data
    add('<g clip-path="url(#pl)">')
    if diagonal is not None:
        add(f'<path class="rf" d="M{n(px(xaxis.lo))} {n(py(yaxis.lo))} L{n(px(xaxis.hi))} {n(py(yaxis.hi))}"/>')
    notes: list[str] = []
    for s in series:
        cls_l, cls_f = f"ls{s.idx}", f"fs{s.idx}"
        if cat:
            ncat = len(s.cats)
            band = pw / ncat
            group = band * 0.8
            each = group / len(series)
            base = py(max(yaxis.lo, min(0.0, yaxis.hi)))
            for i, y in enumerate(s.ys):
                if y is None:
                    continue
                x0 = left + i * band + (band - group) / 2 + s.idx * each
                y1 = py(y)
                add(f'<rect class="{cls_f}" x="{n(x0)}" y="{n(min(y1, base))}" width="{n(max(each - 1, 1))}" height="{n(max(abs(base - y1), 0.5))}"/>')
            if s.missing:
                notes.append(f"Series '{s.label}' has {s.missing} missing value{'s' if s.missing != 1 else ''} (null in the document); no bar is drawn there.")
            continue
        pts = [(px(x), py(y)) if x is not None and y is not None else None for x, y in s.points]
        if kind in ("line", "step"):
            segs: list[list[tuple[float, float]]] = [[]]
            for p in pts:
                if p is None:
                    if segs[-1]:
                        segs.append([])
                else:
                    segs[-1].append(p)
            d_parts = []
            for seg in segs:
                if not seg:
                    continue
                d = f"M{n(seg[0][0])} {n(seg[0][1])}"
                for (xa, ya), (xb, yb) in zip(seg, seg[1:]):
                    d += f" L{n(xb)} {n(yb)}" if kind == "line" else f" H{n(xb)} V{n(yb)}"
                d_parts.append(d)
            dash = f' stroke-dasharray="{DASHES[s.idx % len(DASHES)]}"' if DASHES[s.idx % len(DASHES)] else ""
            add(f'<path class="{cls_l}" fill="none" stroke-width="2" stroke-linejoin="round"{dash} d="{" ".join(d_parts)}"/>')
            if kind == "line" and len(pts) <= 40:
                for p in pts:
                    if p is not None:
                        add(f'<circle class="{cls_f}" cx="{n(p[0])}" cy="{n(p[1])}" r="2.6"/>')
        else:
            for p in pts:
                if p is not None:
                    add(marker(s.idx % 4, p[0], p[1], cls_f))
        if s.missing:
            what = "its line is broken there" if kind in ("line", "step") else "no marker is drawn there"
            notes.append(f"Series '{s.label}' has {s.missing} missing value{'s' if s.missing != 1 else ''} (null in the document); {what}.")
    add("</g>")
    # legend
    for r, row in enumerate(rows):
        y = legend_top + r * L["legend_row"]
        for label, ekind, idx, dx in row:
            x = left + dx
            if ekind == "bar":
                add(f'<rect class="fs{idx}" x="{n(x)}" y="{y - 8}" width="22" height="9"/>')
            elif ekind == "ref":
                add(f'<line class="rf" x1="{n(x)}" y1="{y - 4}" x2="{n(x + 22)}" y2="{y - 4}"/>')
            elif ekind == "points":
                add(marker(idx % 4, x + 11, y - 4, f"fs{idx}"))
            else:
                dash = f' stroke-dasharray="{DASHES[idx % len(DASHES)]}"' if DASHES[idx % len(DASHES)] else ""
                add(f'<line class="ls{idx}" stroke-width="2"{dash} x1="{n(x)}" y1="{y - 4}" x2="{n(x + 22)}" y2="{y - 4}"/>')
            add(f'<text class="lb lg" x="{n(x + 28)}" y="{y}">{escape(label)}</text>')
    for i, c in enumerate(captions):
        add(f'<text class="cp" x="{left}" y="{caption_top + (i + 1) * L["caption_row"] - 3}">{escape(c)}</text>')
    description = " ".join([fig["alt"].strip()] + notes)
    return assemble(fig, pal, W, height, out, description), description


def assemble(fig: dict, pal: dict, width: int, height: int, body: list[str], description: str, comment: str | None = None) -> str:
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-labelledby="ti de">' % (width, height, width, height)]
    if comment:
        lines.append(f"  <!-- {comment} -->")
    lines += ["  <style>", style_block(pal), "  </style>"]
    lines.append(f'  <title id="ti">{escape(fig["title"].strip())}</title>')
    lines.append(f'  <desc id="de">{escape(description)}</desc>')
    lines += ["  " + b for b in body]
    lines.append("</svg>")
    return "\n".join(line.rstrip() for line in lines) + "\n"


# ------------------------------------------------------------------------------------------------------ architecture

CSS_RULE = re.compile(r"([^{}]+)\{([^{}]*)\}")


def tokens_to(fid: str, text: str, pal: dict, mode: str) -> str:
    def sub(m: re.Match[str]) -> str:
        name = m.group(1)
        if name.startswith("color-") and name[6:] in pal[mode]:
            return pal[mode][name[6:]]
        if name in ("font-sans", "font-mono"):
            return pal["fonts"][name[5:]]
        raise FigureError(fid, f"the source uses the variable --{name}, which the palette does not define")

    return TOKEN_RE.sub(sub, text)


def convert_architecture(fig: dict, root: Path, pal: dict) -> tuple[str, str]:
    fid = fig["id"]
    rel = fig.get("source")
    if not isinstance(rel, str) or not rel.startswith("frontend/src/architecture/") or not rel.endswith(".svg") or ".." in rel.split("/"):
        raise FigureError(fid, f"source {rel!r} is not an architecture drawing under frontend/src/architecture/")
    path = root / rel
    if not path.is_file():
        raise FigureError(fid, f"source {rel} does not exist")
    try:
        tree = ET.parse(path)
    except ET.ParseError as exc:
        raise FigureError(fid, f"source {rel} is not well-formed XML: {exc}") from None
    svg = tree.getroot()
    if svg.tag != f"{{{SVG_NS}}}svg" or "viewBox" not in svg.attrib:
        raise FigureError(fid, f"source {rel} is not an SVG with a viewBox")
    vb = svg.attrib["viewBox"].split()
    try:
        width, height = int(float(vb[2])), int(float(vb[3]))
    except (IndexError, ValueError):
        raise FigureError(fid, f"source {rel} has a viewBox this generator cannot read") from None

    def classes(el: ET.Element) -> list[str]:
        return el.attrib.get("class", "").split()

    def prune(el: ET.Element) -> None:
        for child in list(el):
            if "l-es" in classes(child):
                el.remove(child)
            else:
                prune(child)
        cl = [c for c in classes(el) if c != "l-en"]
        if "class" in el.attrib:
            if cl:
                el.attrib["class"] = " ".join(cl)
            else:
                del el.attrib["class"]

    prune(svg)
    style_el = svg.find(f"{{{SVG_NS}}}style")
    if style_el is None or not (style_el.text or "").strip():
        raise FigureError(fid, f"source {rel} has no <style> to convert")
    light: list[str] = []
    dark: list[str] = []
    for m in CSS_RULE.finditer(style_el.text):
        selector = " ".join(m.group(1).split())
        decls = [d.strip() for d in m.group(2).split(";") if d.strip()]
        light.append(f"{selector} {{ {'; '.join(tokens_to(fid, d, pal, 'light') for d in decls)}; }}")
        dyn = [d for d in decls if "var(--color-" in d]
        if dyn:
            dark.append(f"{selector} {{ {'; '.join(tokens_to(fid, d, pal, 'dark') for d in dyn)}; }}")
    # the drawing paints its own panel, as a chart does (same class, same rounded border): an SVG follows the reader's system
    # colour scheme and GitHub's page follows its own setting, so a figure must be legible on whatever lies behind it
    light.append(f".bg {{ fill: {pal['light']['surface']}; stroke: {pal['light']['border']}; stroke-width: 1; }}")
    dark.append(f".bg {{ fill: {pal['dark']['surface']}; stroke: {pal['dark']['border']}; }}")
    for el in svg.iter():
        for key, val in el.attrib.items():
            if "var(" in val:
                raise FigureError(fid, f"source {rel}: the attribute {key} of <{el.tag.split('}')[-1]}> uses a variable; use a class")
        if el is not style_el and "var(" in (el.text or ""):
            raise FigureError(fid, f"source {rel}: text with a variable")
    css = ["    " + r for r in light] + ["    @media (prefers-color-scheme: dark) {"] + ["      " + r for r in dark] + ["    }"]
    style_el.text = "\n" + "\n".join(css) + "\n  "
    description = fig["alt"].strip()
    # the root: viewBox and size, role and labels; the drawing's own aria-label gives way to the specification's title and description
    attrs = {"viewBox": svg.attrib["viewBox"], "width": str(width), "height": str(height)}
    if "class" in svg.attrib:
        attrs["class"] = svg.attrib["class"]
    attrs.update({"role": "img", "aria-labelledby": "ti de"})
    svg.attrib.clear()
    svg.attrib.update(attrs)
    title, desc = ET.Element(f"{{{SVG_NS}}}title", {"id": "ti"}), ET.Element(f"{{{SVG_NS}}}desc", {"id": "de"})
    title.text, desc.text = fig["title"].strip(), description
    note = ET.Comment(f" Generated by scripts/make_doc_figures.py from {rel}: the English labels, the palette embedded; do not edit. ")
    svg.insert(0, note)
    svg.insert(1, title)
    svg.insert(2, desc)
    panel = ET.Element(f"{{{SVG_NS}}}rect", {"class": "bg", "x": "0.5", "y": "0.5", "width": str(width - 1), "height": str(height - 1), "rx": "6"})
    not_drawn = (f"{{{SVG_NS}}}style", f"{{{SVG_NS}}}defs")
    index = 3
    while svg[index].tag in not_drawn:
        index += 1
    svg.insert(index, panel)  # first drawn element: nothing is covered
    ET.indent(tree, space="  ")
    text = ET.tostring(svg, encoding="unicode")
    text = "\n".join(line.rstrip() for line in text.splitlines()) + "\n"
    if "var(" in text or "l-es" in text:
        raise FigureError(fid, "the converted drawing still holds a variable or a Spanish label")
    return text, description


# ------------------------------------------------------------------------------------------------------------- driver

def build_all(root: Path, spec_path: Path, palette_path: Path, only: list[str] | None = None) -> dict[str, str]:
    """Every figure's SVG text by id; raises FigureError on the first figure that cannot be drawn (nothing is written)."""
    pal = load_palette(palette_path)
    figures = read_spec(spec_path)
    ids = {f["id"] for f in figures}
    for want in only or []:
        if want not in ids:
            raise FigureError(want, "is not in the specification")
    docs = Documents(root)
    out: dict[str, str] = {}
    for fig in figures:
        if only and fig["id"] not in only:
            continue
        if fig["kind"] == "architecture":
            out[fig["id"]], _ = convert_architecture(fig, root, pal)
        else:
            out[fig["id"]], _ = build_chart(fig, docs, pal)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Write the wiki figures (docs/figures/*.svg) from the specification, or check them.")
    ap.add_argument("--check", action="store_true", help="write nothing; exit 1 when a committed figure is stale, missing or unlisted")
    ap.add_argument("--root", type=Path, default=ROOT, help="the repository root (default: this checkout)")
    ap.add_argument("--spec", type=Path, help="the specification (default: <root>/docs/figures/figures.json)")
    ap.add_argument("--palette", type=Path, help="the palette (default: <root>/scripts/doc_figures_palette.json)")
    ap.add_argument("--out", type=Path, help="the figures folder (default: <root>/docs/figures)")
    ap.add_argument("--only", nargs="*", help="only these figure ids")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    spec = args.spec or root / "docs" / "figures" / "figures.json"
    palette = args.palette or root / "scripts" / "doc_figures_palette.json"
    out_dir = args.out or root / "docs" / "figures"
    try:
        built = build_all(root, spec, palette, args.only)
    except FigureError as exc:
        print(f"make_doc_figures: {exc}", file=sys.stderr)
        print("make_doc_figures: FAILED, nothing was written" if not args.check else "make_doc_figures: FAILED")
        return 1
    problems: list[str] = []
    changed: list[str] = []
    for fid, text in built.items():
        target = out_dir / f"{fid}.svg"
        data = text.encode("utf-8")
        if not target.is_file():
            problems.append(f"{target.name}: missing (run scripts/make_doc_figures.py)")
            changed.append(fid)
        elif target.read_bytes() != data:
            problems.append(f"{target.name}: differs from what the specification and the documents give today (run scripts/make_doc_figures.py)")
            changed.append(fid)
    if not args.only and out_dir.is_dir():
        for extra in sorted(p.name for p in out_dir.glob("*.svg") if p.stem not in built):
            problems.append(f"{extra}: not in the specification (a figure is written only by this script)")
    if args.check:
        for p in problems:
            print(f"make_doc_figures: {p}")
        if problems:
            print(f"make_doc_figures: {len(problems)} problem(s); the committed figures are stale")
            return 1
        print(f"make_doc_figures: OK, {len(built)} figure(s) equal what the specification and the documents give")
        return 0
    out_dir.mkdir(parents=True, exist_ok=True)
    for fid in changed:
        (out_dir / f"{fid}.svg").write_bytes(built[fid].encode("utf-8"))
    unlisted = [p for p in problems if "not in the specification" in p]
    for p in unlisted:
        print(f"make_doc_figures: {p}")
    print(f"make_doc_figures: wrote {len(changed)} figure(s), {len(built) - len(changed)} unchanged")
    return 1 if unlisted else 0


if __name__ == "__main__":
    sys.exit(main())
