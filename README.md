# CMS Hospital Informatics Project

This course project uses CMS hospital data to answer three questions:

1. Which hospitals receive a star rating?
2. Do star-rating distributions differ by hospital ownership?
3. Can hospital characteristics distinguish high-rated hospitals?

The project uses a fixed November 12, 2026 snapshot: 5,435 hospitals and 38 source
columns. Acquisition, cleaning, and analysis are complete. The API and dashboard
are deployed; online dashboard pages and controls have been checked.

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
├── 06_documentation/        # Design document and dashboard screenshots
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
| 4. Build the API | [API guide](04_api/README.md) | Local and online API checks passed |
| 5. Build the dashboard | [Dashboard guide](05_dashboard/README.md) | Local and online pages/controls checked |
| 6. Document and defend the project | [Design document](06_documentation/DESIGN_DOCUMENT.md) | Document prepared; defense preparation pending |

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

- [Dashboard](https://cms-hospital-dashboard-onhg.onrender.com)
- [API documentation](https://cms-hospital-api-cd55.onrender.com/docs)
- [API health check](https://cms-hospital-api-cd55.onrender.com/health)

The full online API check passed. The dashboard service health check passed, and its four pages and controls were
manually checked online.
Both services use Render; free services may take time to wake after inactivity.
See the [deployment guide](DEPLOYMENT.md) for settings and verification.

## Next step

Read the [design document](06_documentation/DESIGN_DOCUMENT.md) and prepare the
15-minute defense. The findings describe
associations within this snapshot, not causal effects or future performance.
