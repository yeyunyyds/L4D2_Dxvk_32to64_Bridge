@echo off
setlocal
rem Run from an x64 Native Tools command prompt. Isolate the DLL directory.
pushd "%~dp0.." || exit /b 1
set "OUT=%TEMP%\hev2-host-%RANDOM%-%RANDOM%"
mkdir "%OUT%\HostPlugins" || exit /b 1
set "FLAGS=/nologo /EHsc /std:c++17 /Iplugins\host /Iplugins\backend /Iplugins\sdk\v2 /Iscripts"
cl %FLAGS% /DBUILD_PLUGIN /LD tests\rc4_extension.cpp /Fo"%OUT%\probe.obj" /Fe"%OUT%\HostPlugins\Probe.dll" /link /IMPLIB:"%OUT%\probe.lib" || exit /b 1
cl %FLAGS% tests\rc4_extension.cpp /Fo"%OUT%\host.obj" /Fe"%OUT%\host.exe" || exit /b 1
cl %FLAGS% tests\hev2_host.cpp /Fo"%OUT%\manager.obj" /Fe"%OUT%\manager.exe" || exit /b 1
> "%OUT%\HostPlugins\plugins.txt" echo Probe.dll 3
"%OUT%\manager.exe" || exit /b 1
"%OUT%\host.exe" || exit /b 1
popd
exit /b 0
