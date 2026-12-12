// SPDX-License-Identifier: MIT
// S2-OBS2: strictly read-only x86 Client publication audit model.
// Diagnostic only: no UID allocation, payload mutation, replay or suppression.
// All publication-side methods require the existing Client serialization mutex.
// originalApi()/existingSkip() may run on arbitrary threads via atomic counters.
#pragma once
#include <array>
#include <atomic>
#include <cstdint>
#include <limits>
#include "c49_shader_overlap.h"

namespace ldb_s2 {
enum class Op : uint8_t {
  VSFloat, VSInt, VSBool, PSFloat, PSInt, PSBool,
  Texture, Draw, Present, Neutral, Readback, StateBlock, Reset, Unknown, Count
};
enum class Cost : uint8_t {
  ClientSubmitCPU, PublishMutexWait, CreditWait, ReplyWait, QueueAge, Count
};
enum class Fence : uint8_t {
  Draw, Present, Query, StateBlock, Reset, Unknown, Failed, UidGap,
  Capacity, Invalid, Count
};
enum class ForceReason : uint8_t {
  Draw, SynchronousQuery, Reset, Present, Capacity, Unknown, Explicit, Count
};
// These identities are x86-local opaque values; never serialize this struct
// or a pointer from here into the x64 Host.
struct Record {
  Op op=Op::Unknown;
  uint32_t uid=0, device=0;
  uint32_t start=0, count=0;  // shader registers or texture slot
  uint32_t payloadBytes=0;     // actual observed data, NOT inferred on wire
  uint32_t wireBytes=0;        // actual published wire payload/framing
  uint32_t resourceId=0, resourceEpoch=0; // resource identity for Texture
  // Never infer physical IPC bytes from a command's logical payload.
  // Only true when per-record wireBytes was independently measured.
  bool wireMeasured=false;
  // Optional returned HRESULT: only when a *real* reply was observed.
  // Never infer an HRESULT from a successful send or an absent reply.
  int32_t observedHresult=0;
  bool hresultMeasured=false;
};
struct Metric {
  uint64_t samples=0,totalNs=0,minNs=0,maxNs=0;
  void add(uint64_t value) noexcept {
    if(samples==0||value<minNs) minNs=value;
    if(value>maxNs) maxNs=value;
    ++samples;
    if(value>std::numeric_limits<uint64_t>::max()-totalNs)
      totalNs=std::numeric_limits<uint64_t>::max();
    else totalNs+=value;
  }
};
struct Snapshot {
  uint64_t originalApiCalls=0,existingClientSkipped=0;
  uint64_t publicationAttempts=0,actualPublished=0,failedAttempts=0;
  uint64_t publishedPayloadBytes=0,publishedWireBytes=0;
  uint64_t wireRecordsMeasured=0,wireRecordsUnknown=0;
  uint64_t physicalPublishedBlocks=0,physicalPublishedBytes=0;
  uint64_t shaderPublished=0,texturePublished=0,draws=0,presents=0;
  uint64_t candidateTextureSuperseded=0,identicalTextureRebinds=0;
  uint64_t verifiedSafeToSuppress=0; // explicitly always 0: no proof
  uint64_t textureWindowOverflows=0,invalidObservations=0,uidGaps=0;
  std::array<uint64_t,static_cast<size_t>(Fence::Count)> fences{};
  std::array<uint64_t,static_cast<size_t>(ForceReason::Count)> forced{};
  std::array<Metric,static_cast<size_t>(Cost::Count)> costs{};
  pscs_experiment::C49ShaderOverlap::Counts strictShader{};
  pscs_experiment::C49ShaderOverlap::Counts optimisticShader{};
};
class PublicationAudit {
  struct Texture {
    uint32_t device=0,slot=0,resourceId=0,epoch=0;
    bool valid=false;
  };
  std::array<Texture,32> textures_{};
  pscs_experiment::C49ShaderOverlap shader_{};
  std::atomic<uint64_t> original_{0},skipped_{0};
  Snapshot snap_{};
  bool haveUid_=false;
  uint32_t lastUid_=0;

  void forgetTextures() noexcept {
    for(auto& x:textures_) x.valid=false;
  }
  // C49's complete() already supplies the barrier for a published
  // non-shader/non-neutral command. Local-only fences must do it here.
  void fence(Fence kind,bool shaderBarrier=true) noexcept {
    ++snap_.fences[static_cast<size_t>(kind)];
    forgetTextures();
    if(shaderBarrier)shader_.barrier();
  }
  static bool shaderOp(Op op) noexcept {
    return op>=Op::VSFloat&&op<=Op::PSBool;
  }
  static const char* shaderName(Op op) noexcept {
    constexpr const char* names[6]={
      "SetVertexShaderConstantF","SetVertexShaderConstantI",
      "SetVertexShaderConstantB","SetPixelShaderConstantF",
      "SetPixelShaderConstantI","SetPixelShaderConstantB"};
    return shaderOp(op)?names[static_cast<uint32_t>(op)]:nullptr;
  }
  bool texture(const Record& r) noexcept {
    // Only a structural candidate. GetTexture, state blocks, call HRESULT,
    // resource generations and other observable side effects are NOT proven.
    // D3D9 vertex texture sampler stages can be 256..259. A null
    // texture binding (resourceId=0) is valid; track its identity too.
    if(r.start==UINT32_MAX||r.count!=1) {
      ++snap_.invalidObservations;fence(Fence::Invalid,false);return false;
    }
    for(auto& x:textures_) {
      if(x.valid&&x.device==r.device&&x.slot==r.start) {
        ++snap_.candidateTextureSuperseded;
        if(x.resourceId==r.resourceId&&x.epoch==r.resourceEpoch)
          ++snap_.identicalTextureRebinds;
        x.resourceId=r.resourceId;x.epoch=r.resourceEpoch;
        return true;
      }
    }
    for(auto& x:textures_) {
      if(!x.valid){
        x={r.device,r.start,r.resourceId,r.resourceEpoch,true};
        return true;
      }
    }
    ++snap_.textureWindowOverflows;
    fence(Fence::Capacity,false);
    return false;
  }
public:
  // Source API invocation is recorded BEFORE any pre-existing Client dedup.
  void originalApi() noexcept {
    original_.fetch_add(1,std::memory_order_relaxed);
  }
  // Only invoke if original Client logic really elided the API publication.
  void existingSkip() noexcept {
    skipped_.fetch_add(1,std::memory_order_relaxed);
  }
  // Failure before a complete publication is never counted as published.
  void attemptFailed() noexcept {
    ++snap_.publicationAttempts;++snap_.failedAttempts;
    fence(Fence::Failed);haveUid_=false;
  }
  // Record observed forced flush causes without implying a redundant command.
  void forced(ForceReason reason) noexcept {
    ++snap_.forced[static_cast<size_t>(reason)];
  }
  // Report physically committed IPC block bytes (including real framing).
  // Must be hooked at the original shared-block publish boundary; never
  // multiply a logical record size by a presumed header/padding constant.
  void physicalPublish(uint32_t actualBytes) noexcept {
    ++snap_.physicalPublishedBlocks;
    snap_.physicalPublishedBytes+=actualBytes;
  }
  void cost(Cost kind,uint64_t nanoseconds) noexcept {
    snap_.costs[static_cast<size_t>(kind)].add(nanoseconds);
  }
  // All kinds, including unknown and barriers, MUST enter this method in
  // original writer-mutex order. Never invent missing command UIDs.
  void published(const Record& r) {
    ++snap_.publicationAttempts;++snap_.actualPublished;
    snap_.publishedPayloadBytes+=r.payloadBytes;
    if(r.wireMeasured) {
      snap_.publishedWireBytes+=r.wireBytes;
      ++snap_.wireRecordsMeasured;
    }else ++snap_.wireRecordsUnknown;
    if(haveUid_&&r.uid!=lastUid_+uint32_t(1)) {
      // C49::begin() sees the same discontinuity, so only account once.
      ++snap_.uidGaps;fence(Fence::UidGap,false);
    }
    lastUid_=r.uid;haveUid_=true;
    shader_.begin(r.uid);
    const bool isShader=shaderOp(r.op);
    const bool draw=r.op==Op::Draw;
    bool neutral=r.op==Op::Neutral||r.op==Op::Texture;
    if(isShader) {
      ++snap_.shaderPublished;
      const uint32_t stride=(r.op==Op::VSBool||r.op==Op::PSBool)?4:16;
      if(r.count>4096||r.start>4096||r.count>4096-r.start||
         uint64_t(r.count)*stride!=r.payloadBytes) {
        ++snap_.invalidObservations;fence(Fence::Invalid);
      }else {
        shader_.shader(r.device,shaderName(r.op),r.start,r.count,
                       r.payloadBytes);
      }
      // Strict texture candidate window fences on shader constant operations.
      forgetTextures();
    }else if(r.op==Op::Texture) {
      ++snap_.texturePublished;
      if(!texture(r))neutral=false; // invalid texture fences BOTH C49 windows
    }else {
      switch(r.op) {
      case Op::Draw: ++snap_.draws;forgetTextures();break;
      case Op::Present: ++snap_.presents;fence(Fence::Present,false);break;
      case Op::Readback: fence(Fence::Query,false);break;
      case Op::StateBlock: fence(Fence::StateBlock,false);break;
      case Op::Reset: fence(Fence::Reset,false);break;
      case Op::Neutral: forgetTextures();break;
      default: fence(Fence::Unknown,false);break;
      }
    }
    // Reuse C49 only as bounded shader *candidate* model. Its strict window
    // fences at known-neutral setters, its optimistic window at Draw/unknown.
    shader_.complete(r.uid,true,isShader,draw,neutral);
    if(draw)++snap_.fences[static_cast<size_t>(Fence::Draw)];
  }
  // Local getter, StateBlock, resource replace or any otherwise unobserved
  // operation must explicitly fence the candidate observation.
  void localBarrier(Fence reason) noexcept {fence(reason);}
  Snapshot snapshot() const noexcept {
    Snapshot out=snap_;
    out.originalApiCalls=original_.load(std::memory_order_relaxed);
    out.existingClientSkipped=skipped_.load(std::memory_order_relaxed);
    out.strictShader=shader_.strict();
    out.optimisticShader=shader_.drawOnly();
    return out;
  }
};
} // namespace ldb_s2
