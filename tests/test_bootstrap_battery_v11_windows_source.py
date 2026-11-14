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



def test_battery_runner_bootstraps_separate_python312_without_touching_g5():
    runner = (ROOT / "scripts/run_battery_v11_final_windows.ps1").read_text(
        encoding="utf-8")
    assert "HealthCar-battery-pinned-python312" in runner
    assert "HealthCar-g5-pinned-python312" in runner
    assert "$legacyVerified = $false" in runner
    assert "$python = $legacyPython" in runner
    assert "no modifications were made to the historical G5 venv" in runner
    assert runner.index("$legacyPython =") < runner.index("$venv =")
    assert "components\\battery\\ev_validation\\requirements.txt" in runner
    assert "& $python -m pip install --disable-pip-version-check -r $requirements" in runner
    assert "py.exe" in runner
    assert "venv $venv" in runner
    assert "Python 3.12 is not installed/registered" in runner


def test_original_software_pin_gate_precedes_original_model_run():
    runner = (ROOT / "scripts/run_battery_v11_final_windows.ps1").read_text(
        encoding="utf-8")
    pin_gate = runner.index("exp={'numpy':'2.3.5'")
    frozen = runner.index("& $python $fit --plan-only")
    tests = runner.index("& $python -m pytest -q")
    train = runner.index("& $python $fit --raw-dir $found --out $out")
    assert pin_gate < frozen < tests < train
    assert "'scikit-learn':'1.8.0'" in runner
    assert "'scipy':'1.17.0'" in runner
    assert "'joblib':'1.5.3'" in runner



def test_existing_g5_venv_is_reattested_and_never_auto_upgraded():
    runner = (ROOT / "scripts/run_battery_v11_final_windows.ps1").read_text(
        encoding="utf-8")
    legacy = runner.index("$legacyPython =")
    probe = runner.index("& $legacyPython -c $check")
    reuse = runner.index("$python = $legacyPython")
    fallback = runner.index("if (-not $legacyVerified) {")
    installer = runner.index("& $python -m pip install --disable-pip-version-check")
    assert legacy < probe < reuse < fallback < installer
    assert "leaving it untouched" in runner
    assert "READ-ONLY" in runner


def test_saved_joblib_execution_requires_prior_independent_sha_attestation():
    runner=(ROOT/"scripts/run_battery_v11_final_windows.ps1").read_text(
        encoding="utf-8")
    verify_at=runner.index("& $python $verify --out $out --raw-dir $found")
    success_gate=runner.index("if ($LASTEXITCODE -ne 0) {",verify_at)
    smoke_at=runner.index("& $python $smoke --out $out --allow-trusted-local-joblib")
    need_receipt=runner.index("$smokeReceipt = Join-Path $out 'postfit_scoring_smoke.json'")
    assert verify_at < success_gate < smoke_at < need_receipt
    assert "$testSmoke" in runner
    assert "$testVerify" in runner
    assert "physical EV" not in runner or "not" in runner


def test_clean_existing_pr33_checkout_fast_forwards_instead_of_recloning():
    s=source()
    start=s.index(":REUSE_OR_NEW")
    reuse=s.index("git -C \"%BASE%\" fetch --no-tags origin \"%BRANCH%\"")
    merge=s.index("git -C \"%BASE%\" merge --ff-only FETCH_HEAD")
    jump=s.index("goto VERIFY_CHECKOUT",merge)
    fresh=s.index(":CHOOSE_NEW_DIRECTORY",jump)
    assert start < reuse < merge < jump < fresh
    assert 'set "TARGET=%BASE%"' in s[merge:fresh]
    # No destructive recovery to force an incompatible checkout to match.
    commands=[line.strip().lower() for line in s.splitlines()
              if not line.strip().lower().startswith("rem ")]
    assert not any(line.startswith("git reset ") for line in commands)
    assert not any(line.startswith("git clean ") for line in commands)
    assert not any(line.startswith("git checkout -f") for line in commands)


def test_reuse_requires_exact_origin_branch_and_zero_uncommitted_files():
    s=source()
    origin=s.index("remote get-url origin")
    origin_gate=s.index('if /I not "%CHECKED_REMOTE%"=="%REPOSITORY%"')
    branch=s.index("branch --show-current",origin)
    branch_gate=s.index('if /I not "%CHECKED_BRANCH%"=="%BRANCH%"',origin)
    dirty=s.index("status --porcelain --untracked-files=all")
    dirty_gate=s.index("if defined DIRTY_WORKTREE goto CHOOSE_NEW_DIRECTORY")
    fetch=s.index('fetch --no-tags origin "%BRANCH%"')
    assert origin < origin_gate < branch < branch_gate < dirty < dirty_gate < fetch
    assert s.count(":VERIFY_CHECKOUT")==1
    assert s.index(":VERIFY_CHECKOUT")<s.index('if not exist "%TARGET%\\scripts\\run_battery_v11_final_windows.ps1"')


def test_failed_existing_checkout_refresh_does_not_fall_back_to_destructive_reset():
    s=source()
    fetch=s.index('fetch --no-tags origin "%BRANCH%"')
    merge=s.index('merge --ff-only FETCH_HEAD')
    region=s[fetch:s.index(":CHOOSE_NEW_DIRECTORY",merge)]
    assert "[BLOCKED] Failed to update existing checkout" in region
    assert "[BLOCKED] The existing checkout cannot be fast-forwarded" in region
    assert region.count("goto STOP_ERROR")>=2
    assert "No Battery model training has started" in s


def test_scientific_readiness_gate_runs_before_real_archive_work():
    runner=(ROOT/'scripts/run_battery_v11_final_windows.ps1').read_text(
        encoding='utf-8')
    audit=runner.index('& $python $readiness --repo $repo')
    tests=runner.index('& $python -m pytest -q')
    source=runner.index('& $python $fetchPublic --dest $publicDestination')
    training=runner.index('& $python $fit --raw-dir $found --out $out')
    assert audit < tests < source < training
    assert "$testReadiness" in runner
    assert "Original SHA-attested source development audit invalid" in runner
