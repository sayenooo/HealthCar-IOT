# Real original NC2023 BRAND1 ONLY (1.19 GB) -> frozen development model candidate.
# This cannot certify external physical-EV fault detection or all three profiles.
[CmdletBinding()]
param(
  [string]$ArchivesDir = '',
  [switch]$PreflightOnly,
  [switch]$TestOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $repo

$originalPreflight = Join-Path $repo 'scripts\run_battery_v11_final_windows.ps1'
$builder = Join-Path $repo 'scripts\fit_battery_v11_brand1_public_only.py'
$tests = Join-Path $repo 'tests\test_fit_battery_v11_brand1_public_only.py'
foreach ($required in @($originalPreflight,$builder,$tests)) {
  if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
    throw 'Missing official PR33 source or brand1-only candidate files; incorrect checkout.'
  }
}

Write-Host '=== ORIGINAL BATTERY v11 PINNED PYTHON + FROZEN DATA PREFLIGHT ==='
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $originalPreflight -PreflightOnly
if ($LASTEXITCODE -ne 0) {
  throw 'Original frozen v11 source/Python preflight FAILED; no original archive download or model fitting.'
}

$legacy = Join-Path $env:LOCALAPPDATA 'HealthCar-g5-pinned-python312\Scripts\python.exe'
$isolated = Join-Path $env:LOCALAPPDATA 'HealthCar-battery-pinned-python312\Scripts\python.exe'
$probe = "from importlib import metadata as m; import sys; assert sys.version_info[:2]==(3,12); pins={'numpy':'2.3.5','pandas':'2.2.3','scipy':'1.17.0','scikit-learn':'1.8.0','joblib':'1.5.3'}; assert all(m.version(k)==v for k,v in pins.items())"
$python = $null
foreach ($candidate in @($legacy,$isolated)) {
  if (Test-Path -LiteralPath $candidate -PathType Leaf) {
    & $candidate -c $probe
    if ($LASTEXITCODE -eq 0) {
      $python = $candidate
      break
    }
  }
}
if ($null -eq $python) {
  throw 'Original preflight returned success but exact pinned Python 3.12 is unavailable.'
}

Write-Host '=== FROZEN ORIGINAL BRAND1-ONLY INNER-SELECTION PLAN ==='
& $python $builder --plan-only
if ($LASTEXITCODE -ne 0) {
  throw 'Original 100-EV brand1 source and frozen role/method selection do not match.'
}
if ($PreflightOnly) {
  Write-Host 'PRE-FLIGHT ONLY: No original publisher archive, model or external EV test evaluated.'
  return
}

Write-Host '=== BRAND1 ORIGINAL-SOURCE SOURCE-ONLY TESTS ==='
& $python -m pytest -q $tests
if ($LASTEXITCODE -ne 0) {
  throw 'Brand1-only source/guardrail tests failed; no model fitting.'
}
if ($TestOnly) {
  Write-Host 'SOURCE-ONLY TESTS COMPLETE: no actual model training or scientific EV PASS.'
  return
}

$docs = Join-Path $env:USERPROFILE 'Documents'
if (-not (Test-Path -LiteralPath $docs -PathType Container)) {
  throw 'Windows Documents directory does not exist.'
}
$download = ($ArchivesDir -eq '')
if ($download) {
  $raw = Join-Path $docs 'HealthCar_NC2023_brand1_public_original'
} else {
  $raw = (Resolve-Path -LiteralPath $ArchivesDir -ErrorAction Stop).Path
}
$rawPath = [System.IO.Path]::GetFullPath($raw).TrimEnd('\')
$docsPath = [System.IO.Path]::GetFullPath($docs).TrimEnd('\')
$outParent = $docs
if ($rawPath -ieq $docsPath) {
  $outParent = $env:USERPROFILE
}

$out = $null
foreach ($num in 1..99) {
  $candidate = Join-Path $outParent ('HealthCar_battery_v11_brand1_development_{0:D3}' -f $num)
  if (-not (Test-Path -LiteralPath $candidate)) {
    $out = $candidate
    break
  }
}
if ($null -eq $out) {
  throw 'No unused brand1 result directory number 1..99. Never overwrite older scientific evidence.'
}

Write-Host ('=== ORIGINAL 1.19 GB BRAND1-ONLY MODEL FIT: ' + $out + ' ===')
if ($download) {
  & $python $builder --raw-dir $raw --out $out --download-public-original
} else {
  & $python $builder --raw-dir $raw --out $out
}
if ($LASTEXITCODE -ne 0) {
  throw 'Original brand1 fitting/download BLOCKED. Partial bytes may exist. Do not consume partial output.'
}

Write-Host '=== BRAND1-ONLY SAVED MODEL BYTE/COHORT/ARCHIVE REATTESTATION ==='
& $python $builder --raw-dir $raw --out $out --verify-only
if ($LASTEXITCODE -ne 0) {
  throw 'Read-only model integrity attestation FAILED. Do not consume model.'
}
Write-Host ('BRAND1 ORIGINAL-SOURCE DEVELOPMENT MODEL VERIFIED (NOT EXTERNAL EV VALIDATION): ' + $out)
Write-Host 'Full three-profile raw fit and independent fault-labelled EV evaluation remain OPEN.'
