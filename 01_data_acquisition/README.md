# Step 1: Data acquisition

[Back to project guide](../README.md)

## Fixed data snapshot

- Dataset: CMS Hospital General Information, `xubh-q36u`.
- Release: November 12, 2026; modified: October 26, 2026.
- Official filename: `Hospital_General_Information_2.csv`.
- Size: 5,435 hospitals and 38 source columns.
- SHA256: `ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559`.
- [Dataset page](https://data.cms.gov/provider-data/dataset/xubh-q36u).
- [CMS metadata API](https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/xubh-q36u).
- [Fixed CSV](https://data.cms.gov/provider-data/sites/default/files/resources/d3bf87c5505155f549d603688414f3c6_1793059553/Hospital_General_Information_2.csv).

Release, modification date, and static URL were checked against the CMS metadata
API on December 11, 2026. That API describes the current release and may change.
The script deliberately pins the static file and checks its hash so a later
release cannot silently replace the study snapshot. The datastore CSV export can
serialize quotes differently, so its byte hash is not the reference for this project.

## Acquisition

For a fresh project with no saved snapshot:

```bash
python 01_data_acquisition/download.py
```

If CMS returns HTTP 403, download the fixed CSV linked above in your browser.
Import it with the actual local path, for example:

```bash
python 01_data_acquisition/download.py --file "/path/to/Hospital_General_Information_2.csv"
```

Both routes check the same SHA256, required column names, and row field counts.
They save `data/raw/hospital_general_information.csv` and
`data/metadata/snapshot.json`. An existing snapshot is never overwritten.
If these files already exist, skip acquisition and continue with cleaning.
The import source is recorded as a filename, without the user's local path.
Manual import time is recorded separately from the unknown browser download time.
