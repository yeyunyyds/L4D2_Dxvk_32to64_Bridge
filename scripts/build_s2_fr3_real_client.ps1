# SPDX-License-Identifier: MIT
# S2 FR3 independent actual matched compilation (never writes main/release).
# Based on the existing project's Native PSCS build. Only x86 Client receives
# the opt-in source telemetry compile definition; neither Host may receive it.
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$receipt=Get-Content "$root/work/ipc-full-build.json" -Raw | ConvertFrom-Json
if ($receipt.variant -ne 'pscs-native-s2-fr3-readonly' -or
    $receipt.audit_compile_definition -ne 'LDB_PSCS_S2_READ_ONLY_AUDIT=1' -or
    !$receipt.audit_read_only -or $receipt.audit_default_enabled -or
    !$receipt.audit_client_only -or $receipt.gameplay_validated) {
  throw 'S2 FR3 refuses unsigned or enabled-by-default Client identity'
}
$env:L4D2_BRIDGE_BUILD_ID=$receipt.build_id
Push-Location "$root/.deps/dxvk-remix/bridge"
try {
  foreach($arch in @('x64','x86')){
    $flags=if($arch -eq 'x86'){' -Dcpp_args=/DLDB_PSCS_S2_READ_ONLY_AUDIT=1'}else{''}
    $command=". .\build_common.ps1; SetupVS -Platform $arch -VcVarsVer 14.29; & meson setup _ipcFull_$arch --buildtype release --backend ninja$flags; if (`$LASTEXITCODE -ne 0) { exit `$LASTEXITCODE }; Copy-Item Directory.Build.Props _ipcFull_$arch; & meson compile -C _ipcFull_$arch; exit `$LASTEXITCODE"
    & powershell.exe -NoProfile -Command $command
    if($LASTEXITCODE -ne 0){throw "S2 FR3 actual $arch Release compile failed"}
  }
  $command='. .\build_common.ps1; SetupVS -Platform x86 -VcVarsVer 14.29; & meson setup _ipcFull_x86_server --buildtype release --backend ninja -Dexperimental_x86_server=true; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }; & meson compile -C _ipcFull_x86_server; exit $LASTEXITCODE'
  & powershell.exe -NoProfile -Command $command
  if($LASTEXITCODE -ne 0){throw 'S2 FR3 x86 Host Release compile failed'}
}finally{Pop-Location}
python "$PSScriptRoot/package_ipc_full.py"
if($LASTEXITCODE -ne 0){throw 'S2 FR3 matched experimental package failed'}
python "$PSScriptRoot/verify_s2_fr3_package.py"
if($LASTEXITCODE -ne 0){throw 'S2 FR3 compile flag and source guard failed'}
