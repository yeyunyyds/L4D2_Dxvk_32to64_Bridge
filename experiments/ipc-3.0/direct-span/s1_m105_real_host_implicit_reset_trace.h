// SPDX-License-Identifier: MIT
// S1 P0 actual original Host reader: OBSERVATION ONLY.
// This ledger has NO COM pointers, AddRef/Release, Reset, IPC, GPU work,
// allocators, threads, writer state, or authority to enable 0xfffc.
// It is invoked after real LDB ownership Release/map erase at exact
// source-locked original Host switch sites.
#pragma once
#include <array>
#include <cstddef>
#include <cstdint>
#include "s1_m105_original_implicit_reset_lifetime.h"

namespace s1_m105_actual_implicit {
using s1_m105_implicit_reset::Kind;
using s1_m105_implicit_reset::OriginalImplicitLifetime;
using s1_m105_implicit_reset::Snapshot;
using s1_m105_implicit_reset::State;

class ActualHostReaderTrace {
  struct Row {uint32_t device=0,handle=0;Kind kind=Kind::ImplicitChain;bool live=false;};
  std::array<Row,256> rows_{};
  OriginalImplicitLifetime<256> ledger_{};
  bool badRelease_=false;
  // Backend S_OK alone is NOT an authenticated x86 Client32 72B ACK.
  // Quarantine subsequent implicit Links as an UNVERIFIED SHADOW instead of
  // poisoning the old ledger or advancing to a fictitious confirmed epoch.
  struct Candidate {uint32_t handle=0;Kind kind=Kind::ImplicitChain;};
  std::array<Candidate,256> postBackendCandidates_{};
  bool backendSuccessSeen_=false, backendSucceededWithOldRefs_=false;
  bool badCandidate_=false;
  uint32_t backendSource_=0, candidateCount_=0;
  uint32_t candidateChainCount_=0,candidateBackbufferCount_=0,candidateDepthCount_=0;
  uint32_t failedBackendCount_=0;
  // A permanent map mismatch must NOT turn this experiment into an
  // unbounded per-frame gpD3DSwapChains lookup. Both successes AND attempts
  // are capped. Actual original Host FIFO reader is single-owner.
  static constexpr uint32_t MaxPostBackendSwapPresentAttempts=64u;
  uint32_t postBackendSwapPresentSamples_=0;
  uint32_t postBackendSwapPresentAttempts_=0;
  bool postBackendSwapPresentProbePending_=false;
  uint32_t links_=0,releases_=0;
  bool shadowOnly(uint32_t source,uint32_t handle,Kind kind) noexcept {
    if(source!=backendSource_ || !handle || badCandidate_ ||
       backendSucceededWithOldRefs_ ||
       candidateCount_>=postBackendCandidates_.size()) {
      badCandidate_=true;return false;
    }
    if(kind==Kind::ImplicitChain) {
      if(candidateChainCount_!=0){badCandidate_=true;return false;}
    } else if(candidateChainCount_!=1) {
      badCandidate_=true;return false;
    }
    for(uint32_t i=0;i<candidateCount_;++i)
      if(postBackendCandidates_[i].handle==handle) {
        badCandidate_=true;return false;
      }
    postBackendCandidates_[candidateCount_++]={handle,kind};
    if(kind==Kind::ImplicitChain)++candidateChainCount_;
    else if(kind==Kind::Backbuffer)++candidateBackbufferCount_;
    else ++candidateDepthCount_;
    return true; // metadata-only; never counted as authenticated links
  }
  bool addRow(uint32_t source,uint32_t h,Kind kind,bool accepted) noexcept {
    if(!accepted) return false;
    for(auto& row:rows_)if(!row.live) {
      row={source,h,kind,true};
      ++links_;return true;
    }
    badRelease_=true;return false;
  }
  void afterRelease(uint32_t handle,Kind kind,
                    bool realOwnedRelease,bool originalMapErased) noexcept {
    for(auto& row:rows_)if(row.live && row.handle==handle && row.kind==kind) {
      if(!realOwnedRelease || !originalMapErased ||
          !ledger_.observeActualOwnedReferenceReleased(row.device,handle,kind)){
        badRelease_=true;return;
      }
      row.live=false;
      ++releases_;
      return;
    }
    // Unrelated surface/chain lifecycle calls belong to the original game.
    // Unknown handles do not certify or mutate any old tracked references.
  }
public:
  bool onOriginalChainLinked(uint32_t source,uint32_t handle) noexcept {
    if(backendSuccessSeen_)return shadowOnly(source,handle,Kind::ImplicitChain);
    return addRow(source,handle,Kind::ImplicitChain,
                  ledger_.linkOriginalImplicit(source,handle));
  }
  bool onOriginalBackbufferLinked(uint32_t source,uint32_t handle) noexcept {
    if(backendSuccessSeen_)return shadowOnly(source,handle,Kind::Backbuffer);
    return addRow(source,handle,Kind::Backbuffer,
                  ledger_.linkOriginalBackbuffer(source,handle));
  }
  bool onOriginalDepthLinked(uint32_t source,uint32_t handle) noexcept {
    if(backendSuccessSeen_)return shadowOnly(source,handle,Kind::AutoDepth);
    return addRow(source,handle,Kind::AutoDepth,
                  ledger_.linkOriginalAutoDepth(source,handle));
  }
  void onRealChainReleased(uint32_t handle,
                           bool releaseReturnedOwned,bool mapErased) noexcept {
    afterRelease(handle,Kind::ImplicitChain,releaseReturnedOwned,mapErased);
  }
  void onRealSurfaceReleased(uint32_t handle,
                             bool releaseReturnedOwned,bool mapErased) noexcept {
    afterRelease(handle,Kind::Backbuffer,releaseReturnedOwned,mapErased);
    afterRelease(handle,Kind::AutoDepth,releaseReturnedOwned,mapErased);
  }
  // Called only after the actual original Reset/ResetEx backend result.
  // Neither success nor shadow links certify original Client ACK consumption.
  void noteRealBackendResetResult(uint32_t source,bool hresultSOk) noexcept {
    if(!hresultSOk){++failedBackendCount_;return;}
    if(backendSuccessSeen_) {badCandidate_=true;return;}
    backendSuccessSeen_=true;
    backendSource_=source;
    const auto old=ledger_.inspect(source);
    backendSucceededWithOldRefs_=
      badRelease_ || old.state!=State::AllObservedOldReferencesRetired;
  }
  Snapshot inspectSealedOldEpoch(uint32_t source) const noexcept {
    auto s=ledger_.inspect(source);
    if(badRelease_)s.state=State::PoisonedOrOverflow;
    return s;
  }
  Snapshot inspect(uint32_t source) const noexcept {
    auto s=inspectSealedOldEpoch(source);
    if(!backendSuccessSeen_)return s;
    // A second Reset may NOT reuse the old-epoch successful ledger.
    s.state=(badCandidate_ || badRelease_ ||
             backendSucceededWithOldRefs_ ||
             s.state==State::PoisonedOrOverflow ||
             source!=backendSource_) ? State::PoisonedOrOverflow :
                                      State::NoVerifiedImplicitLink;
    s.sawOriginalLink=false;
    s.liveChain=0;s.liveBackbuffer=0;s.liveDepth=0;
    s.allObservedReferences=0;
    return s;
  }
  bool backendResetSuccessObservedOnly() const noexcept {return backendSuccessSeen_;}
  bool postBackendCandidateUnverified() const noexcept {
    return backendSuccessSeen_ && candidateChainCount_==1 &&
           !badCandidate_ && !badRelease_ && !backendSucceededWithOldRefs_;
  }
  uint32_t shadowCandidateChains() const noexcept{return candidateChainCount_;}
  uint32_t shadowCandidateBackbuffers() const noexcept{return candidateBackbufferCount_;}
  uint32_t shadowCandidateDepths() const noexcept{return candidateDepthCount_;}
  bool shadowCandidatePoisoned() const noexcept{return badCandidate_;}
  uint32_t failedBackendResults() const noexcept{return failedBackendCount_;}
  // Original gpD3DSwapChains lookup must have matched the actual COM ptr
  // independently at the genuine original Host Present call site.
  // An unverified shadow chain is NOT an authenticated new x86 ACK/epoch.
  bool postBackendUnverifiedChain(uint32_t handle) const noexcept {
    if(!backendSuccessSeen_ || backendSucceededWithOldRefs_ ||
       badCandidate_ || !handle)return false;
    for(uint32_t i=0;i<candidateCount_;++i)
      if(postBackendCandidates_[i].handle==handle &&
         postBackendCandidates_[i].kind==Kind::ImplicitChain)return true;
    return false;
  }
  // Called once AFTER the original Host backend SwapChain::Present returns,
  // BEFORE any additional map find / COM identity check. Do not consume the
  // bounded budget until a source-matched postbackend Link candidate exists.
  // False means there is NO extra Host map read on this Present.
  bool beginPostBackendSwapchainPresentProbe() noexcept {
    if(postBackendSwapPresentProbePending_ ||
       !postBackendCandidateUnverified() ||
       postBackendSwapPresentSamples_>=2u ||
       postBackendSwapPresentAttempts_>=MaxPostBackendSwapPresentAttempts)
      return false;
    ++postBackendSwapPresentAttempts_;
    postBackendSwapPresentProbePending_=true;
    return true;
  }
  // End exactly ONE previously authorized bounded attempt. This API cannot
  // turn a direct call without a begin into a fake confirmed Present.
  // Return 1 or 2 for successfully matched backend-return samples, 0 for
  // mismatch/invalid shadow, NEVER proof of x86 ACK or displayed pixels.
  uint32_t noteRealPostBackendSwapchainPresent(
      uint32_t handle,bool actualOriginalMapMatches) noexcept {
    if(!postBackendSwapPresentProbePending_)return 0;
    postBackendSwapPresentProbePending_=false;
    if(!actualOriginalMapMatches || !postBackendUnverifiedChain(handle) ||
       postBackendSwapPresentSamples_>=2u)return 0;
    return ++postBackendSwapPresentSamples_;
  }
  uint32_t postBackendSwapchainPresentSamples() const noexcept {
    return postBackendSwapPresentSamples_;
  }
  uint32_t postBackendSwapchainPresentAttempts() const noexcept {
    return postBackendSwapPresentAttempts_;
  }
  uint32_t postBackendSwapchainPresentAttemptLimit() const noexcept {
    return MaxPostBackendSwapPresentAttempts;
  }
  // Check ONLY after completing an actually begun attempt: this becomes true
  // once at the 64th attempt unless both successes have been collected.
  bool postBackendSwapchainPresentProbeExhausted() const noexcept {
    return postBackendSwapPresentAttempts_==MaxPostBackendSwapPresentAttempts &&
           postBackendSwapPresentSamples_<2u &&
           !postBackendSwapPresentProbePending_;
  }
  bool advanceAfterIndependentlyVerifiedBackendReset(
      uint32_t source,bool actualBackendSuccess,
      bool actualHostOwnedComCleared,bool originalX86Ack) noexcept {
    // Source has already observed REAL new implicit Host COM-owned Links.
    // A later Client ACK alone cannot discard those shadow candidates:
    // clearing them without a COM/UID-attested candidate-to-ledger promotion
    // would launder live new COM refs into an empty "verified" new epoch.
    // Nor can a previously poisoned shadow be repaired by an ACK bool.
    // Until M owns such promotion, allow rearm only BEFORE any shadow Link.
    if(badRelease_ || badCandidate_ || backendSucceededWithOldRefs_ ||
       candidateCount_!=0 ||
       !ledger_.advanceAfterVerifiedBackendReset(source,actualBackendSuccess,
            actualHostOwnedComCleared,originalX86Ack))return false;
    for(auto& row:rows_)row.live=false;
    backendSuccessSeen_=false;backendSucceededWithOldRefs_=false;
    badCandidate_=false;backendSource_=0;candidateCount_=0;
    candidateChainCount_=candidateBackbufferCount_=candidateDepthCount_=0;
    postBackendSwapPresentSamples_=0;postBackendSwapPresentAttempts_=0;
    postBackendSwapPresentProbePending_=false;
    for(auto& c:postBackendCandidates_)c={};
    return true;
  }
  uint32_t originalLinks() const noexcept{return links_;}
  uint32_t actualOwnedReleases() const noexcept{return releases_;}
  // Source-only observation is NEVER authority to grant backend Reset.
  bool permitsOriginalGameReset() const noexcept{return false;}
};
inline ActualHostReaderTrace& originalReaderTrace() noexcept {
  static ActualHostReaderTrace trace;
  return trace;
}
}
