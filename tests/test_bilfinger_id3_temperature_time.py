"""Synthetic, source-like measured channels; no raw EV telemetry in Git CI."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compare_bilfinger_id3_temperature_time import (
    compare_temperature_sensitivity, source_measurements,
)


def sample_car(*, spread_mv=10., temp_c=22., length=160, clock_step=301.):
    soc = np.repeat([15., 35., 55., 75.], length // 4)
    n = len(soc)
    df = pd.DataFrame({
        "SOC": soc, "I": np.full(n, 3.5), "U": np.full(n, 401.),
        "time_s": np.arange(n) * clock_step,
    })
    for j in range(1, 109):
        df[f"cell_voltage_{j}"] = 3.70 if j < 108 else 3.70 + spread_mv / 1000.
    for j in range(20):
        df[f"pack_temp_{j}"] = temp_c
    return df


def test_matched_fixed_temperature_and_time_bins_are_descriptive_only():
    defect = sample_car(spread_mv=30.)
    reference = sample_car(spread_mv=10.)
    result = compare_temperature_sensitivity(defect, reference)
    assert result["joint_comparable_bins"] == 4
    assert result["time_thinned_comparable_bins"] == 4
    assert all(
        x["median_difference_fault_minus_comparison_mv"] == 20.
        for x in result["joint_soc_temperature_bins"] if x["comparable"]
    )
    assert all(
        x["median_difference_fault_minus_comparison_mv"] == 20.
        for x in result["time_thinned_soc_bins"] if x["comparable"]
    )
    assert result["model_scored"] is False
    assert result["battery_g6_accepted"] is False
    assert result["predeclared_after_prior_soc_result"] is True
    assert result["healthy_comparison_vehicle_adjudicated"] is False


def test_temperature_nonoverlap_returns_no_comparison_not_fake_adjustment():
    result = compare_temperature_sensitivity(
        sample_car(temp_c=17.), sample_car(temp_c=32.))
    assert result["joint_comparable_bins"] == 0
    assert all(row["median_difference_fault_minus_comparison_mv"] is None
               for row in result["joint_soc_temperature_bins"])
    assert result["battery_g6_accepted"] is False


def test_dense_clock_does_not_pretend_rows_are_independent_time_blocks():
    result = compare_temperature_sensitivity(
        sample_car(clock_step=0.5), sample_car(clock_step=0.5))
    assert result["time_blocks_retained"] == {
        "paper_fault_case": 1, "comparison_recording": 1
    }
    assert result["time_thinned_comparable_bins"] == 0
    assert all(not row["comparable"] for row in result["time_thinned_soc_bins"])


def test_temperature_source_schema_must_match():
    fault = sample_car()
    comparison = sample_car().drop(columns=["pack_temp_19"])
    with pytest.raises(ValueError, match="temperature sensor positions mismatch"):
        compare_temperature_sensitivity(fault, comparison)
    with pytest.raises(ValueError, match="no declared pack_temp_N"):
        source_measurements(fault.filter(regex=r"^(SOC|I|U|time_s|cell_voltage_)"))


def test_invalid_temperature_rows_counted_not_imputed():
    fault = sample_car()
    fault.loc[0, "pack_temp_0"] = np.nan
    result = compare_temperature_sensitivity(fault, sample_car())
    assert result["profiles"]["paper_fault_case"]["temperature_discarded_rows"] == 1
    assert result["profiles"]["paper_fault_case"]["temperature_complete_rows"] == 159


def test_clock_reversal_blocks_inference_instead_of_reordering_rows():
    fault = sample_car()
    fault.loc[3, "time_s"] = -2.
    with pytest.raises(ValueError, match="clock is not nondecreasing"):
        compare_temperature_sensitivity(fault, sample_car())


def test_required_clock_rejected():
    frame = sample_car().drop(columns=["time_s"])
    with pytest.raises(ValueError, match="time_s"):
        source_measurements(frame)


def test_no_matching_row_quality_is_a_blocker():
    broken = sample_car()
    broken.loc[:, "pack_temp_0"] = np.nan
    with pytest.raises(ValueError, match="no source rows with complete"):
        compare_temperature_sensitivity(broken, sample_car())
