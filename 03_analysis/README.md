# Step 3: Analyses

[Back to project guide](../README.md)

Run commands from the project root, with `.venv` activated. Complete cleaning
first. Pooled and stratified Analysis 1 runs are complete and saved results have
been reviewed. Analyses 2 and 3 remain on hold.

## Analysis 1: Who gets rated?

Question: Is rating availability associated with observed hospital structure
within a defined study sample?

```bash
python 03_analysis/rating_coverage.py
```

Default settings: hospital type, minimum group size 30. The script runs the
main sample (Acute Care Hospitals and Critical Access Hospitals), then a
sensitivity sample adding Acute Care - Veterans Administration. These are
study populations, not an exhaustive determination of CMS eligibility.

The primary test is hospital type in the main sample. It is Pearson's chi-square
test without Yates' correction. Cramer's V summarizes association magnitude.
The VA sensitivity analysis changes sample composition; it is not an independent
replication and does not control for other hospital characteristics.

All hospital types remain in a separate descriptive table, even if no hospital
of that type has a rating. This retains the full coverage picture without making
the primary test mainly about types that have no ratings in this snapshot.

Optional exploratory comparisons:

```bash
python 03_analysis/rating_coverage.py --group-by ownership --cohort main with_va acute cah
python 03_analysis/rating_coverage.py --group-by emergency --cohort main with_va acute cah
```

The `--cohort` option accepts one or more of `main`, `with_va`, `acute`, and
`cah`. By default the script runs `main` and `with_va`. The `acute` and `cah`
options restrict the sample to the exact hospital type. Testing hospital type
inside either single-type sample returns no test, with a warning.

Do not select the smallest p-value as the primary result. These optional tests
are exploratory and their p-values are unadjusted for multiple comparisons.

## Small groups and validity

Group size here counts all hospitals in the selected sample, rated and unrated.
Groups below `min_group_n` are excluded from the test but remain in the coverage
table and exclusion report. We do not combine unrelated ownership groups merely
to improve a p-value. Analysis 2 will apply its group-size rule to rated hospitals,
so its exclusions may differ.

The default 30 is a stability rule, not a mathematical condition for chi-square.
Inspect minimum expected frequency and the number of expected cells below 5.
The script flags sparse expected counts instead of claiming the p-value is reliable.
It returns no test when fewer than two groups or only one outcome status remains.
See [SciPy documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.chi2_contingency.html).

For a later sensitivity check, for example:

```bash
python 03_analysis/rating_coverage.py --group-by ownership --min-group-n 50
```

Do not change the threshold only to obtain statistical significance.

## Outputs and checks

Files are saved under `results/analysis_1/`:

- `all_hospital_types.csv`: all hospitals, with rated/unrated counts and percentages.
- `external_reference.csv` and `.json`: full-snapshot star counts compared with the
  April 2026 CMS reference, including source and interpretation limits.
- `unrated_footnotes_by_type.csv`: full-snapshot counts by hospital type and exact
  footnote combination. Each hospital is counted once; `16, 23` stays a combination.
- `<group>_<cohort>_min<minimum>.csv`: coverage before small-group exclusions.
- `<group>_<cohort>_min<minimum>.json`: parameters, sample accounting, exclusions,
  test statistics, expected table, and warnings.

Each CSV row is one group. `rated_percent` has units 0 to 100.
In JSON, `statistics` is null if a test cannot be calculated. Expected table rows
follow `tested_groups`; columns follow `expected_columns`. Results are returned
as ordinary JSON-compatible values so the future API can reuse `rating_coverage`.
Schema version 2.0 adds an external reference, within-cohort unrated footnotes,
group-by-type composition, p-value notes, and log10(p) where finite. The CLI adds
a generation timestamp. Reference counts always use the full input snapshot,
whereas footnote and composition tables in each result use that result's cohort.
If `chi2.logsf` also underflows, `log10_p_value` is null so JSON never contains
Infinity. Numeric `p_value` retains the software output; use `p_value_display`
for reporting. We conservatively report p < 0.001 rather than claiming an exact
extreme tail probability from a returned zero.

The script checks unique hospital IDs, consistency of rating availability,
and that group counts add up. It does not require a previously reported external
rating total to match a different release. External totals are contextual checks,
not proof that this analysis is valid.

After running, examine sample sizes, exclusions, expected counts, Cramer's V,
and p-values together. Hospital-type association can still reflect reporting
requirements within the restricted sample. Independence between hospitals is an
assumption; common health-system membership may weaken it. This snapshot covers
registered hospitals rather than a random sample, so emphasize observed effect
sizes and avoid generalizing the p-values to all hospitals or future releases.

The coverage tables will support 100% stacked bars in the dashboard. Counts
must also be shown because percentages hide differences in group size. This
script prepares results; dashboard plotting will be implemented later.

## Later analyses

- Analysis 2: ownership-group rating distributions, Kruskal-Wallis, and an
  Acute Care sensitivity check.
- Analysis 3: L2-regularized logistic regression using hospital type, ownership
  group, emergency services, and region. Keep type to retain Acute/CAH information.
  Correlated features can share information; regularization does not establish
  unique or causal contributions. Validate with stratified CV and a majority
  baseline, using identical folds for the rating-derived feature comparison.

## Reviewed Analysis 1 results

Cleaning and the default analysis were run on December 11, 2026. The saved
coverage tables and cleaning log were reviewed. Cleaning retained 5,435 hospitals,
with 3,166 rated and 2,269 unrated; no invalid ratings or numeric conversion failures
were recorded. The cleaned file has 45 columns, including derived variables.

| Hospital type | Rated / total | Rated percent |
| --- | --- | --- |
| Acute Care Hospitals | 2,654 / 3,094 | 85.8% |
| Critical Access Hospitals | 400 / 1,386 | 28.9% |
| Acute Care - Veterans Administration | 112 / 132 | 84.8% |

Main sample: N=4,480, chi-square(1)=1429.18, p < 0.001, Cramer's V=0.565.
Minimum expected frequency was 441.17; no expected cells were below 5.
With VA: N=4,612, chi-square(2)=1457.42, p < 0.001, Cramer's V=0.562.
Minimum expected frequency was 41.39; no expected cells were below 5.
Neither run excluded small groups.

Rating availability differed substantially between Acute Care and CAH hospitals.
Adding VA hospitals produced a similar association magnitude, though it changes
the comparison from two types to three. Reporting rules and hospital composition
remain possible explanations; this does not show that type causes availability
or establish a missingness mechanism.

## Secondary pooled comparisons

| Comparison | Main tested N | Main V | With-VA tested N | With-VA V |
| --- | --- | --- | --- | --- |
| Ownership | 4,463 | 0.246 | 4,595 | 0.237 |
| Emergency services | 4,480 | 0.130 | 4,612 | 0.147 |

All four pooled p-values were below 0.001, and no expected cells were below 5.
Ownership tests excluded 17 Tribal hospitals from each cohort because their total
sample size was below 30. Emergency tests excluded no hospitals.
These are unadjusted exploratory comparisons, not independent causal effects.

The Federal group changes from 34 non-VA hospitals (12 rated, 35.3%) in `main`
to 166 hospitals (124 rated, 74.7%) in `with_va`. Similar overall V values do not
show that this group's coverage is stable. `group_type_composition` makes the
change explicit in each updated JSON.

## Hospital-type stratification

The coverage percentages below were checked directly against the raw snapshot.
Stratified statistical outputs have also been generated and reviewed.

| Ownership | Main pooled | Acute Care | CAH |
| --- | --- | --- | --- |
| Non-profit | 76.3% | 92.9% | 35.6% |
| For-profit | 65.7% | 70.1% | 20.3% |
| Government | 48.3% | 83.4% | 20.2% |

Government has a lower pooled coverage rate than For-profit, but higher coverage
within Acute Care. Of 919 Government hospitals, 510 are CAHs. The pooled
comparison mixes within-type differences with differences in type composition.
This is an aggregation reversal in the Acute comparison; it is not a strict
same-direction reversal across both strata, since CAH Government coverage remains
slightly below CAH For-profit coverage. Avoid labeling it a full Simpson's paradox.

For emergency services, pooled No/Yes coverage is 46.2%/69.8%, compared with
49.6%/89.3% in Acute Care and 22.5%/29.0% in CAH. The saved Acute result has V=0.324 and p < 0.001; the CAH result has V=0.024
and p=0.368. The CAH result does not prove no association, particularly with
only 40 hospitals in the No group. Separate significance tests do
not themselves constitute a formal test that associations differ across strata.

The Acute ownership analysis excludes Federal (25 hospitals) and Tribal groups
under the same total-group minimum of 30. Excluded groups remain in coverage tables.

## Unrated hospitals and reporting context

Among 986 unrated CAHs, exact footnote counts are 926 with code 16, 48 with code
5, and 12 with code 19. Across the full snapshot, 809 unrated hospitals carry code
19; 632 are Psychiatric hospitals. Do not attribute the CAH coverage difference
mainly to code 19. CMS code 16 records too few measures or measure groups; it does
not by itself identify why those measures are absent.

CAHs may voluntarily participate in Overall Star Ratings by submitting and
publicly reporting qualifying measures, as described in
[42 CFR 412.190](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol2/xhtml/CFR-2025-title42-vol2-part412-subpartI.html).
This supports reporting-policy context, not a causal explanation for every record.
Codes describe CMS-recorded explanations or caveats, not independently established
causes. See the [CMS footnote crosswalk](https://data.cms.gov/provider-data/dataset/y9us-9xdf).

## External reference comparison

[CMS's Overall Star Rating page](https://data.cms.gov/provider-data/topics/hospitals/overall-hospital-quality-star-rating)
reports the following April 2026 national star-category counts (checked December 11,
2026). The November counts were checked against the fixed raw snapshot.

| Stars | November snapshot | April reference | November minus April |
| --- | --- | --- | --- |
| 1 | 198 | 204 | -6 |
| 2 | 659 | 670 | -11 |
| 3 | 981 | 991 | -10 |
| 4 | 944 | 953 | -9 |
| 5 | 384 | 385 | -1 |
| Total rated | 3,166 | 3,203 | -37 |

The distributions are close. Differences are plausible because these are different
releases; this does not identify the exact reason for the 37-hospital discrepancy.
The five-category sum, 3,203, is the rated reference total; the page's N=4,609 is
not the rated total. No records are dropped or changed to force agreement. This
check complements ID validation, sample accounting, and expected-frequency checks;
it does not independently validate the inferential assumptions.

## Completed refresh and saved-output checks

The default type comparison and all requested pooled and stratified secondary
comparisons have been rerun. All 10 analysis JSON files now use schema 2.0.

| Comparison | Cohort | Tested N | Excluded N | Cramer's V | p | Minimum expected |
| --- | --- | --- | --- | --- | --- | --- |
| Ownership | Acute | 3,060 | 34 | 0.276 | < 0.001 | 56.00 |
| Ownership | CAH | 1,369 | 17 | 0.167 | < 0.001 | 20.06 |
| Emergency | Acute | 3,094 | 0 | 0.324 | < 0.001 | 39.25 |
| Emergency | CAH | 1,386 | 0 | 0.024 | 0.368 | 11.54 |

Acute ownership exclusions: 25 Federal and 9 Tribal hospitals. CAH ownership
exclusions: 9 Federal and 8 Tribal hospitals. These remain in the descriptive
coverage tables. No expected cell was below 5 in any of the 10 tests.

Saved-output checks confirmed that tested plus excluded counts equal cohort
counts, cohort plus outside-cohort counts equal 5,435, and group-type composition
counts equal each cohort's size. The within-cohort footnote counts equal its
unrated count. The full-snapshot footnote table sums to 2,269; the external
comparison sums to 3,166 snapshot-rated and 3,203 reference-rated hospitals.
These are accounting checks on saved outputs, not an independent recalculation
of every statistic or proof of the inferential assumptions.

The two hospital-type tests return numeric p=0 and null log10(p), with explicit
underflow notes. Report them as p < 0.001. Other tests retain finite p-values and
log10(p). No rerun is currently needed. Analyses 2 and 3 remain on hold.
