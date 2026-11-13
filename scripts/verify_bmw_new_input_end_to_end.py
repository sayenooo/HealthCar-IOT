"""Offline all-eight BMW input->model acceptance using exact new G5 CLIs.

Requires the single pinned original Battery package. No model fitting,
Internet access, new EV identity, lab SOH or adjudicated fault claims.
All raw/individual results remain inside a fresh private output directory.
"""
import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import subprocess
import sys
from zipfile import ZipFile

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "components/battery/scripts"))
from fetch_sources import BMW

EXPECTED_ZIP_SHA = "e585f9e9d31e4a35cb74b8d8c8ffb2b6e45f7e5d51641a552067d39b5743c3a6"
REFERENCE_CSV = "HealthCar_Battery/results/battery_monitoring_replay.csv"
PREDICTION_TOL = 1e-9


class EndToEndError(ValueError):
    """An original-source Battery new-input verification step failed."""


def require(condition, message):
    if not condition:
        raise EndToEndError(message)


def digest(path):
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def load_reference(archive):
    with ZipFile(archive) as original:
        require(original.namelist().count(REFERENCE_CSV) == 1,
                "missing/ambiguous original Battery replay reference")
        info = original.getinfo(REFERENCE_CSV)
        require(0 < info.file_size <= 2 * 1024 * 1024,
                "reference CSV too large or missing")
        reference = pd.read_csv(io.BytesIO(original.read(REFERENCE_CSV)))
    require(set(("trip_id", "status", "review", "notification",
                 "expected_voltage_v", "voltage_v")).issubset(reference.columns),
            "original replay reference schema changed")
    require(set(reference.trip_id.unique()) == set(BMW),
            "original replay reference does not include all eight trips")
    return reference


def compare_new_results(reference, trip, new_results):
    expected = reference[reference.trip_id == trip].reset_index(drop=True)
    require(len(expected) == len(new_results) and len(expected) > 0,
            trip + ": reference/result length mismatch")
    mismatch = 0
    scored = 0
    notifications = 0
    max_delta = 0.
    for i, (saved, result) in enumerate(zip(expected.to_dict("records"), new_results)):
        require(result["identity"]["component"] == "battery" and
                result["task"] == "voltage_monitoring" and
                result["identity"]["source_id"] == "BMW_PRIMARY_" + trip and
                result["physical_failure_probability"] is None and
                result["scope"]["fully_integrated"] is False,
                trip + ": source-scoped API contract failed")
        actual_status = result["status"]
        expected_status = "available" if saved["status"] == "scored" else "unavailable"
        require(actual_status == expected_status,
                trip + ": status mismatch at window " + str(i + 1))
        require(bool(result["decision"]["review"]) == bool(saved["review"]) and
                bool(result["decision"]["notification"]) == bool(saved["notification"]),
                trip + ": review/notification mismatch at window " + str(i + 1))
        require(np.isclose(
                    result["observation"]["value"], saved["voltage_v"],
                    rtol=0, atol=PREDICTION_TOL),
                trip + ": observed voltage changed at window " + str(i + 1))
        if actual_status == "available":
            scored += 1
            estimate = result["prediction"]["value"]
            target = saved["expected_voltage_v"]
            require(isinstance(estimate, (int, float)) and
                    np.isfinite(estimate) and
                    np.isclose(estimate, target, rtol=0, atol=PREDICTION_TOL),
                    trip + ": frozen prediction mismatch at window " + str(i + 1))
            max_delta = max(max_delta, abs(estimate - target))
        else:
            require(result["prediction"]["value"] is None,
                    trip + ": unavailable result must not predict")
        notifications += int(result["decision"]["notification"])
    return {
        "trip": trip, "windows": len(new_results), "scored": scored,
        "notifications": notifications,
        "max_absolute_reference_prediction_difference_v": max_delta,
        "all_reference_statuses_and_notifications_match": True,
        "all_scored_predictions_match_atol_1e_9_v": True,
    }


def run_step(command, log):
    with log.open("x", encoding="utf-8") as handle:
        finished = subprocess.run(
            command, cwd=ROOT, stdout=handle, stderr=subprocess.STDOUT,
            timeout=900, check=False,
        )
    require(finished.returncode == 0,
            "Battery source preparation/inference subprocess failed; inspect private log")
    

def run_bmw_acceptance(archive_path, output_dir):
    archive = Path(archive_path).resolve()
    output = Path(output_dir).resolve()
    require(archive.is_file() and not archive.is_symlink() and
            digest(archive) == EXPECTED_ZIP_SHA,
            "original Battery ZIP missing or fails frozen complete-archive SHA-256")
    require(not output.exists() and output.parent.is_dir() and
            not output.is_relative_to(archive.parent) and
            not archive.is_relative_to(output),
            "use an empty, separate output directory with existing parent")
    reference = load_reference(archive)
    output.mkdir(parents=False, exist_ok=False)
    (output / "private_logs").mkdir()
    summary = {
        "schema_version": "healthcar.g5_bmw_eight_trip_source_verified_acceptance.v1",
        "status": "failed", "do_not_consume": True,
        "original_source_package_sha256_verified": EXPECTED_ZIP_SHA,
        "python": platform.python_version(),
        "research_only": True,
        "new_physical_vehicle_validated": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
    }
    try:
        results = []
        for trip in sorted(BMW):
            prefix = output / trip
            first = [
                sys.executable, str(ROOT / "scripts/prepare_bmw_verified_input.py"),
                "--original-battery-zip", str(archive), "--trip", trip,
                "--output-dir", str(prefix) + "_source",
            ]
            second = [
                sys.executable, str(ROOT / "scripts/run_bmw_new_input.py"),
                "--manifest", str(prefix) + "_source/manifest.json",
                "--input", str(prefix) + "_source/completed_windows.csv",
                "--original-battery-zip", str(archive),
                "--verify-original-raw-windows",
                "--output-dir", str(prefix) + "_scored",
            ]
            run_step(first, output / "private_logs" / (trip + "_prepare.log"))
            run_step(second, output / "private_logs" / (trip + "_score.log"))
            scored_dir = output / (trip + "_scored")
            run_summary = json.loads((scored_dir / "summary.json").read_text())
            require(run_summary["status"] == "passed" and
                    run_summary["input_means_raw_sample_provenance_verified"] is True and
                    run_summary["raw_source_window_audit"]["matched_submitted_windows"] ==
                        run_summary["records"] and
                    run_summary["g5_full_acceptance"] is False,
                    trip + ": original-source attestation incomplete")
            path = scored_dir / "battery_new_input_results.jsonl"
            require(digest(path) == run_summary["runtime_results_sha256"],
                    trip + ": scored stream has changed since source report")
            new_results = [json.loads(line) for line in path.read_text().splitlines()]
            row = compare_new_results(reference, trip, new_results)
            require(row["windows"] == run_summary["records"],
                    trip + ": accepted result count mismatch")
            results.append(row)
        require(sum(x["windows"] for x in results) ==
                sum(len(reference[reference.trip_id == trip]) for trip in BMW),
                "incomplete all-eight original reference coverage")
        summary.update(status="passed", do_not_consume=False,
            original_trips=len(results),
            complete_verified_10s_windows=sum(x["windows"] for x in results),
            scored_predictions_compared=sum(x["scored"] for x in results),
            research_notifications=sum(x["notifications"] for x in results),
            max_absolute_reference_prediction_difference_v=max(
                x["max_absolute_reference_prediction_difference_v"] for x in results),
            per_trip=results)
        return summary
    except (OSError, ValueError, TypeError, KeyError, subprocess.TimeoutExpired) as exc:
        summary["error"] = "original-source Battery new-input acceptance failed: " + str(exc)
        return summary
    finally:
        (output / "summary.json").write_text(
            json.dumps(summary, indent=2, ensure_ascii=False, allow_nan=False) + "\n",
            encoding="utf-8",
        )


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-battery-zip", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = run_bmw_acceptance(args.original_battery_zip, args.output_dir)
    except (OSError, ValueError, TypeError) as exc:
        parser.error(str(exc))
    print(json.dumps({k: value for k, value in report.items() if k != "per_trip"},
                     indent=2))
    return 0 if report["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
