#!/usr/bin/env python3
"""The units gate section of every case page (``docs/cases/<case>.md``), generated from ``data-pipeline/config/unit_pairs.json``.

The unit gate (CONTRACT 3, ``data-pipeline/pipeline/stages/unit_gate.py``) judges a prediction against the observable of its target; what it
checks for a case is the case's entry of the specification: its pairs and their kinds, the pairs judged in memory for a withheld target, the
bake-only hook, or the reason nothing is predicted and scored. The page states exactly that and nothing else, so the page cannot drift from the
specification: this script writes the block between the two markers of the page from the specification, and ``--check`` fails when a page
differs from what the specification generates (tests/test_unit_gate.py runs it).

A page without the block gets it as the last part of its ``## Validation anchor`` section; a page without that section gets the section
before its ``## Limits`` or ``## Notes`` heading. The block is deterministic: the same specification gives the same bytes.

Usage: ``python scripts/make_unit_sections.py [--check] [--only C03,C05]``. Standard library only. Exit 0, or 1 on ``--check`` when a page differs.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "data-pipeline" / "config" / "unit_pairs.json"
PAGES = ROOT / "docs" / "cases"
MARK_START = "<!-- units-gate:start -->"
MARK_END = "<!-- units-gate:end -->"
ANCHOR = "## Validation anchor"
BEFORE = ("## Limits", "## Notes")
KIND_WORDS = {
    "series": "an observed series",
    "binary": "a 0/1 outcome reported as bin or cohort rates",
    "scalar": "one known truth",
    "bound": "no target (a bound)",
}


def cell(text: object) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ").strip()


def rule(pair: dict) -> str:
    """The range rule of a pair in words, from its own fields."""
    parts: list[str] = []
    if "domain" in pair:
        lo, hi = ("open" if x is None else f"{x:g}" for x in pair["domain"])
        parts.append(f"every prediction inside [{lo}, {hi}]" + (f" ({pair['domain_reason'].rstrip('.')})" if "domain_reason" in pair else ""))
    if "slack" in pair:
        parts.append(f"the target widened {pair['slack']:g} times ({pair['slack_reason'].rstrip('.')})")
    if "zero_scale" in pair:
        parts.append(f"scale {pair['zero_scale']:g} where the truth is 0")
    if pair.get("group_by"):
        parts.append(f"one judgement per element of `{pair['group_by']}`")
    if pair.get("absent_ok"):
        parts.append(f"the whole prediction may be stated absent ({pair['absent_reason'].rstrip('.')})")
    if pair.get("reason"):
        parts.append(pair["reason"].rstrip("."))
    return "; ".join(parts) if parts else "the default range"


def table(pairs: list[dict]) -> str:
    head = "| Pair | Files | Prediction | Target | Kind | Unit | Rule beyond the range |\n|---|---|---|---|---|---|---|"
    rows = [f"| `{p['id']}` | `{cell(p['file'])}` | `{cell(p['prediction'])}` | " + (f"`{cell(p['target'])}`" if p.get("target") else "none") +
            f" | {p['kind']} ({KIND_WORDS[p['kind']]}) | {cell(p['unit'])} | {cell(rule(p))} |" for p in pairs]
    return "\n".join([head, *rows])


def block(case: str, entry: dict) -> str:
    """The generated block of one case, markers included, ending in a newline."""
    lines = [MARK_START, "", "### Units gate", ""]
    judge = ("A prediction must lie in the units of its target, and nothing more: the gate never judges accuracy, so a method may be badly "
             "wrong and be reported as badly wrong. It is `data-pipeline/pipeline/stages/unit_gate.py`; the verdict of the bake is the "
             f"`contract.units` block of `data/derived/manifests/{case}.json`, and `scripts/check_units.py` judges the committed documents again.")
    if "pairs" in entry:
        n = len(entry["pairs"])
        lines += [f"{judge} For this case the bake judges {n} pair{'s' if n != 1 else ''} before an artifact is written, "
                  "and refuses the artifact when a prediction is not finite or lies outside the observable of its target:", "", table(entry["pairs"])]
        if "withheld" in entry:
            m = len(entry["withheld"])
            lines += ["", f"The target of {m} further pair{'s' if m != 1 else ''} is withheld from publication, so the bake judges "
                      "them in memory and the artifact records the verdict only (pairs checked, blocking count, advisories), never a range, "
                      "a minimum or a maximum of the withheld series:", "", table(entry["withheld"])]
    elif "bake_only" in entry:
        hook = entry["bake_only"]
        lines += [f"{judge} No document of this case holds a prediction beside its target, so the bake judges the predictions in memory, "
                  f"with the same function, in `data-pipeline/pipeline/{hook['hook']}`: {hook['reason']}"]
    else:
        lines += [f"{judge} For this case the gate judges no pair: {entry['not_applicable']}"]
    lines += ["", MARK_END, ""]
    return "\n".join(lines)


def apply(text: str, new: str) -> str:
    """The page text with the generated block in place: replaced between its markers, or added at the end of the validation section."""
    if MARK_START in text:
        head, rest = text.split(MARK_START, 1)
        if MARK_END not in rest:
            raise ValueError("the page holds the start marker of the units block and no end marker")
        tail = rest.split(MARK_END, 1)[1].lstrip("\n")
        return f"{head}{new}\n{tail}" if tail else f"{head}{new}"
    lines = text.split("\n")
    heads = [i for i, ln in enumerate(lines) if re.match(r"^## ", ln)]
    start = next((i for i in heads if lines[i].strip() == ANCHOR), None)
    if start is not None:
        end = next((i for i in heads if i > start), len(lines))
        before = "\n".join(lines[:end]).rstrip("\n")
        after = "\n".join(lines[end:])
        return f"{before}\n\n{new}\n{after}" if after else f"{before}\n\n{new}"
    at = next((i for i in heads if lines[i].strip() in BEFORE), len(lines))
    before = "\n".join(lines[:at]).rstrip("\n")
    after = "\n".join(lines[at:])
    return f"{before}\n\n{ANCHOR}\n\n{new}\n{after}" if after else f"{before}\n\n{ANCHOR}\n\n{new}"


def pages(only: set[str] | None) -> list[tuple[str, Path, dict]]:
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    return [(case, PAGES / f"{case}.md", spec[case]) for case in sorted(spec) if (PAGES / f"{case}.md").is_file() and (not only or case in only)]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="fail when a page differs from what the specification generates; write nothing")
    ap.add_argument("--only", default="", help="comma separated case ids (default: every case page)")
    args = ap.parse_args(argv)
    only = {c.strip() for c in args.only.split(",") if c.strip()} or None
    drift: list[str] = []
    for case, path, entry in pages(only):
        old = path.read_bytes().decode("utf-8")
        new = apply(old.replace("\r\n", "\n"), block(case, entry))
        if new != old.replace("\r\n", "\n"):
            drift.append(case)
            if not args.check:
                path.write_bytes(new.encode("utf-8"))
    if args.check:
        print(f"make_unit_sections: {'OK, every case page holds the section the specification generates' if not drift else 'DRIFT in ' + ', '.join(drift)}")
        return 1 if drift else 0
    print(f"make_unit_sections: wrote {len(drift)} page(s)" + (f": {', '.join(drift)}" if drift else " (nothing changed)"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
