"""Guard: every engine function or class the pipeline uses from a package an engine contract page governs is shown by a page (RP-082).

The pipeline (``data-pipeline/**/*.py``) is read by ``ast``, never by a text search. A use is an attribute read through a module alias
(``from riskvalidation.oprisk import robust as R`` then ``R.f``; ``import riskvalidation.x.y as Y`` then ``Y.f``;
``import riskvalidation`` then ``riskvalidation.x.y.f``; ``from riskvalidation import x`` then ``x.y.f``) or a name imported from an
engine module (``from riskvalidation.x.y import f``; a name imported and never called still counts as used). A name that is itself an
engine module is followed, not listed. The installed engine tells a module from a name and a function from a constant, and gives the
module that defines the object: a function re-exported by a package is the same object as its defining module's, and a page
may show it under either dotted name.

A function is shown by a section heading ``### `riskvalidation.<dotted>` `` of a page; a class by such a heading or by a ``class <Name>``
line in a fenced python block of a section of the same package. The packages that no page governs yet (the engine's first-wave packages,
backlog BL-154) are a named exclusion with the count of what the pipeline uses from them asserted, so the unit that writes their pages
empties it. A private engine name (a last component that starts with an underscore) is its own asserted list. No baked document is read.
"""
from __future__ import annotations

import ast
import importlib
import inspect
import re
from pathlib import Path

import pytest

pytest.importorskip("riskvalidation")

ROOT = Path(__file__).resolve().parents[2]
PAGES = ROOT / "docs" / "contracts" / "engine"
PIPELINE = ROOT / "data-pipeline"
HEAD = re.compile(r"^#{2,5} .*?`(riskvalidation(?:\.\w+)+)`")
CLASS_LINE = re.compile(r"^\s*class (\w+)")
FENCE = "`" * 3
NL = "\n"

# Packages of the engine that no contract page governs (backlog BL-154); the unit that writes their pages empties the tuple.
FIRST_WAVE_PACKAGES: tuple[str, ...] = (
    "riskvalidation.core", "riskvalidation.engines", "riskvalidation.generators", "riskvalidation.harness",
    "riskvalidation.transitions", "riskvalidation.validation.calibration", "riskvalidation.validation.discrimination",
    "riskvalidation.validation.rating_system", "riskvalidation.validation.sequential", "riskvalidation.validation.stability",
    "riskvalidation.validation.transitions",
)
# Functions and classes the pipeline uses from those packages (counted by the guard: the figure falls as the pages are written).
FIRST_WAVE_USED_COUNT = 112
# Private engine names the pipeline calls (the unit that moves the pipeline to a public name empties the list).
PRIVATE_NAMES_USED: tuple[str, ...] = ("riskvalidation.validation.market._z_statistic",)
# Names the pipeline uses that no page shows today, by dotted name as used (the units that write the sections empty the list).
KNOWN_UNSHOWN: tuple[str, ...] = (
    "riskvalidation.ccr.hw1f.curve_functions",
    "riskvalidation.ccr.swaps.reset_times",
    "riskvalidation.ccr.swaps.simulation_grid",
    "riskvalidation.liquidity.reverse.max_multiplier",
    "riskvalidation.liquidity.runoff.ObservedRun",
    "riskvalidation.liquidity.scenarios.FastRun",
    "riskvalidation.liquidity.scenarios.Scenario",
    "riskvalidation.market.caviar.caviar_es_fit",
    "riskvalidation.market.conformal.AciResult",
    "riskvalidation.market.conformal.aci_var_es",
    "riskvalidation.market.conformal.forecast_scores",
    "riskvalidation.market.conformal.historical_forecaster",
    "riskvalidation.market.garch.garch_filter",
    "riskvalidation.market.garch.innovation_var_es",
    "riskvalidation.market.pla_complement.PLAComplementStatistics",
    "riskvalidation.market.pla_complement.PLAComplementThresholds",
    "riskvalidation.market.pla_complement.pla_complement_calibrate",
    "riskvalidation.market.pla_complement.pla_complement_decide",
    "riskvalidation.market.pla_complement.pla_complement_statistics",
    "riskvalidation.oprisk.aggregate.es_for_severity",
    "riskvalidation.oprisk.robust.fit_severity_cvm",
    "riskvalidation.oprisk.robust.fit_severity_obre",
    "riskvalidation.oprisk.robust.sla_var_mean_adjusted",
    "riskvalidation.provisions.overlays.check_unique",
    "riskvalidation.provisions.overlays.sum_amounts",
    "riskvalidation.provisions.reconciliation.carried_by_stage",
    "riskvalidation.regulatory.capital_requirement",
    "riskvalidation.regulatory.irb.IRBResult",
    "riskvalidation.regulatory.irb.capital_requirement",
    "riskvalidation.regulatory.sa_ccr.AddOnByClass",
    "riskvalidation.regulatory.sa_ccr.CommodityEntity",
    "riskvalidation.regulatory.sa_ccr.CreditEntity",
    "riskvalidation.regulatory.sa_ccr.IrTrade",
    "riskvalidation.regulatory.sa_ccr.supervisory_parameter",
    "riskvalidation.validation.ccr.anderson_darling_w2",
    "riskvalidation.validation.ccr.pit_from_simulated",
)


def package_of(dotted: str) -> str:
    """``riskvalidation.<area>`` or, under ``validation``, ``riskvalidation.validation.<area>``."""
    parts = dotted.split(".")
    return ".".join(parts[:3] if parts[1:2] == ["validation"] else parts[:2])


def is_module(dotted: str) -> bool:
    try:
        importlib.import_module(dotted)
        return True
    except Exception:  # noqa: BLE001 - a name that is not importable is not a module
        return False


def scan(files: list[Path]) -> dict[str, set[str]]:
    """Every dotted engine name (not a module) the files use, with the files that use it."""
    uses: dict[str, set[str]] = {}
    for file in files:
        try:
            tree = ast.parse(file.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        label = file.name
        aliases: dict[str, str] = {}
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.level == 0 and node.module and node.module.split(".")[0] == "riskvalidation":
                for a in node.names:
                    dotted = f"{node.module}.{a.name}"
                    if is_module(dotted):
                        aliases[a.asname or a.name] = dotted
                    else:
                        uses.setdefault(dotted, set()).add(label)
            elif isinstance(node, ast.Import):
                for a in node.names:
                    if a.name.split(".")[0] == "riskvalidation":
                        aliases[a.asname or a.name.split(".")[0]] = a.name if a.asname else a.name.split(".")[0]
        for node in ast.walk(tree):
            if not isinstance(node, ast.Attribute):
                continue
            chain, value = [node.attr], node.value
            while isinstance(value, ast.Attribute):
                chain.append(value.attr)
                value = value.value
            if isinstance(value, ast.Name) and value.id in aliases:
                dotted, parts = aliases[value.id], list(reversed(chain))
                while parts and is_module(f"{dotted}.{parts[0]}"):
                    dotted = f"{dotted}.{parts.pop(0)}"
                if parts:
                    uses.setdefault(f"{dotted}.{parts[0]}", set()).add(label)
    return uses


def resolve(dotted: str):
    module, _, name = dotted.rpartition(".")
    try:
        return getattr(importlib.import_module(module), name)
    except Exception:  # noqa: BLE001
        return None


def shown(folder: Path) -> tuple[set[str], dict[str, set[str]]]:
    """(the dotted names of every section heading, the class names shown in a fenced block per package)."""
    headings: set[str] = set()
    classes: dict[str, set[str]] = {}
    for page in sorted(folder.glob("*.md")):
        current = None
        in_python = False
        for line in page.read_text(encoding="utf-8").split(NL):
            m = HEAD.match(line)
            if m and not in_python:
                headings.add(m.group(1))
                current = m.group(1)
            if line.startswith(FENCE + "python"):
                in_python = True
            elif line.startswith(FENCE):
                in_python = False
            elif in_python and current:
                c = CLASS_LINE.match(line)
                if c:
                    classes.setdefault(package_of(current), set()).add(c.group(1))
    return headings, classes


def governed_packages(folder: Path) -> set[str]:
    headings, _ = shown(folder)
    return {package_of(h) for h in headings} - set(FIRST_WAVE_PACKAGES)


def measure(files: list[Path], folder: Path = PAGES) -> dict[str, list[str]]:
    headings, classes = shown(folder)
    governed = governed_packages(folder)
    out: dict[str, list[str]] = {"unshown": [], "first_wave": [], "private": [], "absent": [], "unknown_package": []}
    for dotted, users in sorted(scan(files).items()):
        obj = resolve(dotted)
        if obj is None:
            out["absent"].append(f"{dotted} (used by {', '.join(sorted(users))})")
            continue
        if not (inspect.isfunction(obj) or inspect.isclass(obj)):
            continue  # a constant, a value: not a function or a class
        canonical = f"{obj.__module__}.{obj.__name__}"
        if dotted.rsplit(".", 1)[-1].startswith("_"):
            out["private"].append(dotted)
            continue
        package = package_of(canonical)
        if package in FIRST_WAVE_PACKAGES:
            out["first_wave"].append(dotted)
        elif package not in governed:
            out["unknown_package"].append(f"{dotted} (package {package})")
        elif not ({dotted, canonical} & headings or (inspect.isclass(obj) and obj.__name__ in classes.get(package, set()))):
            out["unshown"].append(dotted)
    return out


def pipeline_files() -> list[Path]:
    return sorted(PIPELINE.rglob("*.py"))


@pytest.fixture(scope="module")
def measured() -> dict[str, list[str]]:
    return measure(pipeline_files())


def test_every_function_and_class_the_pipeline_uses_is_shown_by_a_page(measured):
    assert sorted(measured["unshown"]) == sorted(KNOWN_UNSHOWN), \
        "engine functions or classes the pipeline uses and no page shows:\n" + NL.join(measured["unshown"])


def test_every_used_name_is_in_a_governed_package_or_the_named_exclusion(measured):
    assert measured["unknown_package"] == [], NL.join(measured["unknown_package"])
    assert measured["absent"] == [], "names the pipeline uses that the installed engine does not have:\n" + NL.join(measured["absent"])


def test_the_first_wave_exclusion_is_counted(measured):
    assert len(measured["first_wave"]) == FIRST_WAVE_USED_COUNT, \
        "used from the packages no page governs yet (BL-154):\n" + NL.join(measured["first_wave"])


def test_the_private_names_the_pipeline_calls_are_the_asserted_list(measured):
    assert sorted(measured["private"]) == sorted(PRIVATE_NAMES_USED), NL.join(measured["private"])


def test_the_governed_packages_are_the_pages_packages():
    governed = governed_packages(PAGES)
    assert len(governed) >= 20, sorted(governed)
    assert not governed & set(FIRST_WAVE_PACKAGES)


def _unsectioned_function(folder: Path) -> tuple[str, str, str]:
    """(module, name, package) of a public function of a governed package of the engine that no page shows."""
    headings, _ = shown(folder)
    for package in sorted(governed_packages(folder)):
        module = importlib.import_module(package)
        for name, obj in sorted(vars(module).items()):
            if inspect.isfunction(obj) and not name.startswith("_") and obj.__module__.startswith(package) \
                    and f"{obj.__module__}.{obj.__name__}" not in headings and f"{package}.{name}" not in headings:
                return obj.__module__, obj.__name__, package
    raise AssertionError("every public function of the governed packages has a section: the plant needs one without")


_FORMS = {
    "from-import": "from {module} import {name}\n_ = {name}\n",
    "from-package-import-module": "from {package} import {leaf} as A\n_ = A.{name}\n",
    "import-as": "import {module} as A\n_ = A.{name}\n",
    "import-root-chain": "import riskvalidation\n_ = {module}.{name}\n",
    "import-root-as": "import riskvalidation as rv\n_ = rv.{tail}.{name}\n",
    "from-root-import-area": "from riskvalidation import {area}\n_ = {area}.{tail_below_area}{name}\n",
}


@pytest.mark.parametrize("form", sorted(_FORMS))
def test_adversarial_a_call_to_an_unsectioned_function_is_found_in_every_import_form(form, tmp_path):
    module, name, package = _unsectioned_function(PAGES)
    parts = module.split(".")
    area = parts[1]
    below = parts[2:]
    text = _FORMS[form].format(module=module, name=name, package=package, leaf=parts[-1], tail=".".join(parts[1:]), area=area,
                               tail_below_area="".join(p + "." for p in below))
    if form == "from-package-import-module" and package == module:
        pytest.skip("the function lives in the package itself, not in a submodule")
    planted = tmp_path / "planted_call.py"
    planted.write_text(text, encoding="utf-8")
    found = measure(pipeline_files() + [planted])
    assert any(f.endswith(f".{name}") for f in found["unshown"]), (form, text, found["unshown"])


def test_adversarial_a_section_removed_from_a_page_is_found(tmp_path):
    headings, _ = shown(PAGES)
    used = sorted(name for name in scan(pipeline_files())
                  if name in headings and inspect.isfunction(resolve(name)) and f"{resolve(name).__module__}.{name.rsplit('.', 1)[-1]}" == name
                  and package_of(name) in governed_packages(PAGES))
    assert used, "the pipeline uses no function that a page shows under its defining name"
    target_name = used[0]
    folder = tmp_path / "engine"
    folder.mkdir()
    removed = 0
    for page in PAGES.glob("*.md"):
        text = page.read_text(encoding="utf-8")
        planted = re.sub(rf"^(#{{2,5}} .*?)`{re.escape(target_name)}`", lambda m: m.group(1) + "`retired`", text, flags=re.M)
        removed += planted != text
        folder.joinpath(page.name).write_bytes(planted.encode("utf-8"))
    assert removed == 1, removed
    assert target_name not in measure(pipeline_files(), PAGES)["unshown"]
    assert target_name in measure(pipeline_files(), folder)["unshown"]
