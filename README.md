# CMS Hospital Informatics Project

This course project uses CMS hospital data to answer three questions:

1. Which hospitals receive a star rating?
2. Do star-rating distributions differ by hospital ownership?
3. Can hospital characteristics distinguish high-rated hospitals?

The project uses a fixed November 12, 2026 snapshot: 5,435 hospitals and 38 source
columns. Acquisition, cleaning, and analysis are complete. The API and dashboard
are the next stages.

## Project structure

```text
Final Project/
├── README.md
├── requirements.txt
├── 01_data_acquisition/      # Download and verify the snapshot
├── 02_data_cleaning/         # Clean and check the data
├── 03_analysis/
│   ├── README.md
│   ├── analysis1/           # Rating availability
│   ├── analysis2/           # Rating distributions
│   └── analysis3/           # High-rating classification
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

| Stage | Guide | Status |
| --- | --- | --- |
| 1. Acquire data | [Acquisition](01_data_acquisition/README.md) | Complete |
| 2. Clean data | [Cleaning](02_data_cleaning/README.md) | Complete |
| 3. Run analyses | [Analyses](03_analysis/README.md) | Complete |
| 4. Build the API | To be added | Planned |
| 5. Build the dashboard | To be added | Planned |
| 6. Write the design document and prepare the defense | To be added | Planned |

Follow the guides in order. If the raw snapshot is already present, skip download:
the acquisition script deliberately refuses to overwrite it. Derived outputs can
be rebuilt by running cleaning and analysis.

## Next step

Build an API for the completed analyses, then a dashboard that calls the API.
The findings describe associations within this snapshot, not causal effects or
future hospital performance.
