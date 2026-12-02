# Launch the local product bench without touching previous research databases.
[CmdletBinding()]
param(
    [string]$Python = (Join-Path $HOME "Documents/HealthCar-IOT/.venv-iot/Scripts/python.exe"),
    [int]$Port = 8513,
    [string]$Packages = (Join-Path $HOME "Downloads"),
    [switch]$OriginalMotor,
    [switch]$OriginalAll,
    [switch]$CopyOperatorToken,
    [switch]$VerifySettings,
    [switch]$RestartExisting
)
$ErrorActionPreference = "Stop"
$Root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) { throw "Python environment not found: $Python" }
$listeners = @(Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
if ($listeners.Count) {
    if (-not $RestartExisting) { throw "Port $Port is occupied. Use -RestartExisting to restart a previous HealthCar product bench." }
    $owners = @($listeners | Select-Object -ExpandProperty OwningProcess -Unique)
    $portPattern = '--port\s+' + [regex]::Escape([string]$Port) + '(?:\s|$)'
    foreach ($owner in $owners) {
        $info = Get-CimInstance Win32_Process -Filter "ProcessId=$owner"
        if (-not $info -or $info.Name -notmatch '^python(?:w)?\.exe
$env:PYTHONPATH = "$Root/src;$Root"
$env:HEALTHCAR_PILOT_TOKEN = [Guid]::NewGuid().ToString("N")
$env:HEALTHCAR_OPERATOR_TOKEN = [Guid]::NewGuid().ToString("N")
$db = Join-Path $env:TEMP ("healthcar-product-" + [Guid]::NewGuid().ToString("N") + ".sqlite3")
$profile = Join-Path $Root "iot/product_bench_profiles.json"
$research = Join-Path $env:TEMP ("healthcar-product-research-" + [Guid]::NewGuid().ToString("N"))
if ($OriginalAll) {
    $registry = Get-Content (Join-Path $Root "components/research_packages.json") -Raw | ConvertFrom-Json
    foreach ($entry in $registry.packages.PSObject.Properties) {
        $file = Join-Path $Packages $entry.Value.file
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Original archive missing: $file" }
    }
} elseif ($OriginalMotor) {
    $registry = Get-Content (Join-Path $Root "components/research_packages.json") -Raw | ConvertFrom-Json
    $archive = Join-Path $Packages $registry.packages.motor.file
    if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) { throw "Original motor archive missing: $archive" }
}
$proc = $null
Push-Location $Root
try {
    & $Python -m unittest discover -s iot/tests -p test_vehicle_pilot.py -v
    if ($LASTEXITCODE -ne 0) { throw "Vehicle pilot tests failed." }
    & $Python -m unittest discover -s iot/tests -p test_product_policy.py -v
    if ($LASTEXITCODE -ne 0) { throw "Product policy tests failed." }
    & $Python -m unittest discover -s iot/tests -p test_product_research_view.py -v
    if ($LASTEXITCODE -ne 0) { throw "Research view tests failed." }
    & $Python -m unittest discover -s iot/tests -p test_product_notifications.py -v
    if ($LASTEXITCODE -ne 0) { throw "Notification tests failed." }
    & $Python -m unittest discover -s iot/tests -p test_product_settings.py -v
    if ($LASTEXITCODE -ne 0) { throw "Vehicle settings tests failed." }
    $argsLine = '-m iot.vehicle_pilot serve --port ' + $Port + ' --db "' + $db + '" --profiles "' + $profile + '" --research-dir "' + $research + '"'
    $proc = Start-Process -FilePath $Python -WorkingDirectory $Root -ArgumentList $argsLine -WindowStyle Hidden -RedirectStandardOutput "$db.server.stdout.log" -RedirectStandardError "$db.server.stderr.log" -PassThru
    $url = "http://127.0.0.1:$Port"
    $ready = $false
    for ($i=0; $i -lt 40; $i++) {
        if ($proc.HasExited) { throw "Product server exited." }
        try {
            $state = Invoke-RestMethod -Uri "$url/api/state" -TimeoutSec 1
            if ($state.agent_status) { $ready=$true; break }
        } catch { }
        Start-Sleep -Milliseconds 250
    }
    if (-not $ready) { throw "Product API did not start." }
    & $Python -m iot.product_bench --port $Port
    if ($LASTEXITCODE -ne 0) { throw "Synthetic bench failed." }
    $state = Invoke-RestMethod -Uri "$url/api/state"
    $asset = $state.assets | Where-Object { $_.asset -eq "bench-healthcar" -and $_.mode -eq "bench" }
    if (-not $asset -or $asset.count -ne 7) { throw "Missing bench data." }
    $soc = $asset.signals | Where-Object { $_.channel -eq "battery_soc_pct" }
    $thermal = $asset.signals | Where-Object { $_.channel -eq "coolant_temp_c" }
    if ($soc.value -ne 55 -or $soc.assessment.status -ne "target_below" -or $thermal.assessment.status -ne "forecast_warning") { throw "Bench assessments did not match expected scenario." }
    $history = Invoke-RestMethod -Uri "$url/api/notifications"
    $open = @($history.notifications | Where-Object { $_.asset -eq "bench-healthcar" -and $_.mode -eq "bench" -and $_.lifecycle -eq "open" })
    if (@($open | Where-Object { $_.channel -eq "battery_soc_pct" }).Count -ne 1 -or @($open | Where-Object { $_.channel -eq "coolant_temp_c" }).Count -ne 1) { throw "Notification episode checks failed." }
    Write-Host "PRODUCT BENCH PASS (synthetic only)" -ForegroundColor Green
    if ($VerifySettings) {
        $body = @{asset="bench-healthcar"; mode="bench"; channel="battery_soc_pct"; rule=@{target_min=70}} | ConvertTo-Json -Depth 4
        $headers = @{Authorization=("Bearer " + $env:HEALTHCAR_OPERATOR_TOKEN)}
        $saved = Invoke-RestMethod -Uri "$url/api/settings" -Method Post -ContentType "application/json" -Headers $headers -Body $body
        $updated = Invoke-RestMethod -Uri "$url/api/state"
        $bench = $updated.assets | Where-Object { $_.asset -eq "bench-healthcar" -and $_.mode -eq "bench" }
        $charge = $bench.signals | Where-Object { $_.channel -eq "battery_soc_pct" }
        if (-not $saved.saved -or $bench.limits.battery_soc_pct.target_min -ne 70 -or $charge.assessment.rule.target_min -ne 70 -or $charge.assessment.status -ne "target_below") { throw "Settings API verification failed." }
        Write-Host "VEHICLE SETTINGS API PASS (bench target: 70%)" -ForegroundColor Green
    }
    $homePage = Invoke-WebRequest -Uri "$url/" -UseBasicParsing
    $servicePage = Invoke-WebRequest -Uri "$url/service" -UseBasicParsing
    if ($homePage.Content -notmatch 'id="overview"' -or $servicePage.Content -notmatch 'id="settings-panel"') { throw "Driver/service route verification failed." }
    Write-Host "DRIVER + SERVICE ROUTES PASS" -ForegroundColor Green
    Start-Process "$url/"
    Write-Host "Website: $url/"
    Write-Host "Database: $db"
    Write-Host "Research directory: $research"
    Write-Host "Local operator token (private; paste only into Vehicle Settings): $env:HEALTHCAR_OPERATOR_TOKEN"
    if ($CopyOperatorToken) {
        Set-Clipboard -Value $env:HEALTHCAR_OPERATOR_TOKEN
        Write-Host "Operator token copied. Paste only into Vehicle Settings." -ForegroundColor Green
    }
    if ($OriginalAll) {
        $researchArgs = '-m iot.product_research_all --packages "' + $Packages + '" --work-dir "' + $research + '"'
        Start-Process -FilePath $Python -WorkingDirectory $Root -ArgumentList $researchArgs
    } elseif ($OriginalMotor) {
        $researchArgs = '-m iot.product_research --source paderborn --archive "' + $archive + '" --work-dir "' + $research + '" --limit 30 --delay 0.5'
        Start-Process -FilePath $Python -WorkingDirectory $Root -ArgumentList $researchArgs
    }
    Write-Host "Continuous synthetic feed; Ctrl+C stops this bench and its server."
    & $Python -m iot.product_bench --port $Port --follow --start-seq 8
} finally {
    if ($proc -and -not $proc.HasExited) {
        & taskkill.exe /PID $proc.Id /T /F 2>$null | Out-Null
    }
    Pop-Location
}
 -or
            $info.CommandLine -notmatch '-m\s+iot\.vehicle_pilot\s+serve\b' -or
            $info.CommandLine -notmatch $portPattern -or
            $info.CommandLine -notmatch 'healthcar-product-[a-f0-9]{32}\.sqlite3' -or
            $info.CommandLine -notmatch [regex]::Escape($Root)) {
            throw "Port $Port is owned by an unrecognized process (PID $owner). Nothing was stopped."
        }
    }
    foreach ($owner in $owners) {
        $info = Get-CimInstance Win32_Process -Filter "ProcessId=$owner"
        if ($info -and $info.CommandLine -match '-m\s+iot\.vehicle_pilot\s+serve\b' -and $info.CommandLine -match $portPattern -and $info.CommandLine -match 'healthcar-product-[a-f0-9]{32}\.sqlite3' -and $info.CommandLine -match [regex]::Escape($Root)) {
            Stop-Process -Id $owner -Force
        }
    }
    for ($i=0; $i -lt 30; $i++) {
        if (-not (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)) { break }
        Start-Sleep -Milliseconds 200
    }
    if (Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue) { throw "Port $Port is still occupied. No new server started." }
    Write-Host "Previous HealthCar product server stopped. Database preserved." -ForegroundColor Green
}
$env:PYTHONPATH = "$Root/src;$Root"
$env:HEALTHCAR_PILOT_TOKEN = [Guid]::NewGuid().ToString("N")
$env:HEALTHCAR_OPERATOR_TOKEN = [Guid]::NewGuid().ToString("N")
$db = Join-Path $env:TEMP ("healthcar-product-" + [Guid]::NewGuid().ToString("N") + ".sqlite3")
$profile = Join-Path $Root "iot/product_bench_profiles.json"
$research = Join-Path $env:TEMP ("healthcar-product-research-" + [Guid]::NewGuid().ToString("N"))
if ($OriginalAll) {
    $registry = Get-Content (Join-Path $Root "components/research_packages.json") -Raw | ConvertFrom-Json
    foreach ($entry in $registry.packages.PSObject.Properties) {
        $file = Join-Path $Packages $entry.Value.file
        if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { throw "Original archive missing: $file" }
    }
} elseif ($OriginalMotor) {
    $registry = Get-Content (Join-Path $Root "components/research_packages.json") -Raw | ConvertFrom-Json
    $archive = Join-Path $Packages $registry.packages.motor.file
    if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) { throw "Original motor archive missing: $archive" }
}
$proc = $null
Push-Location $Root
try {
    & $Python -m unittest discover -s iot/tests -p test_vehicle_pilot.py -v
    if ($LASTEXITCODE -ne 0) { throw "Vehicle pilot tests failed." }
    & $Python -m unittest discover -s iot/tests -p test_product_policy.py -v
    if ($LASTEXITCODE -ne 0) { throw "Product policy tests failed." }
    & $Python -m unittest discover -s iot/tests -p test_product_research_view.py -v
    if ($LASTEXITCODE -ne 0) { throw "Research view tests failed." }
    & $Python -m unittest discover -s iot/tests -p test_product_notifications.py -v
    if ($LASTEXITCODE -ne 0) { throw "Notification tests failed." }
    & $Python -m unittest discover -s iot/tests -p test_product_settings.py -v
    if ($LASTEXITCODE -ne 0) { throw "Vehicle settings tests failed." }
    $argsLine = '-m iot.vehicle_pilot serve --port ' + $Port + ' --db "' + $db + '" --profiles "' + $profile + '" --research-dir "' + $research + '"'
    $proc = Start-Process -FilePath $Python -WorkingDirectory $Root -ArgumentList $argsLine -WindowStyle Hidden -RedirectStandardOutput "$db.server.stdout.log" -RedirectStandardError "$db.server.stderr.log" -PassThru
    $url = "http://127.0.0.1:$Port"
    $ready = $false
    for ($i=0; $i -lt 40; $i++) {
        if ($proc.HasExited) { throw "Product server exited." }
        try {
            $state = Invoke-RestMethod -Uri "$url/api/state" -TimeoutSec 1
            if ($state.agent_status) { $ready=$true; break }
        } catch { }
        Start-Sleep -Milliseconds 250
    }
    if (-not $ready) { throw "Product API did not start." }
    & $Python -m iot.product_bench --port $Port
    if ($LASTEXITCODE -ne 0) { throw "Synthetic bench failed." }
    $state = Invoke-RestMethod -Uri "$url/api/state"
    $asset = $state.assets | Where-Object { $_.asset -eq "bench-healthcar" -and $_.mode -eq "bench" }
    if (-not $asset -or $asset.count -ne 7) { throw "Missing bench data." }
    $soc = $asset.signals | Where-Object { $_.channel -eq "battery_soc_pct" }
    $thermal = $asset.signals | Where-Object { $_.channel -eq "coolant_temp_c" }
    if ($soc.value -ne 55 -or $soc.assessment.status -ne "target_below" -or $thermal.assessment.status -ne "forecast_warning") { throw "Bench assessments did not match expected scenario." }
    $history = Invoke-RestMethod -Uri "$url/api/notifications"
    $open = @($history.notifications | Where-Object { $_.asset -eq "bench-healthcar" -and $_.mode -eq "bench" -and $_.lifecycle -eq "open" })
    if (@($open | Where-Object { $_.channel -eq "battery_soc_pct" }).Count -ne 1 -or @($open | Where-Object { $_.channel -eq "coolant_temp_c" }).Count -ne 1) { throw "Notification episode checks failed." }
    Write-Host "PRODUCT BENCH PASS (synthetic only)" -ForegroundColor Green
    if ($VerifySettings) {
        $body = @{asset="bench-healthcar"; mode="bench"; channel="battery_soc_pct"; rule=@{target_min=70}} | ConvertTo-Json -Depth 4
        $headers = @{Authorization=("Bearer " + $env:HEALTHCAR_OPERATOR_TOKEN)}
        $saved = Invoke-RestMethod -Uri "$url/api/settings" -Method Post -ContentType "application/json" -Headers $headers -Body $body
        $updated = Invoke-RestMethod -Uri "$url/api/state"
        $bench = $updated.assets | Where-Object { $_.asset -eq "bench-healthcar" -and $_.mode -eq "bench" }
        $charge = $bench.signals | Where-Object { $_.channel -eq "battery_soc_pct" }
        if (-not $saved.saved -or $bench.limits.battery_soc_pct.target_min -ne 70 -or $charge.assessment.rule.target_min -ne 70 -or $charge.assessment.status -ne "target_below") { throw "Settings API verification failed." }
        Write-Host "VEHICLE SETTINGS API PASS (bench target: 70%)" -ForegroundColor Green
    }
    $homePage = Invoke-WebRequest -Uri "$url/" -UseBasicParsing
    $servicePage = Invoke-WebRequest -Uri "$url/service" -UseBasicParsing
    if ($homePage.Content -notmatch 'id="overview"' -or $servicePage.Content -notmatch 'id="settings-panel"') { throw "Driver/service route verification failed." }
    Write-Host "DRIVER + SERVICE ROUTES PASS" -ForegroundColor Green
    Start-Process "$url/"
    Write-Host "Website: $url/"
    Write-Host "Database: $db"
    Write-Host "Research directory: $research"
    Write-Host "Local operator token (private; paste only into Vehicle Settings): $env:HEALTHCAR_OPERATOR_TOKEN"
    if ($CopyOperatorToken) {
        Set-Clipboard -Value $env:HEALTHCAR_OPERATOR_TOKEN
        Write-Host "Operator token copied. Paste only into Vehicle Settings." -ForegroundColor Green
    }
    if ($OriginalAll) {
        $researchArgs = '-m iot.product_research_all --packages "' + $Packages + '" --work-dir "' + $research + '"'
        Start-Process -FilePath $Python -WorkingDirectory $Root -ArgumentList $researchArgs
    } elseif ($OriginalMotor) {
        $researchArgs = '-m iot.product_research --source paderborn --archive "' + $archive + '" --work-dir "' + $research + '" --limit 30 --delay 0.5'
        Start-Process -FilePath $Python -WorkingDirectory $Root -ArgumentList $researchArgs
    }
    Write-Host "Continuous synthetic feed; Ctrl+C stops this bench and its server."
    & $Python -m iot.product_bench --port $Port --follow --start-seq 8
} finally {
    if ($proc -and -not $proc.HasExited) {
        & taskkill.exe /PID $proc.Id /T /F 2>$null | Out-Null
    }
    Pop-Location
}
