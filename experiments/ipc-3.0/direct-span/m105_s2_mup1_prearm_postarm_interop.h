// SPDX-License-Identifier: MIT
// S2 M105 compose PR #82 ORIGINAL ack PRE-arm with PR #81 MUP1 Client POST-arm.
// Source-only opt-in stateless adapter. This is NOT an extra runtime state
// machine or another original PSCS/ResourceToken/UID allocator.
//
// Production must authenticate original Offer/Accept on the actual old FIFO
// first, and atomically capture the original source cursor under the genuine
// DeviceBridge writer mutex. Both PR #82 / #81 fixtures use simulated ACKs.
// M must install exactly ONE original Client runtime arm and fence every
// public D3D9 MUP1 callsite using maySubmitActualMup1().
#pragma once
#include "m105_client_original_ack_barrier.h"
#include "m105_s2_original_client_activation_gate.h"
namespace ldb_m105_s2_mup1_interop {
using ldb_m105_client_barrier::OriginalAckGate;
using ldb_m105_client_barrier::Phase;
using ldb_m105_s2_client_gate::ClientActivationGate;
using ldb_m105_s2_client_gate::HostConfirmedBarrier;
using ldb_m105_s2_client_gate::OriginalCursor;
using ldb_m105_create_device::OriginalOffer;
using ldb_m105_create_device::OriginalAccept;
using ldb_m101_callsite::TrustedIdentity;

// Both gates are predicates. NEVER re-arm OriginalAckGate or Source Runtime
// from maySubmitActualMup1(): original Draw/Set may call this each frame.
template<size_t N>
bool maySubmitActualMup1(const OriginalAckGate& originalPreArm,
                         const ClientActivationGate<N>& client,
                         uint64_t originalDeviceHandle,
                         bool existingMClientRuntimeReady,
                         bool originalHostSessionStillReady)noexcept {
  return originalPreArm.sourceMaySubmitM100() &&
         originalPreArm.phase()==Phase::ReadyToArm &&
         existingMClientRuntimeReady &&
         originalHostSessionStillReady &&
         client.readyForDevice(originalDeviceHandle);
}

// One positive original Reply -> both PR #82 and PR #81 gates.
// IMPORTANT: PR #82 only exposes source identity after commit; it does
// not expose the Host Device ID recorded inside its private Host key.
// Therefore a later, separately supplied Accept/Host ID could be swapped.
// This atomic *handoff* calls onOriginalReply() with the EXACT Accept that
// is then used to validate the HostConfirmedBarrier and M Source arm.
// Do not call onOriginalReply/commit separately in a production caller;
// that would lose the same-reply identity linkage.
template<size_t N,class ExistingMClientArm,class FenceActualMRuntime>
bool completeOriginalAckAndArmOnce(
        OriginalAckGate& pre,
        ClientActivationGate<N>& client,
        const OriginalOffer& originalOffer,
        const OriginalAccept& oldReplyAccept,
        uint32_t dequeuedOriginalReplyUid,
        bool originalUidCorrelatedReplyActuallyConsumed,
        const HostConfirmedBarrier& independentlyHostProved,
        const OriginalCursor& originalWriterCursor,
        uint32_t independentlyAuthenticatedHostNextUid,
        uint64_t independentlyAuthenticatedHostNextOrdinal,
        bool originalSourceWriterMutexHeld,
        bool realOriginalControlBarrierDrained,
        ExistingMClientArm&& armExistingMClientRuntime,
        FenceActualMRuntime&& poisonActualMRuntime) {
  if(pre.phase()!=Phase::WaitingOriginalReply ||
     client.phase()!=ldb_m105_s2_client_gate::Phase::Off)
    return false;
  if(!originalUidCorrelatedReplyActuallyConsumed)
    return false; // no reply owned yet: let original wait/timeout decide
  // If the source has consumed an actual original response, a wrong UID
  // is FATAL, never an innocuous "not ready yet". Feed it to PR82's
  // original witness so its WaitingOriginalReply state gets poisoned.
  if(dequeuedOriginalReplyUid!=originalOffer.originalCommandUid) {
    (void)pre.onOriginalReply(dequeuedOriginalReplyUid,true,0,
                              &oldReplyAccept);
    return false;
  }
  if(!originalSourceWriterMutexHeld || !realOriginalControlBarrierDrained) {
    // Original Reply is already consumed. A missing original Writer
    // barrier is not a harmless preflight miss: no second read/legacy
    // replay may resurrect this same original Host session.
    pre.onReplyTimeoutOrLostHost();
    return false;
  }
  // This must be the actually dequeued old Bridge_Response S_OK+80B,
  // never a cloned later positive payload or a second confirmation lane.
  if(!pre.onOriginalReply(dequeuedOriginalReplyUid,true,0,
                           &oldReplyAccept))
    return false;
  const auto expected=ldb_m105::DeviceKey{
       oldReplyAccept.hostSessionNonce,oldReplyAccept.streamId,
       oldReplyAccept.deviceEpoch,oldReplyAccept.hostDeviceId};
  const auto& actual=independentlyHostProved.actualHost;
  if(actual.sessionNonce!=expected.sessionNonce ||
     actual.streamId!=expected.streamId ||
     actual.deviceEpoch!=expected.deviceEpoch ||
     actual.hostDeviceId!=expected.hostDeviceId ||
     originalOffer.originalX86DeviceHandle!=
        independentlyHostProved.sourceDeviceHandle ||
     independentlyHostProved.originalHandshakeReplyUid!=
        originalOffer.originalCommandUid ||
     independentlyHostProved.nextOriginalUid!=
        independentlyAuthenticatedHostNextUid ||
     independentlyHostProved.nextOriginalOrdinal!=
        independentlyAuthenticatedHostNextOrdinal) {
    pre.onReplyTimeoutOrLostHost(); // ReplyVerified -> Poisoned
    return false;
  }
  uint32_t actualOriginalNextUid=UINT32_MAX;
  uint64_t actualOriginalNextOrdinal=UINT64_MAX;
  if(!originalWriterCursor.read(&actualOriginalNextUid,
                                 &actualOriginalNextOrdinal)) {
    pre.onReplyTimeoutOrLostHost();
    return false;
  }
  TrustedIdentity source{};
  if(!pre.commitOriginalSourceFrontier(
         actualOriginalNextUid,actualOriginalNextOrdinal,
         independentlyAuthenticatedHostNextUid,
         independentlyAuthenticatedHostNextOrdinal,
         originalSourceWriterMutexHeld,realOriginalControlBarrierDrained,
         &source))
    return false;
  // A second source-cursor snapshot checks no concurrent old Native
  // source command interposed before the actual M Runtime::arm.
  // A race here keeps client OFF; must never switch to Native after
  // ambiguous publication or auto-infer the next UID.
  bool actualArmSucceeded=false;
  try {
    actualArmSucceeded=client.armAfterOriginalHostConfirmation(
       independentlyHostProved,source,originalWriterCursor,
       originalSourceWriterMutexHeld,armExistingMClientRuntime);
  }catch(...) {
    // Original M Runtime arm callback may have *partially* modified its
    // existing Source Receipts / enabled flag. Never use old legacy in
    // an unknown post-ACK state. All old original pool/reply/S3 pins
    // must drain before next epoch.
  }
  if(!actualArmSucceeded){
    try {poisonActualMRuntime();}catch(...) {/* fail closed */ }
    return false;
  }
  return true;
}

// A real Source must also fence the existing M Runtime on any active old
// Reply error, Reset, shutdown or lost Host. This predicate NEVER marks the
// session ready again, even when the original pre-arm gate still thinks it
// is ReadyToArm after a late failure.
template<size_t N>
bool shouldUseUnextendedLegacy(
                 const OriginalAckGate& originalPreArm,
                 const ClientActivationGate<N>& client,
                 bool anyOriginalMup1EverPublished,
                 bool oldSourceProvedZeroPublication)noexcept {
  if(anyOriginalMup1EverPublished || !oldSourceProvedZeroPublication ||
     client.phase()!=ldb_m105_s2_client_gate::Phase::Off)
    return false;
  return originalPreArm.legacyAllowed();
}
} // namespace ldb_m105_s2_mup1_interop
