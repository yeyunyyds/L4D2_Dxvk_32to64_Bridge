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
  // Must follow SUCCESSFUL original x64 registration and its ordered receipt.
  // Never register simply because the game returned a source object ID.
  bool confirmedCreate(const TrustedIdentity& id,uint32_t sourceId,
                       Kind kind,const ResourceToken& token,
                       bool hostRegistered) noexcept {
    if(!scope(id) || !hostRegistered || !sourceId || !valid(id,token) ||
       token.kind!=uint16_t(kind))return false;
    // No live duplicate source ID or aliased live token permitted.
    for(const auto& e:entries_)if(e.active &&
      (e.sourceId==sourceId || (e.token.slot==token.slot &&
       e.token.generation==token.generation && e.token.kind==token.kind)))
      return false;
    for(auto& e:entries_)if(!e.active) {
      e={sourceId,id.sourceDeviceIdentity,id.sessionNonce,id.streamId,token,true};
      return true;
    }
    return false;
  }
  // Must follow original ordered Host retire/Destroy success.
  bool confirmedRetire(const TrustedIdentity& id,uint32_t sourceId,
                       const ResourceToken& token,bool hostRetired) noexcept {
    if(!scope(id)||!hostRetired||!sourceId)return false;
    for(auto& e:entries_)if(e.active&&e.sourceId==sourceId &&
      e.token.slot==token.slot && e.token.generation==token.generation &&
      e.token.deviceEpoch==token.deviceEpoch && e.token.kind==token.kind) {
      e.active=false;return true;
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
