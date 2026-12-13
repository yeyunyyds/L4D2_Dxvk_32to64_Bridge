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
  bool scope(const DeviceKey& d) const noexcept {
    return installed_ && !faulted_ &&
      key_.sessionNonce==d.sessionNonce && key_.streamId==d.streamId &&
      key_.deviceEpoch==d.deviceEpoch && key_.hostDeviceId==d.hostDeviceId;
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
    return scope(d) && api.context==api_.context &&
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
  // Only after Client publication is disabled, original queue is drained
  // and all verified S3 refs are retired. NEVER forcibly clear live state.
  bool clearAfterDrain() noexcept {
    if(!quiescent())return false;
    slots_={};key_={};api_={};reply_={};agreement_={};
    installed_=false;faulted_=false;return true;
  }
};
} // namespace ldb_m105_host_lifecycle
