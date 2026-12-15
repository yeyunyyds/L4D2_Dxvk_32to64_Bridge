// SPDX-License-Identifier: MIT
// M105 opt-in ORIGINAL DeviceBridge resource command UID↔ordinal evidence.
// Native source Command allocates BOTH while holding its original writer
// mutex. This hint may only travel in that SAME original command DataQueue
// after verified negotiation; never on a second channel or as a new UID.
//
// Host MUST only call observe() after its original waitForCommand owns the
// real command head and after it has consumed the original RPC UID.
// Evidence is authenticated by original queue ownership + active stream
// handshake. It is NOT a cryptographic proof against a malicious process.
#pragma once
#include "m105_integration_seam.h"
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <type_traits>
namespace ldb_m105_control {
constexpr uint32_t Magic=0x35444f52u; // ROD5 little endian
constexpr uint16_t Abi=1;
enum class Event:uint16_t { Create=1,Retire=2 };
struct alignas(8) Hint {
  uint32_t magic=Magic;
  uint16_t abi=Abi;
  uint16_t event=0;
  uint32_t originalUid=0;
  uint32_t originalX86DeviceHandle=0;
  uint32_t originalResourceId=0;
  uint16_t resourceKind=0;
  uint16_t reserved=0;
  uint64_t originalOrdinal=0;
};
static_assert(sizeof(Hint)==32 && std::is_trivially_copyable<Hint>::value,
              "M105 source lifecycle original control metadata ABI 32");
inline bool create(uint32_t sourceDevice,uint32_t sourceResource,
                   ldb_m100::Kind kind,Event event,
                   uint32_t originalUid,uint64_t originalOrdinal,Hint& out) {
  if(!sourceDevice || !sourceResource ||
     originalUid==UINT32_MAX ||
     (event!=Event::Create && event!=Event::Retire) ||
     (kind!=ldb_m100::Kind::VertexBuffer &&
      kind!=ldb_m100::Kind::IndexBuffer &&
      kind!=ldb_m100::Kind::Texture2D))return false;
  out=Hint{};
  out.event=uint16_t(event);out.originalUid=originalUid;
  out.originalX86DeviceHandle=sourceDevice;
  out.originalResourceId=sourceResource;
  out.resourceKind=uint16_t(kind);
  out.originalOrdinal=originalOrdinal;
  return true;
}
inline bool parse(const void* bytes,size_t size,Hint& out) {
  if(!bytes || size!=sizeof(Hint))return false;
  Hint h{};std::memcpy(&h,bytes,sizeof(h));
  if(h.magic!=Magic||h.abi!=Abi||h.reserved ||
     !h.originalX86DeviceHandle || !h.originalResourceId ||
     h.originalUid==UINT32_MAX ||
     (h.event!=1 && h.event!=2) ||
     (h.resourceKind!=uint16_t(ldb_m100::Kind::VertexBuffer) &&
      h.resourceKind!=uint16_t(ldb_m100::Kind::IndexBuffer) &&
      h.resourceKind!=uint16_t(ldb_m100::Kind::Texture2D)))
    return false;
  out=h;return true;
}
class OriginalOrderedWitness {
  ldb_m105::DeviceKey device_{};
  uint32_t originalX86Device_=0;
  uint64_t lastOrdinal_=0;
  uint32_t lastUid_=0;
  bool armed_=false;
  bool fault_=false;
  bool seen_=false;
public:
  // Source NEXT original UID and NEXT logical ordinal frontier MUST come
  // from the original writer mutex at an authenticated FIFO fence.
  // The first original command is permitted to use UID0 / ordinal0.
  // Never infer one cursor from the numeric value of the other.
  bool arm(const ldb_m105::DeviceKey& device,uint32_t originalX86Device,
           uint32_t nextOriginalUid,uint64_t nextOriginalOrdinal,
           bool completedOriginalQueueHandshake) noexcept {
    if(armed_||fault_||!completedOriginalQueueHandshake||
       !device.sessionNonce||!device.streamId||!device.deviceEpoch||
       !device.hostDeviceId||!originalX86Device||
       nextOriginalUid==UINT32_MAX ||
       nextOriginalOrdinal==UINT64_MAX)return false;
    device_=device;originalX86Device_=originalX86Device;
    lastUid_=nextOriginalUid;lastOrdinal_=nextOriginalOrdinal;
    armed_=true;return true;
  }
  // A completed original FIFO control command is an observed *lower bound*,
  // never a prediction of the source's NEXT UID or frame-local ordinal.
  // The next resource hint must have a strictly greater authentic UID.
  // Used for the real CreateDevice Offer, whose command was already owned
  // by the Host before its original UID-correlated ACK was published.
  bool armAfterObservedOriginalFence(const ldb_m105::DeviceKey& device,
             uint32_t originalX86Device,uint32_t observedFenceUid,
             uint64_t observedFenceOrdinal,
             bool originalFenceOwnedAndCompleted) noexcept {
    if(!arm(device,originalX86Device,observedFenceUid,
            observedFenceOrdinal,originalFenceOwnedAndCompleted))return false;
    // The fence itself is the last authenticated original command. Treat
    // its UID as consumed, not as the first future resource command.
    seen_=true;
    return true;
  }
  bool matches(const ldb_m105::DeviceKey& d)const noexcept {
    return armed_&&!fault_&&device_.sessionNonce==d.sessionNonce&&
      device_.streamId==d.streamId&&device_.deviceEpoch==d.deviceEpoch&&
      device_.hostDeviceId==d.hostDeviceId;
  }
  bool observe(const ldb_m105::DeviceKey& actualDevice,
               uint32_t observedOriginalCommandUid,
               uint32_t originalSourceHandle,
               ldb_m100::Kind expectedKind,Event expectedEvent,
               const void* originalQueueBlob,size_t blobBytes) noexcept {
    if(!matches(actualDevice))return false;
    Hint h{};
    if(!parse(originalQueueBlob,blobBytes,h) ||
       h.originalX86DeviceHandle!=originalX86Device_ ||
       h.originalResourceId!=originalSourceHandle ||
       h.originalUid!=observedOriginalCommandUid ||
       h.resourceKind!=uint16_t(expectedKind) ||
       h.event!=uint16_t(expectedEvent) ||
       // Original LDB Present() resets s_cmdCounter each frame.
       // Only the ORIGINAL UID is globally monotone. The ordinal is
       // command-local/frame-local and may restart at 0 across frames.
       // For the immediate next command at the handshake frontier we can
       // compare its exact source cursor; later UID gaps may span Present.
       (seen_ ? h.originalUid<=lastUid_
              : (h.originalUid<lastUid_ ||
                 (h.originalUid==lastUid_ &&
                  h.originalOrdinal!=lastOrdinal_)))) {
      fault_=true;return false;
    }
    lastUid_=h.originalUid;lastOrdinal_=h.originalOrdinal;
    seen_=true;return true;
  }
  bool originalOrdinal(const ldb_m105::DeviceKey& d,uint32_t uid,
                       uint64_t* result)const noexcept {
    if(result)*result=0;
    if(!result||!matches(d)||!seen_||uid!=lastUid_)return false;
    *result=lastOrdinal_;return true;
  }
  bool originalUid(const ldb_m105::DeviceKey& d,uint64_t ordinal,
                   uint32_t uid)const noexcept {
    return matches(d)&&seen_&&ordinal==lastOrdinal_&&uid==lastUid_;
  }
  uint32_t sourceDeviceHandle()const noexcept{return originalX86Device_;}
  bool faulted()const noexcept{return fault_;}
  bool armed()const noexcept{return armed_&&!fault_;}
  static bool lookup(void* ctx,const ldb_m105::DeviceKey& d,
                     uint32_t uid,uint64_t* ordinal)noexcept {
    auto* w=static_cast<OriginalOrderedWitness*>(ctx);
    return w&&w->originalOrdinal(d,uid,ordinal);
  }
  static bool verify(void* ctx,const ldb_m105::DeviceKey& d,
                     uint64_t ordinal,uint32_t uid)noexcept {
    auto* w=static_cast<OriginalOrderedWitness*>(ctx);
    return w&&w->originalUid(d,ordinal,uid);
  }
  // Only after stopping both original streams, draining all UploadPool
  // loans and S3 resource pins, and leaving the old device epoch.
  bool resetAfterDrain() noexcept {
    if(!armed_)return false;
    device_={};originalX86Device_=0;lastUid_=0;lastOrdinal_=0;
    armed_=false;seen_=false;fault_=false;return true;
  }
};
} // namespace ldb_m105_control
