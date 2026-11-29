"""Automated data quality checks for the cleaned and standardised spill tables.

Each check returns a ``CheckResult``. ``run_checks`` runs every check that
applies to the columns present, so the same function validates both the
cleaned file and the standardised file.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np
import pandas as pd

from .units import CONVERSION_METHODS, QUANTITY_STATUSES

CLEANED_COLUMNS = [
    "Spill Number", "Program Facility Name", "Street", "Locality", "County",
    "SWIS Code", "DEC Region", "Spill Date", "Received Date", "Contributing Factor",
    "Waterbody", "Environmental Receptor", "Source", "Close Date", "Material Name",
    "Material Family", "Quantity", "Units", "Recovered", "Unit Was Missing",
    "Date Quality Status", "Closure Status",
]

ALLOWED_VALUES = {
    "Units": {"Gallons", "Pounds", "Not Reported"},
    "Material Family": {"Petroleum", "Other", "Hazardous Material", "Oxygenates"},
    "Closure Status": {"Closed", "Open or Not Reported"},
    "Date Quality Status": {
        "Complete Date Record", "Received Before Spill", "Closed Before Spill",
        "Closed Before Received", "Spill Date Missing", "Received Date Missing",
    },
    "Environmental Receptor": {
        "Not Reported", "Multiple/Various", "Wetland", "Drainage/Infrastructure",
        "Groundwater", "Coastal/Marine", "River/Stream", "Lake/Pond", "Land/Soil",
        "Air/Atmosphere", "Unspecified Surface Water", "Other/Unclear",
    },
    "DEC Region": {str(i) for i in range(1, 10)},
    "Conversion Method": set(CONVERSION_METHODS),
    "Quantity Status": set(QUANTITY_STATUSES),
}

NO_NULL_COLUMNS = [
    "Spill Number", "Program Facility Name", "Street", "Locality", "County",
    "Material Name", "Material Family", "Units", "Date Quality Status", "Closure Status",
    "Environmental Receptor",
]


@dataclass
class CheckResult:
    name: str
    passed: bool
    detail: str = ""

    def __str__(self) -> str:
        mark = "PASS" if self.passed else "FAIL"
        return f"[{mark}] {self.name}" + (f": {self.detail}" if self.detail else "")


def _result(name: str, bad: int, what: str) -> CheckResult:
    return CheckResult(name, bad == 0, f"{bad:,} {what}" if bad else "")


def check_columns(df: pd.DataFrame) -> list[CheckResult]:
    missing = [c for c in CLEANED_COLUMNS if c not in df.columns]
    return [CheckResult("Required columns present", not missing, f"missing {missing}" if missing else "")]


def check_not_empty(df: pd.DataFrame, min_rows: int = 1) -> list[CheckResult]:
    return [CheckResult("Table has rows", len(df) >= min_rows, f"{len(df):,} rows")]


def check_no_nulls(df: pd.DataFrame) -> list[CheckResult]:
    return [
        _result(f"No missing values in '{c}'", int(df[c].isna().sum()), "missing")
        for c in NO_NULL_COLUMNS if c in df.columns
    ]


def check_no_duplicate_rows(df: pd.DataFrame) -> list[CheckResult]:
    return [_result("No fully duplicated rows", int(df.duplicated().sum()), "duplicates")]


def check_allowed_values(df: pd.DataFrame) -> list[CheckResult]:
    results = []
    for col, allowed in ALLOWED_VALUES.items():
        if col not in df.columns:
            continue
        values = df[col].dropna().astype(str)
        bad = values[~values.isin(allowed)]
        detail = f"{len(bad):,} rows, e.g. {sorted(bad.unique())[:5]}" if len(bad) else ""
        results.append(CheckResult(f"'{col}' uses allowed categories", bad.empty, detail))
    return results


def _dates(df: pd.DataFrame, col: str) -> pd.Series:
    return pd.to_datetime(df[col], format="%Y-%m-%d", errors="coerce")


def check_dates(df: pd.DataFrame) -> list[CheckResult]:
    results = []
    for col in ["Spill Date", "Received Date", "Close Date"]:
        unparseable = df[col].notna() & _dates(df, col).isna()
        results.append(_result(f"'{col}' is a valid ISO date", int(unparseable.sum()), "unparseable"))

    spill, received, close = (_dates(df, c) for c in ["Spill Date", "Received Date", "Close Date"])
    expected = np.select(
        [received < spill, close < spill, close < received, spill.isna(), received.isna()],
        ["Received Before Spill", "Closed Before Spill", "Closed Before Received",
         "Spill Date Missing", "Received Date Missing"],
        default="Complete Date Record",
    )
    mismatch = int((df["Date Quality Status"].astype(str) != expected).sum())
    results.append(_result("'Date Quality Status' matches the dates", mismatch, "rows disagree"))

    future = int((spill > pd.Timestamp.today().normalize()).sum())
    results.append(_result("No spill dates in the future", future, "future dates"))
    return results


def check_flags(df: pd.DataFrame) -> list[CheckResult]:
    unit_flag = df["Unit Was Missing"].astype(str) == "1"
    unit_bad = int((unit_flag != (df["Units"] == "Not Reported")).sum())
    closed_bad = int(((df["Closure Status"] == "Closed") != df["Close Date"].notna()).sum())
    return [
        _result("'Unit Was Missing' agrees with 'Units'", unit_bad, "rows disagree"),
        _result("'Closure Status' agrees with 'Close Date'", closed_bad, "rows disagree"),
    ]


def check_quantities(df: pd.DataFrame) -> list[CheckResult]:
    results = []
    for col in ["Quantity", "Recovered"]:
        values = pd.to_numeric(df[col], errors="coerce")
        results.append(_result(f"'{col}' is numeric", int((df[col].notna() & values.isna()).sum()), "non-numeric"))
        results.append(_result(f"'{col}' is not negative", int((values < 0).sum()), "negative"))
    return results


def check_standardised(df: pd.DataFrame) -> list[CheckResult]:
    """Checks for the columns added by units.standardise_quantities."""
    if "Quantity (gal)" not in df.columns:
        return []
    qty = pd.to_numeric(df["Quantity"], errors="coerce")
    gal = pd.to_numeric(df["Quantity (gal)"], errors="coerce")
    is_gal = df["Units"] == "Gallons"
    converted = df["Conversion Method"].astype(str).str.startswith("Converted")
    no_gal_expected = ~(is_gal | converted)
    return [
        _result("Gallon rows are unchanged", int((is_gal & ((gal - qty).abs() > 1e-6)).sum()), "rows changed"),
        _result("Converted rows have a gallon value", int((converted & gal.isna()).sum()), "missing"),
        _result("Unconvertible rows have no gallon value", int((no_gal_expected & gal.notna()).sum()), "unexpected values"),
        _result("'Quantity (gal)' is not negative", int((gal < 0).sum()), "negative"),
    ]


ALL_CHECKS: list[Callable[[pd.DataFrame], list[CheckResult]]] = [
    check_columns,
    check_not_empty,
    check_no_nulls,
    check_no_duplicate_rows,
    check_allowed_values,
    check_dates,
    check_flags,
    check_quantities,
    check_standardised,
]


def run_checks(df: pd.DataFrame) -> list[CheckResult]:
    first = check_columns(df)
    if not first[0].passed:
        return first
    results: list[CheckResult] = []
    for check in ALL_CHECKS:
        results.extend(check(df))
    return results
