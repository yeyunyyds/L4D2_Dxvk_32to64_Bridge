// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>

// One client per Host process. Never infer shutdown from gbBridgeRunning:
// the crash callback itself clears that flag.
class Hev2ClientExit {
  std::atomic<bool> received{false};
public:
  void onTerminate() noexcept { received.store(true, std::memory_order_release); }
  bool shouldCheckReport(bool showDuringShutdown) const noexcept {
    return showDuringShutdown || !received.load(std::memory_order_acquire);
  }
};
