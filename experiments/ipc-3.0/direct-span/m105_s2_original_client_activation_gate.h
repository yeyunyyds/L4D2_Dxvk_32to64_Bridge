// SPDX-License-Identifier: MIT
// S2 opt-in, drop-in source-side M105 MUP1 CLIENT activation and original
// Create/Destroy reply order guard. No new PSCS queue, UID allocator,
// resource registry, M100 ABI, gameplay auto-enable or synthetic token.
// M-owned CreateDevice/session wiring MUST provide authentic original
// Bridge_Response proof and hold the *original* DeviceBridge Writer mutex.
// NOT installed into original gameplay callsites in this research branch.
#pragma once
#include "m105_original_lifecycle_reply_wire.h"
#include "m105_integration_seam.h"
#include <cstddef>
#include <cstdint>
#include <cstring>
namespace ldb_m105_s2_client_gate {
using ldb_m100::Kind;
using ldb_m100::ResourceToken;
using ldb_m101_callsite::TrustedIdentity;
using ldb_m105::DeviceKey;
using ldb_m105::Negotiated;
using ldb_m105_lifecycle_wire::Wire;
enum class Phase:uint8_t { Off=0,Armed=1,Quiescing=2,Poisoned=3 };
enum class Event:uint8_t { Create=1,Retire=2 };
enum class Reply:uint8_t {
  AppliedCreate=0,AppliedRetire=1,AuthenticFailedCreate=2,
  RejectedNoPending=3,RejectedPoisoned=4
};
struct OriginalCursor {
  void* context=nullptr;
  // Real original s_cmdUID and s_cmdCounter independently read under SAME
  // original DeviceBridge writer lock AFTER the handshake reply is consumed.
  bool (*snapshot)(void*,uint32_t*,uint64_t*) noexcept=nullptr;
  bool read(uint32_t* uid,uint64_t* ordinal)const noexcept {
    return context && snapshot && uid && ordinal &&
      snapshot(context,uid,ordinal);
  }
};
struct HostConfirmedBarrier {
  DeviceKey actualHost{};
  Negotiated agreed{};
  uint64_t sourceDeviceHandle=0;
  uint32_t nextOriginalUid=UINT32_MAX;
  uint64_t nextOriginalOrdinal=UINT64_MAX;
  uint32_t originalHandshakeReplyUid=UINT32_MAX;
  // These are attestations supplied by the M-owned *existing* original
  // control-response/Host session code. Never set these from config.
  bool originalReplyUidAuthenticated=false;
  bool originalReplyFullyConsumed=false;
  bool officialDxvk261V2BoundToThisHostDevice=false;
  bool sameHostS3LedgerInstalled=false;
  bool originalHostReplyLaneInstalled=false;
  bool originalFifoAtQuiescentBarrier=false;
};
inline bool same(const TrustedIdentity& client,const DeviceKey& host,
                 uint64_t sourceHandle)noexcept {
  return client.negotiatedFullV1 && client.sessionNonce!=0 &&
    client.streamId!=0 && client.deviceEpoch!=0 &&
    client.sourceDeviceIdentity!=0 &&
    client.sourceDeviceIdentity==sourceHandle &&
    host.sessionNonce==client.sessionNonce &&
    host.streamId==client.streamId &&
    host.deviceEpoch==client.deviceEpoch && host.hostDeviceId!=0;
}
inline bool admits(const HostConfirmedBarrier& proof,
                  const TrustedIdentity& source,
                  bool originalSourceWriterMutexHeld,
                  const OriginalCursor& oldSource)noexcept {
  if(!originalSourceWriterMutexHeld ||
     !same(source,proof.actualHost,proof.sourceDeviceHandle) ||
     !ldb_m105::v1Ready(proof.agreed,
            ldb_m105::CanonicalM100V1Fingerprint) ||
     proof.originalHandshakeReplyUid==UINT32_MAX ||
     proof.nextOriginalUid==UINT32_MAX ||
     proof.nextOriginalOrdinal==UINT64_MAX ||
     !proof.originalReplyUidAuthenticated ||
     !proof.originalReplyFullyConsumed ||
     !proof.officialDxvk261V2BoundToThisHostDevice ||
     !proof.sameHostS3LedgerInstalled ||
     !proof.originalHostReplyLaneInstalled ||
     !proof.originalFifoAtQuiescentBarrier)
    return false;
  uint32_t actualUid=UINT32_MAX;
  uint64_t actualOrdinal=UINT64_MAX;
  return oldSource.read(&actualUid,&actualOrdinal) &&
    actualUid==proof.nextOriginalUid &&
    actualOrdinal==proof.nextOriginalOrdinal &&
    // The original session handshake took an original UID; the next UID
    // must be greater. The original per-frame ordinal can RESTART at 0
    // after Present(), so we never equate it to this persistent UID.
    actualUid>proof.originalHandshakeReplyUid;
}
struct Pending {
  uint32_t originalUid=UINT32_MAX,sourceId=0;
  uint64_t originalOrdinal=UINT64_MAX;
  Kind kind=Kind::VertexBuffer;
  Event event=Event::Create;
  ResourceToken retireToken{};
  bool active=false;
};
template<size_t N=4096>
class ClientActivationGate {
  Phase phase_=Phase::Off;
  TrustedIdentity identity_{};
  DeviceKey host_{};
  uint32_t lastControlUid_=0,firstArmUid_=UINT32_MAX;
  uint64_t firstArmOrdinal_=UINT64_MAX;
  bool seenControl_=false;
  Pending pending_{};
public:
  Phase phase()const noexcept{return phase_;}
  bool readyForDevice(uint64_t sourceHandle)const noexcept {
    return phase_==Phase::Armed &&
       identity_.sourceDeviceIdentity==sourceHandle &&
       sourceHandle!=0;
  }
  bool hasUnconfirmedControl()const noexcept{return pending_.active;}
  const TrustedIdentity& identity()const noexcept{return identity_;}
  const DeviceKey& host()const noexcept{return host_;}
  // M calls after its original Bridge_Response handshake was matched and
  // popped, with original Writer mutex and original queue barrier both
  // held, and before permitting even the first Typed Draw/Set.
  // installSource is M's existing ldb_m105_client_lifecycle::arm, which
  // starts its real M-owned Receipts<N> cache. Do not call twice.
  template<class InstallSource>
  bool armAfterOriginalHostConfirmation(
        const HostConfirmedBarrier& proof,
        const TrustedIdentity& source,
        const OriginalCursor& cursor,
        bool originalWriterLockHeld,InstallSource&& installSource) {
    if(phase_!=Phase::Off || pending_.active ||
       !admits(proof,source,originalWriterLockHeld,cursor))
      return false;
    if(!installSource(source,true))
      return false;
    identity_=source;host_=proof.actualHost;
    firstArmUid_=proof.nextOriginalUid;
    firstArmOrdinal_=proof.nextOriginalOrdinal;
    phase_=Phase::Armed;return true;
  }
  // An outgoing original Create/Destroy Command ALREADY owns a UID and
  // ordinal. Never mint new values in this gate. Call while holding same
  // old source writer mutex, on that command's original lifecycle path.
  // On Retire, M must first fence the old source token under this lock
  // using Receipts::beginRetire; old source ID cannot be reused until ACK.
  bool noteOriginalCommand(uint64_t sourceDevice,uint32_t sourceId,
                           Kind kind,Event event,
                           uint32_t originalUid,uint64_t originalOrdinal,
                           bool originalWriterLockHeld,
                           const ResourceToken* preFencedRetire=nullptr)noexcept{
    if(!originalWriterLockHeld || !readyForDevice(sourceDevice) ||
       pending_.active || !sourceId ||
       originalUid==UINT32_MAX ||
       originalUid<firstArmUid_ ||
       (!seenControl_ && originalUid==firstArmUid_ &&
        originalOrdinal!=firstArmOrdinal_) ||
       (seenControl_ && originalUid<=lastControlUid_) ||
       (kind!=Kind::VertexBuffer && kind!=Kind::IndexBuffer &&
        kind!=Kind::Texture2D) ||
       (event!=Event::Create && event!=Event::Retire))
      return false;
    if(event==Event::Retire &&
       (!preFencedRetire || !preFencedRetire->slot ||
        preFencedRetire->generation==0 ||
        preFencedRetire->deviceEpoch!=identity_.deviceEpoch ||
        preFencedRetire->kind!=uint16_t(kind) ||
        preFencedRetire->reserved!=0))
      return false;
    pending_={originalUid,sourceId,originalOrdinal,kind,event,
              preFencedRetire?*preFencedRetire:ResourceToken{},true};
    return true;
  }
  // The caller has ALREADY received an authenticated original UID-matched
  // Bridge_Response and its HRESULT, and copied the optional exact Wire
  // from original DataQueue BEFORE releasing original read ownership.
  // Original old control Create failure returns an HRESULT only, not a
  // fabricated S3 token: preserve normal original wrapper cleanup.
  // The same M-owned Receipts<N> is used by the real typed D3D9 mapper.
  template<class PoisonRealSource>
  Reply consumeOriginalReply(ldb_m105_source::Receipts<N>& source,
         uint64_t originalSourceDevice,
         uint32_t originalReplyUid,int32_t originalHresult,
         const void* received,size_t receivedBytes,
         bool originalReplyAuthenticated,
         bool originalWriterMutexHeld,
         PoisonRealSource&& poisonActualMClientRuntime)noexcept{
    if(phase_!=Phase::Armed)return Reply::RejectedPoisoned;
    if(!pending_.active)return Reply::RejectedNoPending;
    if(!originalWriterMutexHeld ||
       !originalReplyAuthenticated ||
       !readyForDevice(originalSourceDevice) ||
       originalReplyUid!=pending_.originalUid){
      phase_=Phase::Poisoned;
      try {poisonActualMClientRuntime();}catch(...) { /* stays poisoned */ }
      return Reply::RejectedPoisoned;
    }
    if(originalHresult<0) {
      if(pending_.event!=Event::Create || receivedBytes!=0 ||
         received!=nullptr) {
        phase_=Phase::Poisoned;
      try {poisonActualMClientRuntime();}catch(...) { /* stays poisoned */ }
      return Reply::RejectedPoisoned;
      }
      // Authenticated original Host creation failed. No S3 token exists
      // and the Client must run its legacy CreateTexture/VB/IB cleanup.
      lastControlUid_=pending_.originalUid;seenControl_=true;
      pending_={};return Reply::AuthenticFailedCreate;
    }
    // A genuine original UID-correlated S_FALSE or any positive HRESULT
    // is NOT a successful Host resource Create/Retire acknowledgement.
    // The original session Offer explicitly permits S_FALSE for decline,
    // but a per-resource ACK must be exactly S_OK, with the authentic
    // 64B receipt. Treat even a well-formed 64B Wire attached to S_FALSE
    // as ambiguous, poison the existing M Runtime and NEVER mint token.
    if(originalHresult!=0) {
      phase_=Phase::Poisoned;
      try {poisonActualMClientRuntime();}catch(...) { /* poisoned */ }
      return Reply::RejectedPoisoned;
    }
    Wire w{};
    if(!ldb_m105_lifecycle_wire::decode(received,receivedBytes,&w) ||
       w.sessionNonce!=identity_.sessionNonce ||
       w.streamId!=identity_.streamId ||
       w.deviceEpoch!=identity_.deviceEpoch ||
       w.sourceId!=pending_.sourceId ||
       w.originalUid!=pending_.originalUid ||
       w.originalOrdinal!=pending_.originalOrdinal ||
       w.token.kind!=uint16_t(pending_.kind) ||
       w.event!=uint16_t(pending_.event) ||
       (pending_.event==Event::Retire &&
        std::memcmp(&w.token,&pending_.retireToken,
                    sizeof(ResourceToken))!=0) ||
       !ldb_m105_lifecycle_wire::applyAuthenticated(
           source,identity_,&w,sizeof(w),pending_.originalUid,
           pending_.originalOrdinal,true)){
      phase_=Phase::Poisoned;
      try {poisonActualMClientRuntime();}catch(...) { /* stays poisoned */ }
      return Reply::RejectedPoisoned;
    }
    const auto result=pending_.event==Event::Create?
           Reply::AppliedCreate:Reply::AppliedRetire;
    lastControlUid_=pending_.originalUid;seenControl_=true;
    pending_={};return result;
  }
  // A timeout, disconnect or ambiguous original Bridge_Response must
  // fence this entire same-epoch source session. Original Host may already
  // have created a COM resource, so never re-arm/reset before full drain.
  template<class PoisonRealSource>
  void poisonOnUnconfirmedOriginalReply(bool originalWriterMutexHeld,
                                        PoisonRealSource&& fenceActualSource)noexcept {
    if(originalWriterMutexHeld && phase_==Phase::Armed &&
       pending_.active) {
      phase_=Phase::Poisoned;
      // M's actual ldb_m105_client_lifecycle::poison() stops its
      // previously armed runtime. Gate status alone cannot stop the
      // already-existing legacy OriginalIndexedDraw M105 hook.
      try {fenceActualSource();}catch(...) { /* gate remains poisoned */ }
    }
  }
  // Start shutdown while the original Client Writer lock still fences
  // new Typed writes. Do NOT clear receipts before the Host S3 lifetime
  // and old UploadPool credit have drained.
  template<class FenceRealSource>
  bool stopPublication(bool originalWriterMutexHeld,
                       FenceRealSource&& fenceActualSource)noexcept {
    if(!originalWriterMutexHeld || phase_!=Phase::Armed ||
       pending_.active)return false;
    // Invoke M's existing original Client runtime fence under the SAME
    // original Writer lock, not a second shadow gate. The original
    // CreateDevice/Draw/Reset wiring must honor both gate + runtime states.
    phase_=Phase::Quiescing;
    try {
      if(fenceActualSource())return true;
    }catch(...) { /* unknown partial fence: never re-open */ }
    phase_=Phase::Poisoned;return false;
  }
  // Old Reply arriving after new-session rearm MUST match current epoch
  // and UID+ordinal of a current pending original control. The old
  // source cache must not carry tokens across epoch teardown.
  template<class DisarmRealSource>
  bool completeDisarmAfterDrain(ldb_m105_source::Receipts<N>& receipts,
          bool originalWriterMutexHeld,bool clientStoppedPublishing,
          bool originalUploadLoansReturned,bool oldS3PinsReleased,
          bool oldHostLedgerRetired,bool oldHostEndpointDetached,
          bool originalReplyLoansDrained,
          DisarmRealSource&& disarmActualMClientRuntime)noexcept {
    if(!originalWriterMutexHeld ||
       (phase_!=Phase::Quiescing && phase_!=Phase::Poisoned) ||
       !clientStoppedPublishing ||
       !originalUploadLoansReturned || !oldS3PinsReleased ||
       !oldHostLedgerRetired || !oldHostEndpointDetached ||
       !originalReplyLoansDrained)
      return false;
    // M's actual Source Runtime stays enabled until its *own*
    // disarmAfterQuiescence() succeeds; clearing the S2 gate or its
    // receipt cache alone could leave existing M105 Draw hook armed.
    try {
      if(!disarmActualMClientRuntime())return false;
    }catch(...) {return false;}
    receipts.reset();identity_={};host_={};pending_={};
    seenControl_=false;lastControlUid_=0;
    firstArmUid_=UINT32_MAX;firstArmOrdinal_=UINT64_MAX;
    phase_=Phase::Off;
    return true;
  }
};
} // namespace ldb_m105_s2_client_gate
