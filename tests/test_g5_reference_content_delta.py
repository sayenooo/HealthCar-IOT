"""Source-only regression tests for read-only Charging mismatch forensics."""
import io
import sys
from pathlib import Path
from zipfile import ZipFile
import json
import hashlib
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from diagnose_g5_reference_content import compare_jsonl, run_forensic, main


def compare(a, b):
    return compare_jsonl(io.BytesIO(a), io.BytesIO(b))


def test_exact_equal():
    result = compare(b'{"estimate":0.3}\n', b'{"estimate":0.3}\n')
    assert result["status"] == "byte_identical"
    assert result["semantically_different_rows"] == 0


def test_newlines_only():
    result = compare(b'{"estimate":0.3}\n', b'{"estimate":0.3}\r\n')
    assert result["newline_only_changed_rows"] == 1
    assert result["semantically_different_rows"] == 0


def test_only_numeric_diff_reports_abs_delta():
    result = compare(b'{"estimate":0.3}\n', b'{"estimate":0.300000001}\n')
    assert result["field_change_counts"] == {"estimate:numeric": 1}
    assert result["semantically_different_rows"] == 1
    assert abs(result["max_absolute_numeric_delta_by_field"]["estimate"]-1e-9) < 1e-15
    assert "0.300000001" not in str(result["first_three_mismatches_redacted"])


def test_text_diff_reports_name_without_values():
    result = compare(b'{"recommendation":"private A"}\n',
                     b'{"recommendation":"private B"}\n')
    assert result["field_change_counts"] == {"recommendation:changed_value_or_type": 1}
    assert "private A" not in json.dumps(result)
    assert "private B" not in json.dumps(result)


def test_json_same_but_representation_diff():
    result = compare(b'{"x": 1}\n', b'{"x":1}\n')
    assert result["field_change_counts"] == {"__representation_only__": 1}
    assert result["semantically_different_rows"] == 0


def test_extra_or_missing_records():
    a = compare(b'{"x":1}\n', b'{"x":1}\n{"x":2}\n')
    b = compare(b'{"x":1}\n{"x":2}\n', b'{"x":1}\n')
    assert a["extra_extracted_rows"] == 1
    assert b["missing_extracted_rows"] == 1


def test_stream_with_multiple_fields():
    result = compare(b'{"x":{"a":2},"review":true}\n',
                     b'{"x":{"a":4},"review":false}\n')
    assert result["field_change_counts"] == {
        "review:changed_value_or_type": 1, "x.a:numeric": 1}


def test_invalid_json_is_counted():
    assert compare(b'{"x":1}\n', b'no json\n')["parse_error_rows"] == 1


def test_real_zip_source_identity_and_symlink_gate(tmp_path):
    pkg = tmp_path / "originals"
    pkg.mkdir()
    z = pkg / "charging.zip"
    name = "HealthCar_Charging/results/session_risk/healthcar_session_risk_results.jsonl"
    with ZipFile(z, "w") as zipf:
        zipf.writestr(name, b'{"estimate":0.5}\n')
    registry = {"packages": {"charging": {
        "sha256": hashlib.sha256(z.read_bytes()).hexdigest(),
        "archive_root": "HealthCar_Charging"}}}
    reg = tmp_path / "registry.json"
    reg.write_text(json.dumps(registry))
    run = tmp_path / "output" / "original_run_1"
    local = (run / "component_run/packages/HealthCar_Charging/results/session_risk/"
             "healthcar_session_risk_results.jsonl")
    local.parent.mkdir(parents=True)
    local.write_bytes(b'{"estimate":0.6}\n')
    result = run_forensic(tmp_path / "output", pkg, reg)
    assert result["source_package_hash_verified"]
    assert result["field_change_counts"] == {"estimate:numeric": 1}
    outside = tmp_path / "outside"
    outside.mkdir()
    link = outside / "bad"
    try:
        link.symlink_to(local)
    except (OSError, NotImplementedError):
        pytest.skip("No symlink support")
    local.unlink()
    local.symlink_to(link)
    with pytest.raises(ValueError, match="unsafe"):
        run_forensic(tmp_path / "output", pkg, reg)


def test_cli_errors_not_pass(tmp_path, capsys):
    code = main(["--output-root", str(tmp_path / "missing"),
                 "--packages-dir", str(tmp_path)])
    assert code == 2
    assert json.loads(capsys.readouterr().out)["g5_acceptance_inferred"] is False
