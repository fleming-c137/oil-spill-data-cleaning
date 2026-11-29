import pytest

from spill_analysis.units import add_analysis_columns, standardise_quantities


def test_gallons_are_unchanged(frame):
    out = standardise_quantities(frame({"Quantity": "25.0"}))
    assert out.loc[0, "Quantity (gal)"] == 25.0
    assert out.loc[0, "Conversion Method"] == "Reported in gallons"
    assert out.loc[0, "Quantity Status"] == "Quantified"


def test_pounds_converted_with_material_density(frame):
    out = standardise_quantities(frame({"Units": "Pounds", "Quantity": "61.0", "Recovered": "6.1",
                                        "Material Name": "gasoline"}))
    assert out.loc[0, "Quantity (gal)"] == pytest.approx(10.0)
    assert out.loc[0, "Recovered (gal)"] == pytest.approx(1.0)
    assert out.loc[0, "Density (lb/gal)"] == 6.1
    assert out.loc[0, "Conversion Method"] == "Converted from pounds (material density)"


def test_unlisted_petroleum_uses_default_density(frame):
    out = standardise_quantities(frame({"Units": "Pounds", "Quantity": "72.0",
                                        "Material Name": "unknown petroleum"}))
    assert out.loc[0, "Quantity (gal)"] == pytest.approx(10.0)
    assert out.loc[0, "Conversion Method"] == "Converted from pounds (petroleum default density)"


def test_non_liquid_pounds_are_not_converted(frame):
    out = standardise_quantities(frame({"Units": "Pounds", "Quantity": "50.0",
                                        "Material Name": "asbestos", "Material Family": "Hazardous Material"}))
    assert out["Quantity (gal)"].isna().all()
    assert out.loc[0, "Conversion Method"] == "Not convertible (pounds, no liquid density)"


def test_missing_unit_is_not_guessed(frame):
    out = standardise_quantities(frame({"Units": "Not Reported", "Unit Was Missing": "1"}))
    assert out["Quantity (gal)"].isna().all()
    assert out.loc[0, "Conversion Method"] == "Unit not reported"


@pytest.mark.parametrize(
    "overrides, status",
    [
        ({"Quantity": "0.0"}, "Not Quantified"),
        ({"Quantity": "999999.0"}, "Needs Review"),
        ({"Quantity": "111111111.0", "Units": "Pounds", "Material Name": "unknown material",
          "Material Family": "Other"}, "Needs Review"),
        ({"Quantity": "5000000.0"}, "Needs Review"),
        ({"Quantity": "5000000.0", "Material Name": "raw sewage", "Material Family": "Other"}, "Quantified"),
        ({"Quantity": "1.0e11", "Units": "Pounds", "Material Name": "food waste",
          "Material Family": "Other"}, "Needs Review"),
    ],
)
def test_quantity_status(frame, overrides, status):
    assert standardise_quantities(frame(overrides)).loc[0, "Quantity Status"] == status


def test_recovered_exceeds_quantity_flag(frame):
    out = standardise_quantities(frame({"Quantity": "5.0", "Recovered": "8.0"}, {"Quantity": "5.0", "Recovered": "2.0"}))
    assert out["Recovered Exceeds Quantity"].tolist() == [1, 0]


def test_location_type_and_year(frame):
    out = add_analysis_columns(frame(
        {"County": "Albany"},
        {"County": "New Jersey - Region 2", "Spill Date": "1999-05-05"},
        {"County": "Tuscarora Indian Reservation"},
    ))
    assert out["Location Type"].tolist() == ["New York County", "Out of State", "Indian Reservation"]
    assert out["Spill Year"].tolist() == [2020, 1999, 2020]
