"""Guard: every signature an engine contract page states is the signature of the adopted engine (RP-081).

A page of ``docs/contracts/engine/`` shows each engine function as a section: a heading ``### `riskvalidation.<module>.<name>` ``
and a fenced python block. This guard reads the pages as text and the installed ``riskvalidation`` as objects (no baked document is
opened) and compares, per section:

* a block with a ``def`` of the heading's name: parameter names, order, kinds and defaults against ``inspect.signature`` of the object
  the heading resolves to (a function re-exported by a package is the same object under either dotted name); a default written as a
  named constant (``cuts=EXPOSURE_BAND_CUTS``) is equal when the constant, resolved in the engine module of the section, equals the
  engine's default;
* a block with a ``class`` of the heading's name: the ``__init__`` signature when the block states one, else the fields (name, order,
  default) against the engine's dataclass or NamedTuple; an exception class (a subclass of ``BaseException`` with no stated ``__init__`` and no
  fields) by its base classes, in order, against the engine's ``__bases__``; a class that is none of these is listed as not compared.

The counts of the sections that are not compared and of the blocks that do not parse are asserted, each list printed on failure, so a
new uncompared section is seen. The failure of a page that is changed is the engine's change found by its readers: the main session
makes the version step of the page after it.
"""
from __future__ import annotations

import ast
import dataclasses
import importlib
import inspect
import re
import sys
from pathlib import Path

import pytest

pytest.importorskip("riskvalidation")

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "docs" / "contracts" / "engine"
HEAD = re.compile(r"^#{2,5} `(riskvalidation(?:\.\w+)+)`")
FENCE = "`" * 3
NL = "\n"

# Sections whose block differs from the engine, by "<page>:<dotted name>" (none: the pages state the engine of 1.5.1).
KNOWN_DIFFERENCES: tuple[str, ...] = ()
# Blocks that do not parse as python, by "<page>:<dotted name>" (none).
KNOWN_UNPARSED: tuple[str, ...] = ()
# Class sections that no rule compares (the object is neither a dataclass, a NamedTuple, an exception class nor a class with a stated __init__).
# 1 until 1.03.001, when the base-class rule took the two exception sections (ml.robustness.SingleClassSubsampleError, portfolio.panel_fit.PanelFitError).
EXPECTED_UNCOMPARED = 0
# Exception sections compared by their base classes (the floor: a page that loses them is seen).
MIN_COMPARED_BY_BASES = 2
# Sections compared as a function, as a constructor and by fields (the floor: a page that loses its sections is seen).
MIN_COMPARED_AS_FUNCTION = 600
MIN_COMPARED_BY_FIELDS = 70


def lookup(dotted: str):
    """The object a dotted name resolves to (module attributes, then class attributes), or None."""
    parts = dotted.split(".")
    for cut in range(len(parts), 0, -1):
        try:
            obj = importlib.import_module(".".join(parts[:cut]))
        except Exception:  # noqa: BLE001 - a module that does not import is not an object
            continue
        try:
            for name in parts[cut:]:
                obj = getattr(obj, name)
        except AttributeError:
            return None
        return obj
    return None


def sections(folder: Path) -> list[tuple[str, int, str, list[str] | None]]:
    """(page name, heading line, dotted name, the fenced python lines of the section or None) for every section of the pages."""
    out = []
    for page in sorted(folder.glob("*.md")):
        lines = page.read_text(encoding="utf-8").split(NL)
        i = 0
        while i < len(lines):
            m = HEAD.match(lines[i])
            if not m:
                i += 1
                continue
            at, j, block = i + 1, i + 1, None
            while j < len(lines) and not lines[j].startswith("#"):
                if lines[j].startswith(FENCE + "python"):
                    k = j + 1
                    while k < len(lines) and not lines[k].startswith(FENCE):
                        k += 1
                    block = (block or []) + lines[j + 1:k]
                    j = k
                j += 1
            out.append((page.name, at, m.group(1), block))
            i += 1
    return out


def parse_block(block: list[str]) -> ast.Module | None:
    """The block as python; a page writes ``def f(...) -> T: ...`` and sometimes ``def f(...) -> T`` (no colon, no body)."""
    candidates = (NL.join(block), NL.join(ln + ": ..." if ln.startswith("def ") and not ln.rstrip().endswith(("...", ":")) else ln
                                           for ln in block))
    for text in candidates:
        try:
            return ast.parse(text)
        except SyntaxError:
            continue
    return None


_UNSET = object()
_FACTORY = "<factory>"


def _norm(text: str) -> str:
    try:
        return ast.unparse(ast.parse(text, mode="eval"))
    except SyntaxError:
        return re.sub(r"\s+", "", text).replace('"', "'")


def same_default(page: ast.expr, live, module) -> bool:
    """A page default equals the engine's: by value for a literal, by the named constant's value for a name of the engine module."""
    if live is _FACTORY:
        return isinstance(page, ast.Call) and ast.unparse(page.func) in {"field", "dataclasses.field"}
    try:
        value = ast.literal_eval(page)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError):
        value = _UNSET
    if value is not _UNSET:
        return repr(value) == repr(live)
    if isinstance(page, (ast.Name, ast.Attribute)) and module is not None:
        resolved = module
        for part in ast.unparse(page).split("."):
            resolved = getattr(resolved, part, _UNSET)
            if resolved is _UNSET:
                break
        else:
            return repr(resolved) == repr(live)
    return _norm(ast.unparse(page)) == _norm(repr(live))


def page_params(node: ast.FunctionDef) -> list[tuple[str, str, ast.expr | None]]:
    a = node.args
    out: list[tuple[str, str, ast.expr | None]] = []
    positional = a.posonlyargs + a.args
    defaults: list[ast.expr | None] = [None] * (len(positional) - len(a.defaults)) + list(a.defaults)
    for i, (arg, default) in enumerate(zip(positional, defaults)):
        out.append((arg.arg, "posonly" if i < len(a.posonlyargs) else "pos", default))
    if a.vararg:
        out.append((a.vararg.arg, "var", None))
    for arg, default in zip(a.kwonlyargs, a.kw_defaults):
        out.append((arg.arg, "kw", default))
    if a.kwarg:
        out.append((a.kwarg.arg, "varkw", None))
    return out


def live_params(obj) -> list[tuple[str, str, object]]:
    kinds = {inspect.Parameter.POSITIONAL_ONLY: "posonly", inspect.Parameter.POSITIONAL_OR_KEYWORD: "pos",
             inspect.Parameter.VAR_POSITIONAL: "var", inspect.Parameter.KEYWORD_ONLY: "kw", inspect.Parameter.VAR_KEYWORD: "varkw"}
    return [(p.name, kinds[p.kind], _UNSET if p.default is inspect.Parameter.empty else p.default)
            for p in inspect.signature(obj).parameters.values()]


def _show(params, live: bool) -> str:
    if live:
        return ", ".join(n if d is _UNSET else f"{n}={d!r}" for n, _, d in params)
    return ", ".join(n if d is None else f"{n}={ast.unparse(d)}" for n, _, d in params)


def compare_params(page, live, module) -> str | None:
    """None when equal, else a one-line description of the first difference with both signatures."""
    if [(n, k) for n, k, _ in page] != [(n, k) for n, k, _ in live]:
        return f"parameters differ: page ({_show(page, False)}) engine ({_show(live, True)})"
    for (name, _, pd), (_, _, ld) in zip(page, live):
        if (pd is None) != (ld is _UNSET):
            return f"default of {name} differs: page ({_show(page, False)}) engine ({_show(live, True)})"
        if pd is not None and not same_default(pd, ld, module):
            return f"default of {name} differs: page `{ast.unparse(pd)}` engine `{ld!r}`"
    return None


def live_fields(cls) -> list[tuple[str, str, object]] | None:
    """(name, kind, default) of a dataclass or NamedTuple, the default _FACTORY for a default_factory; None for another class."""
    if dataclasses.is_dataclass(cls):
        out = []
        for f in dataclasses.fields(cls):
            if not f.init:
                continue
            default = f.default if f.default is not dataclasses.MISSING else _FACTORY if f.default_factory is not dataclasses.MISSING else _UNSET
            out.append((f.name, "field", default))
        return out
    if issubclass(cls, tuple) and hasattr(cls, "_fields"):
        defaults = getattr(cls, "_field_defaults", {})
        return [(n, "field", defaults.get(n, _UNSET)) for n in cls._fields]
    return None


def page_fields(node: ast.ClassDef) -> list[tuple[str, str, ast.expr | None]]:
    return [(s.target.id, "field", s.value) for s in node.body if isinstance(s, ast.AnnAssign) and isinstance(s.target, ast.Name)]


def compare_bases(node: ast.ClassDef, cls: type) -> str | None:
    """None when the page's base classes are the engine's, in order (an exception class states its bases and an ellipsis), else the difference."""
    page = [ast.unparse(b) for b in node.bases]
    live = [b.__name__ for b in cls.__bases__]
    if [b.rsplit(".", 1)[-1] for b in page] != live:
        return f"base classes differ: page ({', '.join(page)}) engine ({', '.join(live)})"
    return None


def classify(folder: Path) -> dict[str, list[str]]:
    """Every section of the pages in one bucket: function, init, fields, uncompared, differs, unparsed, no_block, no_object."""
    out: dict[str, list[str]] = {k: [] for k in
                                 ("function", "init", "fields", "bases", "uncompared", "differs", "unparsed", "no_block", "no_object")}
    for page, at, dotted, block in sections(folder):
        key = f"{page}:{dotted}"
        if block is None:
            out["no_block"].append(key)
            continue
        obj = lookup(dotted)
        tree = parse_block(block)
        if tree is None:
            out["unparsed"].append(key)
            continue
        if obj is None:
            out["no_object"].append(key)
            continue
        wanted = dotted.rsplit(".", 1)[-1]
        module = sys.modules.get(getattr(obj, "__module__", "") or "")
        funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == wanted]
        classes = [n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == wanted]
        finding: str | None
        if funcs:
            target = obj
            if inspect.isclass(obj) and funcs[0].name != obj.__name__:
                target = getattr(obj, funcs[0].name, None)
            finding, bucket = compare_params(page_params(funcs[0]), live_params(target), module), "function"
        elif classes and inspect.isclass(obj):
            inits = [n for n in classes[0].body if isinstance(n, ast.FunctionDef) and n.name == "__init__"]
            fields = live_fields(obj)
            if inits:
                finding, bucket = compare_params(page_params(inits[0])[1:], live_params(obj), module), "init"
            elif fields is not None and page_fields(classes[0]):
                finding, bucket = compare_params(page_fields(classes[0]), fields, module), "fields"
            elif issubclass(obj, BaseException):
                finding, bucket = compare_bases(classes[0], obj), "bases"
            else:
                finding, bucket = None, "uncompared"
        else:
            finding, bucket = None, "uncompared"
        if finding:
            out["differs"].append(f"{key} (line {at}): {finding}")
        else:
            out[bucket].append(key)
    return out


@pytest.fixture(scope="module")
def measured() -> dict[str, list[str]]:
    return classify(PAGES)


def _keys(findings: list[str]) -> list[str]:
    return sorted(f.split(" (line ")[0] for f in findings)


def test_no_section_lacks_a_block_or_an_engine_object(measured):
    assert measured["no_block"] == [], "sections without a fenced python block:\n" + NL.join(measured["no_block"])
    assert measured["no_object"] == [], "sections whose heading names nothing the engine has:\n" + NL.join(measured["no_object"])


def test_every_stated_signature_is_the_engines(measured):
    assert _keys(measured["differs"]) == sorted(KNOWN_DIFFERENCES), \
        "signatures that differ from the engine:\n" + NL.join(measured["differs"])


def test_every_block_parses_as_python(measured):
    assert sorted(measured["unparsed"]) == sorted(KNOWN_UNPARSED), "blocks that do not parse:\n" + NL.join(measured["unparsed"])


def test_the_uncompared_sections_are_counted(measured):
    assert len(measured["uncompared"]) == EXPECTED_UNCOMPARED, \
        "sections that no rule compares (a new one must be a dataclass, a NamedTuple or a stated __init__):\n" + NL.join(measured["uncompared"])
    assert len(measured["function"]) >= MIN_COMPARED_AS_FUNCTION, len(measured["function"])
    assert len(measured["bases"]) >= MIN_COMPARED_BY_BASES, measured["bases"]
    assert len(measured["fields"]) >= MIN_COMPARED_BY_FIELDS, len(measured["fields"])


def _copy_pages(tmp_path: Path) -> Path:
    folder = tmp_path / "engine"
    folder.mkdir()
    for page in PAGES.glob("*.md"):
        (folder / page.name).write_text(page.read_text(encoding="utf-8"), encoding="utf-8", newline="\n")
    return folder


def test_adversarial_a_dropped_keyword_is_found(tmp_path):
    folder = _copy_pages(tmp_path)
    page = folder / "oprisk-api.md"
    text = page.read_text(encoding="utf-8")
    needle = "def es_from_pmf("
    start = text.index(needle)
    end = text.index("\n", start)
    line = text[start:end]
    planted = re.sub(r",\s*max_missing_share[^,)]*", "", line, count=1)
    assert planted != line, "the plant must change the page"
    page.write_text(text[:start] + planted + text[end:], encoding="utf-8", newline="\n")
    found = classify(folder)["differs"]
    assert any("oprisk-api.md:riskvalidation.oprisk.aggregate.es_from_pmf" in f for f in found), found


def test_adversarial_a_dropped_field_is_found(tmp_path):
    folder = _copy_pages(tmp_path)
    page = folder / "ml-api.md"
    text = page.read_text(encoding="utf-8")
    planted = text.replace("grid: tuple[float, ...]; auc: tuple[float, ...]; ", "grid: tuple[float, ...]; ", 1)
    assert planted != text
    page.write_text(planted, encoding="utf-8", newline="\n")
    found = classify(folder)["differs"]
    assert any("ml.robustness.RobustnessCurve" in f for f in found), found


def test_adversarial_a_wrong_base_class_of_an_exception_is_found(tmp_path):
    folder = _copy_pages(tmp_path)
    page = folder / "portfolio-api.md"
    text = page.read_text(encoding="utf-8")
    assert "class PanelFitError(ValueError): ..." in text
    page.write_text(text.replace("class PanelFitError(ValueError): ...", "class PanelFitError(RuntimeError): ...", 1), encoding="utf-8", newline="\n")
    found = classify(folder)["differs"]
    assert any("portfolio.panel_fit.PanelFitError" in f and "base classes differ" in f for f in found), found


def test_the_two_exception_sections_are_compared_by_their_bases(measured):
    assert {"ml-api.md:riskvalidation.ml.robustness.SingleClassSubsampleError",
            "portfolio-api.md:riskvalidation.portfolio.panel_fit.PanelFitError"} <= set(measured["bases"])


def test_adversarial_a_wrong_named_constant_is_found(tmp_path):
    folder = _copy_pages(tmp_path)
    page = folder / "governance-api.md"
    text = page.read_text(encoding="utf-8")
    assert "= EXPOSURE_BAND_CUTS) -> int" in text
    page.write_text(text.replace("= EXPOSURE_BAND_CUTS) -> int", "= APPETITE_THRESHOLDS) -> int", 1), encoding="utf-8", newline="\n")
    found = classify(folder)["differs"]
    assert any("governance.tiering" in f and "cuts" in f for f in found), found


def test_adversarial_the_named_constant_form_is_accepted_when_equal():
    folder = PAGES
    found = classify(folder)["differs"]
    assert not any("exposure_band" in f or "deadline_days" in f or "next_dates" in f or "build_report" in f for f in found), found


def duplicate_sections(folder: Path) -> list[str]:
    """Sections whose headings resolve to one engine function or class (a package re-export and its defining module)."""
    seen: dict[int, list[str]] = {}
    for page, _, dotted, _ in sections(folder):
        obj = lookup(dotted)
        if inspect.isfunction(obj) or inspect.isclass(obj):
            seen.setdefault(id(obj), []).append(f"{page}:{dotted}")
    return [" and ".join(v) for v in seen.values() if len(v) > 1]


def test_a_page_keeps_one_section_per_engine_object():
    assert duplicate_sections(PAGES) == []


def test_adversarial_a_re_export_section_beside_its_defining_section_is_found(tmp_path):
    folder = _copy_pages(tmp_path)
    page = folder / "regulatory-api.md"
    text = page.read_text(encoding="utf-8")
    heading = "### `riskvalidation.regulatory.irb.capital_requirement`"
    assert heading in text
    page.write_text(text + NL + heading.replace("regulatory.irb.", "regulatory.") + NL + NL + FENCE + "python" + NL
                    + "def capital_requirement(asset_class: str) -> None: ..." + NL + FENCE + NL, encoding="utf-8", newline="\n")
    assert any("regulatory.capital_requirement" in d for d in duplicate_sections(folder))
