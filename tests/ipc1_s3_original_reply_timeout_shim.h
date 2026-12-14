// SPDX-License-Identifier: MIT
#pragma once
#include <windows.h>
// Test-only fixed ORIGINAL NVIDIA wait/response finite retry settings.
class GlobalOptions {
public:
 static DWORD getCommandTimeout() noexcept {return 60;}
 static DWORD getSemaphoreTimeout() noexcept {return 70;}
 static DWORD getCommandRetries() noexcept {return 2;}
 static bool getInfiniteRetries() noexcept {return false;}
};
