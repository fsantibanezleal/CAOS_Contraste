# Architecture, overview

Contraste is an instance of the CAOS product archetype (ADR-0057): the science runs offline, its results are
committed, and a static web workbench replays them and recomputes, live, what is light and exact. The base (the
layout, the two contracts, the stage names, the lanes, the guards, the shared shell) comes from the template and the
shell; Contraste's own work is the core: the model families, the cases, the validation, the views and the content.

## The lanes

| Lane | Where | What runs |
|---|---|---|
| Offline | `data-pipeline/`, in `.venv-pipeline` | fetch and contract 1, the leakage-safe split, every rung of every ladder, the battery of `riskvalidation`, export through contract 2; the only lane that writes artifacts |
| Replay | `data/derived/`, copied into the site | the committed artifacts, read as they are; gradient-boosting and TabPFN scores are always replayed |
| Live | `frontend/src/engine/`, `frontend/src/lib/policy.ts` | an applicant's scorecard and EBM scores, every light under the reader's policy, the decision at any approval rate and LGD; held to the pipeline by parity tests |
| API | `app/` | dormant (no server state, no private data, no request-time compute) |

![Contraste end to end. Sources (public data, generators with a known truth, four licence classes) feed the offline pipeline: ingest, a leakage-safe split, the model ladder, the validation battery and the export of two contracts. The web replays the committed artifacts and recomputes the light parts live, held to the pipeline by parity tests.](../figures/architecture-lanes.svg)

*Figure: the three lanes and the artifacts between them. Read the sources (with their four licence classes), then the
offline pipeline (its split locks a 30% holdout, its export refuses a link-only or unusable input), then the web's two
parts: what is replayed from the committed artifacts and what runs live (an applicant's scores, every light under the
reader's policy, the decision), the live part held to the pipeline by parity tests. It is the app's second architecture drawing (`frontend/src/architecture/02-lanes.svg`), made
standalone by `scripts/make_doc_figures.py` (entry `architecture-lanes` of `docs/figures/figures.json`).*

## The flow

A source of the registry (`data-pipeline/config/sources.json`) is fetched into the device data root and hashed into
the licence manifest (`data/sources/manifest.json`); its reader maps the publisher's layout; contract 1 accepts,
rejects, flags or excludes each record; the split locks a holdout and a calibration slice; the ladder is fitted on
the training slice; the battery runs on each variant's evaluation set; every result is checked against the case's
expected ranges; contract 2 writes the index, the case manifest, the models artifacts and the variant artifacts, each
with its provenance. The web copies exactly the declared files, reads them as JSON, and recomputes the live parts.

![How the web loads a case. The index lists the cases, a case manifest lists its variants, and each model or variant artifact is fetched once. The rail's selection is the key of every view, a view that has not caught up shows itself stale, parity tests hold the live computations to the pipeline, and a measured gate walks every route before a deploy.](../figures/architecture-web-flow.svg)

*Figure: the web from the index to a view. Read the fetch chain (`data/derived/manifests/index.json`, the case manifest, then a models
artifact per fit and a variant artifact per regime, each fetched once), the selection whose key every view is drawn for
(a view that has not caught up marks itself stale), the parity tests that hold the live computations to the pipeline,
and the measured gate that walks the built site before a deploy ([07, deploy](07_deploy.md)). It is the app's third
architecture drawing (`frontend/src/architecture/03-web-flow.svg`), entry `architecture-web-flow` of
`docs/figures/figures.json`.*

## What holds it

The pipeline's tests run in a sandbox that fails the session if a committed artifact changes; the leakage tests run
the ladder twice and require that nothing outside the training information moves it. The web's contract test reads
every committed artifact against the web's declaration in both directions; the parity tests hold the live scorers to
the pipeline to 1e-9 and the live policy to every committed light; the measured gate walks the built site at five
sizes, in both themes and both languages. In CI: the artifacts and their manifests, the provenance, the data
classes, the licences, the version, the SDD, the deploy place, the content standards and the CI budget.
