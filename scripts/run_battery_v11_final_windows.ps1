# Safe Windows Python 3.12 launcher for source-separated Battery v11 final-development candidates.
# Original NC2023 archives and generated model binaries never leave the computer.
# Never modifies the historical v11 experiment or the old G5/G6 outputs.
[CmdletBinding()]
param(
    [string]$ArchivesDir = '',
    [switch]$DownloadPublicOriginals,
    [switch]$PreflightOnly,
    [switch]$TestOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'

$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $repo

# Prefer an already valid historical G5 venv READ-ONLY: the user's
# Python 3.12 launcher may be unregistered even while that venv works.
# Never pip-install or modify the historical environment.
$check = "from importlib import metadata as m; import sys; assert sys.version_info[:2] == (3,12); exp={'numpy':'2.3.5','pandas':'2.2.3','scikit-learn':'1.8.0','scipy':'1.17.0','joblib':'1.5.3'}; assert all(m.version(k)==v for k,v in exp.items()); import pytest"
$legacyPython = Join-Path $env:LOCALAPPDATA 'HealthCar-g5-pinned-python312\Scripts\python.exe'
$legacyVerified = $false
if (Test-Path -LiteralPath $legacyPython -PathType Leaf) {
    & $legacyPython -c $check
    if ($LASTEXITCODE -eq 0) {
        $python = $legacyPython
        $legacyVerified = $true
        Write-Host 'PASS: reusing existing SHA-pinned G5 Python 3.12 venv READ-ONLY (no changes).'
    } else {
        Write-Host 'Historical G5 venv failed exact Battery pins; leaving it untouched.'
    }
}
if (-not $legacyVerified) {
# Dedicated fallback: Python 3.12 itself must be installed. Do not silently
# switch to 3.13 or alter the historical G5 environment.
$venv = Join-Path $env:LOCALAPPDATA 'HealthCar-battery-pinned-python312'
$python = Join-Path $venv 'Scripts\python.exe'
$requirements = Join-Path $repo 'components\battery\ev_validation\requirements.txt'
if (-not (Test-Path -LiteralPath $requirements -PathType Leaf)) {
    throw 'Original pinned Battery research requirements missing.'
}
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    $launcher = Get-Command 'py.exe' -ErrorAction SilentlyContinue
    $candidate = Get-Command 'python.exe' -ErrorAction SilentlyContinue
    $useLauncher = $false
    if ($null -ne $launcher) {
        & $launcher.Source -3.12 -c "import sys; assert sys.version_info[:2] == (3,12)"
        if ($LASTEXITCODE -eq 0) { $useLauncher = $true }
    }
    if (-not $useLauncher -and $null -ne $candidate) {
        & $candidate.Source -c "import sys; assert sys.version_info[:2] == (3,12)"
        if ($LASTEXITCODE -ne 0) { $candidate = $null }
    }
    if ($useLauncher) {
        Write-Host 'Creating isolated pinned Battery Python 3.12 environment...'
        & $launcher.Source -3.12 -m venv $venv
    } elseif ($null -ne $candidate) {
        Write-Host 'Creating isolated pinned Battery Python 3.12 environment...'
        & $candidate.Source -m venv $venv
    } else {
        throw 'Python 3.12 is not installed/registered. Install official Python 3.12 with pip; no research model execution attempted.'
    }
    if ($LASTEXITCODE -ne 0) { throw 'Could not create isolated Battery Python 3.12 environment.' }
}
& $python -c "import sys; assert sys.version_info[:2] == (3,12)"
if ($LASTEXITCODE -ne 0) {
    throw 'Battery venv interpreter is not Python 3.12; no model execution.'
}
# Check exact original dependency pins. Installing requirements is limited to
# the isolated Battery venv and never upgrades/modifies the existing G5 env.
& $python -c $check
if ($LASTEXITCODE -ne 0) {
    Write-Host 'Installing the exact original Battery dependency pins into the isolated venv...'
    & $python -m pip install --disable-pip-version-check -r $requirements 'pytest>=7,<10'
    if ($LASTEXITCODE -ne 0) { throw 'Pinned Battery dependency installation failed; models not run.' }
    & $python -c $check
    if ($LASTEXITCODE -ne 0) { throw 'Exact pinned Battery packages unavailable after install; models not run.' }
}
Write-Host 'PASS: isolated Python 3.12 and original exact Battery package pins.'
} # end dedicated fallback; no modifications were made to the historical G5 venv

$fit = Join-Path $repo 'scripts\fit_battery_v11_final_development.py'
$verify = Join-Path $repo 'scripts\verify_battery_v11_final_candidate.py'
$testFit = Join-Path $repo 'tests\test_fit_battery_v11_final_development.py'
$testVerify = Join-Path $repo 'tests\test_verify_battery_v11_final_candidate.py'
$testScore = Join-Path $repo 'tests\test_score_battery_v11_candidate.py'
$testFrozen324 = Join-Path $repo 'tests\test_frozen_324_extractor.py'
$fetchPublic = Join-Path $repo 'scripts\fetch_battery_nc2023_originals.py'
$testFetchPublic = Join-Path $repo 'tests\test_fetch_battery_nc2023_originals.py'
$testBootstrap = Join-Path $repo 'tests\test_bootstrap_battery_v11_windows_source.py'
$bootstrap = Join-Path $repo 'scripts\bootstrap_battery_v11_from_any_folder.cmd'
$smoke = Join-Path $repo 'scripts\smoke_battery_v11_saved_candidates.py'
$testSmoke = Join-Path $repo 'tests\test_smoke_battery_v11_saved_candidates.py'
$testCaoZip = Join-Path $repo 'tests\test_inspect_cao_gis_archive.py'
$caoInventory = Join-Path $repo 'scripts\inspect_cao_gis_archive.py'
$readiness = Join-Path $repo 'scripts\audit_battery_v11_scientific_readiness.py'
$testReadiness = Join-Path $repo 'tests\test_audit_battery_v11_scientific_readiness.py'
$abEvidenceAudit = Join-Path $repo 'scripts\audit_healthcar_battery_ab_scope.py'
$testABEvidence = Join-Path $repo 'tests\test_audit_healthcar_battery_ab_scope.py'
$nasaAudit = Join-Path $repo 'scripts\audit_battery_nasa_processed_series.py'
$testNasaAudit = Join-Path $repo 'tests\test_audit_battery_nasa_processed_series.py'
$nasaCapacity = Join-Path $repo 'components\battery\data\processed\nasa_capacity.csv'
$featureAudit = Join-Path $repo 'scripts\audit_battery_v11_frozen_feature_tables.py'
$testFeatureAudit = Join-Path $repo 'tests\test_audit_battery_v11_frozen_feature_tables.py'
$roleAudit = Join-Path $repo 'scripts\audit_battery_v11_frozen_calibration_roles.py'
$testRoleAudit = Join-Path $repo 'tests\test_audit_battery_v11_frozen_calibration_roles.py'
foreach ($required in @($fit,$verify,$testFit,$testVerify,$testScore,$testFrozen324,$fetchPublic,$testFetchPublic,$testBootstrap,$bootstrap,$smoke,$testSmoke,$testCaoZip,$caoInventory,$readiness,$testReadiness,$abEvidenceAudit,$testABEvidence,$nasaAudit,$testNasaAudit,$nasaCapacity,$featureAudit,$testFeatureAudit,$roleAudit,$testRoleAudit)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw 'PR #33 fit/verify scripts not present in this checkout.'
    }
}

Write-Host '=== BATTERY A/B SAVED EVIDENCE SCOPE (NOT EV ACCEPTANCE) ==='
& $python $abEvidenceAudit --repo $repo
if ($LASTEXITCODE -ne 0) {
    throw 'Saved Battery A/B evidence mismatch; do not interpret an incomplete receipt as an accepted EV capability.'
}
Write-Host '=== NASA SECONDARY CAPACITY SOURCE SHA + 636-ROW SCIENTIFIC DOMAIN AUDIT ==='
& $python $nasaAudit --csv $nasaCapacity
if ($LASTEXITCODE -ne 0) {
    throw 'NASA processed laboratory capacity source differs from pinned schema/bytes; no EV acceptance claimed.'
}
Write-Host '=== SHA-PINNED 347 EV x 324 FROZEN FEATURES DATA QUALITY (NOT EV ACCEPTANCE) ==='
& $python $featureAudit --repo $repo
if ($LASTEXITCODE -ne 0) {
    throw 'Frozen 347-EV feature table identity/schema check FAILED; do not fit a candidate.'
}
Write-Host '=== FROZEN SEED NORMAL-ONLY CALIBRATION COHORT REPRODUCTION (NO MODELS) ==='
& $python $roleAudit --repo $repo
if ($LASTEXITCODE -ne 0) {
    throw 'Frozen seed would not generate expected original normal-calibration EVs; no model fit attempted.'
}
Write-Host '=== ORIGINAL V11 DEVELOPMENT EVIDENCE / INNER CHOICES ==='
& $python $fit --plan-only
if ($LASTEXITCODE -ne 0) {
    throw 'Frozen development evidence preflight FAILED; no model run attempted.'
}
Write-Host '=== ORIGINAL V11 PRIMARY DEVELOPMENT GATE AUDIT (NOT INDEPENDENT TEST) ==='
& $python $readiness --repo $repo
if ($LASTEXITCODE -ne 0) {
    throw 'Original SHA-attested source development audit invalid; no model run attempted.'
}
if ($PreflightOnly) {
    Write-Host 'Plan only: no model fitting, no external EV scores, no new outputs.'
    return
}

Write-Host '=== LOCAL SOURCE-ONLY TESTS (NOT GITHUB CI) ==='
& $python -m pytest -q $testFit $testVerify $testScore $testFrozen324 $testFetchPublic $testBootstrap $testSmoke $testCaoZip $testReadiness $testABEvidence $testNasaAudit $testFeatureAudit $testRoleAudit
if ($LASTEXITCODE -ne 0) {
    throw 'New Battery v11 source-only tests FAILED; no model fitting attempted.'
}
if ($TestOnly) {
    Write-Host 'Tests completed. No new trained model files and no EV validation PASS.'
    return
}

# Search bounded default locations only. Never guess a directory merely
# because it contains a similarly named 5-source G5/G6 package ZIP.
$requiredNames = @('battery_brand1.tar.gz','battery_brand2.tar.gz','battery_brand3.tar.gz')
if ($ArchivesDir -ne '') {
    $candidates = @($ArchivesDir)
} else {
    $docs = Join-Path $env:USERPROFILE 'Documents'
    $downloads = Join-Path $env:USERPROFILE 'Downloads'
    $candidates = @(
        (Join-Path $docs 'NC2023_original_archives'),
        (Join-Path $docs 'HealthCar_original_zips'),
        (Join-Path $docs 'HealthCar_battery_originals'),
        $downloads,
        $docs
    )
}
$found = $null
if ($DownloadPublicOriginals) {
    if ($ArchivesDir -ne '') {
        throw 'Use only one original-source option: -ArchivesDir OR -DownloadPublicOriginals.'
    }
    $publicDestination = Join-Path $env:USERPROFILE 'Documents\HealthCar_NC2023_public_originals'
    Write-Host ('=== PUBLIC FIGSHARE SOURCE DOWNLOAD + FROZEN MD5: ' + $publicDestination + ' ===')
    & $python $fetchPublic --dest $publicDestination
    if ($LASTEXITCODE -ne 0) {
        throw 'Original NC2023 Figshare archive download or hash audit FAILED; no model fit.'
    }
    $found = (Resolve-Path -LiteralPath $publicDestination).Path
}
foreach ($candidate in $candidates) {
    if ($null -ne $found) { break }
    if (-not (Test-Path -LiteralPath $candidate -PathType Container)) {
        continue
    }
    $all = $true
    foreach ($name in $requiredNames) {
        if (-not (Test-Path -LiteralPath (Join-Path $candidate $name) -PathType Leaf)) {
            $all = $false; break
        }
    }
    if ($all) {
        $found = (Resolve-Path -LiteralPath $candidate).Path
        break
    }
}
if ($null -eq $found) {
    throw 'Original three NC2023 battery_brand*.tar.gz archives were not found in bounded directories. No model fitting attempted. Provide -ArchivesDir with the EXACT directory containing all three archives.'
}

# All original archive sizes/hash digests are verified by the Python builder
# before the output directory is created. Prevent accidental overwrite.
$docs = Join-Path $env:USERPROFILE 'Documents'
if (-not (Test-Path -LiteralPath $docs -PathType Container)) {
    throw 'Windows Documents directory missing. No model fitting attempted.'
}
# If all three archives are directly under Documents, a Documents output
# would be *inside* the source tree. Keep the output a sibling instead.
$outputParent = $docs
if ($found -ieq $docs) {
    $outputParent = $env:USERPROFILE
}
$out = $null
foreach ($n in 1..99) {
    $name = ('HealthCar_battery_v11_final_candidate_{0:D3}' -f $n)
    $attempt = Join-Path $outputParent $name
    if (-not (Test-Path -LiteralPath $attempt)) {
        $out = $attempt
        break
    }
}
if ($null -eq $out) {
    throw 'No unused new candidate folder available. No model fitting attempted.'
}
Write-Host ('=== SOURCE-SCOPED DEVELOPMENT CANDIDATE FIT: ' + $out + ' ===')
& $python $fit --raw-dir $found --out $out
if ($LASTEXITCODE -ne 0) {
    throw 'Fit BLOCKED. Partial output may exist; do not consume it and never overwrite it.'
}
$receipt = Join-Path $out 'manifest.json'
if (-not (Test-Path -LiteralPath $receipt -PathType Leaf)) {
    throw 'No complete development candidate manifest, even though Python returned success.'
}
Write-Host '=== INDEPENDENT READ-ONLY MODEL AND ORIGINAL ARCHIVE SHA VERIFICATION ==='
& $python $verify --out $out --raw-dir $found
if ($LASTEXITCODE -ne 0) {
    throw 'Post-fit saved artifact verification FAILED; no verified candidate reported.'
}
Write-Host '=== INDEPENDENT FROZEN-ROLE ATTESTATION OF EXACT SAVED FIT/CALIBRATION VEHICLES ==='
& $python $roleAudit --repo $repo --manifest $receipt
if ($LASTEXITCODE -ne 0) {
    throw 'Saved model cohort manifest disagrees with original frozen deterministic calibration roles; do not unpickle model.'
}
Write-Host '=== POST-FIT TRUSTED-LOCAL JOBLIB INFERENCE SMOKE (KNOWN DEVELOPMENT EVs ONLY) ==='
# This is safe only for models fitted in this same local run. The previous
# independent byte-only attestor MUST succeed before any joblib unpickling.
& $python $smoke --out $out --allow-trusted-local-joblib
if ($LASTEXITCODE -ne 0) {
    throw 'Saved-model execution smoke FAILED. Development candidate not confirmed executable; never report EV PASS.'
}
$smokeReceipt = Join-Path $out 'postfit_scoring_smoke.json'
if (-not (Test-Path -LiteralPath $smokeReceipt -PathType Leaf)) {
    throw 'No post-fit score-execution receipt. Do not report complete development candidate.'
}
Write-Host ('VERIFIED RESEARCH-ONLY DEVELOPMENT CANDIDATES + EXECUTION SMOKE: ' + $out)
Write-Host 'Not external independent EV fault validation, not G5/G6 full acceptance, not production.'
