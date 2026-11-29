"""Add gallon-standardised quantities and quality flags to the cleaned spill table.

Usage:
    python scripts/standardise_units.py [--input PATH] [--output PATH]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from spill_analysis.units import add_analysis_columns, standardise_quantities  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data/processed/oil_spill_cleaned.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "data/processed/oil_spill_standardised.csv")
    args = parser.parse_args()

    df = pd.read_csv(args.input, dtype="string")
    out = add_analysis_columns(standardise_quantities(df))
    out.to_csv(args.output, index=False)

    print(f"Wrote {len(out):,} rows to {args.output}")
    print("\nConversion method:")
    print(out["Conversion Method"].value_counts().to_string())
    print("\nQuantity status:")
    print(out["Quantity Status"].value_counts().to_string())


if __name__ == "__main__":
    main()
