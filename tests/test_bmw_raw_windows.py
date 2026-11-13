"""Synthetic 0.1-second CSV tests of raw BMW window provenance, not real EV validation."""
import csv
import io
import json
from pathlib import Path
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from healthcar.bmw_raw_windows import (
    RawWindowError, audit_raw_csv_bytes, audit_original_bmw_zip,
    git_blob_sha1, hash_file,
)
from run_bmw_new_input import run_batch, InputRouterError
from test_g5_bmw_new_input import make_input, input_row, synthetic_model_loader

TRIP = "TripA01"
RAW_FIELDS = [
    "Time [s]", "Velocity [km/h]", "Battery Voltage [V]",
    "Battery Current [A]", "Battery Temperature [°C]", "SoC [%]",
    "Longitudinal Acceleration [m/s^2]", "Ambient Temperature [°C]",
]


def raw_source(*, samples=300):
    """Build a valid synthetic 0.1s recording, with 100 samples per window."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(RAW_FIELDS)
    for i in range(samples):
        v = 390 + 5 * (i // 100)
        writer.writerow([
            f"{i / 10:.1f}", "30", str(v), "10", "25",
            "70", "0", "20",
        ])
    return buf.getvalue().encode("latin1")


def submitted():
    return [input_row(10, 390), input_row(20, 395), input_row(30, 400)]


def numeric_rows():
    return [
        {k: (float(v) if k not in ("asset_id", "trip_id", "source_window_sample_count") else v)
         for k, v in row.items()}
        for row in submitted()
    ]


def test_reconstructs_three_completed_original_grid_windows():
    source = raw_source()
    result = audit_raw_csv_bytes(
        source, trip=TRIP, expected_git_blob_sha=git_blob_sha1(source),
        expected_source_rows=300, requested_rows=numeric_rows(),
    )
    assert result["input_means_raw_sample_provenance_verified"] is True
    assert result["verified_original_complete_10s_windows"] == 3
    assert result["verified_original_raw_sample_rows"] == 300
    assert result["matched_submitted_windows"] == 3
    assert result["input_physical_ev_identity_independently_verified"] is False
    assert result["independent_ev_validation"] is False


@pytest.mark.parametrize("edit,match", [
    (lambda rows: rows[1].update(voltage_v=396.0), "differs: voltage_v"),
    (lambda rows: rows[1].update(current_a=100.0), "differs: current_a"),
    (lambda rows: rows[1].update(soc_pct=None), "differs: soc_pct"),
    (lambda rows: rows[1].update(window_end_s=10.0), "unsorted, duplicate"),
    (lambda rows: rows[1].update(window_end_s=25.0), "off-grid"),
    (lambda rows: rows.reverse(), "unsorted, duplicate"),
])
def test_rejects_fabricated_or_reordered_windows(edit, match):
    source = raw_source()
    rows = numeric_rows()
    edit(rows)
    with pytest.raises(RawWindowError, match=match):
        audit_raw_csv_bytes(
            source, trip=TRIP, expected_git_blob_sha=git_blob_sha1(source),
            expected_source_rows=300, requested_rows=rows,
        )


def test_incomplete_raw_group_is_not_a_completed_window():
    source = raw_source(samples=299)
    with pytest.raises(RawWindowError, match="no complete 100-sample"):
        audit_raw_csv_bytes(
            source, trip=TRIP, expected_git_blob_sha=git_blob_sha1(source),
            expected_source_rows=299, requested_rows=numeric_rows(),
        )


def test_raw_source_gitblob_and_row_count_are_strict():
    source = raw_source()
    with pytest.raises(RawWindowError, match="SHA mismatch"):
        audit_raw_csv_bytes(
            source, trip=TRIP, expected_git_blob_sha="a" * 40,
            expected_source_rows=300, requested_rows=numeric_rows(),
        )
    with pytest.raises(RawWindowError, match="row count"):
        audit_raw_csv_bytes(
            source, trip=TRIP, expected_git_blob_sha=git_blob_sha1(source),
            expected_source_rows=301, requested_rows=numeric_rows(),
        )


def test_raw_zip_checks_exact_member_and_whole_zip_sha(tmp_path):
    source = raw_source()
    archive = tmp_path / "synthetic_original_only.zip"
    with zipfile.ZipFile(archive, "w") as z:
        z.writestr(f"HealthCar_Battery/data/raw/{TRIP}.csv", source)
    kwargs = dict(archive=archive, trip=TRIP, requested_rows=numeric_rows(),
                  original_zip_sha256=hash_file(archive),
                  expected_git_blob_sha=git_blob_sha1(source),
                  expected_source_rows=300)
    report = audit_original_bmw_zip(**kwargs)
    assert report["matched_submitted_windows"] == 3
    with pytest.raises(RawWindowError, match="package SHA-256 differs"):
        audit_original_bmw_zip(**{**kwargs, "original_zip_sha256": "f" * 64})


def test_raw_verified_batch_calls_verifier_before_model_and_labels_scope(tmp_path):
    manifest, csv_path = make_input(tmp_path, submitted())
    source = raw_source()
    calls = []

    def synthetic_raw_verifier(archive, trip, rows, package_sha, source_sha, count):
        calls.append(("raw", trip))
        assert package_sha and source_sha and count
        return audit_raw_csv_bytes(
            source, trip=trip, expected_git_blob_sha=git_blob_sha1(source),
            expected_source_rows=300, requested_rows=rows,
        )

    def after_raw_model_loader(*args):
        calls.append(("model", args[1]))
        return synthetic_model_loader(*args)

    report = run_batch(
        manifest, csv_path, tmp_path / "not-loaded.zip",
        tmp_path / "verified", loader=after_raw_model_loader,
        verify_raw_windows=True, raw_verifier=synthetic_raw_verifier,
    )
    assert calls == [("raw", TRIP), ("model", TRIP)]
    assert report["input_means_raw_sample_provenance_verified"] is True
    assert report["raw_source_window_audit"]["matched_submitted_windows"] == 3
    assert report["source_asset_id_unverified"] is True
    assert report["g5_full_acceptance"] is False


def test_raw_mismatch_refuses_to_deserialize_model_or_create_output(tmp_path):
    rows = submitted()
    rows[2]["voltage_v"] = "405"  # Is a valid CSV but not derived from raw.
    m, p = make_input(tmp_path, rows)
    source = raw_source()
    called = []
    def verifier(archive, trip, rows, package_sha, source_sha, count):
        return audit_raw_csv_bytes(
            source, trip=trip, expected_git_blob_sha=git_blob_sha1(source),
            expected_source_rows=300, requested_rows=rows,
        )
    def model_should_not_be_loaded(*args):
        called.append("unsafe model load")
        return synthetic_model_loader(*args)
    with pytest.raises(InputRouterError, match="primary-source window verification failed"):
        run_batch(m, p, tmp_path / "unused.zip", tmp_path / "must_not_exist",
                  loader=model_should_not_be_loaded,
                  verify_raw_windows=True, raw_verifier=verifier)
    assert called == []
    assert not (tmp_path / "must_not_exist").exists()
