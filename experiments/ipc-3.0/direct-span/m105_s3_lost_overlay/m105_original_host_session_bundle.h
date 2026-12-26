// SPDX-License-Identifier: MIT
// One explicitly authenticated Host x64 activation boundary for the SAME
// original DeviceBridge, verified S3 registration and official DXVK261 V2.
// Neither a new IPC queue nor a gameplay default. M must wire the authentic
// handshake at successful old CreateDevice, before enabling any source M100.
#pragma once
#if !defined(_WIN64)
#error "M105 original production Host session is x64-only"
#endif
#include "m105_original_host_resource_callsites.h"
#include "m105_original_host_reply_sender.h"
namespace ldb_m105_host_session {
using ldb_m105::DeviceKey;
using ldb_m105::ResourceApi;
using ldb_m100::ResourceToken;
using ldb_m105::PinnedResource;
using ldb_m105_control::OriginalOrderedWitness;
// Pin and lifecycle calls use ONLY the S3 verified Host registry. Original
// lifecycle UID authority is additionally tied to SAME original FIFO witness,
// independent of how the S3 callback implements its own UID verification.
struct OriginalVerifiedAuthority {
  DeviceKey key{};
  ResourceApi verifiedS3{};
  OriginalOrderedWitness* original=nullptr;
  static bool same(const DeviceKey& a,const DeviceKey& b) noexcept {
    return a.sessionNonce==b.sessionNonce && a.streamId==b.streamId &&
      a.deviceEpoch==b.deviceEpoch && a.hostDeviceId==b.hostDeviceId;
  }
  bool ready()const noexcept {
    return original && original->matches(key) &&
      verifiedS3.context && verifiedS3.onRegister &&
      verifiedS3.onRetire && verifiedS3.resolveAndPin &&
      verifiedS3.releasePin && verifiedS3.verifyOriginalUid;
  }
  static bool create(void* opaque,const DeviceKey& d,
                     const ResourceToken& t,void* p) {
    auto* s=static_cast<OriginalVerifiedAuthority*>(opaque);
    return s && s->ready() && same(s->key,d) &&
      s->verifiedS3.onRegister(s->verifiedS3.context,d,t,p);
  }
  static bool retire(void* opaque,const DeviceKey& d,
                     const ResourceToken& t) {
    auto* s=static_cast<OriginalVerifiedAuthority*>(opaque);
    return s && s->ready() && same(s->key,d) &&
      s->verifiedS3.onRetire(s->verifiedS3.context,d,t);
  }
  static bool pin(void* opaque,const DeviceKey& d,
                  const ResourceToken& t,PinnedResource* p) {
    auto* s=static_cast<OriginalVerifiedAuthority*>(opaque);
    return s && s->ready() && same(s->key,d) &&
      s->verifiedS3.resolveAndPin(s->verifiedS3.context,d,t,p);
  }
  static void release(void* opaque,const DeviceKey& d,PinnedResource* p) {
    auto* s=static_cast<OriginalVerifiedAuthority*>(opaque);
    // Teardown must never depend on witness liveness: a later malformed
    // original UID can poison the stream while a previous record still
    // holds a checked S3 COM pin. Always release its verified owner.
    if(s && same(s->key,d) && s->verifiedS3.releasePin)
      s->verifiedS3.releasePin(s->verifiedS3.context,d,p);
  }
  static bool uid(void* opaque,const DeviceKey& d,
                  uint64_t ordinal,uint32_t originalUid) {
    auto* s=static_cast<OriginalVerifiedAuthority*>(opaque);
    return s && s->ready() && same(s->key,d) &&
      OriginalOrderedWitness::verify(s->original,d,ordinal,originalUid) &&
      s->verifiedS3.verifyOriginalUid(
         s->verifiedS3.context,d,ordinal,originalUid);
  }
  ResourceApi api()noexcept {
    return {this,&create,&retire,&pin,&release,&uid};
  }
};
template<class OriginalDeviceBridge>
class OriginalHostSession {
  OriginalOrderedWitness uid_{};
  ldb_m105_host_lifecycle::Ledger<4096> ledger_{};
  ldb_m105::HostDxvkV2 dxvk_{};
  ldb_m105_host_runtime::Endpoint endpoint_{};
  OriginalVerifiedAuthority authority_{};
  bool installed_=false;
  OriginalHostSession(const OriginalHostSession&)=delete;
  OriginalHostSession& operator=(const OriginalHostSession&)=delete;
public:
  OriginalHostSession()=default;
  // This is a POINTER TO AN UNARMED, Host-owned witness for S3 only;
  // the M102 VerifiedBinding must reference this exact object for its
  // original UID oracle, not a separately allocated surrogate. Merely
  // obtaining this pointer does NOT arm the witness or the device.
  OriginalOrderedWitness* originalWitnessForS3Binding() noexcept {
    return (!installed_ && !uid_.armed()) ? &uid_ : nullptr;
  }
  // All readiness and original source-cursor fields MUST come from M's
  // authenticated, drained original FIFO protocol handshake, not env vars.
  // The module handle must be verified as owning the actual COM device
  // before entering this method. Neither module nor COM pointer crosses IPC.
  bool installAfterAuthenticatedOriginalHandshake(
      const DeviceKey& trusted,uint32_t originalX86DeviceHandle,
      uint32_t nextOriginalUid,uint64_t nextOriginalOrdinal,
      IDirect3DDevice9* actualHostDevice,HMODULE actualDxvkModule,
      const ResourceApi& realS3Verified,
      const ldb_m105::Negotiated& agreed,
      bool originalClientReadyAndStoppedAtBarrier,
      bool observedCompletedOriginalControlFence=false) {
    if(installed_ || !originalClientReadyAndStoppedAtBarrier ||
       !ldb_m105::v1Ready(agreed,ldb_m105::CanonicalM100V1Fingerprint) ||
       !actualHostDevice || !actualDxvkModule ||
       ldb_m105_host_runtime::active().load(std::memory_order_acquire))
      return false;
    // A real CreateDevice Offer is an already-observed FIFO command,
    // not a claim about NEXT source UID/ordinal. Future resource UIDs must
    // exceed its committed UID; never assume +1 (UID gaps/Present reset).
    const bool uidReady=observedCompletedOriginalControlFence ?
       uid_.armAfterObservedOriginalFence(trusted,originalX86DeviceHandle,
           nextOriginalUid,nextOriginalOrdinal,true) :
       uid_.arm(trusted,originalX86DeviceHandle,
           nextOriginalUid,nextOriginalOrdinal,true);
    if(!uidReady)
      return false;
    authority_.key=trusted;authority_.original=&uid_;
    authority_.verifiedS3=realS3Verified;
    if(!authority_.ready()) {
      (void)uid_.resetAfterDrain();return false;
    }
    const auto api=authority_.api();
    if(!ledger_.install(trusted,api,
         ldb_m105_host_reply::originalLane<OriginalDeviceBridge>(),
         agreed)) {
      (void)uid_.resetAfterDrain();return false;
    }
    if(!ldb_m105_host_runtime::attachVerifiedGameDevice(
        endpoint_,dxvk_,trusted,actualHostDevice,actualDxvkModule,
        api,ledger_,agreed)) {
      (void)ledger_.clearAfterDrain();(void)uid_.resetAfterDrain();
      return false;
    }
    if(!ldb_m105_host_runtime::installOriginalLifecycleIngress(
        &endpoint_,originalX86DeviceHandle,&uid_,true)) {
      (void)ldb_m105_host_runtime::detachVerifiedGameDevice(endpoint_);
      (void)ledger_.clearAfterDrain();(void)uid_.resetAfterDrain();
      return false;
    }
    installed_=true;return true;
  }
  bool ready()const noexcept {
    return installed_ && endpoint_.ready() && ledger_.ready() &&
      uid_.matches(endpoint_.trusted);
  }
  // Reset authority stays scoped to the INSTALLED original FIFO Endpoint.
  // This does not authenticate a wire-supplied "STOP" boolean: only M's
  // genuine 0xfffc Host reader may provide the checked stop+pool proofs.
  // Ledger may still own live VB/IB/Tex registrations here. Those belong
  // to S3's *extra* COM owner, not to the original game's COM objects.
  bool canRevokeHostRegistrationsAtOriginalReset(
      bool originalWriterStopped,bool actualOriginalPoolDrained) const noexcept {
    const auto* attached=ldb_m105_host_runtime::active().load(
        std::memory_order_acquire);
    const auto& control=ldb_m105_host_runtime::ingress();
    return ready() && originalWriterStopped && actualOriginalPoolDrained &&
      attached==&endpoint_ && control.exactEndpoint==&endpoint_ &&
      control.observedOriginalUid==&uid_ &&
      control.originalX86DeviceHandle==uid_.sourceDeviceHandle();
  }
  using ResetRevocation=ldb_m105_host_lifecycle::Ledger<4096>::EpochRevocation;
  // An irreversible in-order Host mutation. Call at most once after all
  // non-mutating COM/Writer preflights. A partial onRetire failure is terminal.
  ResetRevocation revokeOriginalHostRegistrations(
      bool independentlyAuthenticatedWriterStopped,
      bool actualOriginalPoolAndReaderDrained) noexcept {
    if(!canRevokeHostRegistrationsAtOriginalReset(
          independentlyAuthenticatedWriterStopped,
          actualOriginalPoolAndReaderDrained))
      return ResetRevocation::Denied;
    return ledger_.revokeLiveForAuthenticatedReset(
        endpoint_.trusted,independentlyAuthenticatedWriterStopped,
        actualOriginalPoolAndReaderDrained);
  }
  // Special one-way cleanup for true Registry::deviceLost on the SAME old
  // installed S3 owner. The original FIFO STOP/Pool and Endpoint identity
  // checks still apply; never invent a Destroy UID, Host Reply, or ACK.
  ResetRevocation reconcileAlreadyLostOriginalHostRegistrations(
      bool independentlyAuthenticatedWriterStopped,
      bool actualOriginalPoolAndReaderDrained,
      bool sameVerifiedS3LostOwnershipDrained) noexcept {
    if(!sameVerifiedS3LostOwnershipDrained ||
       !canRevokeHostRegistrationsAtOriginalReset(
         independentlyAuthenticatedWriterStopped,
         actualOriginalPoolAndReaderDrained))
      return ResetRevocation::Denied;
    return ledger_.reconcileAlreadyLostHostRegistrationsForReset(
      endpoint_.trusted,independentlyAuthenticatedWriterStopped,
      actualOriginalPoolAndReaderDrained,sameVerifiedS3LostOwnershipDrained);
  }
  // A read-only preflight BEFORE S3 advances its registry deviceEpoch.
  // If any Host ingress pointer is foreign/stale, the owner must not mutate
  // VerifiedRegistry or remove an active original queue endpoint.
  // Source-stop and loan-drain booleans are NOT proof on their own: the
  // original Host caller must derive both from its existing FIFO barrier.
  bool canDetachAfterOriginalQueueDrained(bool originalClientStopped,
                                          bool allOriginalLeasesReturned,
                                          bool allVerifiedS3PinsReleased)const noexcept {
    const auto* attached=ldb_m105_host_runtime::active().load(
        std::memory_order_acquire);
    const auto& control=ldb_m105_host_runtime::ingress();
    return ready() && originalClientStopped && allOriginalLeasesReturned &&
      allVerifiedS3PinsReleased && ledger_.quiescent() &&
      attached==&endpoint_ && control.exactEndpoint==&endpoint_ &&
      control.observedOriginalUid==&uid_ &&
      control.originalX86DeviceHandle==uid_.sourceDeviceHandle();
  }
  // Only after original Client publication is disabled, ALL its original
  // UploadPool loans have completed, and verified S3 Pin holders quiesced.
  // Refuse to detach live COM resources or forge a successful Reset.
  bool detachAfterOriginalQueueDrained(bool originalClientStopped,
                                        bool allOriginalLeasesReturned,
                                        bool allVerifiedS3PinsReleased) {
    if(!canDetachAfterOriginalQueueDrained(originalClientStopped,
        allOriginalLeasesReturned,allVerifiedS3PinsReleased))return false;
    if(!ldb_m105_host_runtime::uninstallOriginalLifecycleIngress(&endpoint_))
      return false;
    if(!ldb_m105_host_runtime::detachVerifiedGameDevice(endpoint_))
      return false;
    if(!ledger_.clearAfterDrain() || !uid_.resetAfterDrain())
      return false;
    authority_={};installed_=false;return true;
  }
  const ldb_m105_host_lifecycle::Ledger<4096>& ledger()const noexcept {
    return ledger_;
  }
};
} // namespace ldb_m105_host_session
