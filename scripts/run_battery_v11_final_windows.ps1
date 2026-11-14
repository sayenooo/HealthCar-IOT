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

$python = Join-Path $env:LOCALAPPDATA 'HealthCar-g5-pinned-python312\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Pinned Python 3.12 environment not found. No model run attempted.'
}
& $python -c "import sys; assert sys.version_info[:2] == (3,12)"
if ($LASTEXITCODE -ne 0) {
    throw 'Existing pinned Python interpreter is not 3.12. No model run attempted.'
}
& $python -c "import numpy,pandas,scipy,sklearn,joblib,pytest; print('Pinned environment import PASS')"
if ($LASTEXITCODE -ne 0) {
    throw 'A required pinned package is unavailable. Do not install arbitrary versions.'
}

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
foreach ($required in @($fit,$verify,$testFit,$testVerify,$testScore,$testFrozen324,$fetchPublic,$testFetchPublic,$testBootstrap,$bootstrap)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw 'PR #33 fit/verify scripts not present in this checkout.'
    }
}

Write-Host '=== ORIGINAL V11 DEVELOPMENT EVIDENCE / INNER CHOICES ==='
& $python $fit --plan-only
if ($LASTEXITCODE -ne 0) {
    throw 'Frozen development evidence preflight FAILED; no model run attempted.'
}
if ($PreflightOnly) {
    Write-Host 'Plan only: no model fitting, no external EV scores, no new outputs.'
    return
}

Write-Host '=== LOCAL SOURCE-ONLY TESTS (NOT GITHUB CI) ==='
& $python -m pytest -q $testFit $testVerify $testScore $testFrozen324 $testFetchPublic $testBootstrap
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
Write-Host ('VERIFIED RESEARCH-ONLY DEVELOPMENT CANDIDATES: ' + $out)
Write-Host 'Not external independent EV fault validation, not G5/G6 full acceptance, not production.'
