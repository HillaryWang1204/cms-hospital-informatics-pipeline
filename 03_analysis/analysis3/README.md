# Analysis 3: High-rating classification

[Project guide](../../README.md) | [Analysis index](../README.md)

## Question

Can hospital characteristics distinguish high-rated hospitals among those with
CMS ratings? The main definition is 4-5 stars. Thresholds 3 and 5 check other
outcome definitions. This is classification within one snapshot, not a forecast.

## Method

Three approaches use the same five stratified folds, with seed 42. Hospitals are
sorted by Facility ID, and each is held out once.

| Approach | Inputs |
| --- | --- |
| Majority baseline | Predict the training fold's larger class; use its high-rating frequency as the score. |
| Structural model | Hospital type, ownership group, emergency services, and region. |
| Rating-derived comparison | Structural inputs plus MORT, Safety, and READM better-measure counts. |

Both fitted models use logistic regression with L2 regularization (C=1), balanced
class weights, and a 0.5 classification cutoff. Category encoding, count imputation,
missing indicators, and scaling are fitted using training data only. Missing
categories receive an Unknown label. The comparison includes information related
to rating construction and is not a valid structural-only performance claim.

Primary metrics are mean fold ROC-AUC (ranking ability) and balanced accuracy
(average of sensitivity and specificity). Average precision (AP) and ordinary
accuracy add context for class imbalance. Baseline fold AUC and balanced accuracy
are 0.5; baseline AP equals positive prevalence. Fold SD describes variation,
not a confidence interval. Pooled out-of-fold scores can differ from fold means.

Feature diagnostics at threshold 4 use the same folds to compare single features,
leave-one-feature-out models, and type plus ownership. A separate full-data fit
provides descriptive coefficients with category counts and n<30 flags. Full
one-hot coding has no omitted reference group; coefficients depend on L2 and
correlated inputs. Neither coefficients nor AUC differences are causal contributions.

Sources: [CV](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedKFold.html),
[preprocessing](https://scikit-learn.org/stable/modules/generated/sklearn.impute.SimpleImputer.html),
and [CMS methodology](https://data.cms.gov/provider-data/topics/hospitals/overall-hospital-quality-star-rating).

## Results

All outcome definitions use 3,166 rated hospitals. Values are mean fold metrics.

| High-rating definition | Positive N | Model | AUC | Balanced accuracy | AP | Accuracy |
| --- | --- | --- | --- | --- | --- | --- |
| ≥3 stars | 2,309 | Baseline | 0.500 | 0.500 | 0.729 | 0.729 |
| ≥3 stars | 2,309 | Structural | 0.628 | 0.601 | 0.801 | 0.611 |
| ≥3 stars | 2,309 | Rating-derived comparison | 0.739 | 0.681 | 0.885 | 0.644 |
| ≥4 stars | 1,328 | Baseline | 0.500 | 0.500 | 0.419 | 0.581 |
| ≥4 stars | 1,328 | Structural | 0.604 | 0.555 | 0.523 | 0.546 |
| ≥4 stars | 1,328 | Rating-derived comparison | 0.736 | 0.671 | 0.681 | 0.681 |
| 5 stars | 384 | Baseline | 0.500 | 0.500 | 0.121 | 0.879 |
| 5 stars | 384 | Structural | 0.640 | 0.589 | 0.241 | 0.546 |
| 5 stars | 384 | Rating-derived comparison | 0.795 | 0.733 | 0.437 | 0.774 |

Structural features show limited discrimination above baseline. Their ordinary
accuracy is below baseline at every threshold. For the five-star outcome, simply
predicting no five-star hospital is 87.9% accurate; AP is more useful when compared
with its prevalence baseline of 0.121. Different thresholds define different
outcomes, so their scores should not be used to select a “best” threshold.

Rating-derived counts improve scores but share information with rating construction.
Cross-validation cannot remove this overlap or establish future performance.

### Feature diagnostics

The full structural AUC at threshold 4 is 0.604.

| Feature | AUC using only this feature | AUC without this feature |
| --- | --- | --- |
| Hospital type | 0.533 | 0.605 |
| Ownership | 0.592 | 0.578 |
| Emergency services | 0.510 | 0.599 |
| Region | 0.550 | 0.599 |

Type plus ownership gives AUC 0.593. Ownership is the strongest single-feature
model, and removing it produces the largest drop. The full model adds about 0.012
AUC over ownership alone. This agrees with Analysis 2's pattern but is not
independent confirmation, since both use the same hospitals. The 0.001 gain from
removing type is too small to justify changing the planned model.

Tribal's descriptive coefficient is +0.334, based on 3 hospitals (2 high-rated).
Territories is −0.906, based on 10 (1 high-rated). Both are flagged as sparse;
neither supports a strong claim about its population.

### Acute-only check

At threshold 4, Acute includes 2,654 rated hospitals, with 1,067 high-rated.

| Approach | Mean fold AUC ± SD | Balanced accuracy | AP | Accuracy |
| --- | --- | --- | --- | --- |
| Baseline | 0.500 ± 0.000 | 0.500 | 0.402 | 0.598 |
| Structural | 0.592 ± 0.017 | 0.565 | 0.471 | 0.534 |
| Rating-derived comparison | 0.737 ± 0.018 | 0.677 | 0.672 | 0.687 |

The model still has limited discrimination above baseline. Compared with the
full sample, AUC is lower and balanced accuracy slightly higher. These are different
populations and folds, not a paired comparison. Hospital type is constant here
and VA is absent. No formal test of model-performance differences is reported.

## Limitations

Selection into rating remains relevant, as shown in Analysis 1. Random hospital
folds do not separate health systems, regions, or time, so performance on new
systems or future data is unknown. Type and ownership overlap, particularly for VA.
Small categories can give unstable estimates. Balanced class weights do not make
scores calibrated probabilities. Diagnostic comparisons are exploratory, not
independent validation after feature selection. No clinical or causal claim is made.

## Run and outputs

From the project root after setup and cleaning:

```bash
python 03_analysis/analysis3/high_rating_model.py --threshold 4 --diagnostics
python 03_analysis/analysis3/high_rating_model.py --threshold 3
python 03_analysis/analysis3/high_rating_model.py --threshold 5
python 03_analysis/analysis3/high_rating_model.py --threshold 4 --cohort acute
```

Input: `data/processed/hospitals_clean.parquet`. `--threshold` defines the true
outcome, not the model's 0.5 score cutoff. `--diagnostics` adds feature comparisons
and descriptive coefficients; `--cohort acute` restricts the hospital population.

Under `results/analysis_3/`, each threshold/cohort has a compact JSON and CSVs for
summary, folds, paired differences, ROC points, and out-of-fold predictions.
Diagnostic runs add ablation and coefficient CSVs. Confusion matrices have true
rows and predicted columns, both ordered [0, 1]. Unique hospital IDs, class counts,
fold summaries, and coefficient counts have been checked. No main fit reached
the iteration limit.

Reruns replace that threshold/cohort's outputs. Old diagnostic CSVs remain when
rerunning without diagnostics; the current JSON records whether diagnostics ran.
The fitted model object is not saved. For API use, the function returns compact
results by default; `include_details=True` adds OOF and ROC records. Separate
CSV downloads or pagination limit response size; caching can limit repeated fits.
