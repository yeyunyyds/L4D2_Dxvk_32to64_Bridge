// SPDX-License-Identifier: MIT
// Original DeviceBridge command constructor and typed PSCS share one
// source-seal protocol under the same x86 writer mutex (portable test).
#include "../../../experiments/ipc-3.0/direct-span/m105_original_reset_source_barrier.h"
#include <stdexcept>
#include <cstdio>
using ldb_m105_reset::OriginalSourceWriterBarrier;
using State=OriginalSourceWriterBarrier::State;
static void ck(bool v,const char* why) {
  if(!v)throw std::runtime_error(why);
}
int main() {
  try {
    const uint64_t originalDevice=0x8877ULL;
    OriginalSourceWriterBarrier b{};
    ck(b.state()==State::Open && b.admitTypedPublicationUnderWriterLock(),
       "ordinary D3D9 and typed PSCS initially allowed");
    ck(b.admitOriginalCommand(0x0042,2,true),
       "ordinary native Command constructor initially allowed");
    ck(!b.seal(originalDevice,9,5,false,true,true),
       "original writer mutex MUST be held");
    ck(!b.seal(originalDevice,9,5,true,false,true),
       "pending old ordered bytes MUST be flushed first");
    ck(!b.seal(originalDevice,9,5,true,true,false),
       "outstanding original Client receipt/tombstone forbids Reset");
    ck(!b.seal(originalDevice,UINT32_MAX,5,true,true,true),
       "invalid original next UID cannot start Reset");
    ck(b.seal(originalDevice,9,5,true,true,true) &&
       b.matchesSource(originalDevice) && b.resetOfferUid()==9 &&
       b.priorOrdinal()==5 && !b.admitTypedPublicationUnderWriterLock(),
       "same original writer seal freezes typed MUP1 publication");
    ck(!b.seal(originalDevice,9,5,true,true,true),
       "one source reset fence per authenticated device");
    ck(!b.completeAfterVerifiedAck(originalDevice,9,10,true,true,[](){return true;}),
       "ACK cannot be committed before original Reset offer is published");
    ck(b.admitOriginalCommand(0xfffc,9,true,originalDevice) &&
       b.state()==State::OfferPublished,
       "exact one 0xfffc Reset Offer is the sole allowed post-seal command");
    ck(!b.completeAfterVerifiedAck(originalDevice,9,10,false,true,[](){return true;}),
       "copied Host ACK without original Bridge_Response denied");
    ck(!b.completeAfterVerifiedAck(originalDevice,9,11,true,true,[](){return true;}),
       "interleaved original Command uid after sealing denied");
    ck(!b.completeAfterVerifiedAck(originalDevice+1,9,10,true,true,[](){return true;}),
       "wrong source device never unlocks original writer");
    int n=0;
    ck(b.completeAfterVerifiedAck(originalDevice,9,10,true,true,
           [&](){++n;return true;}) && n==1 &&
       b.state()==State::BackendResetOnly && !b.admitTypedPublicationUnderWriterLock(),
       "authenticated drain ACK must NOT open source before backend Reset");
    ck(b.admitOriginalCommand(0x0030,10,true,originalDevice,0x0030,0x0031) &&
       b.state()==State::BackendResetPublished && !b.admitTypedPublicationUnderWriterLock(),
       "only same-source backend Reset opcode after 0xfffc");
    ck(b.canCompleteAfterVerifiedBackendReset(originalDevice,10,11,true,true) &&
       !b.canCompleteAfterVerifiedBackendReset(originalDevice,11,11,true,true) &&
       !b.canCompleteAfterVerifiedBackendReset(originalDevice,10,11,false,true) &&
       b.state()==State::BackendResetPublished,
       "read-only backend UID preflight must not clear Source or Writer");
    ck(b.completeAfterVerifiedBackendReset(originalDevice,10,11,true,true) &&
       b.state()==State::Open && b.admitTypedPublicationUnderWriterLock(),
       "only UID verified backend Reset success unlocks original writer");
    ck(b.admitOriginalCommand(0x0042,11,true),
       "new Native may publish only after backend Reset");
    OriginalSourceWriterBarrier rawControl{};
    ck(!rawControl.admitOriginalCommand(0xfffc,3,true,originalDevice) &&
       rawControl.state()==State::Poisoned,
       "unsealed raw 0xfffc cannot forge authenticated producer STOP");
    OriginalSourceWriterBarrier otherSource{};
    ck(otherSource.seal(originalDevice,35,0,true,true,true) &&
       !otherSource.admitOriginalCommand(0xfffc,35,true,originalDevice+1) &&
       otherSource.state()==State::Poisoned,
       "wrong original device cannot publish a sealed 0xfffc");
    OriginalSourceWriterBarrier badUid{};
    ck(badUid.seal(originalDevice,36,0,true,true,true) &&
       !badUid.admitOriginalCommand(0xfffc,37,true,originalDevice) &&
       badUid.state()==State::Poisoned,
       "wrong original UID cannot authorize 0xfffc even if source matches");
    OriginalSourceWriterBarrier overflow{};
    ck(!overflow.seal(originalDevice,UINT32_MAX-1,0,true,true,true),
       "source must reserve one more original UID for actual backend Reset");
    OriginalSourceWriterBarrier p{};
    ck(p.seal(originalDevice,20,0,true,true,true),
       "second fresh barrier");
    ck(!p.admitOriginalCommand(0x0042,20,true) &&
       p.state()==State::Poisoned &&
       !p.admitTypedPublicationUnderWriterLock() &&
       !p.admitOriginalCommand(0xfffc,20,true,originalDevice),
       "any old Native after seal poisons source, NOT deferred or silently replayed");
    OriginalSourceWriterBarrier repeat{};
    ck(repeat.seal(originalDevice,30,0,true,true,true) &&
       repeat.admitOriginalCommand(0xfffc,30,true,originalDevice),
       "first authenticated Reset opcode allowed once");
    ck(!repeat.admitOriginalCommand(0xfffc,30,true,originalDevice) &&
       repeat.state()==State::Poisoned,
       "duplicate same-UID original Reset cannot retry");
    OriginalSourceWriterBarrier badDisarm{};
    ck(badDisarm.seal(originalDevice,99,0,true,true,true) &&
       badDisarm.admitOriginalCommand(0xfffc,99,true,originalDevice),
       "preparing strict source disarm negative");
    ck(!badDisarm.completeAfterVerifiedAck(originalDevice,99,100,true,true,
       [](){return false;}) &&
       badDisarm.state()==State::Poisoned,
       "unverified Host resource retire disarm cannot reopen writer");
    OriginalSourceWriterBarrier s4{};
    ck(s4.seal(originalDevice,40,0,true,true,true) &&
       s4.admitOriginalCommand(0xfffc,40,true,originalDevice) &&
       s4.completeAfterVerifiedAck(originalDevice,40,41,true,true,[](){return true;})
       && s4.state()==State::BackendResetOnly &&
       !s4.admitTypedPublicationUnderWriterLock(),
       "S4 RED: old ACK must leave all typed writes sealed");
    ck(!s4.admitOriginalCommand(0x0042,41,true,originalDevice,0x0030,0x0031) &&
       s4.state()==State::Poisoned,
       "S4 RED: old Native after ACK poisons, no publish");
    OriginalSourceWriterBarrier wrong{};
    ck(wrong.seal(originalDevice,50,0,true,true,true) &&
       wrong.admitOriginalCommand(0xfffc,50,true,originalDevice) &&
       wrong.completeAfterVerifiedAck(originalDevice,50,51,true,true,[](){return true;}) &&
       !wrong.admitOriginalCommand(0x0030,51,true,originalDevice+1,0x0030,0x0031)
       && wrong.state()==State::Poisoned,"wrong source Reset refused");
    OriginalSourceWriterBarrier failed{};
    ck(failed.seal(originalDevice,60,0,true,true,true) &&
       failed.admitOriginalCommand(0xfffc,60,true,originalDevice) &&
       failed.completeAfterVerifiedAck(originalDevice,60,61,true,true,[](){return true;}) &&
       failed.admitOriginalCommand(0x0031,61,true,originalDevice,0x0030,0x0031) &&
       !failed.completeAfterVerifiedBackendReset(originalDevice,61,62,false,true) &&
       failed.state()==State::Poisoned,"failed backend Reset never opens");
    std::puts("M105_S4_ACK_BEFORE_BACKEND_RESET_GREEN native_blocked=1 "
              "typed_blocked=1 wrong_device=1 backend_reply_required=1");
    std::puts("M105_ORIGINAL_RESET_SOURCE_WRITER_BARRIER_PASS "
              "same_mutex=1 command_ctor_gate=1 typed_gate=1 "
              "single_reset_offer=1 exact_uid_ack=1 backend_reset_only=1 reserved_control=1 "
              "postseal_native=terminal no_fake_source_stop=1");
    return 0;
  }catch(const std::exception& e) {
    std::fprintf(stderr,"M105_ORIGINAL_RESET_SOURCE_WRITER_BARRIER_FAIL %s\n",e.what());
    return 1;
  }
}
