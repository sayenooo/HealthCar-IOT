"""Source-only safeguards for the Windows PR33 any-directory bootstrap.

These checks do not execute CMD/PowerShell or access GitHub. They guard
against accidentally reintroducing the old-G5 working-directory error.
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRYPOINT = ROOT / "scripts/bootstrap_battery_v11_from_any_folder.cmd"


def source():
    return ENTRYPOINT.read_text(encoding="utf-8")


def test_launcher_does_not_depend_on_cwd_or_modify_old_g5():
    s = source()
    assert 'set "DOCUMENTS=%USERPROFILE%\\Documents"' in s
    assert 'set "TARGET=%BASE%"' in s
    assert 'cd /d "%TARGET%"' in s
    assert "%CD%" not in s
    assert "cd /d HealthCar_G5_fix_20261114" not in s
    assert "git reset --hard" not in s
    assert "rmdir /s" not in s


def test_launcher_fetches_correct_named_pr_branch_and_checks_checkout():
    s = source()
    assert "ev-health-monitoring-and-predictive-maintenance-system.git" in s
    assert 'set "BRANCH=research/battery-v11-final-fit-20261114"' in s
    assert 'git clone --depth 1 --single-branch --branch "%BRANCH%"' in s
    assert 'git -C "%TARGET%" branch --show-current' in s
    assert 'if /I not "%CHECKED_BRANCH%"=="%BRANCH%"' in s


def test_bootstrap_refuses_missing_entrypoint_and_never_trains_on_failure():
    s = source()
    absent = s.index('if not exist "%TARGET%\\scripts\\run_battery_v11_final_windows.ps1"')
    execute = s.index('powershell.exe -NoProfile -ExecutionPolicy Bypass -File')
    assert absent < execute
    assert "goto STOP_ERROR" in s
    assert 'set "RUN_EXIT=%ERRORLEVEL%"' in s
    assert "No scientific EV PASS is claimed" in s


def test_launcher_chooses_unused_folder_and_preserves_existing_checkout():
    s = source()
    assert ':CHOOSE_NEW_DIRECTORY' in s
    assert 'if not exist "%TARGET%" goto CLONE_CORRECT_BRANCH' in s
    assert 'set "TARGET=%BASE%_%SUFFIX%"' in s
    assert 'if %SUFFIX% GTR 99' in s
    assert 'setlocal EnableExtensions DisableDelayedExpansion' in s


def test_launcher_calls_explicit_original_source_download_only_after_checkout():
    s = source()
    checkout = s.index('git -C "%TARGET%" rev-parse HEAD')
    run = s.index('powershell.exe -NoProfile -ExecutionPolicy Bypass -File')
    assert checkout < run
    assert '"scripts\\run_battery_v11_final_windows.ps1" -DownloadPublicOriginals' in s
    assert "This is NOT independent EV battery failure validation" in s
