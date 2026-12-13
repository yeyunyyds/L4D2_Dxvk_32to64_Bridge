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
#include <cstdint>
#include <cstring>
#include <d3d9.h>
namespace ldb_m105_client_lifecycle {
using Identity=ldb_m101_callsite::TrustedIdentity;
struct Runtime {
  Identity identity{};
  ldb_m105_source::Receipts<4096> receipts{};
  bool enabled=false;
  bool faulted=false;
};
inline Runtime& runtime() {
  static Runtime state{};
  return state;
}
inline bool ready() noexcept {
  const auto& s=runtime();
  return s.enabled&&!s.faulted;
}
inline bool arm(const Identity& originalVerifiedIdentity,
                bool originalHostV2AndReplyConsumerReady) {
  auto& s=runtime();
  if(s.enabled||s.faulted||!originalHostV2AndReplyConsumerReady ||
     !originalVerifiedIdentity.negotiatedFullV1 ||
     !originalVerifiedIdentity.sessionNonce ||
     !originalVerifiedIdentity.sourceDeviceIdentity ||
     !originalVerifiedIdentity.streamId ||
     !originalVerifiedIdentity.deviceEpoch)
    return false;
  s.identity=originalVerifiedIdentity;
  if(!s.receipts.start(s.identity))return false;
  s.enabled=true;return true;
}
inline void poison() noexcept {runtime().faulted=true;}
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
  if(!s.enabled)return false;
  s.enabled=false;s.receipts.reset();s.identity={};s.faulted=false;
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
  if(FAILED(hr)) {
    OriginalBridge::pop_front();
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
                        ldb_m100::ResourceToken* token) {
  if(!ready())return 0;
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
  if(FAILED(hr)) {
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
inline bool originalResetMustStop()noexcept {
  return runtime().enabled; // fail closed until M implements epoch migration
}
} // namespace ldb_m105_client_lifecycle
