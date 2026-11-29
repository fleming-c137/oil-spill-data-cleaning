"""Standardise spill quantities to a common unit (US gallons).

The source data records quantities in either gallons or pounds (or leaves the
unit blank). Pounds can only be turned into gallons for liquids, by dividing by
the material's density. Densities below are typical published values in pounds
per US gallon at about 60 °F; they are approximations, which is fine for
comparing spill sizes but not for regulatory reporting.

Nothing is deleted. Every row keeps its original Quantity and Units, and gains:

- ``Quantity (gal)`` / ``Recovered (gal)``: the amount in gallons, or null when
  it cannot be converted.
- ``Density (lb/gal)``: the density used for a pounds conversion.
- ``Conversion Method``: how the gallon figure was obtained.
- ``Quantity Status``: whether the amount is usable for analysis.
- ``Recovered Exceeds Quantity``: a flag for recovered > spilled.
"""

from __future__ import annotations

import re

import numpy as np
import pandas as pd

# Typical densities, pounds per US gallon.
MATERIAL_DENSITY_LB_PER_GAL: dict[str, float] = {
    # Petroleum products
    "gasoline": 6.1,
    "jet fuel": 6.7,
    "kerosene": 6.8,
    "diesel": 7.1,
    "#2 fuel oil": 7.2,
    "#4 fuel oil": 7.6,
    "#5 fuel oil": 7.9,
    "#6 fuel oil": 8.2,
    "crude oil": 7.2,
    "hydraulic oil": 7.2,
    "motor oil": 7.3,
    "lube oil": 7.3,
    "waste oil/used oil": 7.4,
    "transformer oil": 7.4,
    "dielectric fluid": 7.4,
    "non pcb oil": 7.4,
    "cutting oil": 7.4,
    "asphalt": 8.6,
    # Water-like and other common liquids
    "raw sewage": 8.34,
    "sewage": 8.34,
    "water": 8.34,
    "antifreeze": 9.3,
    "ethylene glycol": 9.3,
    "sulfuric acid": 15.3,
    "mercury": 113.0,
}

# Fallback for petroleum products not listed above (close to #2 fuel oil and
# diesel, which make up most petroleum spills).
PETROLEUM_DEFAULT_DENSITY = 7.2

GALLON_LIMIT_BY_FAMILY = {
    # Amounts above these are treated as needing review rather than as fact.
    # The largest documented New York petroleum spills are in the tens of
    # millions of gallons and accumulated over decades, so a single record
    # above 1 million gallons is worth a second look. Sewage overflows can
    # genuinely reach hundreds of millions of gallons, hence the higher limit.
    "Petroleum": 1_000_000,
    "Hazardous Material": 1_000_000,
    "Oxygenates": 1_000_000,
    "Other": 1_000_000_000,
}
POUNDS_LIMIT = 1_000_000_000

CONVERSION_METHODS = [
    "Reported in gallons",
    "Converted from pounds (material density)",
    "Converted from pounds (petroleum default density)",
    "Not convertible (pounds, no liquid density)",
    "Unit not reported",
]

QUANTITY_STATUSES = ["Quantified", "Not Quantified", "Needs Review"]

_PLACEHOLDER = re.compile(r"^(\d)\1{5,}(\.0+)?$")


def _is_placeholder(values: pd.Series) -> pd.Series:
    """True for numbers made of one repeated digit with 6+ digits, e.g. 111111111."""
    text = values.map(lambda v: "" if pd.isna(v) else f"{v:.0f}" if float(v).is_integer() else str(v))
    return text.str.match(_PLACEHOLDER)


def density_for(material_name: pd.Series, material_family: pd.Series) -> tuple[pd.Series, pd.Series]:
    """Return (density, source) per row; source is 'material', 'petroleum default' or None."""
    names = material_name.astype("string").str.strip().str.lower()
    density = names.map(MATERIAL_DENSITY_LB_PER_GAL).astype("Float64")
    source = pd.Series(np.where(density.notna(), "material", None), index=names.index, dtype="object")

    use_default = density.isna() & (material_family == "Petroleum")
    density = density.mask(use_default, PETROLEUM_DEFAULT_DENSITY)
    source = source.mask(use_default, "petroleum default")
    return density, source


def standardise_quantities(df: pd.DataFrame) -> pd.DataFrame:
    """Add gallon-standardised quantity columns and quality flags. Returns a new frame."""
    out = df.copy()
    quantity = pd.to_numeric(out["Quantity"], errors="coerce").astype("Float64")
    recovered = pd.to_numeric(out["Recovered"], errors="coerce").astype("Float64")
    units = out["Units"].astype("string")

    density, density_source = density_for(out["Material Name"], out["Material Family"])
    is_gal = units == "Gallons"
    is_lb = units == "Pounds"
    lb_convertible = is_lb & density.notna()

    factor = pd.Series(pd.NA, index=out.index, dtype="Float64")
    factor = factor.mask(is_gal, 1.0)
    factor = factor.mask(lb_convertible, 1.0 / density)

    out["Quantity (gal)"] = (quantity * factor).round(3)
    out["Recovered (gal)"] = (recovered * factor).round(3)
    out["Density (lb/gal)"] = density.where(lb_convertible)

    out["Conversion Method"] = np.select(
        [
            is_gal,
            lb_convertible & (density_source == "material"),
            lb_convertible & (density_source == "petroleum default"),
            is_lb,
        ],
        CONVERSION_METHODS[:4],
        default=CONVERSION_METHODS[4],
    )

    gallon_limit = out["Material Family"].map(GALLON_LIMIT_BY_FAMILY).fillna(GALLON_LIMIT_BY_FAMILY["Other"])
    implausible = (
        _is_placeholder(quantity).fillna(False)
        | (out["Quantity (gal)"] > gallon_limit).fillna(False)
        | (is_lb & (quantity > POUNDS_LIMIT)).fillna(False)
    )
    out["Quantity Status"] = np.select(
        [implausible, quantity.isna() | (quantity == 0)],
        ["Needs Review", "Not Quantified"],
        default="Quantified",
    )

    out["Recovered Exceeds Quantity"] = ((recovered > quantity) & (quantity > 0)).fillna(False).astype("int8")
    return out


def add_analysis_columns(df: pd.DataFrame) -> pd.DataFrame:
    """Add Spill Year and Location Type, used for reporting."""
    out = df.copy()
    out["Spill Year"] = pd.to_datetime(out["Spill Date"], errors="coerce").dt.year.astype("Int64")
    county = out["County"].astype("string")
    out["Location Type"] = np.select(
        [
            county.str.contains("Indian Reservation", na=False),
            county.str.contains(r" - Region ", na=False),
        ],
        ["Indian Reservation", "Out of State"],
        default="New York County",
    )
    return out
