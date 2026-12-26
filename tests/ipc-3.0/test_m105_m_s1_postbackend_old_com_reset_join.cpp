// SPDX-License-Identifier: MIT
// M+S1 production source classes, not a copied surrogate:
// - ActualHostReaderTrace: real original Host Link/Release and postbackend shadow
// - SwapchainReferences: exact source-locked LDB adopted IUnknown ownership
// - canAttemptOneWayHostReset: M actual lab-only old COM safety gate
// This native test uses only refcount sensors, NOT whole game execution.
#ifndef NOMINMAX
#define NOMINMAX 1
#endif
#include <windows.h>
#include <d3d9.h>
#include <cstdio>
#include <cstdlib>
#include <stdexcept>
#include "swapchain_references.h"
#include "s1_m105_real_host_implicit_reset_trace.h"
#include "m105_p0_old_implicit_com_reset_gate.h"

using l4d2_reset::SwapchainReferences;
using s1_m105_actual_implicit::ActualHostReaderTrace;
using s1_m105_implicit_reset::State;
using ldb_m105_p0_old_implicit::canAttemptOneWayHostReset;
static void expect(bool good,const char* what) {
  if(!good)throw std::runtime_error(what);
}
class Sensor final: public IUnknown {
public:
  ULONG refs=1, released=0;
  HRESULT STDMETHODCALLTYPE QueryInterface(REFIID,void** target) override {
    if(target)*target=nullptr;
    return E_NOINTERFACE;
  }
  ULONG STDMETHODCALLTYPE AddRef() override{return ++refs;}
  ULONG STDMETHODCALLTYPE Release() override {
    if(!refs)std::abort();
    ++released;return --refs;
  }
};
int main() {
 try {
  constexpr uint32_t OriginalSource=42,Foreign=74;
  ActualHostReaderTrace trace;
  SwapchainReferences owned;
  Sensor oldChain,oldBack,oldDepth,newChain;
  auto eligible=[&] {
    return canAttemptOneWayHostReset(
       trace.inspect(OriginalSource),trace.originalLinks(),
       trace.actualOwnedReleases(),owned.m105P0OwnedReferences());
  };
  expect(!eligible(),"unobserved old implicit epoch cannot enable Reset");
  expect(trace.onOriginalChainLinked(OriginalSource,11) &&
         trace.onOriginalBackbufferLinked(OriginalSource,21) &&
         trace.onOriginalDepthLinked(OriginalSource,22),
         "real Host first SwapChain, BackBuffer and Depth links required");
  owned.adopt(11,&oldChain);
  owned.adopt(21,&oldBack);
  owned.adopt(22,&oldDepth);
  expect(!eligible() && owned.m105P0OwnedReferences()==3,
         "unreleased old actual LDB adopted COM objects must deny Reset");
  expect(owned.release(11),"original Host old Chain Release");
  trace.onRealChainReleased(11,true,true);
  expect(!eligible() && oldChain.released==1 &&
         oldBack.released==0 && oldDepth.released==0,
         "parent Chain Release does NOT retire old owner-0 surfaces");
  expect(owned.release(21),"old owner-zero Backbuffer Release");
  trace.onRealSurfaceReleased(21,true,true);
  expect(!eligible(),"old depth still retains COM ref");
  expect(owned.release(22),"old owner-zero Depth Release");
  trace.onRealSurfaceReleased(22,true,true);
  expect(eligible(),"only full OLD real adopted COM Release + S1 ledger can pass M preflight");
  const auto immutableOld=trace.inspectSealedOldEpoch(OriginalSource);
  expect(immutableOld.state==State::AllObservedOldReferencesRetired &&
         immutableOld.sawOriginalLink && immutableOld.epoch==1,
         "authenticated original old owned-Release evidence required");
  // A real backend Reset S_OK happens AFTER old COM retirement, but at
  // this point x86 Client's original UID72 ACK is completely UNPROVEN.
  trace.noteRealBackendResetResult(OriginalSource,true);
  expect(trace.backendResetSuccessObservedOnly() &&
         trace.inspectSealedOldEpoch(OriginalSource).state==
             State::AllObservedOldReferencesRetired &&
         trace.inspect(OriginalSource).state==State::NoVerifiedImplicitLink &&
         !trace.inspect(OriginalSource).sawOriginalLink &&
         !eligible(),
         "backend S_OK MUST seal old Release but cannot reuse old-epoch Reset authorization");
  expect(!trace.advanceAfterIndependentlyVerifiedBackendReset(
             OriginalSource,true,true,false),
         "real backend S_OK/cleared Host refs cannot manufacture x86 UID72 ACK");
  expect(trace.onOriginalChainLinked(OriginalSource,11) &&
         trace.onOriginalBackbufferLinked(OriginalSource,21) &&
         trace.onOriginalDepthLinked(OriginalSource,22),
         "recycled handles must be admitted ONLY into UNVERIFIED postbackend shadow");
  owned.adopt(11,&newChain);
  expect(trace.shadowCandidateChains()==1 &&
         trace.shadowCandidateBackbuffers()==1 &&
         trace.shadowCandidateDepths()==1 &&
         trace.postBackendCandidateUnverified() &&
         trace.originalLinks()==3 && trace.actualOwnedReleases()==3 &&
         trace.inspectSealedOldEpoch(OriginalSource).state==
             State::AllObservedOldReferencesRetired &&
         !eligible() &&
         !canAttemptOneWayHostReset(
             immutableOld,3,3,owned.m105P0OwnedReferences()),
         "new generation postbackend COM ref must not reuse sealed OLD proof or authorize second Reset");
  // Critical S1 review regression: M only learns of an authenticated x86
  // ACK AFTER an actual new Link has already been observed by the original
  // Host reader. Clearing the shadow at that point would falsely erase the
  // already adopted NEW COM reference held in the real LDB map.
  expect(!trace.advanceAfterIndependentlyVerifiedBackendReset(
             OriginalSource,true,true,true) &&
         trace.postBackendCandidateUnverified() &&
         trace.shadowCandidateChains()==1 &&
         owned.m105P0OwnedReferences()==1 &&
         !eligible(),
         "late x86 ACK cannot erase real already adopted new implicit COM shadow");
  expect(!trace.onOriginalChainLinked(Foreign,52) &&
         trace.shadowCandidatePoisoned() &&
         trace.inspect(OriginalSource).state==State::PoisonedOrOverflow &&
         !eligible(),
         "wrong-source new Link poisons candidate without damaging old sealed evidence");
  expect(!trace.advanceAfterIndependentlyVerifiedBackendReset(
             OriginalSource,true,true,true) &&
         trace.shadowCandidatePoisoned() &&
         trace.inspect(OriginalSource).state==State::PoisonedOrOverflow &&
         owned.m105P0OwnedReferences()==1 &&
         !eligible(),
         "late ACK cannot wash away poisoned shadow and unblock real COM gate");
  expect(!trace.permitsOriginalGameReset(),
         "observer never gets Reset authority");
  expect(owned.release(11) && newChain.released==1 &&
         oldChain.released==1 && oldBack.released==1 &&
         oldDepth.released==1,
         "all physical original adopted COM references released exactly once");
  std::puts("M105_M_S1_OLD_COM_NEW_SHADOW_SINGLE_SOURCE_NATIVE_PASS"
    " actual_ldb_com_map=1 source_locked_s1_trace=1"
    " old_com_retired_before_backend=1 backend_s_ok=1"
    " original_uid72_ack_unproven=1 old_evidence_sealed=1"
    " new_recycled_handles_unverified=1 second_reset_denied=1"
    " source_wrong_poison=1 game_host_executable=0 pixels=0");
  return 0;
 } catch(const std::exception& e) {
  std::fprintf(stderr,"M105_M_S1_OLD_COM_NEW_SHADOW_NATIVE_FAIL %s\n",e.what());
  return 2;
 }
}
