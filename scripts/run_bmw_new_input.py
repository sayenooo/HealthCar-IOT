"""Source-scoped *new input* BMW completed-window inference (research only).

This is the FIRST narrow G5 new-input adapter, not a universal source router.
Caller-supplied completed windows are NOT authenticated against BMW raw samples;
only the original frozen model ZIP and the submitted file's byte integrity are.
No OBD ingestion, other vehicles, laboratory SOH, diagnosed failures or RUL.
"""
import argparse
from collections import Counter
import csv
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import joblib

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "components/battery/scripts")]
from battery_runtime import BMWVoltageRuntime, BatteryInferenceError, ASSET_ID
from run_battery import BMW, ALL
from healthcar.component_results import TASKS
from healthcar.bmw_raw_windows import audit_original_bmw_zip, RawWindowError

SCHEMA = "healthcar.g5_bmw_completed_window_input.v1"
MAX_MANIFEST = 32 * 1024
MAX_INPUT = 5 * 1024 * 1024
MAX_ROWS = 10000
MAX_MODEL_BYTES = 32 * 1024 * 1024
COLUMNS = ("asset_id", "trip_id", "window_end_s", "source_window_sample_count",
           *ALL)
UNITS = {
    "window_end_s": "trip_elapsed_seconds",
    "current_a": "A", "soc_pct": "percent", "battery_temp_c": "degC",
    "ambient_temp_c": "degC", "speed_kmh": "km/h",
    "accel_mps2": "m/s2", "voltage_v": "V",
}


class InputRouterError(ValueError):
    """The declared source/task/model/input contract was not satisfied."""


def require(condition, detail):
    if not condition:
        raise InputRouterError(detail)


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


def sha256_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_manifest(path, registry):
    path = Path(path)
    require(path.is_file() and not path.is_symlink() and
            0 < path.stat().st_size <= MAX_MANIFEST, "unsafe/missing input manifest")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (UnicodeError, ValueError) as exc:
        raise InputRouterError("malformed input manifest") from exc
    expected = {"schema_version", "component", "task", "asset_id", "trip_id",
                "time_basis", "source_git_blob_sha", "source_window_representation",
                "input_sha256", "original_package_sha256", "units"}
    require(isinstance(data, dict) and set(data) == expected,
            "missing or extra input manifest fields")
    trip = data["trip_id"]
    require(isinstance(trip, str) and trip in BMW,
            "new physical vehicle/trip is unsupported by frozen BMW adapter")
    require(data["schema_version"] == SCHEMA and
            data["component"] == "battery" and
            data["task"] == "voltage_monitoring" and
            data["asset_id"] == ASSET_ID and
            data["time_basis"] == TASKS["voltage_monitoring"].time_basis and
            data["source_window_representation"] == "caller_submitted_completed_10s_means" and
            data["source_git_blob_sha"] == BMW[trip][0] and
            data["original_package_sha256"] == registry["battery"]["sha256"] and
            data["units"] == UNITS,
            "task/source/units/clock or pinned package mismatch")
    require(isinstance(data["input_sha256"], str) and
            len(data["input_sha256"]) == 64 and
            all(x in "0123456789abcdef" for x in data["input_sha256"]),
            "input SHA-256 missing/malformed")
    return data


def load_trusted_model(archive, trip, expected_archive_sha):
    """Only deserialize a model after the original entire archive hash matches."""
    archive = Path(archive)
    require(archive.is_file() and not archive.is_symlink(), "missing/unsafe original model ZIP")
    require(sha256_file(archive) == expected_archive_sha,
            "original model ZIP SHA-256 mismatch; refusing deserialization")
    member = f"HealthCar_Battery/results/models/{trip}.joblib"
    evidence_member = "HealthCar_Battery/EVIDENCE_SHA256.json"
    try:
        with ZipFile(archive) as z:
            require(z.namelist().count(member) == 1 and
                    z.namelist().count(evidence_member) == 1,
                    "missing/ambiguous frozen model or evidence manifest in ZIP")
            meta = z.getinfo(member)
            require(0 < meta.file_size <= MAX_MODEL_BYTES,
                    "original frozen model entry too large")
            original = z.read(member)
            registry = json.loads(z.read(evidence_member))
            require(isinstance(registry, dict) and
                    registry.get(f"results/models/{trip}.joblib") == sha256_bytes(original),
                    "frozen model does not match original evidence SHA")
    except (OSError, ValueError, KeyError) as exc:
        raise InputRouterError("unreadable trusted package/model evidence: " + str(exc)) from exc
    # joblib uses pickle; NEVER load from an arbitrary/unchecked archive.
    try:
        artifact = joblib.load(BytesIO(original))
    except Exception as exc:
        raise InputRouterError("pinned frozen model cannot be loaded") from exc
    require(isinstance(artifact, dict) and set(artifact) == {"bundle", "thresholds"},
            "invalid frozen Battery artifact interface")
    return artifact, sha256_bytes(original)


def decode_measurements(source, manifest):
    source = Path(source)
    require(source.is_file() and not source.is_symlink() and
            0 < source.stat().st_size <= MAX_INPUT,
            "missing/unsafe/oversized completed-window CSV")
    raw = source.read_bytes()
    require(sha256_bytes(raw) == manifest["input_sha256"],
            "new input CSV changed since declared SHA-256")
    try:
        stream = StringIO(raw.decode("utf-8-sig"), newline="")
        reader = csv.DictReader(stream, strict=True)
        require(reader.fieldnames == list(COLUMNS),
                "CSV header/order must match exact versioned completed-window schema")
        result = []
        for index, item in enumerate(reader, 1):
            require(index <= MAX_ROWS, "too many submitted completed windows")
            require(None not in item and all(value is not None for value in item.values()),
                    "invalid CSV shape at row " + str(index))
            require(item["asset_id"] == ASSET_ID and
                    item["trip_id"] == manifest["trip_id"],
                    "CSV row has unapproved source/asset identity")
            require(item["source_window_sample_count"] == "100",
                    "completed window must declare exactly 100 raw samples")
            row = {"asset_id": ASSET_ID, "trip_id": manifest["trip_id"]}
            for field in ("window_end_s", *ALL):
                value = item[field].strip()
                try:
                    row[field] = float(value) if value else None
                except ValueError:
                    row[field] = None  # Runtime emits explicit unavailable.
            result.append(row)
    except (csv.Error, UnicodeError) as exc:
        raise InputRouterError("unreadable source CSV") from exc
    require(len(result) > 0, "empty completed-window CSV")
    return result


def run_batch(manifest_path, input_path, model_zip, output_dir, *,
              loader=load_trusted_model, verify_raw_windows=False,
              raw_verifier=audit_original_bmw_zip):
    """Run the real frozen BMWVoltageRuntime on new, user-declared source windows.

    The caller must independently establish that submitted means truly belong
    to the named BMW recording. This tool verifies bytes/schema, not source truth.
    """
    manifest_path = Path(manifest_path)
    input_path, model_zip = Path(input_path).resolve(), Path(model_zip).resolve()
    output = Path(output_dir).resolve()
    require(not output.exists(), "choose a new output directory")
    require(output.parent.is_dir(), "output parent directory must exist")
    require(output != input_path and output != model_zip,
            "output must not replace any source input or frozen model file")
    registry = json.loads((ROOT / "components/research_packages.json").read_text())["packages"]
    declaration = load_manifest(manifest_path, registry)
    rows = decode_measurements(input_path, declaration)
    # Optional raw-data-backed mode proves every completed-window mean matches
    # original 0.1s BMW source samples. Failure never reaches model inference.
    source_audit = None
    if verify_raw_windows:
        try:
            source_audit = raw_verifier(
                model_zip, declaration["trip_id"], rows,
                registry["battery"]["sha256"],
                BMW[declaration["trip_id"]][0],
                BMW[declaration["trip_id"]][1],
            )
        except RawWindowError as exc:
            raise InputRouterError("BMW primary-source window verification failed: " +
                                   str(exc)) from exc
        require(isinstance(source_audit, dict) and
                source_audit.get("input_means_raw_sample_provenance_verified") is True and
                source_audit.get("matched_submitted_windows") == len(rows),
                "raw-backed input verification did not attest all submitted windows")

    # Model SHA of the *entire original trusted archive* is verified before joblib.
    artifact, model_sha = loader(
        model_zip, declaration["trip_id"], registry["battery"]["sha256"]
    )
    try:
        runtime = BMWVoltageRuntime(trip_id=declaration["trip_id"], **artifact)
        results = [runtime.step(row) for row in rows]
    except (TypeError, ValueError, BatteryInferenceError) as exc:
        raise InputRouterError("frozen Battery runtime failed; no output accepted") from exc
    require(all(r["task"] == "voltage_monitoring" and
                r["identity"]["asset_id"] == ASSET_ID and
                r["identity"]["source_id"] == "BMW_PRIMARY_" + declaration["trip_id"] and
                r["scope"]["fully_integrated"] is False
                for r in results), "frozen runtime result identity changed")
    encoded = "".join(json.dumps(item, sort_keys=True, ensure_ascii=False,
                                 allow_nan=False) + "\n" for item in results).encode("utf-8")
    counts = Counter(item["status"] for item in results)
    report = {
        "schema_version": "healthcar.g5_bmw_new_input_result.v1",
        "status": "passed",
        "component": "battery", "task": "voltage_monitoring",
        "trip_id": declaration["trip_id"],
        "source_asset_id_unverified": True,
        "input_means_raw_sample_provenance_verified": bool(source_audit),
        "source_input_bytes_sha256_verified": declaration["input_sha256"],
        "raw_source_window_audit": source_audit,
        "original_model_package_sha256_verified": registry["battery"]["sha256"],
        "frozen_model_artifact_sha256": model_sha,
        "model_version": "battery_execution_v1",
        "records": len(results),
        "available": counts["available"],
        "unavailable": counts["unavailable"],
        "research_notifications": sum(int(r["decision"]["notification"]) for r in results),
        "runtime_results_sha256": sha256_bytes(encoded),
        "no_automated_physical_fault_diagnosis": True,
        "same_physical_ev_across_sources": False,
        "fully_integrated": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
        "not_supported": ["arbitrary EV/VIN", "raw 10Hz ingestion",
                          "lab SOH", "other component models", "fault probability"],
    }
    # All validation and frozen model inference completed before creating output.
    output.mkdir(parents=False, exist_ok=False)
    try:
        with (output / "battery_new_input_results.jsonl").open("xb") as handle:
            handle.write(encoded)
        (output / "summary.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    except OSError:
        # Partial outputs are NEVER accepted as a successful run.
        (output / "summary.json").write_text(
            json.dumps({"status": "failed", "do_not_consume": True}) + "\n",
            encoding="utf-8")
        raise
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--original-battery-zip", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--verify-original-raw-windows", action="store_true",
                        help="Reconstruct original BMW source 0.1s windows and"
                             " verify each submitted mean before inference")
    args = parser.parse_args(argv)
    try:
        report = run_batch(args.manifest, args.input, args.original_battery_zip,
                           args.output_dir,
                           verify_raw_windows=args.verify_original_raw_windows)
    except (InputRouterError, OSError, ValueError, TypeError) as exc:
        print("G5 BMW NEW INPUT BLOCKED: " + str(exc), file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
