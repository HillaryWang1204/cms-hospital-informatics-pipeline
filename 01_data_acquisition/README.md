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
and the **Download full dataset** button on the dataset page.
Dates and the file URL were checked against CMS metadata on December 11, 2026.
The file hash fixes the study snapshot. A metadata-listed file URL is not a
guaranteed permanent or directly accessible download link.

Expected SHA256:

```text
ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559
```

The hash identifies the exact file bytes. A separately exported CSV can contain
the same records but have a different hash because of formatting.

## Run

The study file was downloaded from the [CMS dataset page](https://data.cms.gov/provider-data/dataset/xubh-q36u)
using **Download full dataset**. From the project root, import that downloaded CSV:

```bash
python 01_data_acquisition/download.py --file "/path/to/Hospital_General_Information_2.csv"
```

Optional automatic download:

```bash
python 01_data_acquisition/download.py --download
```

This option checks the metadata release, then reads its CSV download URL rather
than hard-coding a resource path. CMS can still reject direct access or change the
release. If it fails, use the website button. The SHA256 must match the study file;
an export with different quoting can fail that byte check even if its records match.
The repository already includes the verified original snapshot, so no new download
is needed to reproduce later steps. Do not substitute a newer release silently.

The script checks the hash, required columns, and field count in each row before
saving. If a snapshot already exists, skip this step and proceed to cleaning.

## Outputs

- `data/raw/Hospital_General_Information_2.csv`: unchanged source file.
- `data/metadata/snapshot.json`: source, dates, hash, dimensions, and column names.

Existing files are not overwritten. Manual imports record the filename and import
time; the browser download time is unknown. This is public hospital-level data,
not patient records. Attribute CMS as the source; see [CMS data-use information](https://data.cms.gov/provider-data/topics/hospitals/about-data).
