"""Fail-closed verification of recomputed Charging risk against immutable reference.

A checksum-pinned original saved JSONL is NEVER overwritten. New model outputs
must match every structural and non-probability field exactly; the only allowed
numeric roundoff is <=1e-12 absolute in estimate and fault_probability.

This tolerance is for independent recomputation verification only; it does not
replace exact original package SHA-256 binding or the G6 runtime byte comparison.
"""
from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path

PROBABILITY_FIELDS = frozenset({"estimate", "fault_probability"})
ABS_TOLERANCE = 1e-12
EXPECTED_RELATIVE = "results/session_risk/healthcar_session_risk_results.jsonl"


def sha256_file(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError("missing or unsafe original Charging reference")
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def verify_issued_event(frozen, recomputed, *, line_number, tolerance=ABS_TOLERANCE):
    """Compare one independent prediction, accepting only floating roundoff."""
    if not isinstance(frozen, dict) or not isinstance(recomputed, dict):
        raise ValueError("Charging reference event is not a JSON object")
    if frozen.keys() != recomputed.keys():
        raise ValueError(f"Charging reference field set changed at row {line_number}")
    largest_delta = 0.0
    roundoff = False
    for field, expected in frozen.items():
        observed = recomputed[field]
        if field in PROBABILITY_FIELDS:
            if (type(expected) not in (int, float) or
                    type(observed) not in (int, float) or
                    not math.isfinite(expected) or not math.isfinite(observed) or
                    not 0 <= expected <= 1 or not 0 <= observed <= 1):
                raise ValueError(f"Invalid Charging probability at row {line_number}: {field}")
            delta = abs(float(expected) - float(observed))
            if delta > tolerance:
                raise ValueError(f"Charging numeric prediction drift above strict tolerance at row {line_number}: {field}")
            if delta != 0:
                roundoff = True
            largest_delta = max(largest_delta, delta)
        elif type(expected) is not type(observed) or expected != observed:
            raise ValueError(f"Charging nonnumeric/reference identity changed at row {line_number}: {field}")
    return roundoff, largest_delta


def verify_recomputation(reference_path, runtime_sources_path, events, *,
                         expected_rows, tolerance=ABS_TOLERANCE):
    """Read exactly one original row per regenerated event; never mutate reference."""
    reference_path = Path(reference_path)
    runtime_sources_path = Path(runtime_sources_path)
    if reference_path.is_symlink() or runtime_sources_path.is_symlink():
        raise ValueError("unsafe reference or manifest path")
    expected_digest = json.loads(
        runtime_sources_path.read_text(encoding="utf-8")
    )["files_sha256"][EXPECTED_RELATIVE]
    if not isinstance(expected_digest, str) or len(expected_digest) != 64:
        raise ValueError("invalid frozen Charging digest")
    if sha256_file(reference_path) != expected_digest:
        raise ValueError("Charging frozen reference SHA mismatch BEFORE recomputation")
    if type(expected_rows) is not int or expected_rows < 1:
        raise ValueError("invalid independent test row count")
    if not 0 <= tolerance <= ABS_TOLERANCE:
        raise ValueError("cannot relax frozen numeric precision limit")
    records = modified_rows = notifications = 0
    max_delta = 0.0
    with reference_path.open("r", encoding="utf-8", newline="") as source:
        for records, event in enumerate(events, 1):
            if records > expected_rows:
                raise ValueError("Recomputed Charging events exceed expected count")
            original_line = source.readline()
            if not original_line:
                raise ValueError("Recomputed Charging events exceed pinned reference")
            try:
                original = json.loads(original_line)
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise ValueError(f"Unreadable original Charging row {records}") from exc
            had_roundoff, delta = verify_issued_event(
                original, event, line_number=records, tolerance=tolerance
            )
            modified_rows += had_roundoff
            max_delta = max(max_delta, delta)
            notifications += bool(event["notification"])
        if source.readline():
            raise ValueError("Unconsumed pinned Charging events")
    if records != expected_rows:
        raise ValueError("Recomputed Charging event count differs from independent test")
    if sha256_file(reference_path) != expected_digest:
        raise ValueError("Charging frozen reference SHA mismatch AFTER recomputation")
    return {
        "reference_sha256": expected_digest,
        "reference_untouched": True,
        "reference_rows": records,
        "strict_nonprobability_fields": True,
        "recomputed_roundoff_rows": modified_rows,
        "numeric_abs_tolerance": tolerance,
        "max_numeric_abs_difference": max_delta,
        "notifications": notifications,
        "scope": "original_source_bound_independent_recomputation_not_EV_fault_validation",
    }
