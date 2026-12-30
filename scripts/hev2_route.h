// SPDX-License-Identifier: MIT
#pragma once
#include "hev2_present.h"
#include <atomic>

namespace ldb_host {
// Shared by device and explicit swapchain paths, independent of wrapping IPC UID.
inline std::atomic<uint64_t> nextPresentId{1};

template<class Native, class Fault>
int32_t routePresent(LDBPresentHandlerV2 handler, uint32_t deviceId, uint32_t uid,
                     void* device, void* chain, uint32_t flags, Native native, Fault fault) {
  if (!handler || !deviceId || !device) return native();
  struct Once {
    Native& native;
    bool called = false;
    int32_t result = -2147467259; // E_FAIL during re-entry
    static int32_t run(void* ctx) {
      auto& self = *static_cast<Once*>(ctx);
      if (!self.called) {
        self.called = true;
        self.result = self.native();
      }
      return self.result;
    }
  } once{native};
  const LDBPresentCallV2 call{sizeof(LDBPresentCallV2), deviceId, uid, flags,
    nextPresentId.fetch_add(1, std::memory_order_relaxed), device, chain, &once, Once::run};
  try { handler(&call); } catch (...) { fault(); }
  return Once::run(&once);
}
}
