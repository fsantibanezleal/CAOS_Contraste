"""Offline pipeline orchestrator and CLI.

The canonical bake is an explicit release operation. Tests and smoke runs pass ``--output`` so they cannot mutate
committed scientific evidence. Raw data is read from the device data root (``CONTRASTE_DATA`` or ``--data-root``),
never from the repository.

    python data-pipeline/run.py                  # export the contracts, bake every case, write the index
    python data-pipeline/run.py C01 --seed 7     # one case
    python data-pipeline/run.py --output <dir>   # a sandbox bake
    python data-pipeline/run.py all --manifests-only   # restate depends_on in the committed manifests (no fit, no document rewritten)
    python data-pipeline/run.py index            # rebuild the 22-case index from the registry (no bake)
    python data-pipeline/run.py readiness        # recompute data/derived/readiness.json (no bake)
    python data-pipeline/run.py restore-snapshot <snapshot folder> [--output <dir>] [--force]
                                                 # put a case's folder back from a snapshot a killed bake left under <CAOS_TEMP_ROOT>/bake-snapshots
"""
from __future__ import annotations

import argparse
import hashlib
import os
import re
import shutil
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from . import registry
from .core import readiness as readiness_mod
from .core.manifest import add_depends_on, build_index
from .core.schemas import validate_document
from .io.contract import FAMILIES, export_contracts
from .io.fetch import data_root as resolve_data_root
from .io.formats import read_json, write_json
from .stages import export as unit_export

# data-pipeline/pipeline/pipeline.py -> parents[2] = repo root
REPO_ROOT = Path(__file__).resolve().parents[2]
DERIVED = REPO_ROOT / "data" / "derived"
MANIFESTS = DERIVED / "manifests"
MODELS = REPO_ROOT / "models"

STAGES = ("ingest", "preprocess", "split", "feature_extraction", "train", "infer", "evaluate", "export", "validate")


@dataclass(frozen=True)
class PipelinePaths:
    root: Path
    manifests: Path
    models: Path

    @classmethod
    def from_output(cls, output: str | Path | None = None) -> PipelinePaths:
        if output is None:
            return cls(root=DERIVED, manifests=MANIFESTS, models=MODELS)
        root = Path(output).resolve()
        return cls(root=root, manifests=root / "manifests", models=root / "models")


def export_contract_files(paths: PipelinePaths) -> list[str]:
    """Contract 1 as JSON, for the web's bring-your-own-data and the TypeScript mirror."""
    return export_contracts(paths.root / "contract")


TEMP_ROOT_ENV = "CAOS_TEMP_ROOT"


def _snapshot_root() -> Path:
    """The folder that holds the snapshots of a case bake: ``<CAOS_TEMP_ROOT>/bake-snapshots``. The temp root is the device's, set by the
    caller; none is guessed (no system temp, no folder of the repository), because a snapshot that lands beside the data it protects is
    the folder a failed bake would damage with it."""
    value = os.environ.get(TEMP_ROOT_ENV, "").strip()
    if not value:
        raise RuntimeError(f"a case bake snapshots its folder under the temp root, and {TEMP_ROOT_ENV} is not set: export it (an absolute "
                           "folder outside the repository) before baking; no snapshot location is guessed")
    root = Path(value).resolve()
    if root == REPO_ROOT or REPO_ROOT in root.parents:
        raise RuntimeError(f"{TEMP_ROOT_ENV} is {root}, inside the repository {REPO_ROOT}: the snapshot of a case bake never lives in the repository")
    return root / "bake-snapshots"


def _restore_folder(folder: Path, snapshot: Path | None) -> None:
    """Put ``folder`` back as ``snapshot`` holds it (byte for byte), or remove it when there was none: what the failed bake wrote or added goes."""
    shutil.rmtree(folder, ignore_errors=False)
    if snapshot is not None:
        shutil.copytree(snapshot, folder)


SNAPSHOT_DIR = "bake-snapshots"
_SNAPSHOT_NAME = re.compile(r"^(?P<case>.+)-(?P<pid>\d+)-(?P<token>[0-9a-f]{8})$")  # <case>-<pid>-<8 hex>, as _guard_case_folder names it


def restore_command(snapshot: Path, paths: PipelinePaths) -> str:
    """The command that puts ``snapshot`` back, as the bake's error and log lines state it."""
    output = "" if paths.root == DERIVED else f' --output "{paths.root}"'
    return f'python data-pipeline/run.py restore-snapshot "{snapshot}"{output}'


def _files_of(folder: Path) -> dict[str, tuple[int, str]]:
    """Every file under ``folder`` (relative posix path) with its size and the hash of its bytes; folders are listed with a size of -1."""
    out: dict[str, tuple[int, str]] = {}
    for p in sorted(folder.rglob("*")):
        rel = p.relative_to(folder).as_posix()
        out[rel] = (-1, "") if p.is_dir() else (p.stat().st_size, hashlib.sha256(p.read_bytes()).hexdigest())
    return out


def _verify_copy(copy: Path, snapshot: Path) -> list[str]:
    """What differs between a copy and its snapshot, file by file: a file or folder missing, extra, of another size or of other bytes."""
    want, got = _files_of(snapshot), _files_of(copy)
    why = [f"{rel} is missing from the copy" for rel in sorted(set(want) - set(got))]
    why += [f"{rel} is not in the snapshot" for rel in sorted(set(got) - set(want))]
    why += [f"{rel} differs from the snapshot" for rel in sorted(set(want) & set(got)) if want[rel] != got[rel]]
    return why


def restore_snapshot(snapshot: str | Path, paths: PipelinePaths, *, force: bool = False) -> dict[str, Any]:
    """Put a case's folder back from a snapshot a bake kept (a process killed outright, or a restore that failed).

    The snapshot must be a folder directly inside ``<CAOS_TEMP_ROOT>/bake-snapshots`` named ``<case>-<pid>-<8 hex>`` with a built case of the
    registry; the target is ``<output root>/<case>`` and must be that folder itself, not a link to another place. The folder is refused while
    it holds a file written after every file of the snapshot (a bake may be running) unless ``force``. The copy is made beside the target,
    verified file by file against the snapshot, swapped into place and verified again; the snapshot is removed only then. Any refusal or
    failed check leaves the snapshot where it was."""
    base = _snapshot_root().resolve()
    snap = Path(snapshot).resolve()
    if snap.parent != base:
        raise RuntimeError(f"{snapshot} is not inside {base} (a snapshot is a folder directly inside {SNAPSHOT_DIR}): nothing is restored")
    if not snap.exists():
        raise RuntimeError(f"the snapshot {snap} does not exist: nothing is restored")
    if not snap.is_dir():
        raise RuntimeError(f"{snap} is not a folder: nothing is restored")
    m = _SNAPSHOT_NAME.match(snap.name)
    if not m:
        raise RuntimeError(f"the snapshot name {snap.name!r} does not parse as <case>-<process id>-<8 hex digits>: nothing is restored")
    case_id = m["case"]
    known = sorted(c.id for c in registry.built_cases())
    if case_id not in known:
        raise RuntimeError(f"the case {case_id!r} of the snapshot name {snap.name!r} is not a built case of the registry ({', '.join(known)}): nothing is restored")
    root = paths.root.resolve()
    target = paths.root / case_id
    if not root.is_dir():
        raise RuntimeError(f"the output root {root} does not exist: nothing is restored")
    if target.is_symlink() or target.resolve().parent != root:
        raise RuntimeError(f"the folder {target} is not a folder directly under the output root {root} (a link, or a case id that leaves it): nothing is restored")
    held = [p for p in snap.rglob("*") if p.is_file()]
    reference = max((p.stat().st_mtime for p in held), default=snap.stat().st_mtime)
    newer = sorted(p.relative_to(target).as_posix() for p in target.rglob("*") if p.is_file() and p.stat().st_mtime > reference) if target.is_dir() else []
    if newer and not force:
        raise RuntimeError(f"the folder {target} holds {len(newer)} file(s) newer than the snapshot ({', '.join(newer[:3])}): a bake may be running; "
                           "stop it, or pass --force when the process that wrote them is dead (a bake killed outright leaves such files)")
    stage = root / ".restore" / case_id
    shutil.rmtree(stage, ignore_errors=True)
    stage.parent.mkdir(parents=True, exist_ok=True)

    def drop_stage() -> None:
        shutil.rmtree(stage, ignore_errors=True)
        try:
            stage.parent.rmdir()
        except OSError:
            pass

    try:
        shutil.copytree(snap, stage)
        why = _verify_copy(stage, snap)
        if why:
            raise RuntimeError(f"the copy of {snap} could not be verified ({'; '.join(why[:5])}): the snapshot is kept, {target} is not touched")
        if target.exists():
            shutil.rmtree(target)
        os.replace(stage, target)
    except RuntimeError:
        drop_stage()
        raise
    except OSError as exc:
        drop_stage()
        raise RuntimeError(f"restoring {target} from {snap} failed ({exc}): the snapshot is kept; run the command again") from exc
    why = _verify_copy(target, snap)
    if why:
        raise RuntimeError(f"the restored folder {target} could not be verified against {snap} ({'; '.join(why[:5])}): the snapshot is kept")
    drop_stage()
    shutil.rmtree(snap)
    try:
        base.rmdir()  # only an empty folder: another snapshot keeps it
    except OSError:
        pass
    files = [r for r, (size, _) in _files_of(target).items() if size >= 0]
    total = sum(size for size, _ in _files_of(target).values() if size >= 0)
    print(f"restored {case_id}: {len(files)} files, {total:,} bytes from {snap} into {target}; the snapshot is removed")
    return {"case": case_id, "target": str(target), "files": len(files), "bytes": total, "snapshot": str(snap)}


def _guard_case_folder(case_id: str, paths: PipelinePaths, run):
    """Run ``run`` and, when it raises for ANY reason (a gate refusal, a schema violation, an exception of the case, an interrupt), put the
    case's folder ``<root>/<case_id>`` back as it was before: a bake that fails at the k-th artifact leaves no artifact 1 to k-1 rewritten
    beside the old manifest. A bake that succeeds drops the snapshot; the snapshot is removed in every outcome, except when the
    restore itself fails (then it is kept and named in the error, the only copy of the folder). Other cases, the manifests and the raw
    data are never read or written here."""
    folder = paths.root / case_id
    base = _snapshot_root()
    base.mkdir(parents=True, exist_ok=True)
    snapshot = base / f"{case_id}-{os.getpid()}-{uuid.uuid4().hex[:8]}"
    held = folder.is_dir()
    keep = False
    try:
        if held:
            shutil.copytree(folder, snapshot)
            print(f"[bake-guard] {case_id}: the folder is snapshotted at {snapshot}; if this process is killed outright, put it back with: "
                  f"{restore_command(snapshot, paths)}", file=sys.stderr, flush=True)
        try:
            return run()
        except BaseException:
            if held or folder.exists():
                try:
                    _restore_folder(folder, snapshot if held else None)
                except OSError as exc:
                    keep = True
                    raise RuntimeError(f"the bake of {case_id} failed and its folder {folder} could not be restored ({exc}); "
                                       f"the snapshot is kept at {snapshot}; put it back with: {restore_command(snapshot, paths)}") from exc
            raise
    finally:
        if not keep:
            shutil.rmtree(snapshot, ignore_errors=True)
            try:
                base.rmdir()  # only an empty folder: a snapshot of another process keeps it
            except OSError:
                pass


def _guard_manifest(case_id: str, paths: PipelinePaths, bake) -> dict[str, Any]:
    """Run ``bake`` with the manifest directory staged beside the real one, validate the manifest against its schema
    and only then move it into place: a manifest that fails its schema is never written where the site reads it.
    The case's folder is snapshotted first and restored when anything in this function raises (``_guard_case_folder``)."""
    def run() -> dict[str, Any]:
        unit_export.clear_case(case_id)  # the verdicts the manifest states are this bake's, never an earlier bake's of the process
        staging = paths.root / ".staging" / case_id
        shutil.rmtree(staging, ignore_errors=True)
        try:
            manifest = bake(PipelinePaths(root=paths.root, manifests=staging, models=paths.models))
            validate_document(f"data/derived/manifests/{case_id}.json", manifest)
            paths.manifests.mkdir(parents=True, exist_ok=True)
            for f in staging.glob("*.json"):
                shutil.move(str(f), str(paths.manifests / f.name))
            if not (paths.manifests / f"{case_id}.json").is_file():
                # the bake returned a manifest and none reached its place (it staged no file, or the staged file was lost): the
                # documents would sit beside the manifest of the bake before, so the bake fails and the guard restores the case
                raise RuntimeError(f"the bake of {case_id} wrote no manifest to {paths.manifests / (case_id + '.json')}: the staged manifest "
                                   f"was not found in {staging}")
            return manifest
        finally:
            # only this case's staging folder: cases baked at the same time, each in its own process, share <root>/.staging, and
            # removing the whole of it took the staged manifests of the bakes still running
            shutil.rmtree(staging, ignore_errors=True)
            try:
                (paths.root / ".staging").rmdir()  # the shared folder goes only when no case is staged in it
            except OSError:
                pass

    return _guard_case_folder(case_id, paths, run)


def precompute(case_id: str, seed: int = 42, *, output_root: str | Path | None = None,
               data_root: str | Path | None = None) -> dict[str, Any]:
    paths = PipelinePaths.from_output(output_root)
    case = registry.get_built_case(case_id)  # a planned case has nothing to bake: it is declared absent
    root = resolve_data_root(data_root)
    return _guard_manifest(case_id, paths, lambda p: case.bake(seed=seed, paths=p, data_root=root))


def contract_files() -> list[str]:
    """The contract-1 declarations the site serves beside the cases (what export_contract_files writes)."""
    return [*(f"contract/{fam.name}.json" for fam in FAMILIES.values()), "contract/index.json"]


#: the documents beside the cases that a page reads (the regulation page reads the regulatory parity bake, U9-P2)
SERVED_DOCUMENTS = ("regulatory/calculators.json",)


def served_files() -> list[str]:
    """Every file beside the cases that the index declares, so the site build copies it: the contract-1 declarations
    and the served documents."""
    from .benchmark import served_files as benchmark_files
    from .governance import served_files as governance_files

    # the committed governance documents (the governance bake writes them), listed wherever the index is computed: a
    # redirected DERIVED (the test sandbox) never holds them, so the list reads the repository's own derived root
    return [*contract_files(), *SERVED_DOCUMENTS, *governance_files(REPO_ROOT / "data" / "derived"), *benchmark_files()]


def index_document() -> dict[str, Any]:
    """The index of all 22 cases (built and planned), valid against ``common/case-index`` or it raises."""
    doc = build_index(registry.index_entries(), registry.default_case(), served_files())
    validate_document("data/derived/manifests/index.json", doc)
    return doc


def write_index(paths: PipelinePaths) -> int:
    return write_json(paths.manifests / "index.json", index_document())


def write_readiness(paths: PipelinePaths, *, repo_root: Path = REPO_ROOT) -> int:
    """Recompute ``<root>/readiness.json`` from the catalog and the committed documents, validated before writing."""
    doc = readiness_mod.compute(repo_root=repo_root, derived_root=paths.root)
    validate_document("data/derived/readiness.json", doc)
    return readiness_mod.write(paths.root, doc)


def write_manifests_only(paths: PipelinePaths, case_ids: list[str] | None = None) -> list[str]:
    """Rewrite the committed manifests from their committed documents and the producers' declared ``depends_on``, with no fit and no document rewritten.

    Each manifest is read, its artifact entries are checked against the documents on disk (the file exists and has the declared size, so the manifest
    still describes them), ``depends_on`` is stated from the case's producer (``CASE.depends_on()``, derived from its source), and the result is validated
    against the manifest schema before it replaces the file. Every other field is carried over untouched. Returns the case ids rewritten.
    """
    built = [c.id for c in registry.built_cases()]
    unknown = [c for c in (case_ids or []) if c not in built]
    if unknown:
        raise ValueError(f"--manifests-only: {', '.join(unknown)} is not a built case (built: {', '.join(built)})")
    done = []
    for case in registry.built_cases():
        if case_ids and case.id not in case_ids:
            continue
        rel = paths.manifests / f"{case.id}.json"
        manifest = read_json(rel)
        for art in manifest["artifacts"]:
            doc = paths.root / art["path"]
            if not doc.is_file() or doc.stat().st_size != art["bytes"]:
                raise FileNotFoundError(f"{rel}: the artifact {art['path']} is absent or its size differs from the {art['bytes']} bytes the manifest states")
        rebuilt = add_depends_on(manifest, case.depends_on())
        validate_document(f"data/derived/manifests/{case.id}.json", rebuilt)
        write_json(rel, rebuilt)
        done.append(case.id)
    return done


def run_all(seed: int = 42, *, output_root: str | Path | None = None,
            data_root: str | Path | None = None) -> list[dict[str, Any]]:
    paths = PipelinePaths.from_output(output_root)
    export_contract_files(paths)
    for case in registry.built_cases():
        precompute(case.id, seed=seed, output_root=paths.root, data_root=data_root)
    write_index(paths)
    write_readiness(paths)
    return registry.index_entries()


def main() -> None:
    ap = argparse.ArgumentParser(prog="pipeline.pipeline")
    ap.add_argument("case", nargs="?", default="all",
                    help="a built case id, 'all' (bake every built case, then the index and the readiness), "
                         "'index' or 'readiness' (rebuild that document from the committed files, no bake), "
                         "'restore-snapshot' (put a case's folder back from a kept snapshot)")
    ap.add_argument("snapshot", nargs="?", help="with 'restore-snapshot': the snapshot folder <CAOS_TEMP_ROOT>/bake-snapshots/<case>-<pid>-<8 hex>")
    ap.add_argument("--force", action="store_true",
                    help="with 'restore-snapshot': restore although the case's folder holds a file newer than the snapshot (the bake that wrote it is dead)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--output", type=Path,
                    help="sandbox output root; omit only for an intentional canonical release bake")
    ap.add_argument("--data-root", help="the device data root (default: $CONTRASTE_DATA)")
    ap.add_argument("--manifests-only", action="store_true",
                    help="rewrite the committed manifest of the case (or of every built case) from its committed documents and the producer's "
                         "declared depends_on: no fit, no document rewritten, no index or readiness")
    args = ap.parse_args()
    paths = PipelinePaths.from_output(args.output)
    if (args.case == "restore-snapshot") != (args.snapshot is not None) or (args.force and args.case != "restore-snapshot"):
        ap.error("restore-snapshot takes the snapshot folder (and --force); nothing else takes either")
    if args.case == "restore-snapshot":
        try:
            restore_snapshot(args.snapshot, paths, force=args.force)
        except RuntimeError as exc:
            raise SystemExit(f"restore-snapshot refused: {exc}") from None
    elif args.manifests_only:
        done = write_manifests_only(paths, None if args.case == "all" else [args.case])
        print(f"manifests rewritten without a bake ({len(done)}): {', '.join(done)} -> {paths.manifests}")
    elif args.case == "index":
        print(f"index ({write_index(paths):,} bytes) -> {paths.manifests / 'index.json'}")
    elif args.case == "readiness":
        print(f"readiness ({write_readiness(paths):,} bytes) -> {paths.root / 'readiness.json'}")
    elif args.case == "all":
        entries = run_all(args.seed, output_root=args.output, data_root=args.data_root)
        print(f"contracts -> {paths.root / 'contract'}")
        built = {c.id for c in registry.built_cases()}
        print(f"precomputed {len(built)} built cases, {len(entries) - len(built)} planned declared -> {paths.root}")
        for e in entries:
            print(f"  {e['case_id']:6s} [{e['category']['en']}] {'built' if e['case_id'] in built else 'planned'}")
        print(f"index -> {paths.manifests / 'index.json'}; readiness -> {paths.root / 'readiness.json'}")
    else:
        m = precompute(args.case, args.seed, output_root=args.output, data_root=args.data_root)
        print(f"precomputed {args.case}: {len(m['artifacts'])} variants -> {paths.root / args.case}")


if __name__ == "__main__":
    main()
