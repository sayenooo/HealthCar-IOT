"""Regression: a Python 3.12 G5 preflight must catch the missing Thrift package.

The pinned source-specific Thermal/Charging Parquet modules import Apache
Thrift at module import time even when PyArrow is available for real runs.
"""
import json
from importlib import metadata
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import preflight_g5_environment as preflight
import run_component_checks as runner


def test_thrift_is_pinned_in_canonical_environment_and_tracked_in_g6():
    req = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    integration = (ROOT / "requirements-integration.txt").read_text(encoding="utf-8")
    assert "thrift>=0.25,<0.26" in req
    assert "thrift==0.25.0" in integration
    assert preflight.REQUIRED["thrift"] == "0.25.0"
    assert "thrift" in runner.REPRODUCIBILITY_DISTRIBUTIONS


def test_missing_thrift_rejected_before_original_model_execution(tmp_path):
    (tmp_path / "components").mkdir()
    names = ("battery", "motor", "inverter", "thermal", "charging")
    (tmp_path / "components/research_packages.json").write_text(
        json.dumps({"packages": {n: {"sha256": n} for n in names}}),
        encoding="utf-8",
    )
    originals = tmp_path / "originals"
    originals.mkdir()
    for n in names:
        (originals / (n + ".zip")).write_bytes(b"synthetic-test-only")
    def resolver(path, registry):
        return {n: path / (n + ".zip") for n in registry}
    def version(name):
        if name == "thrift":
            raise metadata.PackageNotFoundError("thrift")
        return preflight.REQUIRED[name]
    report = preflight.evaluate(originals, root=tmp_path, resolver=resolver,
                                python_version=(3, 12), distribution_version=version)
    assert report["original_sources_verified"] is True
    assert report["status"] == "blocked"
    assert report["issues"] == ["dependency_mismatch:thrift"]
    assert report["models_executed"] is False


def test_declared_thrift_modules_have_expected_api():
    from thrift.Thrift import TType
    from thrift.protocol import TCompactProtocol
    from thrift.transport import TTransport
    assert TType.STRUCT
    assert callable(TTransport.TMemoryBuffer)
    assert callable(TCompactProtocol.TCompactProtocol)
