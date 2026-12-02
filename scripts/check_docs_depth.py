#!/usr/bin/env python3
"""The depth of the documentation wiki, page by page (ADR-0056 section 3: each doc deep, with theory, equations, validated references
and theme-aware SVG diagrams; inventory E16, 2026-11-29).

Every Markdown page of ``docs/`` outside ``docs/design/`` belongs to one class of ``scripts/docs_depth_classes.json`` (a case page, a
framework card, an engine API page, an architecture page, a guide, the governance page ...) or is exempt by name with its reason. A class
owes a minimum of display equations and of figures. The check fails (exit 1), naming the page, when

- a page is below its class: a display equation is a fenced block whose info string is ``math`` (the one form of display mathematics
  the wiki writes, ``scripts/check_docs_math.py``; a ``$$`` block counts as none), and a figure is a
  distinct link to an SVG file of ``docs/figures/`` that exists;
- a page is in no class, or in two, or the class table names a page that does not exist;
- an image target (``![](...)``, ``<img src>``, a reference-style image) is not an existing SVG of ``docs/figures/``;
- a ``math`` fence is empty, or a ``math`` or other code fence is never closed;
- a page holds an internal method name in a heading or a sentence (the names of ``scripts/check_internal_names.py``: "state of the
  art", "classical" in a heading, ``BS-<n>``, the ids of the SDD's method ladder; a References section is skipped);
- a page names a technical-report equation by a label that carries an internal id (``bs<digits>-<word>``, for example ``bs3-split``, with
  or without backticks; a file name and the inside of a code fence are not labels, and a line marked ``internal-name-ok`` is exempt): the
  wiki names the report's subsection by its title;
- an SVG of ``docs/figures/`` (linked or not) is not well-formed, reads a CSS variable, holds a colour outside its two palette blocks, or
  is not theme-aware: a ``<style>`` with the light palette and one ``@media (prefers-color-scheme: dark)`` block, or ``currentColor`` only.

The pages under ``docs/design/`` are out of every class and never fail it. ``--report`` prints every page with its measures, then the
exempt pages with their reasons. Today the report shows every non-exempt page below its class, by design: the documentation units of
E16 raise the pages and the last of them runs this guard in CI.

Standard library only. Usage: ``python scripts/check_docs_depth.py [--report] [--root DIR] [--classes FILE]``. Exit 0 when every page
meets its class and no check finds anything, 1 otherwise.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parent.parent
FIGURES = "docs/figures/"
FENCE = re.compile(r"^\s{0,3}(`{3,}|~{3,})\s*([^`\s]*)")
CODE_SPAN = re.compile(r"(`+)(?:(?!\1).)+?\1")
IMAGE = re.compile(r"!\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+(?:\"[^\"]*\"|'[^']*'))?\s*\)")
IMAGE_REF = re.compile(r"!\[[^\]]*\]\[([^\]]*)\]")
IMG_TAG = re.compile(r"<img\b[^>]*?\bsrc\s*=\s*[\"']([^\"']+)[\"']", re.I)
REF_DEF = re.compile(r"^\s{0,3}\[([^\]]+)\]:\s*<?(\S+?)>?(?:\s+.*)?$")
SCHEME = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")
# an equation label of the technical report that carries an internal id (``bs3-split``), with or without backticks; a file name (a
# suffix or a folder before it) is not a label
REPORT_LABEL = re.compile(r"(?<![\w./-])bs\d+-[a-z][a-z0-9]*(?![\w-]|\.\w)")
LABEL_MARK = "internal-name-ok"
LABEL_RULE = "CAOS_MANAGE conventions/method-tiers-and-manuscripts.md section 0"
HEX = re.compile(r"#[0-9a-fA-F]{3,8}\b")
COLOUR_FN = re.compile(r"\b(?:rgb|rgba|hsl|hsla|hwb|lab|lch|oklab|oklch|color)\(", re.I)
DARK = re.compile(r"@media\s*\(\s*prefers-color-scheme\s*:\s*dark\s*\)", re.I)
PAINT_ATTRS = {"fill", "stroke", "stop-color", "flood-color", "lighting-color", "color"}
PAINT_OK = {"none", "currentcolor", "inherit", "context-fill", "context-stroke"}
STYLE_COLOUR = re.compile(r"(?:^|;)\s*(?:fill|stroke|color|stop-color|flood-color|lighting-color|background(?:-color)?)\s*:\s*([^;]+)", re.I)


class Measure:
    """What one page holds: words, display equations, distinct valid figures, and its findings."""

    def __init__(self, rel: str, words: int = 0) -> None:
        self.rel = rel
        self.words = words
        self.equations = 0
        self.figures = 0
        self.findings: list[str] = []


def internal_names(root: Path):
    """The internal-names check's own reader (its phrases, its heading words, the SDD's method ladder ids), loaded from the sibling script."""
    path = Path(__file__).resolve().parent / "check_internal_names.py"
    if not path.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_docs_depth_internal_names", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    module.LADDER = module.ladder_pattern(module.ladder_ids(root))
    # The wiki differs from the README and the notebooks in one rule: the bare word "tier" in a heading is a domain term here (the
    # model risk tiers of the governance module, Tier 1 and Tier 2 capital), not a method standing. The phrases that name a standing in
    # a sentence (method tiers, state of the art, SOTA, the claim ids) and the bare "classical" in a heading stay as the module has them.
    module.HEADING_WORDS = re.compile(r"\bclassical\b|\bcl[áa]sic[oa]s?\b", re.IGNORECASE)
    return module


def figure_files(root: Path) -> set[str]:
    """Every file under docs/figures/, as a repository-relative POSIX path."""
    base = root / "docs" / "figures"
    return {p.relative_to(root).as_posix() for p in base.rglob("*") if p.is_file()} if base.is_dir() else set()


def resolve_target(rel: str, target: str) -> str | None:
    """The repository path an image target names from page ``rel``, or None for an external or an escaping target."""
    target = unquote(target.split("#", 1)[0].split("?", 1)[0])
    if not target or SCHEME.match(target):
        return None
    parts: list[str] = []
    for seg in (PurePosixPath(rel).parent / target).as_posix().split("/"):
        if seg in ("", "."):
            continue
        if seg == "..":
            if not parts:
                return None
            parts.pop()
        else:
            parts.append(seg)
    return "/".join(parts)


def measure(rel: str, text: str, root: Path, existing: set[str], names=None) -> Measure:
    """Walk one page: fences, equation blocks, image targets, and (when ``names`` is the internal-names module) the standing words."""
    m = Measure(rel, words=len(text.split()))
    lines = text.splitlines()
    defs = {mm.group(1).strip().lower(): mm.group(2) for ln in lines if (mm := REF_DEF.match(ln))}
    fence: tuple[str, int, str, int] | None = None  # (char, length, info, opening line)
    block_text: list[str] = []
    targets: list[tuple[int, str]] = []
    for n, line in enumerate(lines, 1):
        fm = FENCE.match(line)
        if fence:
            if fm and fm.group(1)[0] == fence[0] and len(fm.group(1)) >= fence[1] and not line.strip().strip(fence[0]):
                if fence[2].lower().startswith("math"):
                    if any(b.strip() for b in block_text):
                        m.equations += 1
                    else:
                        m.findings.append(f"{rel}:{fence[3]}: empty math fence")
                fence, block_text = None, []
            else:
                block_text.append(line)
            continue
        if fm:
            fence, block_text = (fm.group(1)[0], len(fm.group(1)), fm.group(2), n), []
            continue
        if LABEL_MARK not in line:
            for lm in REPORT_LABEL.finditer(line):
                m.findings.append(f"{rel}:{n}: the report label {lm.group(0)!r} carries an internal id (internal; name the subsection by its title, {LABEL_RULE})")
        plain = CODE_SPAN.sub("", line)
        for t in IMAGE.findall(plain) + IMG_TAG.findall(plain):
            targets.append((n, t))
        for ref in IMAGE_REF.findall(plain):
            url = defs.get(ref.strip().lower())
            if url is None:
                m.findings.append(f"{rel}:{n}: undefined image reference [{ref}]")
            else:
                targets.append((n, url))
    if fence:
        m.findings.append(f"{rel}:{fence[3]}: code fence ({fence[2] or 'plain'}) is never closed")
    valid: set[str] = set()
    for n, target in targets:
        path = resolve_target(rel, target)
        if path is None or not path.startswith(FIGURES):
            m.findings.append(f"{rel}:{n}: image {target} is not a file of docs/figures/")
        elif not path.lower().endswith(".svg"):
            m.findings.append(f"{rel}:{n}: image {target} is not an SVG")
        elif path not in existing:
            m.findings.append(f"{rel}:{n}: image {target} does not exist ({path})")
        else:
            valid.add(path)
    m.figures = len(valid)
    if names is not None:
        m.findings += names.markdown_findings(rel, text)
    return m


def panel_findings(rel: str, root: ET.Element, style_text: str) -> list[str]:
    """A figure paints its own background: its first drawn element is a rectangle over the whole viewBox whose class a light rule and a dark
    rule both fill (an SVG follows the reader's system colour scheme, GitHub's page its own setting: the figure must not rely on the page)."""
    fail = f"{rel}: no full-size background rectangle as the first drawn element (the figure must paint its own panel in both themes)"
    try:
        vb = [float(v) for v in root.attrib.get("viewBox", "").split()]
        vw, vh = vb[2], vb[3]
    except (ValueError, IndexError):
        return [f"{rel}: no usable viewBox"]
    hidden = {"title", "desc", "style", "defs", "metadata", "clipPath"}
    first = next((c for c in root if c.tag.split("}")[-1] not in hidden), None)
    if first is None or first.tag.split("}")[-1] != "rect":
        return [fail]
    try:
        covers = float(first.get("x", "0")) <= 1 and float(first.get("y", "0")) <= 1 and float(first.get("width", "0")) >= vw - 2 and float(first.get("height", "0")) >= vh - 2
    except ValueError:
        covers = False
    parts = DARK.split(style_text, maxsplit=1)
    light, dark = parts[0], parts[1] if len(parts) > 1 else ""
    painted = any(re.search(rf"\.{re.escape(c)}\s*\{{[^}}]*fill\s*:", light) and re.search(rf"\.{re.escape(c)}\s*\{{[^}}]*fill\s*:", dark)
                  for c in first.get("class", "").split())
    return [] if covers and painted else [fail]


def svg_findings(rel: str, text: str) -> list[str]:
    """Why an SVG of docs/figures/ is not a theme-aware, self-contained figure; [] when it is."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError as exc:
        return [f"{rel}: not well-formed XML ({exc})"]
    if root.tag.split("}")[-1] != "svg":
        return [f"{rel}: not an SVG document (root element {root.tag.split('}')[-1]})"]
    out: list[str] = []
    if "var(" in text:
        out.append(f"{rel}: depends on a CSS variable (var(...)); the file must carry its own palette")
    styles = [(el.text or "") for el in root.iter() if el.tag.split("}")[-1] == "style"]
    style_text = "\n".join(styles)
    bad: list[str] = []
    for el in root.iter():
        for key, val in el.attrib.items():
            v = val.strip()
            if key in PAINT_ATTRS:
                if v.lower() in PAINT_OK or v.lower().startswith("url("):
                    continue
                bad.append(v)
            elif key == "style":
                bad += [c.strip() for c in STYLE_COLOUR.findall(v) if c.strip().lower() not in PAINT_OK and not c.strip().lower().startswith("url(")]
            elif HEX.search(v) or COLOUR_FN.search(v):
                bad.append(v)
    out += [f"{rel}: colour {v} outside the palette blocks (the <style> element is the only place for a colour)" for v in dict.fromkeys(bad)]
    out += panel_findings(rel, root, style_text)
    dark = len(DARK.findall(style_text))
    coloured = bool(HEX.search(style_text) or COLOUR_FN.search(style_text))
    if dark > 1:
        out.append(f"{rel}: more than one dark block (@media (prefers-color-scheme: dark))")
    elif dark == 0:
        if coloured:
            out.append(f"{rel}: a light palette and no dark block (@media (prefers-color-scheme: dark))")
        elif "currentcolor" not in text.lower():
            out.append(f"{rel}: not theme-aware: no dark block and no currentColor")
    return out


def load_table(path: Path) -> tuple[dict | None, list[str]]:
    try:
        table = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, [f"class table {path.as_posix()}: cannot be read ({exc})"]
    errors: list[str] = []
    if not isinstance(table, dict) or not isinstance(table.get("classes"), list) or not isinstance(table.get("exempt"), list):
        return None, [f"class table {path.as_posix()}: needs 'classes' and 'exempt' lists"]
    for c in table["classes"]:
        if not isinstance(c, dict) or not c.get("id") or ("pages" not in c) == ("glob" not in c):
            errors.append(f"class table: class {c.get('id') if isinstance(c, dict) else c!r} needs an id and exactly one of 'pages' or 'glob'")
            continue
        for key in ("min_equations", "min_figures"):
            if not isinstance(c.get(key), int) or isinstance(c.get(key), bool) or c[key] < 0:
                errors.append(f"class table: class {c['id']}: {key} must be a non-negative integer")
    for e in table["exempt"]:
        if not isinstance(e, dict) or not e.get("page") or not str(e.get("reason", "")).strip():
            errors.append(f"class table: an exempt entry needs a page and a reason: {e!r}")
    return (None if errors else table), errors


def matches(entry: dict, rel: str) -> bool:
    if "pages" in entry:
        return rel in entry["pages"]
    return PurePosixPath(rel).match(entry["glob"]) and len(PurePosixPath(rel).parts) == len(PurePosixPath(entry["glob"]).parts)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Measure each documentation page against the depth its class owes.")
    ap.add_argument("--report", action="store_true", help="print every page with its measures, then the exempt pages")
    ap.add_argument("--root", type=Path, default=ROOT, help="the repository root (default: this checkout)")
    ap.add_argument("--classes", type=Path, help="the class table (default: <root>/scripts/docs_depth_classes.json)")
    args = ap.parse_args(argv)
    root = args.root.resolve()
    table, errors = load_table(args.classes or root / "scripts" / "docs_depth_classes.json")
    if table is None:
        for e in errors:
            print(f"docs depth: {e}")
        print("docs depth: FAILED, the class table is unusable")
        return 1
    scope = table.get("scope") or {}
    folder = scope.get("folder", "docs")
    skipped = tuple(scope.get("out_of_scope", ["docs/design/"]))
    pages = sorted(p.relative_to(root).as_posix() for p in (root / folder).rglob("*.md") if p.is_file())
    pages = [p for p in pages if not p.startswith(skipped)]
    exempt = {e["page"]: e["reason"] for e in table["exempt"]}
    findings: list[str] = list(errors)
    for name in [e["page"] for e in table["exempt"]] + [p for c in table["classes"] for p in c.get("pages", [])]:
        if not (root / name).is_file():
            findings.append(f"class table: {name} does not exist (renamed or removed: update the class table)")
    names = internal_names(root)
    if names is None:
        findings.append("scripts/check_internal_names.py is missing: the standing words cannot be checked")
    existing = figure_files(root)
    rows: list[tuple[Measure, str, dict | None]] = []
    below = 0
    for rel in pages:
        owners = [c for c in table["classes"] if matches(c, rel)]
        if len(owners) > 1:
            findings.append(f"{rel}: in two classes ({', '.join(c['id'] for c in owners)})")
        entry = owners[0] if owners and rel not in exempt else None
        if rel in exempt and owners:
            findings.append(f"{rel}: exempt and also in class {owners[0]['id']}")
        if entry is None and rel not in exempt:
            findings.append(f"{rel}: not in any class (add it to scripts/docs_depth_classes.json, with its thresholds or as an exempt page with its reason)")
        m = measure(rel, (root / rel).read_text(encoding="utf-8", errors="replace"), root, existing, names)
        rows.append((m, entry["id"] if entry else "exempt" if rel in exempt else "unclassified", entry))
        findings += m.findings
        if entry and (m.equations < entry["min_equations"] or m.figures < entry["min_figures"]):
            below += 1
    for svg in sorted(p for p in existing if p.endswith(".svg")):
        findings += svg_findings(svg, (root / svg).read_text(encoding="utf-8", errors="replace"))
    if args.report:
        print("| page | class | words | equations | figures | verdict |")
        print("|---|---|---|---|---|---|")
    for m, cls, entry in rows:
        if entry:
            ok = m.equations >= entry["min_equations"] and m.figures >= entry["min_figures"]
            eq, fig = f"{m.equations}/{entry['min_equations']}", f"{m.figures}/{entry['min_figures']}"
            verdict = "ok" if ok else "below: " + ", ".join(
                s for s, short in ((f"equations {eq}", m.equations < entry["min_equations"]), (f"figures {fig}", m.figures < entry["min_figures"])) if short)
        else:
            eq, fig, verdict = str(m.equations), str(m.figures), "exempt" if cls == "exempt" else "unclassified"
        if args.report:
            print(f"| {m.rel} | {cls} | {m.words} | {eq} | {fig} | {verdict} |")
        elif verdict.startswith("below"):
            print(f"docs depth: {m.rel}: {verdict} (class {cls})")
    if args.report:
        print()
        for rel in pages:
            if rel in exempt:
                print(f"exempt: {rel} ({exempt[rel]})")
        print()
    for f in findings:
        print(f"docs depth: {f}")
    print(f"docs depth: {len(pages)} page(s) in scope, {sum(1 for p in pages if p in exempt)} exempt; "
          f"{below} page(s) below their class, {len(findings)} finding(s)")
    return 1 if below or findings else 0


if __name__ == "__main__":
    sys.exit(main())
