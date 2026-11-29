import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


def make_row(**overrides) -> dict:
    row = {
        "Spill Number": "0000001",
        "Program Facility Name": "TEST SITE",
        "Street": "1 MAIN ST",
        "Locality": "ALBANY",
        "County": "Albany",
        "SWIS Code": "0101",
        "DEC Region": "4",
        "Spill Date": "2020-01-01",
        "Received Date": "2020-01-02",
        "Contributing Factor": "Equipment Failure",
        "Waterbody": pd.NA,
        "Environmental Receptor": "Not Reported",
        "Source": "Private Dwelling",
        "Close Date": "2020-01-10",
        "Material Name": "#2 fuel oil",
        "Material Family": "Petroleum",
        "Quantity": "10.0",
        "Units": "Gallons",
        "Recovered": "0.0",
        "Unit Was Missing": "0",
        "Date Quality Status": "Complete Date Record",
        "Closure Status": "Closed",
    }
    row.update(overrides)
    return row


@pytest.fixture
def frame():
    """Build a string-typed DataFrame from row override dicts."""

    def _frame(*rows: dict) -> pd.DataFrame:
        return pd.DataFrame([make_row(**r) for r in rows]).astype("string")

    return _frame
