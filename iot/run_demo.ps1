# Run a separate, bounded historical-measurement MQTT demonstration.
[CmdletBinding()]
param([string]$Packages=(Join-Path $HOME "Downloads"))
$ErrorActionPreference="Stop"
$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python=Join-Path $Root ".venv-iot\Scripts\python.exe"
$Registry=Get-Content (Join-Path $Root "components\research_packages.json") -Raw | ConvertFrom-Json
$Archive=Join-Path $Packages $Registry.packages.motor.file
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Missing .venv-iot; use the documented setup first." }
if (-not (Test-Path -LiteralPath $Archive -PathType Leaf)) { throw "Missing original Motor archive: $Archive" }
$Work=Join-Path $Root ("demo-paderborn-"+[Guid]::NewGuid().ToString("N").Substring(0,12))
$oldPythonPath=$env:PYTHONPATH
Push-Location $Root
try {
    $env:PYTHONPATH="$Root\src;$Root"
    docker compose -f iot/compose.yaml up -d
    if ($LASTEXITCODE -ne 0) { throw "Start Docker Desktop and retry." }
    Write-Host "Fresh historical MQTT replay: Paderborn, 30 measurements"
    Write-Host "Separate demo directory: $Work"
    & $Python -m iot.validate_inference --source paderborn --archive $Archive --work-dir $Work --limit 30 --timeout 180
    if ($LASTEXITCODE -ne 0) { throw "Demo failed; inspect logs in $Work" }
    $report=Get-Content (Join-Path $Work "summary.json") -Raw | ConvertFrom-Json
    if ($report.status -ne "prefix_passed" -or $report.received -ne 30 -or $report.results -ne 30 -or $report.available -ne 30 -or $report.reference_matches -ne 30 -or $report.notifications -ne 2 -or $report.restart_parity -ne $true) {
        throw "Unexpected demo coverage. Inspect summary.json; do not claim PASS."
    }
    Write-Host "DEMO PREFIX PASS: 30 measurements, 30 results, 30 reference matches, 2 model notifications, restart parity."
    Write-Host "Demo SQLite: $(Join-Path $Work 'iot.sqlite3')"
    Write-Host "Original validation-full-v1 remains untouched."
} finally {
    $env:PYTHONPATH=$oldPythonPath
    Pop-Location
}
