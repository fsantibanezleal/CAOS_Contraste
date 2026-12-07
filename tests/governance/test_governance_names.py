"""E7 (BL-097, BL-098): the governance bake writes the `names` block of every inventory entry from one pipeline-side file, so the engine's report
prints the fit and the sources by name and agrees each count with its noun, in both languages, and the page stops rewriting those sentences.

The engine (riskvalidation 1.5.1, ``governance.report``) reads the optional block ``{"fit": {"en", "es"}, "sources": {<id>: {"en", "es"}}}`` of the
entry it is given and prints the id of a thing the block does not name. A thing without a name stops the bake with the key named: nothing is written
with a raw id.
"""
from __future__ import annotations

import json
import re

import gov_support as gs
import pytest

NAMES = gs.PIPE / "names.json"


def _texts(report):
    for section in report["sections"]:
        for block in section.get("blocks", []):
            if block.get("kind") == "text":
                yield block["text"]


def _sentence(report, lang, start):
    return next(t[lang] for t in _texts(report) if t["en"].startswith(start) or t["es"].startswith(start))


@pytest.fixture()
def tree(tmp_path):
    return gs.copy_tree(tmp_path / "tree")


def test_every_inventory_entry_has_a_names_block_with_a_fit_and_every_cited_source_in_both_languages(baked):
    assert baked.names, "the bake returns the names block of every entry"
    keys = [e["key"] for e in baked.inventory["entries"]]
    assert sorted(baked.names) == sorted(keys)
    for e in baked.inventory["entries"]:
        block = baked.names[e["key"]]
        assert set(block) == {"fit", "sources"}
        assert set(block["fit"]) == {"en", "es"} and all(block["fit"].values())
        assert block["fit"]["en"] != e["fit_id"] or e["fit_id"] in ("generator",)
        cited = e["attributes"]["A14"]["value"]["sources"]
        assert sorted(block["sources"]) == sorted(cited)
        for src, name in block["sources"].items():
            assert set(name) == {"en", "es"} and all(name.values()), f"{e['key']} {src}"


def test_the_names_come_from_one_pipeline_side_file_and_the_published_manifest_names(baked):
    names = json.loads(NAMES.read_text(encoding="utf-8"))
    for key, nm in names["fits"].items():
        assert baked.names[key]["fit"] == nm
    manifest = gs.read("data/derived/manifests/C01.json")
    taiwan = baked.names["C01/german"]["sources"]["uci-taiwan"]
    assert taiwan["en"] == manifest["source_details"]["uci-taiwan"]["name"] == "Default of Credit Card Clients (Taiwan)"
    # BL (R4 P06): the Spanish report prints the Spanish form of the title, the English one stays as published
    assert taiwan["es"] == "Default of Credit Card Clients (Taiwán)"
    german = baked.names["C01/german"]["sources"]["uci-german"]
    assert german["en"] == german["es"] == "Statlog (German Credit Data)"
    # a fit that is a variant of its case takes the variant's title in the case manifest
    assert baked.names["C06/rd-2006-12"]["fit"] == {"en": "Reporting date December 2006", "es": "Fecha de reporte diciembre de 2006"}


def test_no_report_sentence_holds_a_fit_id_or_a_source_id_where_a_name_exists(baked):
    bad = []
    for e in baked.inventory["entries"]:
        report = baked.reports[e["key"]]
        fit = e["fit_id"]
        for lang in ("en", "es"):
            scope = _sentence(report, lang, "Scope: " if lang == "en" else "Alcance: ")
            records = next(t[lang] for t in _texts(report) if re.search(r"model records? in the fit|registros? de modelo en el ajuste", t[lang]))
            if len(fit) > 12 and fit in scope + records:
                bad.append(f"{e['key']} {lang}: the fit id is printed")
            for t in _texts(report):
                if t["en"].startswith("Sources: "):
                    for src in e["attributes"]["A14"]["value"]["sources"]:
                        if src in t[lang]:
                            bad.append(f"{e['key']} {lang}: the source id {src} is printed")
            name = baked.names[e["key"]]["fit"][lang]
            assert name in scope and name in records, f"{e['key']} {lang}: the fit name is not printed"
    assert bad == []


def test_the_reports_name_the_sources_in_the_language_of_the_reader(baked):
    report = baked.reports["C01/german"]
    assert _sentence(report, "en", "Sources: ") == "Sources: Default of Credit Card Clients (Taiwan), Statlog (German Credit Data)."
    assert _sentence(report, "es", "Sources: ") == "Fuentes: Default of Credit Card Clients (Taiwán), Statlog (German Credit Data)."
    assert _sentence(baked.reports["C02/polish-horizons"], "en", "Sources: ") == "Sources: Polish Companies Bankruptcy."


def test_a_generated_book_keeps_the_engines_sentence_for_no_source(baked):
    none = [e["key"] for e in baked.inventory["entries"] if not e["attributes"]["A14"]["value"]["sources"]]
    for key in none:
        assert baked.names[key]["sources"] == {}
        assert _sentence(baked.reports[key], "en", "Sources: ") == "Sources: none (a generated book)."


def test_a_count_of_one_reads_in_the_singular_in_both_languages_and_a_larger_one_in_the_plural(baked):
    seen = {"variant": 0, "record": 0, "row": 0}
    for e in baked.inventory["entries"]:
        for t in _texts(baked.reports[e["key"]]):
            en, es = t["en"], t["es"]
            for sing, plur, sing_es, plur_es in (("variant", "variants", "variante", "variantes"), ("model record", "model records", "registro de modelo", "registros de modelo"),
                                                  ("register row", "register rows", "fila del registro", "filas del registro")):
                assert not re.search(rf"\b1 {plur}\b", en), en
                assert not re.search(rf"\b1 {plur_es}\b", es), es
                assert not re.search(rf"\b(?!1\b)\d+ {sing}\b", en), en
                assert not re.search(rf"\b(?!1\b)\d+ {sing_es}\b", es), es
            for key, rx in (("variant", r"\b1 variant\b"), ("record", r"\b1 model record\b"), ("row", r"\b1 register row is a stated limit")):
                seen[key] += bool(re.search(rx, en))
    # the corpus holds a one-variant entry, a one-record entry and a one-row entry: the singular is exercised, not assumed
    assert all(seen.values()), seen


def test_the_stated_limit_sentence_reads_in_words_not_in_an_engine_key(baked):
    for e in baked.inventory["entries"]:
        for t in _texts(baked.reports[e["key"]]):
            assert "risk_accepted" not in t["en"] + t["es"], t


def test_adversarial_a_fit_without_a_name_stops_the_bake_naming_the_key_and_writes_nothing(tree, tmp_path):
    from pipeline.governance import bake
    from pipeline.governance.readers import BakeError

    path = tree / "data-pipeline/pipeline/governance/names.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    del doc["fits"]["C07/banco-andino"]
    path.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / "out"
    with pytest.raises(BakeError, match=r"C07/banco-andino"):
        bake.bake(out, root=tree, write_page=False)
    assert not out.exists() or not any(out.rglob("*"))


def test_adversarial_a_fit_name_missing_in_one_language_stops_the_bake(tree):
    from pipeline.governance import bake
    from pipeline.governance.readers import BakeError

    path = tree / "data-pipeline/pipeline/governance/names.json"
    doc = json.loads(path.read_text(encoding="utf-8"))
    doc["fits"]["C01/german"]["es"] = ""
    path.write_text(json.dumps(doc), encoding="utf-8")
    with pytest.raises(BakeError, match=r"C01/german.*es"):
        bake.build(tree)


def test_adversarial_a_source_without_a_published_name_stops_the_bake_naming_the_id(tree):
    from pipeline.governance import bake
    from pipeline.governance.readers import BakeError

    for p in (tree / "data/derived/manifests").glob("C*.json"):
        doc = json.loads(p.read_text(encoding="utf-8"))
        if "uci-polish" in doc.get("source_details", {}):
            del doc["source_details"]["uci-polish"]["name"]
            p.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(BakeError, match=r"uci-polish"):
        bake.build(tree)


def test_the_names_file_is_a_declared_input_of_the_documents(baked):
    paths = {d["path"] for d in baked.inventory["provenance"]["documents_read"]}
    assert "data-pipeline/pipeline/governance/names.json" in paths


# --- E7 spec 7(b): the amber-row policy is a bilingual convention of the findings register (governance-findings 1.1.0) -----------------------------------


def test_the_register_states_the_amber_policy_in_both_languages_as_a_convention(baked):
    watch = baked.findings["conventions"]["watch_rows"]
    assert watch["label"] == "convention"
    assert "red" in watch["text"]["en"] and "amber" in watch["text"]["en"] and "opens no finding" in watch["text"]["en"]
    assert "rojo" in watch["text"]["es"] and "ámbar" in watch["text"]["es"] and "ningún hallazgo" in watch["text"]["es"]
    assert gs.schema_errors("findings", baked.findings) == []


def test_adversarial_the_watch_rows_key_is_optional_in_the_findings_schema_and_a_text_in_one_language_is_refused(baked):
    doc = json.loads(json.dumps(baked.findings))
    del doc["conventions"]["watch_rows"]
    assert gs.schema_errors("findings", doc) == []
    doc["conventions"]["watch_rows"] = {"label": "convention", "text": {"en": "only English"}}
    assert gs.schema_errors("findings", doc) != []


def test_the_findings_contract_took_a_minor_step_for_the_optional_key():
    catalog = (gs.ROOT / "docs/contracts/catalog.md").read_text(encoding="utf-8")
    assert re.search(r"\| governance-findings \| 1\.1\.0 \| U15-S", catalog)
    assert re.search(r"\| governance-findings \| 1\.1\.0 \| 2026-\d\d-\d\d \| .*watch_rows.* \| minor \|", catalog)
