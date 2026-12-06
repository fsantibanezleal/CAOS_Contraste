"""CONTRACT 3 of CAOS_MANAGE conventions/units-gate.md: a method must answer in the units of its question.

Every other gate of the product asks whether the pipeline ran. This one asks whether a prediction lies in the observable
of its target, and nothing more: a method may be badly wrong and be reported as badly wrong; it may not answer a different
question (a PD written in percent, a capital in thousands) while being scored as if it answered this one. It is never an
accuracy gate.

Standard library only (``math``, ``json``, ``fnmatch``, ``dataclasses``, ``typing``, ``re``) and nothing from the package, so
the bake (``stages/export.py``) and the shipped check (``scripts/check_units.py``, which loads this file by path) judge with
one function. ``tests/test_unit_gate.py`` asserts both.

Violation classes (a violation is a dict, see below)
    non_finite_prediction            a prediction is NaN or infinite                                      blocking
    non_finite_target                a value of the TARGET is NaN or infinite (of any kind but a          blocking
                                     ``bound``): an absent target is a ``None`` the case writes on
                                     purpose, never a NaN, which ``compact`` would write as null
    prediction_outside_observable    EVERY NONZERO prediction lies outside the target's widened range      blocking
                                     (a prediction partly inside passes; an exact 0 is the same number
                                     in every unit, so it carries no evidence about scale and is not
                                     judged; for a ``bound``, any value outside the declared domain)
    prediction_outside_domain        a pair that declares a ``domain`` (its observable is bounded by      blocking
                                     definition: a probability, a share, a coverage, a count) has ANY
                                     prediction outside it, checked element by element (M15 T2b)
    degenerate_constant_prediction   two or more predictions, all equal, over a target that varies        advisory
    method_without_prediction        a key at a ``<m>`` position of the document yields no prediction     advisory
                                     leaf through any pair of its file (a method whose values moved one
                                     level deeper, or were renamed, is reported by name instead of being
                                     skipped in silence). A key whose value is null, or a map that holds a
                                     ``reason`` text and no number, states its own absence (a rung that
                                     did not run) and is not reported (E0-y F1)
    missing_prediction               a prediction is null (a method with no value there, stated by its    advisory
                                     document); counted, never range-checked, never blocking. In memory
                                     the bake meets NaN and infinity first, as non-finite; a null in a
                                     committed artifact is therefore a deliberate missing value. A null
                                     in a target is left out of its range; a target of nulls only is an
                                     error (main session ruling, 2026-11-15)

Target kinds (``RANGE_SLACK = 1.0``: one full range on each side; a series or scalar pair may declare ``slack`` 1 <= k <= ``MAX_SLACK`` (10) with a
``slack_reason`` when k > 1, and every widening below is multiplied by k: [lo - k span, hi + k span], [t - k|t|, t + k|t|], zero_scale k times.
A binary or bound pair refuses the key. The gate stays loose and about units: ``slack`` is for a method whose miss is the case's own finding)
    series   an observed series: [lo - span, hi + span]. A span of 0 needs the pair's ``zero_scale`` (then [lo - zs, hi + zs]).
    binary   a 0/1 outcome reported as bin or cohort rates: the label domain [0, 1] widened by its span, so [-1, 2]. The
             target is optional (the default indicator is rarely published); a PD written in percent (22) still fails.
    scalar   one known truth t: [t - |t|, t + |t|]; when t is 0, [-zero_scale, zero_scale]. The target must resolve to
             exactly one value.
    bound    a prediction that is not an estimate of its target: never compared with a target, only finite and inside the
             pair's ``domain`` ([lo, hi], ``null`` an open end). A ``reason`` (one sentence) is required.

Where it is called (M15 T3, release 1.02.000)
    ``stages/export.py::write_artifact`` judges every document AS THE CASE BUILT IT, before ``compact`` (which writes NaN and
    infinity as null) and before a byte is written; the bake-only hooks (``cases/c13/measure.py``, ``cases/c20/fits.py``) and
    the withheld windows of C11 (``cases/c11/documents.py``) judge their in-memory arrays with the same function; the case
    manifest records the verdict in ``contract.units``. ``scripts/check_units.py`` judges the committed documents again.

Specification (``data-pipeline/config/unit_pairs.json`` loaded as a dict, and passed in; ``load_spec`` reads it, once per path)
    {case: {"pairs": [pair, ...]}                         the pairs checked against the documents of the case
            | {"bake_only": {"hook", "reason"}}           predictions never reach an artifact with their target
            | {"withheld": [pair, ...]}                   checked in memory by the bake (the target may not be published)
            | {"not_applicable": "<why>"}}                nothing is predicted and scored against a target
    pair = {id, file, prediction, target, kind, unit, group_by?, zero_scale?, domain?, domain_reason?, reason?}
    ``domain`` on a series, binary or scalar pair: ``[lo, hi]`` (``null`` an open end), the range its observable has by
    definition, with ``domain_reason`` (one sentence). An observable not bounded by definition (an LGD, a CCF, a loss, a
    return) declares none. On a ``bound`` the domain is required and ``reason`` explains it (``domain_reason`` is not used).
    ``file`` is an ``fnmatch`` glob matched against the document's path relative to ``data/derived/<case>/``.
    A case with no entry, or an entry without ``pairs``, makes ``check_document`` return an empty result whose ``entry`` says
    ``none``, ``bake_only``, ``withheld`` or ``not_applicable``; what to do with that is the caller's (T3, T4).

Path expressions (dotted)
    ``a.b``      a key of a map
    ``a[]``      walks every element of the list at ``a`` (``a[][]`` two levels)
    ``<m>``      walks the keys of a map in sorted order and binds the key as the method id a violation names
    ``pd_*``     a segment with ``*`` or ``?`` walks the map keys it matches (``fnmatch``, sorted); when the path has no
                 ``<m>``, the matched key is the method id
    A leaf may be a number or a list of numbers (nested lists flatten). A key missing in an element is skipped (a method key that
    no pair of its file reads is reported as ``method_without_prediction``); a path that
    resolves to NO value at all is a specification error naming the pair and the path (``UnitGateError``), never a pass.
    A container that is an explicit JSON null on the way to a value (``outputs.conformal: null`` in a partial bake, a rung that did not
    run) is a stated absence, not a shape that moved: the walk yields a missing value there, the pair records ``missing_prediction``
    for it and judges nothing, and a method key so null is not a method without a prediction. A KEY that is missing still resolves to
    nothing and raises. On the target side a null container is a null target value: left out of its range, and a target of nulls only is
    an error, for every kind.
    A boolean, a string or a JSON null where a number is expected is a ``UnitGateError`` too: the rule and the design do not
    class a null inside a prediction (an artifact writes NaN as null), so the gate refuses it loudly until they do.

``group_by``  a path prefix ending in ``[]`` that the prediction and the target share (C04: ``outputs.rungs[]``, each rung
    with its own ``truth``). Each element is checked as its own pair with the remainder of both paths; its violations carry
    ``element`` (the index of the last list walked by the prefix).

Interface
    check_document(case, rel, doc, spec) -> Result        every pair of the case whose ``file`` glob matches ``rel``
    check_pair(case, rel, doc, pair)     -> list[dict]    one pair (violations and advisories together, sorted)
    validate_pair(pair), validate_spec(spec)              raise UnitGateError on a malformed specification
    load_spec(path) -> dict                               the specification file, validated, read once per process and path
    blocking(violations) -> list[dict]                    the subset that must stop a bake
    Result(violations, advisories, pairs_checked, entry)  ``violations`` blocking, ``advisories`` not
    UnitGateError(ValueError)                             a malformed specification or a document that is not numeric
    RANGE_SLACK

A violation dict: ``case``, ``file``, ``pair``, ``method`` (or None), ``element`` (or None), ``class``, ``blocking``,
``kind``, ``unit``, ``prediction_range`` ([min, max] of the finite predictions, or None), ``target_range`` (the widened
range; for a ``bound`` its domain, ``None`` for an open end), ``n_predictions``, ``detail``. Violations are sorted by pair,
method, element and class, whatever the dict order of the input document.
"""
from __future__ import annotations

import fnmatch
import json
import math
import re
from dataclasses import dataclass, field
from typing import Any, Iterator

RANGE_SLACK = 1.0
MAX_SLACK = 10.0  # the widest range a pair may declare: one entry cannot switch the range rule off (E0-z G3)
# a target "varies" and a prediction is "constant" at this fraction of their scale (Fragua's FLAT_SERIES_REL)
FLAT_REL = 1e-6

KINDS = ("series", "binary", "scalar", "bound")
CLASS_NON_FINITE = "non_finite_prediction"
CLASS_NON_FINITE_TARGET = "non_finite_target"
CLASS_OUTSIDE = "prediction_outside_observable"
CLASS_DOMAIN = "prediction_outside_domain"
CLASS_CONSTANT = "degenerate_constant_prediction"
CLASS_MISSING = "missing_prediction"
CLASS_NO_PREDICTION = "method_without_prediction"
ENTRY_KINDS = ("pairs", "bake_only", "withheld", "not_applicable")
_PAIR_KEYS = {"id", "file", "prediction", "target", "kind", "unit", "group_by", "zero_scale", "domain", "domain_reason", "reason", "slack",
              "slack_reason", "absent_ok", "absent_reason"}
_NULL = object()  # what a walk yields where a container on the way to a value is an explicit JSON null: a stated absence
_SEGMENT = re.compile(r"^(?P<name>[^\[\]]+)(?P<arrays>(?:\[\])*)$")


class UnitGateError(ValueError):
    """A malformed specification, a path that finds nothing, or a document value that is not a number.

    ``check_document`` raises it after judging every pair it can read: ``violations`` holds what those pairs found (blocking and advisory,
    sorted) and ``errors`` the message of each pair it could not read, so a document both wrong for one pair and malformed for another
    reports both (E0-x F11). Both are empty on an error raised elsewhere."""

    def __init__(self, message: str = "", *, violations: list | None = None, errors: list | None = None):
        super().__init__(message)
        self.violations: list[dict] = list(violations or [])
        self.errors: list[str] = list(errors or [])


@dataclass
class Result:
    violations: list[dict] = field(default_factory=list)  # blocking
    advisories: list[dict] = field(default_factory=list)  # recorded, not blocking
    pairs_checked: int = 0
    entry: str = "none"  # the case entry's kind: none, pairs, bake_only, withheld or not_applicable


# ---- the specification --------------------------------------------------------------------------------------------

def _text(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _domain_ok(domain: Any) -> bool:
    return (isinstance(domain, (list, tuple)) and len(domain) == 2 and all(d is None or _number(d) for d in domain)
            and (domain[0] is None or domain[1] is None or domain[0] <= domain[1]))


def validate_pair(pair: Any) -> None:
    """Raise ``UnitGateError`` naming the pair when its specification is malformed."""
    if not isinstance(pair, dict):
        raise UnitGateError(f"a pair is not an object: {pair!r}")
    name = pair.get("id") if _text(pair.get("id")) else "<no id>"

    def bad(why: str) -> UnitGateError:
        return UnitGateError(f"pair {name!r}: {why}")

    for key in ("id", "file", "prediction", "kind", "unit"):
        if not _text(pair.get(key)):
            raise bad(f"the field {key!r} is required")
    unknown = sorted(set(pair) - _PAIR_KEYS)
    if unknown:
        raise bad(f"unknown field(s) {unknown}")
    if "absent_ok" in pair or "absent_reason" in pair:
        if pair.get("absent_ok") is not True:
            raise bad("'absent_reason' needs 'absent_ok': true, and 'absent_ok' is true or not declared")
        if not _text(pair.get("absent_reason")):
            raise bad("'absent_ok' needs its 'absent_reason' (one sentence: when the document may state the whole prediction absent, and why)")
    kind = pair["kind"]
    if kind not in KINDS:
        raise bad(f"kind {kind!r} is none of {list(KINDS)}")
    if kind in ("series", "scalar") and not _text(pair.get("target")):
        raise bad(f"kind {kind!r} needs its 'target' path")
    if pair.get("target") is not None and not _text(pair["target"]):
        raise bad("'target' is a path or null")
    if "zero_scale" in pair and not (_number(pair["zero_scale"]) and pair["zero_scale"] > 0):
        raise bad("'zero_scale' is a finite number above 0")
    if "slack" in pair or "slack_reason" in pair:
        if kind not in ("series", "scalar"):
            raise bad(f"'slack' and 'slack_reason' belong to a series or scalar pair, not to kind {kind!r}")
        if "slack" in pair and not (_number(pair["slack"]) and pair["slack"] >= 1):
            raise bad("'slack' is a finite number of at least 1")
        if "slack" in pair and pair["slack"] > MAX_SLACK:
            raise bad(f"'slack' is at most {MAX_SLACK:g}: a wider range stops being a check of units (a count in percent is two orders away)")
        wide = _number(pair.get("slack")) and pair["slack"] > 1
        if wide and not _text(pair.get("slack_reason")):
            raise bad("a 'slack' above 1 needs its 'slack_reason' (one sentence: why the size of the miss is not a unit error)")
        if "slack_reason" in pair and not wide:
            raise bad("'slack_reason' belongs to a 'slack' above 1 and is not used without one")
    if kind == "bound":
        if not _text(pair.get("reason")):
            raise bad("a bound pair needs its 'reason' (one sentence: why this prediction is not an estimate of a target)")
        if not _domain_ok(pair.get("domain")):
            raise bad("a bound pair needs its 'domain' as [lo, hi] with null for an open end and lo <= hi")
        if "domain_reason" in pair:
            raise bad("a bound pair explains its domain in 'reason'; 'domain_reason' is for the other kinds")
    elif "domain" in pair or "domain_reason" in pair:
        if "domain" not in pair:
            raise bad("'domain_reason' without a 'domain'")
        if not _domain_ok(pair["domain"]):
            raise bad("'domain' is [lo, hi] with null for an open end and lo <= hi")
        if not _text(pair.get("domain_reason")):
            raise bad("a 'domain' needs its 'domain_reason' (one sentence: why the observable is bounded by definition)")
    group = pair.get("group_by")
    if group is not None:
        if not _text(group) or not group.endswith("[]"):
            raise bad(f"group_by {group!r} must be a path prefix ending in '[]'")
        for role in ("prediction", "target"):
            path = pair.get(role)
            if path is None or (role == "target" and kind == "bound"):
                continue
            if not path.startswith(group) or path[len(group):][:1] not in ("", "."):
                raise bad(f"group_by {group!r} is not a path prefix of the {role} {path!r}")
    for role in ("prediction", "target"):
        if pair.get(role) is not None and not (role == "target" and kind == "bound"):
            _parse(pair[role], name, role)


def validate_spec(spec: Any) -> None:
    """Raise ``UnitGateError`` naming the case and the pair when the specification is malformed."""
    if not isinstance(spec, dict):
        raise UnitGateError("the unit pairs specification is not an object keyed by case")
    for case, entry in spec.items():
        try:
            if not isinstance(entry, dict) or not entry:
                raise UnitGateError("the entry is not a non-empty object")
            unknown = sorted(set(entry) - set(ENTRY_KINDS))
            if unknown:
                raise UnitGateError(f"unknown entry key(s) {unknown}; the kinds are {list(ENTRY_KINDS)}")
            ids: set[str] = set()
            for key in ("pairs", "withheld"):
                if key in entry:
                    if not isinstance(entry[key], list) or not entry[key]:
                        raise UnitGateError(f"{key!r} is a non-empty list of pairs")
                    for p in entry[key]:
                        validate_pair(p)
                        if p["id"] in ids:
                            raise UnitGateError(f"pair id {p['id']!r} is used twice")
                        ids.add(p["id"])
            if "bake_only" in entry:
                b = entry["bake_only"]
                if not (isinstance(b, dict) and _text(b.get("hook")) and _text(b.get("reason"))):
                    raise UnitGateError("'bake_only' needs a 'hook' and a 'reason'")
            if "not_applicable" in entry and not _text(entry["not_applicable"]):
                raise UnitGateError("'not_applicable' is one sentence on why nothing is predicted and scored")
        except UnitGateError as exc:
            raise UnitGateError(f"case {case}: {exc}") from None


_LOADED: dict[str, dict] = {}


def load_spec(path: Any) -> dict:
    """The specification file at ``path`` as a dict, validated by ``validate_spec`` and read once per process and path: the bake
    asks for it at every written artifact. The caller never changes the returned dict."""
    key = str(path)
    if key not in _LOADED:
        try:
            with open(path, encoding="utf-8") as fh:
                spec = json.load(fh)
        except (OSError, ValueError) as exc:
            raise UnitGateError(f"the unit pairs specification {key} cannot be read: {exc}") from exc
        validate_spec(spec)
        _LOADED[key] = spec
    return _LOADED[key]


# ---- path expressions ---------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class _Segment:
    kind: str  # key, map or glob
    name: str
    depth: int  # the number of trailing []


def _parse(expr: str, pair_id: str, role: str) -> list[_Segment]:
    segments: list[_Segment] = []
    for raw in expr.split("."):
        m = _SEGMENT.match(raw)
        if not m:
            raise UnitGateError(f"pair {pair_id!r}: the {role} path {expr!r} has a malformed segment {raw!r}")
        name = m["name"]
        kind = "map" if name == "<m>" else "glob" if ("*" in name or "?" in name) else "key"
        segments.append(_Segment(kind, name, len(m["arrays"]) // 2))
    if sum(s.kind == "map" for s in segments) > 1:
        raise UnitGateError(f"pair {pair_id!r}: the {role} path {expr!r} has more than one <m>")
    return segments


# a binding: (method id from <m>, key matched by a glob segment, the indexes of the lists walked)
_Bind = tuple[Any, Any, tuple]


def _arrays(node: Any, depth: int, bind: _Bind) -> Iterator[tuple[Any, _Bind]]:
    if depth == 0:
        yield node, bind
        return
    if not isinstance(node, list):
        return
    for i, element in enumerate(node):
        yield from _arrays(element, depth - 1, (bind[0], bind[1], bind[2] + (i,)))


def _walk(node: Any, segments: list[_Segment], i: int, bind: _Bind) -> Iterator[tuple[_Bind, Any]]:
    if i == len(segments):
        yield bind, node
        return
    seg = segments[i]
    if not isinstance(node, dict):
        return
    if seg.kind == "key":
        children = [(node[seg.name], bind)] if seg.name in node else []
    elif seg.kind == "map":
        children = [(node[k], (k, bind[1], bind[2])) for k in sorted(node, key=str)]
    else:
        children = [(node[k], (bind[0], k, bind[2])) for k in sorted(node, key=str) if fnmatch.fnmatchcase(str(k), seg.name)]
    for child, child_bind in children:
        if child is None and (seg.depth > 0 or i + 1 < len(segments)):
            yield child_bind, _NULL  # a container that is null on the way to the value: a stated absence, never a shape that moved
            continue
        for element, element_bind in _arrays(child, seg.depth, child_bind):
            yield from _walk(element, segments, i + 1, element_bind)


def _method(bind: _Bind) -> Any:
    return bind[0] if bind[0] is not None else bind[1]


def _numbers(value: Any, where: str) -> list[float | None]:
    """The numbers of a leaf: a number, or a list of numbers (nested lists flatten); a null is kept as None (missing)."""
    if isinstance(value, bool) or isinstance(value, (str, dict)):
        raise UnitGateError(f"{where}: {value!r} is not a number")
    if value is None:
        return [None]
    if isinstance(value, (list, tuple)):
        out: list[float | None] = []
        for v in value:
            out.extend(_numbers(v, where))
        return out
    if not isinstance(value, (int, float)):
        raise UnitGateError(f"{where}: {value!r} is not a number")
    return [float(value)]


def _collect(node: Any, expr: str, pair_id: str, role: str, where: str, base: _Bind, tally: dict | None = None) -> dict[Any, list[float]]:
    """Method id (or None) -> the numbers the path resolves to, in walk order; empty when it resolves to nothing.

    ``tally``, when given, counts the bindings that reached a null container (``null``) and the ones that reached a value (``valued``)."""
    out: dict[Any, list[float]] = {}
    for bind, leaf in _walk(node, _parse(expr, pair_id, role), 0, base):
        if leaf is _NULL:
            out.setdefault(_method(bind), []).append(None)  # the value is absent by the document's own statement: a missing value
            if tally is not None:
                tally["null"] += 1
            continue
        values = _numbers(leaf, f"pair {pair_id!r}: the {role} path {expr!r}{where}")
        if values:
            out.setdefault(_method(bind), []).extend(values)
            if tally is not None:
                tally["valued"] += 1
    return out


# ---- the check ----------------------------------------------------------------------------------------------------

def _range(values: list[float]) -> list[float] | None:
    finite = [v for v in values if math.isfinite(v)]
    return [min(finite), max(finite)] if finite else None


def _fmt(r: list[float | None] | None) -> str:
    return "n/a" if r is None else f"[{r[0]:.6g}, {r[1]:.6g}]" if all(x is not None for x in r) else str(r)


def _target_range(pair: dict, tvals: list[float] | None, where: str) -> tuple[list[float | None], bool]:
    """The widened range of the target and whether the target varies."""
    kind, zs, k = pair["kind"], pair.get("zero_scale"), float(pair.get("slack", RANGE_SLACK))
    if kind == "bound":
        return [pair["domain"][0], pair["domain"][1]], False
    if kind == "binary":
        varies = False
        if tvals:
            lo, hi = min(tvals), max(tvals)
            varies = hi - lo > FLAT_REL * max(abs(lo), abs(hi), 1e-12)
        return [0.0 - RANGE_SLACK, 1.0 + RANGE_SLACK], varies
    assert tvals is not None  # finite: _check_scope turns a non-finite target value into a violation before it asks for the range
    if kind == "scalar":
        if len(tvals) != 1:
            raise UnitGateError(f"pair {pair['id']!r}: a scalar target resolves to exactly one value, found {len(tvals)}"
                                f"{where} (a pair per truth needs group_by)")
        t = tvals[0]
        if t == 0.0:
            if zs is None:
                raise UnitGateError(f"pair {pair['id']!r}: the scalar target is 0 and the pair declares no zero_scale{where}")
            return [-zs * k, zs * k], False
        return [t - k * abs(t), t + k * abs(t)], False
    lo, hi = min(tvals), max(tvals)  # series
    span = hi - lo
    if span == 0.0:
        if zs is None:
            raise UnitGateError(f"pair {pair['id']!r}: the target series has span 0 and the pair declares no zero_scale{where}")
        return [lo - zs * k, hi + zs * k], False
    return [lo - k * span, hi + k * span], span > FLAT_REL * max(abs(lo), abs(hi), 1e-12)


def _judge(case: str, rel: str, pair: dict, method: Any, element: int | None, given: list[float | None],
           tvals: list[float] | None, where: str) -> list[dict]:
    wide, varies = _target_range(pair, tvals, where)
    preds = [p for p in given if p is not None]
    missing = len(given) - len(preds)
    p_range = _range(preds) if preds else [None, None]
    head = {"case": case, "file": rel, "pair": pair["id"], "method": method, "element": element, "kind": pair["kind"],
            "unit": pair["unit"], "prediction_range": p_range, "target_range": wide, "n_predictions": len(given)}
    who = f"{pair['id']}" + (f" method {method}" if method is not None else "") + (f" element {element}" if element is not None else "")

    def violation(cls: str, is_blocking: bool, detail: str) -> dict:
        return {**head, "class": cls, "blocking": is_blocking, "detail": f"{who}: {detail}"}

    noted = [violation(CLASS_MISSING, False, f"{missing} of {len(given)} predictions are null (missing, not checked)")] if missing else []
    if not preds:
        return noted
    bad = [p for p in preds if not math.isfinite(p)]
    if bad:
        return [violation(CLASS_NON_FINITE, True, f"{len(bad)} of {len(given)} predictions are not finite")] + noted
    lo = -math.inf if wide[0] is None else wide[0]
    hi = math.inf if wide[1] is None else wide[1]
    inside = [p for p in preds if lo <= p <= hi]
    if pair["kind"] == "bound":
        if len(inside) != len(preds):
            return [violation(CLASS_OUTSIDE, True, f"predicts {_fmt(p_range)} {pair['unit']} but the declared domain is "
                              f"{_fmt(wide)}: a value lies outside the observable it is a bound of")] + noted
        return noted
    found: list[dict] = []
    domain = pair.get("domain")
    if domain is not None:
        d_lo = -math.inf if domain[0] is None else domain[0]
        d_hi = math.inf if domain[1] is None else domain[1]
        outside = [p for p in preds if not d_lo <= p <= d_hi]
        if outside:
            found.append({**violation(CLASS_DOMAIN, True, f"predicts {_fmt(p_range)} {pair['unit']} but its observable is "
                                      f"bounded by definition to {_fmt(domain)} ({pair.get('domain_reason', '').rstrip('.')}): "
                                      f"{len(outside)} of {len(preds)} predictions lie outside it"),
                          "target_range": list(domain)})
    # an exact zero is the same number in every unit: it carries no evidence about scale, so the nonzero predictions judge
    nonzero = [p for p in preds if p != 0.0]
    if nonzero and not any(lo <= p <= hi for p in nonzero):
        n_zero = len(preds) - len(nonzero)
        found.append(violation(CLASS_OUTSIDE, True, f"predicts {_fmt(p_range)} against a widened target range {_fmt(wide)} "
                               f"{pair['unit']}: every nonzero prediction lies outside the observable"
                               f"{f' ({n_zero} exact zeros carry no evidence about scale)' if n_zero else ''}, so this method "
                               "is answering a different question"))
    if found:
        return found + noted
    p_lo, p_hi = min(preds), max(preds)
    if varies and len(preds) >= 2 and p_hi - p_lo <= FLAT_REL * max(abs(p_lo), abs(p_hi), 1e-12):
        return [violation(CLASS_CONSTANT, False, f"returns the constant {p_lo:.6g} over a target that varies; recorded, "
                          "not blocking (a flat answer is legitimate when the driver does not move enough)")] + noted
    return noted


def _sort_key(v: dict) -> tuple:
    return (v["pair"], "" if v["method"] is None else str(v["method"]), -1 if v["element"] is None else v["element"],
            v["class"])


def _empty(pair: dict, role: str, expr: str, rel: str, where: str) -> UnitGateError:
    extra = " (a map walk <m> over a value that is not a map finds nothing)" if "<m>" in expr else ""
    return UnitGateError(f"pair {pair['id']!r}: the {role} path {expr!r} resolves to nothing in {rel}{where}{extra}")


def _non_finite_target(case: str, rel: str, pair: dict, method: Any, element: int | None, given: list[float | None], n_bad: int,
                       n_target: int, target_path: str | None, where: str) -> dict:
    who = f"{pair['id']}" + (f" method {method}" if method is not None else "") + (f" element {element}" if element is not None else "")
    preds = [p for p in given if p is not None]
    return {"case": case, "file": rel, "pair": pair["id"], "method": method, "element": element, "kind": pair["kind"],
            "unit": pair["unit"], "prediction_range": _range(preds) if preds else [None, None], "target_range": None,
            "n_predictions": len(given), "class": CLASS_NON_FINITE_TARGET, "blocking": True,
            "detail": f"{who}: {n_bad} of {n_target} values of the target path {target_path!r}{where} are not finite (an absent target is a "
                      "None the case writes on purpose, never a NaN)"}


def _check_scope(case: str, rel: str, scope: Any, pair: dict, element: int | None, base: _Bind,
                 pred_path: str, target_path: str | None, where: str, tally: dict) -> list[dict]:
    pid = pair["id"]
    preds = _collect(scope, pred_path, pid, "prediction", where, base, tally) if pred_path else {}
    if not preds:
        raise _empty(pair, "prediction", pred_path, rel, where)
    targets: dict[Any, list[float]] = {}
    if target_path is not None and pair["kind"] != "bound":
        targets = _collect(scope, target_path, pid, "target", where, base)
        if not targets:
            raise _empty(pair, "target", target_path, rel, where)
    out: list[dict] = []
    for method in sorted(preds, key=lambda m: "" if m is None else str(m)):
        if not targets:
            tvals = None
        elif list(targets) == [None]:
            tvals = targets[None]
        elif method in targets:
            tvals = targets[method]
        else:
            raise UnitGateError(f"pair {pid!r}: the target path {target_path!r} binds methods and none is {method!r}{where}")
        if tvals is not None:
            tvals = [t for t in tvals if t is not None]  # a null in a target is left out of its range
            if not tvals:
                raise UnitGateError(f"pair {pid!r}: the target path {target_path!r} resolves to nulls only{where}")
            unfit = [t for t in tvals if not math.isfinite(t)]
            if unfit:  # a NaN is a failed computation, not a stated gap: refused, never left out like the None
                out.append(_non_finite_target(case, rel, pair, method, element, preds[method], len(unfit), len(tvals), target_path, where))
                continue
        out.extend(_judge(case, rel, pair, method, element, preds[method], tvals, where))
    return out


def _null_container(case: str, rel: str, pair: dict, where: str) -> dict:
    return {"case": case, "file": rel, "pair": pair["id"], "method": None, "element": None, "kind": pair["kind"], "unit": pair["unit"],
            "prediction_range": [None, None], "target_range": None, "n_predictions": 0, "class": CLASS_MISSING, "blocking": False,
            "detail": f"{pair['id']}: the container {where!r} of {rel} is null (missing, not checked)"}


def check_pair(case: str, rel: str, doc: Any, pair: dict) -> list[dict]:
    """Check one pair against one document; its violations and advisories, sorted. ``UnitGateError`` on a bad pair or path."""
    validate_pair(pair)
    pred_path, target_path = pair["prediction"], pair.get("target")
    group = pair.get("group_by")
    tally = {"null": 0, "valued": 0}  # the bindings of the prediction that reached a null container, and the ones that reached a value
    if group is None:
        out = _check_scope(case, rel, doc, pair, None, (None, None, ()), pred_path, target_path, "", tally)
    else:
        walked = list(_walk(doc, _parse(group, pair["id"], "group_by"), 0, (None, None, ())))
        if not walked:
            raise _empty(pair, "group_by", group, rel, "")
        elements = [(b, e) for b, e in walked if e is not _NULL]
        out = []
        if len(elements) < len(walked):  # the group's container is null: nothing to judge there, recorded as a missing value
            out.append(_null_container(case, rel, pair, group))
            tally["null"] += len(walked) - len(elements)
        for bind, element in elements:
            index = bind[2][-1]
            cut = len(group)
            rest = lambda p: None if p is None else p[cut:].lstrip(".")  # noqa: E731
            where = f" (element {index} of {group!r})"
            out.extend(_check_scope(case, rel, element, pair, index, bind, rest(pred_path), rest(target_path), where, tally))
    if tally["null"] and not tally["valued"] and not pair.get("absent_ok"):
        # every binding of the prediction is an explicit null container: the document states the whole prediction absent, which only a pair
        # that declares it (``absent_ok``) accepts; elsewhere a defect that nulled every value would be written with advisories only (E0-z G2)
        raise UnitGateError(f"pair {pair['id']!r}: the prediction path {pred_path!r} resolves to nothing in {rel}: every one of its "
                            f"{tally['null']} binding(s) is a null container and the pair declares no 'absent_ok'")
    return sorted(out, key=_sort_key)


def blocking(violations: list[dict]) -> list[dict]:
    """The subset that must stop a bake, as opposed to being recorded."""
    return [v for v in violations if v.get("blocking", True)]


def _method_position(path: str) -> str | None:
    """The path up to (not including) the ``<m>`` segment, or None when the path walks no method map."""
    raw = path.split(".")
    for i, seg in enumerate(raw):
        if seg.startswith("<m>"):
            return ".".join(raw[:i])
    return None


def _states_its_absence(value: Any) -> bool:
    """A method value that says by itself that it holds no prediction: a null (a rung that did not run) or a map with a ``reason`` text."""
    return value is None or (isinstance(value, dict) and _text(value.get("reason")))


def _methods_without_prediction(case: str, rel: str, doc: Any, read: list[dict]) -> list[dict]:
    """Advisories for the keys at a ``<m>`` position that no pair of the file binds (E0-y F1).

    The pairs that walk the same prefix up to ``<m>`` form a group. The keys found at that position anywhere in the document are
    compared with the methods the group's pairs bind to at least one value; a key the group never binds, and that does not state its
    own absence in every place it appears, is reported once, naming the group's first pair."""
    groups: dict[str, list[dict]] = {}
    for pair in read:
        prefix = _method_position(pair["prediction"])
        if prefix is not None:
            groups.setdefault(prefix, []).append(pair)
    out: list[dict] = []
    for prefix, pairs in sorted(groups.items()):
        nodes = [doc] if prefix == "" else [n for _, n in _walk(doc, _parse(prefix, pairs[0]["id"], "prediction"), 0, (None, None, ()))]
        keys: dict[str, bool] = {}  # key -> it states its absence wherever it appears
        for node in nodes:
            if isinstance(node, dict):
                for k, v in node.items():
                    keys[str(k)] = keys.get(str(k), True) and _states_its_absence(v)
        bound = {str(m) for p in pairs for m in _collect(doc, p["prediction"], p["id"], "prediction", "", (None, None, ()))}
        named = ", ".join(p["id"] for p in pairs)
        for key in sorted(set(keys) - bound):
            if keys[key]:
                continue
            first = pairs[0]
            out.append({"case": case, "file": rel, "pair": first["id"], "method": key, "element": None, "kind": first["kind"],
                        "unit": first["unit"], "prediction_range": [None, None], "target_range": None, "n_predictions": 0,
                        "class": CLASS_NO_PREDICTION, "blocking": False,
                        "detail": f"{first['id']} method {key}: the key sits at the method position under {prefix or 'the root'!r} of {rel} "
                                  f"but none of the pairs {named} reads a prediction for it, and it states no reason for its absence "
                                  "(its values moved, or the path of a pair no longer reaches them)"})
    return out


def check_document(case: str, rel: str, doc: Any, spec: dict) -> Result:
    """Check every pair of ``case`` whose ``file`` glob matches ``rel`` against ``doc``.

    ``spec`` maps a case id to its entry (see the module docstring). A case without an entry, or an entry without
    ``pairs``, returns an empty result whose ``entry`` records what it is; a file matching no glob checks nothing.
    """
    entry = spec.get(case)
    if entry is None:
        return Result()
    if not isinstance(entry, dict):
        raise UnitGateError(f"case {case}: the entry is not an object")
    if "pairs" not in entry:
        kind = next((k for k in ("bake_only", "withheld", "not_applicable") if k in entry), None)
        if kind is None:
            raise UnitGateError(f"case {case}: the entry holds none of {list(ENTRY_KINDS)}")
        return Result(entry=kind)
    result = Result(entry="pairs")
    found: list[dict] = []
    unreadable: list[str] = []
    read: list[dict] = []
    for pair in entry["pairs"]:
        validate_pair(pair)
        if fnmatch.fnmatchcase(rel, pair["file"]):
            result.pairs_checked += 1
            try:
                found.extend(check_pair(case, rel, doc, pair))
                read.append(pair)
            except UnitGateError as exc:  # keep judging: a refusal of a readable pair is not lost behind a pair this document cannot answer
                unreadable.append(str(exc))
    found.extend(_methods_without_prediction(case, rel, doc, read))
    found.sort(key=_sort_key)
    if unreadable:
        said = [f"{v['detail']} [class {v['class']}]" for v in blocking(found)]
        head = f"{len(said)} blocking violation(s) of the pairs it can read ({'; '.join(said[:10])}); and " if said else ""
        raise UnitGateError(head + "; ".join(unreadable), violations=found, errors=unreadable)
    result.violations = [v for v in found if v["blocking"]]
    result.advisories = [v for v in found if not v["blocking"]]
    return result
