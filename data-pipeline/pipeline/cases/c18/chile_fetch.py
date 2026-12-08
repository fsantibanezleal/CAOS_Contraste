"""The raw inputs of the Chilean satellites of C18: the BDE series (through ``pipeline.io.bcch``) and the CMF monthly bank files (through
``pipeline.io.cmf``), written to the device data root with a provenance record each.

    python -m pipeline.cases.c18.chile_fetch --data-root <root> [--bde] [--cmf]     run from data-pipeline/

``--bde`` needs the account of the Banco Central de Chile in the process environment (``BCCH_USER``, ``BCCH_PASSWORD``, read by
``pipeline.io.bcch.credentials_from_env`` and nowhere else: never a file, a log or a record); ``--cmf`` needs no account. The bake reads only the
files this module wrote and verifies each against its record, so a bake without the network gives the same bytes (``load_provenance``).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from ...io import bcch, cmf
from . import chile_params as CP

PROVENANCE = "provenance.json"


def bde_file(code: str) -> str:
    return bcch.file_name(code, CP.BDE_FIRST, CP.BDE_LAST)


def fetch_bde(data_root: str | Path, user: str, password: str, today: str | None = None, transport: bcch.Transport | None = None,
              sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.monotonic) -> list[dict[str, Any]]:
    """One ``GetSeries`` per series of ``CP.BDE_SERIES`` for ``CP.BDE_FIRST`` to ``CP.BDE_LAST``, written as the server sent them into
    ``<root>/raw/bcch-chile-satellites/``, paced to at most 5 per second; the record holds the URL without user and password, the size, the hash and
    the date. A refused answer stops the fetch and names the series; the credentials are never in a message."""
    send = transport or bcch._http
    folder = Path(data_root) / "raw" / CP.BDE_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    when = today or dt.date.today().isoformat()
    last: float | None = None
    rows: list[dict[str, Any]] = []
    for role, (code, _freq, _unit, _title) in CP.BDE_SERIES.items():
        if last is not None:
            wait = bcch.MIN_INTERVAL - (clock() - last)
            if wait > 0:
                sleep(wait)
        last = clock()
        params = {"timeseries": code, "firstdate": CP.BDE_FIRST, "lastdate": CP.BDE_LAST}
        try:
            body = bcch.guarded(send, "GetSeries", user, password, **params)
        except bcch.BcchError as exc:
            raise bcch.BcchError(f"{role} ({code}): {exc}", exc.codigo) from None
        name = bde_file(code)
        (folder / name).write_bytes(body)
        rows.append({"name": name, "url": bcch.request_url("GetSeries", **params), "bytes": len(body), "sha256": bcch.sha256_of(folder / name), "retrieved": when})
    (folder / PROVENANCE).write_text(json.dumps(rows, indent=1), encoding="utf-8", newline="\n")
    return rows


def load_bde_provenance(data_root: str | Path) -> list[dict[str, Any]]:
    """The BDE record with every file's hash and size recomputed; a file that is absent or differs from its record is refused."""
    folder = Path(data_root) / "raw" / CP.BDE_FOLDER
    side = folder / PROVENANCE
    if not side.exists():
        raise FileNotFoundError(f"{side}: not fetched; run `python -m pipeline.cases.c18.chile_fetch --data-root {data_root} --bde` from data-pipeline/ "
                                f"with {bcch.ENV_USER} and {bcch.ENV_PASSWORD} set")
    rows = json.loads(side.read_text(encoding="utf-8"))
    want = {bde_file(c) for c, *_ in CP.BDE_SERIES.values()}
    have = {r["name"] for r in rows}
    if want - have:
        raise FileNotFoundError(f"{side}: the series {sorted(want - have)} are not in the record; fetch again")
    for r in rows:
        path = folder / r["name"]
        if not path.exists():
            raise FileNotFoundError(f"{path}: not in the data root; fetch it again")
        if path.stat().st_size != r["bytes"] or bcch.sha256_of(path) != r["sha256"]:
            raise ValueError(f"{path}: differs from its provenance record (sha256 {bcch.sha256_of(path)})")
    return rows


def load_provenance(data_root: str | Path) -> dict[str, list[dict[str, Any]]]:
    """``{folder: records}`` of the two raw folders, verified; the first absent or changed file stops the block (``chile.Absent``)."""
    return {CP.BDE_FOLDER: load_bde_provenance(data_root), CP.CMF_FOLDER: cmf.load_provenance(data_root)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pipeline.cases.c18.chile_fetch")
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--bde", action="store_true", help="fetch the BDE series (BCCH_USER and BCCH_PASSWORD in the environment)")
    ap.add_argument("--cmf", action="store_true", help="fetch the CMF monthly files")
    args = ap.parse_args(argv)
    if args.bde:
        user, password = bcch.credentials_from_env()
        rows = fetch_bde(args.data_root, user, password)
        for r in rows:
            print(f"{CP.BDE_FOLDER}/{r['name']}: {r['bytes']:,} bytes sha256 {r['sha256'][:12]}")
    if args.cmf:
        rows = cmf.fetch(args.data_root, CP.CMF_LAST, CP.CMF_FIRST)
        print(f"{CP.CMF_FOLDER}: {len(rows)} zips, {sum(r['bytes'] for r in rows):,} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
