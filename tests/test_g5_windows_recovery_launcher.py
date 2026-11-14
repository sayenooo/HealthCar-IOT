"""Source-only fail-closed contract for one-command Windows G5/G6 recovery.

These checks do NOT execute PowerShell or any original frozen model.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'recover_g5_g6_windows.ps1'


def load():
    data = SCRIPT.read_text(encoding='utf-8')
    assert 'Set-StrictMode -Version Latest' in data
    assert "$ErrorActionPreference = 'Stop'" in data
    return data


def test_diagnose_and_audit_precede_canonical_run():
    s = load()
    assert s.index('& $python $diagnostic') < s.index('& $python $audit --packages-dir $source --full-jsonl')
    assert s.index('& $python $audit --packages-dir $source --full-jsonl') < s.index('& $canonical -PackagesDir')
    assert "if ($LASTEXITCODE -ne 0) {" in s
    assert "throw 'Original ZIP / frozen reference audit failed" in s


def test_old_run_is_optional_and_diagnose_only_never_starts_models():
    s = load()
    assert "HealthCar_g5_two_runs_007" in s
    assert 'if (Test-Path -LiteralPath $old -PathType Container)' in s
    assert "[switch]$DiagnoseOnly" in s
    assert s.index('if ($DiagnoseOnly) {') < s.index('& $canonical -PackagesDir')
    assert s.index("Write-Host 'Diagnosis only: no new original-model run attempted.'") < s.index("    return\n")


def test_existing_output_is_not_reused():
    s = load()
    assert 'foreach ($number in 8..99)' in s
    assert '-not (Test-Path -LiteralPath $candidate)' in s
    assert '$nextOutput = $candidate' in s
    assert '-OutputRoot $nextOutput' in s
    assert 'Remove-Item' not in s and 'Clear-Content' not in s


def test_pinned_python_and_sources_fail_closed():
    s = load()
    assert 'HealthCar-g5-pinned-python312' in s
    assert 'HealthCar_original_zips' in s
    assert 'if (-not (Test-Path -LiteralPath $python -PathType Leaf))' in s
    assert 'if (-not (Test-Path -LiteralPath $PackagesDir -PathType Container))' in s
    assert 'run_g5_g6_windows.ps1' in s


def test_strict_two_replay_acceptance_and_no_ev_science_claim():
    s = load()
    for item in ["$summary.status -ne 'matched'", '$summary.runs_completed -ne 2',
                 '$summary.do_not_consume -ne $false',
                 '$summary.scoped_g6_reproducibility -ne $true']:
        assert item in s
    assert s.index('& $canonical -PackagesDir') < s.index("Get-Content -LiteralPath $finalPath")
    assert 'NOT independent physical-EV failure validation' in s


def test_error_path_emits_new_run_diagnostic_and_rethrows():
    s = load()
    start = s.index('try {\n    & $canonical -PackagesDir')
    block = s[start:s.index('# A successful PowerShell exit alone', start)]
    assert 'catch {' in block
    assert '& $python $diagnostic --output-root $nextOutput --packages-dir $source' in block
    assert '    throw\n' in block


def test_content_forensic_runs_during_diagnose_only_and_failed_full_run():
    s = load()
    assert "$contentDiagnostic = Join-Path $repo 'scripts\\diagnose_g5_reference_content.py'" in s
    old_cmd = '& $python $contentDiagnostic --output-root $old --packages-dir $source'
    new_cmd = '& $python $contentDiagnostic --output-root $nextOutput --packages-dir $source'
    assert old_cmd in s and new_cmd in s
    assert s.index(old_cmd) < s.index('if ($DiagnoseOnly) {')
    assert s.index(new_cmd) > s.index('catch {')
    assert 'throw' in s[s.index(new_cmd):s.index('# A successful PowerShell exit alone')]
