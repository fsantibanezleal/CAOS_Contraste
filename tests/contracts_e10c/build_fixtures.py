"""Builds the three E10c fixture documents (docs/contracts/fixtures/c14, c20, c21): ``variant-planted-histories``, ``variant-corrections`` and
``variant-situation-cut``.

Run: ``python tests/contracts_e10c/build_fixtures.py`` with the pipeline interpreter. The documents are the producers' own small-design output
(the bake functions at a size of a few histories or replications), relabelled ``fixture-<variant>``: internally consistent by construction, never a
result. The committed documents under data/derived are the full size.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "data-pipeline"))
FIX = ROOT / "docs" / "contracts" / "fixtures"


def write(case: str, name: str, doc: dict) -> None:
    doc = dict(doc)
    doc["variant_id"] = "fixture-" + doc["variant_id"]
    doc["provenance"] = {**doc["provenance"], "generators": ["fixture:e10c-contracts"]}
    path = FIX / case / f"variant-{name}-fixture.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("wrote", path.relative_to(ROOT))


def main() -> int:
    from pipeline.cases.c14 import bake as b14
    from pipeline.cases.c20 import bake as b20
    from pipeline.cases.c21 import bake as b21

    write("c14", "planted-histories", b14.planted_variant(workers=1, cells=(0, 4), per_block=24, n_cal=60))
    write("c20", "corrections", b20.corrections_variant(cov_reps=60, shift_reps=6, workers=1, shifts=(0.0, 3.0),
                                                        cov_only=((200, 20, 1.0), (200, 200, 1.0), (1000, 4000, 1.10))))
    write("c21", "situation-cut", b21.situation_variant(reps_null=12, reps_gap=8, workers=1, ns=(400,), gaps=(0.0, 0.8)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
