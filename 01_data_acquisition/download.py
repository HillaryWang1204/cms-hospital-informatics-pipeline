"""Download the CMS file and save basic information about the snapshot."""

import argparse
import csv
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parents[1]
DATA_URL = (
    "https://data.cms.gov/provider-data/sites/default/files/resources/"
    "d3bf87c5505155f549d603688414f3c6_1793059553/"
    "Hospital_General_Information_2.csv"
)
METADATA_URL = "https://data.cms.gov/provider-data/api/1/metastore/schemas/dataset/items/xubh-q36u"
RELEASE_DATE = "2026-11-12"
EXPECTED_SHA256 = "ff2a82a7149975fb86348e7f901aa3bcd9f3701e8b0ecd0ab34702df193ff559"
SOURCE_PAGE = "https://data.cms.gov/provider-data/dataset/xubh-q36u"
RAW_FILE = ROOT / "data/raw/hospital_general_information.csv"
METADATA_FILE = ROOT / "data/metadata/snapshot.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, help="CSV downloaded from the CMS website")
    args = parser.parse_args()

    # Keep the original snapshot instead of replacing it on another run.
    if RAW_FILE.exists() or METADATA_FILE.exists():
        raise FileExistsError(
            "A snapshot already exists. Keep it and use it for the next step."
        )

    if args.file:
        # A browser download is also a valid way to acquire the official CSV.
        content = args.file.read_bytes()
        final_url = None
        last_modified = None
        acquisition_method = "manual download from CMS website"
    else:
        request = Request(DATA_URL, headers={"User-Agent": "CMS-course-project/1.0"})
        print("Downloading CMS Hospital General Information...")
        try:
            with urlopen(request, timeout=120) as response:
                content = response.read()
                final_url = response.geturl()
                last_modified = response.headers.get("Last-Modified")
        except HTTPError as error:
            if error.code == 403:
                raise SystemExit(
                    "CMS refused the download (HTTP 403). Download the full CSV at\n"
                    f"{SOURCE_PAGE}\n"
                    'Then run: python 01_data_acquisition/download.py --file "/path/to/downloaded.csv"'
                ) from None
            raise
        acquisition_method = "programmatic CSV download"

    # This project uses one fixed release, not whichever version is newest.
    sha256 = hashlib.sha256(content).hexdigest()
    if sha256 != EXPECTED_SHA256:
        raise ValueError(
            "The file does not match the fixed November 12, 2026 snapshot. "
            "Nothing was saved. Check the download source. "
            f"Received SHA256: {sha256}"
        )

    # Check that the response is a hospital CSV before saving it.
    csv_text = content.decode("utf-8-sig")
    reader = csv.reader(io.StringIO(csv_text))
    columns = next(reader, [])
    required_columns = [
        "Facility ID",
        "Hospital Type",
        "Hospital Ownership",
        "Hospital overall rating",
    ]
    missing = [name for name in required_columns if name not in columns]
    if missing:
        raise ValueError(f"Expected CSV columns are missing: {missing}")

    row_count = 0
    for row in reader:
        if not row:
            continue
        if len(row) != len(columns):
            raise ValueError(f"Unexpected number of fields in data row {row_count + 1}")
        row_count += 1
    if row_count == 0:
        raise ValueError("The downloaded CSV has no data rows.")

    metadata = {
        "dataset": "CMS Hospital General Information",
        "dataset_id": "xubh-q36u",
        "source_page": SOURCE_PAGE,
        "metadata_url": METADATA_URL,
        "acquisition_method": acquisition_method,
        "download_url": None if args.file else DATA_URL,
        "official_download_url": DATA_URL,
        "final_url": final_url,
        "downloaded_at_utc": None if args.file else datetime.now(timezone.utc).isoformat(),
        "saved_at_utc": datetime.now(timezone.utc).isoformat(),
        "imported_from": args.file.name if args.file else None,
        "release_date": RELEASE_DATE,
        "modified_date": "2026-10-26",
        "release_date_note": "Verified against CMS metastore API on 2026-12-11; release and URL are pinned for reproducibility.",
        "http_last_modified": last_modified,
        "sha256": sha256,
        "raw_rows": row_count,
        "raw_columns": len(columns),
        "columns": columns,
    }

    RAW_FILE.parent.mkdir(parents=True, exist_ok=True)
    METADATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    RAW_FILE.write_bytes(content)
    METADATA_FILE.write_text(json.dumps(metadata, indent=2), encoding="utf-8")

    print("Saved:", RAW_FILE)
    print("Rows:", row_count)
    print("Columns:", len(columns))
    print("Column names:")
    for name in columns:
        print(" -", name)
    print("SHA256:", metadata["sha256"])
    print("Metadata:", METADATA_FILE)


if __name__ == "__main__":
    main()
