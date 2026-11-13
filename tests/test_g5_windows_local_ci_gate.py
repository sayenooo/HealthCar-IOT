"""Static fail-closed contract for Windows G5/G6 convenience launcher.

PowerShell is not available in this research host: these tests check structure
and ordering, not claim to execute the script on actual Windows.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_g5_g6_windows.ps1"


def read_script():
    data = SCRIPT.read_text(encoding="utf-8")
    assert "Set-StrictMode -Version Latest" in data
    assert '$ErrorActionPreference = "Stop"' in data
    return data


def test_local_preflight_only_never_starts_original_replays():
    data = read_script()
    assert "[switch]$PreflightOnly" in data
    check = data.index("if ($PreflightOnly) {")
    early_return = data.index("\n    return\n", check)
    run_two = data.index('& $python $twoRuns')
    assert check < early_return < run_two
    assert "No tests or frozen models have executed" in data


def test_pytest_gate_precedes_two_full_source_replays():
    data = read_script()
    preflight = data.index("& $python $preflight")
    pytest = data.index("& $python -m pytest -q")
    fail = data.index('throw "Local source-only pytest gate FAILED.')
    run_two = data.index("& $python $twoRuns")
    assert preflight < pytest < fail < run_two
    assert "$LASTEXITCODE -ne 0" in data[pytest:fail]


def test_repository_root_is_set_before_pytest():
    data = read_script()
    change_directory = data.index("Set-Location -LiteralPath $repo")
    pytest = data.index("& $python -m pytest -q")
    assert change_directory < pytest


def test_pinned_python_and_model_integrity_checks_are_retained():
    data = read_script()
    assert 'Get-Command "py.exe"' in data
    assert '& $pyLauncher.Source -3.12' in data
    assert '& $python -m pip install --requirement $requirements' in data
    assert '"requirements-integration.txt"' in data
    assert '--packages-dir $resolvedSource' in data
    assert "DO NOT report 12/12 PASS" in data


def test_existing_pinned_python_works_without_py_launcher():
    data = read_script()
    venv_guard = data.index('if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {')
    launcher_lookup = data.index('Get-Command "py.exe"')
    venv_creation = data.index('& $pyLauncher.Source -3.12 -m venv $venv')
    venv_check = data.index('& $python -c "import sys; assert sys.version_info[:2] == (3,12)"')
    assert venv_guard < launcher_lookup < venv_creation < venv_check
    assert data[venv_guard:venv_check].rstrip().endswith('}')
    assert 'Preflight: five original ZIP hashes' in data
    assert '& $python $preflight --packages-dir $resolvedSource' in data


def test_missing_pinned_python_still_requires_registered_312():
    data = read_script()
    venv_guard = data.index('if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {')
    venv_check = data.index('& $python -c "import sys; assert sys.version_info[:2] == (3,12)"')
    guarded = data[venv_guard:venv_check]
    assert 'if ($null -eq $pyLauncher)' in guarded
    assert '& $pyLauncher.Source -3.12 -c "import sys; assert sys.version_info[:2] == (3,12)"' in guarded
    assert '& $pyLauncher.Source -3.12 -m venv $venv' in guarded
    assert '$LASTEXITCODE -ne 0' in guarded
