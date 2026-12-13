# Analysis 2: Star-rating distributions by ownership

[Project guide](../../README.md) | [Analysis index](../README.md)

## Question

Among rated hospitals, do star-rating rank distributions differ by ownership?
Unlike Analysis 1, this analysis studies rating level rather than availability.

## Method

Keep hospitals with a valid 1-5 star rating and compare ownership groups with at
least 30 rated hospitals. Smaller groups remain in descriptive tables. Repeat the
analysis among Acute Care Hospitals, then restrict the full rated sample to the
ownership labels eligible in both samples to check changes in group membership.

Kruskal-Wallis compares ranks, with correction for tied stars. It does not require
normal ratings and should not be interpreted solely as a median test when group
shapes differ. Global effect size is epsilon-squared, **ε² = H / (n − 1)**, where
n counts hospitals entering the test. This rank-based measure is not a causal
percentage of numeric star-rating variance explained.

When global p < 0.05, two-sided asymptotic Mann-Whitney tests compare every retained
pair, with tie and continuity corrections. Holm correction covers all pairs within
each sample: six for all-rated, three for each sensitivity sample. It does not
correct across the related sensitivity analyses.

Pairwise effect size is **P(A>B) + 0.5P(A=B) = U_A/(n_A n_B)**; rank-biserial is
**2 × probability − 1**. Labels A and B follow alphabetical group order. Probability
above 0.5 favors A; reversing labels gives 1 minus the value. Ties count one half.
Sources: [Kruskal-Wallis](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kruskal.html),
[Mann-Whitney](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.mannwhitneyu.html),
[Holm correction](https://www.statsmodels.org/stable/generated/statsmodels.stats.multitest.multipletests.html),
and [rank effect sizes](https://easystats.github.io/effectsize/reference/rank_epsilon_squared.html).

## Results

| Sample | Rated N | Tested N | Groups | H | df | p | ε² |
| --- | --- | --- | --- | --- | --- | --- | --- |
| All rated | 3,166 | 3,163 | 4 | 187.14 | 3 | <0.001 | 0.0592 |
| Acute Care | 2,654 | 2,641 | 3 | 115.56 | 2 | <0.001 | 0.0438 |
| All rated, common groups | 3,166 | 3,039 | 3 | 117.19 | 2 | <0.001 | 0.0386 |

All-rated excludes Tribal (3); Acute excludes Federal (11) and Tribal (2).
The common-group check excludes Federal (124) and Tribal (3), retaining For-profit,
Government, and Non-profit. These are test exclusions, not deletions from the data.

### Pairwise comparisons

All p-values below are Holm-adjusted; probabilities use A versus B as labeled.

| A vs B | All-rated p | All-rated probability | Acute p | Acute probability |
| --- | --- | --- | --- | --- |
| Federal vs For-profit | 3.798e-24 | 0.789 | — | — |
| Federal vs Government | 2.670e-20 | 0.767 | — | — |
| Federal vs Non-profit | 6.733e-13 | 0.688 | — | — |
| For-profit vs Government | 0.1071 | 0.471 | 0.4703 | 0.486 |
| For-profit vs Non-profit | 1.375e-20 | 0.370 | 3.383e-20 | 0.369 |
| Government vs Non-profit | 7.775e-12 | 0.399 | 4.257e-12 | 0.385 |

Non-profit ratings tend to rank above For-profit and Government in both samples;
the common-group check gives the same qualitative finding. For-profit versus
Government provides insufficient evidence of a difference, not proof of equality.
Federal ranks above the other groups in all-rated, but is heavily composed of VA
hospitals (112 of 124) and is excluded from the Acute test.

Very small p-values coexist with limited global rank association and substantial
overlap. Effect-size labels depend on conventions; no universal cutoff is applied.
The three common groups all have median 3, yet their 4-5 star percentages differ:

| Ownership | All-rated N | All-rated 4-5 stars | Acute N | Acute 4-5 stars |
| --- | --- | --- | --- | --- |
| For-profit | 516 | 28.3% | 502 | 28.1% |
| Government | 444 | 31.3% | 341 | 29.3% |
| Non-profit | 2,079 | 45.7% | 1,798 | 45.6% |

These percentages are descriptive, not the target of the rank tests. Full 1-5 star
distributions are retained for stacked-bar charts; medians alone hide differences.

## Limitations

Analysis 1 found ownership-related rating availability: Government coverage was
48.3% and Non-profit coverage 76.3% in Acute + CAH. Analysis 2 therefore compares
selected subsets of hospitals. Its full rated sample also includes VA, so the
populations differ. Selection into rating and hospital-type mix can distort
ownership comparisons; Acute restriction does not eliminate these concerns.

The comparisons do not adjust for other hospital characteristics and do not
show causal ownership effects. The Federal pattern
cannot be separated from VA composition here. Shared health-system membership may
weaken independence. The sensitivity samples overlap. Keeping the same ownership labels does not
make their hospital populations identical.
No effect-size confidence intervals or selection-bias correction are implemented.

## Run and outputs

From the project root after cleaning:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python 03_analysis/analysis2/rating_distribution.py
```

Input: `data/processed/hospitals_clean.parquet`. `--min-group-n` defaults to 30
rated hospitals. Changing it is a sensitivity check, not a way to select significance.

For each sample, `results/analysis_2/` contains a JSON result plus `_groups.csv`,
`_distribution.csv`, and `_pairwise.csv`. They record sample sizes, exclusions,
star counts/percentages, H, ε², raw/adjusted pairwise p-values, directional effect
sizes, and ownership/type composition. Percentages are on a 0-100 scale. JSON
`statistics` is null if the global test cannot be calculated; skipped pairwise
CSV files retain headers. Counts, percentages, Holm adjustments, and effect-size
formulas have been checked against the saved outputs. Neither input data nor
Analysis 1 results are modified.
