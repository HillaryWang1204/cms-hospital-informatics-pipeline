# CMS Hospital Informatics Project

This course project uses CMS hospital data to answer three questions:

1. Which hospitals receive a star rating?
2. Do star-rating distributions differ by hospital ownership?
3. Can hospital characteristics distinguish high-rated hospitals?

The project uses a fixed November 12, 2026 snapshot: 5,435 hospitals and 38 source
columns. Acquisition, cleaning, and analysis are complete. The API and dashboard
work locally; online deployment is pending.

## Project structure

```text
Final Project/
├── README.md
├── requirements.txt
├── .python-version          # Render Python 3.11
├── DEPLOYMENT.md            # Online deployment and verification
├── 01_data_acquisition/      # Download and verify the snapshot
├── 02_data_cleaning/         # Clean and check the data
├── 03_analysis/
│   ├── README.md
│   ├── analysis1/           # Rating availability
│   ├── analysis2/           # Rating distributions
│   └── analysis3/           # High-rating classification
├── 04_api/                  # FastAPI routes and local checks
├── 05_dashboard/            # Streamlit interface and local checks
├── data/
│   ├── raw/
│   ├── processed/
│   └── metadata/
└── results/
    ├── analysis_1/
    ├── analysis_2/
    └── analysis_3/
```

Each stage contains code and a README. Shared data stay in `data/`; analysis
outputs stay in `results/`. Course PDFs in `Instruction/` are local only.

## Setup and run order

Run commands from the project root. Create the environment once:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

For later sessions, activate it with `source .venv/bin/activate`.
The requirements file lists package ranges; it is not an exact environment lock.
Local analysis used Python 3.9; `.python-version` selects Python 3.11 for Render.
The deployment environment must be verified separately.

| Stage | Guide | Status |
| --- | --- | --- |
| 1. Acquire data | [Acquisition](01_data_acquisition/README.md) | Complete |
| 2. Clean data | [Cleaning](02_data_cleaning/README.md) | Complete |
| 3. Run analyses | [Analyses](03_analysis/README.md) | Complete |
| 4. Build the API | [API guide](04_api/README.md) | Local checks passed |
| 5. Build the dashboard | [Dashboard guide](05_dashboard/README.md) | Local pages and controls checked |
| 6. Write the design document and prepare the defense | To be added | Planned |

Follow the guides in order. If the raw snapshot is already present, skip download:
the acquisition script deliberately refuses to overwrite it. Derived outputs can
be rebuilt by running cleaning and analysis.

## Run the local application

After setup, keep the API running in terminal 1:

```bash
python -m uvicorn api:app --app-dir 04_api --reload --host 127.0.0.1 --port 8000
```

In terminal 2, activate `.venv` and start the dashboard:

```bash
source .venv/bin/activate
python -m streamlit run 05_dashboard/app.py
```

Open <http://localhost:8501>. API documentation is at <http://127.0.0.1:8000/docs>.
Both terminals must stay running. See each guide for verification commands.

## Online deployment

Live API and dashboard URLs are not available yet. Follow the
[Render deployment guide](DEPLOYMENT.md) to deploy both services from the same
GitHub commit and verify them together. The dashboard must use the public API
address through `API_URL`; it cannot use localhost for a separate service.

Python 3.11 is selected by `.python-version`. Both services bind to `0.0.0.0`
and Render's `$PORT`. Free services may sleep, so the dashboard allows 120 seconds
per request and displays a waiting message. Cache duration remains 60 seconds.
Local access alone does not satisfy the course's online requirement.

## Next step

Commit and push the deployment files, create the API service first, then create
the dashboard service with its `API_URL`. Add the actual URLs here after online
checks pass, then complete the design document and defense preparation.
The findings describe associations within this snapshot, not causal effects or
future hospital performance.
