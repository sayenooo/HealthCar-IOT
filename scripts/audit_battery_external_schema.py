"""Read-only eligibility triage for candidate external EV battery datasets.

Uses publisher/third-party metadata, not external source telemetry. It can
reject an unsupported independent validation claim but CANNOT grant one.
Never loads models, predicts a fault or modifies frozen experiments.
"""
import argparse
import ast
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BATTERY = ROOT / "components" / "battery" / "ev_validation"
REGISTRY = ROOT / "docs" / "battery_external_source_triage_20261114.json"
CROSSWALK = ROOT / "docs" / "battery_brand2_evbattery3_public_overlap_20261114.json"
CONTRACT = ("volt", "current", "soc", "max_single_volt",
            "min_single_volt", "max_temp", "min_temp", "timestamp")
CHANNEL_STATES = frozenset(("reported", "inferred", "derived_unverified",
                            "relative_anonymized", "reported_irregular", "absent"))
EXPECTED_DOMAINS = frozenset(("passenger_ev", "light_electric_mobility_pack"))
SCHEMA = "healthcar.battery.external_schema_triage.v1"


class EligibilityError(ValueError):
    pass


def must(condition, reason):
    if not condition:
        raise EligibilityError(reason)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as inp:
        for chunk in iter(lambda: inp.read(1048576), b""):
            h.update(chunk)
    return h.hexdigest()


def read_json(path):
    path = Path(path)
    must(path.is_file() and not path.is_symlink()
         and 0 < path.stat().st_size < 4 * 1024 * 1024,
         "missing, unsafe or oversized evidence")
    data = json.loads(path.read_text(encoding="utf-8"))
    must(isinstance(data, dict), "invalid JSON object")
    return data


def frozen_channels(src):
    tree = ast.parse(src.read_text(encoding="utf-8"))
    values = [ast.literal_eval(node.value) for node in tree.body
              if isinstance(node, ast.Assign)
              and any(isinstance(target, ast.Name) and target.id == "CHANNELS"
                      for target in node.targets)]
    must(len(values) == 1 and isinstance(values[0], list),
         "frozen extraction channels not inspectable")
    return tuple(values[0])


def inspect_external_metadata(*, battery_dir=BATTERY, manifest_path=REGISTRY,
                              crosswalk_path=CROSSWALK):
    battery_dir = Path(battery_dir)
    meta = read_json(manifest_path)
    must(meta.get("schema_version") == SCHEMA
         and isinstance(meta.get("candidates"), list)
         and len(meta["candidates"]) == 3
         and isinstance(meta.get("source_urls"), dict),
         "unexpected candidate registry")

    freeze_path = battery_dir / "protocols" / "feature_augmentation_v11_freeze.json"
    frozen = read_json(freeze_path)
    must(frozen.get("stage") == "DEVELOPMENT_ONLY"
         and isinstance(frozen.get("hashes"), dict),
         "unexpected frozen protocol")
    hashes = frozen["hashes"]
    for item in ("scripts/conditional_response_v10.py",
                 "data/processed/vehicle_feature_names.json",
                 "data/processed/brand2_vehicle_features.csv"):
        path = battery_dir / item
        must(path.is_file() and not path.is_symlink()
             and isinstance(hashes.get(item), str)
             and digest(path) == hashes[item], "frozen source contract changed")
    src = battery_dir / "scripts" / "conditional_response_v10.py"
    must(frozen_channels(src) == CONTRACT, "frozen raw signal channels changed")
    names = json.loads((battery_dir / "data" / "processed"
                        / "vehicle_feature_names.json").read_text(encoding="utf-8"))
    must(isinstance(names, list) and len(names) == 324
         and len(set(names)) == len(names)
         and all(isinstance(x, str) and x.count("__") == 2 for x in names),
         "frozen vehicle feature schema changed")
    feature_inputs = {name.split("__")[1] for name in names}
    must(feature_inputs == set(CONTRACT) - {"timestamp"} |
         {"cell_voltage_spread", "temperature_spread"},
         "frozen feature source fields changed")

    # Independent public cross-release pair map is checked against the
    # original, hash-frozen 49 development EV identities before any report.
    cross = read_json(crosswalk_path)
    must(cross.get("schema_version") ==
         "healthcar.battery.public_vehicle_overlap.v1"
         and isinstance(cross.get("crosswalk"), dict),
         "unexpected overlap crosswalk")
    pairs = cross["crosswalk"]
    must(len(pairs) == 49 and
         all(isinstance(k, str) and k.isdigit() and
             type(v) is int and v >= 0 for k, v in pairs.items()) and
         len(set(pairs.values())) == 49,
         "invalid one-to-one 49-vehicle overlap mapping")
    source_csv = battery_dir / "data" / "processed" / "brand2_vehicle_features.csv"
    must(source_csv.is_file() and not source_csv.is_symlink(),
         "frozen development vehicle table missing")
    with source_csv.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        must("car" in (reader.fieldnames or ()),
             "frozen brand2 identity column missing")
        frozen_ids = [row["car"] for row in reader]
    must(len(frozen_ids) == 49 and
         set(frozen_ids) == set(pairs) and len(set(frozen_ids)) == 49,
         "public overlap map does not cover frozen NC2023 brand2 vehicles")

    ids = set()
    verdicts = []
    for candidate in meta["candidates"]:
        must(isinstance(candidate, dict)
             and isinstance(candidate.get("id"), str)
             and candidate["id"] not in ids,
             "invalid or duplicate candidate identifier")
        ident = candidate["id"]
        ids.add(ident)
        must(ident in meta["source_urls"]
             and isinstance(meta["source_urls"][ident], list)
             and all(isinstance(u, str) and u.startswith("https://")
                     for u in meta["source_urls"][ident]),
             "missing candidate source references")
        mapping = candidate.get("channels")
        must(isinstance(mapping, dict) and set(mapping) == set(CONTRACT)
             and all(status in CHANNEL_STATES for status in mapping.values()),
             "missing or invalid channel evidence")
        must(candidate.get("domain") in EXPECTED_DOMAINS,
             "unsupported battery hardware domain")
        for key in ("overlap_exhaustively_excluded",
                    "physical_vehicle_identity_verified",
                    "timestamp_usable_for_128_sample_v11",
                    "fault_label_timing_verified", "frozen_model_ready"):
            must(type(candidate.get(key)) is bool,
                 "missing explicit scientific gate: " + key)
        for key in ("release_vehicle_count",
                    "positive_vehicle_labels_reported",
                    "unlabeled_vehicle_count_reported",
                    "known_overlap_with_nc2023"):
            must(type(candidate.get(key)) is int and candidate[key] >= 0,
                 "invalid candidate count: " + key)
        # This cross-release collision has already been independently
        # documented; a metadata edit cannot silently erase the 49 linked EVs.
        if ident == "evbattery":
            must(candidate["known_overlap_with_nc2023"] == len(pairs),
                 "known NC2023/EVBattery overlap cannot be modified")
        must(candidate["known_overlap_with_nc2023"]
             <= candidate["release_vehicle_count"]
             and candidate["positive_vehicle_labels_reported"]
             + candidate["unlabeled_vehicle_count_reported"]
             <= candidate["release_vehicle_count"],
             "inconsistent candidate cohort counts")
        blockers = ["saved_model_not_a_frozen_external_deployment_artifact"]
        if not candidate["physical_vehicle_identity_verified"]:
            blockers.append("physical_vehicle_identity_not_independently_verified")
        if not candidate["overlap_exhaustively_excluded"]:
            blockers.append("cohort_nonoverlap_not_proven")
        if candidate["known_overlap_with_nc2023"]:
            blockers.append("confirmed_development_vehicle_overlap")
        if not candidate["timestamp_usable_for_128_sample_v11"]:
            blockers.append("required_temporal_windows_not_verified")
        if not candidate["fault_label_timing_verified"]:
            blockers.append("physical_fault_label_timing_unverified")
        if not candidate["frozen_model_ready"]:
            blockers.append("no_scoring_ready_frozen_v11_artifact")
        if candidate["domain"] != "passenger_ev":
            blockers.append("target_domain_not_passenger_ev")
        unproven = sorted(k for k, v in mapping.items() if v != "reported")
        if unproven:
            blockers.append("nonmatching_or_unverified_raw_channels")
        verdicts.append({
            "candidate": ident, "hardware_domain": candidate["domain"],
            "vehicles_reported": candidate["release_vehicle_count"],
            "confirmed_development_overlap": candidate["known_overlap_with_nc2023"],
            "signal_channels_not_documented_as_reported": unproven,
            "status": "BLOCKED_METADATA_ONLY_NO_EXTERNAL_TEST",
            "blockers": sorted(set(blockers)),
            "model_scored": False,
            "independent_physical_ev_validation": False,
        })
    must(ids == {"cao", "evbattery", "xie"},
         "candidate shortlist identity changed")
    return {
        "schema_version": SCHEMA,
        "status": "SOURCE_METADATA_TRIAGE_COMPLETED",
        "frozen_raw_contract_verified": True,
        "frozen_feature_count": len(names),
        "original_required_channels": list(CONTRACT),
        "public_development_overlap_verified_against_saved_brand2_ids": True,
        "public_development_overlap_pairs": len(pairs),
        "reviewed_candidates": verdicts,
        "new_external_ev_rows_scored": 0,
        "independent_battery_ev_validation_passed": False,
        "g5_full_acceptance": False,
        "g6_independent_ev_acceptance": False,
        "interpretation": "This audit only excludes unproven external tests; it cannot certify EV faults or a new validated model."
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--battery-dir", type=Path, default=BATTERY)
    parser.add_argument("--registry", type=Path, default=REGISTRY)
    parser.add_argument("--crosswalk", type=Path, default=CROSSWALK)
    args = parser.parse_args(argv)
    try:
        result = inspect_external_metadata(
            battery_dir=args.battery_dir, manifest_path=args.registry,
            crosswalk_path=args.crosswalk)
    except (EligibilityError, ValueError, TypeError, KeyError, OSError,
            SyntaxError, UnicodeError) as exc:
        result = {"status": "FAILED_CLOSED", "do_not_consume": True,
                  "reason": "unsafe_or_inconsistent_external_metadata",
                  "error_type": type(exc).__name__,
                  "independent_battery_ev_validation_passed": False}
    print(json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False))
    return 0 if result["status"] == "SOURCE_METADATA_TRIAGE_COMPLETED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
