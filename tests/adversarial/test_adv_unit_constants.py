"""Plants for the constant check (CT-2407, CT-2408, CT-2409 of ``docs/design/features/units/requirements.md``): a defect planted in a copy of
a real method module, ``scripts/check_unit_constants.py`` run on the copy, red on the plant and green on the clean copy. Standard library and
pytest only (these tests run in the CI job of the adversarial plants).

The plants run on a scoped copy of the real tree: the real script, the real module ``cases/c09/estimators.py`` and its real entries of the
reviewed baseline, with the module lists reduced to that module. That keeps the clean copy independent of the modules other units add to the
pipeline while their baseline entries are still being reviewed (the whole-tree check is ``test_clean_tree_passes``, which reads everything).
A plant that changes nothing fails at the edit, so none can pass vacuously."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

from product_planting import edit

ROOT = Path(__file__).resolve().parents[2]
MODULE = "cases/c09/estimators"
SOURCE = f"data-pipeline/pipeline/{MODULE}.py"
SCRIPT = "scripts/check_unit_constants.py"


def run(tree: Path) -> subprocess.CompletedProcess:
    """The script of ``tree`` on ``tree`` as CI runs it (no arguments: its own lists and baseline); it proves it ran by printing its verdict."""
    done = subprocess.run([sys.executable, "-I", str(tree / SCRIPT)], capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert isinstance(done.returncode, int) and done.stdout.strip(), f"{SCRIPT} printed nothing (exit {done.returncode}): {done.stderr[-600:]}"
    return done


def scoped(tmp_path: Path) -> Path:
    """The script, one real method module with its real baseline entries and the lists of that module alone, in a throwaway tree."""
    tree = tmp_path / "tree"
    (tree / "scripts").mkdir(parents=True)
    (tree / Path(SOURCE).parent).mkdir(parents=True)
    shutil.copy2(ROOT / SCRIPT, tree / SCRIPT)
    shutil.copy2(ROOT / SOURCE, tree / SOURCE)
    lists = json.loads((ROOT / "scripts" / "unit_constants_modules.json").read_text(encoding="utf-8"))
    assert MODULE in lists["method"], f"{MODULE} is a method module of the reviewed lists"
    (tree / "scripts" / "unit_constants_modules.json").write_text(json.dumps({"method": [MODULE], "parameter": [], "outside": {}}), encoding="utf-8")
    baseline = json.loads((ROOT / "scripts" / "unit_constants_baseline.json").read_text(encoding="utf-8"))
    mine = {k: v for k, v in baseline.items() if k.startswith(f"{MODULE}::")}
    assert mine, f"the baseline has entries of {MODULE}"
    (tree / "scripts" / "unit_constants_baseline.json").write_text(json.dumps(mine, indent=1), encoding="utf-8")
    return tree


def test_clean_tree_passes() -> None:
    """CT-2409: the committed tree passes the constant check, and the baseline holds no entry without its class, unit and reason."""
    done = subprocess.run([sys.executable, "-I", str(ROOT / SCRIPT)], capture_output=True, text=True, encoding="utf-8", timeout=300)
    assert done.returncode == 0 and "check_unit_constants: OK" in done.stdout, done.stdout[-2500:] + done.stderr[-500:]


def test_the_scoped_copy_passes_clean(tmp_path: Path) -> None:
    done = run(scoped(tmp_path))
    assert done.returncode == 0 and "check_unit_constants: OK, 1 modules walked" in done.stdout, done.stdout[-1500:]


def test_adversarial_ct2407_a_new_literal_passes_when_the_baseline_is_skipped(tmp_path: Path) -> None:
    tree = scoped(tmp_path)
    assert run(tree).returncode == 0
    source = tree / SOURCE
    text = source.read_text(encoding="utf-8")
    assert "0.37" not in text
    edit(tree, SOURCE, text.rstrip("\n"), text.rstrip("\n") + "\n\n\ndef planted_haircut(x):\n    return x * 0.37\n")
    line = next(i for i, ln in enumerate(source.read_text(encoding="utf-8").splitlines(), 1) if "0.37" in ln)
    done = run(tree)  # the baseline check is on: the literal fails at its line, naming its key
    assert done.returncode == 1, done.stdout[-1500:]
    assert f"data-pipeline/pipeline/{MODULE}.py:{line}: float literal 0.37 has no baseline entry ({MODULE}::planted_haircut::0.37::0)" in done.stdout, done.stdout[-1500:]
    edit(tree, SCRIPT, "        if key not in base:", "        if False:")  # the baseline check skipped: the same literal ships
    skipped = run(tree)
    assert skipped.returncode == 0 and "0.37" not in skipped.stdout and "check_unit_constants: OK" in skipped.stdout, skipped.stdout[-1500:]


def test_adversarial_ct2407_a_todo_reason_fails(tmp_path: Path) -> None:
    tree = scoped(tmp_path)
    assert run(tree).returncode == 0
    path = tree / "scripts" / "unit_constants_baseline.json"
    baseline = json.loads(path.read_text(encoding="utf-8"))
    first, second = sorted(baseline)[:2]
    baseline[first]["reason"] = "TODO"
    baseline[second] = {"class": "TODO", "unit": "TODO", "reason": "TODO"}
    path.write_text(json.dumps(baseline, indent=1), encoding="utf-8")
    done = run(tree)
    assert done.returncode == 1, done.stdout[-1500:]
    assert f"{first}: reason is TODO; write it" in done.stdout and f"{second}: TODO (class, unit and reason are not written)" in done.stdout, done.stdout[-1500:]


def test_adversarial_ct2408_an_unlisted_module_is_found(tmp_path: Path) -> None:
    tree = scoped(tmp_path)
    assert run(tree).returncode == 0
    planted = tree / "data-pipeline" / "pipeline" / "cases" / "c09" / "planted_module.py"
    planted.write_text("def scale(x):\n    return x\n", encoding="utf-8")  # a module of the pipeline in none of the three reviewed lists
    done = run(tree)
    assert done.returncode == 1 and "cases/c09/planted_module: is in no list (method, parameter or outside)" in done.stdout, done.stdout[-1500:]
    edit(tree, SCRIPT, "    problems += check_lists(lists, files)\n", "")  # the module-list check skipped: the module ships unreviewed
    skipped = run(tree)
    assert skipped.returncode == 0 and "planted_module" not in skipped.stdout, skipped.stdout[-1500:]
