# Spill Incident Records: Data Cleaning and Feature Engineering

Cleaning and preprocessing of a public record of petroleum and hazardous-material spills (571,695 rows), prepared for exploratory analysis and dashboard reporting.

**Author:** Fleming Olabisi Airunugba
**Tools:** Python, pandas, NumPy, Jupyter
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

## Repository structure

```
oil-spill-data-cleaning/
|-- notebooks/
|   `-- oil_spill_cleaning.ipynb
|-- data/
|   `-- README.md        # how to get the raw data
|-- requirements.txt
`-- README.md
```

## How to reproduce

1. Download the dataset from Data.gov (see `data/README.md`) and save it as `data/raw/oil_spill_dataset.csv`.
2. Install the dependencies: `pip install -r requirements.txt`
3. Open `notebooks/oil_spill_cleaning.ipynb` and run all cells. The cleaned file is written to `data/processed/oil_spill_cleaned.csv`.

The raw and cleaned files (about 120 MB each) are larger than GitHub's file size limit, so they are not included in this repository.

## Possible next steps

- Standardise unit values so quantities can be converted to a common unit and compared.
- Build an exploratory dashboard of spills by county, material and environmental receptor.
- Add automated validation checks so the cleaning can be re-run on new releases.
