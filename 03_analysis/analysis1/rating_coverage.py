"""Analysis 1: association between hospital structure and rating availability."""

import argparse
import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from scipy.stats import chi2, chi2_contingency


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data/processed/hospitals_clean.parquet"
OUTPUT = ROOT / "results/analysis_1"
GROUP_COLUMNS = {
    "hospital_type": "Hospital Type",
    "ownership": "ownership_group",
    "emergency": "Emergency Services",
}
COHORTS = ["main", "with_va", "acute", "cah"]
REFERENCE_URL = "https://data.cms.gov/provider-data/topics/hospitals/overall-hospital-quality-star-rating"
APRIL_COUNTS = [204, 670, 991, 953, 385]


def external_reference(df):
    # Compare the full snapshot, not a filtered analysis sample.
    counts = df["Hospital overall rating"].value_counts()
    comparison = []
    for star, reference_n in enumerate(APRIL_COUNTS, start=1):
        snapshot_n = int(counts.get(star, 0))
        comparison.append({
            "stars": star,
            "snapshot_n": snapshot_n,
            "reference_n": reference_n,
            "difference_n": snapshot_n - reference_n,
        })
    return {
        "source_url": REFERENCE_URL,
        "source_checked_on": "2026-12-11",
        "reference_period": "April 2026",
        "snapshot_release": "2026-11-12",
        "scope": "All rated hospitals in the full input snapshot",
        "comparison": comparison,
        "snapshot_rated_total": int(df["Hospital overall rating"].notna().sum()),
        "reference_rated_total": sum(APRIL_COUNTS),
        "note": (
            "A contextual check across different releases, not an equality test. "
            "Release and population differences may explain discrepancies; "
            "aggregate counts alone cannot establish why hospitals differ. "
            "The reference rated total is the sum of five star categories, not the page's N=4609."
        ),
    }


def unrated_footnotes(df):
    unrated = df.loc[~df["rating_available"]].copy()
    col = "Hospital overall rating footnote"
    unrated[col] = unrated[col].fillna("Unknown").replace("", "No footnote recorded")
    # Keep combined codes intact so each hospital is counted exactly once.
    table = unrated.groupby(["Hospital Type", col], dropna=False).size()
    return table.reset_index(name="hospital_n")


def coverage_table(df, column):
    # Include unknown categories rather than silently losing rows.
    groups = df[column].fillna("Unknown")
    table = pd.crosstab(groups, df["rating_available"])
    table = table.reindex(columns=[False, True], fill_value=0)
    table.columns = ["unrated_n", "rated_n"]
    table.index.name = "group"
    table["total_n"] = table["unrated_n"] + table["rated_n"]
    table["rated_percent"] = 100 * table["rated_n"] / table["total_n"]
    return table.reset_index()


def rating_coverage(df, group_by="hospital_type", cohort="main", min_group_n=30):
    """Return JSON-ready results; the future API can call this same function."""
    if group_by not in GROUP_COLUMNS:
        raise ValueError("Unsupported group_by")
    if cohort not in COHORTS:
        raise ValueError("Unsupported cohort")
    if not isinstance(min_group_n, int) or min_group_n < 1:
        raise ValueError("min_group_n must be a positive integer")

    if cohort in ["main", "with_va"]:
        flag = "coverage_main_sample" if cohort == "main" else "coverage_with_va_sample"
        sample = df.loc[df[flag]].copy()
    else:
        hospital_type = "Acute Care Hospitals" if cohort == "acute" else "Critical Access Hospitals"
        sample = df.loc[df["Hospital Type"] == hospital_type].copy()
    table = coverage_table(sample, GROUP_COLUMNS[group_by])

    # For coverage, group size includes both rated and unrated hospitals.
    retained = table.loc[table["total_n"] >= min_group_n].copy()
    excluded = table.loc[table["total_n"] < min_group_n].copy()
    tested_n = int(retained["total_n"].sum())
    composition = sample.copy()
    composition["analysis_group"] = sample[GROUP_COLUMNS[group_by]].fillna("Unknown")
    composition = composition.groupby(["analysis_group", "Hospital Type"]).size()
    composition = composition.reset_index(name="hospital_n")
    result = {
        "schema_version": "2.0",
        "analysis": "rating_coverage",
        "group_by": group_by,
        "cohort": cohort,
        "min_group_n": min_group_n,
        "input_n": len(df),
        "cohort_n": len(sample),
        "outside_cohort_n": len(df) - len(sample),
        "small_group_excluded_n": int(excluded["total_n"].sum()),
        "tested_n": tested_n,
        "coverage": table.to_dict(orient="records"),
        "excluded_groups": excluded.to_dict(orient="records"),
        "tested_groups": retained["group"].tolist(),
        "statistics": None,
        "external_reference": external_reference(df),
        "unrated_footnotes_by_type": unrated_footnotes(sample).to_dict(orient="records"),
        "group_type_composition": composition.to_dict(orient="records"),
        "warnings": [
            "Unadjusted exploratory associations may reflect reporting rules and hospital mix. "
            "They are not causal and do not identify MAR versus MNAR. "
            "Secondary comparisons have no multiple-testing adjustment."
        ],
    }
    if group_by == "ownership" and cohort in ["main", "with_va"]:
        result["warnings"].append(
            "Federal membership changes when VA is added. Similar overall V values "
            "do not establish stability of this ownership group's coverage."
        )
    observed = retained[["unrated_n", "rated_n"]].to_numpy()
    if len(retained) < 2 or (observed.sum(axis=0) == 0).any():
        result["warnings"].append("Test unavailable: need at least two groups and both rating statuses.")
        return result

    statistic, p, dof, expected = chi2_contingency(observed, correction=False)
    log_p = float(chi2.logsf(statistic, dof))
    log10_p = log_p / math.log(10) if math.isfinite(log_p) else None
    denominator = tested_n * min(observed.shape[0] - 1, observed.shape[1] - 1)
    result["statistics"] = {
        "chi2": float(statistic),
        "p_value": float(p),
        "p_value_display": "< 0.001" if p < 0.001 else f"{p:.4f}",
        "p_value_note": (
            "Numerical tail underflow: software returned zero, not an exact zero probability."
            if p == 0 else "Numerical chi-square upper-tail probability."
        ),
        "log10_p_value": log10_p,
        "log10_p_value_note": "From scipy.stats.chi2.logsf; null if the log-tail calculation is not finite.",
        "dof": int(dof),
        "cramers_v": float((statistic / denominator) ** 0.5),
        "effect_size_note": "For a 2 by 2 table, Cramer's V equals the absolute value of phi." if observed.shape == (2, 2) else "Uncorrected Cramer's V.",
        "min_expected": float(expected.min()),
        "n_expected_lt_5": int((expected < 5).sum()),
        "n_observed_lt_5": int((observed < 5).sum()),
        "expected_columns": ["unrated_n", "rated_n"],
        "expected": expected.tolist(),
        "yates_correction": False,
    }
    if p == 0:
        result["warnings"].append(
            "The numerical routine returned p=0 for an extremely small tail probability. "
            "Report p < 0.001, not p = 0; p_value preserves the software output."
        )
    if (expected < 5).any():
        result["warnings"].append("Some expected counts are below 5; the chi-square approximation may be unreliable.")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--group-by", choices=GROUP_COLUMNS, default="hospital_type")
    parser.add_argument("--min-group-n", type=int, default=30)
    parser.add_argument("--cohort", nargs="+", choices=COHORTS, default=["main", "with_va"])
    args = parser.parse_args()
    if args.min_group_n < 1:
        parser.error("--min-group-n must be positive")
    if not INPUT.exists():
        raise SystemExit("Cleaned data not found. Run python 02_data_cleaning/clean.py first.")

    df = pd.read_parquet(INPUT)
    if df["Facility ID"].isna().any() or df["Facility ID"].duplicated().any():
        raise ValueError("Each hospital must have one nonmissing unique Facility ID.")
    if df["rating_available"].isna().any():
        raise ValueError("Rating availability must not be missing.")
    if not df["rating_available"].eq(df["Hospital overall rating"].notna()).all():
        raise ValueError("Rating availability does not match the rating column.")

    OUTPUT.mkdir(parents=True, exist_ok=True)
    all_types = coverage_table(df, "Hospital Type")
    assert int(all_types["total_n"].sum()) == len(df)
    all_types.to_csv(OUTPUT / "all_hospital_types.csv", index=False)
    reference = external_reference(df)
    pd.DataFrame(reference["comparison"]).to_csv(OUTPUT / "external_reference.csv", index=False)
    (OUTPUT / "external_reference.json").write_text(json.dumps(reference, indent=2, allow_nan=False), encoding="utf-8")
    footnotes = unrated_footnotes(df)
    assert int(footnotes["hospital_n"].sum()) == int((~df["rating_available"]).sum())
    footnotes.to_csv(OUTPUT / "unrated_footnotes_by_type.csv", index=False)

    for cohort in args.cohort:
        result = rating_coverage(df, args.group_by, cohort, args.min_group_n)
        result["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
        assert result["tested_n"] + result["small_group_excluded_n"] == result["cohort_n"]
        prefix = f"{args.group_by}_{cohort}_min{args.min_group_n}"
        path = OUTPUT / f"{prefix}.json"
        path.write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
        pd.DataFrame(result["coverage"]).to_csv(OUTPUT / f"{prefix}.csv", index=False)
        print(f"\n{cohort}: cohort N={result['cohort_n']}, tested N={result['tested_n']}")
        print("Excluded for small group size:", result["small_group_excluded_n"])
        print("Statistics:", result["statistics"])
        for warning in result["warnings"]:
            print("Note:", warning)
        print("Saved:", path)


if __name__ == "__main__":
    main()
