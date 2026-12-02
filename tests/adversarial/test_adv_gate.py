"""Plants for the measured browser gate (`frontend/scripts/gate.mjs`, the shell's caos-shell-gate): CT-106, CT-107 and
the per-case gate requirements CT-211, CT-217, CT-310 and CT-413.

The gate is the shell's; these tests prove that the product's wrapper runs it on the built site and that it fails on the
two defects a reader would meet first: a workbench wider than the viewport, and a site that is not this product. They
need node, the installed frontend packages, a built site (`npm run build`) and a browser installed by Playwright, so
they are `local-only`.

One pass of the gate over the whole site walks every case and every tab of the workbench (22 cases) and takes longer
than any limit a test can carry, so the plants run on the built site REDUCED in a throwaway copy: the case index lists
the first and the last case (the story keeps its five declared steps: the shell's G21 requires the stepper's links to be
declared routes). The unplanted reduced site is run once
(a module fixture) and must pass with measured states, so each plant is evidence against a gate that can pass; each plant
then asserts the check that must catch it, so a failure for another reason does not pass the test. The limit of a pass is
`LIMIT` seconds, set from the measured duration of the reduced pass (the comment at `LIMIT`)."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from product_planting import NODE, NODE_MODULES, ROOT, link_node_modules, unlink_node_modules

# CONTRASTE_DIST names a built site elsewhere (the checked-out branch cannot build until the web reads the readiness)
DIST = Path(os.environ.get("CONTRASTE_DIST", ROOT / "frontend" / "dist"))
# --idle-ms 500: the at-rest window of G8 (default 3000 ms) is measured once per walked state and was most of a pass; neither plant
# touches G8, and 500 ms still reads the rate limit of 5 frames or mutations per second
ARGS = ["--sizes", "1280x800", "--themes", "light", "--langs", "en", "--no-wide-font", "--idle-ms", "500"]
# Seconds for one pass: twice the slowest measured pass of the reduced site (432 s clean, 311 to 339 s planted, 2 other sessions
# running simulations on the device, 2026-11-30), so a pass that doubles under load still ends in its own verdict.
LIMIT = 900
# the shell's own check for the wide-page plant (G5, the viewport rule of ADR-0071), with its measured sentence
CHECK_WIDE = re.compile(r"FAIL \[G5\] /app .*horizontal overflow: the document is 2400px wide in a 1280px viewport")
INDEX = Path("frontend") / "dist" / "data" / "manifests" / "index.json"


def browsers_folder() -> Path:
    """The folder Playwright looks in for its browsers: PLAYWRIGHT_BROWSERS_PATH when set (a value of 0 means the packages' own
    folder, which this product never uses), else the platform default."""
    env = os.environ.get("PLAYWRIGHT_BROWSERS_PATH", "")
    if env and env != "0":
        return Path(env)
    if sys.platform == "win32":
        return Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / "ms-playwright"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Caches" / "ms-playwright"
    return Path(os.environ.get("XDG_CACHE_HOME", str(Path.home() / ".cache"))) / "ms-playwright"


def missing_piece() -> str:
    """What the plants need and the device lacks (empty when nothing is missing); the skip reason names it."""
    if NODE is None:
        return "node is not on PATH"
    if not (NODE_MODULES / "playwright").is_dir():
        return "the frontend packages are not installed (npm ci in frontend/)"
    if not (DIST / "index.html").is_file():
        return f"the built site is missing ({DIST / 'index.html'}; npm run build in frontend/)"
    folder = browsers_folder()
    if not (folder.is_dir() and any(folder.glob("chromium*"))):
        return f"no Playwright chromium under {folder} (npx playwright install chromium)"
    return ""


MISSING = missing_piece()
pytestmark = pytest.mark.skipif(bool(MISSING), reason=f"measured gate not runnable: {MISSING}")


def _site(tmp: Path) -> Path:
    """The built site reduced: the copy's case index lists the first and the last case (the case control still exists), the
    index's own file list is kept, and product.json declares one story step."""
    site = tmp / "site"
    (site / "frontend" / "scripts").mkdir(parents=True)
    shutil.copytree(DIST, site / "frontend" / "dist")
    shutil.copy2(ROOT / "frontend" / "scripts" / "gate.mjs", site / "frontend" / "scripts" / "gate.mjs")
    index_path = site / INDEX
    index = json.loads(index_path.read_text(encoding="utf-8"))
    index["cases"] = [index["cases"][0], index["cases"][-1]]
    index["n_cases"] = len(index["cases"])
    index["default_case"] = index["cases"][0]["case_id"]
    index_path.write_text(json.dumps(index, ensure_ascii=False), encoding="utf-8")
    shutil.copy2(ROOT / "product.json", site / "product.json")
    return site


def _gate(site: Path) -> subprocess.CompletedProcess:
    link_node_modules(site / "frontend")
    try:
        return subprocess.run([NODE, "scripts/gate.mjs", *ARGS], cwd=site / "frontend", capture_output=True, encoding="utf-8",
                              errors="replace", timeout=LIMIT)
    finally:
        unlink_node_modules(site / "frontend")


@pytest.fixture(scope="module")
def unplanted(tmp_path_factory: pytest.TempPathFactory) -> str:
    """The unplanted reduced site passes the gate with measured states: the one clean pass both plants rest on."""
    site = _site(tmp_path_factory.mktemp("gate_clean"))
    ok = _gate(site)
    out = ok.stdout + ok.stderr
    assert ok.returncode == 0, out[-2500:]
    states = re.search(r"OK, (\d+) measured states", out)
    assert states and int(states.group(1)) > 0, out[-2500:]
    return out


def test_ct106_ct211_ct217_ct310_ct413_a_workbench_wider_than_the_viewport_fails_the_measured_gate(unplanted: str, tmp_path: Path) -> None:
    assert "OK" in unplanted
    site = _site(tmp_path)
    # every route's own page: the build materialises one index.html per route (scripts/materialize-routes.mjs), and the
    # gate loads /app and the documentation routes from theirs, so a plant in the root page alone never reaches them
    pages = sorted((site / "frontend" / "dist").rglob("index.html"))
    assert (site / "frontend" / "dist" / "app" / "index.html") in pages, pages
    for page in pages:
        html = page.read_text(encoding="utf-8")
        assert "</head>" in html, page
        page.write_text(html.replace("</head>", "<style>html,body{min-width:2400px !important}</style></head>", 1), encoding="utf-8")
    bad = _gate(site)
    out = bad.stdout + bad.stderr
    assert bad.returncode == 1 and "FAIL" in out, out[-2500:]
    assert CHECK_WIDE.search(out), out[-2500:]


def test_ct107_a_site_that_is_not_this_product_fails_the_measured_gate(unplanted: str, tmp_path: Path) -> None:
    assert "OK" in unplanted
    site = _site(tmp_path)
    product = (site / "product.json").read_text(encoding="utf-8")
    assert '"name": "Contraste"' in product
    (site / "product.json").write_text(product.replace('"name": "Contraste"', '"name": "Another product"', 1), encoding="utf-8")
    bad = _gate(site)
    out = bad.stdout + bad.stderr
    assert bad.returncode == 1 and "FAIL" in out, out[-2500:]
    assert re.search(r'FAIL \[G1\].*not "Another product"', out), out[-2500:]

