# SPDX-License-Identifier: MIT
param([ValidateSet('x86','x64')][string]$Arch='x86',[switch]$Hev2Probe,[switch]$ReuseRuntime)
$view=if($Arch -eq 'x86'){32}else{64}
$icd=if($Arch -eq 'x86'){'lvp_icd.x86.json'}else{'lvp_icd.x86_64.json'}
$ErrorActionPreference='Stop'
function Get-CheckedArchive($url,$name,$hash) {
    Invoke-WebRequest -MaximumRetryCount 4 -RetryIntervalSec 3 -Uri $url -OutFile $name
    if ((Get-FileHash $name).Hash -ne $hash) { throw "Unexpected digest for $name" }
}
if (!$ReuseRuntime) {
Get-CheckedArchive 'https://sdk.lunarg.com/sdk/download/1.4.328.1/windows/VulkanRT-X64-1.4.328.1-Components.zip' 'rt.zip' '293efbb2c11e60429df7770f40e3c5c811a7fa42af81de0cc41e8718ddb2b373'
Expand-Archive rt.zip rt
Copy-Item rt/*/$Arch/vulkan-1.dll .
Get-CheckedArchive 'https://github.com/pal1000/mesa-dist-win/releases/download/26.3.3/mesa3d-26.3.3-release-msvc.7z' 'mesa.7z' '13e1eac06eae95235d9fc539479e76249aae620073db2a9f3724c25a4d92f48c'
7z x mesa.7z "$Arch/*" -omesa | Out-Null
if ($LASTEXITCODE) { throw 'Mesa extraction failed' }
}
$env:VK_DRIVER_FILES=(Resolve-Path "mesa/$Arch/$icd").Path
$env:VK_ICD_FILENAMES=$env:VK_DRIVER_FILES
$env:PATH="$pwd\mesa\$Arch;$env:PATH"
$env:DXVK_LOG_PATH="$pwd"
$env:DXVK_LOG_LEVEL="debug"
$env:VK_LOADER_DEBUG="error,warn,driver"
$env:LP_NUM_THREADS="2"
Get-ChildItem vulkan-1.dll,mesa/$Arch/vulkan_lvp.dll
# Elevated Windows runners can ignore VK_DRIVER_FILES. Register only the
# pinned test ICD in the runner's matching view for this invocation.
$key='HKLM\SOFTWARE\Khronos\Vulkan\Drivers'
reg.exe add $key /v $env:VK_DRIVER_FILES /t REG_DWORD /d 0 /reg:$view /f
if ($LASTEXITCODE) { throw 'Vulkan ICD registration failed' }
try {
    if ($Hev2Probe) {
        # Collect both results from the same build without sharing device state.
        & ./hev2_raster.exe --dynamic-only
        $dynamicStatus=$LASTEXITCODE
        & ./hev2_raster.exe --integration-only
        $integrationStatus=$LASTEXITCODE
        Write-Host "HEV2 dynamic=$dynamicStatus integration=$integrationStatus"
        $status=if ($integrationStatus) { $integrationStatus } else { $dynamicStatus }
    } else {
        & ./m127_render.exe (Resolve-Path d3d9vk_$Arch.dll).Path m105-original-x86-source.bin
        $status=$LASTEXITCODE
    }
} finally {
    reg.exe delete $key /v $env:VK_DRIVER_FILES /reg:$view /f
}
Get-ChildItem -Filter "*.log" | ForEach-Object { Get-Content $_.FullName -Tail 40 }
if ($status) { throw "$Arch raster failed $status" }
