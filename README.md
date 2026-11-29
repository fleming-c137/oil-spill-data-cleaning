# Spill Incident Records: Data Cleaning and Feature Engineering

Cleaning and preprocessing of a public record of petroleum and hazardous-material spills (571,695 rows), prepared for exploratory analysis and dashboard reporting.

**Dashboard:** https://fleming-c137.github.io/oil-spill-data-cleaning/

**Author:** Fleming Olabisi Airunugba
**Tools:** Python, pandas, NumPy, Jupyter, Plotly, pytest, GitHub Actions
**Data source:** Data.gov, Spill Incidents (New York State Department of Environmental Conservation)

## Objective

Turn the raw spill dataset into a consistent, validated table. Each record holds administrative details (spill number, facility name), location, spill and close dates, source and cause, material spilled, quantity spilled and recovered, units, and any affected water body.

## Data quality issues found

| Issue | Scale |
|---|---|
| Missing `Waterbody` values | 523,832 rows (91.63%) |
| Missing `Units` values | 119,798 rows (20.95%) |
| Missing `Close Date` | 12,192 rows (2.13%) |
| Quantities stored as text with thousands separators | `Quantity`, `Recovered` |
| Received date earlier than spill date | 1,604 rows |
| Close date earlier than spill date | 417 rows |
| Close date earlier than received date | 2,584 rows |
| Free-text `Waterbody` entries with misspellings and inconsistent naming | e.g. "GRONDWATER", "UNKOWN", "KILL VAN KULL" |

## Method

1. **Safe loading.** Read every column as a string first, so no values are lost to type-conversion errors, then converted numeric and date columns on purpose, coercing invalid values to null.
2. **Missing-value profiling.** Counted missing values and their percentage per column after standardising blank strings to null.
3. **Column decisions.**
   - Dropped `Street 2` and `ZIP Code`. `Street 1`, `Locality` and `County` already give enough location detail.
   - Dropped 6 rows with no facility name, after checking that they held no other useful data.
   - Filled missing `Street`, `Locality` and `Units` with "Not Reported" instead of guessing values. Added a `Unit Was Missing` flag column.
4. **Feature engineering: `Environmental Receptor`.** A missing `Waterbody` usually means no water body was affected or none was reported, so it is not an error. The free-text field was normalised and classified into 12 categories using regular expressions and `np.select`: Not Reported, Multiple/Various, Wetland, Drainage/Infrastructure, Groundwater, Coastal/Marine, River/Stream, Lake/Pond, Land/Soil, Air/Atmosphere, Unspecified Surface Water, and Other/Unclear. The regex patterns were drafted with AI assistance and checked by hand against the observed values.
5. **Date validation.** Logically impossible date orders were flagged in a `Date Quality Status` column instead of being deleted, so analysts can decide how to treat them. A `Closure Status` column separates closed cases from open or unreported ones.
6. **Export.** Saved the result as a clean CSV with ISO dates.

## Unit standardisation

Quantities are recorded in gallons (432,013 rows), pounds (19,884) or with no unit (119,798). `src/spill_analysis/units.py` adds a gallon figure without overwriting the original columns:

- Gallons are kept as they are.
- Pounds of a liquid are divided by the material's density (for example gasoline 6.1 lb/gal, #2 fuel oil 7.2, #6 fuel oil 8.2, sewage 8.34). Petroleum products without a listed density use 7.2 lb/gal.
- Pounds of solids and gases (asbestos, refrigerants, natural gas) cannot be turned into gallons, so their gallon value stays empty.
- A missing unit is never guessed.

Each row also gets a `Conversion Method` and a `Quantity Status`:

| Quantity status | Rows | Meaning |
|---|---|---|
| Quantified | 268,136 | A usable amount above zero |
| Not Quantified | 303,540 | Zero or missing. In this dataset 0 usually means "not measured", not "nothing spilled" |
| Needs Review | 19 | Placeholder values such as 999999 or 111111111, petroleum spills over 1 million gallons, or more than 1 billion pounds |

A separate `Recovered Exceeds Quantity` flag marks 247 rows where more was recovered than spilled.

## Dashboard

`scripts/build_dashboard.py` summarises the standardised table and writes `docs/index.html`, a single interactive page (Plotly.js) that GitHub Pages serves. It shows incidents per year, the top counties, materials, environmental receptors and contributing factors, the largest volumes by material, and a data quality summary. It can be filtered by material family, every chart has a table view, and it supports light and dark mode.

Incidents are counted by unique spill number (541,740), since one incident can list several materials (571,695 rows). Sewage and wastewater overflows (about 460 million gallons) are reported separately from the volume chart because they are far larger than any other spill type.

## Validation

`src/spill_analysis/validation.py` holds 37 automated checks: required columns, missing values, duplicate rows, allowed category values, valid ISO dates, `Date Quality Status` recomputed from the dates, flag columns agreeing with the data, non-negative quantities, and consistency of the gallon conversion. `scripts/validate_data.py` runs them on the output files and exits with an error if any fail.

The checks found that an earlier saved copy of the cleaned CSV still had a misspelt category (`Received Before Spilll`) on 1,604 rows. That copy was out of date compared with the notebook, which spells it correctly. Running the notebook from the top also exposed a pandas indexing bug in one exploratory cell, which is now fixed, so the notebook reproduces from start to finish.

Unit tests in `tests/` use small made-up tables, so they run on GitHub Actions on every push without needing the 120 MB dataset.

## Repository structure

```
oil-spill-data-cleaning/
|-- notebooks/
|   `-- oil_spill_cleaning.ipynb    # cleaning and feature engineering
|-- src/spill_analysis/
|   |-- units.py                    # unit standardisation and quantity flags
|   `-- validation.py               # data quality checks
|-- scripts/
|   |-- standardise_units.py
|   |-- validate_data.py
|   |-- build_dashboard.py
|   `-- dashboard_template.html
|-- docs/
|   `-- index.html                  # the dashboard (GitHub Pages)
|-- tests/                          # pytest unit tests
|-- data/
|   `-- README.md                   # how to get the raw data
|-- .github/workflows/tests.yml
|-- requirements.txt
`-- README.md
```

## How to reproduce

1. Download the dataset from Data.gov (see `data/README.md`) and save it as `data/raw/oil_spill_dataset.csv`.
2. Install the dependencies: `pip install -r requirements.txt`
3. Run the pipeline from the repository root:

```
jupyter nbconvert --to notebook --execute --inplace notebooks/oil_spill_cleaning.ipynb
python scripts/standardise_units.py
python scripts/validate_data.py
python scripts/build_dashboard.py
pytest
```

The notebook writes `data/processed/oil_spill_cleaned.csv`, the standardisation step writes `data/processed/oil_spill_standardised.csv`, and the dashboard is written to `docs/index.html`. The data files (about 120 MB each) are larger than GitHub's file size limit, so they are not included in this repository.

## Possible next steps

- Map incidents by county with a choropleth, or by facility location if coordinates can be joined from another DEC dataset.
- Review the 19 records flagged `Needs Review` against DEC case notes.
- Model which factors predict long time-to-close.
