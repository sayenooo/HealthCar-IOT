# HealthCar G5/G6 Windows recovery launcher: historical read-only diagnosis,
# source-byte audit, fresh original G5 runs and strict two-run acceptance.
# It never repairs previous runs, alters original ZIP files, or merges PRs.
[CmdletBinding()]
param(
    [string]$PackagesDir = (Join-Path $env:USERPROFILE 'Documents\HealthCar_original_zips'),
    [string]$OldOutputRoot = (Join-Path $env:USERPROFILE 'Documents\HealthCar_g5_two_runs_007'),
    [ValidateRange(1,1800)][int]$Timeout = 1800,
    [switch]$DiagnoseOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'

$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $repo
$python = Join-Path $env:LOCALAPPDATA 'HealthCar-g5-pinned-python312\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    throw 'Pinned Python 3.12 is missing. This wrapper does not install another Python version.'
}
if (-not (Test-Path -LiteralPath $PackagesDir -PathType Container)) {
    throw 'The directory containing five original ZIP files is missing.'
}
$source = (Resolve-Path -LiteralPath $PackagesDir).Path
$old = $OldOutputRoot
$diagnostic = Join-Path $repo 'scripts\diagnose_g5_windows.py'
$contentDiagnostic = Join-Path $repo 'scripts\diagnose_g5_reference_content.py'
$audit = Join-Path $repo 'scripts\audit_g5_archive_anchors.py'
$canonical = Join-Path $repo 'scripts\run_g5_g6_windows.ps1'
foreach ($required in @($diagnostic, $contentDiagnostic, $audit, $canonical)) {
    if (-not (Test-Path -LiteralPath $required -PathType Leaf)) {
        throw 'Missing repository script; checkout the combined-fixes PR branch before continuing.'
    }
}

if (Test-Path -LiteralPath $old -PathType Container) {
    Write-Host '=== READ-ONLY HISTORICAL G5 DIAGNOSTIC ==='
    & $python $diagnostic --output-root $old --packages-dir $source
    if ($LASTEXITCODE -ne 0) {
        Write-Warning 'Historical diagnostic failed. Old output remains untouched; no acceptance is inferred.'
    }
    Write-Host '=== READ-ONLY CHARGING CONTENT DIFFERENCE (NO MODELS) ==='
    & $python $contentDiagnostic --output-root $old --packages-dir $source
    if ($LASTEXITCODE -ne 0) {
        Write-Warning 'Charging content diagnostic failed. No source/output bytes were changed.'
    }
} else {
    Write-Host 'Previous _007 run not found; skipping historical read-only diagnostic.'
}
if ($DiagnoseOnly) {
    Write-Host 'Diagnosis only: no new original-model run attempted.'
    return
}

Write-Host '=== ORIGINAL FIVE ZIP + ALL JSONL ANCHORS (NO MODELS) ==='
& $python $audit --packages-dir $source --full-jsonl
if ($LASTEXITCODE -ne 0) {
    throw 'Original ZIP / frozen reference audit failed; no original models run.'
}

# Never overwrite a previous run. Keep outputs outside repository and ZIP roots.
$documents = Join-Path $env:USERPROFILE 'Documents'
if (-not (Test-Path -LiteralPath $documents -PathType Container)) {
    throw 'Expected Documents directory not found.'
}
$nextOutput = $null
foreach ($number in 8..99) {
    $candidate = Join-Path $documents ('HealthCar_g5_two_runs_{0:D3}' -f $number)
    if (-not (Test-Path -LiteralPath $candidate)) {
        $nextOutput = $candidate
        break
    }
}
if ($null -eq $nextOutput) {
    throw 'No free G5 output folder (_008 ... _099); no original models run.'
}
Write-Host ('=== NEW FULL PINNED G5/G6 RUN: ' + $nextOutput + ' ===')
try {
    & $canonical -PackagesDir $source -OutputRoot $nextOutput -Timeout $Timeout
} catch {
    Write-Warning 'Canonical run failed. Collecting read-only diagnostics for the fresh output.'
    if (Test-Path -LiteralPath $nextOutput -PathType Container) {
        & $python $diagnostic --output-root $nextOutput --packages-dir $source
        & $python $contentDiagnostic --output-root $nextOutput --packages-dir $source
    }
    throw
}

# A successful PowerShell exit alone is not enough: verify acceptance artifact.
$finalPath = Join-Path $nextOutput 'two_run_summary.json'
if (-not (Test-Path -LiteralPath $finalPath -PathType Leaf)) {
    throw 'Missing two_run_summary.json. DO NOT report G5/G6 PASS.'
}
$summary = Get-Content -LiteralPath $finalPath -Encoding UTF8 -Raw | ConvertFrom-Json
if ($summary.status -ne 'matched' -or $summary.runs_completed -ne 2 -or
        $summary.do_not_consume -ne $false -or $summary.scoped_g6_reproducibility -ne $true) {
    throw 'Incomplete G5/G6 acceptance. Inspect logs; DO NOT report PASS.'
}
Write-Host ('SCOPED G5/G6 REPRODUCIBILITY MATCHED: ' + $finalPath)
Write-Host 'This is engineering reproducibility, NOT independent physical-EV failure validation.'
