"""Synthetic-contract tests only. No Changan telemetry or inferred fault labels."""
import csv
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/audit_changan_field_csv.py"
HEADERS = [
    "terminaltime", "soc", "speed", "totalodometer", "chargestatus",
    "totalvoltage", "totalcurrent", "minvoltagebattery",
    "maxvoltagebattery", "mintemperaturevalue", "maxtemperaturevalue",
    "batteryvoltage", "probetemperatures",
]
ROW = [
    "2023-01-01 00:00:00", "50", "0", "1000", "charging",
    "350.2", "-12.0", "3.60", "3.70", "10", "12",
    "[3.60, 3.70]", "[10, 12]",
]


def write_csv(path, columns=HEADERS, rows=None):
    with path.open("w", encoding="utf-8", newline="") as output:
        writer = csv.writer(output)
        writer.writerow(columns)
        writer.writerows([ROW] if rows is None else rows)


def run_audit(path, output, extra=()):
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--input", str(path),
         "--output", str(output), *extra],
        capture_output=True, text=True,
    )


def test_clean_sample_is_schema_only_not_scientific_validation(tmp_path):
    source = tmp_path / "field.csv"
    report = tmp_path / "audit.json"
    write_csv(source)
    before = source.read_bytes()
    result = run_audit(source, report)
    assert result.returncode == 0, result.stderr
    data = json.loads(report.read_text())
    assert data["scientific_acceptance"] is False
    assert data["independent_ev_test_passed"] is False
    assert data["capacity_soh_prediction_validated"] is False
    assert data["fault_detection_validated"] is False
    assert data["data_access_permission_assessed"] is False
    assert data["files"][0]["gate"] == "SCHEMA_ONLY"
    assert data["files"][0]["rows_examined"] == 1
    assert data["files"][0]["physical_vehicle_independence_verified"] is False
    assert data["files"][0]["soh_reference_target_verified"] is False
    assert source.read_bytes() == before


def test_bounded_prefix_does_not_claim_full_data_audit(tmp_path):
    source, output = tmp_path / "sample.csv", tmp_path / "summary.json"
    write_csv(source, rows=[ROW] * 3)
    result = run_audit(source, output, ("--max-rows", "2"))
    assert result.returncode == 0
    info = json.loads(output.read_text())["files"][0]
    assert info["rows_examined"] == 2
    assert info["prefix_only"] is True


def test_missing_required_columns_block_schema(tmp_path):
    source, output = tmp_path / "sample.csv", tmp_path / "summary.json"
    write_csv(source, columns=["terminaltime", "soc"], rows=[["2024-01-01", "40"]])
    assert run_audit(source, output).returncode == 0
    info = json.loads(output.read_text())["files"][0]
    assert info["gate"] == "SCHEMA_INCOMPLETE"
    assert "totalcurrent" in info["published_columns_missing"]


def test_invalid_numeric_values_are_counted_not_trusted(tmp_path):
    source, output = tmp_path / "sample.csv", tmp_path / "summary.json"
    bad = ROW.copy()
    bad[1] = "nan"
    bad[5] = "infinity"
    bad[2] = "-4"
    write_csv(source, rows=[bad])
    result = run_audit(source, output)
    assert result.returncode == 0, result.stderr
    info = json.loads(output.read_text())["files"][0]
    assert info["gate"] == "QUALITY_ISSUES"
    assert info["invalid_or_out_of_range_numeric_counts"]["soc"] == 1
    assert info["invalid_or_out_of_range_numeric_counts"]["totalvoltage"] == 1
    assert info["invalid_or_out_of_range_numeric_counts"]["speed"] == 1


def test_source_identity_and_filename_are_never_exposed(tmp_path):
    source, output = tmp_path / "VIN_SUPERSECRET_123.csv", tmp_path / "audit.json"
    write_csv(source, columns=[*HEADERS, "VIN"],
              rows=[[ *ROW, "SENSITIVE-VIN-ABCDE"]])
    result = run_audit(source, output)
    assert result.returncode == 0, result.stderr
    raw = output.read_text()
    assert "SENSITIVE-VIN-ABCDE" not in raw
    assert "VIN_SUPERSECRET_123" not in raw
    info = json.loads(raw)["files"][0]
    assert info["potential_identity_columns"] == ["vin"]
    assert info["distinct_nonempty_identity_values_in_sample"] == 1
    assert info["physical_vehicle_independence_verified"] is False


def test_duplicate_columns_rejected_without_report(tmp_path):
    source, output = tmp_path / "sample.csv", tmp_path / "summary.json"
    write_csv(source, columns=["SOC", "s_o_c"], rows=[["70", "71"]])
    result = run_audit(source, output)
    assert result.returncode == 1
    assert "duplicate canonical column" in result.stderr
    assert not output.exists()


def test_existing_output_refused_without_overwrite(tmp_path):
    source, output = tmp_path / "sample.csv", tmp_path / "summary.json"
    write_csv(source)
    output.write_text("KEEP")
    result = run_audit(source, output)
    assert result.returncode != 0
    assert output.read_text() == "KEEP"


def test_output_must_not_be_one_of_the_input_files(tmp_path):
    source = tmp_path / "sample.csv"
    write_csv(source)
    before = source.read_bytes()
    result = run_audit(source, source)
    assert result.returncode != 0
    assert source.read_bytes() == before


def test_missing_files_and_invalid_limits_do_not_create_report(tmp_path):
    output = tmp_path / "summary.json"
    result = run_audit(tmp_path / "absent.csv", output)
    assert result.returncode != 0 and not output.exists()
    source = tmp_path / "sample.csv"
    write_csv(source)
    result = run_audit(source, output, ("--max-rows", "0"))
    assert result.returncode != 0 and not output.exists()



def test_long_cell_voltage_field_is_audited_without_exporting_raw_data(tmp_path):
    source = tmp_path / "restricted_sample.csv"
    output = tmp_path / "summary.json"
    row = ROW.copy()
    row[11] = "3.650 " * 25000  # >128 KiB, deliberately synthetic
    write_csv(source, rows=[row])
    result = run_audit(source, output)
    assert result.returncode == 0, result.stderr
    report = json.loads(output.read_text())
    assert report["files"][0]["rows_examined"] == 1
    assert report["files"][0]["gate"] == "SCHEMA_ONLY"
    assert row[11][:200] not in output.read_text()


def test_blank_column_name_rejected(tmp_path):
    source, output = tmp_path / "sample.csv", tmp_path / "summary.json"
    write_csv(source, columns=["SOC", "  "], rows=[["70", "71"]])
    result = run_audit(source, output)
    assert result.returncode == 1
    assert "invalid empty canonical column name" in result.stderr
    assert not output.exists()
