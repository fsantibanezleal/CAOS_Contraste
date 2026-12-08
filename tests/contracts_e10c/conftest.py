import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
for p in (ROOT / "tests" / "contracts", ROOT / "tests" / "contracts_e10c", ROOT / "data-pipeline"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
