# Three SOURCE-SCOPED development candidates. Not independent EV science.
# Downloads original brand3 (55MB) and brand1 (1.19GB); brand2 old-only uses CSV.
[CmdletBinding()]
param(
  [string]$ArchivesDir = '',
  [string]$ResumeRoot = '',
  [switch]$PreflightOnly,
  [switch]$TestOnly
)
Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONDONTWRITEBYTECODE = '1'
if ($ResumeRoot -ne '' -and ($PreflightOnly -or $TestOnly)) {
  throw '-ResumeRoot can only be used for a real fit/verification run, not plan-only or tests.'
}
$repo = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
Set-Location -LiteralPath $repo

$basePreflight = Join-Path $repo 'scripts\run_battery_v11_final_windows.ps1'
$brand1 = Join-Path $repo 'scripts\fit_battery_v11_brand1_public_only.py'
$brand2 = Join-Path $repo 'scripts\fit_battery_v11_brand2_processed_only.py'
$brand3 = Join-Path $repo 'scripts\fit_battery_v11_brand3_public_only.py'
$trio = Join-Path $repo 'scripts\verify_battery_v11_three_source_development.py'
$tests = @(
  (Join-Path $repo 'tests\test_fit_battery_v11_brand1_public_only.py'),
  (Join-Path $repo 'tests\test_fit_battery_v11_brand2_processed_only.py'),
  (Join-Path $repo 'tests\test_fit_battery_v11_brand3_public_only.py'),
  (Join-Path $repo 'tests\test_verify_battery_v11_three_source_development.py'),
  (Join-Path $repo 'tests\test_three_source_windows_resume_source.py')
)
foreach ($item in (@($basePreflight,$brand1,$brand2,$brand3,$trio) + $tests)) {
  if (-not (Test-Path -LiteralPath $item -PathType Leaf)) {
    throw 'Combined Battery source/checker missing: use the exact branch of this runner.'
  }
}

Write-Host '=== ORIGINAL BATTERY v11 SOURCE AND PINNED PYTHON3.12 PREFLIGHT ==='
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $basePreflight -PreflightOnly
if ($LASTEXITCODE -ne 0) {
  throw 'Original pinned preflight FAILED. No raw archive download or model fitting.'
}
$probe = "from importlib import metadata as m; import sys; assert sys.version_info[:2]==(3,12); pins={'numpy':'2.3.5','pandas':'2.2.3','scipy':'1.17.0','scikit-learn':'1.8.0','joblib':'1.5.3'}; assert all(m.version(k)==v for k,v in pins.items()); import pytest"
$venvCandidates = @(
  (Join-Path $env:LOCALAPPDATA 'HealthCar-g5-pinned-python312\Scripts\python.exe'),
  (Join-Path $env:LOCALAPPDATA 'HealthCar-battery-pinned-python312\Scripts\python.exe')
)
$python = $null
foreach ($candidate in $venvCandidates) {
  if (Test-Path -LiteralPath $candidate -PathType Leaf) {
    & $candidate -c $probe
    if ($LASTEXITCODE -eq 0) {
      $python = $candidate
      break
    }
  }
}
if ($null -eq $python) {
  throw 'Original preflight succeeded but exact pinned Python3.12/pytest cannot be found.'
}

Write-Host '=== THREE ORIGINAL INNER-ONLY CHOICES / FROZEN DEVELOPMENT COHORTS ==='
foreach ($runner in @($brand1,$brand2,$brand3)) {
  & $python $runner --plan-only
  if ($LASTEXITCODE -ne 0) {
    throw 'Original frozen method/cohort/selection PLAN failed. Nothing was fitted.'
  }
}
if ($PreflightOnly) {
  Write-Host 'THREE ORIGINAL PLAN PREFLIGHTS PASS. No models fitted, no scientific EV PASS.'
  return
}

Write-Host '=== LOCAL SOURCE-ONLY PLUS BRAND2 REAL 49-EV UNIT TESTS ==='
& $python -m pytest -q $tests
if ($LASTEXITCODE -ne 0) {
  throw 'Source-only test gate FAILED, no bulk publisher downloads or candidate fitting.'
}
if ($TestOnly) {
  Write-Host 'TEST MODE: local pytest returned 0; raw NC2023 models not run.'
  return
}

$docs = Join-Path $env:USERPROFILE 'Documents'
if (-not (Test-Path -LiteralPath $docs -PathType Container)) {
  throw 'Windows Documents folder missing. Cannot safely allocate new research outputs.'
}
$download = $ArchivesDir -eq ''
if ($download) {
  $raw = Join-Path $docs 'HealthCar_NC2023_two_originals_brand1_brand3'
} else {
  $raw = (Resolve-Path -LiteralPath $ArchivesDir -ErrorAction Stop).Path
}
# Existing source folder never becomes a model destination.
# Optional resume is explicit and strictly limited to a previously created
# three-source research directory directly under the user's Documents folder.
# Do not auto-select previous results, overwrite incomplete results, or trust a
# similarly named directory outside this location.
if ($ResumeRoot -ne '') {
  $root = (Resolve-Path -LiteralPath $ResumeRoot -ErrorAction Stop).Path
  $info = Get-Item -LiteralPath $root -ErrorAction Stop
  if (-not $info.PSIsContainer -or ($info.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'ResumeRoot must be a real local research directory, not a symlink.'
  }
  $rootParent = [IO.Path]::GetFullPath((Split-Path -Parent $root)).TrimEnd('\')
  $docsCanonical = [IO.Path]::GetFullPath($docs).TrimEnd('\')
  $leaf = Split-Path -Leaf $root
  if (-not ($rootParent -ieq $docsCanonical) -or
      $leaf -notmatch '^HealthCar_battery_v11_three_source_dev_0(?:0[1-9]|[1-9][0-9])) {
    throw 'ResumeRoot must be the original numbered HealthCar three-source folder in Documents.'
  }
} else {
  $root = $null
  foreach ($n in 1..99) {
    $candidate = Join-Path $docs ('HealthCar_battery_v11_three_source_dev_{0:D3}' -f $n)
    if (-not (Test-Path -LiteralPath $candidate)) {
      $root = $candidate
      break
    }
  }
  if ($null -eq $root) {
    throw 'No unused output directory number 001..099. Never overwrite an old model.'
  }
}
$rootPath = [System.IO.Path]::GetFullPath($root).TrimEnd('\')
$rawPath = [System.IO.Path]::GetFullPath($raw).TrimEnd('\')
if ($rootPath -ieq $rawPath -or $rootPath.StartsWith($rawPath + '\', [System.StringComparison]::OrdinalIgnoreCase) -or
    $rawPath.StartsWith($rootPath + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
  throw 'Original archive directory must be separate from the model output root.'
}
if ($ResumeRoot -eq '') {
  New-Item -ItemType Directory -Path $root -ErrorAction Stop | Out-Null
}

# Completed candidates are NEVER blindly trusted: --verify-only rehashes
# their true frozen model/receipt/source bytes before reuse. An interrupted
# model directory has no manifest and is never overwritten; a new _retry_NNN
# directory is selected instead. A forged/invalid existing complete manifest
# causes a hard stop rather than retraining over potentially tampered results.
function Get-SafeProfileTarget([string]$profile) {
  $completed = @()
  $firstUnused = $null
  foreach ($idx in 0..99) {
    if ($idx -eq 0) { $name = $profile }
    else { $name = ('{0}_retry_{1:D3}' -f $profile, $idx) }
    $candidate = Join-Path $root $name
    if (Test-Path -LiteralPath $candidate) {
      $candidateInfo = Get-Item -LiteralPath $candidate -ErrorAction Stop
      if (-not $candidateInfo.PSIsContainer -or
          ($candidateInfo.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Unsafe existing candidate path: ' + $name
      }
      if (Test-Path -LiteralPath (Join-Path $candidate 'manifest.json') -PathType Leaf) {
        $completed += $candidate
      }
    } elseif ($null -eq $firstUnused) {
      $firstUnused = $candidate
    }
  }
  if ($completed.Count -gt 1) {
    throw 'Multiple complete candidates for one profile; ambiguous resume is refused.'
  }
  if ($completed.Count -eq 1) {
    return @{ Path = $completed[0]; Complete = $true }
  }
  if ($null -eq $firstUnused) {
    throw 'No unused safe candidate retry directory for ' + $profile
  }
  return @{ Path = $firstUnused; Complete = $false }
}

$p1 = Get-SafeProfileTarget 'brand1'
$p2 = Get-SafeProfileTarget 'brand2'
$p3 = Get-SafeProfileTarget 'brand3'
$brand1Out = $p1.Path
$brand2Out = $p2.Path
$brand3Out = $p3.Path
$receipt = Join-Path $root 'triad_manifest.json'

# FIRST: processed-only source: a useful checkpoint without a raw tarball.
Write-Host '=== ORIGINAL FROZEN BRAND2 OLD-ONLY 49 EV FIT / TRUSTED SMOKE ==='
if (-not $p2.Complete) {
  & $python $brand2 --out $brand2Out
  if ($LASTEXITCODE -ne 0) { throw 'Brand2 original processed-only fitting BLOCKED; no trio acceptance.' }
} else {
  Write-Host 'REUSE: found prior brand2 manifest; verifying source and model bytes, not refitting.'
}
& $python $brand2 --out $brand2Out --verify-only
if ($LASTEXITCODE -ne 0) { throw 'Brand2 saved byte/cohort verifier failed.' }

# SECOND: the smaller original response archive (~55MB).
Write-Host '=== ORIGINAL BRAND3 55MB ARCHIVE -> 100 EV FROZEN DEVELOPMENT FIT ==='
if (-not $p3.Complete) {
  if ($download) {
    & $python $brand3 --raw-dir $raw --out $brand3Out --download-public-original
  } else {
    & $python $brand3 --raw-dir $raw --out $brand3Out
  }
  if ($LASTEXITCODE -ne 0) { throw 'Brand3 original-source fitting BLOCKED; no trio acceptance.' }
} else {
  Write-Host 'REUSE: found prior brand3 manifest; verifying original archive/response/model bytes.'
}
& $python $brand3 --raw-dir $raw --out $brand3Out --verify-only
if ($LASTEXITCODE -ne 0) { throw 'Brand3 saved byte/cohort verifier failed.' }

# THIRD: the 1.19GB original archive: cached/resumable if already present.
Write-Host '=== ORIGINAL BRAND1 1.19GB ARCHIVE -> 198 EV FROZEN DEVELOPMENT FIT ==='
if (-not $p1.Complete) {
  if ($download) {
    & $python $brand1 --raw-dir $raw --out $brand1Out --download-public-original
  } else {
    & $python $brand1 --raw-dir $raw --out $brand1Out
  }
  if ($LASTEXITCODE -ne 0) { throw 'Brand1 original-source fitting BLOCKED; no trio acceptance.' }
} else {
  Write-Host 'REUSE: found prior brand1 manifest; verifying original archive/response/model bytes.'
}
& $python $brand1 --raw-dir $raw --out $brand1Out --verify-only
if ($LASTEXITCODE -ne 0) { throw 'Brand1 saved byte/cohort verifier failed.' }

$arguments = @(
  '--brand1-out', $brand1Out, '--brand2-out', $brand2Out,
  '--brand3-out', $brand3Out, '--brand1-raw', $raw,
  '--brand3-raw', $raw, '--receipt', $receipt
)
Write-Host '=== INDEPENDENT BYTE-ONLY SOURCE-SEPARATED THREE-PROFILE REATTESTATION ==='
if (-not (Test-Path -LiteralPath $receipt)) {
  & $python $trio @arguments
  if ($LASTEXITCODE -ne 0) {
    throw 'Three-source partial development receipt was BLOCKED.'
  }
} else {
  Write-Host 'REUSE: existing trio research receipt; full byte reattestation follows.'
}
Write-Host '=== READ-ONLY REOPEN AND REHASH SAVED THREE-PROFILE DEVELOPMENT RECEIPT ==='
& $python $trio @arguments --verify-only
if ($LASTEXITCODE -ne 0) { throw 'Saved three-source development receipt changed.' }

Write-Host ('SOURCE-SCOPED 347-EV THREE DEVELOPMENT MODEL ARTIFACTS VERIFIED: ' + $root)
Write-Host 'Not the canonical 3-archive run, no independent fault-labelled EV validation.'
Write-Host 'Battery scientific EV PASS and full G5/G6 acceptance remain OPEN.'
) {
    throw 'ResumeRoot must be the original numbered HealthCar three-source folder in Documents.'
  }
} else {
  $root = $null
  foreach ($n in 1..99) {
    $candidate = Join-Path $docs ('HealthCar_battery_v11_three_source_dev_{0:D3}' -f $n)
    if (-not (Test-Path -LiteralPath $candidate)) {
      $root = $candidate
      break
    }
  }
  if ($null -eq $root) {
    throw 'No unused output directory number 001..099. Never overwrite an old model.'
  }
}
$rootPath = [System.IO.Path]::GetFullPath($root).TrimEnd('\')
$rawPath = [System.IO.Path]::GetFullPath($raw).TrimEnd('\')
if ($rootPath -ieq $rawPath -or $rootPath.StartsWith($rawPath + '\', [System.StringComparison]::OrdinalIgnoreCase) -or
    $rawPath.StartsWith($rootPath + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
  throw 'Original archive directory must be separate from the model output root.'
}
if ($ResumeRoot -eq '') {
  New-Item -ItemType Directory -Path $root -ErrorAction Stop | Out-Null
}

# Completed candidates are NEVER blindly trusted: --verify-only rehashes
# their true frozen model/receipt/source bytes before reuse. An interrupted
# model directory has no manifest and is never overwritten; a new _retry_NNN
# directory is selected instead. A forged/invalid existing complete manifest
# causes a hard stop rather than retraining over potentially tampered results.
function Get-SafeProfileTarget([string]$profile) {
  $completed = @()
  $firstUnused = $null
  foreach ($idx in 0..99) {
    if ($idx -eq 0) { $name = $profile }
    else { $name = ('{0}_retry_{1:D3}' -f $profile, $idx) }
    $candidate = Join-Path $root $name
    if (Test-Path -LiteralPath $candidate) {
      $candidateInfo = Get-Item -LiteralPath $candidate -ErrorAction Stop
      if (-not $candidateInfo.PSIsContainer -or
          ($candidateInfo.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw 'Unsafe existing candidate path: ' + $name
      }
      if (Test-Path -LiteralPath (Join-Path $candidate 'manifest.json') -PathType Leaf) {
        $completed += $candidate
      }
    } elseif ($null -eq $firstUnused) {
      $firstUnused = $candidate
    }
  }
  if ($completed.Count -gt 1) {
    throw 'Multiple complete candidates for one profile; ambiguous resume is refused.'
  }
  if ($completed.Count -eq 1) {
    return @{ Path = $completed[0]; Complete = $true }
  }
  if ($null -eq $firstUnused) {
    throw 'No unused safe candidate retry directory for ' + $profile
  }
  return @{ Path = $firstUnused; Complete = $false }
}

$p1 = Get-SafeProfileTarget 'brand1'
$p2 = Get-SafeProfileTarget 'brand2'
$p3 = Get-SafeProfileTarget 'brand3'
$brand1Out = $p1.Path
$brand2Out = $p2.Path
$brand3Out = $p3.Path
$receipt = Join-Path $root 'triad_manifest.json'

# FIRST: processed-only source: a useful checkpoint without a raw tarball.
Write-Host '=== ORIGINAL FROZEN BRAND2 OLD-ONLY 49 EV FIT / TRUSTED SMOKE ==='
if (-not $p2.Complete) {
  & $python $brand2 --out $brand2Out
  if ($LASTEXITCODE -ne 0) { throw 'Brand2 original processed-only fitting BLOCKED; no trio acceptance.' }
} else {
  Write-Host 'REUSE: found prior brand2 manifest; verifying source and model bytes, not refitting.'
}
& $python $brand2 --out $brand2Out --verify-only
if ($LASTEXITCODE -ne 0) { throw 'Brand2 saved byte/cohort verifier failed.' }

# SECOND: the smaller original response archive (~55MB).
Write-Host '=== ORIGINAL BRAND3 55MB ARCHIVE -> 100 EV FROZEN DEVELOPMENT FIT ==='
if (-not $p3.Complete) {
  if ($download) {
    & $python $brand3 --raw-dir $raw --out $brand3Out --download-public-original
  } else {
    & $python $brand3 --raw-dir $raw --out $brand3Out
  }
  if ($LASTEXITCODE -ne 0) { throw 'Brand3 original-source fitting BLOCKED; no trio acceptance.' }
} else {
  Write-Host 'REUSE: found prior brand3 manifest; verifying original archive/response/model bytes.'
}
& $python $brand3 --raw-dir $raw --out $brand3Out --verify-only
if ($LASTEXITCODE -ne 0) { throw 'Brand3 saved byte/cohort verifier failed.' }

# THIRD: the 1.19GB original archive: cached/resumable if already present.
Write-Host '=== ORIGINAL BRAND1 1.19GB ARCHIVE -> 198 EV FROZEN DEVELOPMENT FIT ==='
if (-not $p1.Complete) {
  if ($download) {
    & $python $brand1 --raw-dir $raw --out $brand1Out --download-public-original
  } else {
    & $python $brand1 --raw-dir $raw --out $brand1Out
  }
  if ($LASTEXITCODE -ne 0) { throw 'Brand1 original-source fitting BLOCKED; no trio acceptance.' }
} else {
  Write-Host 'REUSE: found prior brand1 manifest; verifying original archive/response/model bytes.'
}
& $python $brand1 --raw-dir $raw --out $brand1Out --verify-only
if ($LASTEXITCODE -ne 0) { throw 'Brand1 saved byte/cohort verifier failed.' }

$arguments = @(
  '--brand1-out', $brand1Out, '--brand2-out', $brand2Out,
  '--brand3-out', $brand3Out, '--brand1-raw', $raw,
  '--brand3-raw', $raw, '--receipt', $receipt
)
Write-Host '=== INDEPENDENT BYTE-ONLY SOURCE-SEPARATED THREE-PROFILE REATTESTATION ==='
if (-not (Test-Path -LiteralPath $receipt)) {
  & $python $trio @arguments
  if ($LASTEXITCODE -ne 0) {
    throw 'Three-source partial development receipt was BLOCKED.'
  }
} else {
  Write-Host 'REUSE: existing trio research receipt; full byte reattestation follows.'
}
Write-Host '=== READ-ONLY REOPEN AND REHASH SAVED THREE-PROFILE DEVELOPMENT RECEIPT ==='
& $python $trio @arguments --verify-only
if ($LASTEXITCODE -ne 0) { throw 'Saved three-source development receipt changed.' }

Write-Host ('SOURCE-SCOPED 347-EV THREE DEVELOPMENT MODEL ARTIFACTS VERIFIED: ' + $root)
Write-Host 'Not the canonical 3-archive run, no independent fault-labelled EV validation.'
Write-Host 'Battery scientific EV PASS and full G5/G6 acceptance remain OPEN.'
