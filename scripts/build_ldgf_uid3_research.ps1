# SPDX-License-Identifier: MIT
# Isolated, full MSVC build of a pinned LDB adapter with a reversible research
# D3D9 Client observer. Never invoked by production scripts or main CI.
param(
  [Parameter(Mandatory=$true)][string]$Dxvk64,
  [Parameter(Mandatory=$true)][string]$Dxvk32,
  [string]$VcVarsVer = '14.29'
)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
if ($env:GITHUB_ACTIONS -eq 'true' -and $env:GITHUB_REF_NAME -ne 'research/ldgf-d3d9-command-trace') {
  throw 'Refused: UID3 package must run on its dedicated research branch'
}
$version = (Get-Content (Join-Path $root 'VERSION') -Raw).Trim()
$hash = (Get-FileHash (Join-Path $root 'patches/l4d2-bridge.patch') -Algorithm SHA256).Hash.ToLower().Substring(0,16)
# Distinct from official release identity even when the underlying base patch
# is unchanged. Both Hosts and the Client must carry this exact build ID.
$env:L4D2_BRIDGE_BUILD_ID = "l4d2-$version+$hash-ldgf-uid3-cfg1"
function RunNative {
  param([string]$exe,[string[]]$arguments)
  & $exe @arguments
  if ($LASTEXITCODE -ne 0) { throw "$exe failed with exit code $LASTEXITCODE" }
}
RunNative 'python' @("$PSScriptRoot/prepare_bridge.py")
RunNative 'python' @("$PSScriptRoot/apply_ldgf_d3d9_command_trace.py", '--check')
RunNative 'python' @("$PSScriptRoot/apply_ldgf_d3d9_command_trace.py")
RunNative 'python' @("$PSScriptRoot/apply_ldgf_d3d9_command_trace.py", '--check')
$source = Join-Path $root '.deps/dxvk-remix'
Push-Location (Join-Path $source 'bridge')
try {
  foreach ($role in @('x64','x86','x86_server')) {
    $arch = if ($role -eq 'x64') { 'x64' } else { 'x86' }
    $extra = if ($role -eq 'x86_server') { '-Dexperimental_x86_server=true' } else { '' }
    $cmd = ". .\build_common.ps1; SetupVS -Platform $arch -VcVarsVer $VcVarsVer; & meson setup _compRelease_$role --buildtype release --backend ninja $extra; if (" + '$LASTEXITCODE' + " -ne 0) { exit " + '$LASTEXITCODE' + " }; Copy-Item Directory.Build.Props _compRelease_$role; & meson compile -C _compRelease_$role; exit " + '$LASTEXITCODE'
    RunNative 'powershell.exe' @('-NoProfile','-ExecutionPolicy','Bypass','-Command',$cmd)
  }
} finally { Pop-Location }
$client=Join-Path $source 'bridge/_compRelease_x86/src/client/d3d9.dll'
$host64=Join-Path $source 'bridge/_compRelease_x64/src/server/L4D2Bridge64.exe'
$host32=Join-Path $source 'bridge/_compRelease_x86_server/src/server/L4D2Bridge32.exe'
RunNative 'python' @("$PSScriptRoot/package_ldgf_uid3_research.py",
  '--client',$client, '--host64',$host64, '--host32',$host32,
  '--dxvk64',(Resolve-Path $Dxvk64).Path, '--dxvk32',(Resolve-Path $Dxvk32).Path,
  '--output',(Join-Path $root 'dist/ldgf-uid3-research'))
Write-Host "Research-only matched Bridge UID3 package constructed: $env:L4D2_BRIDGE_BUILD_ID"
