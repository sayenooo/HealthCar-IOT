"""Pure synthetic data tests; zero source EV telemetry or invented model outcomes."""
from pathlib import Path
import sys
from zipfile import ZipInfo

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compare_bilfinger_id3_pair import (
    CASE_MARK, REFERENCE_MARK, choose_exact_member, float_columns, compare_tables,
)


def mock_id3(*, add_spread_mv=0.0, current=3.5, n=160):
    soc = np.repeat([25., 45., 65., 85.], n // 4)
    count = len(soc)
    columns = {
        "SOC": soc, "U": np.full(count, 405.),
        "I": np.full(count, current),
    }
    for cell in range(1, 109):
        # A designated high series position yields a known max-min spread.
        columns[f"cell_voltage_{cell}"] = np.full(
            count, 3.70 + ((10. + add_spread_mv) / 1000. if cell == 108 else 0)
        )
    return pd.DataFrame(columns)


def test_predeclared_soc_and_current_bins_compute_measured_spread_only():
    defect = mock_id3(add_spread_mv=20.0)
    ref = mock_id3()
    result = compare_tables(defect, ref)
    assert result["status"] == "TWO_ID3_DESCRIPTIVE_MEASUREMENT_COMPARISON_ONLY"
    assert result["profiles"]["paper_fault_case"]["global_spread"]["median_mv"] == 30.0
    assert result["profiles"]["comparison_recording"]["global_spread"]["median_mv"] == 10.0
    assert result["soc_only_comparable_bins"] == 4
    assert result["soc_and_current_comparable_bins"] == 4
    comparable = [r for r in result["soc_and_current_bins"] if r["comparable"]]
    assert all(r["median_difference_fault_minus_comparison_mv"] == 20.0 for r in comparable)
    assert result["prospective_predictive_warning_validated"] is False
    assert result["independent_vehicle_cohort_scored"] is False
    assert result["model_scored"] is False
    assert result["battery_g6_accepted"] is False


def test_current_nonoverlap_marks_conditioned_comparison_unavailable():
    fault = mock_id3(current=3.5)
    ref = mock_id3(current=9.5)
    report = compare_tables(fault, ref)
    assert report["soc_only_comparable_bins"] == 4
    assert report["soc_and_current_comparable_bins"] == 0
    assert not any(row["comparable"] for row in report["soc_and_current_bins"])
    assert all(row["median_difference_fault_minus_comparison_mv"] is None
               for row in report["soc_and_current_bins"])


def test_exact_108_position_schema_is_required():
    broken = mock_id3().drop(columns=["cell_voltage_108"])
    with pytest.raises(ValueError, match="exactly 108"):
        float_columns(broken)


def test_missing_or_invalid_measurements_are_discarded_and_counted():
    fault = mock_id3()
    fault.loc[fault.index[0], "SOC"] = 200.
    fault.loc[fault.index[1], "cell_voltage_108"] = np.nan
    fault.loc[fault.index[2], "I"] = np.inf
    ref = mock_id3()
    result = compare_tables(fault, ref)
    assert result["profiles"]["paper_fault_case"]["discarded_rows"] == 3
    assert result["profiles"]["paper_fault_case"]["usable_rows"] == 157
    assert result["battery_g6_accepted"] is False


def test_small_soc_bin_is_not_described_as_comparable():
    fault = mock_id3(n=80)
    ref = mock_id3(n=80)
    defect = fault.loc[fault["SOC"] != 25.].copy()
    result = compare_tables(defect, ref)
    bins = [row for row in result["soc_only_bins"] if row["soc_low_pct"] == 20]
    assert len(bins) == 1 and bins[0]["comparable"] is False
    assert bins[0]["median_difference_fault_minus_comparison_mv"] is None


def test_fixed_reference_name_no_cherry_picking():
    defect = ZipInfo("m1765567/data/VW/" + CASE_MARK + ".feather")
    defect.file_size = 2000
    reference = ZipInfo("m1765567/data/VW/" + REFERENCE_MARK + ".feather")
    reference.file_size = 3000
    another = ZipInfo("m1765567/data/VW/another_ID3_run.feather")
    another.file_size = 3000
    class FakeZip:
        def __init__(self, files):
            self._files = files

        def infolist(self):
            return self._files

    assert choose_exact_member(FakeZip([defect, reference, another]), REFERENCE_MARK).filename == reference.filename
    with pytest.raises(ValueError, match="expected exactly one"):
        choose_exact_member(FakeZip([defect, another]), REFERENCE_MARK)
    with pytest.raises(ValueError, match="expected exactly one"):
        choose_exact_member(FakeZip([reference, reference]), REFERENCE_MARK)


def test_non_numeric_measured_channel_rejected():
    frame = mock_id3()
    frame.loc[0, "cell_voltage_1"] = "unknown"
    with pytest.raises(ValueError, match="non-numeric"):
        compare_tables(frame, mock_id3())


def test_unmeasured_reference_cannot_be_interpreted_as_soh():
    report = compare_tables(mock_id3(), mock_id3())
    assert "reference charging record" in report["protocol"]["comparison_role"]
    assert report["fault_onset_time_known"] is False
    assert "No inferential p-value" in report["interpretation"]
