# Step 4: Analysis API

[Project guide](../README.md) | [Analysis methods](../03_analysis/README.md)

## Purpose and design

The API lets another program request hospital data and analyses through HTTP.
The dashboard uses these same routes instead of reading local data itself.

```text
Dashboard / other program -> FastAPI -> cleaned data and analysis functions
                                    -> precomputed classification results
```

Analysis 1 and 2 call the existing functions, with small in-memory caches keyed
by parameters. Analysis 3 reads the saved, validated model results, so a page
request does not retrain models. The API never changes project files.
`api.py` implements the routes; `check_api.py` checks a running server.

## Start locally

From the project root, after completing acquisition, cleaning, and the analyses:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn api:app --app-dir 04_api --reload --host 127.0.0.1 --port 8000
```

Keep that terminal running. Open <http://127.0.0.1:8000/docs> to try requests
using **Try it out**, then **Execute**. OpenAPI is at `/openapi.json`.
Press Ctrl+C in the server terminal to stop it. This is a local development
server. For online deployment, see the [deployment guide](../DEPLOYMENT.md).

In a second terminal, from the same project root:

```bash
source .venv/bin/activate
python 04_api/check_api.py
```

The check compares floats with relative tolerance `1e-10` and zero absolute
tolerance to allow platform roundoff. Counts, labels, structure, and booleans
remain exact; tiny p-values cannot silently match zero.

The check covers filters, pagination, null values, saved-result agreement,
model details, and invalid parameters. It does not retrain models. Its expected
counts and unavailable-model cases describe the current fixed snapshot and
currently generated files. Update those checks if additional model combinations
are deliberately generated. The local check passed on December 13, 2026, including data pagination and
filters, agreement with saved analysis results, model details, and expected errors.
This verifies the tested local routes; it does not test online deployment or load.

## Routes

All routes use GET and return JSON. Unless noted, responses have two top-level
fields: `snapshot` (source, release, raw dimensions, and SHA256) and `result`.
The hash identifies the original CSV, not a separate hash of each result.

| Route | Parameters and defaults | Result fields |
| --- | --- | --- |
| `/health` | None | `status`, `cleaned_rows`, `release_date`; no wrapper. |
| `/schema` | None | `columns`: name, JSON type, nullable; plus missing-value and ID notes. |
| `/pipeline` | None | Stages, cleaned dimensions, rated/unrated counts, coverage by type, missingness. |
| `/pipeline/cleaning-log` | None | `steps`: cleaning-log rows, including affected counts and decisions. |
| `/data/hospitals` | `state` omitted; `rating_available` omitted; `limit=50`; `offset=0` | Filters, total matching rows, pagination fields, and cleaned `rows`. |
| `/analysis/rating-coverage` | `group_by=hospital_type`; `cohort=main`; `min_group_n=30` | Sample counts, coverage, exclusions, χ², p, V, expected frequencies, reference/footnote tables, warnings. |
| `/analysis/rating-by-group` | `cohort=all_rated`; `min_group_n=30` | Group counts, star distributions, H, p, ε², Holm pairwise comparisons, warnings. |
| `/analysis/high-rating-model` | `threshold=4`; `cohort=all_rated`; `diagnostics=false` | Counts, features, settings, fold scores, summary, paired differences, optional diagnostics, detail filenames. |
| `/analysis/high-rating-model/details` | `kind=roc`; `threshold=4`; `cohort=all_rated`; `limit=100`; `offset=0` | Parameters, total detail rows, pagination fields, and `rows`. |

### Parameter rules

- Data: `state` is a two-letter state/territory code, case insensitive.
  `rating_available=true` selects rated hospitals, `false` selects unrated,
  omitted selects both. Filters are combined before pagination. Limits are 1-500,
  offsets are nonnegative; an offset beyond the end returns an empty list.
- Analysis 1: `group_by` is `hospital_type`, `ownership`, or `emergency`;
  `cohort` is `main`, `with_va`, `acute`, or `cah`. Minimum group size is 1-10000,
  counted across rated and unrated hospitals. The default remains 30.
- Analysis 2: `cohort` is `all_rated`, `acute`, or `all_rated_common_groups`;
  minimum size is 5-10000 rated hospitals. Common groups use labels eligible in
  both full and Acute samples; the returned analysis `cohort` is `all_rated`,
  with `allowed_groups` recording that restriction.
- Analysis 3: `threshold` is 3, 4, or 5; `cohort` is `all_rated` or `acute`.
  Available files are all-rated thresholds 3/4/5 and Acute threshold 4.
  Diagnostics exist only for all-rated threshold 4. Missing combinations return
  an error rather than silently training or substituting another result.
- Model details: `kind` is `roc` or `oof`; the same model-availability rules apply.
  ROC rows contain model, FPR, and TPR. OOF rows contain hospital ID, actual class,
  fold, and each model's score and prediction. Pagination limits are 1-500.

Hospital rows use the exact column names and types listed by `/schema`, including
the source columns and seven derived columns. IDs and ZIP codes are strings,
missing values are `null`, and meaningful blank strings remain blank. Analysis
result arrays contain labeled records; statistics are objects with numeric fields
and reporting notes. `statistics=null` with a warning means the requested sample
cannot support that test, not that its p-value equals zero. Full analysis field
definitions and interpretation are in the linked analysis READMEs.

## Example requests

Use a browser, `/docs`, or curl. Quote URLs containing `&` in the terminal:

```bash
curl "http://127.0.0.1:8000/health"
curl "http://127.0.0.1:8000/data/hospitals?state=CT&rating_available=true&limit=5"
curl "http://127.0.0.1:8000/analysis/rating-coverage?group_by=ownership&cohort=acute"
curl "http://127.0.0.1:8000/analysis/rating-by-group?cohort=acute"
curl "http://127.0.0.1:8000/analysis/high-rating-model?threshold=5"
curl "http://127.0.0.1:8000/analysis/high-rating-model?threshold=4&diagnostics=true"
curl "http://127.0.0.1:8000/analysis/high-rating-model/details?kind=roc&limit=100&offset=0"
```

Health response for this snapshot:

```json
{"status": "ok", "cleaned_rows": 5435, "release_date": "2026-11-12"}
```

Other responses follow this structure (abbreviated, not the full payload):

```json
{
  "snapshot": {"dataset_id": "xubh-q36u", "release_date": "2026-11-12"},
  "result": {"threshold": 5, "rated_n": 3166, "high_n": 384}
}
```

### Analysis response example

Request: `/analysis/rating-coverage?group_by=hospital_type&cohort=main&min_group_n=30`.
The following excerpt uses the saved default result; other response fields are
omitted for readability:

```json
{
  "snapshot": {
    "dataset_id": "xubh-q36u",
    "release_date": "2026-11-12"
  },
  "result": {
    "analysis": "rating_coverage",
    "group_by": "hospital_type",
    "cohort": "main",
    "tested_n": 4480,
    "statistics": {
      "chi2": 1429.1768183084573,
      "dof": 1,
      "p_value": 0.0,
      "p_value_display": "< 0.001",
      "p_value_note": "Numerical tail underflow: software returned zero, not an exact zero probability.",
      "cramers_v": 0.5648120772948626,
      "min_expected": 441.16875,
      "n_expected_lt_5": 0
    }
  }
}
```

`chi2` and `dof` describe the test, `cramers_v` is the association size, and
`min_expected`/`n_expected_lt_5` help assess the approximation. Use
`p_value_display` when reporting the tiny p-value; numeric zero here is a
calculation limit, not an exact zero probability.

## Errors

| Status | Meaning | Example |
| --- | --- | --- |
| 400 | State code not present in the snapshot | `state=XX` |
| 404 | Requested model combination, diagnostics, or detail file unavailable | Acute threshold 3; threshold 5 diagnostics |
| 409 | Model format/parameters or sample counts do not match | Regenerate saved model results. |
| 422 | Wrong parameter type, option, or range | `threshold=6`, `limit=0`, invalid cohort |
| 503 | Required cleaned data or metadata missing/inconsistent | Run the relevant earlier stage. |

Application errors use `{"detail": "message"}`. FastAPI validation errors use
`{"detail": [...]}`, with the parameter location and validation message.
Unexpected file corruption or program errors may return 500 and require review
in the server terminal. Sources: [FastAPI parameters](https://fastapi.tiangolo.com/tutorial/query-params-str-validations/)
and [error handling](https://fastapi.tiangolo.com/tutorial/handling-errors/).

## Cache and scaling

Caches are per server process. After changing data or saved results, stop and
restart the server; `--reload` watches code and does not guarantee data refresh.
Model checks compare schema, requested parameters, and sample counts; these do
not prove that every saved score matches unchanged input values.

Pagination and compact model responses limit payload size. Precomputation avoids
training on each request. With much more data, move filtering and pagination to
an indexed database and use a shared result cache. Current data filtering reads
one cached DataFrame; model-detail requests still read their CSV into memory.
These are practical limits of the simple implementation.

## Dashboard integration and deployment

The dashboard requests `/pipeline` and `/pipeline/cleaning-log` for its overview,
and the analysis routes for selected parameters. ROC points use paginated detail
requests. Each chart displays its API request and response in an expander. The
dashboard does not read Parquet or call analysis functions directly.

Locally, the dashboard's `API_URL` defaults to `http://127.0.0.1:8000`. For separate
online services, set it to the API's public HTTPS base URL. Streamlit makes these
HTTP requests on the server, so browser CORS configuration is not needed here.

The API passed local checks. Its live base URL is
[https://cms-hospital-api-cd55.onrender.com](https://cms-hospital-api-cd55.onrender.com), and `/health` responds correctly.
The full online API check passed. Follow the [Render guide](../DEPLOYMENT.md): Python 3.11 is selected by
the root `.python-version`, the API binds to `0.0.0.0:$PORT`, and `/health` is the
health-check path. The API-check client allows 120 seconds for sleeping services.
Run `python 04_api/check_api.py --url "https://cms-hospital-api-cd55.onrender.com"`
to check all supported routes against the live service.
