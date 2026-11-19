# Validate actual syntax with the Windows PowerShell 5.1 parser.
# No Python, network, package installs, archives or model execution.
[CmdletBinding()]
param()
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$relative = @(
  'scripts\run_battery_v11_final_windows.ps1',
  'scripts\run_battery_v11_brand1_only_windows.ps1',
  'scripts\run_battery_v11_brand3_only_windows.ps1',
  'scripts\run_battery_v11_three_source_windows.ps1',
  'scripts\check_battery_windows_powershell_syntax.ps1'
)
$failures = 0
foreach ($name in $relative) {
  $path = Join-Path $repo $name
  if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    Write-Host ('BLOCKED: missing original script: ' + $name)
    $failures++
    continue
  }
  $item = Get-Item -LiteralPath $path -Force
  if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
    Write-Host ('BLOCKED: unsafe linked script: ' + $name)
    $failures++
    continue
  }
  $tokens = $null
  $parseErrors = $null
  [void][System.Management.Automation.Language.Parser]::ParseFile(
    $path, [ref]$tokens, [ref]$parseErrors)
  if ($parseErrors.Count -gt 0) {
    $failures += $parseErrors.Count
    foreach ($issue in $parseErrors) {
      Write-Host ('BLOCKED: ' + $name + ':' +
                  $issue.Extent.StartLineNumber + ' ' + $issue.Message)
    }
  } else {
    Write-Host ('PARSE PASS: ' + $name)
  }
}
if ($failures -gt 0) {
  Write-Host ('BLOCKED: ' + $failures + ' PowerShell source errors. No fitting.')
  exit 2
}
Write-Host 'PASS: five Windows Battery PowerShell scripts parse without errors.'
exit 0
