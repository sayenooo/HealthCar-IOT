# Start the local HealthCar 3.0 cockpit from Windows PowerShell.
[CmdletBinding()]
param(
    [ValidateSet("simulation", "gateway")]
    [string]$Mode = "simulation",
    [ValidateRange(1, 65535)]
    [int]$Port = 8513,
    [string]$Python,
    [string]$Database,
    [string]$Profiles,
    [string]$ResearchDirectory,
    [switch]$EnableSettings,
    [switch]$NoBrowser
)
$ErrorActionPreference = "Stop"
if (-not $Python) {
    $Python = if (Get-Command py -ErrorAction SilentlyContinue) { "py" } else { "python" }
}
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$launch = @("-m", "iot.v3.launch", "--mode", $Mode, "--port", [string]$Port)
# Resolve paths against the caller's working directory before changing location.
if ($Database) { $launch += @("--db", $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Database)) }
if ($Profiles) { $launch += @("--profiles", $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Profiles)) }
if ($ResearchDirectory) { $launch += @("--research-dir", $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($ResearchDirectory)) }
if ($EnableSettings) { $launch += "--enable-settings" }
if ($NoBrowser) { $launch += "--no-browser" }
if ($Python -match '[/\\]') { $Python = (Resolve-Path -LiteralPath $Python).Path }
Push-Location $root
try {
    & $Python @launch
    if ($LASTEXITCODE -ne 0) { throw "HealthCar exited with code $LASTEXITCODE." }
} finally {
    Pop-Location
}
