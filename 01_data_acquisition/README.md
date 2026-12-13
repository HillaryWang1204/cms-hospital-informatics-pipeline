# Step 1: Data acquisition

[Project guide](../README.md)

## Purpose

Save one fixed CMS snapshot and record its source, size, and file hash. The raw
file is kept unchanged for the rest of the project.

## Data source

| Item | Value |
| --- | --- |
| Dataset | CMS Hospital General Information |
| Dataset ID | `xubh-q36u` |
| Release date | November 12, 2026 |
| Modified date | October 26, 2026 |
| Official filename | `Hospital_General_Information_2.csv` |
| Size | 5,435 hospitals × 38 columns |

Sources: [dataset page](https://data.cms.gov/provider-data/dataset/xubh-q36u),
[metadata API](https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/xubh-q36u),
and [fixed CSV](https://data.cms.gov/provider-data/sites/default/files/resources/d3bf87c5505155f549d603688414f3c6_1793059553/Hospital_General_Information_2.csv).
Dates and the file URL were checked against CMS metadata on December 11, 2026.
The script uses the fixed URL because the latest CMS release may change.

Expected SHA256:

```text
ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559
```

The hash identifies the exact file bytes. A separately exported CSV can contain
the same records but have a different hash because of formatting.

## Run

From the project root, after the environment setup:

```bash
python 01_data_acquisition/download.py
```

If CMS returns HTTP 403, download the fixed CSV in a browser and import it:

```bash
python 01_data_acquisition/download.py --file "/path/to/Hospital_General_Information_2.csv"
```

The script checks the hash, required columns, and field count in each row before
saving. If a snapshot already exists, skip this step and proceed to cleaning.

## Outputs

- `data/raw/hospital_general_information.csv`: unchanged source file.
- `data/metadata/snapshot.json`: source, dates, hash, dimensions, and column names.

Existing files are not overwritten. Manual imports record the filename and import
time; the browser download time is unknown. This is public hospital-level data,
not patient records. Attribute CMS as the source; see [CMS data-use information](https://data.cms.gov/provider-data/topics/hospitals/about-data).
