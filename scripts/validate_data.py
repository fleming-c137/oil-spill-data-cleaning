"""Run the automated data quality checks on a spill CSV.

Exits with code 1 if any check fails, so it can gate a pipeline.

Usage:
    python scripts/validate_data.py [PATH ...]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from spill_analysis.validation import run_checks  # noqa: E402

DEFAULTS = [
    ROOT / "data/processed/oil_spill_cleaned.csv",
    ROOT / "data/processed/oil_spill_standardised.csv",
]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", type=Path)
    args = parser.parse_args()
    paths = args.paths or [p for p in DEFAULTS if p.exists()]
    if not paths:
        print("No input files found. Run the cleaning notebook first.")
        return 1

    failed = 0
    for path in paths:
        print(f"\n== {path.name}")
        df = pd.read_csv(path, dtype="string")
        for result in run_checks(df):
            print(result)
            failed += not result.passed
    print(f"\n{failed} check(s) failed." if failed else "\nAll checks passed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
