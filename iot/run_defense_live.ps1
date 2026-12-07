# Run the actual local historical MQTT course replay in HealthCar 3.0.
[CmdletBinding()]
param([string]$Packages=(Join-Path $HOME "Downloads"), [int]$Port=8514, [switch]$Manual)
$ErrorActionPreference="Stop"
$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python=Join-Path $Root ".venv-iot\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Missing .venv-iot. Prepare the original research environment as documented in iot/README.md."
}
$oldPythonPath=$env:PYTHONPATH
Push-Location $Root
try {
    $env:PYTHONPATH="$Root\src;$Root"
    docker compose -f iot/compose.yaml up -d
    if ($LASTEXITCODE -ne 0) { throw "Start Docker Desktop and retry." }
    $options=@("--packages",$Packages,"--port",$Port)
    if ($Manual) { $options += "--manual" }
    & $Python -m iot.defense_live @options
    if ($LASTEXITCODE -notin @(0,130)) { throw "Live demonstration did not complete; inspect the printed evidence directory." }
} finally {
    $env:PYTHONPATH=$oldPythonPath
    Pop-Location
}
