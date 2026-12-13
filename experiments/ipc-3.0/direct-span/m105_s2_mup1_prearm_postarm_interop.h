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

// A *single* handoff to M's real old Client Runtime::arm. PR #82 has
// reached ReadyToArm only after authentic original Offer UID correlated
// Accept and independent Host/source NEXT-UID+ordinal equality.
// PR #81 verifies an independent current old writer snapshot once more,
// immediately before invoking M's original Client Runtime::arm callback.
// No calculation of source next ordinal from the offer/accept is allowed.
template<size_t N,class ExistingMClientArm>
bool armOnceFromOriginalPrearm(
        const OriginalAckGate& originalPreArm,
        ClientActivationGate<N>& client,
        const OriginalOffer& actualOriginalOffer,
        const OriginalAccept& authenticatedOriginalAccept,
        const TrustedIdentity& source,
        const HostConfirmedBarrier& hostProof,
        const OriginalCursor& originalWriterCursor,
        bool originalSourceWriterMutexHeld,
        bool actualOldAckFullyConsumed,
        ExistingMClientArm&& armExistingMClientRuntime) {
  if(originalPreArm.phase()!=Phase::ReadyToArm ||
     !originalPreArm.sourceMaySubmitM100() ||
     !originalSourceWriterMutexHeld || !actualOldAckFullyConsumed ||
     client.phase()!=ldb_m105_s2_client_gate::Phase::Off)
    return false;
  ldb_m105::DeviceKey actual{};
  if(!ldb_m105_create_device::verifyAccept(
         actualOriginalOffer,authenticatedOriginalAccept,
         actualOriginalOffer.originalCommandUid,
         actualOldAckFullyConsumed,actual))
    return false;
  if(actual.sessionNonce!=hostProof.actualHost.sessionNonce ||
     actual.streamId!=hostProof.actualHost.streamId ||
     actual.deviceEpoch!=hostProof.actualHost.deviceEpoch ||
     actual.hostDeviceId!=hostProof.actualHost.hostDeviceId ||
     authenticatedOriginalAccept.originalX86DeviceHandle!=
         source.sourceDeviceIdentity ||
     hostProof.sourceDeviceHandle!=source.sourceDeviceIdentity ||
     actual.sessionNonce!=source.sessionNonce ||
     actual.streamId!=source.streamId ||
     actual.deviceEpoch!=source.deviceEpoch ||
     hostProof.originalHandshakeReplyUid!=
         actualOriginalOffer.originalCommandUid ||
     hostProof.nextOriginalUid<=actualOriginalOffer.originalCommandUid)
    return false;
  // Crucially, armAfterOriginalHostConfirmation() alone executes the
  // actual original M Client Runtime::arm supplied callback ONCE.
  return client.armAfterOriginalHostConfirmation(
      hostProof,source,originalWriterCursor,originalSourceWriterMutexHeld,
      armExistingMClientRuntime);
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
