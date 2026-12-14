// SPDX-License-Identifier: MIT
// S3 test-only timeout provider for staging original util_semaphore.cpp.
// The real upstream config/global_options.h pulls complete Remix game
// environment, which is deliberately absent in this standalone two-process
// upstream IpcChannel proof. Original NamedSemaphore methods remain original.
#pragma once
#include <windows.h>
class GlobalOptions {
public:
 static DWORD getCommandTimeout() noexcept {return 150;}
 static DWORD getSemaphoreTimeout() noexcept {return 6000;}
};
