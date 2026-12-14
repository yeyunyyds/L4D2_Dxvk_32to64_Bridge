// SPDX-License-Identifier: MIT
// S3 M105 P0: SOURCE-LOCKED TEST STAGING ONLY, inside the ACTUAL M Host Ledger.
// Do not confuse a true original 0xfffc Host read frontier or S3 Registry loss
// attestation with an untrusted x86 payload. M owns the only allowed callsite.
// No extra IPC, generated Destroy UID, game-owned COM Release or Reset ACK.
//
// The additional private bool lostEpochReconciled_ must be injected into M's
// real Ledger. scope(d) refuses any future old Created/Retired/Current after
// this one-way transition, while ready/quiescent/clearAfterDrain still allow
// the existing original S3 Owner to detach under the final HostLoanFence.
EpochRevocation reconcileAlreadyLostHostRegistrationsForReset(
    const DeviceKey& d,
    bool genuineSameOriginalWriterStopped,
    bool actualOriginalHostHeadPoolAndLoansDrained,
    bool sameInstalledVerifiedS3OldLostOwnershipDrained) noexcept {
  // M MUST derive last bool by calling only its OWN same-DeviceKey
  // OriginalD3D9S3Device::verified_.preflightOriginalHostLostOwnershipDrained,
  // which checks actual Registry lost=true, live slots=0, CPU pins=0,
  // pending native COM callbacks=0, no active Verified operations.
  // Mere D3DERR_DEVICELOST, source-supplied bool, or public counters=0
  // cannot attest that the Host's old COM AddRefs were all released.
  if(!scope(d) || !genuineSameOriginalWriterStopped ||
     !actualOriginalHostHeadPoolAndLoansDrained ||
     !sameInstalledVerifiedS3OldLostOwnershipDrained)
    return EpochRevocation::Denied;
  bool active=false;
  for(const auto& s:slots_) {
    if(s.poisoned)return EpochRevocation::Indeterminate;
    if(s.active && (s.token.deviceEpoch!=d.deviceEpoch ||
                    !s.token.slot || !s.token.generation))
      return EpochRevocation::Indeterminate;
    active=active || s.active;
  }
  // VerifiedRegistry::deviceLost ALREADY dropped the extra Host COM
  // AddRef. Issuing per-slot onRetire is both wrong (Status::DeviceLost)
  // and risks minting an unearned source Destroy/Retired reply.
  // The old original Host Ledger is now only a stale bookkeeping view.
  // This transition is one-way. The old source still retains its own
  // D3D9 resource objects and must go through real backend Reset.
  for(auto& s:slots_)if(s.active)s.active=false;
  lostEpochReconciled_=true;
  // Keep original high-generation + sourceId tombstones until detach.
  // No further original UID or ResourceApi callback is legal this epoch.
  return active?EpochRevocation::AllRetired:
                EpochRevocation::NoLiveResources;
}
