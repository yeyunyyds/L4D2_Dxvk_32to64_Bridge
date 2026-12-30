// SPDX-License-Identifier: MIT
#pragma once
#include "hev2_present.h"
#include <atomic>

namespace ldb_host {
inline LDBPresentBatchV2 outputBatch=nullptr;
// Shared by device and explicit swapchain paths, independent of wrapping IPC UID.
inline std::atomic<uint64_t> nextPresentId{1};

template<class Native, class Fault>
int32_t routePresent(LDBPresentHandlerV2 handler, uint32_t deviceId, uint32_t uid,
                     void* device, void* chain, uint32_t flags, Native native, Fault fault, LDBPresentBatchV2 batch=nullptr) {
  if (!handler || !deviceId || !device) return native();
  struct Once {
    Native& native;
    LDBPresentBatchV2 batch;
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
    static int32_t repeat(void* ctx, uint32_t count) {
      auto& self = *static_cast<Once*>(ctx);
      if (!count || count > 4) return -2147024809; // E_INVALIDARG
      if (self.called) return self.result;
      return self.batch(count, ctx, run);
    }
  } once{native,batch};
  const LDBPresentCallV2 call{sizeof(LDBPresentCallV2), deviceId, uid, flags,
    nextPresentId.fetch_add(1, std::memory_order_relaxed), device, chain, &once, Once::run,
    batch ? Once::repeat : nullptr};
  try { handler(&call); } catch (...) { fault(); }
  return Once::run(&once);
}
}
