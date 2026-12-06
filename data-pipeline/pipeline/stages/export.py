"""Stage export (contract 2): write an artifact through its builder and return the manifest entry for it.

Numbers are written with at most nine significant digits, enough for every statistic and probability the views
show and for the 1e-9 parity of additive scores (whose inputs are exported exactly, not rounded), so the committed
artifacts stay inside the trace budget. Writing is deterministic: the same inputs and seed give the same bytes.

The unit gate (CONTRACT 3, ``stages/unit_gate.py``, M15 T3) runs here, at the one choke point every case writes through. It judges
the document AS THE CASE BUILT IT, before ``compact`` (which writes NaN and infinity as null, so a gate placed after it would read a
failed computation as a stated missing value) and before the schema validation and before a byte is written. A blocking violation
raises ``UnitGateError`` naming the case, the file, the pair, the method and both ranges. The verdict of each file (pairs checked,
blocking count, advisories) is returned in the entry as ``units`` and recorded in a per-process ledger that ``build_case_manifest``
reads to state ``contract.units``; the hooks that judge in-memory arrays (C13, C20, the withheld windows of C11) record there too.
"""
from __future__ import annotations

import fnmatch
import math
from pathlib import Path
from typing import Any, Iterable, Mapping, Sequence

from ..core.gate import classify_lane
from ..core.schemas import validate_document
from ..io.formats import write_json
from . import unit_gate
from .unit_gate import UnitGateError

SIG = 9
SPEC_PATH = Path(__file__).resolve().parents[2] / "config" / "unit_pairs.json"
SECTIONS = ("files", "withheld", "bake_only")
_LEDGER: dict[tuple[str, str, str], dict[str, Any]] = {}  # (case, section, key) -> the verdict of that file or hook call


def compact(obj: Any, *, exact: frozenset[str] = frozenset()) -> Any:
    """Round floats to SIG significant digits, recursively; keys in ``exact`` are left untouched."""
    if isinstance(obj, float):
        if not math.isfinite(obj) or obj == 0.0:
            return obj if math.isfinite(obj) else None
        return float(f"{obj:.{SIG}g}")
    if isinstance(obj, dict):
        return {k: (v if k in exact else compact(v, exact=exact)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [compact(v, exact=exact) for v in obj]
    return obj


# ---- the unit gate ------------------------------------------------------------------------------------------------

class UnitGateRefusal(UnitGateError):
    """A prediction the gate refuses (non-finite, outside its observable or its domain): the document is well formed and its answer is wrong.
    A plain ``UnitGateError`` is a path that finds nothing or a value that is not a number, which is a malformed document."""


def unit_spec() -> dict[str, Any]:
    """``data-pipeline/config/unit_pairs.json``, validated and loaded once per process."""
    return unit_gate.load_spec(SPEC_PATH)


def _plain(obj: Any) -> Any:
    """The document with numpy scalars and arrays as Python numbers and lists (NaN and infinity kept as they are): the gate reads
    numbers, and a float32 or an integer array element is not one for it."""
    if isinstance(obj, dict):
        return {k: _plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_plain(v) for v in obj]
    if hasattr(obj, "tolist"):
        return _plain(obj.tolist())
    return obj


def as_written(obj: Any, exact: frozenset[str] = frozenset()) -> Any:
    """``obj`` with every finite float rounded exactly as ``compact`` will write it (``compact`` itself rounds each number; keys in ``exact``
    are left untouched), and NaN and infinity KEPT (``compact`` writes them as null, which would hide them from the gate): the view the
    gate judges, so a value one unit in the last place above a bound that ``compact`` writes as the bound is not refused."""
    if isinstance(obj, float):
        return compact(obj) if math.isfinite(obj) else obj
    if isinstance(obj, dict):
        return {k: (v if k in exact else as_written(v, exact)) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [as_written(v, exact) for v in obj]
    return obj


def _range(r: Sequence[float | None] | None) -> str:
    if r is None:
        return "n/a"
    return "[" + ", ".join("open" if x is None else f"{x:.6g}" for x in r) + "]"


def refuse(case: str, rel: str, violations: Iterable[dict[str, Any]], *, withheld: bool = False) -> None:
    """Raise ``UnitGateRefusal`` when ``violations`` holds a blocking one; the message names the case, the file, the pair, the method and
    both ranges of each (at most ten are written out). For a ``withheld`` pair the target is not published, so the message states the pair,
    the method, the class and the prediction's range only: the detail and the target's widened range are derived from the withheld series
    (inverting that range gives its minimum and maximum) and stay out of it."""
    found = unit_gate.blocking(list(violations))
    if not found:
        return
    if withheld:
        parts = [f"{v['pair']}" + (f" method {v['method']}" if v["method"] is not None else "")
                 + (f" element {v['element']}" if v["element"] is not None else "")
                 + f" [class {v['class']}; prediction range {_range(v['prediction_range'])}; the target is withheld, its range is not stated]"
                 for v in found[:10]]
    else:
        parts = [f"{v['detail']} [class {v['class']}; prediction range {_range(v['prediction_range'])}; target range {_range(v['target_range'])}]"
                 for v in found[:10]]
    more = f"; and {len(found) - 10} more" if len(found) > 10 else ""
    raise UnitGateRefusal(f"the unit gate refuses {case} {rel}, nothing is written ({len(found)} blocking): " + "; ".join(parts) + more)


def verdict_of(result: unit_gate.Result) -> dict[str, Any]:
    """The verdict a manifest records: pairs checked, the blocking count (0: a blocking violation raises before there is a verdict) and
    the advisories as class, pair, method and file, each once."""
    seen = {(v["class"], v["pair"], v["method"], v["file"]) for v in result.advisories}
    advisories = [{"class": c, "pair": p, "method": m, "file": f}
                  for c, p, m, f in sorted(seen, key=lambda t: (t[3], t[1], "" if t[2] is None else str(t[2]), t[0]))]
    return {"pairs_checked": result.pairs_checked, "blocking": len(result.violations), "advisories": advisories}


def judge_file(case: str, rel: str, doc: Any, spec: Mapping[str, Any], *, exact: frozenset[str] = frozenset()) -> dict[str, Any]:
    """Judge one document of ``case`` (``rel`` is relative to ``data/derived/<case>/``) against the pairs whose ``file`` glob matches
    it; raise on a blocking violation, return the verdict. The document is judged as ``compact`` will write it (``as_written``; ``exact`` keys are not rounded). A file no pair matches, and a case without an entry, check nothing."""
    entry = spec.get(case)
    if not (isinstance(entry, dict) and any(fnmatch.fnmatchcase(rel, p["file"]) for p in entry.get("pairs", []))):
        return verdict_of(unit_gate.Result())
    result = unit_gate.check_document(case, rel, as_written(_plain(doc), exact), spec)
    refuse(case, rel, result.violations)
    return verdict_of(result)


def judge_pairs(case: str, label: str, doc: Any, pairs: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Judge an in-memory document (the arrays of a bake-only hook) against pairs a hook builds, with the same function; ``label``
    stands for the file in the message. Raise on a blocking violation, return the verdict."""
    spec = {case: {"pairs": [{**p, "file": "*"} for p in pairs]}}
    result = unit_gate.check_document(case, label, as_written(_plain(doc)), spec)
    refuse(case, label, result.violations)
    return verdict_of(result)


def judge_withheld(case: str, rel: str, doc: Any) -> dict[str, Any]:
    """Judge the ``withheld`` pairs of ``case`` whose glob matches ``rel`` against ``doc``, which holds in memory the series the
    artifact does not publish. Raise on a blocking violation, return the verdict (never a value of the series), and record it."""
    withheld = (unit_spec().get(case) or {}).get("withheld")
    if not withheld:
        raise UnitGateError(f"{case} declares no withheld pair in unit_pairs.json, so its in-memory series has nothing to be judged by")
    result = unit_gate.check_document(case, rel, as_written(_plain(doc)), {case: {"pairs": withheld}})
    refuse(case, rel, result.violations, withheld=True)
    if not result.pairs_checked:
        raise UnitGateError(f"{case} {rel}: no withheld pair of unit_pairs.json matches this file, so its in-memory series is not judged")
    verdict = verdict_of(result)
    record_units(case, "withheld", rel, verdict)
    return verdict


def record_units(case: str, section: str, key: str, verdict: Mapping[str, Any]) -> None:
    """Keep a verdict for the manifest of ``case``; the same key again replaces the earlier verdict (a re-bake in one process)."""
    if section not in SECTIONS:
        raise ValueError(f"unit verdict section {section!r} is none of {list(SECTIONS)}")
    _LEDGER[(case, section, key)] = dict(verdict)


def clear_case(case: str) -> None:
    """Forget every verdict of ``case`` (its files, withheld windows and bake-only hooks): its bake starts from an empty ledger, so a second
    bake of the case in one process (``run.py all`` bakes every case in one) states the block of one bake, never the sum of two."""
    for key in [k for k in _LEDGER if k[0] == case]:
        del _LEDGER[key]


def merge_verdicts(verdicts: Iterable[Mapping[str, Any]]) -> dict[str, Any]:
    """Pairs checked added up, the blocking counts added up, the advisories each once."""
    items = list(verdicts)
    seen = {(a["file"], a["pair"], "" if a["method"] is None else str(a["method"]), a["class"]): a for v in items for a in v["advisories"]}
    return {"pairs_checked": sum(v["pairs_checked"] for v in items), "blocking": sum(v["blocking"] for v in items),
            "advisories": [dict(seen[k]) for k in sorted(seen)]}


def units_block(case: str, paths: Sequence[str]) -> dict[str, Any] | None:
    """The ``contract.units`` block of the manifest of ``case`` listing the artifacts ``paths``: the verdict of the files of this process
    that went through ``write_artifact`` (``files_written``: all of them; ``files_checked``: those with at least one pair judged, so a
    case judged through its hooks states 0 beside the files it wrote), and the ``withheld`` and ``bake_only`` verdicts the hooks
    recorded. None when nothing went through the gate (the block is optional in the manifest schema: a manifest baked before the gate
    has none)."""
    files = [_LEDGER[(case, "files", p)] for p in paths if (case, "files", p) in _LEDGER]
    extra = {s: merge_verdicts(v for (c, sec, _), v in sorted(_LEDGER.items()) if c == case and sec == s) for s in SECTIONS[1:]
             if any(c == case and sec == s for (c, sec, _) in _LEDGER)}
    if not files and not extra:
        return None
    return {"files_checked": sum(1 for f in files if f["pairs_checked"]), "files_written": len(files), **merge_verdicts(files), **extra}


def write_artifact(root: Path, rel: str, artifact: dict[str, Any], *, exact: frozenset[str] = frozenset(),
                   engines: set[str], run_ms: float) -> dict[str, Any]:
    """Write one artifact; return ``{path, bytes, lane, gate, units}`` for the manifest.

    The unit gate judges ``artifact`` first (``rel`` is ``<case>/<file>``): a blocking violation raises ``UnitGateError`` and nothing is
    written; ``units`` is the verdict of this file. The artifact's own ``lane`` block states the verdict and its reasons; the manifest
    entry carries the measured gate with the final byte size. The verdict is measured on the bytes actually written (it is recomputed
    until writing the verdict no longer changes it)."""
    case, _, inner = rel.partition("/")
    try:
        units = judge_file(case, inner, artifact, unit_spec(), exact=exact)
    except UnitGateRefusal:
        raise
    except UnitGateError as unreadable:
        found = unit_gate.blocking(unreadable.violations)
        if found:
            # wrong for the pairs it could read and malformed for another: the error names both, nothing is written
            try:
                refuse(case, inner, found)
            except UnitGateRefusal as refusal:
                raise UnitGateRefusal(f"{refusal}; and the document is malformed for a pair the gate cannot read: "
                                      + "; ".join(unreadable.errors)) from None
        # a document the gate cannot read (a pair's path finds nothing, a value is not a number) is malformed: the schema names the defect first
        validate_document(f"data/derived/{rel}", compact(artifact, exact=exact))
        raise
    doc = compact(artifact, exact=exact)
    path = Path(root) / rel
    validate_document(f"data/derived/{rel}", doc)  # an invalid document is never written
    n = write_json(path, doc)
    for _ in range(3):
        gate = classify_lane(pure_python=False, wheels=engines, run_ms=run_ms, trace_bytes=n)
        block = {"lane": gate["lane"], "reasons": gate["reasons"], **{k: v for k, v in doc.get("lane", {}).items()
                                                                       if k not in ("lane", "reasons")}}
        if doc.get("lane") == block:
            break
        doc["lane"] = block
        validate_document(f"data/derived/{rel}", doc)
        n = write_json(path, doc)
    gate = classify_lane(pure_python=False, wheels=engines, run_ms=run_ms, trace_bytes=n)
    record_units(case, "files", rel, units)
    return {"path": rel, "bytes": n, "lane": gate["lane"], "gate": gate, "units": units}
