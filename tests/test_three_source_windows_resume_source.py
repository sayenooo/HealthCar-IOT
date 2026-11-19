"""Read-only source guards for the PR36 PowerShell 5.1 safe resume entrypoint.

These tests inspect the original script's contractual *source structure* only;
they are NOT tests of PowerShell execution or an interrupted 1.19GB download.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_battery_v11_three_source_windows.ps1"


def script():
    return SCRIPT.read_text(encoding="utf-8")


def test_resume_is_explicit_and_fixed_to_numbered_documents_folder():
    s = script()
    assert "[string]$ResumeRoot = ''" in s
    assert "Resolve-Path -LiteralPath $ResumeRoot -ErrorAction Stop" in s
    assert "Get-Item -LiteralPath $root" in s
    assert "$info.Attributes -band [IO.FileAttributes]::ReparsePoint" in s
    assert "HealthCar_battery_v11_three_source_dev_0(?:0[1-9]|[1-9][0-9])" in s
    assert "if ($ResumeRoot -ne '' -and ($PreflightOnly -or $TestOnly))" in s
    assert "$rootParent -ieq $docsCanonical" in s
    assert "if ($ResumeRoot -eq '')" in s
    assert "New-Item -ItemType Directory -Path $root" in s


def test_old_candidate_never_overwritten_even_after_interrupted_fit():
    s = script()
    assert "function Get-SafeProfileTarget" in s
    assert "manifest.json" in s
    assert "if ($completed.Count -gt 1)" in s
    assert "ambiguous resume is refused" in s
    assert "_retry_{1:D3}" in s
    assert "if ($completed.Count -eq 1)" in s
    assert "return @{ Path = $completed[0]; Complete = $true }" in s
    assert "return @{ Path = $firstUnused; Complete = $false }" in s
    assert "if (-not $p1.Complete)" in s
    assert "if (-not $p2.Complete)" in s
    assert "if (-not $p3.Complete)" in s


def test_even_previously_finished_models_always_rechecked_before_trio():
    s = script()
    assert "& $python $brand1 --raw-dir $raw --out $brand1Out --verify-only" in s
    assert "& $python $brand2 --out $brand2Out --verify-only" in s
    assert "& $python $brand3 --raw-dir $raw --out $brand3Out --verify-only" in s
    assert "if (-not (Test-Path -LiteralPath $receipt))" in s
    assert "& $python $trio @arguments --verify-only" in s
    assert s.index("& $python $trio @arguments --verify-only") > s.index(
        "if (-not (Test-Path -LiteralPath $receipt))")


def test_no_forged_scientific_gate_or_force_reset():
    s = script().lower()
    assert "git reset --hard" not in s
    assert "force-push" not in s
    assert "battery scientific ev pass and full g5/g6 acceptance remain open." in s
    assert "source-scoped" in s


def test_runner_not_truncated_or_accidentally_duplicated():
    """Regression: an earlier edit inserted a duplicated 134-line tail and
    truncated the quoted ResumeRoot regex, making the whole .ps1 invalid.
    """
    s = script()
    assert "$leaf -notmatch '^HealthCar_battery_v11_three_source_dev_0(?:0[1-9]|[1-9][0-9])$') {" in s
    assert s.count("function Get-SafeProfileTarget") == 1
    assert s.count("=== INDEPENDENT BYTE-ONLY SOURCE-SEPARATED THREE-PROFILE REATTESTATION ===") == 1
    assert s.count("=== READ-ONLY REOPEN AND REHASH SAVED THREE-PROFILE DEVELOPMENT RECEIPT ===") == 1
    assert s.count("SOURCE-SCOPED 347-EV THREE DEVELOPMENT MODEL ARTIFACTS VERIFIED") == 1
    assert s.rstrip().endswith(
        "Write-Host 'Battery scientific EV PASS and full G5/G6 acceptance remain OPEN.'")
    assert "\n) {\n" not in s


def test_resume_only_allowed_before_training_when_no_test_only():
    s = script()
    assert "if ($ResumeRoot -ne '' -and ($PreflightOnly -or $TestOnly))" in s
    assert "throw '-ResumeRoot can only be used for a real fit/verification run" in s
    assert s.index("if ($ResumeRoot -ne '' -and ($PreflightOnly -or $TestOnly))") < s.index(
        "& powershell.exe -NoProfile -ExecutionPolicy Bypass")


def test_native_windows_parser_guard_is_before_runner():
    checker = ROOT / "scripts" / "check_battery_windows_powershell_syntax.ps1"
    bootstrap = ROOT / "scripts" / "bootstrap_battery_three_source_from_any_folder.cmd"
    assert checker.is_file()
    assert bootstrap.is_file()
    raw = checker.read_text(encoding="utf-8")
    cmd = bootstrap.read_text(encoding="utf-8")
    assert "[System.Management.Automation.Language.Parser]::ParseFile(" in raw
    assert "$parseErrors.Count -gt 0" in raw
    assert "exit 2" in raw
    assert "run_battery_v11_three_source_windows.ps1" in raw
    assert cmd.count('powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\\check_battery_windows_powershell_syntax.ps1"') == 1
    assert cmd.index('powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\\check_battery_windows_powershell_syntax.ps1"') < cmd.index('powershell.exe -NoProfile -ExecutionPolicy Bypass -File "scripts\\run_battery_v11_three_source_windows.ps1"')
    assert "if errorlevel 1 (" in cmd
