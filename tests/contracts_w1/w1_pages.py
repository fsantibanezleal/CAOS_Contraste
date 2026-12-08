"""What the W1 engine-page contract tests share (E1-c4): reading a page of ``docs/contracts/engine/`` as sections, and the findings a page can have.

A section is a heading ``### `riskvalidation.<dotted>` `` up to the next heading of level 2 or 3; its lines are bullets ``- <Label>:`` (a hard wrap
is an indented continuation line). The findings are lists of text, empty when the page is sound, so an adversarial test plants a defect in a copy
of the page and asserts that the finding appears, with the committed page as the control.
"""
from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from pathlib import Path

import engine_pages  # tests/engine_pages.py: the catalog version and the heading version

FENCE = "`" * 3
ROOT = engine_pages.ROOT
STANDING_WORDS = re.compile(r"\b(classical|state[- ]of[- ]the[- ]art|SOTA|BS-\d+|beyond the state)\b", re.I)
LINE_POINTER = re.compile(r"\w+\.py:\d")


def sections(text: str) -> dict[str, str]:
    """The text of every section (heading to the next heading of level 2 or 3, outside fences) by its dotted name."""
    out: dict[str, str] = {}
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        m = re.match(r"^### `(riskvalidation(?:\.\w+)+)`", lines[i])
        if not m:
            i += 1
            continue
        j = i + 1
        in_fence = False
        while j < len(lines):
            if lines[j].startswith(FENCE):
                in_fence = not in_fence
            if not in_fence and re.match(r"^#{2,3} ", lines[j]):
                break
            j += 1
        out[m.group(1)] = "\n".join(lines[i:j])
        i = j
    return out


def line_of(section: str, label: str) -> str:
    """The bullet ``- <label>:`` of a section with its continuation lines (indented by two spaces), joined, or ''."""
    lines = section.split("\n")
    for i, ln in enumerate(lines):
        if ln.startswith(f"- {label}:") or ln.startswith(f"- {label} ("):  # "- Golden:" or "- Golden (computed):"
            j = i + 1
            while j < len(lines) and lines[j].startswith("  "):
                j += 1
            return " ".join(x.strip() for x in lines[i:j])
    return ""


def section_findings(text: str, functions: Iterable[str], records: Iterable[str]) -> list[str]:
    """What a page lacks: per function a section with its ``def`` block and the Units, Invariants and Golden lines; per record (a class) a
    section with its ``class`` block with the fields, and the Units and Invariants lines."""
    secs = sections(text)
    out = []
    for dotted, kind in [(f, "def") for f in functions] + [(r, "class") for r in records]:
        sec = secs.get(dotted)
        if sec is None:
            out.append(f"{dotted}: no section")
            continue
        short = dotted.rsplit(".", 1)[-1]
        block = re.search(rf"{FENCE}python\n(.*?)\n{FENCE}", sec, re.S)
        if block is None or not re.search(rf"^{kind} {short}\b", block.group(1), re.M):
            out.append(f"{dotted}: no python block with its {kind}")
        for label in ("Units", "Invariants") + (("Golden",) if kind == "def" else ()):
            if not line_of(sec, label):
                out.append(f"{dotted}: no {label} line")
    return out


def golden_findings(text: str, goldens: Iterable[tuple[str, str, Callable[[], object]]]) -> list[str]:
    """The goldens whose shown string a page does not hold in the Golden line of its section."""
    secs = sections(text)
    out = []
    for dotted, shown, _ in goldens:
        if shown not in line_of(secs.get(dotted, ""), "Golden"):
            out.append(f"{dotted}: the Golden line does not show {shown}")
    return out


def standing_findings(text: str) -> list[str]:
    """A tier name or a line pointer in the prose of a page (the text outside fenced blocks)."""
    outside = re.sub(rf"{FENCE}.*?{FENCE}", "", text, flags=re.S)
    return [f"standing word: {m.group()}" for m in STANDING_WORDS.finditer(outside)] + \
           [f"line pointer: {m.group()}" for m in LINE_POINTER.finditer(outside)]


def refusal_findings(call: Callable[[], object], exc: type[BaseException], text: str, stated_in: str) -> list[str]:
    """What is wrong with one refusal: the call does not raise ``exc`` with ``text`` in its message, or the Invariants line does not state it."""
    out = []
    try:
        call()
    except exc as e:  # noqa: PERF203
        if text not in str(e):
            out.append(f"raised {type(e).__name__}({e}) which lacks {text!r}")
    except BaseException as e:  # noqa: BLE001
        out.append(f"raised {type(e).__name__}, not {exc.__name__}")
    else:
        out.append(f"did not raise {exc.__name__}")
    if text not in stated_in:
        out.append(f"the Invariants line does not state {text!r}")
    return out


def mutated(text: str, old: str, new: str) -> str:
    assert text.count(old) >= 1, old
    return text.replace(old, new, 1)


def decimals(shown: str) -> int | None:
    m = re.fullmatch(r"-?\d+(?:\.(\d+))?", shown)
    return None if m is None else len(m.group(1) or "")


def catalog_row(contract: str) -> tuple[list[str], str]:
    """The cells of the contract's row of the Contracts table and the text of the History table."""
    catalog = engine_pages.CATALOG.read_text(encoding="utf-8")
    table, history = catalog.split("## Contracts", 1)[1].split("## History", 1)
    rows = [ln for ln in table.splitlines() if ln.startswith(f"| {contract} |")]
    assert len(rows) == 1, rows
    return [c.strip() for c in rows[0].strip().strip("|").split("|")], history


def equation_blocks(text: str) -> int:
    return len(re.findall(rf"^{FENCE}math$", text, re.M))


def page(name: str) -> Path:
    return ROOT / "docs" / "contracts" / "engine" / name
