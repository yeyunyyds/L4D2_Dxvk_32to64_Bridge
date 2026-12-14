// SPDX-License-Identifier: MIT
// Sidecar: finite waits only. This never patches NVIDIA source.
#pragma once
#include <windows.h>
class GlobalOptions {
public:
 static DWORD getCommandTimeout() noexcept { return 100; }
 static DWORD getSemaphoreTimeout() noexcept { return 70; }
 static DWORD getCommandRetries() noexcept { return 2; }
};
