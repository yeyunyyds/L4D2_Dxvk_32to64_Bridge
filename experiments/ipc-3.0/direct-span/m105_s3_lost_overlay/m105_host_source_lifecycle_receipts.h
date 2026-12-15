// SPDX-License-Identifier: MIT
// Host x64 resource lifecycle receipts for the ORIGINAL ordered DeviceBridge
// control/reply lane. Never guesses a Client generation and never authorizes
// Typed publication merely from the ordinary legacy HRESULT reply.
// The actual Host Create/Destroy/Reset hooks and original reply transport
// MUST call these APIs explicitly. No new shared-memory queue or wire change.
#pragma once
#include "m105_integration_seam.h"
#include <array>
#include <cstdint>
#include <limits>
namespace ldb_m105_host_lifecycle {
using ldb_m100::Kind;
using ldb_m100::ResourceToken;
using ldb_m105::DeviceKey;
using ldb_m105::ResourceApi;
using ldb_m105::Negotiated;
enum class Event : uint8_t { Created=1, Retired=2 };
struct Receipt {
  DeviceKey device{};
  uint32_t sourceId=0;
  uint32_t originalUid=0;
  uint64_t originalOrdinal=0;
  ResourceToken token{};
  Event event=Event::Created;
};
// Reply publication is NON-BLOCKING on the original Host thread.
// true means the genuine Bridge_Response HRESULT+64B receipt was committed
// to the ORIGINAL Host-to-Client FIFO; it does NOT mean Client consumed it.
// The Client never publishes a dependent M100 state/Draw until its ORIGINAL
// waitForCommand has matched the UID and authenticated/applied the receipt.
// Requiring an extra Client->Host confirmation synchronously here would
// DEADLOCK the original single ordered Host dispatch loop. No new ACK queue.
using PublishFn=bool(*)(void*, const Receipt&);
struct ReplyLane {
  void* context=nullptr;
  PublishFn publishOriginal=nullptr;
};
struct Slot {
  uint32_t sourceId=0;
  uint32_t highGeneration=0;
  ResourceToken token{};
  bool active=false;
  bool poisoned=false; // no reuse after ambiguous or failed reply
};
template<size_t N=4096> class Ledger {
  static_assert(N>0 && N<UINT32_MAX,"bounded Host ledger and nonzero slots");
  std::array<Slot,N> slots_{};
  DeviceKey key_{};
  ResourceApi api_{};
  ReplyLane reply_{};
  Negotiated agreement_{};
  bool installed_=false;
  bool faulted_=false;
  bool lostEpochReconciled_=false; // Once true, ALL old resource mutations forbidden.
  // Host Endpoint::ready() still needs this exact identity to complete
  // final Detach AFTER lost-state reconciliation. Resource operations use
  // the stricter scope() and may never resume in that old device epoch.
  bool sameInstalledIdentity(const DeviceKey& d) const noexcept {
    return installed_ && !faulted_ &&
      key_.sessionNonce==d.sessionNonce && key_.streamId==d.streamId &&
      key_.deviceEpoch==d.deviceEpoch && key_.hostDeviceId==d.hostDeviceId;
  }
  bool scope(const DeviceKey& d) const noexcept {
    return sameInstalledIdentity(d) && !lostEpochReconciled_;
  }
  static bool kindOk(Kind k) noexcept {
    return k==Kind::VertexBuffer||k==Kind::IndexBuffer||k==Kind::Texture2D;
  }
  Slot* slotFor(uint32_t id) noexcept {
    Slot* empty=nullptr;
    Slot* retired=nullptr;
    for(auto& s:slots_) {
      if(s.sourceId==id)return &s;
      if(!s.sourceId && !empty)empty=&s;
      // Retired source handles can be replaced once their ORIGINAL ordered
      // reply has been published. Reuse the HOST slot with its generation
      // high-water, never the old token or unacknowledged poisoned tombstone.
      if(s.sourceId && !s.active && !s.poisoned &&
         s.highGeneration<UINT32_MAX && !retired)retired=&s;
    }
    return empty?empty:retired;
  }
  bool uid(const DeviceKey& d,uint64_t ordinal,uint32_t u) const {
    return api_.verifyOriginalUid &&
      api_.verifyOriginalUid(api_.context,d,ordinal,u);
  }
public:
  bool install(const DeviceKey& key,const ResourceApi& api,
               const ReplyLane& lane,const Negotiated& agreement) noexcept {
    if(installed_ || !key.sessionNonce || !key.streamId ||
       !key.deviceEpoch || !key.hostDeviceId ||
       !api.onRegister || !api.onRetire || !api.verifyOriginalUid ||
       !api.resolveAndPin || !api.releasePin ||
       !lane.publishOriginal ||
       !ldb_m105::v1Ready(agreement,ldb_m105::CanonicalM100V1Fingerprint))
      return false;
    key_=key;api_=api;reply_=lane;agreement_=agreement;
    installed_=true;return true;
  }
  bool ready()const noexcept{return installed_&&!faulted_;}
  bool quiescent()const noexcept {
    if(!installed_)return false;
    for(const auto& slot:slots_)if(slot.active || slot.poisoned)return false;
    return true;
  }
  bool matches(const DeviceKey& d,const ResourceApi& api)const noexcept {
    return sameInstalledIdentity(d) && api.context==api_.context &&
      api.onRegister==api_.onRegister && api.onRetire==api_.onRetire &&
      api.resolveAndPin==api_.resolveAndPin &&
      api.releasePin==api_.releasePin &&
      api.verifyOriginalUid==api_.verifyOriginalUid;
  }
  bool faulted()const noexcept{return faulted_;}
  // Called after a successful ORIGINAL Create* Host D3D9 operation,
  // BEFORE the original Create success acknowledgement. The source may
  // enable Typed only after it receives this exact authenticated receipt.
  bool created(const DeviceKey& d,uint32_t sourceId,Kind kind,
               void* actualHostCom,uint64_t ordinal,uint32_t uidValue) {
    if(!scope(d) || !sourceId || sourceId==UINT32_MAX ||
       !actualHostCom || !kindOk(kind) || !uid(d,ordinal,uidValue))
      return false;
    Slot* s=slotFor(sourceId);
    if(!s || s->active || s->poisoned ||
       s->highGeneration==UINT32_MAX) return false;
    const uint32_t generation=s->highGeneration+1;
    // S3 slot is a Host-owned bounded index, NEVER an original x86
    // wrapper/sourceId.  The latter may exceed registry capacity, be
    // sparse, and be recycled for a different COM object.
    const uint32_t hostSlot=uint32_t(s-slots_.data())+1u;
    const ResourceToken token{hostSlot,generation,d.deviceEpoch,
                              uint16_t(kind),0};
    // Allocate only in the existing authoritative S3 VerifiedRegistry.
    if(!api_.onRegister(api_.context,d,token,actualHostCom))return false;
    s->sourceId=sourceId;s->highGeneration=generation;
    s->token=token;s->poisoned=true;
    const Receipt receipt{d,sourceId,uidValue,ordinal,token,Event::Created};
    if(!reply_.publishOriginal(reply_.context,receipt)) {
      // Reply outcome may be ambiguous; even a successful rollback cannot
      // authorize ID reuse without a new device epoch/session.
      (void)api_.onRetire(api_.context,d,token);
      faulted_=true;return false;
    }
    s->active=true;s->poisoned=false;return true;
  }
  // ORIGINAL Host Destroy/Release order is a barrier. Source beginRetire
  // MUST fence use before its Destroy command enters the old queue.
  // Retire S3's COM owner BEFORE legacy safeDestroy Release loop.
  bool retired(const DeviceKey& d,uint32_t sourceId,
               uint64_t ordinal,uint32_t uidValue) {
    if(!scope(d) || !sourceId || !uid(d,ordinal,uidValue))return false;
    Slot* s=slotFor(sourceId);
    if(!s || !s->active || s->poisoned ||
       s->token.deviceEpoch!=d.deviceEpoch)return false;
    s->active=false;s->poisoned=true;
    if(!api_.onRetire(api_.context,d,s->token)) {
      faulted_=true;return false;
    }
    const Receipt receipt{d,sourceId,uidValue,ordinal,s->token,Event::Retired};
    if(!reply_.publishOriginal(reply_.context,receipt)) {
      faulted_=true;return false;
    }
    s->poisoned=false;return true;
  }
  bool current(const DeviceKey& d,uint32_t sourceId,
               ResourceToken* out)const noexcept {
    if(out)*out={};
    if(!out || !scope(d) || !sourceId)return false;
    for(const auto& s:slots_)if(s.sourceId==sourceId && s.active &&
       !s.poisoned) {*out=s.token;return true;}
    return false;
  }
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
  // Under the *same* original 0xfffc ordered FIFO Head, genuine source
  // Writer STOP and original Host LoanFence/UploadPool drain, the installed
  // S3 owner may attest its real Registry::deviceLost() has ALREADY dropped
  // all its additional Host COM AddRefs. Ordinary onRetire then returns
  // DeviceLost and is not a legitimate second Release or Destroy receipt.
  //
  // These booleans alone are never proof of a source STOP or of a lost S3
  // owner. The actual Host Owner passes the third fact ONLY after calling
  // its own S3 VerifiedRegistry's private, exact-key lost COM preflight.
  EpochRevocation reconcileAlreadyLostHostRegistrationsForReset(
      const DeviceKey& d,
      bool genuineOriginalWriterStopped,
      bool actualOriginalHeadPoolAndLoansDrained,
      bool sameInstalledS3LostOwnershipDrained) noexcept {
    if(!scope(d) || !genuineOriginalWriterStopped ||
       !actualOriginalHeadPoolAndLoansDrained ||
       !sameInstalledS3LostOwnershipDrained)
      return EpochRevocation::Denied;
    bool live=false;
    for(const auto& s:slots_) {
      if(s.poisoned)return EpochRevocation::Indeterminate;
      if(s.active && (s.token.deviceEpoch!=d.deviceEpoch ||
                      !s.token.slot || !s.token.generation))
        return EpochRevocation::Indeterminate;
      live=live || s.active;
    }
    // No D3D9 game-owned COM release, Source Destroy UID, or fabricated
    // retired reply: ONLY stale bookkeeping was left in this Ledger.
    for(auto& s:slots_)if(s.active)s.active=false;
    lostEpochReconciled_=true;
    // Critical: matches() must continue to recognize the old Host Endpoint
    // until its actual Detach. scope() now rejects every subsequent old
    // Create/Retire/Current operation and can never be reopened.
    return live?EpochRevocation::AllRetired:
                EpochRevocation::NoLiveResources;
  }
  // Only after Client publication is disabled, original queue is drained
  // and all verified S3 refs are retired. NEVER forcibly clear live state.
  bool clearAfterDrain() noexcept {
    if(!quiescent())return false;
    slots_={};key_={};api_={};reply_={};agreement_={};
    installed_=false;faulted_=false;lostEpochReconciled_=false;return true;
  }
};
} // namespace ldb_m105_host_lifecycle
