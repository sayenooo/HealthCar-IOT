"""Synthetic-only strict temperature-support QA; no raw published vehicle traces."""
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from compare_bilfinger_id3_narrow_temperature import (
    compare_narrow_support, TEMP_HALF_DEGREES_C,
)


def specimen(*, temp=23.2, spread_mv=10., n=160, dt=301., soc_values=(15, 35, 55, 75)):
    soc = np.repeat(soc_values, n // len(soc_values)).astype(float)
    frame = pd.DataFrame({
        "SOC": soc,
        "I": np.full(len(soc), 3.5),
        "U": np.full(len(soc), 400.0),
        "time_s": np.arange(len(soc)) * dt,
    })
    for i in range(1, 109):
        frame[f"cell_voltage_{i}"] = 3.7 + (spread_mv / 1000 if i == 108 else 0)
    for i in range(19):
        frame[f"pack_temp_{i}"] = temp
    return frame


def comparable(rows):
    return [r for r in rows if r["comparable"]]


def test_0_5c_common_support_matched_rows_not_new_ev_validation():
    result = compare_narrow_support(
        specimen(spread_mv=30.), specimen(spread_mv=10.))
    assert result["status"] == "EXPLORATORY_NARROW_TEMPERATURE_COMPARISON_ONLY"
    assert result["empirical_common_temperature_support_c"] == [23.2, 23.2]
    assert result["total_predeclared_cells"] == 200
    assert result["raw_comparable_cells"] == 4
    assert result["thinned_comparable_cells"] == 4
    assert all(x["fault_minus_comparison_median_spread_mv"] == 20
               for x in comparable(result["all_fixed_soc_temperature_cells"]))
    assert all(x["fault_minus_comparison_median_spread_mv"] == 20
               for x in comparable(result["all_fixed_soc_temperature_thinned_cells"]))
    assert result["model_scored"] is False
    assert result["battery_g6_accepted"] is False
    assert result["fault_onset_independently_dated"] is False
    assert result["healthy_vehicle_adjudicated"] is False


def test_nonoverlapping_empirical_temperatures_return_only_nulls():
    result = compare_narrow_support(
        specimen(temp=22.8), specimen(temp=23.7))
    assert result["status"] == "NO_COMMON_TEMPERATURE_SUPPORT"
    assert result["empirical_common_temperature_support_c"] is None
    assert result["raw_comparable_cells"] == 0
    assert result["thinned_comparable_cells"] == 0
    assert all(not x["comparable"] and
               x["fault_minus_comparison_median_spread_mv"] is None
               for x in result["all_fixed_soc_temperature_cells"])


def test_broad_half_degree_bin_excludes_rows_outside_exact_support():
    faulty = specimen(temp=23.2)
    ref = specimen(temp=23.2)
    # Fault has a colder half in each SoC band (still same 23.0-23.5 fixed bin),
    # which is outside the reference's *exact* observed 23.2 C support.
    for start in (0, 40, 80, 120):
        faulty.loc[start:start + 24, "pack_temp_0":"pack_temp_18"] = 23.0
    result = compare_narrow_support(faulty, ref)
    assert result["empirical_common_temperature_support_c"] == [23.2, 23.2]
    assert result["raw_comparable_cells"] == 0  # only 15 rows per fault SoC bin
    assert result["profiles"]["paper_fault_case"]["exact_common_support_rows"] == 60
    assert result["status"] == "NOT_COMPARABLE_UNDER_NARROW_TEMPERATURE"


def test_source_soc_nonoverlap_does_not_automatically_match_same_temperature():
    result = compare_narrow_support(
        specimen(soc_values=(15, 35, 55, 75)),
        specimen(soc_values=(25, 45, 65, 85)),
    )
    assert result["status"] == "NOT_COMPARABLE_UNDER_NARROW_TEMPERATURE"
    assert result["raw_comparable_cells"] == 0


def test_five_minute_thinning_not_independent_vehicle_samples():
    result = compare_narrow_support(
        specimen(dt=0.5), specimen(dt=0.5)
    )
    assert result["raw_comparable_cells"] == 4
    assert result["thinned_comparable_cells"] == 0
    assert result["profiles"]["paper_fault_case"]["five_minute_blocks_with_eligible_rows"] == 1
    assert result["independent_ev_fault_prediction_validated"] is False


def test_negative_contrast_retained_in_full_predeclared_grid():
    result = compare_narrow_support(
        specimen(spread_mv=4), specimen(spread_mv=10))
    assert result["raw_comparable_cells"] == 4
    assert all(x["fault_minus_comparison_median_spread_mv"] == -6
               for x in comparable(result["all_fixed_soc_temperature_cells"]))


def test_sensor_mismatch_and_clock_reversal_fail_closed():
    faulty, reference = specimen(), specimen()
    with pytest.raises(ValueError, match="pack-temperature positions"):
        compare_narrow_support(faulty, reference.drop(columns=["pack_temp_18"]))
    faulty.loc[5, "time_s"] = -2.0
    with pytest.raises(ValueError, match="clock is not nondecreasing"):
        compare_narrow_support(faulty, reference)


def test_incomplete_and_nonfinite_temperature_rows_excluded():
    faulty = specimen()
    faulty.loc[0, "pack_temp_0"] = np.nan
    result = compare_narrow_support(faulty, specimen())
    assert result["profiles"]["paper_fault_case"]["valid_measured_rows"] == 159
    assert result["battery_g6_accepted"] is False


def test_no_posthoc_temperature_edges():
    assert TEMP_HALF_DEGREES_C[0] == 20
    assert TEMP_HALF_DEGREES_C[-1] == 30
    assert len(TEMP_HALF_DEGREES_C) == 21
