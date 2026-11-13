"""Synthetic source coverage checks. No actual sensor data or health labels."""
from pathlib import Path
import sys
from unittest.mock import patch

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from screen_tum2025_multi_ev_coverage import (
    CANDIDATES, CASE_MARK, SOC_EDGES, TEMP_EDGES_C, CURRENT_EDGES_A,
    candidate_coverage, first_per_fixed_block, screen_archive,
)


def vehicle(*, soc_vals=(15., 55.), temp=22.0, current=3.5,
            n_per_soc=40, clock_step=301.):
    soc = np.repeat(np.asarray(soc_vals), n_per_soc)
    n = len(soc)
    x = {
        "rows": n, "usable_rows": n, "temperature_probes": 19,
        "soc": soc, "temperature": np.full(n, temp, dtype=float),
        "current": np.full(n, current, dtype=float),
        "clock": np.arange(n, dtype=float)*clock_step,
        "valid": np.ones(n, dtype=bool),
        "temp_min": temp, "temp_max": temp,
        "source_sha256": "a" * 64,
    }
    return x


def test_exact_common_temperature_and_current_support_meets_fixed_bins():
    result = candidate_coverage(vehicle(), vehicle())
    assert result["status"] == "COVERAGE_CANDIDATE_ONLY"
    assert result["common_temperature_c"] == [22.0, 22.0]
    assert result["soc_temperature_cells_min30_each"] == 2
    assert result["soc_temperature_current_cells_min30_each"] == 2
    assert result["soc_temperature_cells_300s_min5_each"] == 2
    assert result["soc_temperature_current_cells_300s_min5_each"] == 2
    assert len(result["matched_soc_temperature_current_cells"]) == 2
    assert len(result["matched_soc_temperature_current_300s_cells"]) == 2
    assert result["matched_soc_temperature_current_cells"][0]["soc_band_pct"] == [10,20]
    assert result["matched_soc_temperature_current_cells"][0]["temperature_band_c"] == [22.0,22.5]
    assert result["matched_soc_temperature_current_cells"][0]["current_band_a"] == [0,5]
    assert result["matched_soc_temperature_current_cells"][0]["case_count"] == 40
    assert result["matched_soc_temperature_current_cells"][0]["candidate_count"] == 40


def test_nominal_healthy_status_is_never_assigned_by_coverage_screen():
    class NoRealArchive:
        pass

    def source_side_effect(_, stem):
        if stem == CASE_MARK:
            return vehicle()
        a = vehicle()
        a["source_sha256"] = "b" * 64
        return a

    with patch("screen_tum2025_multi_ev_coverage.published_member_checksums",
               return_value={"publisher_member_sha512_verified": 29}), \
         patch("screen_tum2025_multi_ev_coverage.load_available_signals",
               side_effect=source_side_effect):
        report = screen_archive(NoRealArchive())
    assert report["candidate_recordings_examined"] == 10
    assert len(report["candidates"]) == 10
    assert len(report["source_physical_groups"]) == 7
    assert report["healthy_negative_controls_verified"] is False
    assert report["independent_of_existing_healthcar_sources_verified"] is False
    assert report["model_scored"] is False
    assert report["battery_g6_accepted"] is False
    assert all(c["source_reference_role"].endswith("HEALTH STATUS UNVERIFIED")
               for c in report["candidates"])


def test_nonoverlapping_temperature_is_blocked():
    result = candidate_coverage(vehicle(temp=21.0), vehicle(temp=25.0))
    assert result["status"] == "NO_COMMON_TEMPERATURE_SUPPORT"
    assert result["common_temperature_c"] is None
    assert result["soc_temperature_cells_min30_each"] == 0
    assert result["soc_temperature_current_cells_min30_each"] == 0


def test_matching_temperature_but_different_soc_yields_no_coverage():
    result = candidate_coverage(
        vehicle(soc_vals=(15, 55)), vehicle(soc_vals=(25, 65)))
    assert result["status"] == "NO_SHARED_SOC_TEMPERATURE_CELLS"
    assert result["soc_temperature_cells_min30_each"] == 0


def test_equal_soc_temp_but_different_charge_current_is_not_matched():
    result = candidate_coverage(vehicle(current=3.5), vehicle(current=8.0))
    assert result["soc_temperature_cells_min30_each"] == 2
    assert result["soc_temperature_current_cells_min30_each"] == 0
    assert result["soc_temperature_current_cells_300s_min5_each"] == 0


def test_clock_dense_rows_never_misrepresented_as_separate_300s_blocks():
    base, dense = vehicle(clock_step=0.5), vehicle(clock_step=0.5)
    result = candidate_coverage(base, dense)
    assert result["soc_temperature_cells_min30_each"] == 2
    assert result["soc_temperature_cells_300s_min5_each"] == 0
    kept = first_per_fixed_block(base, base["valid"])
    assert int(kept.sum()) == 1


def test_unavailable_paper_file_kept_as_blocked_instead_of_dropped():
    class NoRealArchive:
        pass
    def source_side_effect(_, stem):
        if stem.startswith("Cupra"):
            raise ValueError("source array missing")
        return vehicle()

    with patch("screen_tum2025_multi_ev_coverage.published_member_checksums",
               return_value={"publisher_member_sha512_verified": 29}), \
         patch("screen_tum2025_multi_ev_coverage.load_available_signals",
               side_effect=source_side_effect):
        report = screen_archive(NoRealArchive())
    assert report["candidate_recordings_examined"] == 10
    assert sum(c["status"] == "SCHEMA_OR_SOURCE_BLOCKED"
               for c in report["candidates"]) == 5
    assert report["candidate_recording_pass_temperature_soc_current"] == 5
    assert report["battery_g6_accepted"] is False


def test_candidate_order_and_duplicate_ev_group_are_frozen():
    assert len(CANDIDATES) == 10
    assert len({x[0] for x in CANDIDATES}) == 10
    assert len({x[2] for x in CANDIDATES}) == 6
    assert all(x[2] == "ID3_FTM_one_EV" for x in CANDIDATES[:5])
    assert all(x[2] != "ID3_FTM_one_EV" for x in CANDIDATES[5:])
    assert SOC_EDGES == tuple(range(0, 101, 10))
    assert TEMP_EDGES_C[0] == -20 and TEMP_EDGES_C[-1] == 80
    assert CURRENT_EDGES_A == (0, 5, 10, 20)
