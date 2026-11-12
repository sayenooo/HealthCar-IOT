"""Synthetic numeric table contract tests; no public TUM raw files committed."""
from pathlib import Path
import hashlib
import sys
from zipfile import ZipInfo, ZipFile, ZIP_DEFLATED

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from audit_bilfinger2025_defect import (
    choose_case, summarize_table, published_member_checksums, CASE_MARK,
)


class FakeArrowTable:
    def __init__(self, frame):
        self._frame = frame
        self.column_names = list(frame.columns)
        self.num_rows = len(frame)

    def to_pandas(self):
        return self._frame.copy()


def fake_frame():
    return pd.DataFrame({
        "U": [405.0, 420.0, 430.0],
        "I": [12.0, 10.0, 0.0],
        "SOC": [30.0, 55.0, 80.0],
        "time_s": [0.0, 10.0, 20.0],
        "Q": [0.0, 0.03, 0.06],
        "cell_voltage_1": [3.70, 3.71, np.nan],
        "cell_voltage_2": [3.72, 3.74, np.nan],
    })


def test_no_external_ev_acceptance_even_with_complete_synthetic_signals():
    result = summarize_table(FakeArrowTable(fake_frame()))
    assert result["rows"] == 3
    assert result["cell_voltage_columns"] == 2
    assert result["cell_voltage_rows_with_no_finite_values"] == 1
    assert result["cell_voltage_finite_values"] == 4
    assert result["cell_voltage_range_spread_v"]["n_rows"] == 2
    assert result["calendar_fault_onset_time_known"] is False
    assert result["standard_full_voltage_window_soh_validated"] is False
    assert result["prospective_battery_a_metrics_validated"] is False
    assert result["independent_physical_ev_overlap_excluded"] is False
    assert result["model_scored"] is False
    assert result["battery_g6_accepted"] is False


def test_schema_missing_measured_signals_rejected():
    df = fake_frame().drop(columns=["SOC"])
    with pytest.raises(ValueError, match="missing published pack measurement"):
        summarize_table(FakeArrowTable(df))


def test_schema_missing_cell_voltages_rejected():
    df = fake_frame().loc[:, ["U", "I", "SOC"]]
    with pytest.raises(ValueError, match="no cell-voltage"):
        summarize_table(FakeArrowTable(df))


def test_duplicate_column_labels_rejected():
    df = fake_frame()
    df.columns = list(df.columns[:-1]) + ["cell_voltage_1"]
    with pytest.raises(ValueError, match="duplicate Feather"):
        summarize_table(FakeArrowTable(df))


def test_unique_case_matching_not_other_ev_or_ambiguous():
    name = f"m1765567/data/VW/{CASE_MARK}.feather"
    one = ZipInfo(name)
    one.file_size = 1000
    another = ZipInfo("m1765567/data/VW/ordinary_ID3.feather")
    another.file_size = 1000
    assert choose_case([one, another]).filename == name
    with pytest.raises(ValueError, match="exactly one"):
        choose_case([another])
    with pytest.raises(ValueError, match="exactly one"):
        choose_case([one, one])


def test_case_size_guard():
    name = f"m1765567/data/VW/{CASE_MARK}.feather"
    entry = ZipInfo(name)
    entry.file_size = 50 * 1024 * 1024 + 1
    with pytest.raises(ValueError, match="bounded size"):
        choose_case([entry])



def write_checksum_fixture(tmp_path, corrupt=False):
    source = tmp_path / "published.zip"
    files = {
        f"data/VW/{CASE_MARK}.feather": b"synthetic-feather-payload",
    }
    files.update({f"data/font/font_{i}.bin": f"synthetic-{i}".encode()
                  for i in range(28)})
    sums = [(hashlib.sha512(data).hexdigest(), name)
            for name, data in files.items()]
    with ZipFile(source, "w", compression=ZIP_DEFLATED) as z:
        for name, contents in files.items():
            if corrupt and "cell_defect" in name:
                contents = b"synthetic-feather-corrupt"
            z.writestr("m1765567/" + name, contents)
        z.writestr("m1765567/checksums.sha512", "\n".join(
            f"{digest}  {name}" for digest, name in sums) + "\n")
    return source


def test_all_twenty_nine_inner_source_files_verified(tmp_path):
    path = write_checksum_fixture(tmp_path)
    with ZipFile(path) as z:
        result = published_member_checksums(z)
    assert result["publisher_member_sha512_verified"] == 29
    assert len(result["defective_id3_publisher_sha512"]) == 128


def test_corrupt_member_is_rejected_despite_valid_outer_zip(tmp_path):
    path = write_checksum_fixture(tmp_path, corrupt=True)
    with ZipFile(path) as z:
        with pytest.raises(ValueError, match="publisher SHA512 mismatch"):
            published_member_checksums(z)
