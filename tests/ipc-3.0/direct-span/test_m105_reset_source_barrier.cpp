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
    ck(b.admitOriginalCommand(0xfffc,9,true) &&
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
       b.state()==State::Open && b.admitTypedPublicationUnderWriterLock(),
       "authenticated exact UID ACK disarms inside lock BEFORE reopening");
    ck(b.admitOriginalCommand(0x0042,10,true),
       "new original Native writes allowed only after successful commit");
    OriginalSourceWriterBarrier p{};
    ck(p.seal(originalDevice,20,0,true,true,true),
       "second fresh barrier");
    ck(!p.admitOriginalCommand(0x0042,20,true) &&
       p.state()==State::Poisoned &&
       !p.admitTypedPublicationUnderWriterLock() &&
       !p.admitOriginalCommand(0xfffc,20,true),
       "any old Native after seal poisons source, NOT deferred or silently replayed");
    OriginalSourceWriterBarrier repeat{};
    ck(repeat.seal(originalDevice,30,0,true,true,true) &&
       repeat.admitOriginalCommand(0xfffc,30,true),
       "first authenticated Reset opcode allowed once");
    ck(!repeat.admitOriginalCommand(0xfffc,30,true) &&
       repeat.state()==State::Poisoned,
       "duplicate same-UID original Reset cannot retry");
    OriginalSourceWriterBarrier badDisarm{};
    ck(badDisarm.seal(originalDevice,99,0,true,true,true) &&
       badDisarm.admitOriginalCommand(0xfffc,99,true),
       "preparing strict source disarm negative");
    ck(!badDisarm.completeAfterVerifiedAck(originalDevice,99,100,true,true,
       [](){return false;}) &&
       badDisarm.state()==State::Poisoned,
       "unverified Host resource retire disarm cannot reopen writer");
    std::puts("M105_ORIGINAL_RESET_SOURCE_WRITER_BARRIER_PASS "
              "same_mutex=1 command_ctor_gate=1 typed_gate=1 "
              "single_reset_offer=1 exact_uid_ack=1 source_disarm_before_open=1 "
              "postseal_native=terminal no_fake_source_stop=1");
    return 0;
  }catch(const std::exception& e) {
    std::fprintf(stderr,"M105_ORIGINAL_RESET_SOURCE_WRITER_BARRIER_FAIL %s\n",e.what());
    return 1;
  }
}
