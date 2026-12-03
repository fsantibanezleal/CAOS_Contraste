"""The notebooks layer and the README by areas (unit U17-A; CAOS_MANAGE conventions/product-notebooks.md).

The gates of docs/design/features/notebooks/ (NB-001 to NB-019) and docs/design/features/repository/ (RP-001 to RP-005).
The checks themselves are the template's scripts, adopted byte for byte (scripts/check_notebooks.py,
scripts/run_notebooks.py, scripts/check_readme_areas.py); these tests run them on the repository and, for every
requirement, plant a defect in a copy of the committed set and expect the real check to name it. The copy lives in
pytest's temporary folder; the repository is never written.

BS claims (U17 decision N8): a claim enters the SDD's section with the topic unit whose level 4 notebook demonstrates it, so
the section says 'None claimed.' until the first one lands. ``CLAIMS`` lists the claims the SDD states; a topic unit adds its
claim there and in the SDD together, and the tests hold every listed claim to its evidence and to its level 4 notebooks.
``PENDING_CLAIMS`` stays empty: no claim is stated before its demonstration exists.
"""
from __future__ import annotations

import hashlib
import os
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
LANGS = ("en", "es")
TOPIC_01 = "01-getting-started"
CLAIMS: frozenset[str] = frozenset({"BS-1", "BS-2", "BS-3", "BS-4", "BS-5", "BS-6", "BS-7", "BS-8", "BS-9", "BS-10", "BS-11", "BS-12", "BS-13", "BS-14", "BS-15", "BS-16"})  # the BS- claims the SDD states (decision N8: each enters with its level 4 notebook)
PENDING_CLAIMS: frozenset[str] = frozenset()
# the PyPI pin of the notebooks, read from notebooks/requirements.txt; the engine release tag is the same number, zero-padded (X.XX.XXX)
ENGINE_PIN = re.search(r"(?m)^riskvalidation==(\d+\.\d+\.\d+)$", (Path(__file__).resolve().parents[1] / "notebooks" / "requirements.txt").read_text(encoding="utf-8")).group(1)
ENGINE_TAG = "v%d.%02d.%03d" % tuple(int(part) for part in ENGINE_PIN.split("."))
ENGINE_RELEASE = f"https://pypi.org/project/riskvalidation/{ENGINE_PIN}/"  # the README Packages row links the PyPI release

# sha256 of the three adopted scripts at the template release 0.10 (git show of scripts/<name> at its tag)
# the sha256 of the scripts at template 0.15.006 (run_notebooks.py moved to 0.15.014: the work tree holds manuscripts/; check_notebooks.py: prose `<` that starts no tag is text; run_notebooks.py: the external
# role environment; check_readme_areas.py unchanged since v0.11.000)
ADOPTED = {
    "check_notebooks.py": "397d5d3acdf036e359183234775941bc4b62dbfdeb48ba87d953362be0f3bf85",
    "run_notebooks.py": "6c1645500aae827f6677a94f496933de65a61eb5aa92235b1590addff7ea29dc",
    "check_readme_areas.py": "1eb76a810d13aeebf12809a69490e8e1cac4cdf6f51516e0568e9d2c717e96e2",
}


def _load(name: str):
    spec = importlib.util.spec_from_file_location(f"u17a_{name}", SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


NOTEBOOKS = _load("check_notebooks")
AREAS = _load("check_readme_areas")


# ---- helpers -------------------------------------------------------------------------------------------------------


def uncovered(finding: str) -> bool:
    """A finding that only says a pending claim has no level 4 notebook yet."""
    return any(f"beyond: the SDD claim {c} is covered by no level 4 notebook" in finding for c in PENDING_CLAIMS)


def findings_of(root: Path) -> list[str]:
    return [f for f in NOTEBOOKS.findings_of(root) if not uncovered(f)]


def kind(findings: list[str], word: str) -> list[str]:
    return [f for f in findings if f": {word}:" in f]


def read_nb(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_nb(path: Path, nb: dict) -> None:
    path.write_text(json.dumps(nb, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def notebooks(root: Path, lang: str = "en") -> list[Path]:
    return sorted((root / "notebooks" / lang).glob("*/*.ipynb"))


def copy_set(dest: Path) -> Path:
    """A copy of what the static checks read: the notebooks, the SDD, the README, the workflows, the data the notebooks
    declare and the pipeline's engine modules."""
    shutil.copytree(ROOT / "notebooks", dest / "notebooks")
    shutil.copytree(ROOT / ".github", dest / ".github")
    (dest / "docs" / "design").mkdir(parents=True)
    shutil.copy(ROOT / "docs" / "design" / "SDD.md", dest / "docs" / "design" / "SDD.md")
    shutil.copy(ROOT / "README.md", dest / "README.md")
    # the method declarations the notebook bar counts method cells by (template 0.12.000)
    shutil.copy(ROOT / "product.json", dest / "product.json")
    for path in sorted((ROOT / "data-pipeline").glob("**/model/*.py")):
        target = dest / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(path, target)
    for path in notebooks(dest, "en"):
        for data in read_nb(path)["metadata"]["caos"]["data"]:
            target = dest / data
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / data, target)
    return dest


@pytest.fixture()
def repo(tmp_path: Path) -> Path:
    copy = copy_set(tmp_path / "copy")
    assert findings_of(copy) == [], "the control copy must pass before anything is planted"
    return copy


def code_cells(nb: dict) -> list[dict]:
    return [c for c in nb["cells"] if c["cell_type"] == "code"]


def markdown_cells(nb: dict) -> list[dict]:
    return [c for c in nb["cells"] if c["cell_type"] == "markdown"]


def edit_both(root: Path, name: str, mutate) -> None:
    """Apply one change to a notebook in both trees (a change the mirror must not see)."""
    for lang in LANGS:
        for path in (root / "notebooks" / lang).glob(f"*/{name}"):
            nb = read_nb(path)
            mutate(nb)
            write_nb(path, nb)


def claim_blocks(sdd: str) -> dict[str, str]:
    """The text of each claim of the SDD section 'Beyond the state of the art', keyed by its identifier."""
    lines = sdd.splitlines()
    start = next(i for i, ln in enumerate(lines) if re.match(r"^##\s+Beyond the state of the art\s*$", ln))
    end = next((i for i in range(start + 1, len(lines)) if re.match(r"^##\s+(?!#)", lines[i])), len(lines))
    blocks: dict[str, list[str]] = {}
    current = None
    for ln in lines[start + 1:end]:
        m = re.match(r"^- \*\*(BS-\d+)\*\*", ln)
        if m:
            current = m[1]
            blocks[current] = [ln]
        elif current and (ln.startswith(" ") or not ln.strip()):
            blocks[current].append(ln)
        elif ln.startswith("#"):
            current = None
    return {k: "\n".join(v) for k, v in blocks.items()}


def evidence_gaps(sdd: str) -> list[str]:
    """Claims without a committed evidence path, and evidence paths that do not exist (relative to the repository)."""
    out = []
    for claim, text in claim_blocks(sdd).items():
        paths = [p for p in re.findall(r"`([^`\s]+/[^`\s]*)`", text) if not p.startswith("http")]
        if not paths:
            out.append(f"{claim}: names no committed evidence path")
        out += [f"{claim}: {p} does not exist" for p in paths if not (ROOT / p).exists()]
    return out


FORBIDDEN = re.compile(r"CONTRASTE_DATA|CONTRASTE_MODELS|\.write_text\(|\.write_bytes\(|open\([^)]*['\"][wa]b?['\"]|to_json\(|json\.dump\(")


def touches_the_data_root_or_writes(source: str) -> bool:
    """A code cell that needs the data root (a notebook reads committed files only) or writes a file."""
    return bool(FORBIDDEN.search(source))


def recomputes_without_the_baked_version(source: str) -> bool:
    """A notebook that reads the test rows of a committed artifact (a file of data/derived) and never prints the engine version
    that baked them."""
    return '["tests"]' in source and "derived" in source and "riskvalidation_version" not in source


def run_checker(script: str, root: Path) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / script), str(root)], capture_output=True, text=True, check=False)


# ---- NB gates: the committed set --------------------------------------------------------------------------------------


def test_the_notebooks_layout_is_complete():
    found = findings_of(ROOT)
    assert kind(found, "layout") == []
    for name in ("README.md", "requirements.txt", "en/README.md", "es/README.md"):
        assert (ROOT / "notebooks" / name).read_text(encoding="utf-8").strip(), name


def test_the_two_trees_mirror_each_other():
    en = {p.relative_to(ROOT / "notebooks" / "en").as_posix() for p in (ROOT / "notebooks" / "en").rglob("*")}
    es = {p.relative_to(ROOT / "notebooks" / "es").as_posix() for p in (ROOT / "notebooks" / "es").rglob("*")}
    assert en == es and kind(findings_of(ROOT), "mirror") == []


def test_topics_and_notebooks_are_numbered_without_gaps():
    assert kind(findings_of(ROOT), "numbering") == []


def test_levels_never_decrease_and_every_topic_has_levels_one_and_two():
    by_topic: dict[str, list[int]] = {}
    for path in notebooks(ROOT):
        by_topic.setdefault(path.parent.name, []).append(read_nb(path)["metadata"]["caos"]["level"])
    for topic, levels in by_topic.items():  # the order is held inside a topic: every topic starts again at level 1
        assert levels == sorted(levels) and {1, 2} <= set(levels), topic
    assert kind(findings_of(ROOT), "levels") == []


def test_every_index_row_gives_its_reason_and_lists_every_notebook():
    assert kind(findings_of(ROOT), "index") == [] and kind(findings_of(ROOT), "levels") == []
    for lang, marker in (("en", "No level 3:"), ("es", "Sin nivel 3:")):
        index = (ROOT / "notebooks" / lang / "README.md").read_text(encoding="utf-8")
        row = next(ln for ln in index.splitlines() if TOPIC_01 in ln and marker in ln)
        assert len(row.split(marker, 1)[1].split()) >= 4
        for path in notebooks(ROOT, lang):
            assert path.name in index


def test_every_sdd_claim_is_covered_by_a_level_four_notebook_or_is_pending():
    claims, problem = NOTEBOOKS.sdd_claims(ROOT)
    assert problem is None and claims == CLAIMS
    for lang in LANGS:
        covered = set()
        for path in notebooks(ROOT, lang):
            caos = read_nb(path)["metadata"]["caos"]
            if caos["level"] == 4:
                covered |= set(caos["beyond"])
        assert claims - covered == PENDING_CLAIMS & claims, f"{lang}: a claim is neither covered nor pending"
    assert [f for f in NOTEBOOKS.findings_of(ROOT) if "beyond" in f and not uncovered(f)] == []


def test_every_sdd_claim_names_its_committed_evidence():
    sdd = (ROOT / "docs" / "design" / "SDD.md").read_text(encoding="utf-8")
    assert sorted(claim_blocks(sdd)) == sorted(CLAIMS)
    assert evidence_gaps(sdd) == []


def test_every_notebook_has_the_anatomy_of_its_level():
    found = findings_of(ROOT)
    assert kind(found, "anatomy") == []
    for lang in LANGS:
        for path in notebooks(ROOT, lang):
            nb = read_nb(path)
            assert nb["cells"][0]["cell_type"] == "markdown"
            sections = [ln for c in markdown_cells(nb) for ln in "".join(c["source"]).splitlines() if ln.startswith("## ")]
            level = nb["metadata"]["caos"]["level"]
            assert len(sections) == 7 + (level >= 3) + (level == 4), (path.name, sections)  # level 3 adds the state of the art, level 4 what goes beyond it


def test_the_metadata_agrees_with_the_tree_the_pins_and_the_repository():
    assert kind(findings_of(ROOT), "metadata") == []
    pins = NOTEBOOKS.read_pins(ROOT)
    assert f"riskvalidation=={ENGINE_PIN}" in pins
    for lang in LANGS:
        for path in notebooks(ROOT, lang):
            caos = read_nb(path)["metadata"]["caos"]
            assert caos["language"] == lang and caos["topic"] == path.parent.name
            assert set(caos["packages"]) <= pins and all((ROOT / d).is_file() for d in caos["data"])


def test_the_committed_outputs_are_clean_and_in_order():
    found = findings_of(ROOT)
    for word in ("execution", "output", "path", "secret", "size"):
        assert kind(found, word) == [], word
    for path in notebooks(ROOT) + notebooks(ROOT, "es"):
        counts = [c["execution_count"] for c in code_cells(read_nb(path))]
        assert counts == list(range(1, len(counts) + 1)), path.name


NUMBER = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def stream_text(cell: dict) -> str:
    return "".join("".join(o["text"]) for o in cell["outputs"] if o["output_type"] == "stream")


SPANISH_DECIMAL = re.compile(r"(?<![\d,])(\d+),(?=\d+%)")  # "2,5%" of a label; the grouping commas of {:,} and "[0,2)" stay
SPANISH_THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+")
SPANISH_NUMBER = re.compile(r"-?\d+,\d+(?:\.\d+)?(?:[eE][-+]?\d+)?|-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?")


def numeric_tokens(cell: dict, lang: str = "en") -> list[str]:
    """The numbers a code cell printed, in order: what the two trees must share (their text is in their own language).

    Since the producers write the numbers of their texts as the shell does (fee234b, U16-P1a), a Spanish label carries
    "2,5%" where the English one has "2.5%": the decimal comma before a percent is read back to the point, so the number is still compared."""
    text = stream_text(cell)
    if lang != "es":
        return NUMBER.findall(text)
    # a comma between digits stays one token ("0,0694"): same_numbers reads it as a decimal comma or as the English pair
    return SPANISH_NUMBER.findall(SPANISH_DECIMAL.sub(r"\1.", text))


def same_numbers(english: list[str], spanish: list[str]) -> bool:
    """Equal token by token, with the differences of a Spanish label: the thousands point ("1.500 dias" for "1500 days"), a
    token of the form 1.500 or 12.345.678 whose digits are the English token's; and the decimal comma ("0,0694" for "0.0694"),
    a token with a comma between digits that is the English decimal, or the English pair of integers when both trees print
    the same comma (Python's {:,} grouping, an interval such as [0,2))."""
    i = j = 0
    while i < len(english) and j < len(spanish):
        e, s = english[i], spanish[j]
        if e == s or (SPANISH_THOUSANDS.fullmatch(s) is not None and e == s.replace(".", "")):
            i, j = i + 1, j + 1
            continue
        if "," in s:
            left, right = s.split(",", 1)
            if e == f"{left}.{right}":
                i, j = i + 1, j + 1
                continue
            if e == left and i + 1 < len(english) and english[i + 1] == right:
                i, j = i + 2, j + 1
                continue
        return False
    return i == len(english) and j == len(spanish)


def test_a_spanish_notebook_has_the_cells_and_the_numbers_the_english_one_has():
    assert kind(findings_of(ROOT), "mirror") == []
    for en in notebooks(ROOT):
        es = ROOT / "notebooks" / "es" / en.parent.name / en.name
        a, b = read_nb(en), read_nb(es)
        assert [c["cell_type"] for c in a["cells"]] == [c["cell_type"] for c in b["cells"]]
        a_cells, b_cells = code_cells(a), code_cells(b)
        assert len(a_cells) == len(b_cells)
        for i, (x, y) in enumerate(zip(a_cells, b_cells), 1):
            assert [o["output_type"] for o in x["outputs"]] == [o["output_type"] for o in y["outputs"]], f"{en.name}: code cell {i}"
            assert same_numbers(numeric_tokens(x), numeric_tokens(y, "es")), f"{en.name}: code cell {i}: the printed numbers of the two trees differ"


def test_adversarial_the_spanish_number_reading_allows_only_the_thousands_point_and_the_decimal_comma():
    cell = {"outputs": [{"output_type": "stream", "text": ["a (1500 days at 2.5%) 0.058\n"]}]}
    es_cell = {"outputs": [{"output_type": "stream", "text": ["a (1.500 dias al 2,5%) 0.058\n"]}]}
    assert same_numbers(numeric_tokens(cell), numeric_tokens(es_cell, "es"))
    for wrong in ("a (1.501 dias al 2,5%) 0.058\n", "a (1.500 dias al 2,6%) 0.058\n", "a (1.500 dias al 2,5%) 0.059\n", "a (1.500 dias al 2,5%)\n"):
        assert not same_numbers(numeric_tokens(cell), numeric_tokens({"outputs": [{"output_type": "stream", "text": [wrong]}]}, "es")), wrong


def test_adversarial_a_spanish_decimal_comma_reads_as_the_english_decimal_and_a_shared_comma_stays_a_pair():
    cell = {"outputs": [{"output_type": "stream", "text": ["rates (1y 0.0694, 2y 0.0526) on [0,2) of 5,910 rows, 26,943.01 EUR\n"]}]}
    es_cell = {"outputs": [{"output_type": "stream", "text": ["tasas (1 año 0,0694, 2 años 0,0526) en [0,2) de 5,910 filas, 26,943.01 EUR\n"]}]}
    assert same_numbers(numeric_tokens(cell), numeric_tokens(es_cell, "es"))
    for wrong in ("tasas (1 año 0,0695, 2 años 0,0526) en [0,2) de 5,910 filas, 26,943.01 EUR\n",
                  "tasas (1 año 0,0694, 2 años 0,0526) en [0,3) de 5,910 filas, 26,943.01 EUR\n",
                  "tasas (1 año 0,0694) en [0,2) de 5,910 filas, 26,943.01 EUR\n"):
        assert not same_numbers(numeric_tokens(cell), numeric_tokens({"outputs": [{"output_type": "stream", "text": [wrong]}]}, "es")), wrong


# English labels the English notebooks print (the set the notebook-bar rewrite of 0.12.000 still prints); a Spanish notebook prints none of them (conventions/product-notebooks.md:
# each notebook is written in its tree's language: prose, comments, labels and printed text)
ENGLISH_LABELS = (
    "registered tests", "default case", "held-out cards", "test rows", "mean PD of the scorecard", "standard error",
    "95% interval", "expected defaults", "Brier score", "tests with a threshold", "worst light", "thresholds by kind",
    "same label", "obligors:", "truth status", "installed riskvalidation", "ignored columns", "first upper bounds", "grades:",
    "defaults:", "light:", "policy:", "50 cards", "9000 cards", "mean PD", "counts:", "expected by the PDs",
)


def literals(source: str) -> str:
    """The text inside the quotes of a code cell: where a label lives (an identifier such as `run.results` is not a label)."""
    return "\n".join(re.findall(r"\"[^\"\n]*\"|'[^'\n]*'", source))


def test_the_english_labels_list_is_not_vacuous_the_english_notebooks_print_it():
    text = "\n".join(stream_text(c) + literals("".join(c["source"])) for p in notebooks(ROOT) for c in code_cells(read_nb(p)))
    assert [label for label in ENGLISH_LABELS if label not in text] == []


def test_a_spanish_notebook_prints_spanish_labels_and_reads_the_spanish_fields():
    for path in notebooks(ROOT, "es"):
        for i, cell in enumerate(code_cells(read_nb(path)), 1):
            seen = [label for label in ENGLISH_LABELS if label in stream_text(cell) or label in literals("".join(cell["source"]))]
            assert seen == [], f"{path.name}: code cell {i} prints English labels {seen}"
            source = "".join(cell["source"])
            # a bilingual field is read in the tree's language; the English one may only be shown beside the Spanish one
            assert '["en"]' not in source or '["es"]' in source, f"{path.name}: code cell {i} reads the English field of a bilingual document"


def test_a_notebook_never_installs_and_never_needs_the_data_root_or_writes_the_repository():
    assert kind(findings_of(ROOT), "anatomy") == []
    for lang in LANGS:
        for path in notebooks(ROOT, lang):
            nb = read_nb(path)
            for cell in code_cells(nb):
                assert not touches_the_data_root_or_writes("".join(cell["source"])), path.name
            text = "\n".join("".join(c["source"]) for c in markdown_cells(nb))
            assert "pip install -r notebooks/requirements.txt" in text


def test_every_code_cell_is_explained_and_commented():
    for lang in LANGS:
        for path in notebooks(ROOT, lang):
            previous = None
            for cell in read_nb(path)["cells"]:
                if cell["cell_type"] == "code":
                    assert previous == "markdown", f"{path.name}: a code cell with no explanation before it"
                    assert any(ln.lstrip().startswith("#") for ln in cell["source"]), f"{path.name}: a code cell with no comment"
                previous = cell["cell_type"]


def test_every_source_a_notebook_cites_is_listed_in_the_sdd_and_in_its_references():
    assert kind(findings_of(ROOT), "sources") == []
    for lang in LANGS:
        for path in notebooks(ROOT, lang):
            caos = read_nb(path)["metadata"]["caos"]
            assert caos["sources"] and all(s.startswith("https://") for s in caos["sources"])


def test_the_notebook_pins_are_exact_and_the_sdd_technology_table_holds_them():
    assert kind(findings_of(ROOT), "pins") == []
    sdd = (ROOT / "docs" / "design" / "SDD.md").read_text(encoding="utf-8")
    rows = {}
    for line in sdd.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 3:
            rows[cells[1]] = cells[2]
    # the pipeline pins riskvalidation by its release tag (SDD row) and the notebooks by the same release on PyPI
    for line in NOTEBOOKS.requirement_lines(ROOT):
        name, version = line.split("==")
        if name == "riskvalidation":
            assert name in rows
        else:
            assert rows.get(name) == version, f"{name} {version} is not a row of the SDD technology table"


def test_the_ci_runs_the_static_checks_and_never_the_notebooks():
    assert kind(findings_of(ROOT), "ci") == []
    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    assert "python scripts/check_notebooks.py" in ci and "python scripts/check_readme_areas.py" in ci
    assert all("run_notebooks" not in p.read_text(encoding="utf-8") for p in (ROOT / ".github" / "workflows").glob("*.y*ml"))


def test_the_adopted_scripts_are_the_template_scripts_byte_for_byte():
    for name, digest in ADOPTED.items():
        data = (SCRIPTS / name).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(data).hexdigest() == digest, f"{name} differs from the adopted template release (.template-version)"


@pytest.mark.skipif(not (ROOT / ".venv-notebooks").exists(), reason="the notebook environment .venv-notebooks is a local release gate (ADR-0074)")
def test_every_notebook_runs_top_to_bottom_in_a_fresh_kernel(tmp_path):
    # template 0.11.000: --check names its temp root (--tmp, else CAOS_TEMP_ROOT) and never falls back to the system temp.
    # One runner call per notebook on a pool of workers: the 232 notebooks in one call ran past this test's 2 h budget on a loaded
    # workstation (the 1.00.000 release run, 2026-11-11). Each call has its own short temp folder (the runner copies the repository's
    # sandbox folders under it, and Windows paths stop at 260 characters).
    books = [path for lang in LANGS for path in notebooks(ROOT, lang)]
    assert len(books) >= 2 * 116, f"{len(books)} notebooks found"
    workers = max(2, min(8, (os.cpu_count() or 4) // 2))

    def run(item: tuple[int, Path]) -> tuple[Path, subprocess.CompletedProcess]:
        i, path = item
        tmp = tmp_path / f"n{i}"
        tmp.mkdir()
        done = subprocess.run([sys.executable, str(SCRIPTS / "run_notebooks.py"), "--check", "--tmp", str(tmp), "--only", path.relative_to(ROOT).as_posix()],
                              capture_output=True, text=True, check=False, cwd=ROOT, timeout=1800)
        return path, done

    with ThreadPoolExecutor(max_workers=workers) as pool:
        results = list(pool.map(run, enumerate(books)))
    # The runner inherits this suite's thread pin (OPENBLAS, OMP and MKL at 4, tests/conftest.py, D16-18), so a notebook whose printed
    # figures depend on the number of threads the linear algebra uses fails here even when it matches on its writer's machine: notebook
    # 12/02 printed a rounding gap of 1.8e-16 (3.6e-16 under the pin) until 1.00.001, and now prints the gap against its tolerance.
    failed = [(path, done) for path, done in results if done.returncode != 0 or "nothing written" not in done.stdout]
    assert not failed, "\n\n".join(f"{path.relative_to(ROOT).as_posix()}: exit {done.returncode}\n{(done.stdout + done.stderr)[-1500:]}" for path, done in failed[:5])


def test_a_notebook_that_reads_test_rows_prints_the_engine_version_that_baked_them():
    for lang in LANGS:
        for path in notebooks(ROOT, lang):
            source = "\n".join("".join(c["source"]) for c in code_cells(read_nb(path)))
            assert not recomputes_without_the_baked_version(source), path.name


# the fifth, from a licensed source to a committed document, joined on 2026-11-07; the sixth and seventh, the unit gate and the
# methods compared on one protocol, with release 1.01.000
TOPIC_01_PLAN = [1, 1, 1, 2, 2, 2, 2]


def topic_one_plan_findings(root: Path) -> list[str]:
    """What topic 01 lacks of its plan, per language: the levels in reading order and the numbers 01 to 07."""
    out = []
    for lang in LANGS:
        got = [p for p in notebooks(root, lang) if p.parent.name == TOPIC_01]
        levels = [read_nb(p)["metadata"]["caos"]["level"] for p in got]
        if levels != TOPIC_01_PLAN:
            out.append(f"{lang}: levels {levels}, the plan is {TOPIC_01_PLAN}")
        numbers = [p.name[:2] for p in got]
        if numbers != [f"{i:02d}" for i in range(1, len(TOPIC_01_PLAN) + 1)]:
            out.append(f"{lang}: numbers {numbers}")
    return out


def test_topic_one_has_its_seven_notebooks_in_both_languages():
    assert topic_one_plan_findings(ROOT) == []


# ---- NB adversarial: a defect planted in a copy of the committed set --------------------------------------------------


def test_adversarial_a_missing_spanish_index_is_found(repo):
    (repo / "notebooks" / "es" / "README.md").unlink()
    assert any("notebooks/es/README.md" in f and "layout" in f for f in findings_of(repo))


def test_adversarial_a_spanish_notebook_deleted_breaks_the_mirror(repo):
    victim = notebooks(repo, "es")[-1]
    victim.unlink()
    assert any("absent from the es tree" in f and victim.name in f for f in findings_of(repo))


def test_adversarial_a_numbering_gap_in_both_trees_is_found(repo):
    for lang in LANGS:
        folder = repo / "notebooks" / lang / TOPIC_01
        first = sorted(folder.glob("*.ipynb"))[1]
        first.rename(folder / ("05" + first.name[2:]))
    assert kind(findings_of(repo), "numbering")


def test_adversarial_a_level_that_decreases_and_a_missing_level_two_are_found(repo):
    def raise_first(nb):
        nb["metadata"]["caos"]["level"] = 3

    edit_both(repo, notebooks(repo)[0].name, raise_first)
    assert any("levels" in f for f in findings_of(repo))


def test_adversarial_a_missing_reason_and_an_unlisted_notebook_are_found(repo):
    index = repo / "notebooks" / "en" / "README.md"
    text = index.read_text(encoding="utf-8")
    index.write_text(text.replace("No level 3:", "Level 3 is not needed:"), encoding="utf-8")
    es_index = repo / "notebooks" / "es" / "README.md"
    es_text = es_index.read_text(encoding="utf-8")
    victim = notebooks(repo)[0].name
    es_index.write_text(es_text.replace(victim, "removed.ipynb"), encoding="utf-8")
    found = findings_of(repo)
    assert any("gives no reason" in f for f in found) and any(victim in f and "not listed" in f for f in found)


def test_adversarial_a_claim_with_no_level_four_notebook_and_a_notebook_claiming_an_unlisted_one_are_found(repo):
    sdd = repo / "docs" / "design" / "SDD.md"
    text = sdd.read_text(encoding="utf-8")
    start = text.index("## Beyond the state of the art\n")
    end = text.index("\n## ", start + 5)
    planted = "## Beyond the state of the art\n\n- **BS-98** A planted claim.\n  Evidence: `docs/design/SDD.md`.\n"
    sdd.write_text(text[:start] + planted + text[end:], encoding="utf-8")
    edit_both(repo, notebooks(repo)[0].name, lambda nb: nb["metadata"]["caos"].update({"level": 4, "beyond": ["BS-99"]}))
    found = NOTEBOOKS.findings_of(repo)
    assert any("BS-99" in f and "not a claim" in f for f in found)
    assert any("covered by no level 4 notebook" in f for f in found)


def test_adversarial_a_claim_without_committed_evidence_is_found():
    planted = "## Beyond the state of the art\n\n- **BS-1** A claim with no path.\n  Beyond: nothing.\n- **BS-2** A claim with a missing path.\n  Evidence: `data/derived/none/missing.json`.\n\n## Next\n"
    gaps = evidence_gaps(planted)
    assert "BS-1: names no committed evidence path" in gaps and "BS-2: data/derived/none/missing.json does not exist" in gaps


def test_adversarial_a_renamed_section_and_a_title_cell_turned_into_code_are_found(repo):
    def rename(nb):
        for c in markdown_cells(nb):
            c["source"] = [s.replace("## Results", "## Findings").replace("## Resultados", "## Hallazgos") for s in c["source"]]
        nb["cells"][0]["cell_type"] = "code"
        nb["cells"][0]["outputs"], nb["cells"][0]["execution_count"] = [], None

    edit_both(repo, notebooks(repo)[0].name, rename)
    found = kind(findings_of(repo), "anatomy")
    assert any("Findings" in f or "Hallazgos" in f for f in found) and any("first cell" in f for f in found)


def test_adversarial_a_code_cell_stripped_of_its_comment_and_its_explanation_is_found(repo):
    def strip(nb):
        cell = code_cells(nb)[1]
        cell["source"] = [ln for ln in cell["source"] if not ln.lstrip().startswith("#")]
        index = nb["cells"].index(cell)
        del nb["cells"][index - 1]

    edit_both(repo, notebooks(repo)[1].name, strip)
    found = kind(findings_of(repo), "anatomy")
    assert any("no comment" in f for f in found) and any("not preceded by a markdown cell" in f for f in found)


def test_adversarial_a_package_data_path_and_widget_metadata_that_disagree_are_found(repo):
    def plant(nb):
        nb["metadata"]["caos"]["packages"] = ["riskvalidation==9.9.9"]
        nb["metadata"]["caos"]["data"] = ["data/derived/none/missing.json"]
        nb["metadata"]["widgets"] = {"state": {}}
        code_cells(nb)[0]["metadata"] = {"execution": {"iopub": "x"}}

    edit_both(repo, notebooks(repo)[0].name, plant)
    found = kind(findings_of(repo), "metadata")
    assert any("9.9.9" in f for f in found) and any("missing.json" in f for f in found)
    assert any("widgets" in f for f in found) and any("cell 2 metadata" in f or "cell" in f for f in found)


def test_adversarial_an_error_a_stderr_stream_a_machine_path_and_a_token_are_found(repo):
    def plant(nb):
        cell = code_cells(nb)[0]
        cell["execution_count"] = 9
        cell["outputs"] = [
            {"output_type": "error", "ename": "ValueError", "evalue": "x", "traceback": ["Traceback (most recent call last)"]},
            {"output_type": "stream", "name": "stderr", "text": ["warning\n"]},
            {"output_type": "stream", "name": "stdout", "text": ["C:\\\\Users\\\\someone\\\\file.csv\n"]},
        ]
        markdown_cells(nb)[1]["source"].append("\ntoken: ghp_" + "a" * 30)

    edit_both(repo, notebooks(repo)[0].name, plant)
    found = findings_of(repo)
    # one assert per planted defect: the error output alone must not satisfy the stderr check, nor the reverse
    assert any("error output" in f for f in kind(found, "output"))
    assert any("stderr stream" in f for f in kind(found, "output"))
    assert kind(found, "execution") and any("machine path" in f for f in kind(found, "path")) and kind(found, "secret")


def test_adversarial_an_image_above_the_limit_is_found(repo):
    def plant(nb):
        code_cells(nb)[0]["outputs"] = [{"output_type": "display_data", "metadata": {}, "data": {"image/png": "A" * 600_000}}]

    edit_both(repo, notebooks(repo)[0].name, plant)
    assert any("an image" in f and "limit" in f for f in kind(findings_of(repo), "size"))


def test_adversarial_a_cell_deleted_from_the_spanish_counterpart_is_found(repo):
    path = notebooks(repo, "es")[0]
    nb = read_nb(path)
    nb["cells"].pop()
    write_nb(path, nb)
    assert any("not a full counterpart" in f for f in kind(findings_of(repo), "mirror"))


def test_adversarial_a_notebook_that_runs_pip_is_found(repo):
    def plant(nb):
        code_cells(nb)[0]["source"].append("\n%pip install riskvalidation")

    edit_both(repo, notebooks(repo)[0].name, plant)
    assert any("runs pip" in f for f in kind(findings_of(repo), "anatomy"))


def test_adversarial_a_notebook_that_reads_the_data_root_or_writes_the_repository_is_seen_by_the_gate():
    for planted in ('os.environ["CONTRASTE_DATA"]', 'Path("x").write_text("y")', 'open("x", "w")', "json.dump(a, f)", "frame.to_json(path)"):
        assert touches_the_data_root_or_writes(planted), planted
    assert not touches_the_data_root_or_writes('json.loads(Path("x").read_text())')


def test_adversarial_a_source_the_sdd_does_not_list_and_a_reference_that_is_missing_are_found(repo):
    def plant(nb):
        nb["metadata"]["caos"]["sources"].append("https://doi.org/10.1000/never-listed")

    edit_both(repo, notebooks(repo)[0].name, plant)
    found = kind(findings_of(repo), "sources")
    assert any("never-listed" in f and "SDD" in f for f in found) and any("never-listed" in f and "References" in f for f in found)


def test_adversarial_an_unpinned_notebook_requirement_is_found(repo):
    path = repo / "notebooks" / "requirements.txt"
    path.write_text(path.read_text(encoding="utf-8") + "pandas>=2\n", encoding="utf-8")
    assert any("pandas>=2" in f for f in kind(findings_of(repo), "pins"))


def test_adversarial_a_ci_that_runs_the_notebooks_and_one_that_drops_the_static_step_are_found(repo):
    workflows = repo / ".github" / "workflows"
    (workflows / "notebooks.yml").write_text("name: x\njobs:\n  a:\n    steps:\n      - run: python scripts/run_notebooks.py\n", encoding="utf-8")
    ci = workflows / "ci.yml"
    ci.write_text(ci.read_text(encoding="utf-8").replace("python scripts/check_notebooks.py", "python scripts/other.py"), encoding="utf-8")
    found = kind(findings_of(repo), "ci")
    assert any("never CI" in f for f in found) and any("check_notebooks.py" in f for f in found)


def test_adversarial_a_changed_adopted_script_is_not_the_template_script(tmp_path):
    changed = (SCRIPTS / "check_notebooks.py").read_bytes().replace(b"MAX_NOTEBOOK_BYTES = 3_000_000", b"MAX_NOTEBOOK_BYTES = 9_000_000")
    assert changed != (SCRIPTS / "check_notebooks.py").read_bytes()
    assert hashlib.sha256(changed.replace(b"\r\n", b"\n")).hexdigest() != ADOPTED["check_notebooks.py"]


@pytest.mark.skipif(not (ROOT / ".venv-notebooks").exists(), reason="the notebook environment .venv-notebooks is a local release gate (ADR-0074)")
def test_adversarial_a_hand_edited_output_fails_the_release_gate(repo):
    # local-only: the execution gate needs the notebook environment, which CI does not install
    (repo / "scripts").mkdir()
    shutil.copy(SCRIPTS / "run_notebooks.py", repo / "scripts" / "run_notebooks.py")
    # the runner checks the method packages through the guard beside it (template 0.12.000)
    for name in ("check_notebooks.py", "notebook_bar.json"):
        shutil.copy(SCRIPTS / name, repo / "scripts" / name)
    shutil.copytree(ROOT / "data-pipeline", repo / "data-pipeline", dirs_exist_ok=True)
    shutil.copy(ROOT / "VERSION", repo / "VERSION")
    if sys.platform == "win32":
        link = subprocess.run(["cmd", "/c", "mklink", "/J", str(repo / ".venv-notebooks"), str(ROOT / ".venv-notebooks")],
                              capture_output=True, text=True, check=False)
        if link.returncode != 0:
            pytest.skip("a directory junction to the notebook environment could not be made")
    else:
        (repo / ".venv-notebooks").symlink_to(ROOT / ".venv-notebooks", target_is_directory=True)
    target = notebooks(repo)[0]
    nb = read_nb(target)
    cell = next(c for c in code_cells(nb) if any(o["output_type"] == "stream" for o in c["outputs"]))
    next(o for o in cell["outputs"] if o["output_type"] == "stream")["text"] = ["edited by hand\n"]
    write_nb(target, nb)
    done = subprocess.run([sys.executable, str(repo / "scripts" / "run_notebooks.py"), "--check", "--tmp", str(repo.parent), "--only", str(target)],
                          capture_output=True, text=True, check=False, timeout=900)
    assert done.returncode == 1 and "stale" in done.stdout, done.stdout[-1500:]


def test_adversarial_a_notebook_that_recomputes_without_the_baked_version_is_seen_by_the_gate():
    planted = 'DERIVED = ROOT / "data" / "derived"\nrows = holdout["tests"]\nprint(rows[0])'
    assert recomputes_without_the_baked_version(planted)
    assert not recomputes_without_the_baked_version(planted + '\nprint(holdout["provenance"]["riskvalidation_version"])')


def test_adversarial_topic_one_with_a_dropped_notebook_loses_its_plan(repo):
    for lang in LANGS:
        (repo / "notebooks" / lang / TOPIC_01 / sorted(p.name for p in (repo / "notebooks" / lang / TOPIC_01).glob("*.ipynb"))[-1]).unlink()
    findings = topic_one_plan_findings(repo)
    assert len(findings) == 2 * len(LANGS) and all("[1, 1, 1, 2, 2, 2]" in f or "numbers" in f for f in findings), findings


# ---- the review round (U17-A fixes): the index wording, the level 2 equations and the policy scope -------------------------


def test_no_index_states_a_claim_the_sdd_does_not_make():
    # while the SDD claims nothing the indexes say so; once it claims some, an index names only claims the SDD makes
    for rel, phrase in (("README.md", "no claim is stated yet"), ("en/README.md", "no claim is stated yet"), ("es/README.md", "todavía no se afirma ninguna")):
        text = (ROOT / "notebooks" / rel).read_text(encoding="utf-8")
        stated = set(re.findall(r"BS-\d+", text))
        assert stated <= CLAIMS, f"notebooks/{rel} states a BS- claim the SDD does not make"
        if not CLAIMS:
            assert phrase in text.lower(), f"notebooks/{rel} does not say that no claim is stated yet"


def level_two(lang: str) -> dict:
    return read_nb(ROOT / "notebooks" / lang / TOPIC_01 / "04-a-battery-on-your-own-scored-sample.ipynb")


def test_the_level_two_notebook_states_its_equations_and_shows_the_intermediates():
    for lang in LANGS:
        nb = level_two(lang)
        markdown = "\n".join("".join(c["source"]) for c in markdown_cells(nb))
        assert markdown.count("$$") // 2 >= 5, f"{lang}: the level 2 notebook states fewer than five display equations"
        for needle in ("10.21314/JRMV.2020.227", "Hosmer", "\\chi^2_{B-1}", "\\chi^2_{K}"):
            assert needle in markdown, f"{lang}: {needle} is missing from the level 2 notebook"
        tokens = NUMBER.findall("\n".join(stream_text(c) for c in code_cells(nb)))
        for number in ("62.603", "0.0169", "136", "341"):
            assert number in tokens, f"{lang}: the level 2 notebook does not print {number}"


def test_the_policy_claim_of_notebook_three_is_scoped_and_states_the_regulatory_zones():
    for lang in LANGS:
        nb = read_nb(ROOT / "notebooks" / lang / TOPIC_01 / "03-policies-and-traffic-lights.ipynb")
        markdown = "\n".join("".join(c["source"]) for c in markdown_cells(nb))
        for needle in ("MAR32.9", "SRP31", "https://www.bis.org/basel_framework/chapter/MAR/32.htm", "https://www.bis.org/basel_framework/chapter/SRP/31.htm"):
            assert needle in markdown, f"{lang}: {needle} is missing from notebook 03"
        for unscoped in ("the sources the engine cites set none", "las fuentes que cita el motor no fijan ninguno", "Supervisors set no such thresholds",
                         "Los supervisores no fijan tales umbrales", "the tests hold no thresholds", "las pruebas no guardan umbrales",
                         "of the order of 1e-9", "del orden de 1e-9"):
            assert unscoped not in markdown, f"{lang}: notebook 03 still says {unscoped!r}"


def test_the_wording_fixes_of_the_review_hold():
    def md(lang: str, name: str) -> str:
        return "\n".join("".join(c["source"]) for c in markdown_cells(read_nb(ROOT / "notebooks" / lang / TOPIC_01 / name)))

    one, two, four = ("01-install-the-engine-and-open-an-artifact.ipynb", "02-a-first-testresult-on-a-real-slice.ipynb",
                      "04-a-battery-on-your-own-scored-sample.ipynb")
    for lang in LANGS:
        for name in (two, four):
            assert "Annex 3.1" not in md(lang, name) and "Anexo 3.1" not in md(lang, name), f"{lang}/{name}: the ECB annex is Annex 1 (section 3.1)"
        brier_cells = "".join("".join(c["source"]) for c in code_cells(read_nb(ROOT / "notebooks" / lang / TOPIC_01 / two)))
        assert "decomposition_exact" in brier_cells
    assert "which calls one test yourself" not in md("en", one) and "que llama tú mismo" not in md("es", one)
    assert "has the ranking changed" not in md("en", four) and "cambió el ordenamiento" not in md("es", four)
    assert "which is why the engine reports both" not in md("en", four) and "por eso el motor informa ambas" not in md("es", four)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    api = next(ln for ln in readme.split("## Areas", 1)[1].splitlines() if ln.startswith("| API"))
    assert "/api/readiness" in api and "/healthz" in api and "four read-only endpoints" not in api


# ---- RP gates: the README by areas -------------------------------------------------------------------------------------


def test_the_readme_has_the_areas_section_with_a_row_for_every_area():
    assert AREAS.findings_of(ROOT) == []
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    assert re.search(r"^## Areas\s*$", text, re.M)
    section = text.split("## Areas", 1)[1]
    for area, _folders in AREAS.AREAS:
        assert re.search(rf"^\| {re.escape(area)} \|", section, re.M), area


def test_every_area_row_states_active_or_dormant_with_a_reason():
    section = (ROOT / "README.md").read_text(encoding="utf-8").split("## Areas", 1)[1].split("\n## ", 1)[0]
    rows = [ln for ln in section.splitlines() if ln.startswith("| ") and not ln.startswith("| Area") and not ln.startswith("|---")]
    assert len(rows) == len(AREAS.AREAS)
    for row in rows:
        status = [c.strip() for c in row.strip("|").split("|")][2].lower()
        assert status.startswith(("active", "dormant")), row
        if status.startswith("dormant"):
            assert len(status.split(":", 1)[1].split()) >= 3


def test_every_folder_and_document_an_area_row_links_exists():
    section = (ROOT / "README.md").read_text(encoding="utf-8").split("## Areas", 1)[1].split("\n## ", 1)[0]
    links = [t.split("#")[0] for t in re.findall(r"\]\(([^)\s]+)\)", section) if not re.match(r"^[a-z]+:", t)]
    assert links and all((ROOT / t).exists() for t in links)


def test_the_packages_row_links_the_engine_release():
    section = (ROOT / "README.md").read_text(encoding="utf-8").split("## Areas", 1)[1].split(chr(10) + "## ", 1)[0]
    row = next(ln for ln in section.splitlines() if ln.startswith("| Packages"))
    assert ENGINE_RELEASE in row and "riskvalidation" in row
    assert "published on PyPI" in row and "not yet" not in row and "not published" not in row
    first = (ROOT / "notebooks" / "en" / TOPIC_01 / "01-install-the-engine-and-open-an-artifact.ipynb").read_text(encoding="utf-8")
    assert f"pip install riskvalidation=={ENGINE_PIN}" in first  # the install line of the published release


def test_the_areas_section_follows_the_purpose_and_the_live_urls():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    before = text.split("## Areas", 1)[0]
    assert "https://contraste.fasl-work.com" in before and AREAS.preamble_findings(before.splitlines()) == []


# ---- RP adversarial -----------------------------------------------------------------------------------------------------


def readme_copy(tmp_path: Path) -> Path:
    root = tmp_path / "readme"
    root.mkdir()
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    (root / "README.md").write_text(text, encoding="utf-8")
    for link in re.findall(r"\]\(([^)\s]+)\)", text.split("## Areas", 1)[1].split("\n## ", 1)[0]):
        if re.match(r"^[a-z]+:", link):
            continue
        target = root / link.split("#")[0]
        if link.endswith("/"):
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text("x", encoding="utf-8")
    return root


def test_adversarial_a_readme_without_areas_and_a_dropped_area_row_are_found(tmp_path):
    root = readme_copy(tmp_path)
    assert run_checker("check_readme_areas.py", root).returncode == 0
    path = root / "README.md"
    original = path.read_text(encoding="utf-8")
    path.write_text(original.replace("## Areas", "## What is in it"), encoding="utf-8")
    assert run_checker("check_readme_areas.py", root).returncode == 1
    path.write_text("\n".join(ln for ln in original.splitlines() if not ln.startswith("| Notebooks")) + "\n", encoding="utf-8")
    done = run_checker("check_readme_areas.py", root)
    assert done.returncode == 1 and "Notebooks" in done.stdout


def test_adversarial_a_row_with_no_status_and_a_dormant_row_with_no_reason_are_found(tmp_path):
    root = readme_copy(tmp_path)
    path = root / "README.md"
    original = path.read_text(encoding="utf-8")
    broken = re.sub(r"(\| Data \|[^|]*\|)[^|]*\|", r"\1 someday |", original, count=1)
    path.write_text(broken, encoding="utf-8")
    assert "Data" in run_checker("check_readme_areas.py", root).stdout
    path.write_text(re.sub(r"dormant: [^|]*\|", "dormant: no |", original, count=1), encoding="utf-8")
    assert "dormant" in run_checker("check_readme_areas.py", root).stdout


def test_adversarial_a_folder_link_that_does_not_exist_is_found(tmp_path):
    root = readme_copy(tmp_path)
    shutil.rmtree(root / "deploy")
    done = run_checker("check_readme_areas.py", root)
    assert done.returncode == 1 and "deploy/" in done.stdout


def test_adversarial_a_packages_row_without_the_release_link_is_found(tmp_path):
    root = readme_copy(tmp_path)
    path = root / "README.md"
    path.write_text(path.read_text(encoding="utf-8").replace(ENGINE_RELEASE, "https://example.org/x"), encoding="utf-8")
    done = run_checker("check_readme_areas.py", root)
    assert done.returncode == 1 and "Packages" in done.stdout


def test_adversarial_the_areas_section_moved_above_the_purpose_is_found(tmp_path):
    root = readme_copy(tmp_path)
    path = root / "README.md"
    text = path.read_text(encoding="utf-8")
    head, rest = text.split("## Areas", 1)
    area_block = "## Areas" + rest.split("\n## ", 1)[0]
    others = "## " + rest.split("\n## ", 1)[1] if "\n## " in rest else ""
    path.write_text("# Contraste\n\n" + area_block + "\n\n" + head.split("# Contraste", 1)[1] + "\n" + others, encoding="utf-8")
    done = run_checker("check_readme_areas.py", root)
    assert done.returncode == 1 and "purpose" in done.stdout
