"""Adversarial source-only tests for external Battery EV cohort eligibility.

No raw third-party telemetry, model training or fault prediction is performed.
"""
import importlib.util
import json
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "audit_battery_external_schema.py"
spec = importlib.util.spec_from_file_location("battery_external_triage", SCRIPT)
triage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(triage)


def setup_fixture(tmp_path):
    base = tmp_path / "battery"
    for name in (
        "protocols/feature_augmentation_v11_freeze.json",
        "data/processed/vehicle_feature_names.json",
        "data/processed/brand2_vehicle_features.csv",
        "scripts/conditional_response_v10.py",
    ):
        target = base / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(triage.BATTERY / name, target)
    registry = tmp_path / "candidate_registry.json"
    shutil.copyfile(triage.REGISTRY, registry)
    return base, registry


def change_manifest(path, fn):
    obj = json.loads(path.read_text(encoding="utf-8"))
    fn(obj)
    path.write_text(json.dumps(obj, indent=2) + "\n", encoding="utf-8")


def test_original_frozen_contract_and_three_external_gates(tmp_path):
    base, registry = setup_fixture(tmp_path)
    original = {p: p.read_bytes() for p in
                [registry, base / "protocols/feature_augmentation_v11_freeze.json",
                 base / "scripts/conditional_response_v10.py",
                 base / "data/processed/vehicle_feature_names.json"]}
    result = triage.inspect_external_metadata(
        battery_dir=base, manifest_path=registry)
    assert result["status"] == "SOURCE_METADATA_TRIAGE_COMPLETED"
    assert result["frozen_raw_contract_verified"] is True
    assert result["frozen_feature_count"] == 324
    assert result["new_external_ev_rows_scored"] == 0
    assert result["independent_battery_ev_validation_passed"] is False
    observed = {r["candidate"]: r for r in result["reviewed_candidates"]}
    assert set(observed) == {"cao", "evbattery", "xie"}
    assert observed["evbattery"]["confirmed_development_overlap"] == 49
    assert "confirmed_development_vehicle_overlap" in observed["evbattery"]["blockers"]
    assert "max_temp" in observed["cao"]["signal_channels_not_documented_as_reported"]
    assert "timestamp" in observed["cao"]["signal_channels_not_documented_as_reported"]
    assert "target_domain_not_passenger_ev" in observed["xie"]["blockers"]
    assert all(r["model_scored"] is False and
               r["independent_physical_ev_validation"] is False
               for r in observed.values())
    assert all(p.read_bytes() == before for p, before in original.items())


@pytest.mark.parametrize("field", [
    "channels", "release_vehicle_count", "known_overlap_with_nc2023",
    "timestamp_usable_for_128_sample_v11", "fault_label_timing_verified",
])
def test_missing_important_candidate_evidence_blocks(tmp_path, field):
    base, registry = setup_fixture(tmp_path)
    change_manifest(registry, lambda obj: obj["candidates"][0].pop(field))
    with pytest.raises(triage.EligibilityError):
        triage.inspect_external_metadata(battery_dir=base, manifest_path=registry)


@pytest.mark.parametrize("field", ["max_temp", "timestamp"])
def test_missing_single_source_channel_blocks(tmp_path, field):
    base, registry = setup_fixture(tmp_path)
    change_manifest(registry, lambda obj: obj["candidates"][0]["channels"].pop(field))
    with pytest.raises(triage.EligibilityError, match="channel"):
        triage.inspect_external_metadata(battery_dir=base, manifest_path=registry)


def test_confirmed_overlap_cannot_be_silently_zeroed(tmp_path):
    base, registry = setup_fixture(tmp_path)
    change_manifest(registry, lambda obj: obj["candidates"][1].update(
        known_overlap_with_nc2023=0, overlap_exhaustively_excluded=True))
    with pytest.raises(triage.EligibilityError, match="overlap"):
        triage.inspect_external_metadata(battery_dir=base, manifest_path=registry)


def test_pretending_to_verify_all_metadata_still_cannot_promote_to_pass(tmp_path):
    base, registry = setup_fixture(tmp_path)
    def promote(obj):
        c = obj["candidates"][1]
        c.update(overlap_exhaustively_excluded=True,
                 physical_vehicle_identity_verified=True,
                 timestamp_usable_for_128_sample_v11=True,
                 fault_label_timing_verified=True, frozen_model_ready=True)
        c["channels"] = {k: "reported" for k in triage.CONTRACT}
    change_manifest(registry, promote)
    result = triage.inspect_external_metadata(
        battery_dir=base, manifest_path=registry)
    assert result["independent_battery_ev_validation_passed"] is False
    assert result["new_external_ev_rows_scored"] == 0
    ev = next(r for r in result["reviewed_candidates"] if r["candidate"] == "evbattery")
    assert ev["status"] == "BLOCKED_METADATA_ONLY_NO_EXTERNAL_TEST"
    assert ev["independent_physical_ev_validation"] is False


@pytest.mark.parametrize("kind", ["source", "features", "freeze"])
def test_tampered_frozen_code_or_feature_contract_fails(tmp_path, kind):
    base, registry = setup_fixture(tmp_path)
    if kind == "source":
        p = base / "scripts/conditional_response_v10.py"
        p.write_bytes(p.read_bytes() + b"\n#tampered\n")
    elif kind == "features":
        p = base / "data/processed/vehicle_feature_names.json"
        p.write_bytes(p.read_bytes() + b" ")
    else:
        p = base / "protocols/feature_augmentation_v11_freeze.json"
        j = json.loads(p.read_text())
        j["stage"] = "EXTERNAL_PASS"
        p.write_text(json.dumps(j))
    with pytest.raises(triage.EligibilityError):
        triage.inspect_external_metadata(battery_dir=base, manifest_path=registry)


@pytest.mark.parametrize("mutation", [
    lambda x: x["candidates"].append(x["candidates"][0]),
    lambda x: x["source_urls"].pop("cao"),
    lambda x: x["candidates"][0].update(release_vehicle_count=-1),
    lambda x: x["candidates"][0].update(domain="laboratory_cell"),
    lambda x: x["candidates"][0]["channels"].update(timestamp="fully_verified"),
])
def test_malformed_registry_fails_closed(tmp_path, mutation):
    base, registry = setup_fixture(tmp_path)
    change_manifest(registry, mutation)
    with pytest.raises(triage.EligibilityError):
        triage.inspect_external_metadata(battery_dir=base, manifest_path=registry)


def test_cli_missing_registry_returns_safe_no_acceptance(tmp_path, capsys):
    code = triage.main(["--registry", str(tmp_path / "private_unknown.json")])
    output = json.loads(capsys.readouterr().out)
    assert code == 1
    assert output["do_not_consume"] is True
    assert output["independent_battery_ev_validation_passed"] is False
    assert str(tmp_path) not in json.dumps(output)



@pytest.mark.parametrize("fault", [
    "missing_pair", "same_target_twice", "wrong_development_key",
    "false_pair_count",
])
def test_public_overlap_crosswalk_must_match_all_49_frozen_vehicles(tmp_path, fault):
    base, registry = setup_fixture(tmp_path)
    crosswalk = tmp_path / "overlap.json"
    shutil.copyfile(triage.CROSSWALK, crosswalk)
    obj = json.loads(crosswalk.read_text(encoding="utf-8"))
    pairs = obj["crosswalk"]
    source_id = next(iter(pairs))
    if fault == "missing_pair":
        pairs.pop(source_id)
    elif fault == "same_target_twice":
        keys = list(pairs)
        pairs[keys[0]] = pairs[keys[1]]
    elif fault == "wrong_development_key":
        pairs["999999"] = pairs.pop(source_id)
    else:
        pairs[source_id] = "anonymous_invalid"
    crosswalk.write_text(json.dumps(obj), encoding="utf-8")
    with pytest.raises(triage.EligibilityError, match="overlap"):
        triage.inspect_external_metadata(
            battery_dir=base, manifest_path=registry,
            crosswalk_path=crosswalk)


def test_frozen_brand2_identity_table_tampering_rejected(tmp_path):
    base, registry = setup_fixture(tmp_path)
    path = base / "data/processed/brand2_vehicle_features.csv"
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(triage.EligibilityError, match="frozen source"):
        triage.inspect_external_metadata(
            battery_dir=base, manifest_path=registry)
