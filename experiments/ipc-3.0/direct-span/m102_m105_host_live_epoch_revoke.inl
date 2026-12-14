// SPDX-License-Identifier: MIT
// S3 M105 proposed M-owned Host Ledger<...> member, TEST-STAGING ONLY.
// Inject INSIDE the existing ORIGINAL Ledger class, before clearAfterDrain().
// This is not a new IPC, UID, ResourceApi, PSCS channel or public M100 wire.
// MUST NEVER be called using source-controlled 72B Offer boolean fields.
// M owns trustworthy STOP, original Host reader+UploadPool and source receipt
// freeze before invoking this operation. This is NOT gameplay authorization.
enum class EpochRevocation : uint8_t {
  Denied=0, NoLiveResources=1, AllRetired=2, Indeterminate=3
};
// The x86 source may still own original VB/IB/Tex COM objects when preparing
// a real D3D Reset; S3 owns *additional* Host x64 COM AddRef registrations.
// Do not require individual synthetic Destroy commands/UIDs to unregister.
// Only under a genuine, authenticated STOP of the original four publishers
// AND the original Host's same FIFO 0xfffc last-head loan-drain frontier.
// This does not release any game-owned COM reference.
EpochRevocation revokeLiveForAuthenticatedReset(
    const DeviceKey& d,
    bool independentlyAttestedWriterStopped,
    bool actualOriginalPoolAndReaderFullyDrained) noexcept {
  // These bools are integration preconditions, NEVER a certificate themselves.
  if(!scope(d) || !independentlyAttestedWriterStopped ||
     !actualOriginalPoolAndReaderFullyDrained || !api_.onRetire)
    return EpochRevocation::Denied;
  // Refuse preexisting ambiguous/poisoned lifecycle replies BEFORE changing
  // any slot. A Retire with an unknown original reply is not a safe reset.
  bool anyLive=false;
  for(const auto& s:slots_) {
    if(s.poisoned)return EpochRevocation::Indeterminate;
    anyLive=anyLive||s.active;
  }
  if(!anyLive)return EpochRevocation::NoLiveResources;
  for(auto& s:slots_) {
    if(!s.active)continue;
    // A native COM callback may re-enter or throw; mark the slot unusable
    // before invoking S3 verified retire. No individual original UID/receipt
    // is minted. Partial success is terminal, not retryable on old epoch.
    s.poisoned=true;
    bool retired=false;
    try {
      retired=api_.onRetire(api_.context,d,s.token);
    }catch(...) {retired=false;}
    if(!retired) {
      faulted_=true;
      return EpochRevocation::Indeterminate;
    }
    s.active=false;
    s.poisoned=false;
  }
  // Host original Ledger is now quiescent, but strict Registry epoch reset
  // MUST STILL wait for outstanding Pins / pending COM Release / callbacks.
  return EpochRevocation::AllRetired;
}
