"""Analysis 2: compare star ratings across hospital ownership groups."""

import argparse
import json
from datetime import datetime, timezone
from itertools import combinations
from pathlib import Path

import pandas as pd
from scipy.stats import kruskal, mannwhitneyu
from statsmodels.stats.multitest import multipletests


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data/processed/hospitals_clean.parquet"
OUTPUT = ROOT / "results/analysis_2"
RATING = "Hospital overall rating"
ALPHA = 0.05
PAIR_COLUMNS = [
    "group_a", "group_b", "n_a", "n_b", "u_a", "raw_p_value",
    "holm_p_value", "reject_holm", "probability_a_gt_b_ties_half",
    "rank_biserial_a_minus_b",
]


def pairwise_comparisons(groups, samples):
    pairs = []
    for i, j in combinations(range(len(groups)), 2):
        a, b = samples[i], samples[j]
        # Use an asymptotic test because 1-5 stars contain many tied values.
        u, p = mannwhitneyu(
            a, b, alternative="two-sided", method="asymptotic",
            use_continuity=True, nan_policy="raise",
        )
        probability = float(u / (len(a) * len(b)))
        pairs.append({
            "group_a": groups[i],
            "group_b": groups[j],
            "n_a": len(a),
            "n_b": len(b),
            "u_a": float(u),
            "raw_p_value": float(p),
            "probability_a_gt_b_ties_half": probability,
            "rank_biserial_a_minus_b": 2 * probability - 1,
        })

    # The family contains ALL retained pairs in this sample, including Federal.
    reject, adjusted, _, _ = multipletests(
        [row["raw_p_value"] for row in pairs], alpha=ALPHA, method="holm"
    )
    for row, adjusted_p, rejected in zip(pairs, adjusted, reject):
        row["holm_p_value"] = float(adjusted_p)
        row["reject_holm"] = bool(rejected)
    return pairs


def rating_distribution(df, cohort="all_rated", min_group_n=30, allowed_groups=None):
    """Return tables and a rank test for reuse by the future API."""
    if cohort not in ["all_rated", "acute"]:
        raise ValueError("cohort must be all_rated or acute")
    if not isinstance(min_group_n, int) or min_group_n < 5:
        raise ValueError("min_group_n must be an integer of at least 5")

    rated = df.loc[df[RATING].notna()].copy()
    sample = rated.copy()
    if cohort == "acute":
        sample = sample.loc[sample["Hospital Type"] == "Acute Care Hospitals"].copy()
    if not sample[RATING].isin([1, 2, 3, 4, 5]).all():
        raise ValueError("Unexpected star rating found; review cleaning first.")
    sample["ownership_group"] = sample["ownership_group"].fillna("Unknown")

    summary = []
    distribution = []
    tested_groups = []
    samples = []
    for group, hospitals in sample.groupby("ownership_group", sort=True):
        n = len(hospitals)
        exclusion = None
        if n < min_group_n:
            exclusion = "Below minimum rated group size"
        elif allowed_groups is not None and group not in allowed_groups:
            exclusion = "Not in the common ownership-group comparison"
        included = exclusion is None
        summary.append({
            "group": group,
            "rated_n": n,
            "median_rating": float(hospitals[RATING].median()),
            "included_in_test": included,
            "exclusion_reason": exclusion,
        })
        counts = hospitals[RATING].value_counts()
        for star in range(1, 6):
            count = int(counts.get(star, 0))
            distribution.append({
                "group": group,
                "stars": star,
                "hospital_n": count,
                "group_rated_n": n,
                "percent": 100 * count / n,
                "included_in_test": included,
            })
        if included:
            tested_groups.append(group)
            samples.append(hospitals[RATING].to_numpy(dtype=float))

    tested_n = sum(len(values) for values in samples)
    result = {
        "schema_version": "2.0",
        "analysis": "rating_distribution",
        "cohort": cohort,
        "min_group_n": min_group_n,
        "allowed_groups": allowed_groups,
        "input_n": len(df),
        "unrated_excluded_n": len(df) - len(rated),
        "all_rated_n": len(rated),
        "outside_cohort_rated_n": len(rated) - len(sample),
        "cohort_rated_n": len(sample),
        "group_excluded_n": len(sample) - tested_n,
        "tested_n": tested_n,
        "tested_groups": tested_groups,
        "group_summary": summary,
        "distribution": distribution,
        "statistics": None,
        "pairwise": [],
        "pairwise_status": "Not run: global test unavailable",
        "pairwise_settings": {
            "method": "Two-sided asymptotic Mann-Whitney U",
            "tie_correction": True,
            "continuity_correction": True,
            "global_test_gate_alpha": ALPHA,
            "adjustment": "Holm",
            "family": "All retained ownership pairs within this result; no correction across sensitivity samples",
            "effect_direction": "A versus B as labeled; probability = P(A>B) + 0.5*P(A=B); rank-biserial = 2*probability - 1",
        },
        "ownership_type_composition": sample.groupby(
            ["ownership_group", "Hospital Type"]
        ).size().reset_index(name="rated_n").to_dict(orient="records"),
        "warnings": [
            "Only rated hospitals are studied. Analysis 1 shows ownership-related rating availability; "
            "selection into the rated sample may distort ownership comparisons.",
            "This is an unadjusted rank comparison, not a causal ownership effect. "
            "Without similar distribution shapes, do not interpret it solely as a test of medians.",
            "A global test does not identify which pairs of ownership groups differ.",
            "Hospital independence is assumed; shared health systems may weaken this assumption.",
        ],
    }
    if cohort == "all_rated":
        result["warnings"].append(
            "Federal includes many VA hospitals; do not interpret its rating distribution as a causal federal-ownership effect. "
            "Check ownership_type_composition for membership."
        )
    if len(samples) < 2:
        result["warnings"].append("Test unavailable: fewer than two eligible ownership groups.")
        return result
    combined = pd.concat([pd.Series(values) for values in samples], ignore_index=True)
    if combined.nunique() == 1:
        result["warnings"].append("Test unavailable: all retained ratings are identical.")
        return result

    # Star ratings have many ties; scipy applies its tie correction.
    statistic, p = kruskal(*samples, nan_policy="raise")
    result["statistics"] = {
        "method": "Kruskal-Wallis",
        "h_statistic": float(statistic),
        "dof": len(samples) - 1,
        "p_value": float(p),
        "p_value_display": "< 0.001" if p < 0.001 else f"{p:.4f}",
        "p_value_note": "Numerical tail underflow; not an exact zero probability." if p == 0 else "Asymptotic chi-square tail probability.",
        "tie_correction": True,
        "retained_unique_rating_values": int(combined.nunique()),
        "epsilon_squared": float(statistic / (tested_n - 1)),
        "epsilon_squared_formula": "H / (tested_n - 1)",
        "epsilon_squared_note": "Rank-based global effect size; not causal explained variance of numeric star ratings. No universal magnitude label is assigned.",
    }
    if p < ALPHA:
        result["pairwise"] = pairwise_comparisons(tested_groups, samples)
        result["pairwise_status"] = "Completed after significant global test"
    else:
        result["pairwise_status"] = "Not run: global p >= 0.05"
    return result


def save_result(result, name):
    assert result["tested_n"] + result["group_excluded_n"] == result["cohort_rated_n"]
    assert result["cohort_rated_n"] + result["outside_cohort_rated_n"] == result["all_rated_n"]
    assert result["all_rated_n"] + result["unrated_excluded_n"] == result["input_n"]
    assert sum(row["hospital_n"] for row in result["distribution"]) == result["cohort_rated_n"]
    result["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
    prefix = OUTPUT / f"{name}_min{result['min_group_n']}"
    prefix.with_suffix(".json").write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    pd.DataFrame(result["group_summary"]).to_csv(str(prefix) + "_groups.csv", index=False)
    pd.DataFrame(result["distribution"]).to_csv(str(prefix) + "_distribution.csv", index=False)
    pd.DataFrame(result["pairwise"], columns=PAIR_COLUMNS).to_csv(str(prefix) + "_pairwise.csv", index=False)
    print(f"\n{name}: rated cohort N={result['cohort_rated_n']}, tested N={result['tested_n']}")
    print("Excluded from test:", [(r["group"], r["rated_n"], r["exclusion_reason"]) for r in result["group_summary"] if not r["included_in_test"]])
    print("Statistics:", result["statistics"])
    print("Pairwise:", result["pairwise_status"])
    for row in result["pairwise"]:
        print(
            f"  {row['group_a']} vs {row['group_b']}: "
            f"Holm p={row['holm_p_value']:.4g}, "
            f"P(A>B)+0.5*P(tie)={row['probability_a_gt_b_ties_half']:.3f}, "
            f"rank-biserial={row['rank_biserial_a_minus_b']:.3f}"
        )
    print("Saved:", prefix.with_suffix(".json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-group-n", type=int, default=30)
    args = parser.parse_args()
    if args.min_group_n < 5:
        parser.error("--min-group-n must be at least 5")
    if not INPUT.exists():
        raise SystemExit("Run python 02_data_cleaning/clean.py first.")
    df = pd.read_parquet(INPUT)
    if df["Facility ID"].isna().any() or df["Facility ID"].duplicated().any():
        raise ValueError("Hospital IDs must be nonmissing and unique.")

    full = rating_distribution(df, "all_rated", args.min_group_n)
    acute = rating_distribution(df, "acute", args.min_group_n)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    save_result(full, "all_rated")
    save_result(acute, "acute")

    # If group eligibility changes, also compare the same ownership labels.
    common = sorted(set(full["tested_groups"]) & set(acute["tested_groups"]))
    if set(full["tested_groups"]) != set(acute["tested_groups"]):
        matched = rating_distribution(df, "all_rated", args.min_group_n, common)
        save_result(matched, "all_rated_common_groups")
        print("Common-group comparison labels:", common)
    print("\nCompare distributions and group membership, not only whether p < 0.05.")


if __name__ == "__main__":
    main()
