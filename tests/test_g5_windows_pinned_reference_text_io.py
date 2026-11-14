"""Guard G5 reference-stream bytes from Windows locale and CRLF conversion.

The original source ZIPs are hashed byte-for-byte. Verifiers must decode
reference events using UTF-8 and exporters must preserve LF framing even
when running on Windows, where the default text newline is CRLF.
"""
import ast
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]

STREAM_IO = [
    ("components/thermal/scripts/verify_and_export.py", "healthcar_common_results.jsonl", True),
    ("components/charging/scripts/verify_monitoring.py", "healthcar_charging_results.jsonl", True),
    ("scripts/verify_inverter_saved_replay.py", "inverter_events.jsonl", False),
    ("scripts/verify_battery_saved_replay.py", "healthcar_battery_events.jsonl", False),
    ("scripts/verify_motor_saved_replay.py", "motor_events.jsonl", False),
    ("scripts/verify_thermal_saved_replay.py", "healthcar_common_results.jsonl", False),
    ("scripts/verify_charging_saved_replay.py", "healthcar_charging_results.jsonl", False),
    ("scripts/verify_charging_saved_replay.py", "healthcar_session_risk_results.jsonl", False),
]


@pytest.mark.parametrize("relative,filename,is_writer", STREAM_IO)
def test_pinned_jsonl_explicit_utf8_and_lf(relative, filename, is_writer):
    source = (ROOT / relative).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=relative)
    matches = [
        node for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"open", "read_text"}
        and filename in ast.unparse(node.func.value)
    ]
    assert len(matches) == 1, (relative, filename, len(matches))
    call = matches[0]
    options = {
        kw.arg: ast.literal_eval(kw.value)
        for kw in call.keywords if kw.arg is not None
    }
    assert options.get("encoding") in {"utf-8", "utf8"}
    if is_writer:
        assert call.func.attr == "open"
        assert call.args and ast.literal_eval(call.args[0]) == "w"
        assert options.get("newline") == "\n"


def test_fixed_lf_writers_are_overlaid_before_original_model_runs():
    """The original archived writers lack LF pinning; fixes must reach each run."""
    import json

    packages = json.loads((ROOT / "components/research_packages.json")
                          .read_text(encoding="utf-8"))["packages"]
    required = {
        "thermal": ("scripts/verify_and_export.py",),
        "charging": ("scripts/verify_monitoring.py",
                     "scripts/verify_session_risk.py",
                     "scripts/session_risk_reference_gate.py",
                     "reference/runtime_sources.json"),
    }
    for component, writers in required.items():
        configured = packages[component]["overlay_paths"]
        for writer in writers:
            assert writer in configured, (component, writer)
            assert (ROOT / "components" / component / writer).is_file()

    runner = (ROOT / "scripts/run_component_checks.py").read_text(
        encoding="utf-8")
    assert "shutil.copyfile(source, target)" in runner
    overlay = "code_hashes.update(overlay_code(component, package, registry))"
    assert overlay in runner
    assert runner.index(overlay) < runner.index("    commands = [")



def test_saved_session_risk_reference_not_rewritten():
    """The original ZIP's SHA-pinned result must survive recomputation."""
    source = (ROOT / "components/charging/scripts/verify_session_risk.py").read_text(
        encoding="utf-8")
    tree = ast.parse(source)
    assert "verify_recomputation(" in source
    assert "O/'healthcar_session_risk_results.jsonl'" in source
    assert "R/'reference/runtime_sources.json'" in source
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr in {"open", "write_text", "write_bytes"}
        and "healthcar_session_risk_results.jsonl" in ast.unparse(node.func.value)
        for node in ast.walk(tree)
    )
    gate = (ROOT / "components/charging/scripts/session_risk_reference_gate.py")
    assert gate.is_file()
