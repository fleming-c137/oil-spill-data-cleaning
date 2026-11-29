from spill_analysis.units import standardise_quantities
from spill_analysis.validation import run_checks


def failures(df):
    return {r.name for r in run_checks(df) if not r.passed}


def test_clean_frame_passes(frame):
    assert failures(frame({})) == set()


def test_standardised_frame_passes(frame):
    df = standardise_quantities(frame({}, {"Units": "Pounds", "Quantity": "61", "Material Name": "gasoline"}))
    assert failures(df.astype("string")) == set()


def test_missing_column_fails_fast(frame):
    df = frame({}).drop(columns=["Units"])
    results = run_checks(df)
    assert len(results) == 1 and not results[0].passed


def test_typo_in_category_is_caught(frame):
    df = frame({"Received Date": "2019-12-31", "Date Quality Status": "Received Before Spilll"})
    assert "'Date Quality Status' uses allowed categories" in failures(df)


def test_date_status_must_match_dates(frame):
    df = frame({"Close Date": "2019-01-01"})  # closed before the spill, but labelled complete
    assert "'Date Quality Status' matches the dates" in failures(df)


def test_unit_flag_must_agree(frame):
    df = frame({"Units": "Not Reported", "Unit Was Missing": "0"})
    assert "'Unit Was Missing' agrees with 'Units'" in failures(df)


def test_closure_status_must_agree(frame):
    df = frame({"Close Date": None, "Closure Status": "Closed", "Date Quality Status": "Complete Date Record"})
    assert "'Closure Status' agrees with 'Close Date'" in failures(df)


def test_negative_quantity_fails(frame):
    assert "'Quantity' is not negative" in failures(frame({"Quantity": "-5"}))


def test_duplicate_rows_fail(frame):
    assert "No fully duplicated rows" in failures(frame({}, {}))


def test_future_date_fails(frame):
    df = frame({"Spill Date": "2999-01-01", "Received Date": "2999-01-02", "Close Date": "2999-01-03"})
    assert "No spill dates in the future" in failures(df)
