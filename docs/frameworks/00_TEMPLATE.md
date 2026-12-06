# Framework card, `<tool>` (TEMPLATE)

Copy to `docs/frameworks/<NN>_<tool>/<tool>.md` for **every** research-chosen engine/library. The deep research is
**binding**: each engine used by the pipeline gets a card here AND an exact pin in the matching requirements file
(`data-pipeline/requirements.txt`, or an optional extra such as `requirements-tabpfn.txt`), with its licence in
`data-pipeline/config/licences.json`. No toy substitute for an engine whose method the research prescribed.
A card states the method its engine implements as display equations transcribed from the technical report (a fenced
`math` block, each introduced by a sentence and followed by its symbols, with a pointer to the report section; inline
mathematics in the backtick form, the two forms `scripts/check_docs_math.py` accepts) and shows at least one figure
written by `scripts/make_doc_figures.py` (`docs/figures/`).

## What & why
What it is; why it was chosen over the alternatives (cite the research).

## Install (exact, verified)
The exact version + install steps you verified; note OS constraints (e.g. Linux/WSL only). Pin it in the matching
requirements file.

## Usage
A minimal runnable snippet.

## Applying it here
Which module and rung use it, its inputs and outputs, and which contract it satisfies.

## Caveats / license
Numerical caveats, performance, and redistribution terms.
