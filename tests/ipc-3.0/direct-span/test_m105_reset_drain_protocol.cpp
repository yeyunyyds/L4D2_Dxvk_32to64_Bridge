// SPDX-License-Identifier: MIT
// Source-only two-party original-FIFO Reset epoch control. No real game
// hooks or backend Reset are implemented by this test.
#include "../../../experiments/ipc-3.0/direct-span/m105_original_reset_drain_protocol.h"
#include <cstdio>
#include <stdexcept>
namespace P=ldb_m105_reset;
using ldb_m105::DeviceKey;
static void ck(bool b,const char* message) {
  if(!b)throw std::runtime_error(message);
}
int main() {
  try {
    const DeviceKey key{0x123456781ULL,7,2,0x9998ULL};
    P::OriginalDrainOffer o{};
    ck(!P::makeOffer(key,42,0,0,17,false,true,o),
       "original Client writer fence cannot be guessed");
    ck(!P::makeOffer(key,42,0,0,17,true,false,o),
       "live source receipts cannot be discarded on Reset");
    ck(P::makeOffer(key,42,0,0,17,true,true,o),
       "UID0/ordinal0 allowed for one exact original Reset control");
    ck(sizeof(o)==72 && P::validOffer(o,0,42,key),
       "canonical Reset offer same 72-byte x86/x64 wire");
    ck(!P::validOffer(o,1,42,key) && !P::validOffer(o,0,43,key),
       "unowned original command UID or wrong source device refused");
    auto bad=o;bad.canonicalFingerprint^=1;
    ck(!P::validOffer(bad,0,42,key),"canonical M100 fingerprint mismatched");
    bad=o;bad.nextEpoch=5;
    ck(!P::validOffer(bad,0,42,key),"cannot skip device epochs");
    bad=o;bad.reserved=1;
    ck(!P::validOffer(bad,0,42,key),"future control flags fail closed");
    bad=o;bad.sourceChallenge=0;
    ck(!P::validOffer(bad,0,42,key),"challenge cannot be zero");
    DeviceKey max=key;max.deviceEpoch=UINT32_MAX;
    ck(!P::makeOffer(max,42,0,0,17,true,true,o),
       "epoch overflow cannot be wrapped or revived");
    ck(P::makeOffer(key,42,0,0,17,true,true,o),
       "original control restored");
    P::OriginalDrainAccept ack{};
    ck(!P::makeAcceptAfterVerifiedHostDetach(
          o,0,42,key,false,true,ack),
       "not owning the original Host FIFO head forbids ACK");
    ck(!P::makeAcceptAfterVerifiedHostDetach(
          o,0,42,key,true,false,ack),
       "Host source-stop/loan/S3 proof missing forbids ACK");
    ck(!P::makeAcceptAfterVerifiedHostDetach(
          o,1,42,key,true,true,ack),
       "wrong owned original UID must not forge ACK");
    ck(P::makeAcceptAfterVerifiedHostDetach(
          o,0,42,key,true,true,ack),
       "exact completed Host teardown can acknowledge original UID");
    uint32_t nextEpoch=44;
    ck(!P::verifyAccept(o,ack,0,false,key,&nextEpoch) && !nextEpoch,
       "copied reply without authentic original Bridge_Response denied");
    ck(!P::verifyAccept(o,ack,1,true,key,&nextEpoch),
       "foreign response UID never authorizes Reset");
    ck(P::verifyAccept(o,ack,0,true,key,&nextEpoch) &&
       nextEpoch==key.deviceEpoch+1,
       "authenticated exact UID+challenge+old identity advances one epoch");
    auto forged=ack;forged.echoedChallenge++;
    ck(!P::verifyAccept(o,forged,0,true,key,&nextEpoch) &&
       nextEpoch==0,"old control reply challenge cannot be replayed");
    forged=ack;forged.oldHostDeviceId++;
    ck(!P::verifyAccept(o,forged,0,true,key,&nextEpoch),
       "ACK must bind original Host-local device identity");
    forged=ack;forged.nextEpoch++;
    ck(!P::verifyAccept(o,forged,0,true,key,&nextEpoch),
       "Host ACK cannot skip an epoch");
    forged=ack;forged.originalCommandOrdinal++;
    ck(!P::verifyAccept(o,forged,0,true,key,&nextEpoch),
       "Present resets ordinals, but exact control ordinal still binds ACK");
    DeviceKey altered=key;altered.hostDeviceId++;
    ck(!P::verifyAccept(o,ack,0,true,altered,&nextEpoch),
       "old Host ACK never transfers to another device");
    P::OriginalDrainOffer another{};
    ck(P::makeOffer(key,42,8,0,18,true,true,another),
       "new UID with frame-local ordinal0 has independent challenge");
    ck(!P::verifyAccept(another,ack,0,true,key,&nextEpoch) &&
       !P::verifyAccept(another,ack,8,true,key,&nextEpoch),
       "stale ACK for earlier ordered command rejected");
    std::puts("M105_ORIGINAL_RESET_DRAIN_PROTOCOL_PASS "
              "uid_ack=1 challenge=1 epoch_plus_one=1 "
              "no_live_receipts=1 source_stop=1 host_s3_required=1 "
              "game_reset_not_activated=1");
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"M105_ORIGINAL_RESET_DRAIN_PROTOCOL_FAIL %s\n",e.what());
    return 1;
  }
}
