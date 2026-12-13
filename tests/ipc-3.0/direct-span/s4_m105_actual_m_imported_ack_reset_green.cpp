// SPDX-License-Identifier: MIT
// S4: genuine imported M #76 OriginalSourceWriterBarrier, NOT S4 copied candidate.
// Native fixture only; authenticated flags are hypothetical, not gameplay proof.
#include "m105_original_reset_source_barrier.h"
#include <cstdint>
#include <cstdio>
using B=ldb_m105_reset::OriginalSourceWriterBarrier;
constexpr uint64_t Device=0xABCDEF01ull;
constexpr uint32_t OfferUid=71;
constexpr uint16_t ResetOpcode=0x191, ResetExOpcode=0x192;
bool ready(B& b) {
  if(!b.seal(Device,OfferUid,3,true,true,true))return false;
  if(!b.admitOriginalCommand(0xfffc,OfferUid,true))return false;
  if(!b.completeAfterVerifiedAck(Device,OfferUid,OfferUid+1,true,true,[]{return true;}))return false;
  return b.state()==B::State::BackendResetOnly && !b.admitTypedPublicationUnderWriterLock();
}
int main() {
  B b;
  if(!ready(b))return 1;
  if(b.admitOriginalCommand(ResetOpcode,OfferUid+1,true,Device+1,ResetOpcode,ResetExOpcode))
    return 2;
  if(b.state()!=B::State::Poisoned)return 3;
  B stale;
  if(!ready(stale))return 4;
  if(stale.admitOriginalCommand(ResetOpcode,OfferUid+2,true,Device,ResetOpcode,ResetExOpcode))
    return 5;
  if(stale.state()!=B::State::Poisoned)return 6;
  B absentOpcode;
  if(!ready(absentOpcode))return 7;
  if(absentOpcode.admitOriginalCommand(ResetOpcode,OfferUid+1,true,Device,0,ResetExOpcode))
    return 8;
  B noLock;
  if(!ready(noLock))return 9;
  if(noLock.admitOriginalCommand(ResetOpcode,OfferUid+1,false,Device,ResetOpcode,ResetExOpcode))
    return 10;
  B native;
  if(!ready(native))return 11;
  if(native.admitOriginalCommand(0x40,OfferUid+1,true,Device,ResetOpcode,ResetExOpcode))
    return 12;
  if(native.state()!=B::State::Poisoned)return 13;
  B okay;
  if(!ready(okay))return 14;
  if(!okay.admitOriginalCommand(ResetExOpcode,OfferUid+1,true,Device,ResetOpcode,ResetExOpcode))
    return 15;
  if(okay.state()!=B::State::BackendResetPublished ||
     okay.admitTypedPublicationUnderWriterLock())return 16;
  // Publication single-shot: a second Reset is forbidden and poisons.
  B repeat;
  if(!ready(repeat)||
     !repeat.admitOriginalCommand(ResetOpcode,OfferUid+1,true,Device,ResetOpcode,ResetExOpcode))
    return 17;
  if(repeat.admitOriginalCommand(ResetOpcode,OfferUid+2,true,Device,ResetOpcode,ResetExOpcode)||
     repeat.state()!=B::State::Poisoned)return 18;
  B invalidReply;
  if(!ready(invalidReply)||
     !invalidReply.admitOriginalCommand(ResetOpcode,OfferUid+1,true,Device,ResetOpcode,ResetExOpcode))
    return 19;
  if(invalidReply.completeAfterVerifiedBackendReset(Device,OfferUid+1,OfferUid+2,false,true)||
     invalidReply.state()!=B::State::Poisoned)return 20;
  if(!okay.completeAfterVerifiedBackendReset(Device,OfferUid+1,OfferUid+2,true,true)||
     okay.state()!=B::State::Open || !okay.admitTypedPublicationUnderWriterLock())
    return 21;
  std::puts("S4_M105_ACTUAL_M_IMPORTED_BACKEND_RESET_ONLY_GREEN "
            "old_command_blocked=1 typed_blocked=1 wrong_device_uid_lock_rejected=1 "
            "reset_ex_once=1 double_reset_poison=1 failed_reply_poison=1 "
            "actual_game_reset_proven=0 visible_pixels_proven=0");
  return 0;
}
