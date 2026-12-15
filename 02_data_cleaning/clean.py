"""Clean the saved CMS snapshot without changing the raw file."""

from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/Hospital_General_Information_2.csv"
OUT = ROOT / "data/processed/hospitals_clean.parquet"
LOG = ROOT / "data/metadata/cleaning_log.csv"
MISSING_REPORT = ROOT / "data/metadata/missingness.csv"
TYPE_REPORT = ROOT / "data/metadata/rating_coverage_by_type.csv"
FOOTNOTE_REPORT = ROOT / "data/metadata/rating_footnotes.csv"

REGIONS = {
    "Northeast": "CT ME MA NH RI VT NJ NY PA".split(),
    "Midwest": "IN IL MI OH WI IA KS MN MO NE ND SD".split(),
    "South": "DE DC FL GA MD NC SC VA WV AL KY MS TN AR LA OK TX".split(),
    "West": "AZ CO ID MT NV NM UT WY AK CA HI OR WA".split(),
    # Project category, not a fifth official Census region.
    "Territories": "PR GU VI AS MP".split(),
}


def map_ownership(value):
    if pd.isna(value):
        return "Unknown"
    value = value.lower()
    if "voluntary non-profit" in value:
        return "Non-profit"
    if "proprietary" in value or "physician" in value:
        return "For-profit"
    if "veterans" in value or "defense" in value or "federal" in value:
        return "Federal"
    if "tribal" in value:
        return "Tribal"
    if "government" in value:
        return "Government"
    return "Other"


def main():
    # Strings keep leading zeros in IDs and ZIP codes.
    df = pd.read_csv(RAW, dtype="string", keep_default_na=False)
    raw_columns = list(df.columns)
    log = []

    def record(step, affected, note):
        log.append({
            "step": step,
            "rows_before": len(df),
            "rows_after": len(df),
            "rows_removed": 0,
            "affected_count": int(affected),
            "note": note,
        })

    record("raw_load", 0, "Read every column as text; preserve IDs and ZIP codes")

    spaces_changed = 0
    for col in raw_columns:
        stripped = df[col].str.strip()
        spaces_changed += int((df[col] != stripped).sum())
        df[col] = stripped
    record("trim_spaces", spaces_changed, "Count is the number of cells trimmed")

    birthing_col = "Meets criteria for birthing friendly designation"
    footnote_cols = [col for col in raw_columns if "footnote" in col.lower()]
    blank_is_meaningful = footnote_cols + [birthing_col]
    missing_cells = 0
    for col in raw_columns:
        tokens = ["Not Available", "N/A"]
        if col not in blank_is_meaningful:
            tokens.append("")
        missing_cells += int(df[col].isin(tokens).sum())
        df[col] = df[col].replace(tokens, pd.NA)
    record("normalize_missing", missing_cells, "Count is the number of cells set to missing")

    # Preserve source blanks; N means no designation recorded, not poor care.
    unexpected = df[birthing_col].notna() & ~df[birthing_col].isin(["Y", ""])
    if unexpected.any():
        raise ValueError("Unexpected birthing designation values need review.")
    df["birthing_designation"] = df[birthing_col].replace({"": "N"})
    record("birthing_designation", (df[birthing_col] == "").sum(), "Blank cells mapped to N in a new column; N means no designation recorded")

    missing_ids = int(df["Facility ID"].isna().sum())
    duplicate_ids = int(df["Facility ID"].duplicated(keep=False).sum())
    record("check_ids", missing_ids + duplicate_ids, "Rows with missing or duplicate IDs; stop if found")
    if missing_ids or duplicate_ids:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(log).to_csv(LOG, index=False)
        raise ValueError("Missing or duplicate Facility IDs need review. See cleaning_log.csv.")

    # Federal (VA and DoD) CCNs end in F, e.g. 01014F.
    for col, pattern in [("Facility ID", r"\d{5}[\dF]"), ("ZIP Code", r"\d{5}")]:
        invalid = ~df[col].str.fullmatch(pattern, na=False)
        record("check_format: " + col, invalid.sum(), "Rows not matching the expected format (ID: 5 digits + digit or F; ZIP: 5 digits)")
        if invalid.any():
            raise ValueError(f"Unexpected {col} format needs review.")

    # Match count fields explicitly; County/Parish is a text field.
    count_columns = [
        col for col in raw_columns
        if col.startswith("Count of ") or col.endswith("Measure Count")
    ]
    numeric_columns = ["Hospital overall rating"] + count_columns
    for col in numeric_columns:
        original = df[col]
        numeric = pd.to_numeric(original, errors="coerce")
        failed = original.notna() & numeric.isna()
        record("convert: " + col, failed.sum(), "Count is nonmissing values that failed numeric conversion")
        df[col] = numeric.astype("Float64")

    rating = df["Hospital overall rating"]
    df["rating_invalid"] = rating.notna() & ~rating.isin([1, 2, 3, 4, 5])
    record("check_rating", df["rating_invalid"].sum(), "Invalid ratings are flagged and set to missing")
    df.loc[df["rating_invalid"], "Hospital overall rating"] = pd.NA

    invalid_counts = 0
    for col in count_columns:
        invalid = ((df[col] < 0) | (df[col] % 1 != 0)).fillna(False)
        invalid_counts += int(invalid.sum())
    record("check_counts", invalid_counts, "Negative or noninteger count cells; stop if found")
    if invalid_counts:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(log).to_csv(LOG, index=False)
        raise ValueError("Invalid measure counts need review. See cleaning_log.csv.")

    df["rating_available"] = df["Hospital overall rating"].notna()
    df["ownership_group"] = df["Hospital Ownership"].apply(map_ownership).astype("string")
    state_to_region = {}
    for region, states in REGIONS.items():
        for state in states:
            state_to_region[state] = region
    df["region"] = df["State"].map(state_to_region).astype("string")
    if df["region"].isna().any():
        raise ValueError("Unknown state codes need review before assigning a region.")

    # These flags define study samples; they do not assert CMS eligibility.
    main_types = ["Acute Care Hospitals", "Critical Access Hospitals"]
    va_type = "Acute Care - Veterans Administration"
    df["coverage_main_sample"] = df["Hospital Type"].isin(main_types)
    df["coverage_with_va_sample"] = df["Hospital Type"].isin(main_types + [va_type])
    record("add_analysis_columns", len(df), "Added availability, ownership, region and study-sample flags; kept source categories")

    # Small-group handling will be done separately for each analysis.
    missingness = pd.DataFrame({
        "column": raw_columns,
        "missing_n": [int(df[col].isna().sum()) for col in raw_columns],
        "missing_percent": [round(100 * df[col].isna().mean(), 2) for col in raw_columns],
    })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)
    record("save_parquet", 0, "Saved cleaned data; no rows removed")
    pd.DataFrame(log).to_csv(LOG, index=False)
    missingness.to_csv(MISSING_REPORT, index=False)
    coverage = pd.crosstab(df["Hospital Type"], df["rating_available"])
    coverage = coverage.reindex(columns=[False, True], fill_value=0)
    coverage.columns = ["unrated_n", "rated_n"]
    coverage.to_csv(TYPE_REPORT)
    footnotes = df.groupby(
        ["rating_available", "Hospital overall rating footnote"], dropna=False
    ).size().reset_index(name="hospital_n")
    footnotes.to_csv(FOOTNOTE_REPORT, index=False)

    print("Saved:", OUT)
    print("Rows:", len(df))
    print("Columns:", len(df.columns))
    print("Rated hospitals:", int(df["rating_available"].sum()))
    print("Unrated hospitals:", int((~df["rating_available"]).sum()))
    print("Invalid ratings:", int(df["rating_invalid"].sum()))
    print("\nOwnership groups:")
    print(df["ownership_group"].value_counts().to_string())
    print("\nCleaning log:", LOG)
    print("Missingness report:", MISSING_REPORT)
    print("Coverage by type:", TYPE_REPORT)
    print("Rating footnotes:", FOOTNOTE_REPORT)


if __name__ == "__main__":
    main()
