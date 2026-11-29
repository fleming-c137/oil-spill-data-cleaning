"""Build the interactive dashboard (docs/index.html) from the standardised spill table.

The page is a single static HTML file: summaries are computed here and
embedded as JSON, and Plotly.js draws the charts in the browser. It can be
opened locally or served by GitHub Pages from the docs/ folder.

Usage:
    python scripts/build_dashboard.py [--input PATH] [--output PATH]
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = Path(__file__).with_name("dashboard_template.html")

FIRST_YEAR = 1986  # Before 1986 there are only a few hundred records a year.
FAMILIES = ["All", "Petroleum", "Hazardous Material", "Other"]
SEWAGE_PATTERN = r"sewage|wastewater"


def incidents(df: pd.DataFrame) -> int:
    return int(df["Spill Number"].nunique())


def top_counts(df: pd.DataFrame, column: str, n: int, exclude: tuple[str, ...] = ()) -> list[list]:
    sub = df[~df[column].isin(exclude)]
    counts = sub.groupby(column)["Spill Number"].nunique().sort_values(ascending=False).head(n)
    return [[k, int(v)] for k, v in counts.items()]


def summarise(df: pd.DataFrame, last_full_year: int) -> dict:
    ny = df[df["Location Type"] == "New York County"]
    years = df[(df["Spill Year"] >= FIRST_YEAR) & (df["Spill Year"] <= last_full_year)]
    per_year = years.groupby("Spill Year")["Spill Number"].nunique()

    usable = df[(df["Quantity Status"] == "Quantified") & df["Quantity (gal)"].notna()]
    # Sewage overflows are far larger than any other spill type (hundreds of
    # millions of gallons), so they are reported separately rather than
    # flattening every other bar.
    is_sewage = usable["Material Name"].str.contains(SEWAGE_PATTERN, case=False, na=False)
    sewage_gallons = float(usable.loc[is_sewage, "Quantity (gal)"].sum())
    usable = usable[~is_sewage]
    volume = usable.groupby("Material Name")["Quantity (gal)"].sum().sort_values(ascending=False).head(10)

    closed = df.drop_duplicates("Spill Number")["Closure Status"].eq("Closed").mean()
    receptor_known = df[df["Environmental Receptor"] != "Not Reported"]

    return {
        "kpis": {
            "incidents": incidents(df),
            "records": int(len(df)),
            "closedShare": float(closed),
            "gallons": float(usable["Quantity (gal)"].sum()),
            "sewageGallons": sewage_gallons,
            "receptorKnownShare": receptor_known["Spill Number"].nunique() / max(incidents(df), 1),
        },
        "perYear": [[int(k), int(v)] for k, v in per_year.items()],
        "counties": top_counts(ny, "County", 15),
        "materials": top_counts(df, "Material Name", 12),
        "receptors": top_counts(df, "Environmental Receptor", 11, exclude=("Not Reported",)),
        "receptorNotReported": int(df[df["Environmental Receptor"] == "Not Reported"]["Spill Number"].nunique()),
        "factors": top_counts(df, "Contributing Factor", 12,
                              exclude=("Missing Code in Old Data - Must be fixed",)),
        "volume": [[k, round(float(v))] for k, v in volume.items()],
    }


def quality_summary(df: pd.DataFrame) -> dict:
    return {
        "conversion": [[k, int(v)] for k, v in df["Conversion Method"].value_counts().items()],
        "status": [[k, int(v)] for k, v in df["Quantity Status"].value_counts().items()],
        "dates": [[k, int(v)] for k, v in df["Date Quality Status"].value_counts().items()],
        "location": [[k, int(v)] for k, v in df["Location Type"].value_counts().items()],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=ROOT / "data/processed/oil_spill_standardised.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/index.html")
    args = parser.parse_args()

    df = pd.read_csv(
        args.input,
        usecols=["Spill Number", "County", "Spill Date", "Contributing Factor", "Environmental Receptor",
                 "Material Name", "Material Family", "Closure Status", "Date Quality Status",
                 "Quantity (gal)", "Conversion Method", "Quantity Status", "Spill Year", "Location Type"],
        dtype={"Spill Number": "string"},
    )
    max_date = pd.to_datetime(df["Spill Date"], errors="coerce").max()
    last_full_year = max_date.year - 1

    data = {
        "meta": {
            "built": date.today().isoformat(),
            "firstYear": FIRST_YEAR,
            "lastFullYear": last_full_year,
            "latestSpill": max_date.date().isoformat(),
        },
        "families": {
            fam: summarise(df if fam == "All" else df[df["Material Family"] == fam], last_full_year)
            for fam in FAMILIES
        },
        "quality": quality_summary(df),
    }

    html = TEMPLATE.read_text(encoding="utf-8").replace("__DATA__", json.dumps(data, separators=(",", ":")))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(html, encoding="utf-8")
    print(f"Wrote {args.output} ({args.output.stat().st_size / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
