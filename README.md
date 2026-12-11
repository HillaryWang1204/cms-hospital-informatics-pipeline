# CMS Hospital Informatics Project

This project studies who receives CMS hospital star ratings, how ratings differ
across hospital groups, and whether hospital characteristics distinguish high-rated
hospitals. It uses the fixed November 12, 2026 CMS snapshot.

## Project flow

Official CSV -> saved raw data -> cleaned data -> analyses -> API -> dashboard

Each stage has its own folder. Its README explains the inputs, decisions,
commands, and outputs; its Python file contains the code. Shared data stay in
`data/` so stages do not create separate copies of the same dataset.

```text
Final Project/
├── README.md
├── requirements.txt
├── 01_data_acquisition/
│   ├── README.md
│   └── download.py
├── 02_data_cleaning/
│   ├── README.md
│   └── clean.py
├── 03_analysis/
│   ├── README.md
│   └── rating_coverage.py
├── data/
│   ├── raw/
│   ├── processed/
│   └── metadata/
└── results/
    └── analysis_1/
```

The assignment and planning PDFs are kept locally in `Instruction/` and are not
included in the repository.

## Setup

Run these commands separately from the project folder:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Use the activated environment for every later command. The requirements file
lists direct dependencies for the current steps, not a complete environment lock.
After the full pipeline works, save the tested environment with
`python -m pip freeze > requirements-lock.txt`.

## Work through the stages

Run all commands from the project root, not from inside a stage folder.

| Stage | Guide | Status |
| --- | --- | --- |
| 1. Acquire and verify the snapshot | [Acquisition guide](01_data_acquisition/README.md) | Snapshot saved |
| 2. Clean and check the data | [Cleaning guide](02_data_cleaning/README.md) | Completed: 5,435 rows, 45 columns, no rows removed |
| 3. Run the three analyses | [Analysis guide](03_analysis/README.md) | Analysis 1 pooled and stratified runs completed and reviewed; Analyses 2 and 3 on hold |
| 4. Expose results through an API | Folder will be added when implemented | Planned |
| 5. Build the dashboard using the API | Folder will be added when implemented | Planned |
| 6. Write the design document and prepare the defense | Folder will be added when implemented | Planned |

## Current next step

Acquisition, cleaning, and Analysis 1 pooled and stratified runs are complete.
All 10 analysis JSON files have been refreshed to schema 2.0 and their saved
sample totals, exclusions, footnote counts, and reference totals checked.

See the [Analysis 1 results and interpretation](03_analysis/README.md).
No further rerun is required for the current checks. Analyses 2 and 3 remain on
hold pending review of the earlier stages.
