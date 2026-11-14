"""Source-only safeguards for targeted Charging runtime numeric discrepancy diagnosis."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "scripts/diagnose_charging_runtime_row.py"


def test_diagnostic_checks_original_sha_before_model_load():
    source = TARGET.read_text(encoding="utf-8")
    assert source.index("verify_package(package)") < source.index("joblib.load(")
    assert "SOURCES[\"session_source\"][\"row_count\"]" in source
    assert "result[\"prediction\"][\"value\"]" not in source
    assert "actual[\"prediction\"][\"value\"]" in source


def test_diagnostic_retains_local_csv_and_parquet_feature_paths():
    source = TARGET.read_text(encoding="utf-8")
    assert "results/session_risk/session_features.parquet" in source
    assert "data/transactions_source/Dataset.zip" in source
    assert "session_risk_model.joblib" in source
    assert "runtime.step_many(starts)" in source
    assert "runtime._probabilities(pd.DataFrame([stored]))" in source
    assert '"numeric_feature_absolute_differences"' in source


def test_no_disk_writes_or_original_data_values_in_diagnostic_report():
    source = TARGET.read_text(encoding="utf-8")
    tree = ast.parse(source)
    writing = [
        x for x in ast.walk(tree)
        if isinstance(x, ast.Call)
        and isinstance(x.func, ast.Attribute)
        and x.func.attr in {"write_text", "write_bytes", "to_csv", "to_parquet",
                            "dump", "dumps", "unlink", "remove", "rename",
                            "replace", "open"}
        and (x.func.attr not in {"open"} or any(
            isinstance(kw.value, ast.Constant)
            and isinstance(kw.value.value, str)
            and any(k in kw.value.value for k in ("w", "a", "+", "x"))
            for kw in x.keywords if kw.arg == "mode"))
    ]
    assert not writing, [ast.unparse(x) for x in writing]
    assert '"reference_untouched": True' in source
    assert '"g5_acceptance_inferred": False' in source
