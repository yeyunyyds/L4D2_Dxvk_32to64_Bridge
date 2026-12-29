// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <cstdio>
#include <windows.h>

namespace noabort {
using Counter = std::atomic<unsigned>;
static_assert(Counter::is_always_lock_free);
struct Record {
  Counter sequence{}, owner{}, caller{}, uid{}, blockLow{}, blockHigh{}, records{}, bytes{}, tick{};
  Counter stack[10]{};
};
inline Record recent[8]{};
inline Counter total{}, stale{}, overlaps{};
inline const char* variant =
#ifdef LDB_NOABORT_C
  "C";
#else
  "B";
#endif

template<typename Print>
void dump(Print print) {
  print("M125_NOABORT_%s foreign=%u stale_attempts=%u overlap_observations=%u\n",
        variant, total.load(), stale.load(), overlaps.load());
  for (auto& r : recent) {
    const unsigned id = r.sequence.load();
    if (!id) continue;
    unsigned frames[10]{};
    for (int i=0; i<10; ++i) frames[i]=r.stack[i].load();
    const unsigned owner=r.owner.load(), caller=r.caller.load(), tick=r.tick.load();
    const unsigned uid=r.uid.load(), hi=r.blockHigh.load(), lo=r.blockLow.load();
    const unsigned records=r.records.load(), bytes=r.bytes.load();
    if (id!=r.sequence.load()) continue;
    print("M125_REVOKE n=%u tick=%u owner=%u caller=%u grant_uid=%u grant_block=%08x%08x grant_records=%u grant_bytes=%u stack=",
          id,tick,owner,caller,uid,hi,lo,records,bytes);
    for (unsigned frame : frames) if (frame) print(" %08x",frame);
    print("\n");
  }
}
}
