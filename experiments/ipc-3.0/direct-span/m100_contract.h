// SPDX-License-Identifier: MIT
// M100 experimental ABI v1. Contract ONLY; no game runtime hooks.
// Little-endian, fixed-width, pointer-free, packed; byte offsets MUST agree on x86/x64.
#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <type_traits>
namespace ldb_m100 {
constexpr uint32_t Magic = 0x3030314du; // byte sequence: 4d 31 30 30 ("M100")
constexpr uint16_t Abi = 1;
constexpr uint32_t CapabilityResource=1u, CapabilityFloat=2u,
                   CapabilityIndexedDraw=4u;
constexpr uint32_t SupportedCapabilities=7u;
constexpr uint32_t FlagAsyncNoReply=1u;
constexpr uint32_t MaxRecords=64u, MaxPayload=8192u;
constexpr uint32_t MaxBlockBytes=MaxPayload+80u;
// Each operation (UID, original HRESULT expectation where applicable) remains in
// the original logical stream, even when packed into a single shared block.
enum class Opcode : uint16_t { BindVB=1, BindIB=2, BindTexture=3,
                               SetVSFloat=4, SetPSFloat=5, DrawIndexed=6 };
enum class Kind : uint16_t { VertexBuffer=1, IndexBuffer=2, Texture2D=3 };
enum class SlotState : uint32_t { Free=0, Reserved=1, Published=2,
                                  Borrowed=3, Completed=4, Poisoned=5 };
enum class Delivery : uint32_t { Accepted=0, UnsupportedBeforePublish=1,
    PreflightRejectedNoEffects=2, PartialExecutionStopNoReplay=3,
    NoCredit=4, StaleLease=5, DeviceLost=6 };
#pragma pack(push,1)
struct BlockHeader {
  uint32_t magic;            // 0
  uint16_t abi;              // 4
  uint16_t headerBytes;      // 6
  uint32_t flags;            // 8
  uint32_t requiredCaps;     // 12
  uint64_t sessionNonce;     // 16
  uint32_t streamId;         // 24
  uint32_t deviceEpoch;      // 28
  uint64_t firstSequence;    // 32, record ordinal sequence
  uint64_t blockSequence;    // 40, strictly monotone per stream
  uint32_t recordCount;      // 48
  uint32_t payloadBytes;     // 52, includes per-record headers
  uint32_t reservedCapacity; // 56, must equal granted descriptor capacity
  uint32_t replyCount;       // 60, v1 fast path must be zero
  uint64_t leaseId;          // 64, from shared credit allocator
  uint32_t fnv1aPayload;     // 72, non-security corruption check
  uint32_t reserved;         // 76, must be zero
};
struct RecordHeader { uint16_t opcode; uint16_t lane; uint32_t uid;
                      uint32_t payloadBytes; uint32_t flags; };
struct ResourceToken { uint32_t slot; uint32_t generation; uint32_t deviceEpoch;
                       uint16_t kind; uint16_t reserved; };
struct BindVB { ResourceToken resource; uint32_t stream; uint32_t offset;
                uint32_t stride; };
struct BindIB { ResourceToken resource; };
struct BindTexture { ResourceToken resource; uint32_t stage; };
struct FloatRange { uint16_t startRegister; uint16_t registerCount; }; // + float4[N]
struct DrawIndexed { uint32_t primitiveType; int32_t baseVertex;
                     uint32_t minVertex; uint32_t numVertices;
                     uint32_t startIndex; uint32_t primitiveCount; };
// Descriptor is stored *outside* committed immutable block bytes; only the
// state word is interlocked/atomic (with acquire/release barriers by adapters).
struct alignas(8) SlotDescriptor { uint32_t state; uint32_t leaseGeneration;
                        uint32_t offset; uint32_t capacityBytes;
                        uint32_t committedBytes; uint32_t flags;
                        uint64_t ownerBlockSequence; };
#pragma pack(pop)
static_assert(sizeof(BlockHeader)==80 && alignof(BlockHeader)==1,"block layout");
static_assert(sizeof(RecordHeader)==16 && alignof(RecordHeader)==1,"record layout");
static_assert(sizeof(ResourceToken)==16 && alignof(ResourceToken)==1,"handle layout");
static_assert(sizeof(BindVB)==28 && sizeof(BindIB)==16 &&
              sizeof(BindTexture)==20 && sizeof(FloatRange)==4 &&
              sizeof(DrawIndexed)==24 && sizeof(SlotDescriptor)==32 &&
              alignof(SlotDescriptor)==8,"payload layout");
static_assert(offsetof(BlockHeader,sessionNonce)==16 &&
              offsetof(BlockHeader,firstSequence)==32 &&
              offsetof(BlockHeader,recordCount)==48 &&
              offsetof(BlockHeader,leaseId)==64 &&
              offsetof(BlockHeader,fnv1aPayload)==72,"header offset");
static_assert(offsetof(RecordHeader,uid)==4 &&
              offsetof(RecordHeader,payloadBytes)==8 &&
              offsetof(ResourceToken,kind)==12,"record and handle offsets");
static_assert(offsetof(SlotDescriptor,ownerBlockSequence)==24,"slot offsets");
static_assert(std::is_trivially_copyable<BlockHeader>::value &&
              std::is_trivially_copyable<ResourceToken>::value,"wire must be POD");
constexpr uint16_t Lane = 6; // distinct from existing PSCS Native v4/v5 routes
inline uint32_t fnv1a(const uint8_t* p, size_t n) {
  uint32_t h=2166136261u;
  for(size_t i=0;i<n;++i){ h ^= p[i];h *= 16777619u; }
  return h;
}
inline bool hostLittleEndian() {
  const uint32_t x=1u;
  return *reinterpret_cast<const uint8_t*>(&x)==1u;
}
// Bounded block-envelope validation ONLY; never reads record bodies.
// Host must check session, lease/owner, epoch, credit, and block sequence against
// its own state, then pass the immutable ORIGINAL bytes to DXVK once.
inline bool envelope(const uint8_t* p,size_t n,const BlockHeader& expected,
                     uint32_t grantedCapacity,uint32_t negotiatedCaps) {
  if(!p||n<sizeof(BlockHeader)||!hostLittleEndian())return false;
  BlockHeader h{};std::memcpy(&h,p,sizeof(h));
  if(h.magic!=Magic||h.abi!=Abi||h.headerBytes!=sizeof(BlockHeader)||
     h.flags!=FlagAsyncNoReply||h.replyCount!=0||h.reserved!=0||
     h.requiredCaps==0 || (h.requiredCaps&~negotiatedCaps)!=0 ||
     h.recordCount==0||h.recordCount>MaxRecords||
     h.payloadBytes< h.recordCount*sizeof(RecordHeader)||
     h.payloadBytes>MaxPayload||
     h.reservedCapacity!=grantedCapacity||
     n!=sizeof(BlockHeader)+size_t(h.payloadBytes)||
     n>grantedCapacity||h.sessionNonce!=expected.sessionNonce||
     h.streamId!=expected.streamId||h.deviceEpoch!=expected.deviceEpoch||
     h.blockSequence!=expected.blockSequence||
     h.firstSequence!=expected.firstSequence||h.leaseId!=expected.leaseId)
    return false;
  return true; // NO Host-side command-body scan, hash or classification.
}
// One authoritative DXVK-side preflight decoding each record EXACTLY once,
// without executing until entire block has been checked. Cached descriptors
// are bounded, local to x64, and refer to the ORIGINAL borrowed shared bytes.
// No D3D9 setter, resource ref-count or pixel effect occurs during preflight.
// S3 must resolve/pin referenced tokens *after* structural preflight and *before*
// apply, then release on the completion callback; no replay after partial apply.
struct Decoded {
  Opcode opcode; uint32_t uid; const uint8_t* payload; uint32_t bytes;
};
struct DecodedBatch { std::array<Decoded, MaxRecords> records{};
                      uint32_t count=0; }; // exactly one bounded descriptor array
inline bool validateToken(const uint8_t* p, Kind kind, uint32_t epoch) {
  ResourceToken t{};std::memcpy(&t,p,sizeof(t));
  return t.slot!=0 && t.generation!=0 && t.deviceEpoch==epoch &&
         t.kind==uint16_t(kind) && t.reserved==0;
}
inline Delivery decodeOnce(const uint8_t* full,size_t bytes,
                           const BlockHeader& trusted,DecodedBatch& out) {
  out.count=0;
  if(!full || bytes<sizeof(BlockHeader))return Delivery::PreflightRejectedNoEffects;
  BlockHeader header{};std::memcpy(&header,full,sizeof(header));
  if(bytes-sizeof(BlockHeader)!=header.payloadBytes ||
     header.payloadBytes>MaxPayload || header.magic!=Magic ||
     header.abi!=Abi || header.headerBytes!=sizeof(BlockHeader) ||
     header.flags!=FlagAsyncNoReply || header.replyCount!=0 ||
     header.reserved!=0 ||
     header.requiredCaps==0 ||
     (header.requiredCaps&~SupportedCapabilities)!=0 ||
     header.sessionNonce!=trusted.sessionNonce ||
     header.blockSequence!=trusted.blockSequence ||
     header.leaseId!=trusted.leaseId ||
     header.deviceEpoch!=trusted.deviceEpoch ||
     header.recordCount>MaxRecords || !header.recordCount)
    return Delivery::PreflightRejectedNoEffects;
  const uint8_t* payload=full+sizeof(BlockHeader);
  size_t pos=0;uint32_t hash=2166136261u;
  for(uint32_t i=0;i<header.recordCount;++i){
    if(header.payloadBytes-pos<sizeof(RecordHeader))return Delivery::PreflightRejectedNoEffects;
    RecordHeader rec{};std::memcpy(&rec,payload+pos,sizeof(rec));
    if(rec.lane!=Lane || rec.flags!=0 ||
       rec.payloadBytes>header.payloadBytes-pos-sizeof(RecordHeader))
      return Delivery::PreflightRejectedNoEffects;
    const uint8_t* body=payload+pos+sizeof(RecordHeader);
    bool ok=false;
    switch(Opcode(rec.opcode)){
      case Opcode::BindVB: {
        if(rec.payloadBytes==sizeof(BindVB) &&
           validateToken(body,Kind::VertexBuffer,header.deviceEpoch)){
          BindVB v{};std::memcpy(&v,body,sizeof(v));
          ok = v.stream<16 && v.stride>0 && v.stride<=4096;
        }
        break;
      }
      case Opcode::BindIB:
        ok=rec.payloadBytes==sizeof(BindIB) &&
           validateToken(body,Kind::IndexBuffer,header.deviceEpoch);break;
      case Opcode::BindTexture: {
        if(rec.payloadBytes==sizeof(BindTexture) &&
           validateToken(body,Kind::Texture2D,header.deviceEpoch)){
          BindTexture t{};std::memcpy(&t,body,sizeof(t));ok=t.stage<16;
        }
        break;
      }
      case Opcode::SetVSFloat:
      case Opcode::SetPSFloat: {
        if(rec.payloadBytes>=sizeof(FloatRange)){
          FloatRange f{};std::memcpy(&f,body,sizeof(f));
          ok=f.registerCount>0 && f.registerCount<=16 &&
             uint32_t(f.startRegister)+f.registerCount<=256 &&
             rec.payloadBytes==4u+size_t(f.registerCount)*16u;
        }
        break;
      }
      case Opcode::DrawIndexed: {
        if(rec.payloadBytes==sizeof(DrawIndexed)){
          DrawIndexed d{};std::memcpy(&d,body,sizeof(d));
          ok=d.primitiveType==4 && d.primitiveCount>0 && d.numVertices>0;
        }
        break;
      }
      default:return Delivery::PreflightRejectedNoEffects;
    }
    if(!ok)return Delivery::PreflightRejectedNoEffects;
    // FNV is fused into this ONE structural decode traversal, never in Host.
    const size_t end=pos+sizeof(rec)+rec.payloadBytes;
    for(size_t j=pos;j<end;++j){hash^=payload[j];hash*=16777619u;}
    out.records[i]=Decoded{Opcode(rec.opcode),rec.uid,body,rec.payloadBytes};
    pos=end;
  }
  if(pos!=header.payloadBytes || hash!=header.fnv1aPayload)
    return Delivery::PreflightRejectedNoEffects;
  out.count=header.recordCount;
  return Delivery::Accepted;
}
// Logical entries must be decoded exactly once by DXVK after envelope passes.
// Each record's UID is still present; reply-required or unsupported requests
// are flushed before publication and use the existing ordered control lane.
// This is deliberately a C++17 header-only *ABI*, not an integrated Host.
} // namespace ldb_m100
