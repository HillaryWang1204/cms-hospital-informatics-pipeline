# Analysis 1: Who gets rated?

[Project guide](../../README.md) | [Analysis index](../README.md)

## Question

Is CMS star-rating availability associated with hospital type, ownership, or
emergency services? This analysis concerns whether a rating exists, not its level.
The November 12, 2026 snapshot contains 5,435 hospitals: 3,166 rated and 2,269 unrated.

## Method

The primary comparison uses Acute Care Hospitals and Critical Access Hospitals
(CAH). A sensitivity check adds VA hospitals in the Veterans Health Administration system.
Ownership and emergency-service comparisons are exploratory and are also repeated
separately within Acute Care and CAH to examine hospital-type composition.

Pearson's chi-square test (without Yates' correction) tests independence;
Cramer's V describes association magnitude. Groups with fewer than 30 hospitals
are excluded from tests but retained in descriptive tables. This threshold counts
both rated and unrated hospitals; validity is checked using expected frequencies,
not the group-size rule alone. See [SciPy's method documentation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.chi2_contingency.html).

## Results

| Hospital type | Rated / total | Rating coverage |
| --- | --- | --- |
| Acute Care | 2,654 / 3,094 | 85.8% |
| CAH | 400 / 1,386 | 28.9% |
| VA | 112 / 132 | 84.8% |

| Comparison | Sample | Tested N | Cramer's V | p |
| --- | --- | --- | --- | --- |
| Hospital type | Acute + CAH | 4,480 | 0.565 | <0.001 |
| Hospital type | Acute + CAH + VA | 4,612 | 0.562 | <0.001 |
| Ownership | Acute + CAH | 4,463 | 0.246 | <0.001 |
| Ownership | Acute + CAH + VA | 4,595 | 0.237 | <0.001 |
| Ownership | Acute only | 3,060 | 0.276 | <0.001 |
| Ownership | CAH only | 1,369 | 0.167 | <0.001 |
| Emergency services | Acute + CAH | 4,480 | 0.130 | <0.001 |
| Emergency services | Acute + CAH + VA | 4,612 | 0.147 | <0.001 |
| Emergency services | Acute only | 3,094 | 0.324 | <0.001 |
| Emergency services | CAH only | 1,386 | 0.024 | 0.368 |

No expected cell was below 5. Ownership exclusions were Tribal (17) in both
pooled samples; Federal (25) and Tribal (9) in Acute; and Federal (9) and Tribal
(8) in CAH. Other tests excluded no small groups.

Hospital type is strongly associated with rating coverage. Type composition also
changes ownership comparisons: Government coverage is below For-profit in the
pooled sample (48.3% vs 65.7%) but above it within Acute (83.4% vs 70.1%).
Of 919 Government hospitals, 510 are CAHs. For emergency services, the observed
association is much larger within Acute than CAH; the CAH test does not provide
sufficient evidence of association. Separate p-values do not formally test an
interaction between type and emergency services.

Adding VA changes the Federal ownership group from 34 hospitals (35.3% rated)
to 166 (74.7% rated). Similar pooled V values therefore do not establish stability
of that group's coverage.

### Reporting context and external check

Among 986 unrated CAHs, 926 have CMS footnote 16 (too few measures or measure
groups), 48 have code 5 (results unavailable), and 12 have code 19 (IQR/OQR
participation restriction). These are recorded explanations, not established
causes. CAH participation in Overall Star Ratings is voluntary, subject to
reporting requirements. Sources: [CMS footnotes](https://data.cms.gov/provider-data/dataset/y9us-9xdf)
and [42 CFR 412.190](https://www.govinfo.gov/content/pkg/CFR-2025-title42-vol2/xhtml/CFR-2025-title42-vol2-part412-subpartI.html).

| Stars | November snapshot | April 2026 CMS reference |
| --- | --- | --- |
| 1 | 198 | 204 |
| 2 | 659 | 670 |
| 3 | 981 | 991 |
| 4 | 944 | 953 |
| 5 | 384 | 385 |
| Rated total | 3,166 | 3,203 |

The [CMS reference](https://data.cms.gov/provider-data/topics/hospitals/overall-hospital-quality-star-rating)
is close to the snapshot. Different releases may explain discrepancies, but these
aggregate counts cannot identify why 37 hospitals differ. The reference rated
total is the five-category sum, not the page's N=4,609. Data are not changed to
force agreement.

## Limitations

These comparisons do not adjust for other hospital characteristics. Reporting
rules and hospital mix may explain associations; the results do not show causation
or establish why ratings are missing (for example, MNAR).
Secondary p-values are not corrected for multiple testing. Common health-system
membership may weaken hospital independence. This snapshot is not a random sample;
interpret effect sizes and coverage patterns rather than generalizing p-values
to future releases. A nonsignificant test does not prove no association.

## Run and outputs

From the project root after cleaning, with `.venv` activated:

```bash
python 03_analysis/analysis1/rating_coverage.py
python 03_analysis/analysis1/rating_coverage.py --group-by ownership --cohort main with_va acute cah
python 03_analysis/analysis1/rating_coverage.py --group-by emergency --cohort main with_va acute cah
```

`--cohort` selects `main` (Acute + CAH), `with_va`, `acute`, or `cah`;
`--min-group-n` defaults to 30. Input: `data/processed/hospitals_clean.parquet`.

Outputs under `results/analysis_1/` include coverage CSVs, test JSONs, the external
reference comparison, and unrated footnotes by type. JSON records parameters,
exclusions, expected counts, and warnings. Expected rows follow `tested_groups`;
columns follow `expected_columns`. Reference counts use the full snapshot;
within-result footnotes and type composition use the selected cohort.
`rated_percent` is on a 0-100 scale. Use `p_value_display` for reporting: a numeric
zero from tail underflow is reported as p < 0.001, not p = 0. If a test cannot be
calculated, `statistics` is null. Counts have been checked across samples and
exclusions. Tables support stacked-bar charts with group sizes.
