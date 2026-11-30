# Isolated M15 live historical Paderborn acceptance.
[CmdletBinding()]
param([string]$Packages=(Join-Path $HOME "Downloads"), [switch]$Manual)
$ErrorActionPreference="Stop"
$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python=Join-Path $Root ".venv-iot/Scripts/python.exe"
$Registry=Get-Content (Join-Path $Root "components/research_packages.json") -Raw | ConvertFrom-Json
$Archive=Join-Path $Packages $Registry.packages.motor.file
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Missing .venv-iot; use the original documented setup." }
if (-not (Test-Path -LiteralPath $Archive -PathType Leaf)) { throw "Missing original Motor archive: $Archive" }
$Work=Join-Path $Root ("course-live-"+[Guid]::NewGuid().ToString("N").Substring(0,12))
$oldPythonPath=$env:PYTHONPATH
Push-Location $Root
try {
    $env:PYTHONPATH="$Root/src;$Root"
    & $Python -m pip install -r iot/requirements.txt
    if ($LASTEXITCODE -ne 0) { throw "Dependency setup failed." }
    docker compose -f iot/compose.yaml up -d
    if ($LASTEXITCODE -ne 0) { throw "Start Docker Desktop and retry." }
    Write-Host "Evidence directory: $Work"
    $options=@("--archive",$Archive,"--work-dir",$Work)
    if ($Manual) { $options += "--manual" }
    & $Python -m iot.course_acceptance @options
    if ($LASTEXITCODE -ne 0) { throw "M15 failed; inspect course-summary.json and logs in $Work" }
    $report=Get-Content (Join-Path $Work "course-summary.json") -Raw | ConvertFrom-Json
    if ($Manual) {
        if ($report.status -ne "manual_ready") { throw "Manual rehearsal not ready." }
        Write-Host "MANUAL READY (not browser acceptance)"
        Write-Host "Run ID: $($report.run_id)"
    } else {
        if ($report.status -ne "course_prefix_passed") { throw "No acceptance PASS." }
        Write-Host "COURSE PREFIX PASS (automated approval fixture, not human browser/classroom acceptance)"
    }
    Write-Host "Evidence: $(Join-Path $Work 'course-summary.json')"
} finally {
    $env:PYTHONPATH=$oldPythonPath
    Pop-Location
}
