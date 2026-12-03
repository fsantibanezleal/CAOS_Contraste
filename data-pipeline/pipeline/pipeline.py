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
"""
from __future__ import annotations

import argparse
import os
import shutil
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
        try:
            return run()
        except BaseException:
            if held or folder.exists():
                try:
                    _restore_folder(folder, snapshot if held else None)
                except OSError as exc:
                    keep = True
                    raise RuntimeError(f"the bake of {case_id} failed and its folder {folder} could not be restored ({exc}); "
                                       f"the snapshot is kept at {snapshot}") from exc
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
                         "'index' or 'readiness' (rebuild that document from the committed files, no bake)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--output", type=Path,
                    help="sandbox output root; omit only for an intentional canonical release bake")
    ap.add_argument("--data-root", help="the device data root (default: $CONTRASTE_DATA)")
    ap.add_argument("--manifests-only", action="store_true",
                    help="rewrite the committed manifest of the case (or of every built case) from its committed documents and the producer's "
                         "declared depends_on: no fit, no document rewritten, no index or readiness")
    args = ap.parse_args()
    paths = PipelinePaths.from_output(args.output)
    if args.manifests_only:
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
