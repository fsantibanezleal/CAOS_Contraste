# scripts/

Start with the [numbered local workflow](local/README.md): check prerequisites, initialize, optionally generate
into an external sandbox, then start the declared local frontend/API. Flat setup/dev/precompute forward to the same guarded helper; precompute stages externally unless explicit release promotion is requested.

Environment and pipeline scripts in both `*.sh` and `*.ps1`, and the guards CI runs (each runs locally too, with the
standard library only).

## Environment and pipeline

| Script | What it does |
|---|---|
| `setup.sh` / `setup.ps1` | forwards to numbered initialization: external declared runtimes and locked frontend dependencies; optional `--notebooks` (`-Notebooks`) adds the teaching runtime |
| `run_notebooks.py` | executes the notebooks top to bottom in a fresh kernel and writes the outputs in place; `--check` runs copies and writes nothing; `--only <path>` runs one (a local release gate, never CI) |
| `precompute.sh` / `precompute.ps1` | forwards to external generation; `--release` (`-Release`) explicitly promotes the validated staged set, never CI |
| `dev.sh` / `dev.ps1`, `smoke.sh` / `smoke.ps1` | local development and a sandboxed smoke run |
| `instantiate.py` | makes a product from the template (identity, licence, version, deploy place) |
| `make_doc_figures.py` | writes every wiki figure (`docs/figures/<id>.svg`) from `docs/figures/figures.json`: an architecture drawing made standalone with the shell's palette embedded (`doc_figures_palette.json`), or a line, step, bar or points chart read by JSON pointer from the committed documents of `data/derived/`, or a flow or decision diagram drawn from the nodes, edges and positions of its entry (nothing laid out automatically, a label that does not fit is refused), each with a light and a dark palette, a caption naming its document and hash or its source files; `--check` fails on a stale, missing or unlisted figure and runs in CI (`guards` job); standard library only |

## Guards

| Script | What it enforces |
|---|---|
| `check_artifacts.py` | contract 2: the index, manifests and artifacts agree; each lane matches its gate |
| `check_version_coherence.py` | VERSION is the only source; the package, the changelog and the tags agree with it |
| `check_notebooks.py` | the notebooks: layout, the English and Spanish mirror, levels and the SDD's `BS-` claims, anatomy, metadata, cleanliness, pins (static; the execution is `run_notebooks.py --check`) |
| `check_notebook_depth.py` | current 1000/1500-word, 2/3-figure, 1/2-equation and 3/4-source depth plus limits/own-data headings and whole-tool coverage; static standard library only, independently reviewed teaching quality remains a local release gate |
| `check_readme_areas.py` | the README states the repository by areas, each active or dormant, every folder link present |
| `check_sdd.py` | the SDD has its sections; every requirement names a gate that exists |
| `check_manuscript_depth.py` | native LaTeX source, current complete report/paper content floors, section depth, authoritative method/contract/contribution coverage and result-supported titles; standard-library companions share the existing Markdown parser; independent scientific/visual acceptance remains a separate local publication gate |
| `check_template_residue.py` | an instantiated product carries none of the example |
| `check_doc_paths.py` | every repository path a document names exists |
| `check_doc_pointers.py` | a pointer into a documentation page is `docs/<page>.md#<anchor>` and resolves to a heading, never a line; a page cites a `.tex` file by section title, and a `<path>:<n>` it states lies inside the file (a `<!-- pointer-ok: reason -->` marker allows one exception) |
| `check_docs_depth.py` | each wiki page owes the depth of its class (`docs_depth_classes.json`: display equations and figures); every image is an existing SVG of `docs/figures/`, every such SVG is theme-aware with no colour outside its two palette blocks, display equation blocks (fenced `math`) are closed, no internal method name and no report label with an internal id in a page; `--report` lists every page with its measures; runs in CI (`guards` job) |
| `check_docs_math.py` | the wiki writes mathematics only as a fenced `math` block and the dollar-backtick span, with none of the signs, row breaks, macros, glued spans or mathematics in a generated block that GitHub renders wrongly; `--fix` rewrites the delimiters, the two signs and the row breaks only; runs in CI (`guards` job) |
| `check_web_baseline.py` | the web's tokens, classes, numbers, images and animation loops |
| `check_svg_animation.py` | an animated SVG carries its reduced-motion block and plays ten seconds at most (the shell's own analysis; needs `npm ci`) |
| `check_deploy_place.py` | one deploy place, and only its files; plain `pages`/`vps` targets and structured static-plus-service VPS records are supported |
| `check_live.py` | after a deploy, the live site is this build (run by the deploy workflow) |
| `check_base_integrity.py` | no real `.env`, venv, native or heavy binary, raw data or machine path is tracked; a model file (`.pt`, `.pth`, `.onnx`) passes only when a catalog row's `documents` names it, at most 5 MB each and 50 MB together |
| `check_content_standards.py` | no em-dash, no emoji and no control character (a vertical tab, form feed, backspace, bell, or a tab after text: the slip of a shell-escaped LaTeX command) in tracked content (ADR-0067); a pinned third-party notice listed with its digest in `.content_standards_allow` is skipped while the digest matches |
| `check_ci_budget.py` | CI runs cheap checks only, on the trunks (ADR-0074) |
