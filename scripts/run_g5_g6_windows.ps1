# Run the strict G5/G6 original-source verifier on a Windows computer.
# Does not upload source archives or model artifacts anywhere.
# Installs only publicly distributed Python wheels from requirements-integration.txt.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$PackagesDir,
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [ValidateRange(1,1800)][int]$Timeout = 1800,
    [switch]$PreflightOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"
$env:PYTHONDONTWRITEBYTECODE = "1"

$repo = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
# The local pytest gate must run from the repository root regardless of the
# terminal directory used to launch this script.
Set-Location -LiteralPath $repo
$requirements = Join-Path $repo "requirements-integration.txt"
$preflight = Join-Path $repo "scripts/preflight_g5_environment.py"
$twoRuns = Join-Path $repo "scripts/run_g5_two_replays.py"
if (-not (Test-Path -LiteralPath $requirements -PathType Leaf)) {
    throw "Missing pinned requirements-integration.txt in repository."
}
if (-not (Test-Path -LiteralPath $PackagesDir -PathType Container)) {
    throw "Original ZIP directory not found. Keep private packages locally."
}
if (Test-Path -LiteralPath $OutputRoot) {
    throw "OutputRoot already exists. Choose a fresh output directory."
}
$resolvedSource = (Resolve-Path -LiteralPath $PackagesDir).Path

# Reuse the existing approved Python 3.12 environment when it is present.
# py.exe is needed only to create a missing environment: the Windows launcher
# may have no registered 3.12 installation even when the pinned venv works.
# Preflight below still checks exact interpreter, dependencies and five ZIP SHAs.
$venv = Join-Path $env:LOCALAPPDATA "HealthCar-g5-pinned-python312"
$python = Join-Path $venv "Scripts/python.exe"
if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
    $pyLauncher = Get-Command "py.exe" -ErrorAction SilentlyContinue
    if ($null -eq $pyLauncher) {
        throw "Pinned Python 3.12 venv missing and py.exe unavailable. Install Python 3.12 to create the pinned environment."
    }
    & $pyLauncher.Source -3.12 -c "import sys; assert sys.version_info[:2] == (3,12)"
    if ($LASTEXITCODE -ne 0) {
        throw "Pinned Python 3.12 venv missing; registered Python 3.12 required to create it."
    }
    & $pyLauncher.Source -3.12 -m venv $venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create Python 3.12 virtual environment." }
}
& $python -c "import sys; assert sys.version_info[:2] == (3,12)"
if ($LASTEXITCODE -ne 0) { throw "Existing HealthCar venv is not Python 3.12; stop." }

& $python -m pip install --requirement $requirements
if ($LASTEXITCODE -ne 0) {
    throw "Pinned dependencies could not be installed. Check access to PyPI; do not bypass with arbitrary versions."
}
Write-Host "Preflight: five original ZIP hashes, interpreter, pinned libraries..."
& $python $preflight --packages-dir $resolvedSource
if ($LASTEXITCODE -ne 0) {
    throw "Canonical original-source preflight BLOCKED. No model execution attempted."
}
if ($PreflightOnly) {
    Write-Host "PASS: Python 3.12, pinned libraries, and five original archive SHA-256 hashes."
    Write-Host "No tests or frozen models have executed; full G5/G6 is still OPEN."
    return
}

# GitHub-hosted Actions are currently failing before runner assignment.
# Reproduce the same repository-wide source-only pytest gate locally instead.
Write-Host "Running local research pytest gate before any original model execution..."
& $python -m pytest -q
if ($LASTEXITCODE -ne 0) {
    throw "Local source-only pytest gate FAILED. Do not start original model replay."
}
Write-Host "Local source-only pytest gate PASS (not a GitHub Actions CI result)."

Write-Host "Starting two independent full five-source G5 runs."
& $python $twoRuns --packages-dir $resolvedSource --output-root $OutputRoot --timeout $Timeout
if ($LASTEXITCODE -ne 0) {
    throw "Full G5/G6 original-source verification failed. Inspect the local output directory; DO NOT report 12/12 PASS."
}
Write-Host "Two full original-source run outputs matched; see local two_run_summary.json."
Write-Host "Research-only evidence: NOT physical EV fault validation or live deployment."
