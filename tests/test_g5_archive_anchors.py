"""Standalone, dependency-free audit regression: never asserts G5 model PASS."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
from zipfile import ZipFile

import pytest

P = Path(__file__).resolve().parents[1] / "scripts/audit_g5_archive_anchors.py"
spec = importlib.util.spec_from_file_location("audit_g5_archive_anchors", P)
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def test_newline_hash_and_split_chunks(monkeypatch):
    monkeypatch.setattr(script, "BLOCK", 4)
    got = script.stream_anchor(io.BytesIO(b"abc\r\nxyz\n"))
    assert got["crlf_pairs"] == 1
    assert got["records_by_lf"] == 2
    assert got["sha256"] == sha(b"abc\r\nxyz\n")
    assert got["sha256_if_lf_rewritten_as_crlf"] == sha(b"abc\r\r\nxyz\r\n")
    assert got["ends_in_lf"]


def fixture(tmp_path, *, corrupt=False, crlf=False):
    roots = {"battery": "HealthCar_Battery", "motor": "HealthCar_Motor",
             "inverter": "HealthCar_Inverter", "thermal": "HealthCar_Thermal",
             "charging": "HealthCar_Charging"}
    src = tmp_path / "source"
    src.mkdir()
    manifest = tmp_path / "components"
    registry = {"packages": {}}
    for component, root in roots.items():
        data = b'{"x": 1}\n' if not crlf else b'{"x": 1}\r\n'
        with ZipFile(src / (component + ".zip"), "w") as z:
            for anchor in script.ANCHORS.get(component, ()):
                z.writestr(root + "/" + anchor, data)
        registry["packages"][component] = {
            "sha256": script.digest_file(src / (component + ".zip")),
            "archive_root": root}
        if component in script.ANCHORS:
            p = manifest / component / "reference"
            p.mkdir(parents=True)
            (p / "runtime_sources.json").write_text(json.dumps({
                "files_sha256": {anchor:sha(data if not corrupt else b"wrong")
                                 for anchor in script.ANCHORS[component]}}))
    return src,registry,manifest


def test_five_sha_original_and_refs_pass(tmp_path):
    src,registry,manifest = fixture(tmp_path)
    got=script.audit(src,registry,manifest)
    assert got["verified_original_archives"] == 5
    assert got["status"] == "passed"
    assert not got["canonical_g5_12_of_12"]
    assert not got["g6_reproducibility"]
    assert set(got["packages"]["charging"]["anchors"]) == set(script.ANCHORS["charging"])


def test_wrong_original_zip_digest_rejected(tmp_path):
    src,registry,manifest = fixture(tmp_path)
    registry["packages"]["charging"]["sha256"] = "0" * 64
    with pytest.raises(ValueError,match="SHA-mismatched"):
        script.audit(src,registry,manifest)


def test_wrong_frozen_reference_digest_rejected(tmp_path):
    src,registry,manifest = fixture(tmp_path,corrupt=True)
    with pytest.raises(ValueError,match="frozen reference mismatch"):
        script.audit(src,registry,manifest)


def test_reference_with_crlf_rejected_even_when_manifest_matches(tmp_path):
    src,registry,manifest = fixture(tmp_path,crlf=True)
    with pytest.raises(ValueError,match="frozen reference mismatch"):
        script.audit(src,registry,manifest)


def test_cli_refuses_missing_archives(tmp_path,capsys):
    manifest=tmp_path/"registry.json"
    manifest.write_text(json.dumps({"packages":{"battery":{}}}))
    assert script.main(["--packages-dir",str(tmp_path),"--registry",str(manifest)])==1
    assert json.loads(capsys.readouterr().out)["status"] == "failed"


def test_full_jsonl_roundtrip_works_and_reports_evidence(tmp_path):
    src, registry, manifest = fixture(tmp_path)
    got = script.audit(src, registry, manifest, full_jsonl=True)
    proof = got["packages"]["charging"]["anchors"][script.ANCHORS["charging"][1]]["full_jsonl_roundtrip"]
    assert proof["records_checked"] == 1
    assert proof["mismatched_records"] == 0
    assert proof["first_mismatch_record"] is None
    assert proof["full_byte_match"]


def test_full_jsonl_roundtrip_detects_canonical_format_change():
    original = b'{"x":  1}\n'
    proof = script.full_jsonl_roundtrip(io.BytesIO(original))
    assert proof["records_checked"] == 1
    assert proof["mismatched_records"] == 1
    assert proof["first_mismatch_record"] == 1
    assert proof["original_sha256"] != proof["reserialized_sha256"]
    assert not proof["full_byte_match"]
