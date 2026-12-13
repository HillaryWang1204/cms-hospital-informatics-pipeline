"""Analysis 3: classify high-rated hospitals using structural characteristics."""

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, average_precision_score, balanced_accuracy_score, confusion_matrix, roc_auc_score, roc_curve
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler


ROOT = Path(__file__).resolve().parents[2]
INPUT = ROOT / "data/processed/hospitals_clean.parquet"
OUTPUT = ROOT / "results/analysis_3"
RATING = "Hospital overall rating"
STRUCTURAL_FEATURES = ["Hospital Type", "ownership_group", "Emergency Services", "region"]
RATING_FEATURES = [
    "Count of MORT Measures Better",
    "Count of Safety Measures Better",
    "Count of READM Measures Better",
]
MODELS = ["majority_baseline", "structural", "rating_derived_comparison"]
SEED = 42
N_SPLITS = 5


def build_model(include_rating_features=False, features=None):
    if features is None:
        features = STRUCTURAL_FEATURES
    # Encoding and numeric preprocessing are fitted inside each training fold.
    transformers = [
        ("categories", OneHotEncoder(handle_unknown="ignore"), features)
    ]
    if include_rating_features:
        numeric = Pipeline([
            ("impute", SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True)),
            ("scale", StandardScaler()),
        ])
        transformers.append(("counts", numeric, RATING_FEATURES))
    return Pipeline([
        ("prepare", ColumnTransformer(transformers)),
        ("model", LogisticRegression(
            penalty="l2", C=1.0, solver="lbfgs", class_weight="balanced", max_iter=2000
        )),
    ])


def feature_diagnostics(X, y, splits, full_folds):
    variants = {}
    for feature in STRUCTURAL_FEATURES:
        variants["only: " + feature] = [feature]
        variants["without: " + feature] = [f for f in STRUCTURAL_FEATURES if f != feature]
    variants["type_and_ownership"] = ["Hospital Type", "ownership_group"]
    rows = []
    summaries = []
    for name, features in variants.items():
        for fold, (train, test) in enumerate(splits, start=1):
            model = build_model(features=features)
            model.fit(X.iloc[train], y.iloc[train])
            probability = model.predict_proba(X.iloc[test])[:, 1]
            auc = float(roc_auc_score(y.iloc[test], probability))
            full = next(r for r in full_folds if r["model"] == "structural" and r["fold"] == fold)
            rows.append({
                "variant": name, "features": features, "fold": fold,
                "auc": auc, "auc_minus_full": auc - full["auc"],
                "iterations": int(model.named_steps["model"].n_iter_.max()),
            })
        selected = [r for r in rows if r["variant"] == name]
        summaries.append({
            "variant": name, "features": features,
            "mean_fold_auc": float(np.mean([r["auc"] for r in selected])),
            "sd_fold_auc": float(np.std([r["auc"] for r in selected], ddof=1)),
            "mean_auc_minus_full": float(np.mean([r["auc_minus_full"] for r in selected])),
        })

    # A separate all-data fit describes this sample; it does not estimate test performance.
    model = build_model()
    model.fit(X, y)
    encoder = model.named_steps["prepare"].named_transformers_["categories"]
    weights = model.named_steps["model"].coef_[0]
    coefficients = []
    position = 0
    for feature, categories in zip(STRUCTURAL_FEATURES, encoder.categories_):
        for category in categories:
            selected = X[feature] == category
            n = int(selected.sum())
            coefficients.append({
                "feature": feature, "category": str(category),
                "coefficient": float(weights[position]),
                "rated_n": n, "high_n": int(y.loc[selected].sum()),
                "sparse_n_lt_30": n < 30,
            })
            position += 1
    assert position == len(weights)
    return {
        "ablation_summary": summaries, "ablation_folds": rows,
        "coefficients": coefficients,
        "coefficient_intercept": float(model.named_steps["model"].intercept_[0]),
        "coefficient_fit_iterations": int(model.named_steps["model"].n_iter_.max()),
        "note": "Exploratory diagnostics, not feature selection or causal contributions. Full one-hot coding has no omitted reference category; L2 and correlated inputs affect coefficient allocation. Full-data coefficients are descriptive, not held-out validation.",
    }


def high_rating_model(df, threshold=4, cohort="all_rated", diagnostics=False, include_details=False):
    if threshold not in [3, 4, 5]:
        raise ValueError("threshold must be 3, 4, or 5")
    if cohort not in ["all_rated", "acute"]:
        raise ValueError("cohort must be all_rated or acute")
    if df["Facility ID"].isna().any() or df["Facility ID"].duplicated().any():
        raise ValueError("Hospital IDs must be nonmissing and unique.")
    rated = df.loc[df[RATING].notna()].sort_values("Facility ID").reset_index(drop=True).copy()
    all_rated_n = len(rated)
    if cohort == "acute":
        rated = rated.loc[rated["Hospital Type"] == "Acute Care Hospitals"].reset_index(drop=True).copy()
    if not rated[RATING].isin([1, 2, 3, 4, 5]).all():
        raise ValueError("Invalid ratings need review before modeling.")
    y = (rated[RATING] >= threshold).astype(int)
    if y.nunique() != 2 or int(y.value_counts().min()) < N_SPLITS:
        raise ValueError("Both outcome classes need at least five hospitals for five-fold CV.")

    X = rated[STRUCTURAL_FEATURES + RATING_FEATURES].copy()
    for col in STRUCTURAL_FEATURES:
        # Unknown is a fixed label, not a category learned from the test data.
        X[col] = X[col].fillna("Unknown").astype(str)
    for col in RATING_FEATURES:
        X[col] = X[col].to_numpy(dtype=float, na_value=np.nan)

    cv = StratifiedKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    splits = list(cv.split(X, y))
    predictions = pd.DataFrame({"facility_id": rated["Facility ID"], "actual_high_rating": y})
    predictions["fold"] = 0
    for name in MODELS:
        predictions[name + "_probability"] = np.nan
        predictions[name + "_prediction"] = -1
    folds = []

    for fold, (train, test) in enumerate(splits, start=1):
        X_train, X_test = X.iloc[train], X.iloc[test]
        y_train, y_test = y.iloc[train], y.iloc[test]
        predictions.loc[test, "fold"] = fold
        for name in MODELS:
            iterations = None
            if name == "majority_baseline":
                train_rate = float(y_train.mean())
                probability = np.full(len(test), train_rate)
                predicted = np.full(len(test), int(train_rate >= 0.5))
            else:
                model = build_model(include_rating_features=name == "rating_derived_comparison")
                model.fit(X_train, y_train)
                probability = model.predict_proba(X_test)[:, 1]
                predicted = (probability >= 0.5).astype(int)
                iterations = int(model.named_steps["model"].n_iter_.max())
            predictions.loc[test, name + "_probability"] = probability
            predictions.loc[test, name + "_prediction"] = predicted
            folds.append({
                "model": name,
                "fold": fold,
                "train_n": len(train),
                "test_n": len(test),
                "train_high_n": int(y_train.sum()),
                "test_high_n": int(y_test.sum()),
                "auc": float(roc_auc_score(y_test, probability)),
                "balanced_accuracy": float(balanced_accuracy_score(y_test, predicted)),
                "accuracy": float(accuracy_score(y_test, predicted)),
                "average_precision": float(average_precision_score(y_test, probability)),
                "iterations": iterations,
            })

    assert predictions["fold"].between(1, N_SPLITS).all()
    assert not predictions.isna().any().any()
    summary = []
    curves = []
    for name in MODELS:
        scores = [row for row in folds if row["model"] == name]
        probability = predictions[name + "_probability"].to_numpy()
        predicted = predictions[name + "_prediction"].to_numpy()
        summary.append({
            "model": name,
            "mean_fold_auc": float(np.mean([r["auc"] for r in scores])),
            "sd_fold_auc": float(np.std([r["auc"] for r in scores], ddof=1)),
            "mean_fold_balanced_accuracy": float(np.mean([r["balanced_accuracy"] for r in scores])),
            "sd_fold_balanced_accuracy": float(np.std([r["balanced_accuracy"] for r in scores], ddof=1)),
            "mean_fold_accuracy": float(np.mean([r["accuracy"] for r in scores])),
            "mean_fold_average_precision": float(np.mean([r["average_precision"] for r in scores])),
            "sd_fold_average_precision": float(np.std([r["average_precision"] for r in scores], ddof=1)),
            "pooled_oof_auc": float(roc_auc_score(y, probability)),
            "pooled_oof_balanced_accuracy": float(balanced_accuracy_score(y, predicted)),
            "confusion_matrix": confusion_matrix(y, predicted, labels=[0, 1]).tolist(),
        })
        if include_details:
            fpr, tpr, _ = roc_curve(y, probability)
            for false_positive, true_positive in zip(fpr, tpr):
                curves.append({"model": name, "fpr": float(false_positive), "tpr": float(true_positive)})

    paired = []
    for fold in range(1, N_SPLITS + 1):
        structural = next(r for r in folds if r["fold"] == fold and r["model"] == "structural")
        comparison = next(r for r in folds if r["fold"] == fold and r["model"] == "rating_derived_comparison")
        paired.append({
            "fold": fold,
            "auc_comparison_minus_structural": comparison["auc"] - structural["auc"],
            "balanced_accuracy_comparison_minus_structural": comparison["balanced_accuracy"] - structural["balanced_accuracy"],
        })

    warnings = [
        "Cross-sectional classification among rated hospitals, not future prediction or causal inference.",
        "Rating-derived fields share information with the outcome; comparison performance does not validate the structural model.",
        "Class weighting is used; output scores are not established as calibrated probabilities.",
        "Hospital type and ownership overlap, particularly for VA; coefficients are not unique causal contributions.",
        "Rating availability differs by hospital characteristics; rated-only results may be affected by selection.",
        "Random hospital folds do not separate health systems, geography, or time; generalization to those settings is untested.",
        "Fold SD is descriptive variability, not a confidence interval. No hyperparameter tuning or threshold selection was performed.",
    ]
    if any(r["iterations"] is not None and r["iterations"] >= 2000 for r in folds):
        warnings.append("An optimization reached max_iter; inspect convergence before interpreting performance.")
    diagnostic_result = feature_diagnostics(X, y, splits, folds) if diagnostics else None
    if diagnostic_result is not None:
        if any(r["iterations"] >= 2000 for r in diagnostic_result["ablation_folds"]) or diagnostic_result["coefficient_fit_iterations"] >= 2000:
            warnings.append("A diagnostic fit reached max_iter; review convergence.")
    result = {
        "schema_version": "2.0",
        "analysis": "high_rating_classification",
        "threshold": threshold,
        "cohort": cohort,
        "decision_cutoff": 0.5,
        "input_n": len(df),
        "unrated_excluded_n": len(df) - all_rated_n,
        "outside_cohort_rated_n": all_rated_n - len(rated),
        "rated_n": len(rated),
        "high_n": int(y.sum()),
        "other_n": int((y == 0).sum()),
        "high_percent": 100 * float(y.mean()),
        "structural_features": STRUCTURAL_FEATURES,
        "added_rating_derived_features": RATING_FEATURES,
        "rating_feature_missing_n": {col: int(X[col].isna().sum()) for col in RATING_FEATURES},
        "cv": {"folds": N_SPLITS, "seed": SEED, "shuffle": True, "sort_before_split": "Facility ID", "same_splits_for_all_models": True},
        "model_settings": {"penalty": "l2", "C": 1.0, "class_weight": "balanced", "max_iter": 2000},
        "fold_metrics": folds,
        "summary": summary,
        "paired_fold_differences": paired,
        "diagnostics": diagnostic_result,
        "warnings": warnings,
    }
    if include_details:
        result["roc_points"] = curves
        result["oof_predictions"] = predictions.to_dict(orient="records")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--threshold", type=int, choices=[3, 4, 5], default=4)
    parser.add_argument("--cohort", choices=["all_rated", "acute"], default="all_rated")
    parser.add_argument("--diagnostics", action="store_true", help="Run feature ablations and descriptive full-data coefficient fit")
    args = parser.parse_args()
    if not INPUT.exists():
        raise SystemExit("Run python 02_data_cleaning/clean.py first.")
    result = high_rating_model(pd.read_parquet(INPUT), args.threshold, args.cohort, args.diagnostics, include_details=True)
    result["generated_at_utc"] = datetime.now(timezone.utc).isoformat()
    OUTPUT.mkdir(parents=True, exist_ok=True)
    label = f"threshold{args.threshold}" if args.cohort == "all_rated" else f"acute_threshold{args.threshold}"
    prefix = OUTPUT / label
    for key, suffix in [("summary", "summary"), ("fold_metrics", "folds"), ("paired_fold_differences", "paired_differences"), ("roc_points", "roc"), ("oof_predictions", "oof")]:
        pd.DataFrame(result[key]).to_csv(str(prefix) + f"_{suffix}.csv", index=False)
    # Keep large per-hospital records and ROC coordinates in separate CSVs.
    result.pop("oof_predictions")
    result.pop("roc_points")
    result["detail_files"] = {"oof": prefix.name + "_oof.csv", "roc": prefix.name + "_roc.csv"}
    if result["diagnostics"] is not None:
        for key in ["ablation_summary", "ablation_folds", "coefficients"]:
            pd.DataFrame(result["diagnostics"][key]).to_csv(str(prefix) + f"_{key}.csv", index=False)
        print("\nFeature ablation:")
        print(pd.DataFrame(result["diagnostics"]["ablation_summary"])[["variant", "mean_fold_auc", "mean_auc_minus_full"]].to_string(index=False))
    prefix.with_suffix(".json").write_text(json.dumps(result, indent=2, allow_nan=False), encoding="utf-8")
    print(f"Rated N={result['rated_n']}; high-rating N={result['high_n']}; other N={result['other_n']}")
    print(f"High rating: stars >= {args.threshold}; prediction cutoff: 0.5")
    print(pd.DataFrame(result["summary"])[["model", "mean_fold_auc", "sd_fold_auc", "mean_fold_balanced_accuracy", "mean_fold_average_precision", "mean_fold_accuracy"]].to_string(index=False))
    for warning in result["warnings"]:
        print("Note:", warning)
    print("Saved:", prefix.with_suffix(".json"))


if __name__ == "__main__":
    main()
