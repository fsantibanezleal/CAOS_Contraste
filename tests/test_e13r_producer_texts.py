"""Contraste 1.02.000 unit E13-R: the texts and number forms the capture reviews deferred, written once through the text helpers.

Rulings 1 and 2 (one percent form, one exponent form: the shell's), the finding title of ``core/red_findings.py``, and the producer
texts of the triage rows named in each test (R5 U1, R4 E13-R1, the capture pass of 1.01.001). The tests that read a committed document
for a changed text wait for the re-bake of every case (the report lists them); these read the producers' own functions.
"""
from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from pipeline.core import red_findings as rf
from pipeline.core import text as tx
from pipeline.core.manifest import TEST_RESULT_KEYS

ROOT = Path(__file__).resolve().parents[1]
PIPELINE = ROOT / "data-pipeline" / "pipeline"
NB = " "


# --- the helpers (rulings 1 and 2) ------------------------------------------------------------------------------------------

def test_percent_is_the_shells_form_in_both_languages():
    assert tx.percent(0.139, 1, lang="en") == f"13.9{NB}%"
    assert tx.percent(0.139, 1, lang="es") == f"13,9{NB}%"
    assert tx.percent(0.05, 0, lang="en") == f"5{NB}%"
    assert tx.percent(12.34, 0, lang="es") == f"1.234{NB}%"
    assert tx.bi_percent(0.3, 0) == {"en": f"30{NB}%", "es": f"30{NB}%"}


def test_percent_shortest_form_writes_a_parameter_as_the_case_states_it():
    assert tx.percent(0.12, None, lang="en") == f"12{NB}%"
    assert tx.percent(0.125, None, lang="es") == f"12,5{NB}%"
    assert tx.percent(0.3, None, lang="es") == f"30{NB}%"


def test_scientific_is_the_shells_exponent_form():
    assert tx.scientific(1e-300, lang="en") == "1E-300"
    assert tx.scientific(4.8e-5, lang="en") == "4.8E-5"
    assert tx.scientific(4.8e-5, lang="es") == "4,8E-5"
    assert tx.scientific(1.64e-16, 2, lang="en") == "1.6E-16"
    assert tx.scientific(1.64e-16, 3, lang="es") == "1,64E-16"
    assert tx.scientific(0, lang="en") == "0"
    assert tx.bi_scientific(2.5e-7) == {"en": "2.5E-7", "es": "2,5E-7"}
    with pytest.raises(ValueError):
        tx.scientific(float("nan"), lang="en")


# --- the finding title of the generic red-row finding (R5 A1.1 to A1.3, B9, E1) ------------------------------------------------

def _row(test_id: str, model: str | None, segment: str | None) -> dict:
    r = {k: None for k in TEST_RESULT_KEYS}
    r.update(test_id=test_id, model_id=model, segment=segment, light="red", p_value=0.001, statistic=1.5, h0="h0", alternative="",
             policy_version="riskvalidation-default 2026.10.1", n=100, n_events=10, inputs_hash="x", reference="ref", notes="", extras={})
    return r


def _models(ids):
    return [{"id": i, "short_title": {"en": f"Model {i}", "es": f"Modelo {i}"}} for i in ids]


def _title(n_models: int, n_rows: int | None = None, **kw) -> dict:
    ids = [f"m{k}" for k in range(n_models)]
    rows = [_row("pd.jeffreys", ids[k % n_models], f"g{k}") for k in range(n_rows or n_models)] if ids else [_row("pd.jeffreys", None, "g0")]
    (f,) = rf.red_findings("C01", rows, [], _models(ids), **kw)
    return f["title"]


def test_the_title_names_what_is_red_and_where_and_ends_with_a_full_stop():
    t = _title(2)
    assert t["en"] == "Jeffreys: red on 2 rows, for the models Model m0; Model m1."
    assert t["es"] == "Jeffreys: en rojo en 2 filas, para los modelos Modelo m0; Modelo m1."


def test_the_title_agrees_a_count_of_one_with_its_noun_in_both_languages():
    t = _title(1)
    assert t["en"] == "Jeffreys: red on 1 row, for the model Model m0."
    assert t["es"] == "Jeffreys: en rojo en 1 fila, para el modelo Modelo m0."


def test_the_title_names_no_process_and_nests_no_parentheses():
    for n in (0, 1, 2, 5):
        t = _title(n)
        for lang in ("en", "es"):
            assert "no other finding" not in t[lang] and "ningún otro" not in t[lang]
            assert "(" not in t[lang]
            assert t[lang].endswith(".") and not t[lang].endswith("..")


def test_the_title_with_no_named_model_says_the_rows_only():
    t = _title(0)
    assert t == {"en": "Jeffreys: red on 1 row.", "es": "Jeffreys: en rojo en 1 fila."}


def test_the_title_never_says_one_more_model_it_names_the_fourth():
    four = _title(4)
    assert four["en"] == "Jeffreys: red on 4 rows, for the models Model m0; Model m1; Model m2; Model m3."
    assert four["es"].endswith("Modelo m2; Modelo m3.")
    five = _title(5)
    assert five["en"] == "Jeffreys: red on 5 rows, for the models Model m0; Model m1; Model m2 and 2 more models."
    assert five["es"] == "Jeffreys: en rojo en 5 filas, para los modelos Modelo m0; Modelo m1; Modelo m2 y 2 modelos más."
    assert "1 more" not in four["en"] + five["en"]


def test_a_model_name_with_parentheses_does_not_nest_in_the_title():
    models = [{"id": "m0", "short_title": {"en": "Scorecard (WoE)", "es": "Tarjeta (WoE)"}}]
    (f,) = rf.red_findings("C01", [_row("pd.jeffreys", "m0", "g")], [], models)
    assert f["title"]["en"] == "Jeffreys: red on 1 row, for the model Scorecard (WoE)."


def test_a_planted_defect_title_names_the_dataset_and_says_the_defect_is_detected():
    t = _title(1, planted_defect=True)
    assert t["en"] == "Jeffreys: the planted defect is detected, red on 1 row of the dataset Model m0."
    assert t["es"] == "Jeffreys: se detecta el defecto plantado, en rojo en 1 fila del conjunto de datos Modelo m0."
    t2 = _title(2, planted_defect=True)
    assert t2["en"] == "Jeffreys: the planted defect is detected, red on 2 rows of the datasets Model m0; Model m1."


# --- the one form of a percent and of an exponent, in every producer module (rulings 1 and 2) ---------------------------------

#: markdown pages of ``docs/cases`` (English tables read in the repository, written by ``python .../page.py``), error messages and
#: the codebook units are not texts of a baked document
NOT_DOCUMENT_TEXT = ("page.py", "c04_page.py", "papers.py", "ngfs.py", "generator.py", "text.py",
                     "c22_studies.py")  # c22_studies holds the engine's own study texts ("5%") as keys; `_forms` writes both languages' reader form


def _producer_files():
    return [p for p in sorted(PIPELINE.rglob("*.py")) if p.name not in NOT_DOCUMENT_TEXT]


def _string_parts(path: Path):
    """Every string of a module (docstrings left out) with its line; an f-string is one text whose expressions are ``{}`` (or
    ``{spec}`` for a format spec), so what stands beside an expression is read."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    skip = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)) and node.body:
            first = node.body[0]
            if isinstance(first, ast.Expr) and isinstance(first.value, ast.Constant) and isinstance(first.value.value, str):
                skip.add(id(first.value))
        if isinstance(node, ast.JoinedStr):
            skip.update(id(c) for c in ast.walk(node) if c is not node)
        if isinstance(node, ast.Raise):  # an error message is the developer's text, not a baked document's
            skip.update(id(c) for c in ast.walk(node))
    for node in ast.walk(tree):
        if id(node) in skip:
            continue
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            yield node.lineno, node.value
        elif isinstance(node, ast.JoinedStr):
            parts = []
            for v in node.values:
                if isinstance(v, ast.Constant):
                    parts.append(str(v.value))
                else:
                    spec = "".join(s.value for s in v.format_spec.values if isinstance(s, ast.Constant)) if v.format_spec else ""
                    parts.append("{" + (":" + spec if spec else "") + "}")
            yield node.lineno, "".join(parts)


#: a percent written beside its number without the helper: "5%", "5 %" with a plain space, "{x}%", "{x:.1%}", the spec ".1%"
HAND_PERCENT = re.compile(r"[0-9]%(?![sdrxfeg(.\[{%])|[0-9] %|\}[  ]?%|\{[^}]*%\}|^\.[0-9]*%$|[0-9]%$")
HAND_EXPONENT = re.compile(r"[0-9]e-[0-9]|\{:\.[0-9]*[eE]\}|^\.[0-9]*[eE]$")
#: strings that are not a reader's text: a regex, a url, an id (a setting's id keeps its form) and the dataset's own value codes
#: of the HMDA debt-to-income bins ("<20%"), which the reader matches against the raw file, and the C18 capital formula that the contract
#: states as a constant
ALLOWED = re.compile(r"^(?:\(\?|\^|\\|%|https?://)|weight-decay|learning-rate|^OI >= 8% \+ c_DSIB|^[<>]?[0-9]+%(?:-<?[0-9]+%)?$")


def test_no_producer_writes_a_percent_by_hand():
    offenders = set()
    for path in _producer_files():
        for line, value in _string_parts(path):
            if not ALLOWED.search(value) and HAND_PERCENT.search(value):
                offenders.add(f"{path.relative_to(PIPELINE).as_posix()}:{line}: {value[:100]!r}")
    assert sorted(offenders) == [], "\n".join(sorted(offenders))


def test_no_producer_writes_an_exponent_by_hand_in_a_reader_text():
    offenders = set()
    for path in _producer_files():
        if path.name not in ("c04_transitions.py", "documents_more.py", "pch_sensitivity.py"):
            continue
        for line, value in _string_parts(path):
            if not ALLOWED.search(value) and HAND_EXPONENT.search(value):
                offenders.add(f"{path.relative_to(PIPELINE).as_posix()}:{line}: {value[:100]!r}")
    assert sorted(offenders) == [], "\n".join(sorted(offenders))


# --- the producer texts of the triage rows (written after their code: the red run of the helpers and the title is in the report) ---

def _source(rel: str) -> str:
    return (PIPELINE / rel).read_text(encoding="utf-8")


def test_a_pc_hazard_sensitivity_reason_groups_a_count_above_999_in_the_languages_form(monkeypatch):
    """BL-123: the Spanish reason of a setting that ran to the epoch cap wrote the English thousands comma."""
    from types import SimpleNamespace

    import numpy as np

    from pipeline.cases.c06 import neural
    from pipeline.cases.c06 import pch_sensitivity as pch

    monkeypatch.setattr(neural, "MAX_EPOCHS", 1500)
    model = SimpleNamespace(rates=np.array([0.1]), epochs=1500, best_epoch=1234)
    status, reason = pch.fit_status(model)
    assert status == "not_converged"
    assert "cap of 1,500 epochs" in reason["en"] and "best epoch 1,234" in reason["en"]
    assert "tope de 1.500 épocas" in reason["es"] and "mejor época 1.234" in reason["es"]
    assert "1,500" not in reason["es"] and "1,234" not in reason["es"]


def test_the_transition_p_value_uses_the_shells_exponent_form_in_both_languages():
    from pipeline.cases import c04_transitions as t

    assert t._p(0.0) == "p < 1E-300"
    assert t._p(0.0, "es") == "p < 1E-300"
    assert t._p(4.8e-5) == "p = 4.8E-5"
    assert t._p(4.8e-5, "es") == "p = 4,8E-5"
    assert t._pct(0.05, 0) == (f"5{NB}%", f"5{NB}%")
    assert t._signed_pct(-0.34, 0, "en") == f"-34{NB}%" and t._signed_pct(0.12, 0, "es") == f"+12{NB}%"


def test_the_c22_banner_states_how_each_study_was_measured_from_the_rows():
    """Ruling 13: exact families say exact, simulated ones give their own number of replications, no single count for all."""
    from pipeline.cases import c22_validator as v

    sim4 = [{"n_rep": 4000, "exact": None}] * 3
    assert v._measured(sim4, "en") == "in 4,000 repetitions"
    assert v._measured(sim4, "es") == "en 4.000 repeticiones"
    mixed = [{"n_rep": 4000, "exact": None}, {"n_rep": 2000, "exact": None}, {"n_rep": 4000, "exact": {"p<0.05": 0.05}}]
    assert v._measured(mixed, "en") == "exactly for 1 of 3 studies and in 2,000 and 4,000 repetitions by study"
    assert v._measured(mixed, "es") == "de forma exacta en 1 de 3 estudios y en 2.000 y 4.000 repeticiones según el estudio"
    assert v._measured([{"n_rep": 7, "exact": {"a": 1}}], "en") == "exactly for 1 of 1 studies"


def test_the_order_reading_reads_its_replications_from_the_cells():
    from pipeline.cases import c22_validator as v

    cell = {"rate": 0.0605, "wilson_low": 0.054, "wilson_high": 0.068}
    en = v._order_reading(cell, cell, "en", 3000, 12000)
    es = v._order_reading(cell, cell, "es", 3000, 12000)
    assert "in 3,000 repetitions" in en and "over 12,000 repetitions" in en
    assert "en 3.000 repeticiones" in es and "y en 12.000 repeticiones" in es
    assert "4,000" not in en and "4.000" not in es


def test_the_miscalibration_scenarios_write_the_true_rate_with_the_helper():
    from pipeline.cases import c22_validator as v

    s = v.miscalibration_scenarios(1.5)
    assert s["portfolio"]["en"].endswith(f"true 3{NB}%") and s["portfolio"]["es"].endswith(f"verdadera 3{NB}%")
    assert s["years"]["es"].endswith(f"verdadera 4,5{NB}%")


def test_the_c11_hyper_parameter_block_carries_no_unit_text_for_a_dimensionless_value():
    """Capture pass 1.01.001: the card read "0.02 1"."""
    from pipeline.cases.c11 import documents as d
    from pipeline.cases.c11.forecast import Hyper

    block = d.hyper_block(Hyper())
    units = {r["name"]: r["unit"] for r in block["others"]} if "others" in block else {r["name"]: r["unit"] for r in block["nn"]}
    assert units["nn_learning_rate"] == "" and units["nn_weight_decay"] == ""
    assert units["nn_epochs"] == "epochs"


def test_the_reader_texts_of_the_deferred_rows_are_in_the_producers_sources():
    c02 = _source("cases/c02/conventions.py")
    assert "(dossier 06 C.7 l.1016-1018 gives no value)" in c02 and "(UNVERIFIED, dossier 08 l.855-856)" in c02  # A7
    assert "(06 C.7 l.1016-1018" not in _source("cases/c20/conv.py")
    assert "Estrés inverso" in _source("cases/c18/bake.py") and "Tensión inversa" not in _source("cases/c18/bake.py")  # P4
    assert "L1 Discrete-time hazard" in _source("cases/c06/build.py") and '"L1 Hazard"' not in _source("cases/c06/build.py")  # B43
    assert "3-month Treasury zero rate" in _source("cases/c12/calibration.py")  # D02
    assert "propagating the TTC portfolio one year" in _source("cases/c04_published.py")  # A8
    assert "z_0.999" not in _source("cases/c18/models.py") and "sqrt(250)" not in _source("cases/c18/models.py")  # E08
    assert "AUC de desarrollo estimada" not in _source("cases/c22_validator.py")  # E12
    assert "{ex['page']}" not in _source("cases/c22_validator.py")  # P07
    assert "Do market VaR and expected shortfall models pass their backtests?" in _source("cases/c11/_case.py")  # ruling 9
    assert "'rung_id': 'L1-dth'" in _source("cases/c06/variant.py").replace('"', "'")  # B46


def test_every_committed_c06_document_names_the_rung_of_its_lifetime_backtest():
    """B46 on the documents of the re-bake of 1.02.000: the member is optional in the schema (c06-outputs 3.1.0) and every committed
    reporting date carries it, a rung of its own ladder."""
    import json

    documents = sorted((ROOT / "data" / "derived" / "C06").glob("rd-*.json"))
    assert len(documents) == 6
    for path in documents:
        doc = json.loads(path.read_text(encoding="utf-8"))
        rung = doc["outputs"]["lifetime_backtest"].get("rung_id")
        assert rung == "L1-dth", (path.name, rung)
        assert rung in {m["id"] for m in doc["model"]}, path.name


def test_c02_files_are_named_with_a_plural_that_agrees():
    src = _source("cases/c02/bake.py")
    assert "year{'s' if n > 1 else ''}" in src and "año{'s' if n > 1 else ''}" in src  # P3: "1 año", "5 años"


def test_the_c18_aggregation_variant_states_its_two_uncomputed_impacts_missing_with_a_reason():
    src = _source("cases/c18/documents_more.py")
    block = src[src.index("impact = {"):src.index("band = {")]
    assert block.count('"value": None') == 3  # cet1_ratio_end_stress, oi_headroom_min and p2g_proxy: no placeholder number
    assert "Not computed in this variant: it runs the baseline aggregation" in block and "No se calculó en esta variante" in block


def test_the_c16_texts_name_the_call_report_with_its_gloss_and_no_calque():
    text = "".join(_source(f"cases/c16/{n}.py") for n in ("assumptions", "document", "variant", "models", "reverse"))
    assert "reporte de llamada" not in text
    assert text.count("Call Report (informe consolidado de situación y resultados)") >= 2 and "Call Report de la FDIC (informe consolidado" in text


def test_no_producer_writes_periodo_and_the_guard_holds_the_rejected_forms():
    for path in _producer_files():
        for _, value in _string_parts(path):
            assert not re.search(r"\b[Pp]eriodos?\b|caja de vidrio", value), (path.name, value[:80])
    words = (ROOT / "scripts" / "check_spanish_words.txt").read_text(encoding="utf-8").splitlines()
    assert "periodo período" in words and any(w.startswith("!vidrio ") for w in words)  # rulings 14


def test_c17_writes_a_money_amount_as_the_number_and_then_the_currency_code():
    for rel in ("cases/c17/documents.py", "cases/c17/bake.py"):
        assert not re.search(r"\bEUR [0-9]", _source(rel)), rel
    for rel in ("c17/models.schema.json", "c17/variant-tail-index.schema.json"):
        assert not re.search(r"\bEUR [0-9]", (ROOT / "docs" / "contracts" / "schemas" / rel).read_text(encoding="utf-8")), rel


# --- E13-R-b: the Demler note carries its own Spanish (R4 P11) and the 12-month margin has the norm's words (ruling 11) ---------

DEMLER_QUOTE = "the significance level for the F-test is close to the nominal 0.05 level, whereas it is 0.001 for the DeLong test"
DEMLER_QUOTE_ES = ("el nivel de significación de la prueba F está cerca del nivel nominal de 0,05, mientras que para la prueba de DeLong "
                   "es de 0,001")


def test_the_demler_quotation_is_the_published_words_and_its_english_note_is_unchanged():
    from pipeline.cases import c22_validator as v

    assert v.DEMLER["quote"] == DEMLER_QUOTE  # a published record: not a character changes
    assert v.DEMLER_NOTE["en"] == f'Quoted: "{DEMLER_QUOTE}".'


def test_the_demler_note_carries_the_quotation_verbatim_then_its_spanish_rendering_once():
    from pipeline.cases import c22_validator as v

    es = v.DEMLER_NOTE["es"]
    assert es == f'Cita: "{DEMLER_QUOTE}" (en español: «{DEMLER_QUOTE_ES}»).'
    assert es.count("en español") == 1 and es.count(DEMLER_QUOTE) == 1


def test_the_frontend_has_no_table_of_quotation_renderings_left_for_the_demler_quotation():
    bi = (ROOT / "frontend" / "src" / "content" / "bi.tsx").read_text(encoding="utf-8")
    assert "QUOTE_ES" not in bi and "el nivel de significación de la prueba F" not in bi


def test_a_spanish_text_under_the_chilean_regime_writes_the_margin_with_the_cmf_norms_words():
    norm = "margen neto de intereses y reajustes"  # RAN 21-13 Annex 1, dossier 03 F.2
    from pipeline.cases import c18
    from pipeline.cases.c18 import documents, nii

    assert norm in c18.DEPENDS_REASONS["C15/long-uf.json"]["es"]
    assert norm in documents.NON_CREDIT_BASIS["es"]
    assert norm in nii.rate_statement("Prime rate", "prime_rate")["es"]
    for rel in ("cases/c18/__init__.py", "cases/c18/documents.py", "cases/c18/nii.py"):
        for _, value in _string_parts(PIPELINE / rel):
            assert not re.search(r"margen (financiero|neto de intereses)(?! y reajustes)|margen de doce meses", value), (rel, value[:90])



def test_every_producer_module_that_uses_the_text_helpers_imports_them():
    """The first unit wrote ``tx.percent`` in ``c18/documents.py`` and in ``c15/book.py`` without importing ``tx``: those documents could
    not be built (a NameError at the first bake; the tests of C18 found one, the linter the other). Every module of the pipeline that
    reads the name binds it."""
    offenders = []
    for path in sorted(PIPELINE.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        uses = any(isinstance(n, ast.Name) and n.id == "tx" and isinstance(n.ctx, ast.Load) for n in ast.walk(tree))
        binds = (any(isinstance(n, (ast.ImportFrom, ast.Import)) and any((a.asname or a.name) == "tx" for a in n.names) for n in ast.walk(tree))
                 or any(isinstance(n, ast.Name) and n.id == "tx" and isinstance(n.ctx, ast.Store) for n in ast.walk(tree))
                 or any(isinstance(n, ast.arg) and n.arg == "tx" for n in ast.walk(tree)))
        if uses and not binds:
            offenders.append(path.relative_to(PIPELINE).as_posix())
    assert offenders == []


def test_the_c18_internal_capital_formula_is_the_contracts_constant_not_a_reader_text():
    """The codemod of the first unit moved the ``8%`` of the formula to the no-break form, but the contract states the formula as a
    constant (``variant-scenario.schema.json``, ``internal_capital_target.formula``): a producer that writes another string fails the
    bake's schema check, so the formula keeps the contract's characters."""
    import json

    schema = json.loads((ROOT / "docs" / "contracts" / "schemas" / "c18" / "variant-scenario.schema.json").read_text(encoding="utf-8"))
    consts = set(re.findall(r'"const": "(OI >= 8[^"]*)"', json.dumps(schema)))
    assert len(consts) == 1
    assert next(iter(consts)) in _source("cases/c18/capital.py")
