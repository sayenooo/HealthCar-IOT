"""Fail-closed G6 source eligibility preflight: descriptive evidence, never model acceptance.

Input is a *manual claim sheet*, not verified proof. Even when every declared
field is complete, this program can only request an independent human/scientific
review; it never authorizes a held-out performance claim.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys

SCHEMA = "healthcar.external_ev_gate.v1"
SOURCE_IDS = {
    "cao_zenodo_10656500",
    "evbattery_figshare_23301881",
    "changan_ivst",
    "xie_zenodo_18328701",
    "other_public",
}
PARTITIONS = {"DTI", "QAS", "GIS", "all", "battery_dataset3", "one_ev_sample", "pilot", "other"}
ENUMS = {
    "data_access": {"metadata_only", "sample_inspected", "full_test_cohort_inspected"},
    "license": {"unknown", "reviewed_permitted"},
    "domain": {"unknown", "passenger_ev", "swappable_pack", "laboratory"},
    "physical_ev_ids": {"unknown", "individually_linked"},
    "physical_pack_ids": {"unknown", "individually_linked"},
    "development_overlap": {"unknown", "excluded_with_evidence", "confirmed_overlap"},
    "clock": {"unknown", "absent", "verified_causal"},
    "measured_inputs": {"unknown", "verified_mapped"},
    "derived_inputs": {"unknown", "measured_vs_model_output_separated"},
    "label_provenance": {
        "unknown", "vehicle_binary", "engineering_codes", "adjudicated_dated_fault",
        "independent_reference_capacity",
    },
    "fault_event_dates": {"unknown", "absent", "verified_dated"},
    "negative_controls": {"unknown", "comparable_verified"},
    "capacity_reference": {"unknown", "method_and_units_verified"},
    "target_horizon": {"not_frozen", "frozen_before_holdout"},
}
# These are exclusions/review blockers grounded in the published research and
# the project's recorded development exposure, not claims of VIN-level matches.
KNOWN_CONFLICTS = {
    ("cao_zenodo_10656500", "DTI"): (
        "KNOWN_SOURCE_EXPOSURE_DTI",
        "HealthCar already inspected DTI vehicle 0 from this exact Zenodo release; "
        "do not claim the entire DTI partition was untouched.",
    ),
    ("cao_zenodo_10656500", "all"): (
        "KNOWN_SOURCE_EXPOSURE_DTI",
        "A whole-Cao holdout includes already inspected DTI source data.",
    ),
    ("evbattery_figshare_23301881", "battery_dataset3"): (
        "REPORTED_NC2023_BRAND2_OVERLAP",
        "An independent curator reports 49 device matches to NC2023 brand2; "
        "treat independence as blocked pending your own asset-level adjudication.",
    ),
    ("evbattery_figshare_23301881", "all"): (
        "REPORTED_NC2023_BRAND2_OVERLAP",
        "Whole-EVBattery holdout includes the reported overlapping dataset3 fleet.",
    ),
    ("changan_ivst", "one_ev_sample"): (
        "SINGLE_EV_SAMPLE",
        "The author's public sample contains one EV; it cannot test unseen-EV generalization.",
    ),
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate(manual):
    require(type(manual) is dict, "claim sheet must be an object")
    require(set(manual) == {"schema", "candidate", "task", "claims"},
            "claim sheet has missing or unexpected top-level fields")
    require(manual["schema"] == SCHEMA, "unsupported claim-sheet schema")
    candidate = manual["candidate"]
    require(type(candidate) is dict and
            set(candidate) == {"source_id", "partition", "private_candidate_id"},
            "candidate must specify source_id, partition, private_candidate_id only")
    src, partition, private_id = (candidate["source_id"],
                                  candidate["partition"],
                                  candidate["private_candidate_id"])
    require(type(src) is str and src in SOURCE_IDS, "unsupported public source ID")
    require(type(partition) is str and partition in PARTITIONS, "unsupported partition")
    require(type(private_id) is str and 1 <= len(private_id) <= 160,
            "invalid private candidate ID")
    require(manual["task"] in {"battery_a_fault", "battery_b_capacity"},
            "unsupported evaluation task")
    claims = manual["claims"]
    require(type(claims) is dict and set(claims) == set(ENUMS),
            "missing or unexpected evidence claims")
    for key, choices in ENUMS.items():
        require(type(claims[key]) is str and claims[key] in choices,
                f"unsupported {key} evidence state")
    return src, partition, private_id, manual["task"], claims


def evaluate(manual):
    src, partition, private_id, task, c = validate(manual)
    blockers = []

    def block(code, detail):
        blockers.append({"code": code, "detail": detail})

    known = KNOWN_CONFLICTS.get((src, partition))
    if known:
        block(*known)
    if c["data_access"] != "full_test_cohort_inspected":
        block("TEST_COHORT_NOT_INSPECTED", "Metadata or a subset is not a full independent test cohort.")
    if c["license"] != "reviewed_permitted":
        block("LICENSE_UNREVIEWED", "Permission and permitted aggregate publication not established.")
    if c["domain"] != "passenger_ev":
        block("NOT_CONFIRMED_PASSENGER_EV", "The source is not proven passenger-EV battery telemetry.")
    if c["physical_ev_ids"] != "individually_linked":
        block("EV_IDENTITY_UNKNOWN", "Raw fragment or device count does not identify distinct physical EVs.")
    if c["physical_pack_ids"] != "individually_linked":
        block("PACK_IDENTITY_UNKNOWN", "Physical pack and replacement history are unverified.")
    if c["development_overlap"] != "excluded_with_evidence":
        block("DEV_OVERLAP_NOT_EXCLUDED", "Overlap with NC2023 / inspected DTI / other training sources unresolved.")
    if c["clock"] != "verified_causal":
        block("SOURCE_CLOCK_UNVERIFIED", "Source clock and information availability must be established.")
    if c["measured_inputs"] != "verified_mapped":
        block("MEASUREMENT_CONTRACT_UNVERIFIED", "Signals, units, sign conventions and array layout unverified.")
    if c["derived_inputs"] != "measured_vs_model_output_separated":
        block("DERIVED_FEATURE_LEAKAGE_RISK", "Published model-output columns cannot be treated as measured inputs.")
    if c["target_horizon"] != "frozen_before_holdout":
        block("HORIZON_NOT_FROZEN", "Target horizon and evaluation procedure not preregistered.")
    if task == "battery_a_fault":
        if c["label_provenance"] != "adjudicated_dated_fault":
            block("FAULT_LABEL_NOT_ADJUDICATED", "Historical binary/engineering labels do not prove dated faults.")
        if c["fault_event_dates"] != "verified_dated":
            block("FAULT_EVENT_TIME_UNVERIFIED", "Cannot claim a predictive warning without verified fault timing.")
        if c["negative_controls"] != "comparable_verified":
            block("NEGATIVE_CONTROLS_UNVERIFIED", "Verified contemporaneous normal EV controls are needed.")
    else:
        if c["label_provenance"] != "independent_reference_capacity":
            block("SOH_LABEL_NOT_MEASURED", "BMS SoC, inferred proxies and engineering codes are not reference capacity.")
        if c["capacity_reference"] != "method_and_units_verified":
            block("CAPACITY_REFERENCE_UNVERIFIED", "Reference capacity/SOH method, date and units are required.")
    # This tool checks only a *self-reported* metadata claim sheet. It must not
    # claim all required evidence is genuine, independently adjudicated, or
    # blind. Even an otherwise complete case requires separate review and a
    # frozen evaluation protocol before any external scoring.
    return {
        "schema": SCHEMA,
        "public_source_id": src,
        "public_partition": partition,
        "candidate_token": hashlib.sha256(private_id.encode("utf-8")).hexdigest()[:16],
        "target": task,
        "status": "BLOCKED" if blockers else "REQUIRES_INDEPENDENT_REVIEW",
        "blockers": blockers,
        "self_reported_claims_only": True,
        "source_evidence_independently_verified_by_this_tool": False,
        "eligible_for_automatic_external_test": False,
        "independent_ev_acceptance": False,
        "model_evaluation_performed": False,
        "next_step": (
            "Resolve blockers with original source records and a frozen protocol."
            if blockers else
            "Have an independent reviewer verify claim evidence and freeze the protocol "
            "before *any* held-out outcome is opened or scored."
        ),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--claims", type=Path, required=True, help="Local JSON claim sheet")
    parser.add_argument("--output", type=Path, required=True, help="New redacted JSON report")
    args = parser.parse_args(argv)
    source, destination = args.claims.resolve(), args.output.resolve()
    if (not source.is_file() or source.suffix.lower() != ".json"
            or source == destination or destination.exists()):
        parser.error("claims must exist as JSON; output must be new and separate")
    try:
        require(source.stat().st_size <= 65536, "claims JSON exceeds size limit")
        report = evaluate(json.loads(source.read_text(encoding="utf-8")))
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("x", encoding="utf-8") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
        print(report["status"], len(report["blockers"]), "blockers; G6 acceptance unchanged")
        return 0
    except (OSError, ValueError, UnicodeError) as exc:
        print("G6 eligibility preflight failed: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
