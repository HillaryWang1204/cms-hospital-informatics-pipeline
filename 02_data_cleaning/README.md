# Step 2: Data cleaning

[Project guide](../README.md) | [Previous: acquisition](../01_data_acquisition/README.md) | [Next: analyses](../03_analysis/README.md)

## Purpose

Prepare consistent data for analysis while keeping the raw CSV unchanged. No
hospital rows are deleted.

## Cleaning rules

| Field or check | Rule |
| --- | --- |
| IDs and ZIP codes | Read as text to preserve leading zeros. Check ID uniqueness and format. |
| Whitespace | Remove leading and trailing spaces. |
| Missing values | Convert `Not Available`, `N/A`, and ordinary blank values to missing. |
| Footnotes | Keep blank as no footnote recorded; keep combined codes such as `16, 23` intact. |
| Birthing designation | Keep the source column; map blank to N in a new column, meaning no designation recorded. |
| Ratings and counts | Convert to numbers and record conversion failures. |
| Value ranges | Flag invalid ratings and set them to missing; stop for negative or noninteger counts. |

Valid ratings are 1-5. Facility IDs are six characters; the final character may
be F for federal hospitals. The snapshot contains 164 such IDs (132 VA and 32 DoD),
so a six-digit-only check would wrongly reject valid hospitals. ZIP codes must
have five digits.

A blank birthing designation does not establish poor care or whether the hospital
offers maternity services. Missingness counts follow the field-specific rules
above, rather than treating every blank as unknown.

## Added columns

| Column | Meaning |
| --- | --- |
| `rating_invalid` | Rating is outside the valid numeric values. |
| `rating_available` | A valid rating is present. |
| `birthing_designation` | Y = recorded designation; N = no designation recorded. |
| `ownership_group` | Non-profit, For-profit, Government, Federal, Tribal, Other, or Unknown. |
| `region` | Four Census regions, with territories listed separately. |
| `coverage_main_sample` | Acute Care or Critical Access Hospital (CAH). |
| `coverage_with_va_sample` | Main sample plus Veterans Health Administration (VA) hospitals. |

Original ownership labels are retained. The two sample flags select study
populations, not official CMS eligibility categories. `Territories` groups PR,
GU, VI, AS, and MP; it is a project category, not a fifth Census region.
See [Census geography definitions](https://tigerweb.geo.census.gov/tigerwebmain/TIGERweb_geography_details.html).
Footnotes provide context and are not model predictors; see the [CMS crosswalk](https://data.cms.gov/provider-data/dataset/y9us-9xdf).

## Results

Cleaning retains 5,435 rows and adds seven columns, giving 45 columns in total.
There are 3,166 rated and 2,269 unrated hospitals. No duplicate IDs, numeric
conversion failures, invalid ratings, or invalid counts were found.

## Run and outputs

From the project root, with `.venv` activated:

```bash
python 02_data_cleaning/clean.py
```

Input: `data/raw/Hospital_General_Information_2.csv`.

| Output | Purpose |
| --- | --- |
| `data/processed/hospitals_clean.parquet` | Typed data for analysis. |
| `data/metadata/cleaning_log.csv` | Steps, row counts, affected counts, and decisions. |
| `data/metadata/missingness.csv` | Missing count and percentage for each source column. |
| `data/metadata/rating_coverage_by_type.csv` | Rated/unrated counts by hospital type. |
| `data/metadata/rating_footnotes.csv` | Counts by rating availability and footnote combination. |

Rerunning rebuilds these derived files. In the log, affected counts refer to rows
or cells as stated in each note; they are not necessarily counts of removed rows.
