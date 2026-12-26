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
};
// A bounded cache of *receipts*, not an authority minting slots or generations.
// It fails closed when full; never guesses a missing / reused token.
template<size_t N=256> class Receipts {
  static_assert(N>0,"nonempty table");
  std::array<Entry,N> entries_{};
  TrustedIdentity identity_{};
  bool ready_=false;
  // Reset quarantine revokes only bridge registration authority; it never
  // releases a game-owned D3D9 COM object or manufactures a Host receipt.
  enum class ResetPhase:uint8_t { Normal=0, Frozen=1, HostRevoked=2 };
  ResetPhase resetPhase_=ResetPhase::Normal;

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
    return ready_ && resetPhase_==ResetPhase::Normal && id.sessionNonce==identity_.sessionNonce &&
      id.sourceDeviceIdentity==identity_.sourceDeviceIdentity &&
      id.streamId==identity_.streamId && id.deviceEpoch==identity_.deviceEpoch &&
      id.negotiatedFullV1;
  }
public:
  struct ResetSnapshot {uint32_t active=0,retiring=0;};
  ResetSnapshot resetSnapshot()const noexcept {
    ResetSnapshot snapshot{};
    for(const auto& e:entries_){
      if(e.active)++snapshot.active;
      if(e.retiring)++snapshot.retiring;
    }
    return snapshot;
  }
  // Only callable after source STOP and under the exact original writer lock.
  // Existing live registrations MAY remain, but no pending Retire is allowed:
  // its unconsumed ACK could otherwise mutate the source table after sealing.
  // This local freeze is NOT permission to send Host 0xfffc S_OK.
  bool freezeForHostEpochRevocation(const TrustedIdentity& id,
      bool originalWriterLockHeld,bool allPublishersStopped) noexcept {
    if(!scope(id) || !originalWriterLockHeld || !allPublishersStopped ||
       resetSnapshot().retiring)return false;
    resetPhase_=ResetPhase::Frozen;return true;
  }
  bool resetFrozen()const noexcept {return resetPhase_!=ResetPhase::Normal;}
  // Host has independently revoked its added registration authority after
  // draining the old queue, loans, pins and S3 operations. A copied/wrong
  // ACK MUST NOT call this; it does not touch the game's underlying COM.
  bool acknowledgeHostEpochRevocation(const TrustedIdentity& id,
      bool authenticatedSameUidAck,bool sameOriginalWriterLockHeld) noexcept {
    if(!ready_ || resetPhase_!=ResetPhase::Frozen ||
       !authenticatedSameUidAck || !sameOriginalWriterLockHeld ||
       id.sessionNonce!=identity_.sessionNonce ||
       id.sourceDeviceIdentity!=identity_.sourceDeviceIdentity ||
       id.streamId!=identity_.streamId ||
       id.deviceEpoch!=identity_.deviceEpoch || !id.negotiatedFullV1)
      return false;
    resetPhase_=ResetPhase::HostRevoked;return true;
  }
  // The x86 backend Reset and its original UID/HRESULT must then succeed.
  // Failed / uncertain Reset stays quarantined (no old token resurrection).
  bool finishAfterBackendReset(const TrustedIdentity& id,
      bool authenticatedBackendSuccess,bool sameOriginalWriterLockHeld) noexcept {
    if(!ready_ || resetPhase_!=ResetPhase::HostRevoked ||
       !authenticatedBackendSuccess || !sameOriginalWriterLockHeld ||
       id.sessionNonce!=identity_.sessionNonce ||
       id.sourceDeviceIdentity!=identity_.sourceDeviceIdentity ||
       id.streamId!=identity_.streamId ||
       id.deviceEpoch!=identity_.deviceEpoch || !id.negotiatedFullV1)
      return false;
    entries_={};identity_={};ready_=false;
    resetPhase_=ResetPhase::Normal;return true;
  }
  // An original Reset/epoch transition may not clear this source table
  // while ANY acknowledged resource or unacknowledged retire tombstone
  // exists. The caller MUST also separately prove ordered FIFO drain,
  // Host ledger drain and all S3 COM pin/Release completion.
  // This is a LOCAL necessary condition only, never a Host approval.
  // Caller holds the original DeviceBridge writer/resource lock.
  bool quiescent() const noexcept {
    if(!ready_ || resetPhase_!=ResetPhase::Normal)return false;
    for(const auto& e:entries_)
      if(e.active || e.retiring)return false;
    return true;
  }
  // Requires old queue drained and Host resource epoch invalidated first.
  void reset() noexcept {
    // Legacy teardown is not a Reset authorization. In quarantine, a
    // unilateral reset() must NEVER reopen old epoch lookup/publication.
    if(resetPhase_!=ResetPhase::Normal)return;
    entries_={};identity_={};ready_=false;
  }
  bool start(const TrustedIdentity& id) noexcept {
    if(ready_ || resetPhase_!=ResetPhase::Normal || !id.negotiatedFullV1 || !id.sessionNonce ||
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
    // An in-flight retirement still owns its source ID and Host slot.
    // Never admit a new generation while the older slot could be in flight.
    for(const auto& e:entries_)if((e.active || e.retiring) &&
      (e.sourceId==sourceId || e.token.slot==token.slot))
      return false;
    for(auto& e:entries_)if(!e.active && !e.retiring) {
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
