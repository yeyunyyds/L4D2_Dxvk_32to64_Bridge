// SPDX-License-Identifier: MIT
#pragma once
// Windows process-shared state primitive for M105; no std::atomic placed in
// mapped memory, no duplicate IPC queue. Tested separately from local CAS.
#include "m105_integration_seam.h"
#if defined(_WIN32)
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <Windows.h>
namespace ldb_m105 {
struct Win32SharedSlotOps {
  static_assert(sizeof(LONG)==sizeof(uint32_t),"Interlocked state must be 32-bit");
  // InterlockedCompareExchange has full memory barrier semantics on Windows.
  // Read using a no-change CAS to synchronize with Client release publish.
  static SlotState acquire(const SlotDescriptor& slot) {
    volatile LONG* state=reinterpret_cast<volatile LONG*>(
        const_cast<uint32_t*>(&slot.state));
    return SlotState(uint32_t(InterlockedCompareExchange(state,0,0)));
  }
  static bool cas(SlotDescriptor& slot,SlotState from,SlotState to) {
    volatile LONG* state=reinterpret_cast<volatile LONG*>(&slot.state);
    const LONG before=static_cast<LONG>(uint32_t(from));
    const LONG after=static_cast<LONG>(uint32_t(to));
    return InterlockedCompareExchange(state,after,before)==before;
  }
  static void publish(const SlotDescriptor& slot) = delete; // no second writer
};
} // namespace ldb_m105
#endif
