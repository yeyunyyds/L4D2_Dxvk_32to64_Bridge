// SPDX-License-Identifier: MIT
// Exact original-Host-UID next 0xfffd source admission negative tests.
// An inspect() NEVER installs S3, publishes Host ACK or authorizes V2.
#include "../../experiments/ipc-3.0/direct-span/m105_m_original_host_next_offer_preflight.h"
#include <cassert>
#include <cstdio>
using namespace ldb_m105_next_host_offer;
using namespace ldb_m105_postreset;
using namespace ldb_m105_create_device;
constexpr Key old{77u,9u,1u,0x1212u,0x3434u};
static HostRearmGate ready() {
  HostRearmGate gate;
  assert(gate.initialInstalled(old));
  assert(gate.onRealHostOldEpochDetached(old,2u,true,true));
  assert(gate.onBackendResetReturned(77u,true));
  assert(gate.onRealNewImplicitLinks(77u,true,true,true));
  return gate;
}
static OriginalOffer nextOffer() {
  OriginalOffer offer{};
  assert(makeOffer(77u,17u,0u,0xabcdef012345ULL,9u,2u,true,offer));
  return offer;
}
int main() {
  {
    auto gate=ready();
    auto offer=nextOffer();
    const auto prev=gate.previousVerifiedKeyForNextOffer();
    assert(same(prev,old));
    const auto v=inspect(gate,offer,17u,77u,true,true,true,true,true);
    assert(v.result==Result::CandidateOnlyNeedsS1ComPromotionAndNewS3);
    assert(v.onlyReadOnlyCandidate);
    assert(v.nextEpoch==2u && v.oldHostSource==77u && v.originalUid==17u);
    assert(!v.freshAckProduced && !v.newS3Installed && !v.newComPromoted);
    assert(gate.phase()==Phase::ImplicitReady);
    assert(gate.nextOfferMayEnter(77,9,2));
  }
  {
    HostRearmGate gate;
    assert(gate.initialInstalled(old));
    const auto v=inspect(gate,nextOffer(),17,77,true,true,true,true,true);
    assert(v.result==Result::OldEpochStillLive && !v.onlyReadOnlyCandidate);
    assert(gate.previousVerifiedKeyForNextOffer().source==0u);
  }
  {
    auto gate=ready();
    auto offer=nextOffer();
    assert(inspect(gate,offer,17,77,false,true,true,true,true).result==
           Result::WrongOriginalQueueHead);
    assert(inspect(gate,offer,18,77,true,true,true,true,true).result==
           Result::BadWireOrUid);
    assert(inspect(gate,offer,17,78,true,true,true,true,true).result==
           Result::BadWireOrUid);
    offer.sourceChallenge=0;
    assert(inspect(gate,offer,17,77,true,true,true,true,true).result==
           Result::BadWireOrUid);
  }
  {
    auto gate=ready();
    auto offer=nextOffer();
    offer.expectedDeviceEpoch=1;
    assert(inspect(gate,offer,17,77,true,true,true,true,true).result==
           Result::WrongSourceStreamOrEpoch);
    offer=nextOffer();offer.expectedDeviceEpoch=3;
    assert(inspect(gate,offer,17,77,true,true,true,true,true).result==
           Result::WrongSourceStreamOrEpoch);
    offer=nextOffer();offer.proposedStreamId=10;
    assert(inspect(gate,offer,17,77,true,true,true,true,true).result==
           Result::WrongSourceStreamOrEpoch);
    offer=nextOffer();
    assert(inspect(gate,offer,17,77,true,false,true,true,true).result==
           Result::OriginalHostNotDetached);
  }
  {
    auto gate=ready();
    auto offer=nextOffer();
    assert(inspect(gate,offer,17,77,true,true,false,true,true).result==
           Result::MissingRealBackendOrMappedImplicit);
    assert(inspect(gate,offer,17,77,true,true,true,false,true).result==
           Result::MissingRealBackendOrMappedImplicit);
    assert(inspect(gate,offer,17,77,true,true,true,true,false).result==
           Result::MissingRealBackendOrMappedImplicit);
  }
  std::puts("M105_M_REAL_HOST_NEW_ORIGINAL_FFFD_PREFLIGHT_READONLY_PASS"
    " UID_verified=1 Epoch_source_stream_verified=1"
    " shadow_unpromoted=1 new_S3=0 Host_ACK=0");
}
