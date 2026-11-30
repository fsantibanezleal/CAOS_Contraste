# Guide: the architecture modal (ADR-0058)

Contraste carries the shell's "How it works" modal: five tabs, each a hand-authored diagram and a short body, in both
languages. The configuration is `frontend/src/architecture/index.ts`, passed to the shell as
`architecture` in `frontend/src/App.tsx`.

## The five tabs

1. The app: what the reader chooses (case, variant, challenger, policy, applicant) and what the six groups show.
2. The lanes: what runs offline (the ladder and the battery), what is replayed, what runs live (the scorers and the
   policy lights).
3. The web flow: from the index to a view, and the gate before a deploy.
4. The validation: the ladder, the battery of tests, the severity policy and the findings.
5. The data contracts: what enters the pipeline (contract 1) and what it commits for the web (contract 2).

A product may add tabs; it never drops below five.

![The App route of Contraste. On the left a rail holds the case and its variant, the decision (challenger, approval rate, LGD), the policy thresholds and one applicant. On the right the instrument has six groups: Model, Validation, Impact, Findings, Variants and Context. Every view names its lane and its data.](../figures/architecture-the-app.svg)

*Figure: the first tab, as a worked example of the pattern below. Read the shape of a diagram that is a short title, a
few boxes with a heading and one or two lines each, the live and replay marks written inside the boxes, and the closing
sentence that names what every view carries (its lane, its data and the key of its selection). The file in the app is
`frontend/src/architecture/01-the-app.svg`, written once with its English and Spanish labels and the shell's tokens;
the picture here is the same drawing made standalone for the wiki by `scripts/make_doc_figures.py` (entry
`architecture-the-app` of `docs/figures/figures.json`), which keeps the English labels and embeds the palette of the
shell's two themes, because GitHub does not define the shell's tokens.*

## How a diagram is written

- Inline only. Each SVG lives in `frontend/src/architecture/` and is imported with `?raw`, so it is part of the page
  and reads the theme's tokens. An `<img>` or a fetched file cannot, and renders black in one theme.
- Shell tokens only. Every colour and font is `var(--color-...)` or `var(--font-...)` from the shell's list; no hex
  colour, no undefined token.
- Both languages in one file. Every translatable `<text>` is written twice at the same place, with the classes
  `l-en` and `l-es`; the modal shows one. Language-neutral text (numbers, file names, formulas) is written once.
- Marker ids are unique per diagram (`id="dc5-arrow"`), because all five can be in the page.

The shell checks the configuration when the app mounts: at least five tabs, inline SVG strings, defined tokens,
no hex colours, labels and bodies in both languages. A violation is reported with `console.error`, and the gate
fails a page on any console error, so a broken modal does not ship.

## What the body says

Two to four sentences per tab, in both languages, that say what the diagram shows and why it matters for this
product. Numbers in a body are read from the artifacts or are stable facts of the design (a step size, a schema
version); a count that changes with the data does not belong in a body.
