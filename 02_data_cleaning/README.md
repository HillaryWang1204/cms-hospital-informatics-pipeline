# Step 2: Data cleaning

[Back to project guide](../README.md)

First complete [Step 1](../01_data_acquisition/README.md). Run all commands from the project root with the virtual environment activated.

## Cleaning

```bash
python 02_data_cleaning/clean.py
```

Outputs:

- `data/processed/hospitals_clean.parquet`
- `data/metadata/cleaning_log.csv`
- `data/metadata/missingness.csv`
- `data/metadata/rating_coverage_by_type.csv`
- `data/metadata/rating_footnotes.csv`

Cleaning can be rerun to rebuild these derived files. The raw CSV is unchanged.
IDs and ZIP codes remain text. Missing-value handling depends on the column:
blank footnotes mean no footnote recorded and remain blank. The original birthing
designation is retained; a new `birthing_designation` column maps Y to Y and
blank to N (no designation recorded). N does not imply poor maternity care or
that the hospital offers maternity services. Other blank values, `Not Available`,
and `N/A` become missing values. The missingness report counts missing values
after these rules, not every blank cell in the source.

The script checks ID uniqueness and ID/ZIP format (Facility IDs are six
characters; the 164 VA and DoD hospitals use federal IDs ending in `F`, such as
`01014F`), converts rating and measure
counts to numbers, logs conversion failures, and checks value ranges. Invalid
numeric ratings are flagged and set to missing; invalid counts stop processing.
Original ownership categories remain alongside a grouped ownership column.
No hospital rows are removed. Log counts refer to cells or rows as stated in
each note, and are not all counts of removed rows.

The `region` column maps the 50 states and DC to the four Census regions.
PR, GU, VI, AS, and MP are grouped as `Territories`, a project-specific category,
not an official fifth Census region. See the
[Census geography definitions](https://tigerweb.geo.census.gov/tigerwebmain/TIGERweb_geography_details.html).

## Analysis decisions before implementation

1. Rating coverage: show all hospital types descriptively. The main association
   tests will use Acute Care Hospitals and Critical Access Hospitals; a sensitivity
   analysis adds Acute Care - Veterans Administration. These flags define study
   samples, not a verified list of every CMS eligibility rule. Report exclusions,
   expected frequencies, and effect sizes. Do not describe association as causation.
2. Rating distributions: use rated hospitals, compare ownership groups, and repeat
   the analysis among Acute Care Hospitals. Document small-group exclusions.
3. High-rating classification: use hospital type, ownership group, emergency services,
   and region for the primary structural model with L2 regularization. Retain type
   to preserve Acute Care versus CAH information. Treat coefficients as conditional model
   terms, not causal effects. Birthing designation is reserved for an optional
   sensitivity analysis because it also reflects service mix and program participation.
   Validate with stratified cross-validation and a baseline. Use the same folds
   for the separate rating-derived feature comparison. No future prediction claim.

Rating footnotes are explanatory metadata, not predictors: they directly relate
to the availability and construction of the outcome. Keep comma-separated codes
such as `16, 23` intact in the cleaning output. The
[CMS Footnote Crosswalk](https://data.cms.gov/provider-data/dataset/y9us-9xdf)
explains 16 (too few measures or groups), 19 (IQR/OQR participation restriction),
and 22 (no Overall Star Rating for DoD hospitals). A type with zero rated hospitals
in this snapshot is not by itself proof of a formal exclusion rule.

CMS public data contain hospital-level information rather than patient records.
Attribute the source to CMS. See
[CMS data use information](https://data.cms.gov/provider-data/topics/hospitals/about-data).
