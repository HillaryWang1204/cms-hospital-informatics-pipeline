"""Read-only API for the CMS hospital project."""

import importlib.util
import json
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

import pandas as pd
from fastapi import FastAPI, HTTPException, Query


ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data/processed/hospitals_clean.parquet"
METADATA = ROOT / "data/metadata"
RESULTS = ROOT / "results/analysis_3"
app = FastAPI(title="CMS Hospital Pipeline API", version="1.0", description="Fixed November 12, 2026 hospital snapshot. Read-only analyses; no future prediction claims.")


def load_analysis(name, relative_path):
    # Folder names start with numbers, so load the existing files by path.
    spec = importlib.util.spec_from_file_location(name, ROOT / relative_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


coverage_module = load_analysis("coverage", "03_analysis/analysis1/rating_coverage.py")
distribution_module = load_analysis("distribution", "03_analysis/analysis2/rating_distribution.py")


@lru_cache(maxsize=1)
def hospitals():
    if not DATA.exists():
        raise HTTPException(503, "Cleaned data missing. Run 02_data_cleaning/clean.py, then restart the API.")
    df = pd.read_parquet(DATA)
    if df["Facility ID"].isna().any() or df["Facility ID"].duplicated().any():
        raise HTTPException(503, "Hospital IDs need review before serving data.")
    if not df["rating_available"].eq(df["Hospital overall rating"].notna()).all():
        raise HTTPException(503, "Rating availability is inconsistent with ratings.")
    return df


def read_json(path):
    if not path.exists():
        raise HTTPException(503, f"Required file missing: {path.relative_to(ROOT)}")
    return json.loads(path.read_text(encoding="utf-8"))


def read_table(path):
    if not path.exists():
        raise HTTPException(503, f"Required file missing: {path.relative_to(ROOT)}")
    return pd.read_csv(path)


@lru_cache(maxsize=1)
def snapshot():
    metadata = read_json(METADATA / "snapshot.json")
    return {key: metadata[key] for key in ["dataset", "dataset_id", "release_date", "modified_date", "sha256", "source_page", "raw_rows", "raw_columns"]}


def records(df):
    # pandas converts missing values to JSON null and preserves string IDs.
    return json.loads(df.to_json(orient="records"))


def response(result):
    return {"snapshot": snapshot(), "result": result}


@app.get("/health", summary="Check API and data availability")
def health():
    return {"status": "ok", "cleaned_rows": len(hospitals()), "release_date": snapshot()["release_date"]}


@app.get("/schema", summary="Column names and types returned by the data endpoint")
def schema():
    df = hospitals()
    columns = []
    for col in df.columns:
        dtype = df[col].dtype
        if pd.api.types.is_bool_dtype(dtype):
            kind = "boolean"
        elif pd.api.types.is_numeric_dtype(dtype):
            kind = "number"
        else:
            kind = "string"
        columns.append({"name": col, "type": kind, "nullable": bool(df[col].isna().any())})
    return response({"columns": columns, "null_meaning": "Missing after cleaning. Blank footnotes mean no footnote recorded; source birthing blanks are retained.", "id_note": "Facility ID and ZIP Code remain strings."})


@app.get("/pipeline", summary="Acquisition, cleaning, and descriptive overview")
def pipeline():
    df = hospitals()
    return response({
        "stages": ["Official CMS CSV", "Saved raw snapshot", "Cleaning", "Parquet", "Analysis API", "Dashboard"],
        "cleaned_rows": len(df), "cleaned_columns": len(df.columns),
        "rated_n": int(df["rating_available"].sum()),
        "unrated_n": int((~df["rating_available"]).sum()),
        "coverage_by_type": records(read_table(METADATA / "rating_coverage_by_type.csv")),
        "missingness": records(read_table(METADATA / "missingness.csv")),
    })


@app.get("/pipeline/cleaning-log", summary="Cleaning decisions and affected counts")
def cleaning_log():
    path = METADATA / "cleaning_log.csv"
    if not path.exists():
        raise HTTPException(503, "Cleaning log missing. Run cleaning first.")
    return response({"steps": records(read_table(path))})


@app.get("/data/hospitals", summary="Get a paginated subset of cleaned hospital rows")
def data_hospitals(
    state: Optional[str] = Query(None, min_length=2, max_length=2, description="State or territory abbreviation; case insensitive"),
    rating_available: Optional[bool] = Query(None, description="true: rated only; false: unrated only; omitted: both"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    df = hospitals()
    if state is not None:
        state = state.upper()
        if state not in set(df["State"]):
            raise HTTPException(400, "State or territory code not found in this snapshot.")
        df = df.loc[df["State"] == state]
    if rating_available is not None:
        df = df.loc[df["rating_available"] == rating_available]
    page = df.iloc[offset:offset + limit]
    return response({"filters": {"state": state, "rating_available": rating_available}, "total": len(df), "limit": limit, "offset": offset, "returned": len(page), "rows": records(page)})


@lru_cache(maxsize=64)
def coverage_result(group_by, cohort, minimum):
    return coverage_module.rating_coverage(hospitals(), group_by, cohort, minimum)


@app.get("/analysis/rating-coverage", summary="Analysis 1: rating availability")
def rating_coverage(
    group_by: Literal["hospital_type", "ownership", "emergency"] = "hospital_type",
    cohort: Literal["main", "with_va", "acute", "cah"] = "main",
    min_group_n: int = Query(30, ge=1, le=10000),
):
    return response(coverage_result(group_by, cohort, min_group_n))


@lru_cache(maxsize=32)
def distribution_result(cohort, minimum):
    df = hospitals()
    if cohort == "all_rated_common_groups":
        full = distribution_module.rating_distribution(df, "all_rated", minimum)
        acute = distribution_module.rating_distribution(df, "acute", minimum)
        common = sorted(set(full["tested_groups"]) & set(acute["tested_groups"]))
        return distribution_module.rating_distribution(df, "all_rated", minimum, common)
    return distribution_module.rating_distribution(df, cohort, minimum)


@app.get("/analysis/rating-by-group", summary="Analysis 2: ownership and star-rating ranks")
def rating_by_group(
    cohort: Literal["all_rated", "acute", "all_rated_common_groups"] = "all_rated",
    min_group_n: int = Query(30, ge=5, le=10000),
):
    return response(distribution_result(cohort, min_group_n))


def model_prefix(threshold, cohort):
    return f"threshold{threshold}" if cohort == "all_rated" else f"acute_threshold{threshold}"


@lru_cache(maxsize=6)
def model_result(threshold, cohort):
    path = RESULTS / (model_prefix(threshold, cohort) + ".json")
    if not path.exists():
        raise HTTPException(404, "This threshold/cohort has not been precomputed. Run the Analysis 3 script for it first.")
    result = read_json(path)
    if result.get("schema_version") != "2.0" or result.get("threshold") != threshold or result.get("cohort") != cohort:
        raise HTTPException(409, "Saved model format or parameters do not match. Regenerate Analysis 3 results.")
    df = hospitals()
    sample = df.loc[df["Hospital overall rating"].notna()]
    if cohort == "acute":
        sample = sample.loc[sample["Hospital Type"] == "Acute Care Hospitals"]
    if result["rated_n"] != len(sample) or result["high_n"] != int((sample["Hospital overall rating"] >= threshold).sum()):
        raise HTTPException(409, "Saved model counts do not match cleaned data. Regenerate results.")
    return result


@app.get("/analysis/high-rating-model", summary="Analysis 3: precomputed classification results")
def high_rating_model(
    threshold: int = Query(4, ge=3, le=5),
    cohort: Literal["all_rated", "acute"] = "all_rated",
    diagnostics: bool = False,
):
    result = model_result(threshold, cohort).copy()
    if diagnostics and result.get("diagnostics") is None:
        raise HTTPException(404, "Diagnostics were not precomputed for this threshold/cohort.")
    if not diagnostics:
        result["diagnostics"] = None
    return response(result)


@app.get("/analysis/high-rating-model/details", summary="Paginated OOF predictions or ROC points")
def model_details(
    kind: Literal["oof", "roc"] = "roc",
    threshold: int = Query(4, ge=3, le=5),
    cohort: Literal["all_rated", "acute"] = "all_rated",
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    model_result(threshold, cohort)
    path = RESULTS / (model_prefix(threshold, cohort) + f"_{kind}.csv")
    if not path.exists():
        raise HTTPException(404, "Requested model detail file is missing.")
    df = pd.read_csv(path, dtype={"facility_id": "string"})
    return response({"threshold": threshold, "cohort": cohort, "kind": kind, "total": len(df), "limit": limit, "offset": offset, "returned": len(df.iloc[offset:offset + limit]), "rows": records(df.iloc[offset:offset + limit])})
