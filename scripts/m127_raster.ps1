# SPDX-License-Identifier: MIT
$ErrorActionPreference='Stop'
function Get-CheckedArchive($url,$name,$hash) {
    Invoke-WebRequest -MaximumRetryCount 4 -RetryIntervalSec 3 -Uri $url -OutFile $name
    if ((Get-FileHash $name).Hash -ne $hash) { throw "Unexpected digest for $name" }
}
Get-CheckedArchive 'https://sdk.lunarg.com/sdk/download/1.4.328.1/windows/VulkanRT-X64-1.4.328.1-Components.zip' 'rt.zip' '293efbb2c11e60429df7770f40e3c5c811a7fa42af81de0cc41e8718ddb2b373'
Expand-Archive rt.zip rt
Copy-Item rt/*/x86/vulkan-1.dll .
Get-CheckedArchive 'https://github.com/pal1000/mesa-dist-win/releases/download/26.3.3/mesa3d-26.3.3-release-msvc.7z' 'mesa.7z' '13e1eac06eae95235d9fc539479e76249aae620073db2a9f3724c25a4d92f48c'
7z x mesa.7z 'x86/*' -omesa | Out-Null
if ($LASTEXITCODE) { throw 'Mesa extraction failed' }
$env:VK_DRIVER_FILES=(Resolve-Path 'mesa/x86/lvp_icd.x86.json').Path
$env:VK_ICD_FILENAMES=$env:VK_DRIVER_FILES
$env:PATH="$pwd\mesa\x86;$env:PATH"
$env:DXVK_LOG_PATH="$pwd"
$env:DXVK_LOG_LEVEL="debug"
$env:VK_LOADER_DEBUG="error,warn,driver"
$env:LP_NUM_THREADS="2"
Get-ChildItem vulkan-1.dll,mesa/x86/vulkan_lvp.dll
# Elevated Windows runners can ignore VK_DRIVER_FILES. Register only the
# pinned test ICD in the runner's 32-bit view for this invocation.
$key='HKLM\SOFTWARE\Khronos\Vulkan\Drivers'
reg.exe add $key /v $env:VK_DRIVER_FILES /t REG_DWORD /d 0 /reg:32 /f
if ($LASTEXITCODE) { throw 'Win32 ICD registration failed' }
try {
    & ./m127_render.exe (Resolve-Path d3d9vk_x86.dll).Path m105-original-x86-source.bin
    $status=$LASTEXITCODE
} finally {
    reg.exe delete $key /v $env:VK_DRIVER_FILES /reg:32 /f
}
Get-ChildItem -Filter "*.log" | ForEach-Object { Get-Content $_.FullName -Tail 40 }
if ($status) { throw "x86 direct-span raster failed $status" }
