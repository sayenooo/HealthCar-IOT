# Run the actual local historical MQTT course replay in HealthCar 3.0.
[CmdletBinding()]
param(
    [string]$Packages=(Join-Path $HOME "Downloads"),
    [ValidateRange(1,65535)][int]$Port=8514,
    [ValidateRange(1,65535)][int]$BrokerPort=1883,
    [switch]$Manual,
    [switch]$Docker,
    [switch]$NoBrowser
)
$ErrorActionPreference="Stop"
$Root=(Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$Python=Join-Path $Root ".venv-iot\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
    throw "Missing .venv-iot. Prepare the research environment as documented in iot/README.md."
}
if ($Port -eq $BrokerPort) { throw "Cockpit and MQTT broker must use different ports." }
$Packages=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Packages)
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
    $options=@("--packages",$Packages,"--port",$Port,"--broker-port",$BrokerPort)
    if ($Manual) { $options += "--manual" }
    if ($NoBrowser) { $options += "--no-browser" }
    & $Python -m iot.defense_live @options
    if ($LASTEXITCODE -notin @(0,130)) { throw "Live demonstration did not complete; inspect the printed evidence directory." }
} finally {
    $env:PYTHONPATH=$oldPythonPath
    Pop-Location
}
