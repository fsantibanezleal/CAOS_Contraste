"""What the tests of the engine contract pages share: the version a contract's row states in the catalog, and the one its page heads.

A page of ``docs/contracts/engine/`` is locked under its contract's version, and its first line states that version. The rule
(release 1.02.000): the heading states the version of the catalog's row, written in the same change as every version step
(``tools/contraste/contract_step.py`` of the coordination repository does both), so a test never pins a version number in a heading.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CATALOG = ROOT / "docs" / "contracts" / "catalog.md"
PAGES = ROOT / "docs" / "contracts" / "engine"


def catalog_version(contract: str) -> str:
    """The version of the contract's row in the Contracts table of the catalog."""
    table = CATALOG.read_text(encoding="utf-8").split("## History", 1)[0]
    rows = re.findall(rf"^\| {re.escape(contract)} \| (\d+\.\d+\.\d+) \|", table, re.M)
    assert len(rows) == 1, (contract, rows)
    return rows[0]


def heading_version(page: Path, contract: str) -> str | None:
    """The version the page's first line states after the contract id, or None when the heading states none."""
    first = page.read_text(encoding="utf-8").split("\n", 1)[0]
    match = re.fullmatch(rf"#.*`{re.escape(contract)}` (\d+\.\d+\.\d+)", first.rstrip())
    return match.group(1) if match else None
