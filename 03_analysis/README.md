# Step 3: Analyses

[Project guide](../README.md) | [Previous: cleaning](../02_data_cleaning/README.md)

All three analyses are complete. Each folder contains its code, method, results,
and limitations. All use `data/processed/hospitals_clean.parquet`; outputs go to
`results/analysis_1/`, `results/analysis_2/`, and `results/analysis_3/`.

| Analysis | Question | Guide |
| --- | --- | --- |
| 1 | Who gets a rating? | [Rating coverage](analysis1/README.md) |
| 2 | Do ratings differ by ownership? | [Rating distributions](analysis2/README.md) |
| 3 | Can structural features distinguish high-rated hospitals? | [Classification](analysis3/README.md) |

## Reproduce the reported results

Run from the project root after cleaning, with `.venv` activated:

```bash
python 03_analysis/analysis1/rating_coverage.py
python 03_analysis/analysis1/rating_coverage.py --group-by ownership --cohort main with_va acute cah
python 03_analysis/analysis1/rating_coverage.py --group-by emergency --cohort main with_va acute cah
python 03_analysis/analysis2/rating_distribution.py
python 03_analysis/analysis3/high_rating_model.py --threshold 4 --diagnostics
python 03_analysis/analysis3/high_rating_model.py --threshold 3
python 03_analysis/analysis3/high_rating_model.py --threshold 5
python 03_analysis/analysis3/high_rating_model.py --threshold 4 --cohort acute
```

These commands rebuild saved results. They do not modify the cleaned input.
Each guide explains its parameters and output files. The next stage is the API.
