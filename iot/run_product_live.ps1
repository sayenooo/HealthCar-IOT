# Launch the local gateway-only product. No synthetic feed, no research writes.
[CmdletBinding()]
param(
    [string]$Python = (Join-Path $HOME "Documents/HealthCar-IOT/.venv-iot/Scripts/python.exe"),
    [int]$Port = 8513,
    [string]$Database = (Join-Path $HOME ".healthcar/vehicle.sqlite3"),
    [string]$Profiles,
    [switch]$EnableSettings,
    [switch]$NoBrowser
)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Python environment not found: $Python" }
if ($Port -lt 1 -or $Port -gt 65535) { throw "Invalid port." }
if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) {
    throw "Port $Port occupied. Stop the previous bench using Ctrl+C or choose another port. Nothing was stopped."
}
$oldPilot = $env:HEALTHCAR_PILOT_TOKEN
$oldOperator = $env:HEALTHCAR_OPERATOR_TOKEN
$oldPath = $env:PYTHONPATH
Push-Location $Root
try {
    $env:PYTHONPATH = "$Root/src;$Root"
    if (-not $env:HEALTHCAR_PILOT_TOKEN) { $env:HEALTHCAR_PILOT_TOKEN = [Guid]::NewGuid().ToString("N") + [Guid]::NewGuid().ToString("N") }
    if ($env:HEALTHCAR_PILOT_TOKEN.Length -lt 24) { throw "Ingestion token must be at least 24 characters." }
    if ($EnableSettings) {
        if (-not $env:HEALTHCAR_OPERATOR_TOKEN -or $env:HEALTHCAR_OPERATOR_TOKEN.Length -lt 24 -or $env:HEALTHCAR_OPERATOR_TOKEN -eq $env:HEALTHCAR_PILOT_TOKEN) {
            throw "Set a separate private operator token before enabling settings."
        }
    } else { $env:HEALTHCAR_OPERATOR_TOKEN = "" }
    $launch = @("-m","iot.product_live","--port",[string]$Port,"--db",$Database)
    if ($Profiles) { $launch += @("--profiles",$Profiles) }
    if (-not $NoBrowser) { $launch += "--open-browser" }
    Write-Host "GATEWAY ONLY - no synthetic data is generated."
    Write-Host "Waiting for an authorized external exporter. No physical connection is implied."
    Write-Host "Ctrl+C stops this local server. Database is preserved."
    & $Python @launch
    if ($LASTEXITCODE -ne 0) { throw "Gateway server exited with code $LASTEXITCODE." }
} finally {
    $env:HEALTHCAR_PILOT_TOKEN = $oldPilot
    $env:HEALTHCAR_OPERATOR_TOKEN = $oldOperator
    $env:PYTHONPATH = $oldPath
    Pop-Location
}
