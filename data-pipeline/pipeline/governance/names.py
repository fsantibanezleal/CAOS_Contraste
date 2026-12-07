"""The ``names`` block of an inventory entry (unit E7, BL-097 and BL-098): the display names the engine's report prints where it cites the fit and the
sources of an entry (``riskvalidation.governance.report.build_report``, engine 1.2.0 and later).

One source of the names, on the pipeline side: ``names.json`` holds the name of each fit (the frontend's generator reads the same file) and the Spanish
form of a source title that differs from the published one; a fit that is a variant of its case takes the variant's title in the case manifest, and a source
takes the published name of the manifests' ``source_details`` in English and, unless ``names.json`` writes it otherwise, in Spanish. A fit or a source with
no name in a language stops the bake with the key named: the report is never written with a raw id.
"""
from __future__ import annotations

from typing import Any

from .readers import BakeError, Case, Reader

NAMES_REL = "data-pipeline/pipeline/governance/names.json"
LANGS = ("en", "es")


def load(reader: Reader) -> dict[str, Any]:
    """The names document, read through the reader so that it is one of the documents the governance documents declare as read."""
    doc = reader.json(NAMES_REL)
    if not isinstance(doc.get("fits"), dict) or not isinstance(doc.get("sources"), dict):
        raise BakeError(f"{NAMES_REL}: the document needs the objects 'fits' and 'sources'")
    return doc


def _both(value: Any, where: str) -> dict[str, str]:
    """A ``{"en", "es"}`` name with a non-empty text in each language, else the bake stops naming ``where``."""
    got = value if isinstance(value, dict) else {}
    for lang in LANGS:
        if not isinstance(got.get(lang), str) or not got[lang].strip():
            raise BakeError(f"{where}: no display name in {lang} (the report would print the id; the name is missing from {NAMES_REL} or from the case manifest)")
    return {lang: got[lang] for lang in LANGS}


def _variant_title(case: Case, variant_id: str) -> dict[str, str] | None:
    """A variant's title in its case manifest (the title, else the short title, as the frontend's names generator reads it)."""
    for art in case.manifest.get("artifacts", []):
        if art.get("role") == "variant" and art.get("variant_id") == variant_id:
            for field in ("title", "short_title"):
                t = art.get(field)
                if isinstance(t, dict) and isinstance(t.get("en"), str) and isinstance(t.get("es"), str):
                    return {"en": t["en"], "es": t["es"]}
    return None


def source_names(cases: dict[str, Case]) -> dict[str, str]:
    """Each source's published name (``source_details[id].name`` of the first manifest that holds it, in the order of the case ids)."""
    out: dict[str, str] = {}
    for cid in sorted(cases):
        for sid, detail in (cases[cid].manifest.get("source_details") or {}).items():
            name = detail.get("name") if isinstance(detail, dict) else None
            if isinstance(name, str) and name.strip() and sid not in out:
                out[sid] = name
    return out


def fit_name(doc: dict[str, Any], case: Case, fit: str) -> dict[str, str]:
    key = f"{case.case_id}/{fit}"
    named = doc["fits"].get(key) or _variant_title(case, fit)
    return _both(named, f"{key} (fit)")


def entry_names(doc: dict[str, Any], published: dict[str, str], case: Case, fit: str, source_ids: list[str]) -> dict[str, Any]:
    """The ``names`` block of the entry ``<case>/<fit>``: ``{"fit": {"en", "es"}, "sources": {<id>: {"en", "es"}}}`` for the sources the entry cites."""
    key = f"{case.case_id}/{fit}"
    sources: dict[str, dict[str, str]] = {}
    for sid in source_ids:
        en = published.get(sid)
        if en is None:
            raise BakeError(f"{key}: the source {sid!r} has no published name (source_details[{sid!r}].name of the case manifests), so the report would print its id")
        es = (doc["sources"].get(sid) or {}).get("es") or en
        sources[sid] = _both({"en": en, "es": es}, f"{key} source {sid}")
    return {"fit": fit_name(doc, case, fit), "sources": sources}
