# Step 5: Dashboard

[Project guide](../README.md) | [API guide](../04_api/README.md)

## Purpose

An interactive Streamlit interface for the full CMS pipeline. Every dataset,
summary, and analysis comes from the API through HTTP. The dashboard only reshapes
returned tables for display; it does not read Parquet/CSV files, import analysis
code, run statistical tests, or fit models.

## Run locally

From the project root, install the updated dependencies:

```bash
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Keep the API running in terminal 1:

```bash
python -m uvicorn api:app --app-dir 04_api --reload --host 127.0.0.1 --port 8000
```

In terminal 2, from the same project root:

```bash
source .venv/bin/activate
python -m streamlit run 05_dashboard/app.py
```

Open <http://localhost:8501>. Keep both services running while using the dashboard.
Ctrl+C stops a service in its terminal.

## Pages

| Page | Controls and content | Main API routes |
| --- | --- | --- |
| Overview & cleaning | Source, dimensions, pipeline, cleaning log, missingness, paginated hospitals with state/rating filters | `/pipeline`, `/pipeline/cleaning-log`, `/data/hospitals` |
| Who gets rated? | Grouping, hospital sample, minimum group size; coverage chart, tests, exclusions, footnotes and external reference | `/analysis/rating-coverage` |
| Rating distributions | Full/Acute/common-group samples, minimum size; 1-5 star distributions, global test, Holm comparisons | `/analysis/rating-by-group` |
| High-rating classification | Outcome thresholds 3/4/5, Acute threshold 4, optional default diagnostics; model metrics, ROC, folds and confusion matrices | `/analysis/high-rating-model` and `/details` |

Each result chart has an expander with its request URL and JSON response. ROC
details are fetched across all API pages. Classification controls only offer
precomputed combinations; diagnostics are available for all-rated threshold 4.

## Display choices

Coverage and star charts use 100% stacked bars to compare groups of different
sizes. Hover labels and tables preserve counts and percentages. Small groups
remain visible with an excluded label instead of silently disappearing. Coverage
charts use short hospital-type labels with full names in tooltips. Pairwise
p-values use scientific notation, and model bars follow baseline → structural
→ rating-derived comparison order.
Star distributions retain more information than a mean or median alone.
The one-star segment uses a darker starting shade and thin borders separate
segments. Tables provide exact values without relying on color alone.

The model page shows mean fold AUC and a metric table, then pooled out-of-fold
ROC curves. These are different summaries and are labeled accordingly. Line
styles supplement colors; tables provide a text alternative to charts. Small
samples, selection, and causal limits are explained alongside results. Findings
are not hard-coded to remain true when parameters change.

## Configuration and deployment

The app reads `API_URL`, defaulting to `http://127.0.0.1:8000`. For a separate API
host, set the actual reachable address before starting Streamlit:

```bash
export API_URL="https://your-api-host.example"
python -m streamlit run 05_dashboard/app.py
```

The example host is a placeholder. Localhost works only when the API is reachable
on the dashboard server itself. Local implementation does not satisfy the online
deployment requirement; both services still need to be hosted and tested together.

Invalid state filters display a warning within the hospital browser, keeping
the overview available. Streamlit 1.50 is required for the current table width API.

Each request allows 120 seconds and shows a waiting message, which helps when
a free API service is waking up. HTTP responses are cached for 60 seconds, with
at most 100 entries. Timeout and cache duration serve different purposes. The sidebar
refresh button clears dashboard responses. Changes to data or precomputed results
also require an API restart. API failures produce a visible message; there is no
local-file fallback. Sources: [Streamlit charts](https://docs.streamlit.io/develop/api-reference/charts/st.altair_chart)
and [response caching](https://docs.streamlit.io/develop/api-reference/caching-and-state/st.cache_data).

## Verification

With the API running, in another activated terminal:

```bash
python 04_api/check_api.py
python 05_dashboard/check_dashboard.py
```

The dashboard check uses Streamlit AppTest against the real API. It exercises all
four pages, filters, thresholds, diagnostics, and Acute/common-group selections.
It does not replace browser layout review. In the browser, check chart labels,
tooltips, excluded groups, API expanders, and navigation. Capture screenshots
after verifying the layout for the final design document.

Local status: the dashboard runs, and all four pages and expanders have been
manually checked. The [online dashboard](https://cms-hospital-dashboard-onhg.onrender.com) is deployed
and its service health check passed. All four pages and controls were manually
checked online. These checks do not constitute load testing.

Follow the [Render guide](../DEPLOYMENT.md) to deploy using Python 3.11 from the
root `.python-version`. Set `API_URL` to the live API address and bind Streamlit
to `0.0.0.0:$PORT`. The deployed API is [https://cms-hospital-api-cd55.onrender.com](https://cms-hospital-api-cd55.onrender.com).
