# SPDX-License-Identifier: MIT
# S2 FR6: install or restore a COMPLETE matched experimental Bridge triplet
# and its paired x64 DXVK. Never overlays just one DLL. No automatic launch.
[CmdletBinding(DefaultParameterSetName='Install')]
param(
  [Parameter(Mandatory=$true)][string]$GameRoot,
  [Parameter(ParameterSetName='Install')][switch]$Install,
  [Parameter(Mandatory=$true,ParameterSetName='Restore')][string]$RestoreBackup
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$game = (Resolve-Path $GameRoot).Path
$manifestPath = Join-Path $root 'S2-FR6-FULL-PAYLOAD.json'
if (!(Test-Path (Join-Path $game 'left4dead2.exe'))) {
  throw 'S2 FR6 refuses non-L4D2 game root'
}
$names = @('left4dead2','L4D2Bridge64','L4D2Bridge32','Left4Neko')
if (@(Get-Process -Name $names -ErrorAction SilentlyContinue).Count -gt 0) {
  throw 'S2 FR6 requires game and Bridge Hosts fully stopped'
}
$relative = @(
  'bin/dxvk_d3d9.dll',
  'bin/.l4d2bridge/L4D2Bridge64.exe',
  'bin/.l4d2bridge/L4D2Bridge32.exe',
  'bin/.l4d2bridge/d3d9vk_x64.dll',
  'bin/.l4d2bridge/bridge.conf'
)
function Digest([string]$path) {
  return (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
}
function PathFor([string]$folder,[string]$name) {
  return Join-Path $folder ($name.Replace('/',[IO.Path]::DirectorySeparatorChar))
}
if ($PSCmdlet.ParameterSetName -eq 'Restore') {
  $b = (Resolve-Path $RestoreBackup).Path
  $record = Get-Content -LiteralPath (Join-Path $b 'S2-FR6-BACKUP.json') -Raw |
    ConvertFrom-Json
  if ($record.schema -ne 'ldb.s2.fr6.backup.v1' -or $record.game_root -ne $game) {
    throw 'S2 FR6 backup belongs to another installation or invalid schema'
  }
  foreach ($entry in @($record.paths)) {
    if ($entry.name -notin $relative) {throw 'Unexpected path in backup'}
    $destination = PathFor $game $entry.name
    if ($entry.had_existing) {
      $original = PathFor $b $entry.name
      if (!(Test-Path $original) -or (Digest $original) -ne $entry.original_sha) {
        throw 'Backup original file changed: '+$entry.name
      }
    }
  }
  foreach ($entry in @($record.paths)) {
    $destination = PathFor $game $entry.name
    if ($entry.had_existing) {
      Copy-Item -LiteralPath (PathFor $b $entry.name) -Destination $destination -Force
    } elseif (Test-Path $destination) {
      Remove-Item -LiteralPath $destination -Force
    }
  }
  Write-Host "S2_FR6_MATCHED_BRIDGE_RESTORED $b"
  exit 0
}
if (!(Test-Path $manifestPath)) { throw 'S2 FR6 full manifest missing' }
$m = Get-Content -LiteralPath $manifestPath -Raw | ConvertFrom-Json
if ($m.schema -ne 'ldb.s2.fr6.m79.direct-field.v1' -or
    $m.actual_game_tested -ne $false -or
    $m.s2_client_observer_runtime_default_on -ne $false) {
  throw 'S2 FR6 field package not exact default-off research build'
}
foreach ($item in $m.all_payload_files_sha256.PSObject.Properties) {
  $file = PathFor $root $item.Name
  if (!(Test-Path -LiteralPath $file) -or (Digest $file) -ne $item.Value) {
    throw ('S2 FR6 refuse altered payload: '+$item.Name)
  }
}
$config = Get-Content -LiteralPath (PathFor $root $relative[4]) -Raw
if (@([regex]::Matches($config,'(?im)^\s*client\.s2Fr6Counters\s*=\s*False\s*(?:#.*)?$')).Count -ne 1) {
  throw 'S2 FR6 initial observation MUST be OFF via bridge.conf'
}
$stamp = (Get-Date).ToUniversalTime().ToString('yyyyMMdd-HHmmss-fff')
$backup = Join-Path $game ("S2-FR6-backup-"+$stamp)
New-Item -ItemType Directory -Path $backup -ErrorAction Stop | Out-Null
$records = @()
foreach ($name in $relative) {
  $destination = PathFor $game $name
  $had = Test-Path -LiteralPath $destination
  $hash = $null
  if ($had) {
    $copy = PathFor $backup $name
    New-Item -ItemType Directory -Path (Split-Path $copy -Parent) -Force | Out-Null
    Copy-Item -LiteralPath $destination -Destination $copy -Force
    $hash = Digest $copy
  }
  $records += [ordered]@{
    name=$name;had_existing=[bool]$had;original_sha=$hash;
    installed_sha=(Digest (PathFor $root $name))
  }
}
$record = [ordered]@{
  schema='ldb.s2.fr6.backup.v1';game_root=$game;
  package_source_commit=$m.source_commit;paths=$records
}
$record | ConvertTo-Json -Depth 8 |
  Set-Content -LiteralPath (Join-Path $backup 'S2-FR6-BACKUP.json') -Encoding UTF8
foreach ($name in $relative) {
  $dest = PathFor $game $name
  New-Item -ItemType Directory -Path (Split-Path $dest -Parent) -Force | Out-Null
  Copy-Item -LiteralPath (PathFor $root $name) -Destination $dest -Force
  if ((Digest $dest) -ne (Digest (PathFor $root $name))) {
    throw ('S2 FR6 installed file failed SHA: '+$name+'; restore with '+$backup)
  }
}
Write-Host "S2_FR6_MATCHED_FULL_INSTALL_PASS $game"
Write-Host "Restore with: powershell -File measurement/Install-S2FR6.ps1 -GameRoot `"$game`" -RestoreBackup `"$backup`""
Write-Host "Observation default OFF. Enable only after first normal A control."
