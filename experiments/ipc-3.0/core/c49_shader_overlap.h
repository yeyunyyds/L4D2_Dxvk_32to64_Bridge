// SPDX-License-Identifier: MIT
// C49: read-only, bounded structural overlap observer for six D3D9 shader
// constant setters. No command suppression or changes to game state.
#pragma once
#include <cstdint>
#include <cstring>
#include <unordered_map>
#include <vector>
#include <utility>

namespace pscs_experiment {
class C49ShaderOverlap {
public:
  struct Counts {
    uint64_t shaderCalls=0, registerWrites=0, observedBytes=0;
    uint64_t fullCallOverwrites=0, overwrittenRegisterWrites=0;
    uint64_t fullCallBytes=0, draws=0, barriers=0, softBarriers=0;
    uint64_t invalid=0, capacity=0, uidGaps=0, failed=0;
  };
private:
  struct Call { uint32_t live,total,bytes; };
  struct Window {
    Counts totals{};
    std::unordered_map<uint64_t,uint32_t> last;
    std::vector<Call> calls;
    uint32_t writes=0;
    void reset() {
      last.clear();calls.clear();writes=0;
    }
    void observe(uint32_t device,uint32_t type,uint32_t start,
                 uint32_t count,uint32_t stride) {
      ++totals.shaderCalls;
      totals.registerWrites+=count;
      totals.observedBytes+=uint64_t(count)*stride;
      if(count==0)return;
      const uint32_t owner=static_cast<uint32_t>(calls.size());
      calls.push_back({count,count,stride});
      for(uint32_t r=0;r<count;++r) {
        // register indices fit in 14 bits under the accepted 4096 bound.
        const uint64_t key=(uint64_t(device)<<32) |
          (uint64_t(type)<<16) | (uint64_t(start+r));
        const auto it=last.find(key);
        if(it!=last.end()) {
          auto& old=calls[it->second];
          if(old.live) {
            --old.live;
            ++totals.overwrittenRegisterWrites;
            if(!old.live) {
              ++totals.fullCallOverwrites;
              totals.fullCallBytes+=uint64_t(old.total)*old.bytes;
            }
          }
          it->second=owner;
        } else last.emplace(key,owner);
      }
      writes+=count;
    }
  };
  Window strict_,drawOnly_;
  bool haveUid_=false;
  uint32_t lastUid_=0;
  static constexpr uint32_t MaxRegisters=4096,MaxEpochWrites=32768;
  static uint32_t code(const char* op) noexcept {
    if(!op)return 0;
    static const char* names[6]={
      "SetVertexShaderConstantF","SetVertexShaderConstantI",
      "SetVertexShaderConstantB","SetPixelShaderConstantF",
      "SetPixelShaderConstantI","SetPixelShaderConstantB"};
    for(uint32_t i=0;i<6;++i)
      if(std::strcmp(op,names[i])==0)return i+1;
    return 0;
  }
  void fenceBoth() {strict_.reset();drawOnly_.reset();}
public:
  // Both windows are observational bounds, not eligible-to-eliminate counts:
  // client-local getters, StateBlock capture and per-call HRESULT still need
  // explicit preservation before ANY future mutation is permitted.
  void shader(uint32_t device,const char* op,uint32_t first,
              uint32_t count,uint32_t bytes) {
    const uint32_t kind=code(op);
    const uint32_t stride=(kind==3||kind==6)?4u:16u;
    if(!kind||count>MaxRegisters||first>MaxRegisters||
       count>MaxRegisters-first||uint64_t(count)*stride!=bytes) {
      ++strict_.totals.invalid;++drawOnly_.totals.invalid;
      fenceBoth();return;
    }
    if(strict_.writes+count>MaxEpochWrites ||
       drawOnly_.writes+count>MaxEpochWrites) {
      ++strict_.totals.capacity;++drawOnly_.totals.capacity;
      fenceBoth();
    }
    strict_.observe(device,kind,first,count,stride);
    drawOnly_.observe(device,kind,first,count,stride);
  }
  // Call before observing this command's payload while already holding
  // Bridge's original writer mutex. UID wrap is valid modulo 2^32.
  void begin(uint32_t uid) {
    if(haveUid_ && uid!=lastUid_+uint32_t(1)) {
      ++strict_.totals.uidGaps;++drawOnly_.totals.uidGaps;
      fenceBoth();haveUid_=false;
    }
  }
  // Called under the SAME existing Bridge writer mutex as all submissions.
  // A UID discontinuity (except legitimate modulo-2^32 wrap) invalidates both
  // windows; it may represent an unobserved command or failed delivery.
  void complete(uint32_t uid,bool success,bool shaderCommand,
                bool draw,bool knownNeutral) {
    if(!success) {
      ++strict_.totals.failed;++drawOnly_.totals.failed;
      fenceBoth();haveUid_=false;return;
    }
    if(haveUid_ && uid!=lastUid_+uint32_t(1)) {
      ++strict_.totals.uidGaps;++drawOnly_.totals.uidGaps;
      fenceBoth();
    }
    haveUid_=true;lastUid_=uid;
    if(draw) {
      ++strict_.totals.draws;++drawOnly_.totals.draws;
      fenceBoth();
    } else if(shaderCommand) {
      // shader() has already run within the same generic Command scope.
    } else if(knownNeutral) {
      ++strict_.totals.softBarriers;
      strict_.reset(); // optimistic draw-only window retains register writes
    } else {
      ++strict_.totals.barriers;++drawOnly_.totals.barriers;
      fenceBoth();
    }
  }
  // A local getter or StateBlock operation must call barrier() before this
  // becomes a safety proof. Current numbers are ONLY structural candidates.
  void barrier() {
    ++strict_.totals.barriers;++drawOnly_.totals.barriers;
    fenceBoth();
  }
  const Counts& strict() const noexcept {return strict_.totals;}
  const Counts& drawOnly() const noexcept {return drawOnly_.totals;}
};
} // namespace pscs_experiment
