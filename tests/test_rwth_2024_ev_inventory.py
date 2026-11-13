"""Synthetic ZIP/source guard tests only. No original EV data required."""
import json
from pathlib import Path
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from inventory_rwth_2024_ev_archive import scan_zip


def fake_source(tmp_path):
    zpath = tmp_path / "rwth_sample.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr("package/Capacity_reference.csv", "Cycle,measured_capacity_Ah,date\n1,31.2,2024-04-05\n")
        z.writestr("package/vehicle_one_timeseries.csv", "voltage,current\n3.5,-2.0\n")
        z.writestr("package/README.txt", "This is synthetic test material")
    return zpath


def test_synthetic_manifest_never_claims_independent_soh(tmp_path):
    data = scan_zip(fake_source(tmp_path))
    assert data["status"] == "ORIGINAL_RWTH_ZIP_METADATA_ONLY"
    assert data["file_count"] == 3
    assert data["extension_counts"][".csv"] == 2
    assert len(data["zip_sha256"]) == 64
    csv_row = [r for r in data["files"] if "Capacity" in r["published_filename"]][0]
    assert csv_row["csv_column_names_only"] == ["Cycle", "measured_capacity_Ah", "date"]
    assert csv_row["filename_capacity_hint"] is True
    assert data["capacity_reference_measured_and_verified"] is False
    assert data["battery_b_soh_model_scored"] is False
    assert data["battery_g6_accepted"] is False
    assert "31.2" not in json.dumps(data)


def test_broken_archive_rejected(tmp_path):
    zpath = tmp_path / "broken.zip"
    zpath.write_bytes(b"not-a-zip")
    with pytest.raises(zipfile.BadZipFile):
        scan_zip(zpath)


def test_zip_path_traversal_rejected(tmp_path):
    zpath = tmp_path / "bad_path.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        z.writestr("../escape.txt", "synthetic")
    with pytest.raises(ValueError, match="unsafe ZIP path"):
        scan_zip(zpath)
