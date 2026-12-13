// SPDX-License-Identifier: MIT
// S4 candidate GREEN: backend-only transition after authentic ACK.
// Synthetic control inputs; NO game original backend or Host proof claimed.
#include "m105_original_reset_source_barrier_s4_candidate.h"
#include <cstdint>
#include <cstdio>
using B=ldb_m105_reset::OriginalSourceWriterBarrier;
int main(){
 B x;constexpr uint64_t dev=0x1234;constexpr uint32_t uid=41;
 if(!x.seal(dev,uid,7,true,true,true))return 1;
 if(!x.admitOriginalCommand(0xfffc,uid,true))return 2;
 bool disarmed=false;
 if(!x.completeAfterVerifiedAck(dev,uid,uid+1,true,true,[&]{disarmed=true;return true;})||!disarmed)return 3;
 if(x.state()!=B::State::BackendResetOnly)return 4;
 if(x.admitTypedPublicationUnderWriterLock())return 5;
 // Ordinary old Command must be rejected; it may poison. Therefore probe it
 // in a separate sealed candidate barrier to retain the main test state.
 B native;
 if(!native.seal(dev,uid,7,true,true,true)||
    !native.admitOriginalCommand(0xfffc,uid,true)||
    !native.completeAfterVerifiedAck(dev,uid,uid+1,true,true,[]{return true;}))return 6;
 if(native.admitOriginalCommand(0x120,uid+1,true))return 7;
 if(native.state()!=B::State::Poisoned)return 8;
 if(x.beginAuthorizedBackendReset(dev+1,uid+1,true,true))return 9;
 if(x.beginAuthorizedBackendReset(dev,uid+2,true,true))return 10;
 if(x.beginAuthorizedBackendReset(dev,uid+1,false,true))return 11;
 if(x.beginAuthorizedBackendReset(dev,uid+1,true,false))return 12;
 if(!x.beginAuthorizedBackendReset(dev,uid+1,true,true))return 13;
 if(x.beginAuthorizedBackendReset(dev,uid+1,true,true))return 14;
 if(x.admitTypedPublicationUnderWriterLock())return 15;
 if(x.completeAuthorizedBackendReset(dev,true,true,true,false))return 16;
 if(x.state()!=B::State::Poisoned)return 17;
 // Successful physical reset + new epoch needs a fresh separate candidate.
 B okay;
 if(!okay.seal(dev,uid,7,true,true,true)||
    !okay.admitOriginalCommand(0xfffc,uid,true)||
    !okay.completeAfterVerifiedAck(dev,uid,uid+1,true,true,[]{return true;})||
    !okay.beginAuthorizedBackendReset(dev,uid+1,true,true)||
    !okay.completeAuthorizedBackendReset(dev,true,true,true,true))return 18;
 if(okay.state()!=B::State::Open ||
    !okay.admitTypedPublicationUnderWriterLock())return 19;
 std::puts("S4_M105_BACKEND_RESET_ONLY_CANDIDATE_GREEN old_native=0 old_typed=0 "
           "one_shot=1 failed_backend_poison=1 new_epoch_required=1 "
           "game_runtime_proven=0");
 return 0;
}
