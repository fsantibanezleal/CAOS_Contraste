# Deploy

One deploy place, decided first and written in `deploy/TARGET`: GitHub Pages, with the custom domain
`contraste.fasl-work.com` (`frontend/public/CNAME`). The repository is public and every capability is static replay or
client-side compute, so no backend trigger exists (ADR-0002); `scripts/check_deploy_place.py` fails if the files of a
second place appear.

## Before a deploy

Locally: the sandboxed pipeline tests (`pytest`), the canonical bake when the science changed
(`python data-pipeline/run.py`), `npm run build`, `npm test`, and `npm run gate`, which serves `dist/` as Pages would
(no fallback) and walks every route, group, sub-tab, case and variant at five sizes, in both themes and both languages.
A person reads its captures (`frontend/gate-output/shots`): the gate measures, it does not judge content.

![How the web loads a case. The index lists the cases, a case manifest lists its variants, and each model or variant artifact is fetched once. The rail's selection is the key of every view, a view that has not caught up shows itself stale, parity tests hold the live computations to the pipeline, and a measured gate walks every route before a deploy.](../figures/architecture-web-flow.svg)

*Figure: the measured gate in its place. The last block of the drawing is the gate that serves the build as GitHub Pages
would and walks every route, group, sub-tab, case and variant at five sizes, in both themes and both languages; the
blocks above it are what the gate walks. The drawing does not show the deploy chain (CI on `develop` and `main`, the
deploy after CI succeeds on the same commit, `scripts/check_live.py` against the live site), which the next section
states in words (the wiki's figure generator draws only the app's architecture drawings and charts of committed data,
and the app has no drawing of the deploy). The
drawing is the app's third architecture drawing, entry `architecture-web-flow` of `docs/figures/figures.json`.*

## The deploy

`.github/workflows/deploy-pages.yml` runs after CI succeeds on `main`, on that same commit. It checks the committed
artifacts and the deploy place, builds the site with the base path `/` (the custom domain), deploys, and runs
`scripts/check_live.py` against the live site: `build.json` names the pushed commit, every route answers with the app
with and without its trailing slash, a missing file answers 404, and the artifact index answers JSON. It never trains,
rebakes or recomputes (ADR-0069, ADR-0074).

## CI

`.github/workflows/ci.yml`, on `develop` and `main`: lint, the workflow files parse, contract 2, the provenance of
every artifact, the data classes, the licences of the default install, the version, the SDD, the deploy place; a web
job (install, build, unit and component tests, the web baseline); and the guards (tracked secrets, venvs, binaries,
raw data, machine paths, template residue, document paths, content standards, the CI budget). Every step runs under
`bash -eo pipefail`.
