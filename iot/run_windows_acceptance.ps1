# Run from any directory. The script never checks out a branch or changes research data.
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Packages,
    [ValidateSet("Preflight","Prefix","Full")][string]$Mode="Prefix",
    [string]$WorkDir=""
)
$ErrorActionPreference="Stop"
$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Packages=(Resolve-Path -LiteralPath $Packages).Path
if (-not (Test-Path -LiteralPath $Packages -PathType Container)) { throw "Packages must be a directory." }
Push-Location $Root
try {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Install Git first." }
    $dirty=git status --porcelain --untracked-files=no
    if ($LASTEXITCODE -ne 0 -or $dirty) { throw "Clean tracked checkout required. Commit or stash your own changes first." }
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) { throw "Install Python 3.12 with the Windows py launcher." }
    py -3.12 -c "import sys;print(sys.version)"
    if ($LASTEXITCODE -ne 0) { throw "Python 3.12 unavailable." }
    if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Install and start Docker Desktop." }
    docker info --format "{{.ServerVersion}}"
    if ($LASTEXITCODE -ne 0) { throw "Docker engine is not running. Start Docker Desktop." }
    $Venv=Join-Path $Root ".venv-iot"
    $Python=Join-Path $Venv "Scripts\python.exe"
    if (-not (Test-Path -LiteralPath $Python)) {
        py -3.12 -m venv $Venv
        if ($LASTEXITCODE -ne 0) { throw "Virtual environment creation failed." }
    }
    & $Python -m pip install -r iot/requirements.txt -r requirements-integration.txt
    if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed. Inspect pip output." }
    $env:PYTHONPATH="$Root\src;$Root"
    docker compose -f iot/compose.yaml up -d
    if ($LASTEXITCODE -ne 0) { throw "Mosquitto startup failed." }
    if (-not $WorkDir) { $WorkDir=Join-Path $Root ("validation-"+$Mode.ToLower()+"-"+(Get-Date -Format "yyyyMMdd-HHmmss")) }
    $options=@()
    if ($Mode -eq "Prefix") { $options+= "--prefix" }
    if ($Mode -eq "Preflight") { $options+= "--preflight-only" }
    & $Python -m iot.run_acceptance --packages $Packages --work-dir $WorkDir @options
    $code=$LASTEXITCODE
    Write-Host "Acceptance report: $(Join-Path $WorkDir 'acceptance.json')"
    if ($code -ne 0) { throw "Acceptance failed or blocked (exit $code). Send acceptance.json and failed source logs for diagnosis." }
} finally {
    Pop-Location
}
