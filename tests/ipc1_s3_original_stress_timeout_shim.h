// SPDX-License-Identifier: MIT
#pragma once
#include <windows.h>
// Deterministic, finite, TEST ONLY command/data queue stress timeout settings.
// Original NVIDIA source files and algorithm unchanged.
class GlobalOptions {
public:
  static DWORD getCommandTimeout() noexcept { return 100; }
  static DWORD getSemaphoreTimeout() noexcept { return 70; }
  static DWORD getCommandRetries() noexcept { return 180; }
};
