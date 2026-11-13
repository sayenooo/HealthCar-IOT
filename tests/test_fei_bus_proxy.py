"""Synthetic buses; no Fei original rows or invented field outcomes in GitHub."""
import csv
import hashlib
import json
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from benchmark_fei_bus_proxy import FILES, run_study, verify_manifest


def synthetic_sources(tmp_path, *, fake_bad_checksum=False):
    folder = tmp_path / "source"
    folder.mkdir()
    manifest = {"dataset_id": "j9ky68gnd3", "version": 3, "files": {}}
    for num, filename in enumerate(FILES):
        path = folder / filename
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["SOH", "SOH(OCV)", "mileage"])
            for i in range(12):
                # Deliberately different fleet domain offsets and source order.
                writer.writerow([0.97 - i*0.001 - num*0.06,
                                 1.2 + 0.01*i,
                                 i*1200 + num*5000])
        raw = path.read_bytes()
        manifest["files"][filename] = {
            "sha256": hashlib.sha256(raw).hexdigest(),
            "bytes": len(raw),
        }
    if fake_bad_checksum:
        manifest["files"][FILES[0]]["sha256"] = "0" * 64
    return folder, manifest


def test_four_real_bus_proxy_protocol_never_declares_g6_acceptance(tmp_path):
    folder, meta = synthetic_sources(tmp_path)
    result = run_study(folder, meta)
    assert result["status"] == "REAL_BUS_PROXY_ONLY_LEAVE_ONE_VEHICLE_OUT"
    assert result["physical_vehicle_heldout_folds"] == 4
    assert set(result["folds"]) == {"vin1", "vin5", "vin12", "vin19"}
    assert all(x["train_bus_count"] == 3 and x["held_out_rows"] == 12
               for x in result["folds"].values())
    assert all(x["row_random_split"] is False for x in result["folds"].values())
    assert result["target_is_independently_measured_reference_soh"] is False
    assert result["model_is_healthcar_original_battery_model"] is False
    assert result["battery_b_reference_soh_validated"] is False
    assert result["battery_g6_accepted"] is False
    assert result["model_predictions_or_raw_rows_exported"] is False
    assert "1.2" not in str(result["folds"])
    assert result["source_summary"]["vin1"]["ocv_index_above_one_count"] == 12


def test_publisher_checksum_required_and_actual_bytes_verified(tmp_path):
    folder, meta = synthetic_sources(tmp_path, fake_bad_checksum=True)
    with pytest.raises(ValueError, match="SHA-256"):
        verify_manifest(folder, meta)


def test_fail_on_missing_bus(tmp_path):
    folder, meta = synthetic_sources(tmp_path)
    (folder / FILES[2]).unlink()
    with pytest.raises(ValueError, match="byte size"):
        run_study(folder, meta)


def test_wrong_publisher_identity_version_rejected(tmp_path):
    folder, meta = synthetic_sources(tmp_path)
    meta["version"] = 2
    with pytest.raises(ValueError, match="dataset/version"):
        run_study(folder, meta)


def test_no_false_validation_from_tampered_proxy_target(tmp_path):
    folder, meta = synthetic_sources(tmp_path)
    file = folder / FILES[3]
    file.write_text("SOH,SOH(OCV),mileage\n" + "1.0,1.3,0\n" * 12)
    with pytest.raises(ValueError, match="byte size mismatch|SHA-256"):
        run_study(folder, meta)


def test_unknown_publisher_schema_blocked(tmp_path):
    folder, meta = synthetic_sources(tmp_path)
    path = folder / FILES[0]
    path.write_text("target,mileage\n" + "0.99,100\n" * 12)
    newbytes = path.read_bytes()
    meta["files"][FILES[0]] = {
        "sha256": hashlib.sha256(newbytes).hexdigest(), "bytes": len(newbytes)
    }
    with pytest.raises(ValueError, match="missing Fei original"):
        run_study(folder, meta)


def test_nonfinite_labels_excluded_not_replaced(tmp_path):
    folder, meta = synthetic_sources(tmp_path)
    path = folder / FILES[1]
    original = path.read_text().splitlines()
    original[1] = "nan,1.2,5000"
    path.write_text("\n".join(original) + "\n")
    raw = path.read_bytes()
    meta["files"][FILES[1]] = {
        "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
    }
    result = run_study(folder, meta)
    assert result["source_summary"]["vin5"]["excluded_rows"] == 1
    assert result["battery_g6_accepted"] is False


def test_equal_vehicle_weighting_not_row_weighting(tmp_path):
    folder, meta = synthetic_sources(tmp_path)
    # Add 30 extra identical rows to one training bus, without changing
    # the fixed four-vehicle split/constant candidate set.
    path = folder / FILES[1]
    with path.open("a") as f:
        f.write("0.7,1.2,12000\n"*30)
    raw=path.read_bytes()
    meta["files"][FILES[1]] = {
        "sha256": hashlib.sha256(raw).hexdigest(), "bytes": len(raw),
    }
    result=run_study(folder,meta)
    assert result["folds"]["vin12"]["train_bus_count"] == 3
    assert result["folds"]["vin12"]["held_out_rows"] == 12
    assert result["battery_g6_accepted"] is False
