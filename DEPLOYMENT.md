# Deploy on Render

[Project guide](README.md) | [API](04_api/README.md) | [Dashboard](05_dashboard/README.md)

## Runtime

The root `.python-version` selects Python 3.11 on Render. A value of `3.11`
selects the latest available 3.11 patch; it does not lock an exact patch. Render's
`PYTHON_VERSION` environment variable takes precedence and must include a patch
number if used. Avoid an accidental override to a different minor version.
See [Render's Python configuration](https://render.com/docs/python-version).

Local analysis used Python 3.9. Deployment uses 3.11 so the constrained scientific
packages can use compatible wheels. Build and online checks are still required;
the two environments are not claimed to be identical. Record the actual deployed
version and resolved dependencies after the first successful build. Numerical
checks allow small relative float roundoff across environments while keeping
counts and labels exact.

## Before creating services

Commit and push the current API, dashboard, requirements, runtime file, data, and
results to GitHub. Both services must deploy the same commit. Connect Render to
the repository `HillaryWang1204/cms-hospital-informatics-pipeline`.
Use branch `main` and leave Root Directory empty so project-relative paths work.

## Create the API first

Create a Python Web Service with these settings:

| Setting | Value |
| --- | --- |
| Build command | `python -m pip install -r requirements.txt` |
| Start command | `python -m uvicorn api:app --app-dir 04_api --host 0.0.0.0 --port $PORT` |
| Health-check path | `/health` |
| Python | From `.python-version` |

Use the Free instance if available for the account. After deployment, open the
assigned HTTPS URL followed by `/health` and `/docs`. Then run locally:

```bash
python 04_api/check_api.py --url "https://cms-hospital-api-cd55.onrender.com"
```

The URL above is the deployed API. Do not deploy the API with the
local `127.0.0.1:8000` binding or `--reload`.

## Create the dashboard

Create a second Python Web Service from the same repository:

| Setting | Value |
| --- | --- |
| Build command | `python -m pip install -r requirements.txt` |
| Start command | `python -m streamlit run 05_dashboard/app.py --server.port $PORT --server.address 0.0.0.0 --server.headless true` |
| Environment variable | `API_URL` = the actual API HTTPS base URL, without `/docs` or `/health` |
| Python | From `.python-version` |

Both services bind to `0.0.0.0` and the port supplied by Render. Dashboard requests
use the API's public HTTPS address, not localhost. Open the dashboard URL, confirm
its sidebar API address, and check all pages, parameters, API expanders, and charts.

## Cold starts and final verification

[Render free services](https://render.com/docs/free) sleep after 15 idle minutes
and need time to wake. Dashboard requests allow 120 seconds and show a waiting
message; that reduces timeouts but does not guarantee availability. The 60-second
response cache is separate from this 120-second request timeout. Before a demo,
open the API `/health`, wait for a successful response, then open the dashboard.
If a request times out, wait and use the dashboard refresh button.

After both services work:

1. Run the API check against the real HTTPS address.
2. Check the dashboard from another browser or device without local services.
3. Record the tested commit, Python/package versions, and both live URLs.
4. Add the live URLs to the root, API, and dashboard READMEs.
5. Capture dashboard screenshots for the design document.

Current status: API deployed at [https://cms-hospital-api-cd55.onrender.com](https://cms-hospital-api-cd55.onrender.com);
full online API checks passed.
Dashboard: [https://cms-hospital-dashboard-onhg.onrender.com](https://cms-hospital-dashboard-onhg.onrender.com); service health check passed.
All four dashboard pages and controls were manually checked online.
Screenshots and final submission documentation remain to be completed.
