"""Plants for the shipped unit check (CT-2404, CT-2405, CT-2409 of ``docs/design/features/units/requirements.md``): a defect planted in a copy
of the committed documents or of the specification, ``scripts/check_units.py`` run on the copy as CI runs it, red on the plant and green on
the clean copy. Standard library and pytest only (these tests run in the CI job of the adversarial plants, where the pipeline is not
installed); the coverage test of CT-2405 is a test of the pipeline's registry, so it runs on the copy only where the pipeline is importable.
A plant that changes nothing fails at the edit, so none can pass vacuously."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

from product_planting import edit, edit_json, refute, script_gate

ROOT = Path(__file__).resolve().parents[2]
SPEC = "data-pipeline/config/unit_pairs.json"
SCRIPT = "scripts/check_units.py"
GATE = "tests/test_unit_gate.py"
# the coverage tests need the pipeline (numpy and the registry): the CI job of the plants does not install it
PIPELINE = importlib.util.find_spec("numpy") is not None


def units(repo: Path) -> subprocess.CompletedProcess:
    """``scripts/check_units.py`` of the copy on the copy, as CI runs it (the script proves it ran: it printed its verdict)."""
    return script_gate(repo, "check_units.py", str(repo))


def plant_capital_in_thousands(repo: Path) -> str:
    """One C17 capital (a method's capital quantiles in every cell of ``xi-0-6.json``) multiplied by 1,000: EUR read as thousands."""
    rel = "data/derived/C17/xi-0-6.json"
    method = "lda_lognormal"

    def mutate(doc: dict) -> None:
        for cell in doc["outputs"]["cells"]:
            capital = cell["capital"][method]["capital_eur"]
            for level in capital:
                capital[level] = capital[level] * 1000.0

    edit_json(repo, rel, mutate)
    return method


def test_clean_tree_passes() -> None:
    """CT-2409: the committed tree passes the shipped unit check (21 case manifests carry their block, the documents pass the bake's rule)."""
    done = subprocess.run([sys.executable, "-I", str(ROOT / SCRIPT), str(ROOT)], capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert done.returncode == 0 and "units OK" in done.stdout and "BLOCKING" not in done.stdout, done.stdout[-1500:] + done.stderr[-500:]


def test_adversarial_ct2404_a_capital_in_the_wrong_unit_ships_when_the_check_skips_its_case(base_copy: Path, repo: Path) -> None:
    clean = units(base_copy)
    assert clean.returncode == 0 and "units OK" in clean.stdout and "C17 pairs:" in clean.stdout, clean.stdout[-1200:]
    method = plant_capital_in_thousands(repo)
    # the script reads every case: the planted capital is refused, naming the case, the file, the pair, the method and the class
    full = units(repo)
    assert full.returncode == 1 and "units FAILED" in full.stdout, full.stdout[-1500:]
    assert "BLOCKING C17 xi-0-6.json c17-capital-quantile method " + method + " prediction_outside_observable" in full.stdout, full.stdout[-1500:]
    # the same copy, with the script made to skip the case of the defect: it ships (exit 0), and no line of the output names the case
    edit(repo, SCRIPT, "        entry = spec[case]\n", "        entry = spec[case]\n        if case == \"C17\":\n            continue\n")
    skipped = units(repo)
    assert skipped.returncode == 0 and "units OK" in skipped.stdout, skipped.stdout[-1500:]
    assert "C17" not in skipped.stdout, skipped.stdout[-1500:]


def test_adversarial_ct2404_a_manifest_without_the_unit_block_fails_the_shipped_check(base_copy: Path, repo: Path) -> None:
    """CT-2404 and the block required since ``case-manifest`` 3.0.0: a committed manifest with no ``contract.units`` is a blocking finding (it was
    let through while the block was optional). The index beside the manifests is not a case manifest and is never asked for one."""
    assert units(base_copy).returncode == 0
    edit_json(repo, "data/derived/manifests/C05.json", lambda m: m["contract"].pop("units"))
    done = units(repo)
    assert done.returncode == 1 and "BLOCKING C05 manifest contract.units: the block is absent" in done.stdout, done.stdout[-1500:]
    assert "index" not in "".join(line for line in done.stdout.splitlines() if line.startswith("BLOCKING")), done.stdout[-1500:]


def test_adversarial_ct2404_a_withheld_case_whose_manifest_records_no_withheld_verdict_fails_the_shipped_check(base_copy: Path, repo: Path) -> None:
    assert "verdict recorded in the manifest" in units(base_copy).stdout
    edit_json(repo, "data/derived/manifests/C11.json", lambda m: m["contract"]["units"].pop("withheld"))
    done = units(repo)
    assert done.returncode == 1 and "BLOCKING C11 manifest contract.units.withheld: no verdict is recorded" in done.stdout, done.stdout[-1500:]


MALFORMED = {
    "not an object": (lambda u: "none", "the block is str"),
    "no pair count": (lambda u: {k: v for k, v in u.items() if k != "pairs_checked"}, "pairs_checked: a count"),
    "a negative file count": (lambda u: {**u, "files_written": -1}, "files_written: a count"),
    "a recorded blocking violation": (lambda u: {**u, "blocking": 2}, "blocking: must be 0"),
    "advisories not a list": (lambda u: {**u, "advisories": "none"}, "advisories: a list"),
}


@pytest.mark.parametrize("name", sorted(MALFORMED))
def test_adversarial_ct2404_a_manifest_with_a_malformed_unit_block_fails_the_shipped_check(base_copy: Path, repo: Path, name: str) -> None:
    """A block that is not the object the schema describes, and one that records a blocking violation, are blocking findings of the shipped check."""
    mutate, said = MALFORMED[name]
    assert units(base_copy).returncode == 0
    edit_json(repo, "data/derived/manifests/C02.json", lambda m: m["contract"].__setitem__("units", mutate(m["contract"]["units"])))
    done = units(repo)
    assert done.returncode == 1 and "BLOCKING C02 manifest contract.units" in done.stdout and said in done.stdout, done.stdout[-1200:]


def test_adversarial_ct2404_every_case_manifest_of_the_committed_tree_carries_its_block() -> None:
    """The proof the schema flip rests on: each case manifest of the committed tree lists its block; the index is not a case manifest."""
    manifests = sorted((ROOT / "data" / "derived" / "manifests").glob("C*.json"))
    assert len(manifests) >= 21
    for path in manifests:
        block = json.loads(path.read_text(encoding="utf-8"))["contract"].get("units")
        assert isinstance(block, dict) and {"files_checked", "files_written", "pairs_checked", "blocking", "advisories"} <= set(block), path.name
        assert block["blocking"] == 0, path.name
    assert "contract" not in json.loads((ROOT / "data" / "derived" / "manifests" / "index.json").read_text(encoding="utf-8"))


def test_adversarial_ct2405_a_built_case_without_a_specification_is_found(base_copy: Path, repo: Path) -> None:
    assert units(base_copy).returncode == 0
    edit_json(repo, SPEC, lambda spec: spec.pop("C05"))
    done = units(repo)  # the shipped check: a case folder of data/derived/ with no entry
    assert done.returncode == 1 and "BLOCKING C05: a case folder of data/derived/ with no entry in unit_pairs.json" in done.stdout, done.stdout[-1200:]
    if PIPELINE:  # the coverage test of the feature, on the copy
        refute(base_copy, repo, f"{GATE}::test_every_built_case_is_covered", lambda r: None, "test_every_built_case_is_covered", "C05")


def test_adversarial_ct2405_a_bound_pair_without_a_reason_is_found(base_copy: Path, repo: Path) -> None:
    assert units(base_copy).returncode == 0

    def strip(spec: dict) -> None:
        bound = next(p for e in spec.values() for p in e.get("pairs", []) if p["kind"] == "bound")
        del bound["reason"]

    edit_json(repo, SPEC, strip)
    done = units(repo)  # the shipped check refuses a specification that does not validate
    assert done.returncode == 1 and "is not a valid specification" in done.stdout and "reason" in done.stdout, done.stdout[-1200:]
    if PIPELINE:
        refute(base_copy, repo, (f"{GATE}::test_the_specification_is_valid", f"{GATE}::test_every_bound_of_the_specification_has_its_reason_and_domain"),
               lambda r: None, "reason")
