# Who Gets Rated, and Can Hospital Characteristics Distinguish High Ratings?

**CMS Hospital General Information: an end-to-end informatics pipeline**  
Design document · December 14, 2026

[Project guide](../README.md) · [Online dashboard](https://cms-hospital-dashboard-onhg.onrender.com) · [API documentation](https://cms-hospital-api-cd55.onrender.com/docs)

## 1. Project purpose

This project asks three questions: which hospitals receive a CMS star rating,
whether ratings differ across ownership groups, and whether hospital structural
characteristics distinguish high-rated hospitals. These questions are connected:
a comparison of rating levels can be misleading if the hospitals that receive
ratings are already a selected group.

The system includes data acquisition, cleaning, three analyses, a FastAPI service,
and a Streamlit dashboard. Each analysis is available through both the API and
dashboard. The aim is an understandable, reproducible pipeline, not a clinical
decision tool or a model of future hospital performance.

```text
Official CMS CSV -> unchanged raw snapshot -> cleaning -> typed Parquet
                                                      -> analyses -> saved results
                                                      -> FastAPI -> Streamlit
```

The dashboard makes HTTP requests to the API. It does not read local datasets,
run statistical tests, or train models. Analysis 1 and 2 use shared Python
functions; Analysis 3 serves precomputed model results to keep requests fast.

## 2. Dataset, permission, and provider quality

One row represents a hospital in CMS's Hospital General Information dataset.
Fields include identifiers, location, hospital type, ownership, emergency
services, overall star rating, quality-measure counts, and reporting footnotes.
The data are interesting because missing ratings have institutional meaning,
star ratings are ordered rather than continuous, and some potential model inputs
are closely related to how the outcome is constructed.

| Snapshot property | Value |
| --- | --- |
| Dataset ID | `xubh-q36u` |
| Release / modification date | November 12, 2026 / October 26, 2026 |
| Official file | `Hospital_General_Information_2.csv` |
| Raw dimensions | 5,435 rows × 38 columns |
| Cleaned dimensions | 5,435 rows × 45 columns |
| Rated / unrated | 3,166 / 2,269 hospitals |

CMS provides official metadata, a data dictionary, and footnote definitions.
The [metadata API](https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/xubh-q36u)
identifies the release and download URL. The
[CMS data dictionary](https://data.cms.gov/provider-data/sites/default/files/data_dictionaries/hospital/HOSPITAL_Data_Dictionary.pdf)
states that public reporting data are public domain and that hospital reporting
sites are typically refreshed quarterly, although schedules and individual
measures can vary. This is a useful source, but official publication does not
remove missingness, reporting limitations, or changes in methodology.

These are public hospital-level records, not patient-level records or PHI.
CMS is credited as the source. Missing ratings are not labeled as poor care,
ownership associations are not treated as causal, and results are not presented
as government endorsement or recommendations for choosing treatment.

For stability, the project fixes one release instead of querying the newest
data at every run. The current metadata endpoint and dictionary may change later;
the retained source file, recorded dates, and hash identify the study input.
Future data updates require a new reviewed snapshot and regenerated results.

## 3. Acquisition and storage

The study file was downloaded from the
[CMS dataset page](https://data.cms.gov/provider-data/dataset/xubh-q36u) using
**Download full dataset**, after an initial local programmatic request returned
HTTP 403. The acquisition script imported that browser-downloaded CSV.
Automatic acquisition is optional: `--download` checks the release in CMS metadata
and reads its listed CSV URL. A metadata-listed URL can fail or change and is
not a guarantee of direct access. Manual import does not claim that the browser
used that particular resource URL.
Both paths check required columns, row field counts, and the expected SHA256:

```text
ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559
```

The original filename is preserved at `data/raw/Hospital_General_Information_2.csv`.
The script refuses to overwrite an existing snapshot. `snapshot.json` records
the source, release, dimensions, hash, and import information. The manual browser
download time is unknown; the file import time is recorded separately. A hash
checks file identity, not whether every published value is correct.

| Format | Use and reason | Tradeoff |
| --- | --- | --- |
| Raw CSV | Preserve the official input unchanged; easy to inspect and share. | Types must be interpreted on reading. |
| Cleaned Parquet | Preserve text IDs, numeric fields, and booleans; compact analytical input. | Requires a Parquet reader and is less convenient to inspect by hand. |
| CSV logs/results | Inspect cleaning decisions, counts, fold scores, and detailed outputs. | Related tables need filenames and parameters to remain organized. |
| JSON metadata/results | Store parameters, nested statistics, warnings, and API responses. | Large row-level arrays increase payload size. |

The raw file is about 1.46 MB and cleaned Parquet about 0.43 MB. A database was
not necessary for one 5,435-hospital snapshot. Model summaries stay in compact
JSON; OOF predictions and ROC points are separate CSVs. Git retains raw bytes
without line-ending conversion so the source hash remains reproducible.

## 4. Cleaning decisions and information costs

Cleaning preserves every hospital row. It standardizes values, checks validity,
and adds seven derived columns. The original CSV remains available to audit
every transformation.

| Decision | Benefit | Cost or assumption |
| --- | --- | --- |
| Read all fields as text, then convert ratings/counts | Preserve ID and ZIP leading zeros while giving analytical fields numeric types. | Conversion must be checked rather than inferred silently. |
| Trim outer spaces and standardize ordinary missing tokens | Avoid artificial categories and inconsistent missing representations. | Cleaned fields no longer retain which missing token was used; the raw file does. |
| Keep blank footnotes; preserve combined codes | Blank means no footnote recorded, not an unknown rating. | Codes still require CMS definitions; they do not establish causes. |
| Add birthing designation Y/N; retain the source column | Distinguish a recorded designation from no designation recorded. | N does not establish maternity-service availability or poor quality; this field is not a main model input. |
| Group ownership; keep original labels | Make comparisons readable and avoid many tiny groups. | Broad groups hide differences within ownership types. |
| Map states to four Census regions; list territories separately | Add a simple geographic feature. | Regions hide within-region differences; Territories is a project category, not an official fifth Census region. |
| Keep missing ratings | Retain the population needed to study rating availability. | Rating-level analyses must use selected rated-only samples. |
| Exclude small groups only at analysis time | Avoid relying on very small comparisons while showing their descriptive data. | Inference does not represent excluded groups; the default minimum of 30 is a stability choice. |

The [Census geography definitions](https://tigerweb.geo.census.gov/tigerwebmain/TIGERweb_geography_details.html)
support the region mapping. Added fields record rating validity/availability,
birthing designation, ownership group, region, and two study-sample flags.
These sample flags are not an official CMS eligibility classification.

Checks cover missing/duplicate IDs, ID/ZIP formats, failed numeric conversions,
ratings outside 1–5, and negative or noninteger counts. Invalid numeric ratings
are flagged and set to missing; invalid IDs or counts stop processing for review.
No such errors remained in this snapshot. The cleaning log records 28,167 cells
standardized as missing and 3,193 source birthing blanks mapped in a derived column;
these are cell counts, not removed hospitals.

One failed initial check was informative: requiring six numeric ID digits rejected
164 legitimate federal IDs ending in F. After review, the rule was changed to five
digits followed by a digit or F. Those hospitals were retained. This is a limitation
of the validation rule, not evidence that the source records were wrong.

## 5. Analysis 1: who receives a rating?

**Method.** The main comparison uses Acute Care and Critical Access Hospitals
(CAH). It applies Pearson's chi-square test without Yates' correction and reports
Cramér's V, expected counts, and exclusions. The minimum group size counts both
rated and unrated hospitals. Adding Veterans Health Administration (VA) hospitals
and separating Acute from CAH provide checks on sample composition. Ownership
and emergency-service tests are exploratory, without multiple-testing correction.
[SciPy documents the test and expected-frequency checks](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.chi2_contingency.html).

| Type | Rated / total | Coverage |
| --- | --- | --- |
| Acute Care | 2,654 / 3,094 | 85.8% |
| CAH | 400 / 1,386 | 28.9% |
| VA | 112 / 132 | 84.8% |

For Acute + CAH, χ²(1)=1429.18, p<0.001, V=0.565, N=4,480. Adding VA gives
V=0.562, N=4,612. None of the ten coverage tests has an expected cell below 5.
The software returns zero for the two extreme type-test p-values; these are
reported as p<0.001, not exact zero probabilities.

**What changed under restriction?** Government coverage is below For-profit in
the combined sample (48.3% vs 65.7%) but above it within Acute (83.4% vs 70.1%).
Of 919 Government hospitals, 510 are CAHs. Emergency-service V is 0.324 within
Acute but 0.024 within CAH (p=0.368). These results show why pooled associations
need composition checks. They do not prove causation, equivalence in CAH, or a
formal interaction. This is not a full same-direction Simpson reversal in both strata.

Ownership tests exclude 17 Tribal hospitals in each combined sample; Acute
excludes Federal 25 and Tribal 9; CAH excludes Federal 9 and Tribal 8. Other tests
exclude no small groups. Adding VA also changes Federal membership from 34 to
166 hospitals, so similar overall V values do not establish stable group composition.

**Validation and reporting context.** Among 986 unrated CAHs, 926 have footnote
16 (too few measures/groups), 48 have code 5, and 12 have code 19.
[CMS footnotes](https://data.cms.gov/provider-data/dataset/y9us-9xdf) explain the
reported codes; they do not identify why every measure is absent.
[CAHs can participate voluntarily subject to reporting rules](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol2/xhtml/CFR-2025-title42-vol2-part412-subpartI.html).

| Stars | November snapshot | April 2026 reference |
| --- | --- | --- |
| 1 | 198 | 204 |
| 2 | 659 | 670 |
| 3 | 981 | 991 |
| 4 | 944 | 953 |
| 5 | 384 | 385 |
| Rated total | 3,166 | 3,203 |

The [CMS April reference](https://data.cms.gov/provider-data/topics/hospitals/overall-hospital-quality-star-rating)
is close but not identical. Different releases may explain differences; aggregate
counts cannot determine why 37 hospitals differ. No data are changed to force a match.

## 6. Analysis 2: do ratings differ by ownership?

**Method.** Among rated hospitals, Kruskal–Wallis compares ownership-group ranks
with tie correction. It avoids a normal-distribution assumption for 1–5 stars.
It is not interpreted solely as a median comparison when group shapes differ.
Groups need at least 30 rated hospitals. A significant global test is followed
by all retained Mann–Whitney pairs, with Holm adjustment within that sample.
Related sensitivity samples are not treated as independent confirmations.
Methods: [Kruskal–Wallis](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kruskal.html),
[Mann–Whitney](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.mannwhitneyu.html),
and [Holm adjustment](https://www.statsmodels.org/stable/generated/statsmodels.stats.multitest.multipletests.html).

| Sample | Tested N | H | df | p | ε² = H/(N−1) |
| --- | --- | --- | --- | --- | --- |
| All rated | 3,163 | 187.14 | 3 | <0.001 | 0.0592 |
| Acute only | 2,641 | 115.56 | 2 | <0.001 | 0.0438 |
| All rated, common groups | 3,039 | 117.19 | 2 | <0.001 | 0.0386 |

All-rated excludes Tribal 3; Acute excludes Federal 11 and Tribal 2. The common
comparison retains For-profit, Government, and Non-profit, excluding Federal 124
and Tribal 3. This checks that findings do not depend solely on the Federal label.
The [rank-based effect-size convention](https://easystats.github.io/effectsize/reference/rank_epsilon_squared.html)
is stated explicitly; ε² is not causal explained variance in numeric star ratings.

After Holm correction, Non-profit tends to rank above For-profit and Government
in both samples. For-profit versus Government gives p=0.1071 in all-rated and
p=0.4703 in Acute: insufficient evidence of difference, not proof of equality.
The tie-adjusted dominance measure is P(A>B)+0.5P(A=B)=U_A/(n_A n_B), with
rank-biserial 2×dominance−1. Non-profit versus For-profit dominance is about
0.630/0.631 for all-rated/Acute; versus Government it is 0.601/0.615.

**Surprise and limits.** All three common ownership groups have median 3, yet
their full-sample 4–5 star shares are 28.3%, 31.3%, and 45.7%, respectively.
Median alone hides useful distribution differences. Small p-values coexist with
substantial overlap. Federal is highest-ranked but includes 112 VA hospitals out
of 124; this is not an isolated federal-ownership effect. Rating-level results
also inherit selection: Analysis 1 found unequal ownership-related rating coverage.
Restriction to Acute does not eliminate that bias or other confounding.

## 7. Analysis 3: classify high-rated hospitals

**Method.** The primary outcome is rating ≥4. The structural model uses hospital
type, ownership group, emergency services, and region. L2 logistic regression
uses C=1, balanced class weights, and a fixed 0.5 score cutoff. Categorical encoding
and the comparison model's numeric median imputation, missingness indicators,
and scaling are fitted inside each training fold.

[Five-fold stratified CV](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedKFold.html)
uses shuffle and seed 42 after sorting by Facility ID. Every hospital is held out
once. A majority baseline uses only training-fold class frequency. A separate
comparison adds MORT, Safety, and READM better-measure counts on identical folds.
These domains relate to rating construction, so this is an information-overlap
demonstration rather than a valid structural improvement. CV cannot remove that overlap.

| Threshold | Positive N | Structural AUC | Structural balanced accuracy | Structural AP | Comparison AUC |
| --- | --- | --- | --- | --- | --- |
| ≥3 | 2,309 | 0.628 | 0.601 | 0.801 | 0.739 |
| ≥4 | 1,328 | 0.604 | 0.555 | 0.523 | 0.736 |
| 5 | 384 | 0.640 | 0.589 | 0.241 | 0.795 |

These are mean fold scores, not training scores. Baseline fold AUC and balanced
accuracy are 0.5. At threshold 4, structural AUC SD is 0.018 and balanced-accuracy
SD is 0.012; the comparison gives balanced accuracy 0.671. Fold SD is not a
confidence interval. AUC measures ranking, not percent correct; AP depends on
positive prevalence. The five-star baseline achieves 87.9% ordinary accuracy
by predicting no five-star hospitals, showing why accuracy alone is misleading.

**Diagnostics.** At threshold 4, ownership alone gives AUC 0.592, type 0.533,
region 0.550, and emergency services 0.510. Removing ownership from the full model
reduces AUC to 0.578. This suggests ownership carries the strongest single-feature
information, not an additive or causal contribution. The full model stays fixed;
diagnostics are not used to select a winning model. A full-data descriptive
coefficient table flags Tribal (3 hospitals) and Territories (10) as sparse.
Full one-hot coding has no omitted reference group, so individual regularized
coefficients are not simple reference-category causal effects.

**Sensitivity and validation.** Acute-only threshold 4 uses 2,654 hospitals,
including 1,067 positives: structural AUC=0.592, balanced accuracy=0.565,
AP=0.471. The broad conclusion remains limited discrimination above baseline,
but different hospitals and folds prevent a paired comparison with all-rated data.
Thresholds 3/5 redefine the outcome rather than tune one fixed target. Only the
main threshold has feature diagnostics. No model difference significance test,
temporal validation, calibration assessment, or external model validation is claimed.

Checks confirm class totals, unique OOF IDs, fold sizes, summaries, confusion
matrices, and coefficient category counts. Main fits finish below the iteration
limit. Random folds do not isolate health systems, geography, or time. Balanced
class weights do not make model scores calibrated probabilities. No final fitted
model is offered for prediction on new hospitals.

## 8. API design

FastAPI provides a programmatic interface and interactive `/docs`. All routes are
GET. Except `/health`, responses use `snapshot` metadata and a `result` object.
Cleaned column names/types are available through `/schema`. IDs remain strings,
booleans stay booleans, and missing values become JSON null.

| Route | Main parameters/defaults | Returned content |
| --- | --- | --- |
| `/health` | None | Status, cleaned rows, release. |
| `/schema` | None | Column name, JSON type, nullable flag, notes. |
| `/pipeline` | None | Stages, dimensions, rating counts, missingness, type counts. |
| `/pipeline/cleaning-log` | None | Cleaning steps, affected counts, decisions. |
| `/data/hospitals` | Optional state and rating availability; limit=50, offset=0 | Matching total and a page of cleaned rows. |
| `/analysis/rating-coverage` | group_by=hospital_type, cohort=main, min_group_n=30 | Coverage, χ², V, expected counts, exclusions, reference. |
| `/analysis/rating-by-group` | cohort=all_rated, min_group_n=30 | Star distributions, H, ε², Holm pairs, exclusions. |
| `/analysis/high-rating-model` | threshold=4, cohort=all_rated, diagnostics=false | Model settings, sample counts, summary, fold metrics, paired differences. |
| `/analysis/high-rating-model/details` | kind=roc, threshold=4, cohort=all_rated, limit=100, offset=0 | Paged ROC or OOF rows. |

Pagination limits are 1–500. Thresholds are 3/4/5; Acute model results exist only
at threshold 4, and diagnostics only for full-sample threshold 4. Unavailable
combinations return 404 instead of silently fitting a model. Invalid parameters
return 422, unknown state codes 400, mismatched saved model formats/counts 409,
and missing required inputs 503. A valid but untestable statistical selection
returns `statistics: null` and an explanation. Detailed field definitions and
examples are in the [API guide](../04_api/README.md).

For example:

```bash
curl "https://cms-hospital-api-cd55.onrender.com/data/hospitals?state=CT&rating_available=true&limit=5"
curl "https://cms-hospital-api-cd55.onrender.com/analysis/rating-coverage?group_by=hospital_type&cohort=main"
curl "https://cms-hospital-api-cd55.onrender.com/analysis/rating-by-group?cohort=acute"
curl "https://cms-hospital-api-cd55.onrender.com/analysis/high-rating-model?threshold=5"
```

Analysis 1 response excerpt (other fields omitted):

```json
{
  "snapshot": {"dataset_id": "xubh-q36u", "release_date": "2026-11-12"},
  "result": {
    "cohort": "main",
    "tested_n": 4480,
    "statistics": {
      "chi2": 1429.1768183084573,
      "dof": 1,
      "p_value_display": "< 0.001",
      "cramers_v": 0.5648120772948626,
      "min_expected": 441.16875,
      "n_expected_lt_5": 0
    }
  }
}
```

The service caches one cleaned DataFrame and small parameterized results.
Classification JSONs are about 10–28 KB after moving OOF/ROC arrays into CSVs;
the API exposes those rows separately. Restarting is required after replacing
data/results. Model format and count checks are useful but cannot detect all
content changes with unchanged totals; stronger result provenance is future work.

## 9. Dashboard design and accessibility

Four pages connect source to interpretation:

| Page | Why this display? | What it can hide and how this is addressed |
| --- | --- | --- |
| Overview and cleaning | Metrics, pipeline stages, cleaning log, and hospital browser make preparation visible. | Large logs are dense; notes explain affected counts and tables remain expandable. |
| Rating coverage | 100% stacked bars compare rated shares across differently sized groups. | Percentages hide denominators; tooltips and tables show counts and excluded groups. |
| Star distributions | Five-part bars preserve the ordered 1–5 star distribution. | Similar colors can be hard to distinguish; a darker one-star shade, borders, legend, hover values, and tables support reading. |
| Classification | Mean fold AUC bars, metric tables, pooled ROC curves, folds, and optional diagnostics separate ranking from classification. | One score can hide class imbalance and uncertainty; AP, accuracy, confusion matrices, and SD are shown. |

Coverage axes use short type names while tooltips and tables retain full labels.
Pairwise p-values use scientific notation. Classification bars follow baseline,
structural model, then rating-derived comparison to match the comparison logic.

A mean-rating bar or median-only display would hide distribution differences.
A map was unnecessary for the main questions and could imply geography explains
differences that were not formally tested. ROC lines use both color and line
style; tables give a text-based alternative. No formal accessibility audit is
claimed. Full results remain available rather than relying on color alone.

Controls select samples, grouping, minimum group sizes, and high-rating thresholds.
Unsupported model combinations are not offered. Each chart has an expander with
the actual API URL/JSON. The dashboard follows all ROC pages instead of truncating
at the first 500 rows. No test/model calculation occurs in the interface.

## 10. Verification, deployment, and reproducibility

The fixed snapshot and script entry points provide the reproduction path:
acquisition → cleaning → analysis → API → dashboard. Full commands are in the
[project guide](../README.md) and [analysis index](../03_analysis/README.md).
Numerical findings come from saved analysis runs. Counts, exclusions,
effect-size formulas, Holm adjustments, and fold summaries were checked.

`04_api/check_api.py` passed against local and deployed services. It tests
filtering, pagination, nulls, agreement with saved results, available models,
details, and invalid requests. Local dashboard testing was run, and all four
pages/controls were manually checked locally and online. Health checks alone
would not establish that those interactions work. These checks are not a formal
load, security, or accessibility test.

The local analysis environment used Python 3.9; Render is configured for the 3.11 series
selected by `.python-version`. Requirements specify ranges, not an exact lock,
and the deployed patch/package inventory is not recorded here. An online test
initially failed because pairwise p-values differed in the last floating-point
digits. Comparison now uses relative tolerance 1e−10, zero absolute tolerance,
and exact counts/labels/structure. This accepts roundoff without equating tiny
p-values to zero. It does not justify larger discrepancies.

Two Render web services host the API and dashboard. Both bind to `0.0.0.0:$PORT`;
the dashboard reads the API base URL from `API_URL`. Free-service sleep can delay
first access. Requests allow 120 seconds; dashboard response caching is separately
limited to 60 seconds. Before a demonstration, the API `/health` can be opened
to wake it. Settings are in the [deployment guide](../DEPLOYMENT.md).

### What did not work and what changed

| Issue | Change and lesson |
| --- | --- |
| Initial local download returned HTTP 403 | Import the official browser-downloaded CSV. Later requests can return 200; this was not a claim of permanent blocking. |
| Datastore export had different CSV quoting and a different hash | Keep the verified browser-downloaded snapshot and check its hash; matching records do not imply matching bytes. |
| Numeric-only ID validation rejected federal IDs ending in F | Review the rule and retain legitimate hospitals instead of deleting them. |
| Extreme chi-square p-values returned zero | Keep the software value with a note; report p<0.001 rather than exact zero. |
| Initial interpretation overstated a Simpson reversal and CAH footnote 19 | Check strata and codes: the reversal is not shared by both strata, and CAH missing ratings mainly carry code 16. These were interpretation corrections, not changes to the records. |
| Online checks rejected last-digit p-value differences | Use a small relative float tolerance while preserving exact counts, labels, and structure. |

## 11. Scalability as the dataset grows

This is a design assessment, not a measured benchmark. N is 5,435 hospital
records: **2N = 10,870** and **10N = 54,350**. With the same columns and categories,
data-dependent storage and working memory should grow roughly with row count.
Total memory and request latency do not necessarily double: Python/library
startup, caching, ranking, and rendering have different costs.

| Stage | At 2N | At 10N | Response |
| --- | --- | --- | --- |
| Acquisition | Roughly twice the bytes to download/hash; likely manageable at this size. | Larger downloads increase memory and timeout exposure. | Stream download and hash; retain versioned source files. |
| Storage/cleaning | More copies and roughly twice the data-dependent memory; current raw size is small. | Full-data copies and conversion become a larger memory risk. | Chunk cleaning and partition Parquet by release. |
| Statistical analysis | More rows to group/rank; cached requests are less affected. | Repeated ranking and requests increase compute latency. | Cache or precompute standard results and aggregate tables. |
| Model validation | More work per fit, although not necessarily exactly twice the runtime. | Repeated folds and ablations become a batch bottleneck. | Run background jobs and store results by data version and parameters. |
| API | Pagination keeps response sizes bounded, but DataFrame/CSV scans grow. | Reading an entire detail CSV before slicing wastes memory and time. | Use indexed SQLite/DuckDB filtering and pagination. |
| Dashboard | Aggregated bars remain small; transferring all ROC points grows. | Large detail arrays and curves slow downloads and rendering. | Serve reduced plotting points, bounded pages, and separate full downloads. |

**What would break first if the data doubled?** A data size increase alone is
unlikely to exhaust a 512 MB free instance at this starting scale. The first
resource to monitor is total process memory: imported libraries, DataFrame
copies, result caches, and concurrent workers all consume the same allowance.
Uncached scans and rendering larger detail sets may slow before outright failure.
Only measured memory and latency could establish an actual limit; no 2N load
benchmark has been run.

The first improvements would be database-backed filtering and versioned,
precomputed results. A shared cache would avoid multiplying DataFrames/results
across workers. At 100N (543,500 records), chunked storage and bounded detail
rendering become more important; that is an additional scenario, not a tested
capacity claim. Multi-year data also require a hospital-plus-release key and
grouped/temporal validation rather than treating repeated hospitals as independent.

## 12. Limitations and failure modes

| Risk | Consequence and current handling |
| --- | --- |
| Reporting-related missing ratings | Rated-only analyses may be selected and biased; coverage analysis and restrictions describe, but do not correct, this. |
| Cross-sectional confounding/dependence | Ownership is not randomized; health-system links are unavailable. No causal or temporal claim is made. |
| CMS schema or methodology changes | Required-column checks catch some changes, not all semantic changes. Review the dictionary and rebuild before updating the snapshot. |
| New IDs/categories or sparse groups | Strict rules can reject valid changes; unknown-category handling helps modeling but does not replace review. Small groups remain visible. |
| Outcome-related features | CV can look better without honest structural prediction. These features appear only in a labeled comparison. |
| Stale cached or saved results | API counts cannot detect every content change; restart services and regenerate version-matched results. |
| Service sleep, outages, or bad API_URL | The UI shows connection errors; local-only addresses fail across separate services. Health checks, HTTPS configuration, and waiting messages help. |
| Runtime/package changes | Numerical or installation differences can occur. Python series selection and tolerant numeric checks help; a tested exact environment lock remains a reproducibility improvement. |

The fragile assumptions are that source field meanings stay stable, the selected
samples answer the stated questions, and hospital-level CV is adequate for the
limited discrimination claim. None establishes performance on future hospitals.

## 13. Dashboard screenshots

Screenshots captured from the deployed dashboard on December 14, 2026 show the
interface and its API connection. They document the displayed parameter selections
rather than every possible state.

![Overview and cleaning page](screenshots/01_overview.png)

**Figure 1.** The overview connects the fixed source snapshot to cleaned data,
API, and dashboard, with dimensions and cleaning decisions visible.

![Rating coverage page](screenshots/02_coverage.png)

**Figure 2.** The coverage page shows sample/group controls, rated shares, group
counts, and statistical checks. The result is obtained through the API.

![Star-rating distributions page](screenshots/03_distributions.png)

**Figure 3.** Ownership-group bars retain all five star categories, while test
exclusions and numerical results remain available below the chart.

![High-rating classification page](screenshots/04_classification.png)

**Figure 4.** The classification page separates baseline, structural performance,
and the rating-derived comparison; the threshold control defines the outcome.

## 14. Main conclusion

Rating availability differs sharply by hospital type, and ownership comparisons
depend on the population being compared. Among rated hospitals, Non-profit
ratings tend to rank above For-profit and Government, but groups overlap and
selection remains important. Structural features provide limited high-rating
discrimination; adding rating-related fields improves scores without establishing
an honest structural-only model. The main contribution is a transparent pipeline
whose data decisions, analyses, limitations, and API requests can be inspected.
