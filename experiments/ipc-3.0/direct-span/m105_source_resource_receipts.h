// SPDX-License-Identifier: MIT
// M105 experimental x86 source-side resource identity receipt table.
// Not a second IPC queue/allocator: original Create/Destroy/Reset and the
// x64 Host's confirmed registration MUST supply every token. Default OFF.
// Caller holds the ORIGINAL DeviceBridge serialization/resource lock for
// register/retire/resolve. Do not call from a concurrently unlocked reader.
#pragma once
#include "m101_d3d9_typed_mapper.h"
#include <array>
#include <cstdint>
namespace ldb_m105_source {
using ldb_m100::Kind;
using ldb_m100::ResourceToken;
using ldb_m101_callsite::TrustedIdentity;
struct Entry {
  uint32_t sourceId=0;
  uint64_t sourceDevice=0;
  uint64_t session=0;
  uint32_t stream=0;
  ResourceToken token{};
  bool active=false;
  bool retiring=false; // blocks all fast-path lookups before Host ACK
  // A real original Create Command was sent, but its UID-matched Host
  // Bridge_Response (HRESULT+64B) has NOT yet arrived. The Source cannot
  // invent a ResourceToken, yet must remember that an unextended legacy
  // Destroy is now unsafe. Same EXISTING Receipts table, no second queue.
  bool issuedCreate=false;
  uint16_t issuedKind=0;
};
// A bounded cache of *receipts*, not an authority minting slots or generations.
// It fails closed when full; never guesses a missing / reused token.
template<size_t N=256> class Receipts {
  static_assert(N>0,"nonempty table");
  std::array<Entry,N> entries_{};
  TrustedIdentity identity_{};
  bool ready_=false;
  static bool valid(const TrustedIdentity& id,const ResourceToken& t) noexcept {
    return id.negotiatedFullV1 && id.sessionNonce && id.sourceDeviceIdentity &&
      id.streamId && id.deviceEpoch && t.slot && t.slot!=UINT32_MAX &&
      t.generation && t.generation!=UINT32_MAX &&
      t.deviceEpoch==id.deviceEpoch && t.reserved==0 &&
      (t.kind==uint16_t(Kind::VertexBuffer) ||
       t.kind==uint16_t(Kind::IndexBuffer) ||
       t.kind==uint16_t(Kind::Texture2D));
  }
  bool scope(const TrustedIdentity& id)const noexcept {
    return ready_ && id.sessionNonce==identity_.sessionNonce &&
      id.sourceDeviceIdentity==identity_.sourceDeviceIdentity &&
      id.streamId==identity_.streamId && id.deviceEpoch==identity_.deviceEpoch &&
      id.negotiatedFullV1;
  }
public:
  // Requires old queue drained and Host resource epoch invalidated first.
  void reset() noexcept {entries_={};identity_={};ready_=false;}
  bool start(const TrustedIdentity& id) noexcept {
    if(ready_ || !id.negotiatedFullV1 || !id.sessionNonce ||
       !id.sourceDeviceIdentity || !id.streamId || !id.deviceEpoch)return false;
    entries_={};identity_=id;ready_=true;return true;
  }
  // Call after the ORIGINAL Create command has been fully issued and
  // BEFORE blocking for its original UID-correlated Host reply. Called
  // while holding original Client DeviceBridge writer lock. If Host
  // Create succeeds but the old ACK is lost, keep the source marked
  // until whole-session drain; NEVER send a blind legacy Destroy.
  bool beginUnconfirmedCreate(const TrustedIdentity& id,
                              uint32_t sourceId,Kind kind)noexcept {
    if(!scope(id) || !sourceId ||
       (kind!=Kind::VertexBuffer && kind!=Kind::IndexBuffer &&
        kind!=Kind::Texture2D))return false;
    for(const auto& e:entries_)
      if(e.sourceId==sourceId &&
         (e.active || e.retiring || e.issuedCreate))
        return false; // no duplicate / ABA while an old loan is live
    for(auto& e:entries_)if(!e.active && !e.retiring && !e.issuedCreate) {
      e={};
      e.sourceId=sourceId;
      e.sourceDevice=id.sourceDeviceIdentity;
      e.session=id.sessionNonce;e.stream=id.streamId;
      e.issuedCreate=true;e.issuedKind=uint16_t(kind);
      return true;
    }
    return false;
  }
  // ONLY a genuinely matched old negative HRESULT proves Host did NOT
  // create an authenticated S3 resource. S_FALSE/timeout/wrong UID cannot
  // clear a pending Create. Caller owns the original writer mutex.
  bool confirmedNoHostCreate(const TrustedIdentity& id,uint32_t sourceId,
                             Kind kind,bool originalFailedReplyAuthenticated)noexcept {
    if(!scope(id)||!sourceId||!originalFailedReplyAuthenticated)return false;
    for(auto& e:entries_)if(e.issuedCreate && e.sourceId==sourceId &&
        e.sourceDevice==id.sourceDeviceIdentity &&
        e.session==id.sessionNonce && e.stream==id.streamId &&
        e.issuedKind==uint16_t(kind)) {
      e={};return true;
    }
    return false;
  }
  // Used by Destroy even AFTER actual Runtime::poison() made ready() false.
  // A resource that was issued, registered or is awaiting Retire ACK
  // belongs to this experimental session; it cannot be sent through
  // unextended legacy Destroy. An unrelated original legacy object still
  // returns false. Caller must hold original DeviceBridge writer mutex.
  bool issuedOrOwned(const TrustedIdentity& id,uint32_t sourceId,
                     Kind kind)const noexcept {
    if(!scope(id)||!sourceId)return false;
    for(const auto& e:entries_)
      if(e.sourceId==sourceId &&
         e.sourceDevice==id.sourceDeviceIdentity &&
         e.session==id.sessionNonce && e.stream==id.streamId &&
         ((e.issuedCreate && e.issuedKind==uint16_t(kind)) ||
          ((e.active||e.retiring) &&
           e.token.kind==uint16_t(kind))))return true;
    return false;
  }

  // Must follow SUCCESSFUL original x64 registration and its ordered receipt.
  // Never register simply because the game returned a source object ID.
  bool confirmedCreate(const TrustedIdentity& id,uint32_t sourceId,
                       Kind kind,const ResourceToken& token,
                       bool hostRegistered) noexcept {
    if(!scope(id) || !hostRegistered || !sourceId || !valid(id,token) ||
       token.kind!=uint16_t(kind))return false;
    // An in-flight retirement still owns its source ID and Host slot.
    // Never admit a new generation while the older slot could be in flight.
    for(const auto& e:entries_)if((e.active || e.retiring) &&
      (e.sourceId==sourceId || e.token.slot==token.slot))
      return false;
    // If the actual original Client Create had been issued, only its
    // still-unconfirmed source ID/kind may consume this Host receipt.
    // Do not allocate a second registry entry for the same source ID.
    for(auto& e:entries_)if(e.issuedCreate &&
        e.sourceId==sourceId && e.sourceDevice==id.sourceDeviceIdentity &&
        e.session==id.sessionNonce && e.stream==id.streamId) {
      if(e.issuedKind!=uint16_t(kind))return false;
      e.token=token;e.active=true;e.retiring=false;
      e.issuedCreate=false;e.issuedKind=0;return true;
    }
    for(auto& e:entries_)if(e.sourceId==sourceId && e.issuedCreate)
      return false;
    // Compatibility with existing source-only Host confirmedCreate
    // fixtures that do not model original Client issuance.
    for(auto& e:entries_)if(!e.active && !e.retiring && !e.issuedCreate) {
      e={sourceId,id.sourceDeviceIdentity,id.sessionNonce,id.streamId,token,true,false};
      return true;
    }
    return false;
  }
  // Called at the ORIGINAL source Destroy/Release boundary, BEFORE any
  // later state/Draw publication. Do not wait for x64 Host ACK to make the
  // old token unreachable. Caller holds the same original writer mutex.
  bool beginRetire(const TrustedIdentity& id,uint32_t sourceId,
                   const ResourceToken& token) noexcept {
    if(!scope(id)||!sourceId)return false;
    for(auto& e:entries_)if(e.active&&e.sourceId==sourceId &&
      e.token.slot==token.slot && e.token.generation==token.generation &&
      e.token.deviceEpoch==token.deviceEpoch && e.token.kind==token.kind) {
      e.active=false;e.retiring=true;return true;
    }
    return false;
  }
  // After ordered Host retire/Destroy ACK release the tombstone. A failed
  // Host operation keeps the ID/slot fenced until whole-session Reset.
  bool confirmedRetire(const TrustedIdentity& id,uint32_t sourceId,
                       const ResourceToken& token,bool hostRetired) noexcept {
    if(!scope(id)||!hostRetired||!sourceId)return false;
    for(auto& e:entries_)if(e.retiring&&e.sourceId==sourceId &&
      e.token.slot==token.slot && e.token.generation==token.generation &&
      e.token.deviceEpoch==token.deviceEpoch && e.token.kind==token.kind) {
      e={};return true;
    }
    return false;
  }
  // This function intentionally does NOT lock; it runs under the original
  // source resource/Writer lock. Revalidate under that lock at append time.
  bool lookup(const TrustedIdentity& id,uint32_t sourceId,
              Kind expected,ResourceToken* out)const noexcept {
    if(out)*out={};
    if(!out||!scope(id)||!sourceId)return false;
    for(const auto& e:entries_)if(e.active&&e.sourceId==sourceId &&
      e.sourceDevice==id.sourceDeviceIdentity&&e.session==id.sessionNonce &&
      e.stream==id.streamId&&e.token.kind==uint16_t(expected) &&
      valid(id,e.token)) { *out=e.token;return true; }
    return false;
  }
  static bool resolveExisting(void* ctx,const TrustedIdentity& id,
                              uint32_t sourceId,Kind expected,
                              ResourceToken* out) noexcept {
    return ctx&&static_cast<const Receipts*>(ctx)->lookup(id,sourceId,expected,out);
  }
};
} // namespace ldb_m105_source
