"""Synthetic new-input engineering tests; no independent EV data/model claim."""
from copy import deepcopy
import csv
import hashlib
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import joblib
import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from run_bmw_new_input import (
    ASSET_ID, BMW, COLUMNS, SCHEMA, UNITS,
    InputRouterError, load_trusted_model, load_manifest, run_batch,
    sha256_bytes, sha256_file,
)

TRIP = "TripA01"
ARTIFACT = {"bundle": {"name": "persistence"}, "thresholds": {"global": 2.0}}


def input_row(t=10, v=390):
    return {"asset_id": ASSET_ID, "trip_id": TRIP,
            "window_end_s": str(t), "source_window_sample_count": "100",
            "current_a": "10", "soc_pct": "70", "battery_temp_c": "25",
            "ambient_temp_c": "20", "speed_kmh": "30",
            "accel_mps2": "0", "voltage_v": str(v)}


def make_input(tmp_path, rows=None, *, change_manifest=None, fieldnames=COLUMNS):
    rows = [input_row(10, 390), input_row(20, 395), input_row(30, 400)] if rows is None else rows
    csv_path = tmp_path / "incoming_windows.csv"
    with csv_path.open("w", newline="", encoding="utf-8") as dst:
        writer = csv.DictWriter(dst, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    packages = json.loads((ROOT / "components/research_packages.json").read_text())["packages"]
    manifest = {
        "schema_version": SCHEMA, "component": "battery",
        "task": "voltage_monitoring", "asset_id": ASSET_ID,
        "trip_id": TRIP, "time_basis": "trip_elapsed_seconds",
        "source_git_blob_sha": BMW[TRIP][0],
        "source_window_representation": "caller_submitted_completed_10s_means",
        "original_package_sha256": packages["battery"]["sha256"],
        "input_sha256": sha256_file(csv_path), "units": UNITS,
    }
    if change_manifest is not None:
        change_manifest(manifest)
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(manifest), encoding="utf-8")
    return path, csv_path


def synthetic_model_loader(archive, trip, sha):
    assert trip == TRIP and len(sha) == 64
    return deepcopy(ARTIFACT), "c" * 64


def test_new_input_uses_frozen_stateful_battery_path_and_not_saved_result(tmp_path):
    manifest, csv_path = make_input(tmp_path)
    out = tmp_path / "new"
    report = run_batch(manifest, csv_path, tmp_path / "not_accessed.zip",
                       out, loader=synthetic_model_loader)
    assert report["status"] == "passed" and report["records"] == 3
    assert (report["available"], report["unavailable"]) == (2, 1)
    assert report["research_notifications"] == 1
    assert report["input_means_raw_sample_provenance_verified"] is False
    assert report["source_asset_id_unverified"] is True
    assert report["g5_full_acceptance"] is False
    assert report["g6_independent_ev_acceptance"] is False
    assert report["no_automated_physical_fault_diagnosis"] is True
    lines = [json.loads(line) for line in
             (out / "battery_new_input_results.jsonl").read_text().splitlines()]
    assert [r["status"] for r in lines] == ["unavailable", "available", "available"]
    assert lines[0]["unavailable_reason"] == "warmup"
    assert [r["prediction"]["value"] for r in lines] == [None, 390., 395.]
    assert lines[1]["decision"]["review"] is True
    assert lines[2]["decision"]["notification"] is True
    assert all(x["physical_failure_probability"] is None for x in lines)
    assert sha256_file(out / "battery_new_input_results.jsonl") == report["runtime_results_sha256"]
    with pytest.raises(InputRouterError, match="new output"):
        run_batch(manifest, csv_path, tmp_path / "unread.zip", out,
                  loader=synthetic_model_loader)


def test_missing_channel_abstains_and_preserves_time_causality(tmp_path):
    rows = [input_row(10), input_row(20, 395), input_row(30, 397),
            input_row(40, 399)]
    rows[1]["soc_pct"] = ""  # Missing sensor -> no zero or healthy replacement.
    manifest, path = make_input(tmp_path, rows)
    report = run_batch(manifest, path, tmp_path / "none.zip", tmp_path / "out",
                       loader=synthetic_model_loader)
    results = [json.loads(l) for l in
               (tmp_path / "out" / "battery_new_input_results.jsonl").read_text().splitlines()]
    assert [r["status"] for r in results] == [
        "unavailable", "unavailable", "unavailable", "available"]
    assert results[1]["unavailable_reason"] == "missing_or_invalid_input"
    assert results[2]["unavailable_reason"] == "warmup"
    assert results[3]["prediction"]["value"] == 397.
    assert report["research_notifications"] == 0
    assert all(r["physical_failure_probability"] is None for r in results)


def test_out_of_order_input_cannot_rewind_source_time(tmp_path):
    manifest, path = make_input(tmp_path,
        [input_row(10), input_row(20), input_row(10), input_row(30)])
    run_batch(manifest, path, tmp_path / "none.zip", tmp_path / "out",
              loader=synthetic_model_loader)
    results = [json.loads(l) for l in
               (tmp_path / "out" / "battery_new_input_results.jsonl").read_text().splitlines()]
    assert results[2]["unavailable_reason"] == "non_increasing_time"
    assert results[3]["unavailable_reason"] == "warmup"


@pytest.mark.parametrize("bad", [
    {"asset_id": "OTHER_EV"},
    {"trip_id": "TripA03"},
    {"source_window_sample_count": "99"},
])
def test_source_or_window_contract_mismatch_rejected_no_outputs(tmp_path, bad):
    row = input_row()
    row.update(bad)
    m, p = make_input(tmp_path, [row])
    with pytest.raises(InputRouterError):
        run_batch(m, p, tmp_path / "notloaded.zip", tmp_path / "out",
                  loader=synthetic_model_loader)
    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("change", [
    lambda x: x.update(task="lab_soh_forecast"),
    lambda x: x.update(asset_id="some_EV"),
    lambda x: x.update(time_basis="unix_seconds"),
    lambda x: x.update(source_git_blob_sha="a" * 40),
    lambda x: x.update(original_package_sha256="b" * 64),
    lambda x: x.update(units={"voltage_v": "kV"}),
    lambda x: x.update(unrecognized=True),
])
def test_incompatible_task_source_clock_model_or_units_rejected(tmp_path, change):
    m, p = make_input(tmp_path, change_manifest=change)
    with pytest.raises(InputRouterError):
        run_batch(m, p, tmp_path / "noload.zip", tmp_path / "out",
                  loader=synthetic_model_loader)
    assert not (tmp_path / "out").exists()


def test_manifest_rejects_submitted_csv_content_tampering(tmp_path):
    manifest, path = make_input(tmp_path)
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(InputRouterError, match="input CSV changed"):
        run_batch(manifest, path, tmp_path / "noload.zip", tmp_path / "out",
                  loader=synthetic_model_loader)
    assert not (tmp_path / "out").exists()


def test_unknown_feature_columns_including_future_target_rejected(tmp_path):
    m, p = make_input(tmp_path, fieldnames=(*COLUMNS, "future_voltage_v"))
    with pytest.raises(InputRouterError, match="header/order"):
        run_batch(m, p, tmp_path / "noload.zip", tmp_path / "out",
                  loader=synthetic_model_loader)


def test_freezing_original_model_requires_whole_zip_and_model_evidence(tmp_path):
    artifact_buffer = BytesIO()
    joblib.dump(deepcopy(ARTIFACT), artifact_buffer)
    original = artifact_buffer.getvalue()
    zip_path = tmp_path / "synthetic-only.zip"
    model_member = f"HealthCar_Battery/results/models/{TRIP}.joblib"
    with ZipFile(zip_path, "w") as z:
        z.writestr(model_member, original)
        z.writestr("HealthCar_Battery/EVIDENCE_SHA256.json",
                   json.dumps({f"results/models/{TRIP}.joblib": sha256_bytes(original)}))
    # This test has its own synthetic ZIP hash. Production only passes the
    # frozen original Battery registry digest; no test ZIP can pass CLI.
    synthetic_sha = sha256_file(zip_path)
    artifact, model_sha = load_trusted_model(zip_path, TRIP, synthetic_sha)
    assert artifact["bundle"]["name"] == "persistence"
    assert model_sha == sha256_bytes(original)
    with pytest.raises(InputRouterError, match="SHA-256 mismatch"):
        load_trusted_model(zip_path, TRIP, "a" * 64)


def test_frozen_model_exception_produces_no_successful_output(tmp_path):
    class BadRegressor:
        def predict(self, frame):
            return np.full(len(frame), float("nan"))
    m, p = make_input(tmp_path)
    artifact = {"bundle": {"name": "context_ridge", "model": BadRegressor()},
                "thresholds": {"global": 2.0}}
    def failing_model(*args):
        return artifact, "c" * 64
    with pytest.raises(InputRouterError, match="frozen Battery runtime failed"):
        run_batch(m, p, tmp_path / "synthetic.zip", tmp_path / "out",
                  loader=failing_model)
    assert not (tmp_path / "out").exists()


def test_valid_input_clock_malformed_emits_explicit_unavailable(tmp_path):
    m, p = make_input(tmp_path, [input_row("not-a-clock")])
    report = run_batch(m, p, tmp_path / "none.zip", tmp_path / "out",
                       loader=synthetic_model_loader)
    assert report["available"] == 0 and report["unavailable"] == 1
    line = json.loads((tmp_path / "out" / "battery_new_input_results.jsonl").read_text())
    assert line["unavailable_reason"] == "invalid_time"
