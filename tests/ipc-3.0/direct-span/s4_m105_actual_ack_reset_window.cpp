// SPDX-License-Identifier: MIT
// S4 reproducer for exact pinned M original x86 writer barrier.
// Exit 0 only when the known ACK-before-backend-Reset publication gap exists.
// This does NOT represent successful game Reset, and makes no runtime patch.
#include "m105_original_reset_source_barrier.h"
#include <cstdio>
#include <cstdint>
using Barrier=ldb_m105_reset::OriginalSourceWriterBarrier;
int main() {
  Barrier w{};
  constexpr uint64_t device=0x1234;
  constexpr uint32_t nextUid=41;
  if(!w.seal(device,nextUid,7,true,true,true))return 11;
  if(w.admitTypedPublicationUnderWriterLock())return 12;
  if(!w.admitOriginalCommand(0xfffc,nextUid,true))return 13;
  if(w.admitTypedPublicationUnderWriterLock())return 14;
  bool disarmed=false;
  const bool ack=w.completeAfterVerifiedAck(device,nextUid,nextUid+1,true,true,
    [&] {disarmed=true;return true;});
  if(!ack||!disarmed)return 15;
  // No D3D9 Reset/ResetEx or new-epoch handshake was executed.
  // A correct fail-closed source should remain sealed until backend Reset.
  const bool oldNativeWouldBeAdmitted=w.admitOriginalCommand(0x123u,nextUid+1,true);
  const bool oldTypedWouldBeAdmitted=w.admitTypedPublicationUnderWriterLock();
  if(!oldNativeWouldBeAdmitted || !oldTypedWouldBeAdmitted ||
     w.state()!=Barrier::State::Open)return 16;
  std::puts("S4_M105_ACTUAL_WRITER_ACK_BEFORE_BACKEND_RESET_RED_REPRO=1 "
            "old_native_accepted=1 old_typed_accepted=1 "
            "backend_reset_observed=0 original_game_proven=0");
  return 0;
}
