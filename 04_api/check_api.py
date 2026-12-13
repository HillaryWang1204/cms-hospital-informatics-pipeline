"""Check a running local or deployed API without retraining models."""

import argparse
import json
import math
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]


def assert_same(actual, expected, path="result"):
    # Allow float roundoff across platforms, but not changes in counts or structure.
    if isinstance(expected, float):
        assert type(actual) in (int, float), (path, actual, expected)
        assert math.isclose(actual, expected, rel_tol=1e-10, abs_tol=0.0), (path, actual, expected)
    elif isinstance(expected, dict):
        assert isinstance(actual, dict) and actual.keys() == expected.keys(), path
        for key in expected:
            assert_same(actual[key], expected[key], f"{path}.{key}")
    elif isinstance(expected, list):
        assert isinstance(actual, list) and len(actual) == len(expected), path
        for i, (value, reference) in enumerate(zip(actual, expected)):
            assert_same(value, reference, f"{path}[{i}]")
    else:
        assert type(actual) is type(expected) and actual == expected, (path, actual, expected)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    base = args.url.rstrip("/")

    def get(route, expected_status=200):
        try:
            with urlopen(base + route, timeout=120) as response:
                status = response.status
                body = json.load(response)
        except HTTPError as error:
            status = error.code
            body = json.loads(error.read())
        assert status == expected_status, (route, status, body)
        return body

    assert get("/health")["cleaned_rows"] == 5435
    assert len(get("/schema")["result"]["columns"]) == 45
    overview = get("/pipeline")["result"]
    assert overview["rated_n"] + overview["unrated_n"] == overview["cleaned_rows"]
    assert get("/pipeline/cleaning-log")["result"]["steps"]

    first = get("/data/hospitals?limit=2")["result"]
    second = get("/data/hospitals?limit=2&offset=2")["result"]
    assert first["total"] == 5435 and first["returned"] == second["returned"] == 2
    assert not set(r["Facility ID"] for r in first["rows"]) & set(r["Facility ID"] for r in second["rows"])
    assert all(isinstance(r["Facility ID"], str) for r in first["rows"])
    rated = get("/data/hospitals?state=ct&rating_available=true")["result"]
    assert rated["total"] > 0
    assert all(r["State"] == "CT" and r["rating_available"] for r in rated["rows"])
    unrated = get("/data/hospitals?rating_available=false&limit=5")["result"]
    assert unrated["total"] == 2269
    assert all(r["Hospital overall rating"] is None for r in unrated["rows"])
    assert get("/data/hospitals?offset=99999")["result"]["rows"] == []

    coverage = get("/analysis/rating-coverage")["result"]
    saved = json.loads((ROOT / "results/analysis_1/hospital_type_main_min30.json").read_text())
    assert_same(coverage["statistics"], saved["statistics"], "coverage.statistics")
    assert_same(coverage["coverage"], saved["coverage"], "coverage.coverage")
    assert get("/analysis/rating-coverage?cohort=acute")["result"]["statistics"] is None
    distribution = get("/analysis/rating-by-group")["result"]
    saved = json.loads((ROOT / "results/analysis_2/all_rated_min30.json").read_text())
    assert_same(distribution["statistics"], saved["statistics"], "distribution.statistics")
    assert_same(distribution["pairwise"], saved["pairwise"], "distribution.pairwise")
    assert_same(distribution["distribution"], saved["distribution"], "distribution.star_counts")
    common = get("/analysis/rating-by-group?cohort=all_rated_common_groups")["result"]
    assert common["tested_groups"] == ["For-profit", "Government", "Non-profit"]

    for threshold in [3, 4, 5]:
        result = get(f"/analysis/high-rating-model?threshold={threshold}")["result"]
        saved = json.loads((ROOT / f"results/analysis_3/threshold{threshold}.json").read_text())
        assert_same(result["summary"], saved["summary"], f"threshold{threshold}.summary")
        assert "oof_predictions" not in result and "roc_points" not in result
        assert result["diagnostics"] is None
    assert get("/analysis/high-rating-model?cohort=acute")["result"]["rated_n"] == 2654
    assert get("/analysis/high-rating-model?diagnostics=true")["result"]["diagnostics"]
    details = get("/analysis/high-rating-model/details?kind=oof&limit=3")["result"]
    assert details["total"] == 3166 and details["returned"] == 3
    assert all(isinstance(r["facility_id"], str) for r in details["rows"])
    assert get("/analysis/high-rating-model/details?kind=roc&limit=3")["result"]["returned"] == 3

    for route, code in [
        ("/data/hospitals?limit=0", 422),
        ("/data/hospitals?state=XX", 400),
        ("/analysis/rating-coverage?group_by=invalid", 422),
        ("/analysis/rating-by-group?min_group_n=1", 422),
        ("/analysis/high-rating-model?threshold=6", 422),
        ("/analysis/high-rating-model?cohort=acute&threshold=3", 404),
        ("/analysis/high-rating-model?threshold=5&diagnostics=true", 404),
    ]:
        get(route, code)
    assert "/analysis/high-rating-model" in get("/openapi.json")["paths"]
    print("API checks passed: data, pagination, filters, saved-result agreement, model summaries, details, and errors.")


if __name__ == "__main__":
    main()
