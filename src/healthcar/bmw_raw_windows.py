"""Audit submitted BMW 10-second means against pinned primary 0.1-second CSV.

This verifies source lineage for the *historical BMW trip only*. It cannot
authenticate an arbitrary new vehicle, invent an actual VIN or prove faults.
No model is deserialized and no file is written.
"""
from io import BytesIO
import hashlib
import math
from pathlib import Path
import zipfile

import numpy as np
import pandas as pd

RAW_COLUMNS = {
    "Time [s]": "source_time_s",
    "Velocity [km/h]": "speed_kmh",
    "Battery Voltage [V]": "voltage_v",
    "Battery Current [A]": "current_a",
    "Battery Temperature [°C]": "battery_temp_c",
    "SoC [%]": "soc_pct",
    "Longitudinal Acceleration [m/s^2]": "accel_mps2",
    "Ambient Temperature [°C]": "ambient_temp_c",
}
SIGNAL_FIELDS = (
    "current_a", "soc_pct", "battery_temp_c", "ambient_temp_c",
    "speed_kmh", "accel_mps2", "voltage_v",
)
MAX_RAW_SOURCE_BYTES = 32 * 1024 * 1024
COMPARISON_ABS_TOL = 1e-9
COMPARISON_REL_TOL = 1e-12


class RawWindowError(ValueError):
    """The submitted windows do not match a pinned BMW raw source."""


def require(condition, detail):
    if not condition:
        raise RawWindowError(detail)


def git_blob_sha1(data):
    return hashlib.sha1(
        b"blob " + str(len(data)).encode("ascii") + b"\x00" + data
    ).hexdigest()


def hash_file(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def audit_raw_csv_bytes(source_bytes, *, trip, expected_git_blob_sha,
                        expected_source_rows, requested_rows):
    """Reconstruct only complete 100-sample source windows; compare every field.

    Uses the original research source semantics exactly: latin1, semicolon CSV,
    0.1-second sample grid starting at zero, +1e-6 tolerance before floor bin,
    unweighted arithmetic group means and complete bins only.
    """
    require(isinstance(source_bytes, bytes) and
            0 < len(source_bytes) <= MAX_RAW_SOURCE_BYTES,
            "missing/oversized original BMW source CSV")
    require(git_blob_sha1(source_bytes) == expected_git_blob_sha,
            "raw BMW Git blob SHA mismatch")
    try:
        original = pd.read_csv(BytesIO(source_bytes), sep=";", encoding="latin1")
        require(len(original) == expected_source_rows and
                set(RAW_COLUMNS).issubset(original.columns),
                "original BMW raw row count/columns differ")
        numeric = (original[list(RAW_COLUMNS)]
                   .rename(columns=RAW_COLUMNS)
                   .apply(pd.to_numeric, errors="raise"))
        assert_numeric = numeric.to_numpy(dtype=float)
        require(np.isfinite(assert_numeric).all(),
                "original BMW raw signals contain nonfinite samples")
        t = numeric["source_time_s"].to_numpy(dtype=float)
        require(len(t) > 0 and t[0] == 0 and
                len(t) == len(np.unique(t)) and
                np.allclose(np.diff(t), 0.1, rtol=0, atol=1e-6),
                "original BMW raw time grid is not the accepted 0.1s recording")
        binned = numeric.assign(
            bin=np.floor((numeric["source_time_s"] + 1e-6) / 10).astype(int)
        )
        groups = binned.groupby("bin", sort=True)
        counts = groups.size()
        means = groups[list(SIGNAL_FIELDS)].mean()
        complete = means.loc[counts[counts == 100].index]
    except (ValueError, TypeError, OverflowError, KeyError) as exc:
        if isinstance(exc, RawWindowError):
            raise
        raise RawWindowError("cannot reconstruct original raw BMW source windows") from exc

    requested = list(requested_rows)
    require(len(requested) > 0, "empty submitted window sequence")
    previous_end = 0.0
    for index, row in enumerate(requested, 1):
        require(isinstance(row, dict) and
                row.get("trip_id") == trip and
                isinstance(row.get("window_end_s"), (float, int)),
                "submitted source/window contract invalid: row " + str(index))
        end = row["window_end_s"]
        require(math.isfinite(end) and end > previous_end and end >= 10 and
                math.isclose(end / 10, round(end / 10), abs_tol=1e-9, rel_tol=0),
                "submitted raw-backed source windows are unsorted, duplicate or off-grid")
        previous_end = end
        bin_id = int(round(end / 10)) - 1
        require(bin_id in complete.index,
                "submitted window has no complete 100-sample raw source bin")
        original_values = complete.loc[bin_id]
        for field in SIGNAL_FIELDS:
            value = row.get(field)
            require(isinstance(value, (float, int)) and
                    math.isfinite(value) and
                    math.isclose(
                        value, float(original_values[field]),
                        rel_tol=COMPARISON_REL_TOL,
                        abs_tol=COMPARISON_ABS_TOL,
                    ),
                    "submitted raw-backed source value differs: " + field)
    return {
        "input_means_raw_sample_provenance_verified": True,
        "verified_raw_trip": trip,
        "verified_original_git_blob_sha": expected_git_blob_sha,
        "verified_original_raw_sample_rows": len(numeric),
        "verified_original_complete_10s_windows": len(complete),
        "matched_submitted_windows": len(requested),
        "comparison_absolute_tolerance": COMPARISON_ABS_TOL,
        "comparison_relative_tolerance": COMPARISON_REL_TOL,
        "input_physical_ev_identity_independently_verified": False,
        "independent_ev_validation": False,
    }


def audit_original_bmw_zip(archive, trip, requested_rows,
                           original_zip_sha256, expected_git_blob_sha,
                           expected_source_rows):
    """Only read the exact member from the verified immutable original ZIP."""
    archive = Path(archive)
    require(archive.is_file() and not archive.is_symlink(),
            "original BMW model/source ZIP unavailable")
    require(hash_file(archive) == original_zip_sha256,
            "original BMW source package SHA-256 differs")
    member = "HealthCar_Battery/data/raw/" + trip + ".csv"
    try:
        with zipfile.ZipFile(archive) as z:
            require(z.namelist().count(member) == 1,
                    "missing or ambiguous original raw BMW CSV")
            info = z.getinfo(member)
            require(0 < info.file_size <= MAX_RAW_SOURCE_BYTES,
                    "original BMW raw CSV is oversized")
            raw = z.read(member)
    except (OSError, KeyError, zipfile.BadZipFile) as exc:
        raise RawWindowError("original BMW raw archive cannot be read") from exc
    return audit_raw_csv_bytes(
        raw, trip=trip, requested_rows=requested_rows,
        expected_git_blob_sha=expected_git_blob_sha,
        expected_source_rows=expected_source_rows,
    )
