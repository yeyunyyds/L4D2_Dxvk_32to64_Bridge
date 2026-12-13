// SPDX-License-Identifier: MIT
// Original game Client32 VB/IB/Tex Create and Destroy opt-in hook.
// No implicit activation; M must negotiate Host UID-V2 + S3+original
// lifecycle reply extension BEFORE calling arm(). Default: all legacy.
// Uses genuine DeviceBridge UID response, reads HRESULT first then exactly
// one 64-byte original DataQueue blob, and updates source Receipts under
// the SAME original DeviceBridge writer mutex used by typed publication.
#pragma once
#if !defined(REMIX_BRIDGE_CLIENT)
#error "M105 original source lifecycle is Client32 only"
#endif
#include "m105_original_lifecycle_reply_wire.h"
#include "m105_original_control_uid_witness.h"
#include <atomic>
#include <cstdint>
#include <cstring>
#include <d3d9.h>
namespace ldb_m105_client_lifecycle {
using Identity=ldb_m101_callsite::TrustedIdentity;
struct Runtime {
  Identity identity{};
  // Preserve the opaque Host DeviceKey ID from the authenticated original
  // CreateDevice ACK. Without this, source could never identify the exact
  // old Host S3 owner in its next original Reset drain Offer.
  uint64_t authenticatedHostDeviceId=0;
  ldb_m105_source::Receipts<4096> receipts{};
  bool enabled=false;
  bool faulted=false;
  // Experimental in-game Draw route, orthogonal to the authenticated
  // CreateDevice/S3 lifecycle. 0=legacy Draw after M105 handshake;
  // 1=at most one attempted typed Draw, then future original Native Draws;
  // 2=continuous typed Draw. Mode0 is the explicit safe default after a
  // reported frozen screen. It does not silently re-execute a published Draw.
  std::atomic<int> drawMode{0};
  std::atomic<uint32_t> oneShotDrawClaimed{0};
};
inline Runtime& runtime() {
  static Runtime state{};
  return state;
}
inline bool ready() noexcept {
  const auto& s=runtime();
  return s.enabled&&!s.faulted;
}
// An attached M105 session is scoped to ONE exact original D3D9 device.
// A second legacy source device MUST NOT append new bytes to its old
// command, consume 64B receipts, or have its Reset blocked.
// Diagnostics ONLY: a faulted but still-attached session remains the same
// source device. Present tracing must not disappear at the very Reset that
// poisoned the stream. This does NOT authorize Create/Retire/typed Draw.
inline bool wasOriginalGameDevice(uint64_t originalDeviceSourceId) noexcept {
  const auto& s=runtime();
  return s.enabled && originalDeviceSourceId!=0 &&
    s.identity.sourceDeviceIdentity==originalDeviceSourceId;
}
inline bool armedForDevice(uint64_t originalDeviceSourceId) noexcept {
  const auto& s=runtime();
  return ready() && originalDeviceSourceId!=0 &&
    s.identity.sourceDeviceIdentity==originalDeviceSourceId;
}
// Once the original MUP1 epoch is faulted, Create must not silently write
// unextended legacy commands to the SAME Host stream. Other original D3D9
// devices have independent compatibility lifetimes.
inline bool mustStopOriginalDevice(uint64_t originalDeviceSourceId) noexcept {
  const auto& s=runtime();
  return s.enabled && s.faulted && originalDeviceSourceId!=0 &&
     s.identity.sourceDeviceIdentity==originalDeviceSourceId;
}
inline bool arm(const Identity& originalVerifiedIdentity,
                bool originalHostV2AndReplyConsumerReady,
                uint64_t authenticHostDeviceId=0) {
  auto& s=runtime();
  if(s.enabled||s.faulted||!originalHostV2AndReplyConsumerReady ||
     !originalVerifiedIdentity.negotiatedFullV1 ||
     !originalVerifiedIdentity.sessionNonce ||
     !originalVerifiedIdentity.sourceDeviceIdentity ||
     !originalVerifiedIdentity.streamId ||
     !originalVerifiedIdentity.deviceEpoch)
    return false;
  s.identity=originalVerifiedIdentity;
  s.authenticatedHostDeviceId=authenticHostDeviceId;
  if(!s.receipts.start(s.identity)) {
    s.identity={};s.authenticatedHostDeviceId=0;return false;
  }
  s.drawMode.store(0,std::memory_order_release);
  s.oneShotDrawClaimed.store(0,std::memory_order_release);
  s.enabled=true;return true;
}
inline void poison() noexcept {runtime().faulted=true;}
inline bool installedHostDeviceKey(ldb_m105::DeviceKey& out)noexcept {
  out={};
  const auto& s=runtime();
  if(!ready() || !s.authenticatedHostDeviceId)return false;
  out={s.identity.sessionNonce,s.identity.streamId,
       s.identity.deviceEpoch,s.authenticatedHostDeviceId};
  return true;
}
inline bool configureOriginalDrawMode(int mode) noexcept {
  auto& s=runtime();
  if(!ready() || mode<0 || mode>2)return false;
  s.oneShotDrawClaimed.store(0,std::memory_order_release);
  s.drawMode.store(mode,std::memory_order_release);
  return true;
}
inline bool makeOriginalControlHint(
     uint32_t sourceId,ldb_m100::Kind kind,
     ldb_m105_control::Event event,uint32_t originalUid,
     uint64_t originalOrdinal,ldb_m105_control::Hint* hint) {
  auto& state=runtime();
  if(!hint || !ready() ||
     state.identity.sourceDeviceIdentity==0 ||
     state.identity.sourceDeviceIdentity>UINT32_MAX) {
    poison();return false;
  }
  if(!ldb_m105_control::create(
       uint32_t(state.identity.sourceDeviceIdentity),
       sourceId,kind,event,originalUid,originalOrdinal,*hint)) {
    poison();return false;
  }
  return true;
}

// Must only reset when old original Writer loan has fully drained and the
// Host S3 ledger has been retired. Never revive a faulted same-epoch stream.
inline bool disarmAfterQuiescence() noexcept {
  auto& s=runtime();
  // The original FIFO/Host/S3 proofs are separate necessary conditions,
  // supplied by the ordered Reset drain protocol. Never destroy live source
  // receipt authority or a Retire tombstone merely because the caller asks.
  if(!s.enabled || !s.receipts.quiescent())return false;
  s.enabled=false;s.receipts.reset();s.identity={};
  s.authenticatedHostDeviceId=0;s.faulted=false;
  s.drawMode.store(0,std::memory_order_release);
  s.oneShotDrawClaimed.store(0,std::memory_order_release);
  return true;
}
// Same original Writer mutex, exact 0xfffc Host ACK. Empty source can
// disarm now; live S2 registrations stay quarantined until BACKEND Reset.
inline bool originalResetHostEpochRevokedAfterAck() noexcept {
  auto& s=runtime();
  if(!s.enabled || s.faulted)return false;
  if(s.receipts.quiescent())return disarmAfterQuiescence();
  return s.receipts.resetFrozen() &&
      s.receipts.acknowledgeHostEpochRevocation(s.identity,true,true);
}
// The original UID/HRESULT backend Reset success has been checked, and
// the Writer mutex remains locked; old live tokens must be retired BEFORE
// the normal old writer can reopen. Failed backend Reset never calls this.
inline bool originalBackendResetFinishSource() noexcept {
  auto& s=runtime();
  if(!s.enabled)return true; // empty-ledger disarmed at actual Host ACK
  if(s.faulted || !s.receipts.finishAfterBackendReset(
       s.identity,true,true))return false;
  s.enabled=false;s.identity={};s.authenticatedHostDeviceId=0;
  s.faulted=false;s.drawMode.store(0,std::memory_order_release);
  s.oneShotDrawClaimed.store(0,std::memory_order_release);
  return true;
}
template<class OriginalBridge>
HRESULT originalCreateResponse(uint32_t sourceId,ldb_m100::Kind kind,
                               uint32_t uid,uint64_t ordinal,
                               bool* originalResponded=nullptr) {
  if(originalResponded)*originalResponded=false;
  if(!ready() || !sourceId) {poison();return D3DERR_DEVICELOST;}
  const auto status=OriginalBridge::waitForCommand(
      Commands::Bridge_Response,GlobalOptions::getAckTimeout(),
      nullptr,true,uid);
  if(status!=bridge_util::Result::Success) {
    poison();return D3DERR_DEVICELOST;
  }
  if(originalResponded)*originalResponded=true;
  const HRESULT hr=HRESULT(OriginalBridge::get_data());
  if(hr!=S_OK) {
    OriginalBridge::pop_front();
    // A failed original Create legitimately returns its old HRESULT
    // without any ResourceToken. A non-S_OK *positive* response,
    // including S_FALSE, is an ambiguous Host registration and must
    // terminally fault this original Client epoch rather than creating
    // a token from a plausible-looking 64-byte receipt.
    if(SUCCEEDED(hr)) {
      poison();
      return D3DERR_DEVICELOST;
    }
    return hr;
  }
  void* raw=nullptr;
  const auto byteCount=OriginalBridge::get_data(&raw);
  ldb_m105_lifecycle_wire::Wire w{};
  const bool valid=ldb_m105_lifecycle_wire::decode(raw,byteCount,&w) &&
     w.sourceId==sourceId &&
     w.event==uint16_t(ldb_m105_host_lifecycle::Event::Created) &&
     w.token.kind==uint16_t(kind) &&
     w.originalUid==uid && w.originalOrdinal==ordinal;
  OriginalBridge::pop_front();
  if(!valid || !OriginalBridge::m105ApplyOriginalLifecycleReply(
       runtime().receipts,runtime().identity,w,uid,ordinal)) {
    poison();return D3DERR_DEVICELOST;
  }
  return hr;
}
// Source release boundary: fence immediately, BEFORE sending the original
// Destroy; unknown legacy-only resources remain on their old path.
template<class OriginalBridge>
int originalBeginRetire(uint32_t sourceId,ldb_m100::Kind kind,
                        ldb_m100::ResourceToken* token,
                        uint64_t originalParentDevice=0) {
  // A failed in-flight M100 publication or Reset poisons the entire
  // original source device epoch. Destroy cannot fall back to legacy
  // without an authenticated old S3 Retire; that would strand the Host
  // ledger and permit source ID reuse. Separate legacy devices can.
  if(originalParentDevice &&
     mustStopOriginalDevice(originalParentDevice))return -1;
  if(!ready() || (originalParentDevice &&
     runtime().identity.sourceDeviceIdentity!=originalParentDevice))return 0;
  const int state=OriginalBridge::m105FenceOriginalRetire(
      runtime().receipts,runtime().identity,sourceId,kind,token);
  if(state<0)poison();
  return state;
}
template<class OriginalBridge>
bool originalRetireResponse(uint32_t sourceId,
                            uint32_t uid,uint64_t ordinal,
                            const ldb_m100::ResourceToken& expectedToken) {
  if(!ready() || !sourceId)return false;
  if(OriginalBridge::waitForCommand(Commands::Bridge_Response,
       GlobalOptions::getAckTimeout(),nullptr,true,uid)
       !=bridge_util::Result::Success) {
    poison();return false;
  }
  const HRESULT hr=HRESULT(OriginalBridge::get_data());
  if(hr!=S_OK) {
    // Retire is only verified by S_OK + the exact original 64-byte
    // token/UID/ordinal reply. Never release source tombstone for
    // S_FALSE or another non-S_OK success code.
    OriginalBridge::pop_front();poison();return false;
  }
  void* raw=nullptr;
  const auto count=OriginalBridge::get_data(&raw);
  ldb_m105_lifecycle_wire::Wire w{};
  const bool valid=ldb_m105_lifecycle_wire::decode(raw,count,&w) &&
    w.sourceId==sourceId &&
    w.event==uint16_t(ldb_m105_host_lifecycle::Event::Retired) &&
    w.originalUid==uid && w.originalOrdinal==ordinal &&
    std::memcmp(&w.token,&expectedToken,sizeof(expectedToken))==0;
  OriginalBridge::pop_front();
  if(!valid || !OriginalBridge::m105ApplyOriginalLifecycleReply(
       runtime().receipts,runtime().identity,w,uid,ordinal)) {
    poison();return false;
  }
  return true;
}
// First original GAME source positive-path smoke: ONE known-count MUP1
// public DrawIndexedPrimitive record, not MUP2 and not a performance batch.
// MUST stay default OFF until the original Create/Destroy/S3/DXVK261
// session handshake really armed this exact D3D9 device. If the sender
// faulted after publication, NEVER fall back to legacy and duplicate Draw.
enum class IndexedDrawRoute:uint8_t {
  LegacyBeforePublish=0,OriginalTypedPublished=1,StopNoReplay=2
};
template<class OriginalBridge>
IndexedDrawRoute originalIndexedDraw(
    uint64_t originalDeviceSourceId, uint32_t primitive,
    int32_t baseVertex,uint32_t minIndex,uint32_t vertices,
    uint32_t startIndex,uint32_t count,
    bool ordinaryResponseRequired) {
  auto& s=runtime();
  // A previously armed source device may already have published M100.
  // Poison/Reset is terminal for that epoch: routing any subsequent Draw
  // back into scalar Native could duplicate GPU effects or cross epochs.
  // Legacy devices retain their independent ordinary dispatch path.
  if(s.enabled && s.faulted && originalDeviceSourceId!=0 &&
     s.identity.sourceDeviceIdentity==originalDeviceSourceId)
    return IndexedDrawRoute::StopNoReplay;
  if(!ready() || ordinaryResponseRequired ||
     s.identity.sourceDeviceIdentity!=originalDeviceSourceId)
    return IndexedDrawRoute::LegacyBeforePublish;
  const int mode=s.drawMode.load(std::memory_order_acquire);
  if(mode==0)return IndexedDrawRoute::LegacyBeforePublish;
  // The claim occurs before taking original PSCS credit or allocating an
  // original UID. A racing second caller cannot submit another one-shot
  // block. Later native Draws are NEW commands following the prior MUP1
  // FIFO record; they are never replay of the already published Draw.
  if(mode==1 &&
     s.oneShotDrawClaimed.exchange(1,std::memory_order_acq_rel)!=0)
    return IndexedDrawRoute::LegacyBeforePublish;
  if(mode!=1 && mode!=2)return IndexedDrawRoute::StopNoReplay;
  ldb_m101_callsite::Call call{};
  call.kind=ldb_m101_callsite::CallKind::DrawIndexed;
  call.indexed=ldb_m100::DrawIndexed{
      primitive,baseVertex,minIndex,vertices,startIndex,count};
  const ldb_m101_callsite::ResourceAuthority auth{
      &s.receipts,ldb_m105_source::Receipts<4096>::resolveExisting};
  uint32_t firstOriginalUid=0;
  bool sourceProvedNoPublish=false;
  const auto result=OriginalBridge::m105SubmitOriginalTyped(
     s.identity.sessionNonce,s.identity.streamId,s.identity.deviceEpoch,
     &call,1,s.identity,auth,firstOriginalUid,&sourceProvedNoPublish);
  if(result==bridge_util::Result::Success)
    return IndexedDrawRoute::OriginalTypedPublished;
  // The writer may have installed the original FIFO record even if its
  // publication callback returned failure. A Bridge healthy() check is
  // NOT proof of zero GPU effects. Only a preflight reject before taking
  // any UploadPool/UID credit can re-enter original Native safely.
  if(sourceProvedNoPublish && OriginalBridge::healthy())
    return IndexedDrawRoute::LegacyBeforePublish;
  poison();
  return IndexedDrawRoute::StopNoReplay;
}
inline bool originalResetMustStop(uint64_t originalDeviceSourceId) noexcept {
  auto& s=runtime();
  // Reset cannot safely advance the old epoch before true original
  // Client/Host FIFO, S3 pins and ledger drain. Fence future M100 Draws
  // *now* instead of only rejecting this Reset HRESULT. An unrelated
  // legacy device remains unaffected.
  if(s.enabled && originalDeviceSourceId!=0 &&
     s.identity.sourceDeviceIdentity==originalDeviceSourceId) {
    s.faulted=true;
    return true;
  }
  return false;
}
} // namespace ldb_m105_client_lifecycle
