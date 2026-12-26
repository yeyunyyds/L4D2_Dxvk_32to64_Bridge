# SPDX-License-Identifier: MIT
param([ValidateSet('x86','x64')][string]$CompileArchitecture)
$ErrorActionPreference = 'Stop'
$repoRoot = Split-Path $PSScriptRoot -Parent
$bridge = Join-Path $repoRoot '.deps/dxvk-remix/bridge'
$src = Join-Path $bridge 'src'
$diag = Get-Content (Join-Path $src 'util/api_wait_diagnostics.h') -Raw
$server = Get-Content (Join-Path $src 'server/main.cpp') -Raw
foreach ($key in @('HostBufferPrepare', 'HostBufferCopy', 'hostBufferUploaded')) {
  if (!$diag.Contains($key) -or !$server.Contains($key)) { throw "Candidate30 source probe missing: $key" }
}
if (([regex]::Matches($server, [regex]::Escape('l4d2_upload::copyBuffer(pbData, data, SizeToLock)')).Count) -ne 2) {
  throw 'Host buffer copy call count changed'
}
if (!$diag.Contains('schema=3 render_classification=1 host_buffer_probe=1')) {
  throw 'Candidate30 diagnostic schema not unique'
}
if ($CompileArchitecture) {
  . (Join-Path $bridge 'build_common.ps1')
  SetupVS -Platform $CompileArchitecture -VcVarsVer '14.29'
  $testDir = Join-Path $repoRoot '.deps/candidate30-probe-test'
  New-Item -ItemType Directory -Force $testDir | Out-Null
  Push-Location $testDir
  try {
    & cl.exe /nologo /std:c++17 /EHsc /W4 /WX "/I$src/util" "$repoRoot/tests/candidate30_host_buffer_probe.cpp" "$src/util/log_session.cpp" "/Fe:candidate30-$CompileArchitecture.exe"
    if ($LASTEXITCODE -ne 0) { throw "Candidate30 $CompileArchitecture compiler failed" }
    & ".\candidate30-$CompileArchitecture.exe"
    if ($LASTEXITCODE -ne 0) { throw "Candidate30 $CompileArchitecture executable failed" }
  } finally { Pop-Location }
} else {
  foreach ($arch in @('x86', 'x64')) {
    & powershell.exe -NoProfile -File $PSCommandPath -CompileArchitecture $arch
    if ($LASTEXITCODE -ne 0) { throw "Candidate30 test failed $arch" }
  }
}
