// SPDX-License-Identifier: MIT
// Independent M admission kernel regression, NOT game-path execution.
#include "../../experiments/ipc-3.0/direct-span/m105_m_postreset_rearm_gate.h"
#include <cassert>
#include <cstdio>
using namespace ldb_m105_postreset;
constexpr Key old{77u,77u,1u,0x1234u,0x4567u};
constexpr Key next{77u,77u,2u,0x8989u,0x9797u};
constexpr Key third{77u,77u,3u,0x9999u,0xaaaaU};
static void clientToRebuilt(ClientRearmGate& c) {
  assert(c.initialArmed(old));
  assert(c.originalV2Authorized(old));
  assert(c.onAuthenticatedOldDrain(old,2,true));
  assert(!c.originalV2Authorized(old));
  assert(c.onOriginalBackendResult(true,true,true));
  assert(c.onRealClientImplicitRebuild(true,true,true));
  assert(!c.originalV2Authorized(old));
}
static void hostToRebuilt(HostRearmGate& h) {
  assert(h.initialInstalled(old));
  assert(h.currentHostOwner(old));
  assert(h.onRealHostOldEpochDetached(old,2,true,true));
  assert(!h.currentHostOwner(old));
  assert(h.onBackendResetReturned(77,true));
  assert(h.onRealNewImplicitLinks(77,true,true,true));
  assert(h.nextOfferMayEnter(77,77,2));
  assert(!h.nextOfferMayEnter(77,77,1));
}
int main() {
  { // Real one-way epoch advances only after independent proofs on both ends.
    ClientRearmGate c;HostRearmGate h;
    clientToRebuilt(c);hostToRebuilt(h);
    assert(c.onActualOriginalOffer(77,77,2,814,0x112233));
    assert(!c.originalV2Authorized(next));
    assert(h.onActualNewS3AndDxvkInstalled(next,true,true,true));
    assert(!h.nextOfferMayEnter(77,77,2));
    assert(c.onAuthenticatedNewHostAccept(next,814,0x112233,true));
    assert(c.originalV2Authorized(next) && !c.originalV2Authorized(old));
    assert(h.currentHostOwner(next) && !h.currentHostOwner(old));
    assert(c.onAuthenticatedOldDrain(next,3,true));
    assert(c.onOriginalBackendResult(true,true,true));
    assert(c.onRealClientImplicitRebuild(true,true,true));
    assert(c.onActualOriginalOffer(77,77,3,915,0x998877));
    assert(c.onAuthenticatedNewHostAccept(third,915,0x998877,true));
    assert(c.originalV2Authorized(third));
    assert(h.onRealHostOldEpochDetached(next,3,true,true));
    assert(h.onBackendResetReturned(77,true));
    assert(h.onRealNewImplicitLinks(77,true,true,true));
    assert(h.onActualNewS3AndDxvkInstalled(third,true,true,true));
  }
  {ClientRearmGate c;assert(!c.onActualOriginalOffer(77,77,2,1,1));
   assert(c.phase()==Phase::Poisoned);assert(!c.originalV2Authorized(old));}
  {ClientRearmGate c;assert(!c.initialArmed(Key{77,77,2,1,2}));
   assert(c.phase()==Phase::Poisoned);}
  {ClientRearmGate c;assert(c.initialArmed(old));
   assert(!c.onAuthenticatedOldDrain(old,2,false));
   assert(c.phase()==Phase::Poisoned);}
  {ClientRearmGate c;assert(c.initialArmed(old));
   assert(!c.onAuthenticatedOldDrain(old,3,true));}
  {ClientRearmGate c;assert(c.initialArmed(old));
   assert(!c.onAuthenticatedOldDrain(Key{88,77,1,0x1234,0x4567},2,true));}
  {ClientRearmGate c;assert(c.initialArmed(old));
   assert(c.onAuthenticatedOldDrain(old,2,true));
   assert(!c.onOriginalBackendResult(false,true,true));}
  {ClientRearmGate c;assert(c.initialArmed(old));
   assert(c.onAuthenticatedOldDrain(old,2,true));
   assert(!c.onOriginalBackendResult(true,false,true));}
  {ClientRearmGate c;assert(c.initialArmed(old));
   assert(c.onAuthenticatedOldDrain(old,2,true));
   assert(!c.onOriginalBackendResult(true,true,false));}
  {ClientRearmGate c;assert(c.initialArmed(old));
   assert(c.onAuthenticatedOldDrain(old,2,true));
   assert(c.onOriginalBackendResult(true,true,true));
   assert(!c.onRealClientImplicitRebuild(false,true,true));}
  {ClientRearmGate c;assert(c.initialArmed(old));
   assert(c.onAuthenticatedOldDrain(old,2,true));
   assert(c.onOriginalBackendResult(true,true,true));
   assert(!c.onRealClientImplicitRebuild(true,true,false));}
  {ClientRearmGate c;clientToRebuilt(c);
   assert(!c.onActualOriginalOffer(77,77,1,814,123));}
  {ClientRearmGate c;clientToRebuilt(c);
   assert(!c.onActualOriginalOffer(77,77,2,UINT32_MAX,123));}
  {ClientRearmGate c;clientToRebuilt(c);
   assert(c.onActualOriginalOffer(77,77,2,814,123));
   assert(!c.onAuthenticatedNewHostAccept(next,815,123,true));}
  {ClientRearmGate c;clientToRebuilt(c);
   assert(c.onActualOriginalOffer(77,77,2,814,123));
   assert(!c.onAuthenticatedNewHostAccept(next,814,124,true));}
  {ClientRearmGate c;clientToRebuilt(c);
   assert(c.onActualOriginalOffer(77,77,2,814,123));
   assert(!c.onAuthenticatedNewHostAccept(next,814,123,false));}
  {ClientRearmGate c;clientToRebuilt(c);
   assert(c.onActualOriginalOffer(77,77,2,814,123));
   assert(!c.onAuthenticatedNewHostAccept(Key{77,77,2,old.sessionNonce,999},814,123,true));}
  {ClientRearmGate c;clientToRebuilt(c);
   assert(c.onActualOriginalOffer(77,77,2,814,123));
   assert(!c.onAuthenticatedNewHostAccept(Key{77,77,2,999,old.hostDeviceId},814,123,true));}
  {HostRearmGate h;assert(!h.initialInstalled(Key{77,77,2,1,2}));}
  {HostRearmGate h;assert(h.initialInstalled(old));
   assert(!h.onRealHostOldEpochDetached(old,2,true,false));}
  {HostRearmGate h;assert(h.initialInstalled(old));
   assert(!h.onRealHostOldEpochDetached(old,3,true,true));}
  {HostRearmGate h;assert(h.initialInstalled(old));
   assert(h.onRealHostOldEpochDetached(old,2,true,true));
   assert(!h.onBackendResetReturned(77,false));}
  {HostRearmGate h;assert(h.initialInstalled(old));
   assert(h.onRealHostOldEpochDetached(old,2,true,true));
   assert(h.onBackendResetReturned(77,true));
   assert(!h.onRealNewImplicitLinks(77,false,true,true));}
  {HostRearmGate h;assert(h.initialInstalled(old));
   assert(h.onRealHostOldEpochDetached(old,2,true,true));
   assert(h.onBackendResetReturned(77,true));
   assert(!h.onRealNewImplicitLinks(77,true,true,false));}
  {HostRearmGate h;hostToRebuilt(h);
   assert(!h.onActualNewS3AndDxvkInstalled(Key{77,77,1,0x999,0xaaa},true,true,true));}
  {HostRearmGate h;hostToRebuilt(h);
   assert(!h.onActualNewS3AndDxvkInstalled(next,true,false,true));}
  {HostRearmGate h;hostToRebuilt(h);
   assert(!h.onActualNewS3AndDxvkInstalled(next,true,true,false));}
  { // Prior original StreamKey is intentionally unreadable before local
    // implicit readiness, and no postreset Offer is allowed before backend.
    ClientRearmGate c;
    assert(c.previousVerifiedKeyForReoffer().source==0);
    assert(c.initialArmed(old));
    assert(c.previousVerifiedKeyForReoffer().source==0);
    assert(c.onAuthenticatedOldDrain(old,2,true));
    assert(c.previousVerifiedKeyForReoffer().source==0);
    assert(c.onOriginalBackendResult(true,true,true));
    assert(c.previousVerifiedKeyForReoffer().source==0);
    assert(c.onRealClientImplicitRebuild(true,true,true));
    const Key oldActual=c.previousVerifiedKeyForReoffer();
    assert(same(oldActual,old));
    assert(c.onActualOriginalOffer(old.source,old.stream,2,944,0xabcdef));
    assert(c.previousVerifiedKeyForReoffer().source==0);
  }
  { // oldEpoch MAX-1 cannot issue terminal MAX epoch: fail closed.
    constexpr Key nearMax{77u,77u,UINT32_MAX-1,9u,10u};
    ClientRearmGate c;
    // After the initial real epoch, test a prior authenticated ledger state
    // at a large epoch using genuine monotonic advance only. Here the
    // initial epoch requirement rejects any invented jump to MAX-1.
    assert(!c.initialArmed(nearMax));
    assert(!validNextEpoch(nearMax.epoch,UINT32_MAX));
    assert(!validNextEpoch(UINT32_MAX,0));
    assert(!validNextEpoch(1,3));
    assert(validNextEpoch(1,2));
    assert(validNextEpoch(UINT32_MAX-2,UINT32_MAX-1));
  }
  { // HOST-only true old 0xfffc response UID: no guess from source wire
    // fields, frame-local Command ordinal, or synthetic second Offer.
    HostRearmGate h;
    assert(h.authenticatedOldDrainUidForNextOffer()==UINT32_MAX);
    assert(h.initialInstalled(old));
    assert(h.authenticatedOldDrainUidForNextOffer()==UINT32_MAX);
    assert(h.onRealHostOldEpochDetached(old,2,true,true));
    assert(h.authenticatedOldDrainUidForNextOffer()==UINT32_MAX);
    assert(h.onGenuineOldHostResetAckBuilt(50,true));
    assert(h.authenticatedOldDrainUidForNextOffer()==UINT32_MAX);
    assert(h.onBackendResetReturned(77,true));
    assert(h.onRealNewImplicitLinks(77,true,true,true));
    assert(h.authenticatedOldDrainUidForNextOffer()==50);
    assert(h.nextOfferMayEnter(77,77,2));
    assert(h.onActualNewS3AndDxvkInstalled(next,true,true,true));
    assert(h.authenticatedOldDrainUidForNextOffer()==UINT32_MAX);
    assert(h.onRealHostOldEpochDetached(next,3,true,true));
    assert(h.onGenuineOldHostResetAckBuilt(120,true));
    assert(h.onBackendResetReturned(77,true));
    assert(h.onRealNewImplicitLinks(77,true,true,true));
    assert(h.authenticatedOldDrainUidForNextOffer()==120);
  }
  {HostRearmGate h;assert(!h.onGenuineOldHostResetAckBuilt(15,true));
    assert(h.phase()==Phase::Poisoned);}
  {HostRearmGate h;assert(h.initialInstalled(old));
    assert(!h.onGenuineOldHostResetAckBuilt(15,true));}
  {HostRearmGate h;assert(h.initialInstalled(old));
    assert(h.onRealHostOldEpochDetached(old,2,true,true));
    assert(!h.onGenuineOldHostResetAckBuilt(15,false));
    assert(h.authenticatedOldDrainUidForNextOffer()==UINT32_MAX);}
  {HostRearmGate h;assert(h.initialInstalled(old));
    assert(h.onRealHostOldEpochDetached(old,2,true,true));
    assert(!h.onGenuineOldHostResetAckBuilt(UINT32_MAX,true));}
  {HostRearmGate h;assert(h.initialInstalled(old));
    assert(h.onRealHostOldEpochDetached(old,2,true,true));
    assert(h.onGenuineOldHostResetAckBuilt(0,true)); // UID 0 is legal
    assert(!h.onGenuineOldHostResetAckBuilt(3,true));
    assert(h.phase()==Phase::Poisoned);}
  std::puts("M105_M_AUTHENTICATED_POSTRESET_EPOCH_ADMISSION_NATIVE_PASS"
    " cross_epoch=1 no_replay=1 original_fifo_witness_required=1"
    " true_game_hook=0 no_fps_claim=1");
}
