"""Synthetic Xie-like metadata fixtures. No third-party telemetry or model outcomes."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from audit_xie_swap_pack import audit_entries, DATA_PREFIX, LABEL_SUFFIX


def tabular(columns, rows):
    s = io.StringIO()
    writer = csv.writer(s)
    writer.writerow(columns)
    writer.writerows(rows)
    return s.getvalue().encode('utf-8')


def raw_pack(records=None):
    cols = ["dateTime", "totalCurrent"] + [f"batCoreVoltage{i}" for i in range(1, 17)]
    if records is None:
        records = [[1728000000000, 5] + [3500]*16,
                   [1728000030000, 0] + [0]+[3510]*15]
    return tabular(cols, records)


def pilot_entries():
    return [
        (DATA_PREFIX+"pack_a.csv", raw_pack()),
        (DATA_PREFIX+"pack_b.csv", raw_pack()),
        (LABEL_SUFFIX, tabular(["filename", "device_label"],
                              [["pack_a.csv", 5], ["pack_b.csv", 1], ["pack_b.csv", 3]])),
    ]


def test_aggregate_pilot_audit_is_always_research_only():
    result = audit_entries(pilot_entries(), archive_sha256="abc", checksum_verified=True)
    assert result["pilot_csv_devices"] == 2
    assert result["label_table_rows"] == 3
    assert result["normal_only_devices"] == 1
    assert result["devices_with_non_normal_code"] == 1
    assert result["multiple_fault_class_devices"] == 1
    assert result["devices_per_code"] == {"1": 1, "3": 1, "5": 1}
    assert result["status"] == "PILOT_METADATA_QC"
    assert result["independent_passenger_ev_test"] is False
    assert result["independent_fault_outcomes_validated"] is False
    assert result["real_fleet_fault_prevalence_estimated"] is False
    assert result["battery_g6_acceptance_changed"] is False
    assert result["raw_quality_counters"]["zero_cell_voltage"] == 2
    raw = json.dumps(result)
    assert "pack_a" not in raw and "pack_b" not in raw
    assert "1728000000000" not in raw


def test_detect_broken_pairing_without_inventing_vehicle_identity():
    entries = pilot_entries()
    entries.pop(1)
    result = audit_entries(entries)
    assert result["status"] == "INCOMPLETE_SOURCE_PAIRING"
    assert result["labeled_devices_without_csv"] == 1


@pytest.mark.parametrize("mutation", [
    lambda rows: rows[:-1],
    lambda rows: rows[1:],
])
def test_missing_required_payload_is_rejected(mutation):
    with pytest.raises(ValueError, match="missing"):
        audit_entries(mutation(pilot_entries()))


def test_duplicate_csv_rejected():
    records = pilot_entries()
    records.insert(0, records[0])
    with pytest.raises(ValueError, match="duplicate pilot device"):
        audit_entries(records)


def test_incompatible_label_codes_rejected():
    records = pilot_entries()
    records[-1] = (LABEL_SUFFIX, tabular(["filename","device_label"],
              [["pack_a.csv", 5],["pack_b.csv", 5],["pack_b.csv", 1]]))
    with pytest.raises(ValueError, match="normal and non-normal"):
        audit_entries(records)


def test_invalid_timestamp_is_counted_not_silently_interpreted():
    records = pilot_entries()
    row = ["not a timestamp", 5] + [3500]*16
    records[0] = (DATA_PREFIX+"pack_a.csv", raw_pack([row]))
    result = audit_entries(records)
    assert result["raw_quality_counters"]["bad_timestamp"] == 1
    assert result["independent_passenger_ev_test"] is False


def test_reject_unknown_csv_header():
    records = pilot_entries()
    records[0] = (DATA_PREFIX+"pack_a.csv", tabular(["not_date", "voltage"], [[1,2]]))
    with pytest.raises(ValueError, match="dateTime"):
        audit_entries(records)


def test_source_identifiers_are_not_returned_even_for_multiple_labels():
    records = pilot_entries()
    records[0] = (DATA_PREFIX+"PRIVATE_PACK_IDENTIFIER_1.csv", records[0][1])
    records[-1] = (LABEL_SUFFIX, tabular(["filename", "device_label"],
                              [["PRIVATE_PACK_IDENTIFIER_1.csv", 5],
                               ["pack_b.csv", 1],
                               ["pack_b.csv", 3]]))
    report = audit_entries(records)
    encoded = json.dumps(report)
    assert "PRIVATE_PACK_IDENTIFIER_1" not in encoded


def test_checksum_and_unsafe_input_rejected_by_cli(tmp_path):
    script = ROOT / "scripts" / "audit_xie_swap_pack.py"
    archive = tmp_path / "source.rar"
    archive.write_bytes(b"not a real original archive")
    out = tmp_path.parent / ("nonexistent_output_xie_qa.json")
    if out.exists():
        out.unlink()
    proc = subprocess.run([sys.executable, str(script), "--archive", str(archive),
                           "--output", str(out)], capture_output=True, text=True)
    assert proc.returncode == 1
    assert "MD5" in proc.stderr
    assert not out.exists()
