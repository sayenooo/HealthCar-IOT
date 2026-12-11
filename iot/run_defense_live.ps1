# Run the actual local historical MQTT course replay in HealthCar 3.0.
[CmdletBinding()]
param(
    [string]$Packages=(Join-Path $HOME "Downloads"),
    [ValidateRange(1,65535)][int]$Port=8514,
    [ValidateRange(1,65535)][int]$BrokerPort=1883,
    [switch]$Manual,
    [switch]$Docker,
    [switch]$NoBrowser,
    [switch]$CheckOnly
)
$ErrorActionPreference="Stop"
$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python=Join-Path $Root ".venv-iot\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Missing .venv-iot. Prepare the research environment as documented in iot/README.md."
}
if ($Port -eq $BrokerPort) { throw "Cockpit and MQTT broker must use different ports." }
$Packages=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Packages)
$registry=Get-Content -LiteralPath (Join-Path $Root 'components/research_packages.json') -Raw | ConvertFrom-Json
$archive=Join-Path $Packages $registry.packages.motor.file
if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
    throw "Authorized Motor ZIP missing: $archive. Place the original file in Downloads or specify -Packages."
}
if ($CheckOnly -and $Docker) { throw 'CheckOnly never starts Docker. Start the desired local broker first.' }
function Test-LocalBrokerPort {
    param([int]$TargetPort)
    $client=New-Object System.Net.Sockets.TcpClient
    try {
        $task=$client.ConnectAsync("127.0.0.1",$TargetPort)
        return ($task.Wait(1000) -and $client.Connected)
    } catch { return $false }
    finally { $client.Dispose() }
}
$oldPythonPath=$env:PYTHONPATH
Push-Location $Root
try {
    $env:PYTHONPATH="$Root\src;$Root"
    & $Python -c "import sys; assert sys.version_info[:2] in ((3,11),(3,12)), 'Use Python 3.11 or 3.12'; import paho.mqtt.client, numpy, pandas, scipy, sklearn, joblib, pyarrow, jsonschema; from iot.course_acceptance import run; print('Python and core research imports: OK')"
    if ($LASTEXITCODE -ne 0) { throw "Research environment unavailable. Use the existing .venv-iot and documented integration dependencies." }
    if (Test-LocalBrokerPort -TargetPort $Port) { throw "Cockpit port $Port is already occupied. Close the older demo or specify -Port." }
    if ($Docker) {
        if ($BrokerPort -ne 1883) { throw "The Docker compose configuration exposes port 1883 only." }
        if (-not (Get-Command docker -ErrorAction SilentlyContinue)) { throw "Docker CLI unavailable." }
        docker compose -f iot/compose.yaml up -d
        if ($LASTEXITCODE -ne 0) { throw "Docker broker startup failed. Check Docker Desktop or use a native local broker without -Docker." }
    }
    $ready=$false
    for ($attempt=0; $attempt -lt 15; $attempt++) {
        if (Test-LocalBrokerPort -TargetPort $BrokerPort) { $ready=$true; break }
        if (-not $Docker) { break }
        Start-Sleep -Milliseconds 500
    }
    if (-not $ready) {
        throw "No TCP listener at 127.0.0.1:${BrokerPort}. Start native Mosquitto or explicitly use -Docker."
    }
    Write-Host "Local broker port reachable. MQTT protocol and evidence are checked by the Python course runner."
    if ($CheckOnly) {
        Write-Host "PREFLIGHT OK: core imports, archive presence, cockpit TCP port and broker TCP reachability. No replay or acceptance performed."
        return
    }
    $options=@("--packages",$Packages,"--port",$Port,"--broker-port",$BrokerPort)
    if ($Manual) { $options += "--manual" }
    if ($NoBrowser) { $options += "--no-browser" }
    & $Python -m iot.defense_live @options
    if ($LASTEXITCODE -notin @(0,130)) { throw "Live demonstration did not complete; inspect the printed evidence directory." }
} finally {
    $env:PYTHONPATH=$oldPythonPath
    Pop-Location
}
