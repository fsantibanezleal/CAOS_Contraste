#!/usr/bin/env python3
"""The figures of the documentation wiki (ADR-0056 section 3): one specification, one generator, one SVG per figure.

``docs/figures/figures.json`` lists every wiki figure (its id, kind, sources, title and alternative text); this script writes
``docs/figures/<id>.svg`` for each. A wiki page links the file (``![alt](../figures/<id>.svg)``); GitHub renders a standalone SVG
without the shell's stylesheet, so every file is self-contained: the light palette in a ``<style>`` block, the dark palette in one
``@media (prefers-color-scheme: dark)`` block, real text, a generic font family, no variable of the shell and no colour anywhere else.

Three kinds of figure:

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
- ``diagram``: a flow or decision diagram drawn from its entry, with nothing laid out automatically. The entry holds ``height``
  (the width is the palette's), ``nodes``, ``edges`` and optional ``sources``. A node is ``{id, role, x, y, w, h, label}`` with whole
  numbers on the canvas grid and ``label`` a list of text lines; the role picks its colours from the palette and its shape:
  ``step`` (a rounded box), ``decision`` (a diamond), ``result`` (a pill with a ``good`` outline), ``store`` (a dashed box). An edge
  is ``{from, to, route, label}``: ``straight`` joins facing sides whose centres are aligned, ``hv`` leaves a side horizontally and
  arrives at the top or bottom of the target, ``vh`` leaves the top or bottom vertically and arrives at a side; the arrow head is a
  drawn triangle. ``sources`` lists repository files, each printed as a caption line. A figure fails, naming its id, the node or
  edge and the reason, and nothing is written, when a role is unknown, a node lies outside the canvas (a 6 px margin) or over the
  title (y under 38), two nodes come within 4 px, an id repeats, an edge names a missing node, joins a node to itself or repeats,
  a straight edge is not aligned, an elbow does not fit, a segment is under 14 px, an edge goes through a node, an edge label would
  cover a node, an edge or another label, a label is empty or holds an em-dash or an arrow, a source file is absent, or a label
  line does not fit: in a box at 12 px text and 0.6 em per character within the width less 12 px (and the lines within the height
  less 8 px), in a diamond within the width inscribed at that line.

Forms of a chart entry added in E16-0c (each keeps every older entry as it was; none computes a number: a figure draws committed
values only):

1. ``each``: a series ``{label, each: [{document, x, y}, ...]}`` draws one value from each of several documents. ``x`` is the literal
   category of the point (a string; a number on a numeric chart) and ``y`` a pointer to ONE number (no ``*``; null leaves no bar).
   Every document gets its caption line and its licence check. ``each`` beside ``document``, ``x`` or ``y`` fails (series mixes
   'each'), as do an empty ``each``, a category that is not a string, a ``y`` that names a list or a non-number, and a category
   that repeats.
2. ``*[field=value]``: a pointer segment that maps over the matching items of a list only, in document order; several filters
   narrow it (``*[rung=P4][bucket=3]``) and ``field`` may be a nested path with dots (``fit.kind``). The comparison is on the JSON
   value: a number equals its number (3 matches 3.0), anything else compares as text; an item that lacks the field does not match.
   ``x`` and ``y`` of one series carry the same filters or resolve to the same length. A filter that matches no item fails naming
   the filter (a typo in the field is an empty selection, never a silent one), and so does a selector that is not well formed.
3. A null item under ``*``, or a null the rest of the pointer meets inside an item, is a null value: a line breaks there and a bar
   is absent, and the description counts them as it counts a null value. A key that is missing stays a failure.
4. Category labels: every category is labelled, none is dropped. When every label fits its band on one line (the longest within 92
   percent of it) the figure is drawn as before; otherwise each label wraps on spaces into at most three lines; otherwise all of
   them rotate by one angle for the figure (the shallowest of 45, 60, 75 and 90 degrees at which the bands and the left edge hold
   every label and they take at most 40 percent of the plot's height) with the anchor at the end, and the margin below the plot grows
   to hold them. A figure fails, naming the label, when even that does not fit (``the label ... does not fit``) and says the entry
   should use ``orient: "h"`` (capability 14).

5. ``refs``: an entry may hold ``refs: [{axis, value, label}, ...]``, a dashed line across the plot named in the legend, on every kind
   of chart (``axis: "y"`` or ``"x"``; on a category chart ``"y"`` only). ``value`` is a number or ``{document, pointer}`` (one
   number; the document gets its caption line and licence check). A value outside the axis grows the axis, even one whose bounds the
   specification fixes. A figure fails when ``axis`` is neither, the value is not a number or is null in its document, a label is
   missing, a line repeats, the entry also has a ``diagonal``, or a log axis meets a value that is not positive.

6. Intervals: a series may hold ``lo`` and ``hi`` pointers beside ``y`` (both, or neither; on ``each`` every point has ``lo`` and ``hi``
   pointers to one number): whiskers on ``bar`` and ``points`` (a stem from lo to hi with a cap at each end, drawn in the ``fg`` colour),
   a band on ``line`` and ``step`` (the series colour at the low opacity of the ``bd`` rule of the style block, broken where the line
   breaks). The axis grows to hold them. A figure fails when lo is above y, hi is below y, an interval is null on one side (both null
   leaves no mark), the lengths differ, only one of ``lo`` and ``hi`` is given, or a log axis meets a bound that is not positive. The
   ``wk`` and ``bd`` rules are in the style block only of a figure that draws the mark.

7. Composite categories: ``x`` of a category chart may be a list of pointers; the category is their values joined by ``", "``. A
   category that repeats fails on every category chart (``duplicate category``), as do pointers whose lists differ in length.

8. Bars on a log axis (``y.scale: "log"``) rise from the axis's lower bound (a decade). A value, a bound (``min``, ``max``) or a
   reference line that is not positive fails (``a log axis needs positive values``).

14. ``orient: "h"`` on a ``bar`` chart draws horizontal bars: the categories down the left side, each label in full on one line
   right-aligned to the axis, the left margin sized to the longest label, the values along the bottom; grouped series are adjacent
   bars inside a category, reference lines (``axis: "y"``, a vertical line at a value) and intervals (a horizontal stem) follow the
   orientation. ``x`` and ``y`` of the entry keep their meaning (x the categories, y the values and the log scale). It is the form for
   long category names. A figure fails when a label needs more than 45 percent of the width, ``orient`` is neither ``"v"`` nor
   ``"h"``, or the chart is not a bar chart.

13. Tick labels: zero prints ``0`` on every axis. A linear axis prints plain digits (no exponent) below one thousand million, with one
   number of decimals for the whole axis; from one thousand million up (or below 1e-6) it prints the exponent form with one mantissa
   format for the whole axis (``2e10``, ``-5e10``). A log axis has one form: plain numbers when every tick lies within 0.0001 to 1000000, otherwise the exponent form for all its
   ticks (``1e0``, ``1e-5``, ``1e7``), so it reads as one sequence.
   An axis may hold ``tick_factor`` (a positive number such as 1e-6; linear axes only): the tick labels show the value times the
   factor, the data and the geometry do not change, and the figure fails when the axis label holds no unit in parentheses (the
   entry's author states it: ``Provision (CLP thousand million)``).

10. ``chart: "histogram"``: series ``{label, document, edges, counts}`` (pointers; ``edges`` one longer than ``counts``): adjoining bars
   on a numeric x axis (linear, log or date) from the lower bound or zero, several series allowed (the first filled, the others
   outlined). A figure fails when the lists are not one apart (``edges has N values and counts M``), the edges are not numbers strictly
   increasing, or a pointer is missing. A null count leaves no bar and is counted in the description.

9. Dates: an axis may hold ``scale: "date"`` (``min`` and ``max`` ISO strings too). Its values are ISO strings (``YYYY-MM-DD``,
   ``YYYY-MM`` or ``YYYY``, the first day of the period) placed on a time axis in proportion to the days between them, with ticks at
   month, quarter, half-year or year starts (the finest that gives at most nine; more years in steps of 2, 5, 10, 20) labelled in
   the same ISO form (``2020-01``, ``2020``). ``each`` takes an ISO ``x`` and a ``refs`` line an ISO ``value`` on such an axis. A
   string that is not an ISO date fails (``not an ISO date``); dates out of order fail for a ``line`` or ``step`` (the document order is
   the series order), not for ``points``; a null date is a missing point. ``tick_factor`` does not apply to a date axis.

11. ``chart: "box"``: per category five committed numbers, the series ``{label, document, x, min, q1, median, q3, max}`` with pointers
   over one list (``x`` the categories, as for a bar chart, a list of pointers allowed), or ``{label, each: [{document, x, min, q1,
   median, q3, max}, ...]}`` with one number each (``min`` and ``max`` are the ends of the whiskers: they may be the committed 5th and
   95th percentiles). The generator computes no quantile. An optional ``points`` (one list of numbers per category; per item in
   ``each``) draws committed outliers. A box is the series colour at the low opacity of the ``bd`` rule with its outline, the median
   in the ``fg`` colour and the whiskers with caps; grouped series sit side by side; ``orient: "h"`` is allowed. A null box (all five
   null) is absent and counted; the figure fails when the five numbers are not ordered (naming the category), a number is null
   beside others, a pointer is missing or the lists differ in length, an outlier is not a number, a category repeats, or a log axis
   meets a number that is not positive.

12. ``chart: "matrix"``: ``{document, rows, cols, cells, levels}`` beside ``x.label`` (the columns) and ``y.label`` (the rows). ``rows`` and
   ``cols`` are pointers to lists of labels or literal lists; ``cells`` is a pointer to a list of rows of numbers (null allowed),
   or ``{row, col, value}``, three pointers over one list (a cell the list does not hold is ``n/a``). Each cell is filled from the
   ramp of the palette's ``step-1`` to ``step-5`` tokens by level and carries its value as text (up to four significant digits;
   the text is ``accent-fg`` on the cell; a null cell is empty and reads ``n/a``), the column labels follow the rule of
   capability 4, and a legend names the levels. ``levels`` is a list of at most four increasing thresholds (below the first,
   each interval, the last or more); without it the distinct committed values are the levels, when there are at most five. A figure
   fails when the shape of ``cells`` does not fit the labels, a label repeats, a row or column name is unknown or a cell repeats,
   the thresholds are not increasing or more than four, more than five distinct values come without ``levels``, or a value does not
   fit its cell (``does not fit its cell``).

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
from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parent.parent
SVG_NS = "http://www.w3.org/2000/svg"
ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]*$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")
TOKEN_RE = re.compile(r"var\(\s*--([a-z0-9-]+)\s*\)")
BARRED_CLASSES = {"link-only", "unusable"}
CHART_KINDS = ("line", "step", "bar", "points", "histogram", "box", "matrix")
BOX_KEYS = ("min", "q1", "median", "q3", "max")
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
        if fig.get("kind") not in ("architecture", "chart", "diagram"):
            raise FigureError(fid, "kind must be 'architecture', 'chart' or 'diagram'")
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


SELECT_RE = re.compile(r"^\*((?:\[[^\[\]=]+=[^\[\]]*\])+)$")
FILTER_RE = re.compile(r"\[([^\[\]=]+)=([^\[\]]*)\]")
ABSENT = object()


def field_of(item: object, path: list[str]) -> object:
    node = item
    for key in path:
        if not isinstance(node, dict) or key not in node:
            return ABSENT
        node = node[key]
    return node


def same_value(value: object, want: str) -> bool:
    """The comparison of a selector: a number equals its number, anything else compares as text."""
    if number(value):
        try:
            return float(want) == value
        except ValueError:
            return False
    if isinstance(value, str):
        return value == want
    if value is None or isinstance(value, bool):
        return want == json.dumps(value)
    return json.dumps(value, sort_keys=True, separators=(",", ":")) == want


def resolve(fid: str, doc: object, pointer: str) -> object:
    if not isinstance(pointer, str) or not pointer.startswith("/"):
        raise FigureError(fid, f"pointer {pointer!r} must start with '/'")
    segs = [s.replace("~1", "/").replace("~0", "~") for s in pointer.split("/")[1:]]

    def walk(node: object, rest: list[str], trail: str, inside: bool = False) -> object:
        if not rest:
            return node
        if node is None and inside:
            return None   # a null item, or a null met inside an item of a mapped list, is a null value
        seg, tail = rest[0], rest[1:]
        if seg.startswith("*") and seg != "*":
            m = SELECT_RE.match(seg)
            if not m:
                raise FigureError(fid, f"pointer {pointer}: malformed selector {seg!r} (write *[field=value], several allowed)")
            if not isinstance(node, list):
                raise FigureError(fid, f"pointer {pointer} does not resolve: '{seg}' at {trail or '/'} is not a list")
            filters = [(name.split("."), want) for name, want in FILTER_RE.findall(m.group(1))]
            chosen = [(i, item) for i, item in enumerate(node)
                      if all((v := field_of(item, path)) is not ABSENT and same_value(v, want) for path, want in filters)]
            if not chosen:
                raise FigureError(fid, f"pointer {pointer}: the filter {seg} matches no item of the list at {trail or '/'} ({len(node)} items)")
            return [walk(item, tail, f"{trail}/{i}", True) for i, item in chosen]
        if seg == "*":
            if not isinstance(node, list):
                raise FigureError(fid, f"pointer {pointer} does not resolve: '*' at {trail or '/'} is not a list")
            return [walk(item, tail, f"{trail}/{i}", True) for i, item in enumerate(node)]
        if isinstance(node, dict):
            if seg not in node:
                raise FigureError(fid, f"pointer {pointer} does not resolve: no key '{seg}' at {trail or '/'}")
            return walk(node[seg], tail, f"{trail}/{seg}", inside)
        if isinstance(node, list) and seg.isdigit() and int(seg) < len(node):
            return walk(node[int(seg)], tail, f"{trail}/{seg}", inside)
        raise FigureError(fid, f"pointer {pointer} does not resolve: '{seg}' at {trail or '/'}")

    return walk(doc, segs, "")


def number(v: object) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


ISO_DATE = re.compile(r"^(\d{4})(?:-(\d{2})(?:-(\d{2}))?)?$")


def parse_date(fid: str, label: str, value: object) -> float:
    """An ISO date (YYYY-MM-DD, YYYY-MM or YYYY; the first day of the period) as a day number."""
    m = ISO_DATE.match(value) if isinstance(value, str) else None
    try:
        if not m or int(m.group(1)) < 1:
            raise ValueError
        return float(date(int(m.group(1)), int(m.group(2) or 1), int(m.group(3) or 1)).toordinal())
    except ValueError:
        raise FigureError(fid, f"{label}: {value!r} is not an ISO date (YYYY-MM-DD, YYYY-MM or YYYY)") from None


def date_list(fid: str, label: str, pointer: str, value: object) -> list[float | None]:
    if not isinstance(value, list) or not value:
        raise FigureError(fid, f"{label} pointer {pointer} does not resolve to a non-empty list of ISO dates")
    return [None if v is None else parse_date(fid, f"{label} pointer {pointer} at index {i}", v) for i, v in enumerate(value)]


def iso(day: float) -> str:
    return date.fromordinal(int(day)).isoformat()


def date_ticks(lo: float, hi: float) -> tuple[float, float, list[float], list[str]]:
    """Ticks at month, quarter, half-year or year starts (the finest that gives at most nine), the axis running from the first to the last."""
    d0, d1 = date.fromordinal(int(math.floor(lo))), date.fromordinal(int(math.ceil(hi)))
    m0 = d0.year * 12 + d0.month - 1
    m1 = d1.year * 12 + d1.month - 1 + (0 if d1.day == 1 else 1)
    for step in (1, 3, 6, 12, 24, 60, 120, 240, 600):
        a, b = (m0 // step) * step, -(-m1 // step) * step
        if b == a:
            b += step
        if (b - a) // step + 1 <= 9:
            break
    months = list(range(a, b + 1, step))
    labels = [f"{k // 12:04d}" if step >= 12 else f"{k // 12:04d}-{k % 12 + 1:02d}" for k in months]
    days = [float(date(k // 12, k % 12 + 1, 1).toordinal()) for k in months]
    return days[0], days[-1], days, labels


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
    return "0" if float(s) == 0 else s     # zero prints "0" on every axis, whatever the precision of the others


PLAIN_BELOW = 1e9       # a linear axis prints plain digits below one thousand million, the exponent form from there
PLAIN_ABOVE = 1e-6      # and below this magnitude (more than six decimals) the exponent form again


def decade_label(e: int) -> str:
    """10 to the e on a log axis: plain from 0.0001 to 1000000, the exponent form beyond."""
    if 0 <= e <= 6:
        return "1" + "0" * e
    if -4 <= e < 0:
        return "0." + "0" * (-e - 1) + "1"
    return f"1e{e}"


def linear_labels(shown: list[float], decimals: int) -> list[str]:
    """The tick labels of a linear axis: plain digits with one precision, or, from one thousand million up, the exponent form with one
    mantissa format for the whole axis; zero is "0" in both."""
    biggest = max(abs(v) for v in shown)
    if biggest >= PLAIN_BELOW or 0 < biggest < PLAIN_ABOVE:
        p = science_digits(shown)
        return ["0" if v == 0 else f"{v:.{p}e}".replace("e+0", "e").replace("e-0", "e-").replace("e+", "e") for v in shown]
    return [label_number(v, decimals) for v in shown]


def science_digits(values: list[float]) -> int:
    for p in range(4):
        if all(v == 0 or abs(float(f"{v:.{p}e}") - v) <= 1e-9 * abs(v) for v in values):
            return p
    return 3


class Axis:
    """A value axis: linear (nice ticks, one precision) or log (decades), mapped onto a pixel interval."""

    def __init__(self, fid: str, name: str, spec: dict, values: list[float], force_zero: bool = False, extra: list[float] | None = None) -> None:
        self.log = spec.get("scale", "linear") == "log"
        self.date = spec.get("scale", "linear") == "date"
        if spec.get("scale", "linear") not in ("linear", "log", "date"):
            raise FigureError(fid, f"axis {name}: scale must be 'linear', 'log' or 'date'")
        if not values:
            raise FigureError(fid, f"axis {name}: no value to draw")
        if self.date:
            if "tick_factor" in spec:
                raise FigureError(fid, f"axis {name}: tick_factor applies to a linear axis")
            lo = parse_date(fid, f"axis {name} min", spec["min"]) if "min" in spec else min(values)
            hi = parse_date(fid, f"axis {name} max", spec["max"]) if "max" in spec else max(values)
            both = (extra or []) + [lo, hi]
            self.lo, self.hi, self.ticks, self.labels = date_ticks(min(both), max(both))
            self.span = self.hi - self.lo
            return
        factor = 1.0
        if "tick_factor" in spec:
            if not number(spec["tick_factor"]) or spec["tick_factor"] <= 0:
                raise FigureError(fid, f"axis {name}: tick_factor must be a positive number")
            if self.log:
                raise FigureError(fid, f"axis {name}: tick_factor applies to a linear axis")
            factor = float(spec["tick_factor"])
        lo = spec["min"] if number(spec.get("min")) else min(values)
        hi = spec["max"] if number(spec.get("max")) else max(values)
        if force_zero and not self.log and not number(spec.get("min")):
            lo = min(lo, 0.0)
        if force_zero and not self.log and not number(spec.get("max")):
            hi = max(hi, 0.0)
        extra = extra or []
        if extra:   # a reference value outside the axis: the axis grows to include it, whatever bounds the specification fixes
            lo, hi = min(lo, *extra), max(hi, *extra)
        if self.log:
            if lo <= 0 or hi <= 0 or any(v <= 0 for v in values) or any(v <= 0 for v in extra):
                raise FigureError(fid, f"axis {name}: a log axis needs positive values, found {min(values + extra):g}")
            self.lo_e, self.hi_e = decade(lo), decade(hi) + (0 if 10.0 ** decade(hi) == hi else 1)
            if self.hi_e == self.lo_e:
                self.hi_e += 1
            stride = max(1, math.ceil((self.hi_e - self.lo_e) / 7))
            self.ticks = [10.0 ** e for e in range(self.lo_e, self.hi_e + 1, stride)]
            exps = list(range(self.lo_e, self.hi_e + 1, stride))
            # one form per axis: plain numbers when every tick lies within 0.0001 to 1000000, the exponent form (1 as 1e0) for all otherwise
            self.labels = [decade_label(e) for e in exps] if all(-4 <= e <= 6 for e in exps) else [f"1e{e}" for e in exps]
            self.lo, self.hi = 10.0 ** self.lo_e, 10.0 ** self.hi_e
        else:
            self.lo, self.hi, step, decimals = nice_axis(lo, hi)
            self.ticks = tick_values(self.lo, self.hi, step, decimals)
            if factor != 1.0:   # the labels show the value times the factor; the data and the geometry do not change
                step = round(step * factor, 12)
                decimals = max(0, -decade(step))
                self.labels = linear_labels([round(t * factor, decimals + 3) for t in self.ticks], decimals)
            else:
                self.labels = linear_labels(self.ticks, decimals)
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


# rules a figure carries only when it draws the mark (so a figure without it keeps its bytes): the static part, then the colour part
EXTRA_STATIC = {
    "wk": ".wk { stroke-width: 1.5; fill: none; }",
    "bd": ".bd { fill-opacity: 0.18; stroke: none; }",
    "hs": ".hs { stroke-width: 0.8; }",
    "mt": ".mt { font-size: 12px; }",
    "me": ".me { stroke-width: 1; }",
    **{f"m{j}": f".m{j} {{ stroke-width: 1; }}" for j in range(1, 6)},
}
EXTRA_COLOUR = {
    "wk": lambda p: f".wk {{ stroke: {p['fg']}; }}",
    "hs": lambda p: f".hs {{ stroke: {p['surface']}; }}",
    "mt": lambda p: f".mt {{ fill: {p['accent-fg']}; }}",
    "me": lambda p: f".me {{ fill: {p['surface-2']}; stroke: {p['surface']}; }}",
    **{f"m{j}": (lambda j: lambda p: f".m{j} {{ fill: {p[f'step-{j}']}; stroke: {p['surface']}; }}")(j) for j in range(1, 6)},
}


def style_block(pal: dict, used: set[str] | None = None) -> str:
    fonts = {"sans": pal["fonts"]["sans"], "mono": pal["fonts"]["mono"]}
    used = sorted(used or ())
    lines = ["    " + r % fonts for r in STATIC_RULES] + ["    " + EXTRA_STATIC[k] for k in used]

    def colours(mode: str) -> list[str]:
        return css_rules(pal, mode) + [EXTRA_COLOUR[k](pal[mode]) for k in used if k in EXTRA_COLOUR]

    lines += ["    " + r for r in colours("light")]
    lines.append("    @media (prefers-color-scheme: dark) {")
    lines += ["      " + r for r in colours("dark")]
    lines.append("    }")
    return "\n".join(lines)


LABEL_PX = 11           # the font size of a tick label
LABEL_LINE = 13         # the pitch of a wrapped label
MAX_WRAP = 3            # a wrapped label has at most three lines
MAX_ROTATED_SHARE = 0.4  # the rotated labels take at most this share of the plot height
ROTATIONS = (45, 60, 75, 90)
FLAT_BLOCK = 22         # the room one line of labels takes below the plot, with its descent


class CategoryLabels:
    """How the labels of a category axis are drawn. One line each when every one fits its band (the longest label within 92 percent of
    it); otherwise each wrapped on spaces into at most three lines; otherwise all rotated by one angle with the anchor at the end.
    Never a label dropped: when even rotation cannot hold one, the figure fails naming it."""

    def __init__(self, fid: str, names: list[str], band: float, first_x: float, pw: float, ph: float) -> None:
        self.names = names
        self.band = band
        self.mode = "flat"
        self.lines: list[list[str]] = [[c] for c in names]
        self.angle = 0
        longest = max(names, key=lambda c: tw(c, LABEL_PX))
        if math.ceil(tw(longest, LABEL_PX) * len(names) / (pw * 0.92)) <= 1:
            self.block = FLAT_BLOCK
            return
        wrapped = [self.wrap(c, band * 0.92) for c in names]
        if all(w is not None for w in wrapped):
            self.mode, self.lines = "wrap", wrapped
            self.block = FLAT_BLOCK + (max(len(w) for w in wrapped) - 1) * LABEL_LINE
            return
        self.mode = "rotate"
        if band < LABEL_PX + 2:
            raise FigureError(fid, f"the label {names[0]!r} does not fit: {len(names)} categories leave {band:.0f} px per label, too narrow even rotated; the entry should use orient: \"h\" (horizontal bars)")
        width = max(tw(c, LABEL_PX) for c in names)
        # one angle for the figure: the shallowest of 45, 60, 75 and 90 degrees at which the bands (one line pitch apart), the left edge
        # of the figure and the room below the plot all hold every label
        problem = ""
        for angle in ROTATIONS:
            rad = math.radians(angle)
            if band < LABEL_PX * 1.2 / math.sin(rad):
                problem = f"the label {names[0]!r} does not fit: {len(names)} categories leave {band:.0f} px per label, too narrow even rotated"
                continue
            if width * math.sin(rad) > MAX_ROTATED_SHARE * ph:
                problem = f"the label {longest!r} does not fit: rotated by {angle} degrees it needs {width * math.sin(rad):.0f} px below the plot (at most {int(MAX_ROTATED_SHARE * 100)} percent of its height, {MAX_ROTATED_SHARE * ph:.0f} px)"
                continue
            off = next((c for i, c in enumerate(names) if first_x + i * band + 3 - tw(c, LABEL_PX) * math.cos(rad) < 6), None)
            if off is not None:
                problem = f"the label {off!r} does not fit: rotated by {angle} degrees it would leave the figure on the left"
                continue
            self.angle, problem = angle, ""
            break
        if problem:
            raise FigureError(fid, problem + '; the entry should use orient: "h" (horizontal bars) for long category names')
        self.block = int(math.ceil(width * math.sin(math.radians(self.angle)))) + 8 + 14

    @staticmethod
    def wrap(name: str, room: float) -> list[str] | None:
        lines: list[str] = []
        for word in name.split():
            if tw(word, LABEL_PX) > room:
                return None
            if lines and tw(lines[-1] + " " + word, LABEL_PX) <= room:
                lines[-1] += " " + word
            else:
                lines.append(word)
        return lines if 1 <= len(lines) <= MAX_WRAP else None

    def svg(self, left: float, plot_bottom: float) -> list[str]:
        out = []
        for i, lines in enumerate(self.lines):
            x = left + (i + 0.5) * self.band
            if self.mode == "flat":
                out.append(f'<text class="tk" x="{n(x)}" y="{plot_bottom + 16}" text-anchor="middle">{escape(lines[0])}</text>')
            elif self.mode == "wrap":
                parts = "".join(f'<tspan x="{n(x)}" y="{plot_bottom + 16 + k * LABEL_LINE}">{escape(line + (" " if k < len(lines) - 1 else ""))}</tspan>' for k, line in enumerate(lines))
                out.append(f'<text class="tk" text-anchor="middle">{parts}</text>')
            else:
                y = plot_bottom + 12
                out.append(f'<text class="tk" x="{n(x + 3)}" y="{n(y)}" text-anchor="end" transform="rotate(-{self.angle} {n(x + 3)} {n(y)})">{escape(lines[0])}</text>')
        return out


def whisker(cx: float, y_lo: float, y_hi: float) -> str:
    """An interval at x = cx: a stem from lo to hi with a cap of 3 px each side at both ends."""
    return (f'<path class="wk" d="M{n(cx)} {n(y_lo)} V{n(y_hi)} M{n(cx - 3)} {n(y_hi)} H{n(cx + 3)} M{n(cx - 3)} {n(y_lo)} H{n(cx + 3)}"/>')


def band_path(kind: str, seg: list[tuple[float, float, float]]) -> str:
    """The closed band of a line or step: x with its pixel y at hi and at lo, forward along hi and back along lo."""
    if kind == "line":
        up = " ".join(f"L{n(x)} {n(hi)}" for x, hi, lo in seg[1:])
        down = " ".join(f"L{n(x)} {n(lo)}" for x, hi, lo in reversed(seg))
        return f"M{n(seg[0][0])} {n(seg[0][1])} {up} {down} Z"
    up = " ".join(f"H{n(b[0])} V{n(b[1])}" for a, b in zip(seg, seg[1:]))
    down = " ".join(f"V{n(a[2])} H{n(a[0])}" for a, b in zip(seg[:-1][::-1], seg[1:][::-1]))
    return f"M{n(seg[0][0])} {n(seg[0][1])} {up} V{n(seg[-1][2])} {down} Z"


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


def one_number(fid: str, label: str, pointer: str, doc: object) -> float | None:
    """The single number (or null) a pointer without a '*' names."""
    value = resolve(fid, doc, pointer)
    if isinstance(value, list):
        raise FigureError(fid, f"{label} pointer {pointer} must name one number, not a list (no '*' here)")
    if value is None:
        return None
    if not number(value):
        raise FigureError(fid, f"{label} pointer {pointer} holds a non-numeric value {value!r}")
    return float(value)


def category_names(fid: str, label: str, doc: object, xp: object) -> list[str]:
    """The categories of a series: the values a pointer maps over, or, for a list of pointers, the values of each joined by ', '.
    A category that repeats fails: each category is one bar."""
    pointers = xp if isinstance(xp, list) else [xp]
    if not pointers:
        raise FigureError(fid, f"series {label}: x must be a pointer or a non-empty list of pointers")
    columns = []
    for pointer in pointers:
        cats = resolve(fid, doc, pointer)
        if not isinstance(cats, list) or not cats or any(c is None or isinstance(c, (bool, list, dict)) for c in cats):
            raise FigureError(fid, f"series {label}: categories {pointer} must resolve to a non-empty list of names")
        columns.append([str(c) for c in cats])
    if any(len(c) != len(columns[0]) for c in columns):
        raise FigureError(fid, f"series {label}: the pointers of a composite category resolve to lists of unequal length ({', '.join(str(len(c)) for c in columns)})")
    names = [", ".join(parts) for parts in zip(*columns)]
    dup = next((c for c in names if names.count(c) > 1), None)
    if dup is not None:
        raise FigureError(fid, f"series {label}: duplicate category {dup!r} (each category is one bar; add a pointer to the composite to tell them apart)")
    return names


class Series:
    def __init__(self, fid: str, idx: int, spec: dict, docs: Documents, fig: dict, categorical: bool, hist: bool = False, box: bool = False) -> None:
        if not isinstance(spec, dict):
            raise FigureError(fid, f"series {idx + 1} is not an object")
        self.label = check_text(fid, f"series {idx + 1} label", spec.get("label"), 60)
        self.idx = idx
        self.docs: list[tuple[str, str]] = []   # every document this series reads, with its hash, in first-use order

        def read(rel: object) -> object:
            doc, digest = docs.get(fid, rel)
            licence_check(fid, rel, doc, fig)
            if (rel, digest) not in self.docs:
                self.docs.append((rel, digest))
            return doc

        self.los: list[float | None] | None = None   # the interval, when the series has one: lo and hi beside y
        self.his: list[float | None] | None = None
        if box:
            self.from_box(fid, spec, read)
            self.check_interval(fid)
            return
        if "each" in spec:
            self.from_each(fid, spec, read, categorical, fig)
            self.check_interval(fid)
            return
        doc = read(spec.get("document"))
        if hist:
            self.from_histogram(fid, spec, doc)
            return
        xp, yp = spec.get("x"), spec.get("y")
        xdate, ydate = ((fig.get(k) or {}).get("scale") == "date" for k in ("x", "y"))
        def listing(is_date):
            return date_list if is_date else numeric_list
        if categorical:
            self.cats = category_names(fid, self.label, doc, xp)
        else:
            self.xs = listing(xdate)(fid, f"series {self.label} x", xp, resolve(fid, doc, xp))
        self.ys = listing(ydate)(fid, f"series {self.label} y", yp, resolve(fid, doc, yp))
        xn = len(self.cats) if categorical else len(self.xs)
        if xn != len(self.ys):
            raise FigureError(fid, f"series {self.label}: x has {xn} values and y has {len(self.ys)} (series of unequal length)")
        if not categorical:
            self.points = [(x, y) for x, y in zip(self.xs, self.ys)]
            self.missing = sum(1 for x, y in self.points if x is None or y is None)
        else:
            self.points = []
            self.missing = sum(1 for y in self.ys if y is None)
        if ("lo" in spec) != ("hi" in spec):
            raise FigureError(fid, f"series {self.label}: 'lo' and 'hi' go together")
        if "lo" in spec:
            self.los = numeric_list(fid, f"series {self.label} lo", spec["lo"], resolve(fid, doc, spec["lo"]))
            self.his = numeric_list(fid, f"series {self.label} hi", spec["hi"], resolve(fid, doc, spec["hi"]))
            if not len(self.los) == len(self.his) == len(self.ys):
                raise FigureError(fid, f"series {self.label}: y has {len(self.ys)} values, lo {len(self.los)} and hi {len(self.his)} (series of unequal length)")
        self.check_interval(fid)

    def from_box(self, fid: str, spec: dict, read) -> None:
        """A box series: per category the five committed numbers min, q1, median, q3, max (the generator computes no quantile), given as
        pointers over one list, or point by point through each; optional committed outliers (points)."""
        name = f"series {self.label}"
        cats: list[str] = []
        five: list[list[float | None]] = [[] for _ in BOX_KEYS]
        outs: list[list[float]] = []

        def outliers(where: str, value: object) -> list[float]:
            if value is None:
                return []
            if not isinstance(value, list) or any(not number(v) for v in value):
                raise FigureError(fid, f"{name}: the outliers {where} must be a list of numbers (an outlier is a committed number)")
            return [float(v) for v in value]

        if "each" in spec:
            if any(k in spec for k in ("document", "x", "points") + BOX_KEYS):
                raise FigureError(fid, f"{name} mixes 'each' with document, x or the box pointers: use one form")
            items = spec["each"]
            if not isinstance(items, list) or not items:
                raise FigureError(fid, f"{name}: 'each' must be a non-empty list of {{document, x, min, q1, median, q3, max}}")
            for i, item in enumerate(items):
                if not isinstance(item, dict):
                    raise FigureError(fid, f"{name}: each[{i}] is not an object")
                doc = read(item.get("document"))
                cats.append(check_text(fid, f"{name} each[{i}] category (x)", item.get("x"), 60))
                for k, key in enumerate(BOX_KEYS):
                    if not isinstance(item.get(key), str):
                        raise FigureError(fid, f"{name} each[{i}] needs a '{key}' pointer")
                    five[k].append(one_number(fid, f"{name} each[{i}] {key}", item[key], doc))
                outs.append(outliers(f"of each[{i}]", resolve(fid, doc, item["points"]) if "points" in item else None))
            dup = next((c for c in cats if cats.count(c) > 1), None)
            if dup is not None:
                raise FigureError(fid, f"{name}: duplicate category {dup!r} (each category is one box)")
        else:
            doc = read(spec.get("document"))
            cats = category_names(fid, self.label, doc, spec.get("x"))
            for k, key in enumerate(BOX_KEYS):
                if not isinstance(spec.get(key), str):
                    raise FigureError(fid, f"{name} needs a '{key}' pointer")
                five[k] = numeric_list(fid, f"{name} {key}", spec[key], resolve(fid, doc, spec[key]))
                if len(five[k]) != len(cats):
                    raise FigureError(fid, f"{name}: x has {len(cats)} values and {key} has {len(five[k])} (series of unequal length)")
            if "points" in spec:
                found = resolve(fid, doc, spec["points"])
                if not isinstance(found, list) or len(found) != len(cats):
                    raise FigureError(fid, f"{name}: points {spec['points']} must give one list of outliers per category (series of unequal length)")
                outs = [outliers(f"of {c!r}", v) for c, v in zip(cats, found)]
            else:
                outs = [[] for _ in cats]
        boxes: list[tuple[float, ...] | None] = []
        for i, c in enumerate(cats):
            nums = [five[k][i] for k in range(5)]
            if all(v is None for v in nums):
                boxes.append(None)
                continue
            if any(v is None for v in nums):
                raise FigureError(fid, f"{name}: the box of {c!r} is partly null (its five numbers are all numbers or all null)")
            if any(b < a for a, b in zip(nums, nums[1:])):
                raise FigureError(fid, f"{name}: the five numbers of {c!r} are not ordered (min <= q1 <= median <= q3 <= max): {', '.join(f'{v:g}' for v in nums)}")
            boxes.append(tuple(nums))
        self.cats, self.boxes, self.outs = cats, boxes, outs
        self.ys = [b[2] if b else None for b in boxes]
        self.points = []
        self.missing = sum(1 for b in boxes if b is None)

    def from_histogram(self, fid: str, spec: dict, doc: object) -> None:
        """A histogram series: {edges, counts} pointers, edges strictly increasing and one longer than counts."""
        for key in ("edges", "counts"):
            if not isinstance(spec.get(key), str):
                raise FigureError(fid, f"series {self.label}: a histogram series needs a '{key}' pointer")
        edges = numeric_list(fid, f"series {self.label} edges", spec["edges"], resolve(fid, doc, spec["edges"]))
        counts = numeric_list(fid, f"series {self.label} counts", spec["counts"], resolve(fid, doc, spec["counts"]))
        if len(edges) != len(counts) + 1:
            raise FigureError(fid, f"series {self.label}: edges has {len(edges)} values and counts {len(counts)} (edges must be one longer than counts)")
        if any(e is None for e in edges) or any(b <= a for a, b in zip(edges, edges[1:])):
            raise FigureError(fid, f"series {self.label}: the edges must be numbers strictly increasing")
        self.xs, self.ys, self.points = edges, counts, []
        self.missing = sum(1 for c in counts if c is None)

    def check_interval(self, fid: str) -> None:
        """Every interval holds its value: lo at or below y, hi at or above it; both null leaves no whisker, one null fails."""
        if self.los is None:
            return
        for i, (y, lo, hi) in enumerate(zip(self.ys, self.los, self.his)):
            if y is None:
                continue
            if (lo is None) != (hi is None):
                raise FigureError(fid, f"series {self.label}: the interval at index {i} is null on one side (lo and hi are both null or both numbers)")
            if lo is not None and lo > y:
                raise FigureError(fid, f"series {self.label}: lo {lo:g} is above y {y:g} at index {i}")
            if hi is not None and hi < y:
                raise FigureError(fid, f"series {self.label}: hi {hi:g} is below y {y:g} at index {i}")

    def from_each(self, fid: str, spec: dict, read, categorical: bool, fig: dict) -> None:
        """One value from each of several documents: each point is {document, x (its literal category), y (a pointer to one number)}."""
        if any(k in spec for k in ("document", "x", "y")):
            raise FigureError(fid, f"series {self.label} mixes 'each' with document, x or y: use one form")
        items = spec["each"]
        if not isinstance(items, list) or not items:
            raise FigureError(fid, f"series {self.label}: 'each' must be a non-empty list of {{document, x, y}}")
        xs: list[object] = []
        ys: list[float | None] = []
        los: list[float | None] = []
        his: list[float | None] = []
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                raise FigureError(fid, f"series {self.label}: each[{i}] is not an object")
            doc = read(item.get("document"))
            x = item.get("x")
            if categorical:
                x = check_text(fid, f"series {self.label} each[{i}] category (x)", x, 60)
            elif (fig.get("x") or {}).get("scale") == "date":
                x = parse_date(fid, f"series {self.label} each[{i}] x", x)
            elif not number(x):
                raise FigureError(fid, f"series {self.label} each[{i}]: x must be a number on a numeric chart")
            xs.append(x)
            ys.append(one_number(fid, f"series {self.label} each[{i}] y", item.get("y"), doc))
            if ("lo" in item) != ("hi" in item):
                raise FigureError(fid, f"series {self.label} each[{i}]: 'lo' and 'hi' go together")
            if "lo" in item:
                los.append(one_number(fid, f"series {self.label} each[{i}] lo", item["lo"], doc))
                his.append(one_number(fid, f"series {self.label} each[{i}] hi", item["hi"], doc))
        if los or his:
            if len(los) != len(items):
                raise FigureError(fid, f"series {self.label}: every point of 'each' carries lo and hi, or none does")
            self.los, self.his = los, his
        if categorical:
            dup = sorted({c for c in xs if xs.count(c) > 1})
            if dup:
                raise FigureError(fid, f"series {self.label}: duplicate category {dup[0]!r} (each category is one bar)")
            self.cats = [str(x) for x in xs]
            self.points = []
            self.missing = sum(1 for y in ys if y is None)
        else:
            self.xs = [float(x) for x in xs]
            self.points = list(zip(self.xs, ys))
            self.missing = sum(1 for y in ys if y is None)
        self.ys = ys


REF_DASHES = ("", "9 3", "1.5 3", "9 3 2 3")   # the pattern of the k-th reference line: the first keeps the class's, the others tell apart


def ref_dash(k: int) -> str:
    dash = REF_DASHES[k % len(REF_DASHES)]
    return f' style="stroke-dasharray: {dash}"' if dash else ""


def read_refs(fid: str, fig: dict, docs: Documents, cat: bool) -> list[tuple[str, float, str, tuple[str, str] | None]]:
    """The reference lines of an entry: (axis, value, label, the document read when the value is a pointer)."""
    refs = fig.get("refs")
    if refs is None:
        return []
    if not isinstance(refs, list) or not refs:
        raise FigureError(fid, "refs must be a non-empty list of {axis, value, label}")
    out = []
    for i, ref in enumerate(refs):
        if not isinstance(ref, dict):
            raise FigureError(fid, f"refs[{i}] is not an object")
        axis = ref.get("axis")
        if axis not in ("x", "y"):
            raise FigureError(fid, f"refs[{i}]: axis must be 'x' or 'y'")
        if axis == "x" and cat:
            raise FigureError(fid, f"refs[{i}]: a category chart has categories on x: a reference line is axis 'y' only")
        label = check_text(fid, f"refs[{i}] label", ref.get("label"), 60)
        value, used = ref.get("value"), None
        if isinstance(value, dict):
            rel = value.get("document")
            doc, digest = docs.get(fid, rel)
            licence_check(fid, rel, doc, fig)
            used = (rel, digest)
            value = one_number(fid, f"refs[{i}] value", value.get("pointer"), doc)
            if value is None:
                raise FigureError(fid, f"refs[{i}]: the value of the reference line is null in the document")
        elif (fig.get(axis) or {}).get("scale") == "date":
            value = parse_date(fid, f"refs[{i}] value", value)
        elif not number(value):
            raise FigureError(fid, f"refs[{i}]: value must be a number or {{document, pointer}}")
        if any(o[0] == axis and o[1] == float(value) and o[2] == label for o in out):
            raise FigureError(fid, f"refs[{i}]: the reference line {label!r} appears twice")
        out.append((axis, float(value), label, used))
    return out


def legend_rows(entries: list[tuple[str, str, int]], pw: float) -> list[list[tuple[str, str, int, float]]]:
    """The legend entries (label, kind, index) laid in rows no wider than the plot, each with its offset in the row."""
    rows: list[list[tuple[str, str, int, float]]] = [[]]
    cursor = 0.0
    for label, ekind, idx in entries:
        width = 32 + tw(label, 11)
        if rows[-1] and cursor + width > pw:
            rows.append([])
            cursor = 0.0
        rows[-1].append((label, ekind, idx, cursor))
        cursor += width + 18
    return rows


def caption_lines(fid: str, series: list["Series"], refs: list, W: int, left: int) -> list[str]:
    """One caption line per document the figure reads (its series and its reference values), with the first 12 hex digits of its hash."""
    docs_used: list[tuple[str, str]] = []
    for s in series:
        for used in s.docs:
            if used not in docs_used:
                docs_used.append(used)
    for ref in refs:
        if ref[3] is not None and ref[3] not in docs_used:
            docs_used.append(ref[3])
    captions = [f"Source: {rel}, sha256 {digest[:12]}" for rel, digest in docs_used]
    for c in captions:
        if tw(c, 10) > W - left - 12:
            raise FigureError(fid, f"the caption line {c!r} does not fit the figure width")
    return captions


def legend_svg(add, rows: list[list[tuple[str, str, int, float]]], left: float, legend_top: float, L: dict) -> None:
    for r, row in enumerate(rows):
        y = legend_top + r * L["legend_row"]
        for label, ekind, idx, dx in row:
            x = left + dx
            if ekind == "bar":
                add(f'<rect class="fs{idx}" x="{n(x)}" y="{y - 8}" width="22" height="9"/>')
            elif ekind == "cell":
                add(f'<rect class="m{idx + 1}" x="{n(x)}" y="{y - 8}" width="22" height="9"/>')
            elif ekind == "hout":
                add(f'<rect class="ls{idx}" fill="none" stroke-width="1.5" x="{n(x)}" y="{y - 8}" width="22" height="9"/>')
            elif ekind == "ref":
                add(f'<line class="rf"{ref_dash(idx)} x1="{n(x)}" y1="{y - 4}" x2="{n(x + 22)}" y2="{y - 4}"/>')
            elif ekind == "points":
                add(marker(idx % 4, x + 11, y - 4, f"fs{idx}"))
            else:
                dash = f' stroke-dasharray="{DASHES[idx % len(DASHES)]}"' if DASHES[idx % len(DASHES)] else ""
                add(f'<line class="ls{idx}" stroke-width="2"{dash} x1="{n(x)}" y1="{y - 4}" x2="{n(x + 22)}" y2="{y - 4}"/>')
            add(f'<text class="lb lg" x="{n(x + 28)}" y="{y}">{escape(label)}</text>')


UNIT_RE = re.compile(r"\([^()]+\)")


def check_tick_factor(fid: str, name: str, spec: dict, label: str) -> None:
    """An axis with a tick_factor shows scaled labels: its title must state the unit in parentheses (the entry's author writes it)."""
    if "tick_factor" in spec and not UNIT_RE.search(label):
        raise FigureError(fid, f"axis {name}: tick_factor scales the tick labels, so the axis label {label!r} must state the unit in parentheses, for example 'Provision (CLP thousand million)'")


def box_svg(idx: int, box: tuple[float, ...], outs: list[float], c: float, w: float, val, horizontal: bool) -> list[str]:
    """One box at the centre c of its category, w thick, along a value axis mapped by val: the filled box (the series colour at the
    low opacity of the bd rule) and its outline, the median, the whiskers to min and max with caps, and the committed outliers."""
    def at(v: float, off: float) -> tuple[float, float]:
        return (val(v), c + off) if horizontal else (c + off, val(v))

    def frame(a: float, b: float) -> str:
        (x0, y0), (x1, y1) = at(a, -w / 2), at(b, w / 2)
        return f'x="{n(min(x0, x1))}" y="{n(min(y0, y1))}" width="{n(abs(x1 - x0))}" height="{n(abs(y1 - y0))}"'

    def pt(v: float, off: float) -> str:
        x, y = at(v, off)
        return f"{n(x)} {n(y)}"

    mn, q1, md, q3, mx = box
    out = [f'<rect class="fs{idx} bd" {frame(q1, q3)}/>', f'<rect class="ls{idx}" fill="none" stroke-width="1.5" {frame(q1, q3)}/>',
           f'<path class="wk" d="M{pt(md, -w / 2)} L{pt(md, w / 2)}"/>',
           f'<path class="ls{idx}" fill="none" stroke-width="1.5" d="M{pt(q1, 0)} L{pt(mn, 0)} M{pt(mn, -w / 4)} L{pt(mn, w / 4)} M{pt(q3, 0)} L{pt(mx, 0)} M{pt(mx, -w / 4)} L{pt(mx, w / 4)}"/>']
    for o in outs:
        x, y = at(o, 0)
        out.append(f'<circle class="fs{idx}" cx="{n(x)}" cy="{n(y)}" r="2.4"/>')
    return out


def whisker_h(cy: float, x_lo: float, x_hi: float) -> str:
    """An interval at y = cy of a horizontal bar: a stem from lo to hi with a cap of 3 px each side at both ends."""
    return (f'<path class="wk" d="M{n(x_lo)} {n(cy)} H{n(x_hi)} M{n(x_lo)} {n(cy - 3)} V{n(cy + 3)} M{n(x_hi)} {n(cy - 3)} V{n(cy + 3)}"/>')


H_LABEL_SHARE = 0.45    # the category labels of a horizontal bar chart take at most this share of the figure width


def build_hbar(fig: dict, series: list[Series], refs: list, yspec: dict, ydata: list[float], yrefs: list[float], xlabel: str, ylabel: str, pal: dict) -> tuple[str, str]:
    """A bar chart with the categories down the left side, each label in full on one line, and the values along the bottom. x and y of the
    entry keep their meaning (x the categories, y the values); only the drawing turns."""
    fid = fig["id"]
    L = pal["layout"]
    W, right, top = L["width"], L["right"], L["top"]
    names = series[0].cats
    longest = max(names, key=lambda c: tw(c, LABEL_PX))
    left = max(L["left"], math.ceil(tw(longest, LABEL_PX)) + 36)
    if left > H_LABEL_SHARE * W:
        raise FigureError(fid, f"the label {longest!r} does not fit: it needs {left} px of margin, over {int(H_LABEL_SHARE * 100)} percent of the width ({int(H_LABEL_SHARE * W)} px)")
    pw = W - left - right
    nser = len(series)
    ph = max(150, len(names) * (13 * nser + 9))
    band = ph / len(names)
    axis = Axis(fid, "y", yspec, ydata, force_zero=fig.get("chart") != "box", extra=yrefs)

    def px(v: float) -> float:
        return left + axis.frac(v) * pw

    entries = [(s.label, "bar", s.idx) for s in series] + [(label, "ref", k) for k, (_, _, label, _) in enumerate(refs)]
    rows = legend_rows(entries, pw)
    captions = caption_lines(fid, series, refs, W, left)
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
    add(f'<clipPath id="pl"><rect x="{left - 5}" y="{top - 5}" width="{pw + 10}" height="{ph + 10}"/></clipPath>')
    for v, lab in zip(axis.ticks, axis.labels):
        x = px(v)
        add(f'<line class="gr" x1="{n(x)}" y1="{top}" x2="{n(x)}" y2="{plot_bottom}"/>')
        add(f'<text class="tk" x="{n(x)}" y="{plot_bottom + 16}" text-anchor="middle">{escape(lab)}</text>')
    for i, name in enumerate(names):
        add(f'<text class="tk" x="{left - 8}" y="{n(top + (i + 0.5) * band + 4)}" text-anchor="end">{escape(name)}</text>')
    add(f'<line class="ax" x1="{left}" y1="{top}" x2="{left}" y2="{plot_bottom}"/>')
    add(f'<line class="ax" x1="{left}" y1="{plot_bottom}" x2="{left + pw}" y2="{plot_bottom}"/>')
    add(f'<text class="lb" x="{n(left + pw / 2)}" y="{plot_bottom + 38}" text-anchor="middle">{escape(ylabel)}</text>')
    add(f'<text class="lb" x="16" y="{n(top + ph / 2)}" text-anchor="middle" transform="rotate(-90 16 {n(top + ph / 2)})">{escape(xlabel)}</text>')
    add('<g clip-path="url(#pl)">')
    for k, (ax, value, label, _) in enumerate(refs):
        add(f'<line class="rf"{ref_dash(k)} x1="{n(px(value))}" y1="{top}" x2="{n(px(value))}" y2="{plot_bottom}"/>')
    notes: list[str] = []
    used_styles: set[str] = set()
    group = band * 0.8
    each = group / nser
    base = px(axis.lo) if axis.log else px(max(axis.lo, min(0.0, axis.hi)))
    for s in series:
        if fig.get("chart") == "box":
            for i, b in enumerate(s.boxes):
                if b is not None:
                    for el in box_svg(s.idx, b, s.outs[i], top + i * band + (band - group) / 2 + s.idx * each + max(each - 1, 1) / 2, max(each - 1, 1) * 0.7, px, True):
                        add(el)
            used_styles.update(("wk", "bd"))
            if s.missing:
                notes.append(f"Series '{s.label}' has {s.missing} missing value{'s' if s.missing != 1 else ''} (null in the document); no box is drawn there.")
            continue
        for i, v in enumerate(s.ys):
            if v is None:
                continue
            y0 = top + i * band + (band - group) / 2 + s.idx * each
            x1 = px(v)
            add(f'<rect class="fs{s.idx}" x="{n(min(x1, base))}" y="{n(y0)}" width="{n(max(abs(x1 - base), 0.5))}" height="{n(max(each - 1, 1))}"/>')
            if s.los is not None and s.los[i] is not None:
                add(whisker_h(y0 + max(each - 1, 1) / 2, px(s.los[i]), px(s.his[i])))
                used_styles.add("wk")
        if s.missing:
            notes.append(f"Series '{s.label}' has {s.missing} missing value{'s' if s.missing != 1 else ''} (null in the document); no bar is drawn there.")
    for ax, value, label, _ in refs:
        notes.append(f"A dashed reference line, {label}, lies at {ax} = {n(value)}.")
    add("</g>")
    legend_svg(add, rows, left, legend_top, L)
    for i, c in enumerate(captions):
        add(f'<text class="cp" x="{left}" y="{caption_top + (i + 1) * L["caption_row"] - 3}">{escape(c)}</text>')
    description = " ".join([fig["alt"].strip()] + notes)
    return assemble(fig, pal, W, height, out, description, style=style_block(pal, used_styles)), description


def label_list(fid: str, what: str, spec: object, doc: object) -> list[str]:
    """The row or column labels of a matrix: a pointer to a list of labels, or the literal list."""
    value = resolve(fid, doc, spec) if isinstance(spec, str) else spec
    if not isinstance(value, list) or not value or any(v is None or isinstance(v, (bool, list, dict)) for v in value):
        raise FigureError(fid, f"{what} must be a pointer to a non-empty list of labels, or a literal list of them")
    labels = [str(v) for v in value]
    dup = next((c for c in labels if labels.count(c) > 1), None)
    if dup is not None:
        raise FigureError(fid, f"duplicate {what[:-1] if what.endswith('s') else what} label {dup!r}")
    return labels


MAX_LEVELS = 5          # the ramp has the palette's five step tokens
CELL_H = 28


def build_matrix(fig: dict, docs: Documents, pal: dict) -> tuple[str, str]:
    """A matrix of committed numbers: row and column labels, one cell per (row, column) filled from the ramp of the palette's step tokens by
    level, each cell carrying its value as text (colour is never the only carrier), and a legend that names the levels."""
    fid = fig["id"]
    xlabel = check_text(fid, "x.label", (fig.get("x") or {}).get("label"), 90)
    ylabel = check_text(fid, "y.label", (fig.get("y") or {}).get("label"), 90)
    rel = fig.get("document")
    doc, digest = docs.get(fid, rel)
    licence_check(fid, rel, doc, fig)
    rows, cols = label_list(fid, "rows", fig.get("rows"), doc), label_list(fid, "cols", fig.get("cols"), doc)
    spec = fig.get("cells")
    grid: list[list[float | None]] = [[None] * len(cols) for _ in rows]
    if isinstance(spec, dict):
        if not all(isinstance(spec.get(k), str) for k in ("row", "col", "value")):
            raise FigureError(fid, "cells as pointers needs row, col and value (three pointers over one list)")
        parts = [resolve(fid, doc, spec[k]) for k in ("row", "col", "value")]
        if any(not isinstance(p, list) for p in parts) or len({len(p) for p in parts}) != 1:
            raise FigureError(fid, "the row, col and value pointers must resolve to lists of the same length")
        seen: set[tuple[int, int]] = set()
        for r, c, v in zip(*parts):
            if str(r) not in rows or str(c) not in cols:
                raise FigureError(fid, f"a cell names no row {str(r)!r} or no column {str(c)!r} among the labels")
            at = (rows.index(str(r)), cols.index(str(c)))
            if at in seen:
                raise FigureError(fid, f"the cell ({r}, {c}) appears twice in the list")
            seen.add(at)
            if v is not None and not number(v):
                raise FigureError(fid, f"the cell ({r}, {c}) holds a non-numeric value {v!r}")
            grid[at[0]][at[1]] = None if v is None else float(v)
    else:
        found = resolve(fid, doc, spec)
        if not isinstance(found, list) or any(not isinstance(r, list) for r in found) or any(v is not None and not number(v) for r in found if isinstance(r, list) for v in r):
            raise FigureError(fid, f"cells {spec} must be a list of rows of numbers (or null)")
        if len(found) != len(rows) or any(len(r) != len(cols) for r in found):
            raise FigureError(fid, f"cells has {len(found)} rows and {len(found[0]) if found else 0} columns, the labels give {len(rows)} rows and {len(cols)} columns")
        grid = [[None if v is None else float(v) for v in r] for r in found]
    values = sorted({v for r in grid for v in r if v is not None})
    if not values:
        raise FigureError(fid, "no value to draw: every cell is null")
    levels = fig.get("levels")
    if levels is not None:
        if not isinstance(levels, list) or any(not number(t) for t in levels):
            raise FigureError(fid, "levels must be a list of numbers (the thresholds between the levels)")
        if len(levels) > MAX_LEVELS - 1:
            raise FigureError(fid, f"levels lists {len(levels)} thresholds, at most {MAX_LEVELS - 1} (the ramp has {MAX_LEVELS} steps)")
        if any(b <= a for a, b in zip(levels, levels[1:])):
            raise FigureError(fid, "the thresholds of levels must be strictly increasing")
        names = ([f"below {num_text(levels[0])}"] + [f"{num_text(a)} to below {num_text(b)}" for a, b in zip(levels, levels[1:])] + [f"{num_text(levels[-1])} or more"]) if levels else [""]
        def klass(v):
            return sum(1 for t in levels if v >= t)
    else:
        if len(values) > MAX_LEVELS:
            raise FigureError(fid, f"{len(values)} distinct values and no 'levels': a matrix with more than five distinct values needs levels (thresholds)")
        names = [num_text(v) for v in values]
        def klass(v):
            return values.index(v)
    L = pal["layout"]
    W, right, top = L["width"], L["right"], L["top"]
    left = max(L["left"], math.ceil(max(tw(r, LABEL_PX) for r in rows)) + 8 + 28)
    pw = W - left - right
    cw, ph = pw / len(cols), CELL_H * len(rows)
    def text_of(v):
        return "n/a" if v is None else num_text(v)
    for i, r in enumerate(grid):
        for j, v in enumerate(r):
            if tw(text_of(v), 12) > cw - 4:
                raise FigureError(fid, f"the value {text_of(v)!r} of the cell ({rows[i]}, {cols[j]}) does not fit its cell ({cw:.0f} px wide)")
    labels = CategoryLabels(fid, cols, cw, left + cw / 2, pw, ph)
    entries = [(name, "cell", j) for j, name in enumerate(names)]
    rows_l = legend_rows(entries, pw)
    from types import SimpleNamespace
    captions = caption_lines(fid, [SimpleNamespace(docs=[(rel, digest)])], [], W, left)
    if tw(fig["title"], 15) > W - 32:
        raise FigureError(fid, "the title does not fit the figure width")
    plot_bottom = top + ph
    extra = labels.block - FLAT_BLOCK
    legend_top = plot_bottom + 56 + extra
    caption_top = legend_top + len(rows_l) * L["legend_row"] + 8
    height = caption_top + len(captions) * L["caption_row"] + 8
    out: list[str] = []
    add = out.append
    add(f'<rect class="bg" x="0.5" y="0.5" width="{W - 1}" height="{height - 1}" rx="6"/>')
    add(f'<text class="tt" x="16" y="26">{escape(fig["title"])}</text>')
    used = {"mt", "me"} & set()
    empty = 0
    for i, r in enumerate(grid):
        for j, v in enumerate(r):
            x, y = left + j * cw, top + i * CELL_H
            cls = "me" if v is None else f"m{klass(v) + 1}"
            used.add(cls)
            add(f'<rect class="{cls}" x="{n(x)}" y="{n(y)}" width="{n(cw)}" height="{CELL_H}"/>')
            if v is None:
                empty += 1
                add(f'<text class="tk me-t" x="{n(x + cw / 2)}" y="{n(y + CELL_H / 2 + 4)}" text-anchor="middle">n/a</text>')
            else:
                used.add("mt")
                add(f'<text class="mt" x="{n(x + cw / 2)}" y="{n(y + CELL_H / 2 + 4)}" text-anchor="middle">{escape(text_of(v))}</text>')
    for i, name in enumerate(rows):
        add(f'<text class="tk" x="{left - 8}" y="{n(top + i * CELL_H + CELL_H / 2 + 4)}" text-anchor="end">{escape(name)}</text>')
    for el in labels.svg(left, plot_bottom):
        add(el)
    add(f'<text class="lb" x="{n(left + pw / 2)}" y="{plot_bottom + 38 + extra}" text-anchor="middle">{escape(xlabel)}</text>')
    add(f'<text class="lb" x="16" y="{n(top + ph / 2)}" text-anchor="middle" transform="rotate(-90 16 {n(top + ph / 2)})">{escape(ylabel)}</text>')
    legend_svg(add, rows_l, left, legend_top, L)
    used.update(f"m{j + 1}" for j in range(len(names)))
    for i, c in enumerate(captions):
        add(f'<text class="cp" x="{left}" y="{caption_top + (i + 1) * L["caption_row"] - 3}">{escape(c)}</text>')
    note = f" {empty} cell{'s' if empty != 1 else ''} hold no value (null in the document) and read n/a." if empty else ""
    description = fig["alt"].strip() + note
    return assemble(fig, pal, W, height, out, description, style=style_block(pal, used)), description


def num_text(v: float) -> str:
    """A committed number as the text of a cell or a level: up to four significant digits."""
    s = f"{v:.4g}"
    return "0" if float(s) == 0 else s


def build_chart(fig: dict, docs: Documents, pal: dict) -> tuple[str, str]:
    """(the SVG text, the description with its notes)."""
    fid, kind = fig["id"], fig.get("chart")
    if kind not in CHART_KINDS:
        raise FigureError(fid, f"chart must be one of {', '.join(CHART_KINDS)}")
    if kind == "matrix":
        return build_matrix(fig, docs, pal)
    orient = fig.get("orient", "v")
    if orient not in ("v", "h"):
        raise FigureError(fid, "orient must be 'v' (vertical bars, the default) or 'h' (horizontal bars)")
    if orient == "h" and kind not in ("bar", "box"):
        raise FigureError(fid, "orient applies to bar charts only")
    sspecs = fig.get("series")
    if not isinstance(sspecs, list) or not 1 <= len(sspecs) <= len(pal["series"]):
        raise FigureError(fid, f"series must list 1 to {len(pal['series'])} entries")
    cat = kind in ("bar", "box")
    series = [Series(fid, i, s, docs, fig, cat, kind == "histogram", kind == "box") for i, s in enumerate(sspecs)]
    if (fig.get("x") or {}).get("scale") == "date" and kind in ("line", "step"):
        for s in series:
            days = [x for x in s.xs if x is not None]
            at = next((i for i, (a, b) in enumerate(zip(days, days[1:]), 1) if b < a), None)
            if at is not None:
                raise FigureError(fid, f"series {s.label}: the dates are out of order at point {at} ({iso(days[at - 1])} then {iso(days[at])}); a {kind} follows the document order")
    xspec, yspec = fig.get("x") or {}, fig.get("y") or {}
    xlabel = check_text(fid, "x.label", xspec.get("label"), 90)
    ylabel = check_text(fid, "y.label", yspec.get("label"), 90)
    check_tick_factor(fid, "y", yspec, ylabel)
    if not cat:
        check_tick_factor(fid, "x", xspec, xlabel)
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
    if kind == "histogram":
        xdata = [e for s in series for e in s.xs]
    if not ydata or (not cat and not xdata):
        raise FigureError(fid, "no value to draw: every value is null")
    if kind == "histogram":
        pass
    elif not cat:
        ydata = [y for s in series for x, y in s.points if x is not None and y is not None]
    if kind == "box":
        for s in series:
            ydata += [v for b in s.boxes if b for v in b] + [o for outs in s.outs for o in outs]
    for s in series:
        if s.los is not None:
            ydata += [v for y, lo, hi in zip(s.ys, s.los, s.his) if y is not None for v in (lo, hi) if v is not None]
    refs = read_refs(fid, fig, docs, cat)
    if refs and diagonal is not None:
        raise FigureError(fid, "a figure with a diagonal takes no refs: the diagonal is its reference line")
    xrefs, yrefs = [r[1] for r in refs if r[0] == "x"], [r[1] for r in refs if r[0] == "y"]
    if orient == "h":
        return build_hbar(fig, series, refs, yspec, ydata, yrefs, xlabel, ylabel, pal)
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
        xaxis = None if cat else Axis(fid, "x", xspec, xdata, extra=xrefs)
        yaxis = Axis(fid, "y", yspec, ydata, force_zero=kind in ("bar", "histogram"), extra=yrefs)
    # the left margin holds the widest tick label of the y axis beside the rotated axis title (a figure whose labels fit keeps its margin)
    left = max(left, math.ceil(max(tw(lab, 11) for lab in yaxis.labels)) + 8 + 18)
    pw = W - left - right
    if pw < 200:
        raise FigureError(fid, f"the tick labels of the y axis (up to {max(yaxis.labels, key=len)!r}) leave a plot narrower than 200 px: set a tick_factor and a unit")

    def px(v: float) -> float:
        return left + xaxis.frac(v) * pw

    def py(v: float) -> float:
        return top + ph - yaxis.frac(v) * ph

    # legend rows, then caption lines, decide the height
    entries = [(s.label, "bar" if cat or (kind == "histogram" and s.idx == 0) else "hout" if kind == "histogram" else kind, s.idx) for s in series]
    if diagonal is not None:
        entries.append((diagonal, "ref", 0))
    entries += [(label, "ref", k) for k, (_, _, label, _) in enumerate(refs)]
    rows = legend_rows(entries, pw)
    captions = caption_lines(fid, series, refs, W, left)
    if tw(fig["title"], 15) > W - 32:
        raise FigureError(fid, "the title does not fit the figure width")
    plot_bottom = top + ph
    labels = CategoryLabels(fid, series[0].cats, pw / len(series[0].cats), left + pw / len(series[0].cats) / 2, pw, ph) if cat else None
    extra = labels.block - FLAT_BLOCK if labels else 0
    legend_top = plot_bottom + 56 + extra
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
        for el in labels.svg(left, plot_bottom):
            add(el)
    else:
        for v, lab in zip(xaxis.ticks, xaxis.labels):
            x = px(v)
            add(f'<line class="gr" x1="{n(x)}" y1="{top}" x2="{n(x)}" y2="{plot_bottom}"/>')
            add(f'<text class="tk" x="{n(x)}" y="{plot_bottom + 16}" text-anchor="middle">{escape(lab)}</text>')
    add(f'<line class="ax" x1="{left}" y1="{top}" x2="{left}" y2="{plot_bottom}"/>')
    add(f'<line class="ax" x1="{left}" y1="{plot_bottom}" x2="{left + pw}" y2="{plot_bottom}"/>')
    add(f'<text class="lb" x="{n(left + pw / 2)}" y="{plot_bottom + 38 + extra}" text-anchor="middle">{escape(xlabel)}</text>')
    add(f'<text class="lb" x="16" y="{n(top + ph / 2)}" text-anchor="middle" transform="rotate(-90 16 {n(top + ph / 2)})">{escape(ylabel)}</text>')
    # data
    add('<g clip-path="url(#pl)">')
    if diagonal is not None:
        add(f'<path class="rf" d="M{n(px(xaxis.lo))} {n(py(yaxis.lo))} L{n(px(xaxis.hi))} {n(py(yaxis.hi))}"/>')
    for k, (axis, value, label, _) in enumerate(refs):
        if axis == "y":
            add(f'<line class="rf"{ref_dash(k)} x1="{left}" y1="{n(py(value))}" x2="{left + pw}" y2="{n(py(value))}"/>')
        else:
            add(f'<line class="rf"{ref_dash(k)} x1="{n(px(value))}" y1="{top}" x2="{n(px(value))}" y2="{plot_bottom}"/>')
    notes: list[str] = []
    used_styles: set[str] = set()
    for s in series:
        cls_l, cls_f = f"ls{s.idx}", f"fs{s.idx}"
        if kind == "box":
            ncat = len(s.cats)
            band = pw / ncat
            each = band * 0.8 / len(series)
            for i, b in enumerate(s.boxes):
                if b is not None:
                    for el in box_svg(s.idx, b, s.outs[i], left + i * band + (band - band * 0.8) / 2 + s.idx * each + max(each - 1, 1) / 2, max(each - 1, 1) * 0.7, py, False):
                        add(el)
            used_styles.update(("wk", "bd"))
            if s.missing:
                notes.append(f"Series '{s.label}' has {s.missing} missing value{'s' if s.missing != 1 else ''} (null in the document); no box is drawn there.")
            continue
        if cat:
            ncat = len(s.cats)
            band = pw / ncat
            group = band * 0.8
            each = group / len(series)
            base = py(yaxis.lo) if yaxis.log else py(max(yaxis.lo, min(0.0, yaxis.hi)))   # on a log axis the bars rise from its lower bound
            for i, y in enumerate(s.ys):
                if y is None:
                    continue
                x0 = left + i * band + (band - group) / 2 + s.idx * each
                y1 = py(y)
                add(f'<rect class="{cls_f}" x="{n(x0)}" y="{n(min(y1, base))}" width="{n(max(each - 1, 1))}" height="{n(max(abs(base - y1), 0.5))}"/>')
                if s.los is not None and s.los[i] is not None:
                    add(whisker(x0 + max(each - 1, 1) / 2, py(s.los[i]), py(s.his[i])))
                    used_styles.add("wk")
            if s.missing:
                notes.append(f"Series '{s.label}' has {s.missing} missing value{'s' if s.missing != 1 else ''} (null in the document); no bar is drawn there.")
            continue
        if kind == "histogram":
            base = py(yaxis.lo) if yaxis.log else py(max(yaxis.lo, min(0.0, yaxis.hi)))
            for i, c in enumerate(s.ys):
                if c is None:
                    continue
                x0, x1, y1 = px(s.xs[i]), px(s.xs[i + 1]), py(c)
                geo = f'x="{n(x0)}" y="{n(min(y1, base))}" width="{n(x1 - x0)}" height="{n(max(abs(base - y1), 0.5))}"'
                if s.idx == 0:
                    add(f'<rect class="fs{s.idx} hs" {geo}/>')
                    used_styles.add("hs")
                else:
                    add(f'<rect class="ls{s.idx}" fill="none" stroke-width="1.5" {geo}/>')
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
            if s.los is not None:
                run: list[tuple[float, float, float]] = []
                runs = [run]
                for (x, y), lo, hi in zip(s.points, s.los, s.his):
                    if x is None or y is None or lo is None:
                        run = []
                        runs.append(run)
                    else:
                        run.append((px(x), py(hi), py(lo)))
                for seg in runs:
                    if len(seg) >= 2:
                        add(f'<path class="{cls_f} bd" d="{band_path(kind, seg)}"/>')
                        used_styles.add("bd")
            dash = f' stroke-dasharray="{DASHES[s.idx % len(DASHES)]}"' if DASHES[s.idx % len(DASHES)] else ""
            add(f'<path class="{cls_l}" fill="none" stroke-width="2" stroke-linejoin="round"{dash} d="{" ".join(d_parts)}"/>')
            if kind == "line" and len(pts) <= 40:
                for p in pts:
                    if p is not None:
                        add(f'<circle class="{cls_f}" cx="{n(p[0])}" cy="{n(p[1])}" r="2.6"/>')
        else:
            for k, p in enumerate(pts):
                if p is not None:
                    add(marker(s.idx % 4, p[0], p[1], cls_f))
                    if s.los is not None and s.los[k] is not None:
                        add(whisker(p[0], py(s.los[k]), py(s.his[k])))
                        used_styles.add("wk")
        if s.missing:
            what = "its line is broken there" if kind in ("line", "step") else "no marker is drawn there"
            notes.append(f"Series '{s.label}' has {s.missing} missing value{'s' if s.missing != 1 else ''} (null in the document); {what}.")
    for axis, value, label, _ in refs:
        notes.append(f"A dashed reference line, {label}, lies at {axis} = {iso(value) if (fig.get(axis) or {}).get('scale') == 'date' else n(value)}.")
    add("</g>")
    legend_svg(add, rows, left, legend_top, L)
    for i, c in enumerate(captions):
        add(f'<text class="cp" x="{left}" y="{caption_top + (i + 1) * L["caption_row"] - 3}">{escape(c)}</text>')
    description = " ".join([fig["alt"].strip()] + notes)
    return assemble(fig, pal, W, height, out, description, style=style_block(pal, used_styles)), description


def assemble(fig: dict, pal: dict, width: int, height: int, body: list[str], description: str, comment: str | None = None, style: str | None = None) -> str:
    lines = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d" role="img" aria-labelledby="ti de">' % (width, height, width, height)]
    if comment:
        lines.append(f"  <!-- {comment} -->")
    lines += ["  <style>", style or style_block(pal), "  </style>"]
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


# --------------------------------------------------------------------------------------------------------------- diagram

ROLES = ("step", "decision", "result", "store")
ROUTES = ("straight", "hv", "vh")
CORNER = {"step": 4, "result": 14, "store": 2}   # the rounding of each rectangular role; a decision is a diamond
NODE_FONT, EDGE_FONT, LINE_H = 12, 11, 15
HEAD_LEN, HEAD_HALF = 8, 3.5
MIN_SEGMENT = 14       # a segment shorter than this cannot carry an arrow head and a visible shaft
MARGIN = 6             # the free band at the edges of the canvas
TITLE_BAND = 38        # nodes start below the title line
CLEARANCE = 2          # two nodes keep 2 px each side of their rectangles: 4 px apart at least
CAPTION_ROW = 14
MAX_LINE = 60
MAX_EDGE_LABEL = 24
MAX_SOURCES = 6

DIAGRAM_STATIC = [
    "svg { font-family: %(sans)s; }",
    ".bg { stroke-width: 1; }",
    ".tt { font-size: 15px; font-weight: 700; }",
    ".nt { font-size: 12px; }",
    ".el { font-size: 11px; }",
    ".cp { font-size: 10px; font-family: %(mono)s; }",
    ".nd { stroke-width: 1.4; }",
    ".nd-store { stroke-dasharray: 5 3; }",
    ".ed { fill: none; stroke-width: 1.6; stroke-linejoin: round; }",
]


def diagram_css(pal: dict, mode: str) -> list[str]:
    p = pal[mode]
    return [
        f".bg {{ fill: {p['surface']}; stroke: {p['border']}; }}",
        f".tt {{ fill: {p['fg']}; }}",
        f".nt {{ fill: {p['fg']}; }}",
        f".el {{ fill: {p['fg-subtle']}; }}",
        f".cp {{ fill: {p['fg-subtle']}; }}",
        f".nd-step {{ fill: {p['surface-2']}; stroke: {p['border']}; }}",
        f".nd-decision {{ fill: {p['accent-soft']}; stroke: {p['accent']}; }}",
        f".nd-result {{ fill: {p['surface']}; stroke: {p['good']}; }}",
        f".nd-store {{ fill: {p['surface']}; stroke: {p['accent-2']}; }}",
        f".ed {{ stroke: {p['fg-subtle']}; }}",
        f".eh {{ fill: {p['fg-subtle']}; }}",
    ]


def diagram_style(pal: dict) -> str:
    fonts = {"sans": pal["fonts"]["sans"], "mono": pal["fonts"]["mono"]}
    lines = ["    " + r % fonts for r in DIAGRAM_STATIC]
    lines += ["    " + r for r in diagram_css(pal, "light")]
    lines.append("    @media (prefers-color-scheme: dark) {")
    lines += ["      " + r for r in diagram_css(pal, "dark")]
    lines.append("    }")
    return "\n".join(lines)


def whole(fid: str, what: str, value: object, lo: int, hi: int | None = None) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or value < lo or (hi is not None and value > hi):
        span = f"a whole number from {lo} to {hi}" if hi is not None else f"a whole number of {lo} or more"
        raise FigureError(fid, f"{what} must be {span}")
    return value


class Node:
    """One box of a diagram on the grid of its specification: id, role, rectangle and label lines."""

    def __init__(self, fid: str, spec: object, index: int) -> None:
        if not isinstance(spec, dict):
            raise FigureError(fid, f"nodes[{index}] is not an object")
        nid = spec.get("id")
        if not isinstance(nid, str) or not ID_RE.match(nid):
            raise FigureError(fid, f"node id {nid!r} must be lowercase letters, digits and hyphens")
        self.id = nid
        if spec.get("role") not in ROLES:
            raise FigureError(fid, f"node {nid}: role {spec.get('role')!r} is not one of {', '.join(ROLES)}")
        self.role = spec["role"]
        self.x = whole(fid, f"node {nid}: x", spec.get("x"), 0)
        self.y = whole(fid, f"node {nid}: y", spec.get("y"), 0)
        self.w = whole(fid, f"node {nid}: w", spec.get("w"), 1)
        self.h = whole(fid, f"node {nid}: h", spec.get("h"), 1)
        label = spec.get("label")
        if not isinstance(label, list) or not label:
            raise FigureError(fid, f"node {nid}: label is missing (a list of text lines)")
        self.label = [check_text(fid, f"node {nid} label", line, MAX_LINE) for line in label]

    @property
    def cx(self) -> float:
        return self.x + self.w / 2

    @property
    def cy(self) -> float:
        return self.y + self.h / 2

    @property
    def right(self) -> int:
        return self.x + self.w

    @property
    def bottom(self) -> int:
        return self.y + self.h

    def fit(self, fid: str) -> None:
        """Every label line fits the shape at the stated width estimate, or the figure is refused with this node's id."""
        count = len(self.label)
        block = count * LINE_H
        if self.role == "decision":
            half = self.h / 2
            for i, line in enumerate(self.label):
                far = max(abs(-block / 2 + i * LINE_H), abs(-block / 2 + (i + 1) * LINE_H))
                room = self.w * (1 - far / half) - 4 if far < half else 0.0
                if tw(line, NODE_FONT) > room:
                    raise FigureError(fid, f"node {self.id}: the label line {line!r} ({tw(line, NODE_FONT):.0f} px) does not fit the diamond ({room:.0f} px at that line)")
            return
        for line in self.label:
            if tw(line, NODE_FONT) > self.w - 12:
                raise FigureError(fid, f"node {self.id}: the label line {line!r} ({tw(line, NODE_FONT):.0f} px) does not fit the box ({self.w - 12} px)")
        if block > self.h - 8:
            raise FigureError(fid, f"node {self.id}: {count} label lines need {block} px, which does not fit the box ({self.h - 8} px)")


def segment_hits(p: tuple[float, float], q: tuple[float, float], rect: tuple[float, float, float, float]) -> bool:
    """True when the axis-aligned segment p-q meets the rectangle (x0, y0, x1, y1), edges included."""
    x0, x1 = sorted((p[0], q[0]))
    y0, y1 = sorted((p[1], q[1]))
    return x0 <= rect[2] and x1 >= rect[0] and y0 <= rect[3] and y1 >= rect[1]


def edge_points(fid: str, a: Node, b: Node, route: str) -> list[tuple[float, float]]:
    """The polyline of an edge: straight between facing sides whose centres are aligned, or one elbow (hv: leave sideways,
    arrive vertically; vh: leave vertically, arrive sideways)."""
    name = f"edge {a.id} to {b.id}"
    if route == "straight":
        if abs(a.cx - b.cx) < 0.01:
            if b.y >= a.bottom:
                return [(a.cx, a.bottom), (a.cx, b.y)]
            if b.bottom <= a.y:
                return [(a.cx, a.y), (a.cx, b.bottom)]
            raise FigureError(fid, f"{name}: the two nodes share rows, so no vertical edge joins them")
        if abs(a.cy - b.cy) < 0.01:
            if b.x >= a.right:
                return [(a.right, a.cy), (b.x, a.cy)]
            if b.right <= a.x:
                return [(a.x, a.cy), (b.right, a.cy)]
            raise FigureError(fid, f"{name}: the two nodes share columns, so no horizontal edge joins them")
        raise FigureError(fid, f"{name} is not straight: the centres share neither x nor y (use the route hv or vh, or align the nodes)")
    if route == "hv":
        if b.cx >= a.right:
            start = (a.right, a.cy)
        elif b.cx <= a.x:
            start = (a.x, a.cy)
        else:
            raise FigureError(fid, f"{name}: no hv elbow, the target's centre lies above or below the source")
        if b.y >= a.cy:
            end = (b.cx, b.y)
        elif b.bottom <= a.cy:
            end = (b.cx, b.bottom)
        else:
            raise FigureError(fid, f"{name}: no hv elbow, the target spans the row of the source's centre")
        return [start, (b.cx, a.cy), end]
    if b.cy >= a.bottom:
        start = (a.cx, a.bottom)
    elif b.cy <= a.y:
        start = (a.cx, a.y)
    else:
        raise FigureError(fid, f"{name}: no vh elbow, the target's centre lies beside the source")
    if b.x >= a.cx:
        end = (b.x, b.cy)
    elif b.right <= a.cx:
        end = (b.right, b.cy)
    else:
        raise FigureError(fid, f"{name}: no vh elbow, the target spans the column of the source's centre")
    return [start, (a.cx, b.cy), end]


class Edge:
    def __init__(self, fid: str, spec: object, index: int, nodes: dict[str, Node]) -> None:
        if not isinstance(spec, dict):
            raise FigureError(fid, f"edges[{index}] is not an object")
        src, dst = spec.get("from"), spec.get("to")
        for end in (src, dst):
            if end not in nodes:
                raise FigureError(fid, f"edge {src} to {dst}: unknown node {end!r}")
        self.src, self.dst = nodes[src], nodes[dst]
        name = f"edge {src} to {dst}"
        if src == dst:
            raise FigureError(fid, f"{name} joins a node to itself")
        self.route = spec.get("route", "straight")
        if self.route not in ROUTES:
            raise FigureError(fid, f"{name}: route {self.route!r} must be one of {', '.join(ROUTES)}")
        self.label = check_text(fid, f"{name} label", spec["label"], MAX_EDGE_LABEL) if "label" in spec else None
        self.points = edge_points(fid, self.src, self.dst, self.route)
        for p, q in zip(self.points, self.points[1:]):
            if abs(p[0] - q[0]) + abs(p[1] - q[1]) < MIN_SEGMENT:
                raise FigureError(fid, f"{name} is too short: a segment under {MIN_SEGMENT} px cannot carry its arrow head")
        self.box: tuple[float, float, float, float] | None = None
        self.label_at: tuple[float, float, str] | None = None
        if self.label:
            p, q = max(zip(self.points, self.points[1:]), key=lambda s: abs(s[0][0] - s[1][0]) + abs(s[0][1] - s[1][1]))
            width = tw(self.label, EDGE_FONT)
            if p[1] == q[1]:  # horizontal: centred above the line
                mid, base = (p[0] + q[0]) / 2, p[1] - 5
                self.box = (mid - width / 2, base - 9, mid + width / 2, base + 2)
                self.label_at = (mid, base, "middle")
            else:  # vertical: to the right of the line, level with its middle
                mid, base = (p[1] + q[1]) / 2, (p[1] + q[1]) / 2 + 4
                self.box = (p[0] + 7, base - 9, p[0] + 7 + width, base + 2)
                self.label_at = (p[0] + 7, base, "start")


def arrow_head(p: tuple[float, float], q: tuple[float, float]) -> str:
    """The head at q of the segment p-q: a drawn triangle (an arrow is never a character)."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    bx, by = q[0] - ux * HEAD_LEN, q[1] - uy * HEAD_LEN
    px, py = -uy * HEAD_HALF, ux * HEAD_HALF
    pts = [(q[0], q[1]), (bx + px, by + py), (bx - px, by - py)]
    return " ".join(f"{n(x)},{n(y)}" for x, y in pts)


def build_diagram(fig: dict, root: Path, pal: dict) -> tuple[str, str]:
    """(the SVG text, the description): a flow or decision diagram drawn from the nodes and edges of its specification."""
    fid = fig["id"]
    width = pal["layout"]["width"]
    height = whole(fid, "height", fig.get("height"), 120, 2000)
    if tw(fig["title"], 15) > width - 32:
        raise FigureError(fid, "the title does not fit the figure width")
    sources = fig.get("sources", [])
    if not isinstance(sources, list) or len(sources) > MAX_SOURCES or any(not isinstance(s, str) for s in sources):
        raise FigureError(fid, f"sources must be a list of at most {MAX_SOURCES} repository paths")
    for s in sources:
        if s.startswith("/") or ".." in s.split("/") or "\\" in s or not s.strip():
            raise FigureError(fid, f"source {s!r} is not a file of the repository")
        if not (root / s).is_file():
            raise FigureError(fid, f"source {s} does not exist")
        if tw(f"Source: {s}", 10) > width - 32:
            raise FigureError(fid, f"the caption line for source {s} does not fit the figure width")
    caption_top = height - 8 - len(sources) * CAPTION_ROW
    limit = caption_top - 6 if sources else height - MARGIN
    specs = fig.get("nodes")
    if not isinstance(specs, list) or not specs:
        raise FigureError(fid, "nodes must be a non-empty list")
    nodes: dict[str, Node] = {}
    for i, spec in enumerate(specs):
        node = Node(fid, spec, i)
        if node.id in nodes:
            raise FigureError(fid, f"node {node.id} appears twice")
        nodes[node.id] = node
        if node.x < MARGIN or node.right > width - MARGIN or node.bottom > limit:
            raise FigureError(fid, f"node {node.id} lies outside the canvas (x {MARGIN} to {width - MARGIN}, y to {limit})")
        if node.y < TITLE_BAND:
            raise FigureError(fid, f"node {node.id} would cover the title (y must be at least {TITLE_BAND})")
        node.fit(fid)
    items = list(nodes.values())
    for i, a in enumerate(items):
        for b in items[i + 1:]:
            if a.x - CLEARANCE < b.right + CLEARANCE and b.x - CLEARANCE < a.right + CLEARANCE and a.y - CLEARANCE < b.bottom + CLEARANCE and b.y - CLEARANCE < a.bottom + CLEARANCE:
                raise FigureError(fid, f"node {a.id} overlaps node {b.id}")
    especs = fig.get("edges")
    if not isinstance(especs, list):
        raise FigureError(fid, "edges must be a list")
    edges: list[Edge] = []
    seen: set[tuple[str, str]] = set()
    for i, spec in enumerate(especs):
        edge = Edge(fid, spec, i, nodes)
        if (edge.src.id, edge.dst.id) in seen:
            raise FigureError(fid, f"edge {edge.src.id} to {edge.dst.id} appears twice")
        seen.add((edge.src.id, edge.dst.id))
        for p, q in zip(edge.points, edge.points[1:]):
            for node in items:
                if segment_hits(p, q, (node.x + 1, node.y + 1, node.right - 1, node.bottom - 1)):
                    raise FigureError(fid, f"edge {edge.src.id} to {edge.dst.id} goes through the node {node.id}")
        edges.append(edge)
    for k, edge in enumerate(edges):
        if edge.box is None:
            continue
        name = f"edge {edge.src.id} to {edge.dst.id}"
        x0, y0, x1, y1 = edge.box
        if x0 < MARGIN or x1 > width - MARGIN or y0 < MARGIN or y1 > limit:
            raise FigureError(fid, f"{name}: the label {edge.label!r} does not fit the canvas beside its arrow")
        for node in items:
            if x0 < node.right and x1 > node.x and y0 < node.bottom and y1 > node.y:
                raise FigureError(fid, f"{name}: the label {edge.label!r} does not fit beside its arrow, it would cover the node {node.id}")
        for other in edges:
            if other is not edge and any(segment_hits(p, q, edge.box) for p, q in zip(other.points, other.points[1:])):
                raise FigureError(fid, f"{name}: the label {edge.label!r} would be crossed by the edge {other.src.id} to {other.dst.id}")
        for other in edges[k + 1:]:
            if other.box and x0 < other.box[2] and x1 > other.box[0] and y0 < other.box[3] and y1 > other.box[1]:
                raise FigureError(fid, f"{name}: the label {edge.label!r} overlaps the label of the edge {other.src.id} to {other.dst.id}")

    out: list[str] = []
    add = out.append
    add(f'<rect class="bg" x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" rx="6"/>')
    add(f'<text class="tt" x="16" y="26">{escape(fig["title"].strip())}</text>')
    for edge in edges:
        d = " L".join(f"{n(x)} {n(y)}" for x, y in edge.points)
        add(f'<path class="ed" d="M{d}"/>')
        add(f'<polygon class="eh" points="{arrow_head(edge.points[-2], edge.points[-1])}"/>')
    for node in items:
        if node.role == "decision":
            pts = f"{n(node.cx)},{node.y} {node.right},{n(node.cy)} {n(node.cx)},{node.bottom} {node.x},{n(node.cy)}"
            add(f'<polygon class="nd nd-decision" points="{pts}"/>')
        else:
            add(f'<rect class="nd nd-{node.role}" x="{node.x}" y="{node.y}" width="{node.w}" height="{node.h}" rx="{CORNER[node.role]}"/>')
        count = len(node.label)
        for i, line in enumerate(node.label):
            add(f'<text class="nt" x="{n(node.cx)}" y="{n(node.cy + (i - (count - 1) / 2) * LINE_H + 4)}" text-anchor="middle">{escape(line)}</text>')
    for edge in edges:
        if edge.label_at:
            x, y, anchor = edge.label_at
            add(f'<text class="el" x="{n(x)}" y="{n(y)}" text-anchor="{anchor}">{escape(edge.label)}</text>')
    for i, s in enumerate(sources):
        add(f'<text class="cp" x="16" y="{caption_top + (i + 1) * CAPTION_ROW - 3}">{escape("Source: " + s)}</text>')
    description = fig["alt"].strip()
    return assemble(fig, pal, width, height, out, description, style=diagram_style(pal)), description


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
        elif fig["kind"] == "diagram":
            out[fig["id"]], _ = build_diagram(fig, root, pal)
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
