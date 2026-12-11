# SPDX-License-Identifier: MIT
# C47 lab only. Invoke after pinned C45 real-DXVK x64 build + Lavapipe ICD.
param([Parameter(Mandatory=$true)][string]$DxvkDir,
      [string]$SoftwareIcd = 'C:\lavapipe\share\vulkan\icd.d\lvp_icd.x86_64.json')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$icd = $SoftwareIcd
if (!(Test-Path $icd)) { throw "C47 software Vulkan ICD missing: $icd" }
Write-Host "C47_REQUESTED_VULKAN_ICD=$icd"
$env:VK_DRIVER_FILES = $icd
$env:VK_ICD_FILENAMES = $icd
# The Vulkan installer action extracts a loader into runtime\\x64 and does
# not register it in System32 or prepend that directory to the process PATH.
# DXVK invokes LoadLibraryA("vulkan-1.dll") and otherwise calls a null
# vkGetInstanceProcAddr pointer during Direct3DCreate9. Fail before DXVK.
$candidates = @()
if ($env:VULKAN_SDK) {
  $candidates += (Join-Path $env:VULKAN_SDK 'runtime\x64')
  $candidates += (Join-Path $env:VULKAN_SDK 'Bin')
}
$candidates += 'C:\VulkanSDK\1.4.328.1\runtime\x64'
$candidates += (Join-Path $env:SystemRoot 'System32')
$loaderDir = $null
foreach ($item in $candidates) {
  if ($item -and (Test-Path (Join-Path $item 'vulkan-1.dll') -PathType Leaf)) {
    $loaderDir = $item
    break
  }
}
if (!$loaderDir) { throw "C47 no installed x64 vulkan-1.dll found: $($candidates -join '; ')" }
$env:PATH = $loaderDir + [IO.Path]::PathSeparator + $env:PATH
Write-Host "C47_X64_VULKAN_LOADER_PATH=$loaderDir"
$env:DXVK_LOG_LEVEL = 'debug'
$env:VK_LOADER_DEBUG = 'error,warn,info'
$vswhere = 'C:\Program Files (x86)\Microsoft Visual Studio\Installer\vswhere.exe'
$vsroot = & $vswhere -latest -property installationPath -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64
if (!$vsroot) { throw 'C47 MSVC missing' }
$devcmd = Join-Path $vsroot 'Common7\Tools\VsDevCmd.bat'
$vars = & $env:COMSPEC /s /c ('"' + $devcmd + '" -arch=x64 -host_arch=x64 -no_logo && set')
if ($LASTEXITCODE -ne 0) { throw 'C47 MSVC environment failed' }
foreach ($line in $vars) {
  if ($line -match '^([^=]+)=(.*)$') {
    [Environment]::SetEnvironmentVariable($Matches[1],$Matches[2],'Process')
  }
}
Push-Location $DxvkDir
try {
  $env:DXVK_LOG_PATH = (Get-Location).Path
  $dll = Get-ChildItem build-c45 -Filter d3d9.dll -Recurse | Select-Object -First 1
  if (!$dll) { throw 'C47 real DXVK DLL missing' }
  & cl.exe /nologo /EHsc /O2 /std:c++17 '/Fe:c47_vk_loader.exe' "$root\tests\ipc-3.0\dxvk-direct\test_c47_vk_loader.cpp"
  if ($LASTEXITCODE -ne 0) { throw 'C47 Vulkan global API probe compile failed' }
  & .\c47_vk_loader.exe
  $vkExit = [int]$LASTEXITCODE
  if ($vkExit -ne 0) { throw "C47 Vulkan global API preflight failed exit=$vkExit" }
  & cl.exe /nologo /EHsc /O2 /std:c++17 '/Fe:c47_device.exe' "$root\tests\ipc-3.0\dxvk-direct\test_c47_real_device.cpp" "/I$root\experiments\ipc-3.0\dxvk-direct" /link user32.lib
  if ($LASTEXITCODE -ne 0) { throw 'C47 D3D9 test compilation failed' }
  Write-Host "C47_LAUNCH_REAL_DEVICE_BINARY DLL=$($dll.FullName)"
  & .\c47_device.exe $dll.FullName
  $nativeExit = [int]$LASTEXITCODE
  $hex = [BitConverter]::ToUInt32([BitConverter]::GetBytes($nativeExit),0)
  Write-Host ("C47_NATIVE_PROCESS_EXIT decimal={0} hex=0x{1:X8}" -f $nativeExit,$hex)
  if ($nativeExit -ne 0) { throw 'C47 live modified DXVK device parity test failed' }
} finally {
  Pop-Location
}
