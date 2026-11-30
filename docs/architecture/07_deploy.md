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
blocks above it are what the gate walks. The deploy chain after the local gates (CI on `develop` and `main`, the deploy
after CI succeeds on the same commit, `scripts/check_live.py` against the live site) is the figure of the next section. The
drawing is the app's third architecture drawing, entry `architecture-web-flow` of `docs/figures/figures.json`.*

## The deploy

`.github/workflows/deploy-pages.yml` runs after CI succeeds on `main`, on that same commit. It checks the committed
artifacts and the deploy place, builds the site with the base path `/` (the custom domain), deploys, and runs
`scripts/check_live.py` against the live site: `build.json` names the pushed commit, every route answers with the app
with and without its trailing slash, a missing file answers 404, and the artifact index answers JSON. It never trains,
rebakes or recomputes (ADR-0069, ADR-0074).

![The path of a release. The local gates run first: pytest, the bake when the science changed, npm run build, npm test and npm run gate. CI runs on every push to develop or main. The deploy workflow runs only when CI completes successfully on main; otherwise there is no deploy. Its build job checks the committed artifacts and builds the site on that commit, its deploy job publishes to GitHub Pages, and its live job runs scripts/check_live.py, which waits for build.json to name the pushed commit and then checks the routes, a missing file and the artifact index. The release is live only when those checks pass.](../figures/release-path.svg)

*Figure: the path of a release, from the local gates to the live check. `ci.yml` starts on every push to `develop` or `main`;
`deploy-pages.yml` starts only when a CI run completes on `main` and stays idle unless that run succeeded, so a push to
`develop`, or a red CI on `main`, ends before the build. The three jobs of the deploy run in a chain (`build`, `deploy`,
`live`), each on the commit CI passed. The live job retries for a bounded time (by default 20 tries, 15 seconds apart) while
the host's cache catches up; when a check fails the job, and so the run, fails. The drawing is entry `release-path` of
`docs/figures/figures.json`.*

## CI

`.github/workflows/ci.yml`, on `develop` and `main`: lint, the workflow files parse, contract 2, the provenance of
every artifact, the data classes, the licences of the default install, the version, the SDD, the deploy place; a web
job (install, build, unit and component tests, the web baseline); and the guards (tracked secrets, venvs, binaries,
raw data, machine paths, template residue, document paths, content standards, the CI budget). Every step runs under
`bash -eo pipefail`.
