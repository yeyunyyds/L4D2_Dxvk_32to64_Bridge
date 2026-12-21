// SPDX-License-Identifier: MIT
// S2 GI1: isolated, same-wire PSCS Generic inline-body construction model.
// No live Bridge/Host/IPC ABI modifications. The source serializes known
// command bodies directly into the *unpublished* current PSCS block; unknown,
// oversized, or unproven codecs must run the exact original staging path.
#pragma once
#include <array>
#include <cstdint>
#include <cstring>
#include <type_traits>
#include <utility>

namespace ldb_s2_gi1 {
constexpr uint32_t MaxInlineBody=256;
constexpr uint32_t BlockBytes=4096;
constexpr uint32_t MaxRecords=128;
constexpr uint16_t GenericLane=3;
struct Header {
  uint16_t opcode=0;
  uint16_t lane=GenericLane;
  uint32_t legacyFlags=0;  // NOT the native UID!
  uint32_t object=0;
  uint32_t bytes=0;
};
static_assert(sizeof(Header)==16 && alignof(Header)==4,
              "S2 GI1 source PSCS Generic header layout must stay 16 bytes");
static_assert(std::is_trivially_copyable<Header>::value,
              "S2 GI1 record header must be trivially copyable");
enum class Kind : uint8_t {
  ShaderF,ShaderI,ShaderB,Texture,Other,Reset,Readback
};
enum class Result : uint8_t {
  Committed,NeedsOriginalPath,FaultNoReplay
};
struct Command {
  uint16_t opcode=0;
  uint32_t legacyFlags=0,object=0;
  uint32_t bodyBytes=0;
  Kind kind=Kind::Other;
  bool force=false;
  // This scalar is a test receipt only. The original Generic codec owns
  // where the semantic UID lives in body bytes; never put it in header.flags.
  uint32_t semanticUid=0;
};
struct Counters {
  uint64_t committed=0,blocks=0,wireBytes=0;
  uint64_t sourceBodyBytes=0;
  uint64_t additionalStagingCopyBytes=0;
  uint64_t direct=0,ordinary=0,forced=0,failed=0,unsupported=0;
  uint64_t publishedRecords=0,publishedBytes=0;
};
class Writer {
  std::array<uint8_t,BlockBytes> block_{};
  uint32_t used_=0,records_=0;
  bool fault_=false;
  Counters counts_{};
  static bool eligible(const Command& c) noexcept {
    const bool known=(c.kind==Kind::ShaderF||c.kind==Kind::ShaderI||
                      c.kind==Kind::ShaderB||c.kind==Kind::Texture);
    return known&&c.opcode!=0&&c.bodyBytes>0 &&
           c.bodyBytes<=MaxInlineBody&&!(c.bodyBytes&3u);
  }
  static bool validOriginal(const Command& c) noexcept {
    return c.opcode!=0&&c.bodyBytes>0&&c.bodyBytes<=MaxInlineBody &&
           (c.bodyBytes&3u)==0;
  }
  template<class Sink>
  bool flushExisting(Sink&& sink) {
    if(!records_)return true;
    bool ok=false;
    try{
      // Source must be immutable until the real PSCS consumer returns credit.
      // This model's sink snapshots the bytes synchronously; the production
      // implementation must keep its existing bounded lease/credit contract.
      ok=static_cast<bool>(sink(block_.data(),used_,records_));
    }catch(...){ok=false;}
    if(!ok){fault_=true;++counts_.failed;return false;}
    ++counts_.blocks;
    counts_.publishedRecords+=records_;
    counts_.publishedBytes+=used_;
    used_=records_=0;
    return true;
  }
  template<class Sink>
  bool makeRoom(uint32_t bytes,Sink&& sink) {
    if(fault_)return false;
    if(bytes>BlockBytes)return false;
    if(records_ && (bytes>BlockBytes-used_||records_>=MaxRecords))
      if(!flushExisting(std::forward<Sink>(sink)))return false;
    return !fault_&&used_<=BlockBytes-bytes;
  }
  void finish(const Command& c,uint32_t length,bool direct) noexcept {
    const Header h{c.opcode,GenericLane,c.legacyFlags,c.object,c.bodyBytes};
    std::memcpy(block_.data()+used_,&h,sizeof(h));
    used_+=length;
    ++records_;++counts_.committed;
    counts_.wireBytes+=length;
    counts_.sourceBodyBytes+=c.bodyBytes;
    if(direct)++counts_.direct;
    else ++counts_.ordinary;
    if(c.force)++counts_.forced;
  }
public:
  Writer()=default;
  Writer(const Writer&)=delete;
  Writer& operator=(const Writer&)=delete;
  bool faulted()const noexcept{return fault_;}
  Counters counters()const noexcept{return counts_;}
  uint32_t pendingRecords()const noexcept{return records_;}

  // Pure preflight: the caller can choose the old original route on any
  // unsupported opcode, missing identity, length or alignment. No UID,
  // credit, reply, payload write or prior pending block is touched.
  Result preflight(const Command& c)const noexcept {
    return !fault_&&eligible(c)?Result::Committed:
           fault_?Result::FaultNoReplay:Result::NeedsOriginalPath;
  }

  // The same existing body encoder can target either the old local staging
  // buffer or this already reserved shared-block tail. It MUST report the
  // exact committed length. Never retry as scalar after an encoder began.
  template<class Emit,class Sink>
  Result direct(const Command& c,Emit&& emit,Sink&& sink) {
    if(fault_)return Result::FaultNoReplay;
    if(!eligible(c)) {++counts_.unsupported;return Result::NeedsOriginalPath;}
    const uint32_t length=uint32_t(sizeof(Header))+c.bodyBytes;
    if(!makeRoom(length,std::forward<Sink>(sink))) {
      fault_=true;++counts_.failed;return Result::FaultNoReplay;
    }
    // The record is NOT published, and used_/records_ are NOT advanced
    // until the entire body has been generated and validated.
    bool ok=false;
    try {
      const auto written=emit(block_.data()+used_+sizeof(Header),c.bodyBytes);
      ok=written==c.bodyBytes;
    }catch(...){ok=false;}
    if(!ok) {
      // Once serialization has touched a reserved block tail, original
      // scalar replay would risk double effects or send invalid bytes.
      fault_=true;++counts_.failed;return Result::FaultNoReplay;
    }
    finish(c,length,true);
    if(c.force||records_>=MaxRecords) {
      if(!flushExisting(std::forward<Sink>(sink)))
        return Result::FaultNoReplay;
    }
    return Result::Committed;
  }

  // Reference original behavior for supported inline bodies: encoder first
  // builds a temporary, then the PSCS writer copies that body once again.
  // Larger/external payloads are out of this model's scope and MUST continue
  // down the unmodified production path (never silently truncate).
  template<class Sink>
  Result ordinary(const Command& c,const uint8_t* completeBody,Sink&& sink) {
    if(fault_)return Result::FaultNoReplay;
    if(!validOriginal(c)||!completeBody) {
      ++counts_.unsupported;return Result::NeedsOriginalPath;
    }
    const uint32_t length=uint32_t(sizeof(Header))+c.bodyBytes;
    if(!makeRoom(length,std::forward<Sink>(sink))) {
      fault_=true;++counts_.failed;return Result::FaultNoReplay;
    }
    std::memcpy(block_.data()+used_+sizeof(Header),completeBody,c.bodyBytes);
    counts_.additionalStagingCopyBytes+=c.bodyBytes;
    finish(c,length,false);
    if(c.force||records_>=MaxRecords) {
      if(!flushExisting(std::forward<Sink>(sink)))
        return Result::FaultNoReplay;
    }
    return Result::Committed;
  }
  template<class Sink>
  bool flush(Sink&& sink) {
    return !fault_&&flushExisting(std::forward<Sink>(sink));
  }
};
} // namespace ldb_s2_gi1
