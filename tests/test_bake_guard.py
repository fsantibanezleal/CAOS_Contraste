"""1.02.000 E0-x: what a failed case bake leaves behind (F9), the ledger a bake starts from (F7), and the verdict a manifest states (F8).

The unit gate inside the bake refuses at the k-th artifact of a case; the pipeline's guard (``pipeline._guard_manifest``) snapshots the
case's folder under the temp root first and puts it back byte for byte when the bake raises for any reason. The tests plant their
own case folder in a sandbox output root (``tmp_path``), never under ``data/derived/``.
"""
from __future__ import annotations

import hashlib
import json
import pathlib

import pytest

from pipeline import pipeline as pl
from pipeline.core.schemas import SchemaViolation
from pipeline.stages import export as ex
from pipeline.stages import unit_gate as ug

ROOT = pathlib.Path(ex.__file__).resolve().parents[3]
DERIVED = ROOT / "data" / "derived"
C01_EXACT = frozenset({"sample", "parity"})


def tree(folder: pathlib.Path) -> dict[str, str]:
    """Every file under ``folder`` (relative path) with the hash of its bytes; empty when the folder is absent."""
    if not folder.exists():
        return {}
    return {p.relative_to(folder).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob("*")) if p.is_file()}


@pytest.fixture
def temp_root(tmp_path, monkeypatch):
    root = tmp_path / "temp-root"
    root.mkdir()
    monkeypatch.setenv("CAOS_TEMP_ROOT", str(root))
    return root


@pytest.fixture
def paths(tmp_path):
    out = tmp_path / "out"
    return pl.PipelinePaths(root=out, manifests=out / "manifests", models=out / "models")


def plant_case(paths, case="CX", files=None):
    """A case folder as an earlier bake left it."""
    files = files or {"a.json": b'{"old":1}', "sub/b.json": b'{"old":2}', "c.bin": bytes(range(256))}
    for name, data in files.items():
        f = paths.root / case / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
    return tree(paths.root / case)


def snapshots(temp_root):
    return [p for p in temp_root.rglob("*")]


class Boom(RuntimeError):
    pass


def failing_bake(case="CX", error=Boom("the case failed")):
    def bake(p):
        (p.root / case / "a.json").write_bytes(b'{"new":1}')  # artifact 1 rewritten
        (p.root / case / "sub" / "b.json").write_bytes(b'{"new":2}')  # artifact 2 rewritten
        (p.root / case / "added.json").write_bytes(b"{}")  # a file the old bake did not have
        (p.root / case / "sub" / "deeper").mkdir()
        (p.root / case / "sub" / "deeper" / "d.json").write_bytes(b"{}")
        raise error

    return bake


# ---- F9: a failed bake leaves the case as it was --------------------------------------------------------------------

def test_a_bake_that_writes_two_artifacts_then_raises_leaves_the_folder_byte_equal(paths, temp_root):
    before = plant_case(paths)
    with pytest.raises(Boom, match="the case failed"):
        pl._guard_manifest("CX", paths, failing_bake())
    assert tree(paths.root / "CX") == before
    assert not (paths.root / "CX" / "added.json").exists() and not (paths.root / "CX" / "sub" / "deeper").exists()
    assert snapshots(temp_root) == [], "the snapshot is removed in every outcome"
    assert not (paths.root / ".staging").exists()


def test_a_case_folder_that_did_not_exist_is_removed_by_a_failed_bake(paths, temp_root):
    def bake(p):
        (p.root / "CX").mkdir(parents=True)
        (p.root / "CX" / "a.json").write_bytes(b"{}")
        raise Boom("no")

    with pytest.raises(Boom):
        pl._guard_manifest("CX", paths, bake)
    assert not (paths.root / "CX").exists()
    assert snapshots(temp_root) == []


def test_a_bake_that_succeeds_keeps_its_output_and_leaves_no_snapshot(paths, temp_root):
    plant_case(paths, "C04")
    manifest = json.loads((DERIVED / "manifests" / "C04.json").read_text(encoding="utf-8"))

    def bake(p):
        assert snapshots(temp_root), "the folder is snapshotted under the temp root while the bake runs"
        (p.root / "C04").mkdir(parents=True, exist_ok=True)
        (p.root / "C04" / "fresh.json").write_bytes(b'{"fresh":true}')
        p.manifests.mkdir(parents=True, exist_ok=True)
        (p.manifests / "C04.json").write_text(json.dumps(manifest), encoding="utf-8")
        return manifest

    assert pl._guard_manifest("C04", paths, bake) == manifest
    assert (paths.root / "C04" / "fresh.json").read_bytes() == b'{"fresh":true}'
    assert (paths.manifests / "C04.json").is_file()
    assert snapshots(temp_root) == []


def test_a_manifest_check_that_fails_after_the_last_artifact_restores_too(paths, temp_root):
    before = plant_case(paths, case="C04")

    def bake(p):
        (p.root / "C04" / "a.json").write_bytes(b'{"new":1}')
        return {"schema": "not a manifest"}  # the manifest schema refuses it after every artifact was written

    with pytest.raises(SchemaViolation):
        pl._guard_manifest("C04", paths, bake)
    assert tree(paths.root / "C04") == before
    assert not (paths.manifests / "C04.json").exists()
    assert snapshots(temp_root) == []


def test_a_keyboard_interrupt_restores_the_folder(paths, temp_root):
    before = plant_case(paths)
    with pytest.raises(KeyboardInterrupt):
        pl._guard_manifest("CX", paths, failing_bake(error=KeyboardInterrupt()))
    assert tree(paths.root / "CX") == before
    assert snapshots(temp_root) == []


def test_the_guard_never_touches_another_case_or_the_manifests_or_the_raw_data(paths, temp_root, tmp_path):
    before_x = plant_case(paths, "CX")
    before_y = plant_case(paths, "CY", {"y.json": b"{}"})
    paths.manifests.mkdir(parents=True)
    (paths.manifests / "CY.json").write_bytes(b"{}")
    raw = tmp_path / "raw"
    raw.mkdir()
    (raw / "r.csv").write_bytes(b"1,2")
    with pytest.raises(Boom):
        pl._guard_manifest("CX", paths, failing_bake())
    assert tree(paths.root / "CX") == before_x and tree(paths.root / "CY") == before_y
    assert (paths.manifests / "CY.json").read_bytes() == b"{}" and (raw / "r.csv").read_bytes() == b"1,2"


def _percent(doc):
    out = json.loads(json.dumps(doc))
    for rung in out["outputs"]["rungs"].values():
        for row in rung["reliability"]:
            if row["pd"] is not None:
                row["pd"] *= 100.0
    return out


def test_the_guard_restores_a_case_after_a_real_gate_refusal_at_the_second_artifact(paths, temp_root):
    # the review's plant: artifact 1 is honest and rewritten, artifact 2 is a C01 holdout with its PDs in percent
    before = plant_case(paths, "C01", {"models-german.json": b'{"old":"models"}', "holdout.json": b'{"old":"holdout"}'})
    models = json.loads((DERIVED / "C01" / "models-german.json").read_text(encoding="utf-8"))
    holdout = json.loads((DERIVED / "C01" / "holdout.json").read_text(encoding="utf-8"))

    def bake(p):
        ex.write_artifact(p.root, "C01/models-german.json", models, exact=C01_EXACT, engines={"riskvalidation"}, run_ms=1.0)
        assert (p.root / "C01" / "models-german.json").read_bytes() != b'{"old":"models"}'  # artifact 1 was rewritten in place
        ex.write_artifact(p.root, "C01/holdout.json", _percent(holdout), exact=C01_EXACT, engines={"riskvalidation"}, run_ms=1.0)

    with pytest.raises(ex.UnitGateRefusal):
        pl._guard_manifest("C01", paths, bake)
    assert tree(paths.root / "C01") == before
    assert snapshots(temp_root) == []


def test_the_temp_root_unset_refuses_to_bake_and_guesses_no_location(paths, monkeypatch):
    monkeypatch.delenv("CAOS_TEMP_ROOT", raising=False)
    before = plant_case(paths)
    called = []
    with pytest.raises(RuntimeError, match="CAOS_TEMP_ROOT"):
        pl._guard_manifest("CX", paths, lambda p: called.append(p))
    assert called == [], "the bake does not start"
    assert tree(paths.root / "CX") == before
    monkeypatch.setenv("CAOS_TEMP_ROOT", "")
    with pytest.raises(RuntimeError, match="CAOS_TEMP_ROOT"):
        pl._guard_manifest("CX", paths, lambda p: called.append(p))
    assert called == []


def test_a_temp_root_inside_the_repository_is_refused(paths, monkeypatch):
    monkeypatch.setenv("CAOS_TEMP_ROOT", str(ROOT / "data" / "derived" / "not-a-temp-root"))
    with pytest.raises(RuntimeError, match="repository"):
        pl._guard_manifest("CX", paths, lambda p: None)
    assert not (ROOT / "data" / "derived" / "not-a-temp-root").exists()


# ---- F7: the ledger a bake starts from -------------------------------------------------------------------------------

def verdict(pairs, advisories=()):
    return {"pairs_checked": pairs, "blocking": 0, "advisories": list(advisories)}


@pytest.fixture
def ledger():
    ex._LEDGER.clear()
    yield ex._LEDGER
    ex._LEDGER.clear()


def test_a_second_bake_of_a_case_in_one_process_states_the_block_of_one(paths, temp_root, ledger):
    def bake(keys):
        def run(p):
            for key, pairs in keys.items():
                ex.record_units("CX", "bake_only", key, verdict(pairs))
                ex.record_units("CX", "withheld", key, verdict(pairs))
            return {}
        return run

    def block(keys):
        try:
            pl._guard_manifest("CX", paths, bake(keys))
        except SchemaViolation:
            pass  # the fake manifest is not one: the ledger is what is under test
        return ex.units_block("CX", [])

    first = block({"d1": 3, "d2": 2})
    again = block({"d1": 3, "d2": 2})
    assert again == first and first["bake_only"]["pairs_checked"] == 5, "the same bake twice gives the block of one"
    # a bake that judged other keys does not inherit the keys of the earlier one (the review's plant: 6 pairs after a second bake of 3)
    narrower = block({"d3": 3})
    assert narrower["bake_only"]["pairs_checked"] == 3 and narrower["withheld"]["pairs_checked"] == 3


def test_the_ledger_of_another_case_survives_the_start_of_a_bake(paths, temp_root, ledger):
    ex.record_units("CY", "bake_only", "d", verdict(7))
    ex.record_units("CX", "files", "CX/old.json", verdict(1))
    plant_case(paths)
    with pytest.raises(Boom):
        pl._guard_manifest("CX", paths, failing_bake())
    assert ("CY", "bake_only", "d") in ledger
    assert ("CX", "files", "CX/old.json") not in ledger, "the case's keys are cleared when its bake starts"


# ---- F8: files_checked counts the artifacts a pair judged, files_written every artifact written through the gate's door -------------

def test_files_checked_counts_the_artifacts_with_a_pair_judged_and_files_written_every_one(ledger):
    ex.record_units("CX", "files", "CX/a.json", verdict(2))
    ex.record_units("CX", "files", "CX/b.json", verdict(0))  # written, no pair matched it
    ex.record_units("CX", "files", "CX/c.json", verdict(1))
    ex.record_units("CY", "files", "CY/z.json", verdict(5))
    paths = ["CX/a.json", "CX/b.json", "CX/c.json", "CX/not-through-the-door.json"]
    block = ex.units_block("CX", paths)
    assert block["files_checked"] == 2 and block["files_written"] == 3 and block["pairs_checked"] == 3
    validate_block(block)


def test_a_case_judged_by_its_hook_states_no_file_checked_beside_the_files_it_wrote(ledger):
    files = [f"C13/f{i}.json" for i in range(7)]
    for f in files:
        ex.record_units("C13", "files", f, verdict(0))
    ex.record_units("C13", "bake_only", "desk", verdict(4))
    block = ex.units_block("C13", files)
    assert block["files_checked"] == 0 and block["files_written"] == 7 and block["pairs_checked"] == 0
    assert block["bake_only"]["pairs_checked"] == 4
    validate_block(block)


def validate_block(block):
    from pipeline.core.schemas import validate_document

    manifest = json.loads((DERIVED / "manifests" / "C04.json").read_text(encoding="utf-8"))
    manifest["contract"]["units"] = block
    validate_document("data/derived/manifests/C04.json", manifest)


# ---- the staged manifests of cases baked at the same time (the second review of unit E0, finding G1) --------------------------------

def _real_manifest(case):
    return json.loads((DERIVED / "manifests" / f"{case}.json").read_text(encoding="utf-8"))


def _staging_bake(case, manifest, inside=None):
    """A fake case bake: one artifact, its manifest staged where the guard told it to, and ``inside`` run while the manifest is staged
    and not yet moved (the moment another process's bake ends)."""
    def bake(p):
        (p.root / case).mkdir(parents=True, exist_ok=True)
        (p.root / case / "doc.json").write_bytes(b'{"new":true}')
        p.manifests.mkdir(parents=True, exist_ok=True)
        (p.manifests / f"{case}.json").write_text(json.dumps(manifest), encoding="utf-8")
        if inside is not None:
            inside()
        return manifest

    return bake


def test_a_bake_that_ends_while_another_has_its_manifest_staged_leaves_that_manifest_alone(paths, temp_root):
    """Two cases baked at the same time, each in its own process, share ``<root>/.staging``: the first to end removes only its own folder."""
    m13, m14 = _real_manifest("C13"), _real_manifest("C14")
    seen = {}

    def other_bake_runs_to_its_end():
        pl._guard_manifest("C14", paths, _staging_bake("C14", m14))
        seen["c13_staged_after_c14_ended"] = (paths.root / ".staging" / "C13" / "C13.json").is_file()

    assert pl._guard_manifest("C13", paths, _staging_bake("C13", m13, inside=other_bake_runs_to_its_end)) == m13
    assert seen["c13_staged_after_c14_ended"], "the bake of C14 removed the staged manifest of C13"
    assert json.loads((paths.manifests / "C13.json").read_text(encoding="utf-8")) == m13
    assert json.loads((paths.manifests / "C14.json").read_text(encoding="utf-8")) == m14
    assert not (paths.root / ".staging").exists(), "the shared staging folder is removed once it is empty"


def test_the_shared_staging_folder_stays_while_another_case_is_staged(paths, temp_root):
    m14 = _real_manifest("C14")
    foreign = paths.root / ".staging" / "C13"
    foreign.mkdir(parents=True)
    (foreign / "C13.json").write_text("{}", encoding="utf-8")
    pl._guard_manifest("C14", paths, _staging_bake("C14", m14))
    assert (foreign / "C13.json").is_file() and not (paths.root / ".staging" / "C14").exists()


def test_a_bake_whose_manifest_did_not_reach_its_place_fails_and_restores_the_case(paths, temp_root):
    """A bake that returns a valid manifest but staged no file (or lost it) must not report success beside the old manifest."""
    before = plant_case(paths, "C13")
    m13 = _real_manifest("C13")

    def bake(p):
        (p.root / "C13" / "a.json").write_bytes(b'{"new":1}')
        return m13  # nothing staged

    with pytest.raises(RuntimeError, match="C13.*manifest"):
        pl._guard_manifest("C13", paths, bake)
    assert tree(paths.root / "C13") == before
    assert not (paths.manifests / "C13.json").exists()
    assert snapshots(temp_root) == []


# ---- E0-z G7: put a kept snapshot back (`run.py restore-snapshot`) ---------------------------------------------------------------------

import os  # noqa: E402
import sys  # noqa: E402

from pipeline import registry  # noqa: E402

OLD = {"a.json": b'{"old":1}', "sub/b.json": b'{"old":2}', "c.bin": bytes(range(256))}
LONG_AGO = 1_700_000_000  # the mtime of a file the earlier bake wrote


def kept_snapshot(temp_root, case="C13", name=None, files=OLD):
    """A snapshot a killed bake left: a folder ``<temp root>/bake-snapshots/<case>-<pid>-<8 hex>`` holding the case's earlier files."""
    snap = temp_root / "bake-snapshots" / (name or f"{case}-4242-abcdef12")
    for rel, data in files.items():
        f = snap / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(data)
        os.utime(f, (LONG_AGO, LONG_AGO))
    return snap


def half_rewritten(paths, case="C13", newer=True):
    """The case folder a process killed outright leaves: one artifact rewritten, one added, one not reached."""
    plant_case(paths, case, {"a.json": b'{"new":1}', "sub/b.json": b'{"old":2}', "c.bin": bytes(range(256)), "added.json": b"{}"})
    for f in (paths.root / case).rglob("*"):
        if f.is_file():
            stamp = LONG_AGO + (1000 if newer and f.name in ("a.json", "added.json") else 0)
            os.utime(f, (stamp, stamp))


def test_a_kept_snapshot_puts_the_case_back_byte_for_byte_and_is_removed_after_the_check(paths, temp_root):
    snap = kept_snapshot(temp_root)
    half_rewritten(paths)
    outside = paths.root / "C14"
    other = plant_case(paths, "C14", {"y.json": b"{}"})
    done = pl.restore_snapshot(snap, paths, force=True)
    assert tree(paths.root / "C13") == {k: hashlib.sha256(v).hexdigest() for k, v in OLD.items()}
    assert not (paths.root / "C13" / "added.json").exists()
    assert tree(outside) == other, "another case is not touched"
    assert not snap.exists() and not (paths.root / ".restore").exists()
    assert done["case"] == "C13" and done["files"] == 3 and done["bytes"] == sum(len(v) for v in OLD.values())


def test_the_restore_prints_what_it_restored(paths, temp_root, capsys):
    snap = kept_snapshot(temp_root)
    half_rewritten(paths)
    pl.restore_snapshot(snap, paths, force=True)
    out = capsys.readouterr().out
    assert "C13" in out and "3 files" in out and str(paths.root / "C13") in out and "removed" in out


def test_a_case_folder_with_a_file_newer_than_the_snapshot_is_refused_unless_forced(paths, temp_root):
    """A bake may be running: a file of the target written after every file of the snapshot says so. The test sets the mtimes by hand."""
    snap = kept_snapshot(temp_root)
    half_rewritten(paths, newer=True)
    before = tree(paths.root / "C13")
    with pytest.raises(RuntimeError, match="newer than the snapshot.*--force"):
        pl.restore_snapshot(snap, paths)
    assert tree(paths.root / "C13") == before and snap.is_dir(), "nothing is touched and the snapshot stays"
    pl.restore_snapshot(snap, paths, force=True)
    assert tree(paths.root / "C13") == {k: hashlib.sha256(v).hexdigest() for k, v in OLD.items()}


def test_a_case_folder_with_no_file_newer_than_the_snapshot_is_restored_without_force(paths, temp_root):
    snap = kept_snapshot(temp_root)
    half_rewritten(paths, newer=False)
    pl.restore_snapshot(snap, paths)
    assert tree(paths.root / "C13") == {k: hashlib.sha256(v).hexdigest() for k, v in OLD.items()} and not snap.exists()


def test_a_missing_case_folder_is_restored_from_the_snapshot(paths, temp_root):
    snap = kept_snapshot(temp_root)
    paths.root.mkdir(parents=True)
    pl.restore_snapshot(snap, paths)
    assert tree(paths.root / "C13") == {k: hashlib.sha256(v).hexdigest() for k, v in OLD.items()}


@pytest.mark.parametrize("name", ["C13", "C13-4242", "C13-x-abcdef12", "C13-4242-ABCDEF12", "C13-4242-abcdef1", "-4242-abcdef12", "C13-4242-abcdef12-x"])
def test_a_snapshot_name_that_does_not_parse_is_refused_and_nothing_is_touched(paths, temp_root, name):
    snap = kept_snapshot(temp_root, name=name)
    before = plant_case(paths, "C13")
    with pytest.raises(RuntimeError, match="name"):
        pl.restore_snapshot(snap, paths, force=True)
    assert tree(paths.root / "C13") == before and snap.is_dir()


@pytest.mark.parametrize("case", ["C99", "CX", "C13a", "regulatory", "manifests"])
def test_a_case_id_the_registry_does_not_know_is_refused(paths, temp_root, case):
    snap = kept_snapshot(temp_root, case=case)
    with pytest.raises(RuntimeError, match="registry"):
        pl.restore_snapshot(snap, paths, force=True)
    assert snap.is_dir() and not (paths.root / case).exists()


def test_a_planned_case_is_not_a_case_that_was_baked(paths, temp_root):
    planned = [p.id for p in registry.planned_cases()]
    if not planned:
        pytest.skip("every case of the plan is built")
    snap = kept_snapshot(temp_root, case=planned[0])
    with pytest.raises(RuntimeError, match="registry"):
        pl.restore_snapshot(snap, paths, force=True)


def test_a_path_that_is_not_inside_bake_snapshots_is_refused(paths, temp_root, tmp_path):
    elsewhere = tmp_path / "elsewhere" / "C13-4242-abcdef12"
    elsewhere.mkdir(parents=True)
    (elsewhere / "a.json").write_bytes(b"{}")
    before = plant_case(paths, "C13")
    with pytest.raises(RuntimeError, match="bake-snapshots"):
        pl.restore_snapshot(elsewhere, paths, force=True)
    nested = temp_root / "bake-snapshots" / "deeper" / "C13-4242-abcdef12"
    nested.mkdir(parents=True)
    with pytest.raises(RuntimeError, match="bake-snapshots"):
        pl.restore_snapshot(nested, paths, force=True)
    traversal = temp_root / "bake-snapshots" / ".." / "bake-snapshots" / ".." / "C13-4242-abcdef12"
    with pytest.raises(RuntimeError, match="bake-snapshots|exist"):
        pl.restore_snapshot(traversal, paths, force=True)
    assert tree(paths.root / "C13") == before and elsewhere.is_dir()


def test_a_snapshot_folder_that_does_not_exist_is_refused_with_the_reason(paths, temp_root):
    before = plant_case(paths, "C13")
    with pytest.raises(RuntimeError, match="does not exist"):
        pl.restore_snapshot(temp_root / "bake-snapshots" / "C13-4242-abcdef12", paths, force=True)
    assert tree(paths.root / "C13") == before
    file_not_folder = temp_root / "bake-snapshots" / "C13-1-abcdef12"
    file_not_folder.parent.mkdir(parents=True, exist_ok=True)
    file_not_folder.write_bytes(b"x")
    with pytest.raises(RuntimeError, match="not a folder"):
        pl.restore_snapshot(file_not_folder, paths, force=True)


def test_a_target_folder_that_is_not_under_the_output_root_is_refused(paths, temp_root, monkeypatch):
    class Fake:
        id = ".."

    monkeypatch.setattr(registry, "built_cases", lambda: [Fake()])
    snap = kept_snapshot(temp_root, case="..")
    paths.root.mkdir(parents=True)
    (paths.root.parent / "survivor.txt").write_bytes(b"keep")
    with pytest.raises(RuntimeError, match="output root"):
        pl.restore_snapshot(snap, paths, force=True)
    assert (paths.root.parent / "survivor.txt").read_bytes() == b"keep" and snap.is_dir()


def test_a_case_folder_that_is_a_link_to_another_place_is_refused(paths, temp_root, tmp_path):
    snap = kept_snapshot(temp_root)
    away = tmp_path / "away"
    away.mkdir()
    (away / "precious.json").write_bytes(b"{}")
    paths.root.mkdir(parents=True)
    try:
        os.symlink(away, paths.root / "C13", target_is_directory=True)
    except (OSError, NotImplementedError):
        import subprocess

        made = sys.platform == "win32" and subprocess.run(["cmd", "/c", "mklink", "/J", str(paths.root / "C13"), str(away)], capture_output=True).returncode == 0
        if not made:
            pytest.skip("this account can create neither a symbolic link nor a junction")
    with pytest.raises(RuntimeError, match="output root"):
        pl.restore_snapshot(snap, paths, force=True)
    assert (away / "precious.json").read_bytes() == b"{}" and snap.is_dir()


def test_a_snapshot_is_never_removed_when_the_copy_cannot_be_verified(paths, temp_root, monkeypatch):
    """The copy is corrupted after it is made (a byte of one file differs): the check file by file finds it, the snapshot stays, and the
    folder the failed restore touched is not presented as restored."""
    snap = kept_snapshot(temp_root)
    half_rewritten(paths)
    real = pl.shutil.copytree

    def corrupting(src, dst, *a, **k):
        out = real(src, dst, *a, **k)
        if pathlib.Path(dst).parent.name == ".restore":  # the copy of the whole case, not the recursive calls for its subfolders
            (pathlib.Path(dst) / "a.json").write_bytes(b'{"old":9}')
        return out

    monkeypatch.setattr(pl.shutil, "copytree", corrupting)
    with pytest.raises(RuntimeError, match="verif.*a\\.json"):
        pl.restore_snapshot(snap, paths, force=True)
    assert snap.is_dir() and tree(snap) == {k: hashlib.sha256(v).hexdigest() for k, v in OLD.items()}


def test_a_snapshot_is_never_removed_when_a_file_is_missing_from_the_copy(paths, temp_root, monkeypatch):
    snap = kept_snapshot(temp_root)
    half_rewritten(paths)
    real = pl.shutil.copytree

    def short(src, dst, *a, **k):
        out = real(src, dst, *a, **k)
        if pathlib.Path(dst).parent.name == ".restore":
            (pathlib.Path(dst) / "c.bin").unlink()
        return out

    monkeypatch.setattr(pl.shutil, "copytree", short)
    with pytest.raises(RuntimeError, match="verif.*c\\.bin"):
        pl.restore_snapshot(snap, paths, force=True)
    assert snap.is_dir() and "c.bin" in tree(snap)


def test_a_failed_restore_inside_the_bake_names_the_command_that_puts_the_snapshot_back(paths, temp_root, monkeypatch):
    before = plant_case(paths, "C13")

    def refuse(folder, snapshot):
        raise PermissionError("planted")

    real = pl._restore_folder
    monkeypatch.setattr(pl, "_restore_folder", refuse)
    with pytest.raises(RuntimeError, match="restore-snapshot") as raised:
        pl._guard_manifest("C13", paths, failing_bake(case="C13"))
    kept = [p for p in (temp_root / "bake-snapshots").iterdir()]
    assert len(kept) == 1 and str(kept[0]) in str(raised.value) and str(paths.root) in str(raised.value)
    monkeypatch.setattr(pl, "_restore_folder", real)
    pl.restore_snapshot(kept[0], paths, force=True)
    assert tree(paths.root / "C13") == before and not kept[0].exists()


def test_the_bake_logs_the_snapshot_and_the_restore_command_when_it_starts(paths, temp_root, capsys):
    plant_case(paths, "C13")
    with pytest.raises(Boom):
        pl._guard_manifest("C13", paths, failing_bake(case="C13"))
    err = capsys.readouterr().err
    assert "bake-snapshots" in err and "restore-snapshot" in err and "C13-" in err


def test_the_command_line_restores_a_snapshot(paths, temp_root, monkeypatch, capsys):
    snap = kept_snapshot(temp_root)
    half_rewritten(paths, newer=False)
    monkeypatch.setattr(sys, "argv", ["run.py", "restore-snapshot", str(snap), "--output", str(paths.root)])
    pl.main()
    assert tree(paths.root / "C13") == {k: hashlib.sha256(v).hexdigest() for k, v in OLD.items()} and not snap.exists()
    assert "restored C13" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["run.py", "restore-snapshot"])
    with pytest.raises(SystemExit):
        pl.main()
