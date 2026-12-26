// SPDX-License-Identifier: MIT
// Source-exact S1 real LDB COM release ledger + LDB real owned map class
// (extracted from original patch and given ONE lab-only read-only size getter).
// Fake IUnknown allows deterministic COM reference accounting; game=NO.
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
using ldb_m105_p0_old_implicit::canAttemptOneWayHostReset;
static void check(bool okay,const char* why) {
  if(!okay)throw std::runtime_error(why);
}
struct Sensor final: IUnknown {
  ULONG refs=1;
  ULONG releaseCalls=0;
  HRESULT STDMETHODCALLTYPE QueryInterface(REFIID,void** p) override {
    if(p)*p=nullptr;
    return E_NOINTERFACE;
  }
  ULONG STDMETHODCALLTYPE AddRef() override {return ++refs;}
  ULONG STDMETHODCALLTYPE Release() override {
    ++releaseCalls;
    if(refs==0)std::abort();
    return --refs;
  }
};
int main() {
  try {
    SwapchainReferences originalOwned;
    ActualHostReaderTrace events;
    constexpr uint32_t Device=42;
    Sensor chain,back,depth,untracked;
    auto proof=[&]() {
      return canAttemptOneWayHostReset(
        events.inspect(Device),events.originalLinks(),
        events.actualOwnedReleases(),originalOwned.m105P0OwnedReferences());
    };
    check(!proof(),"never authorize without genuine original implicit Link");
    check(events.onOriginalChainLinked(Device,11) &&
          events.onOriginalBackbufferLinked(Device,21) &&
          events.onOriginalDepthLinked(Device,22),
          "original Host Source must record actual chain/backbuffer/depth links");
    originalOwned.adopt(11,&chain);
    originalOwned.adopt(21,&back);
    originalOwned.adopt(22,&depth);
    check(originalOwned.m105P0OwnedReferences()==3 &&
          !proof(),"three real COM owner0 refs live MUST deny Reset");
    const bool c=originalOwned.release(11);
    events.onRealChainReleased(11,c,true);
    check(!proof() && chain.releaseCalls==1 &&
          back.releaseCalls==0 && depth.releaseCalls==0,
          "chain destroy DOES NOT release owner0 backbuffer or depth");
    const bool b=originalOwned.release(21);
    events.onRealSurfaceReleased(21,b,true);
    check(!proof(),"owner0 old depth still survives released chain/backbuffer");
    originalOwned.adopt(99,&untracked);
    const bool d=originalOwned.release(22);
    events.onRealSurfaceReleased(22,d,true);
    check(events.inspect(Device).state==
          s1_m105_implicit_reset::State::AllObservedOldReferencesRetired &&
          events.originalLinks()==3 && events.actualOwnedReleases()==3 &&
          !proof() && originalOwned.m105P0OwnedReferences()==1,
          "tracked old implicit references alone must not certify entire real Host COM map");
    check(originalOwned.release(99) &&
          originalOwned.m105P0OwnedReferences()==0 &&
          proof(),"only confirmed real Host final adopted COM Release permits lab canary");
    auto forged=events.inspect(Device);
    forged.state=s1_m105_implicit_reset::State::PoisonedOrOverflow;
    check(!canAttemptOneWayHostReset(forged,3,3,0),
          "poisoned ledger must fail closed");
    forged=events.inspect(Device);forged.metadataOnly=false;
    check(!canAttemptOneWayHostReset(forged,3,3,0),
          "unexpected ledger evidence origin must fail closed");
    forged=events.inspect(Device);forged.liveDepth=1;
    check(!canAttemptOneWayHostReset(forged,3,3,0),
          "unknown still-live depth must deny Reset");
    check(!canAttemptOneWayHostReset(events.inspect(Device),3,2,0),
          "unobserved owned COM Release must deny Reset");
    check(!canAttemptOneWayHostReset(events.inspect(Device),3,3,1),
          "an untracked real LDB Host COM AddRef must deny Reset");
    check(untracked.releaseCalls==1 && depth.releaseCalls==1 &&
          back.releaseCalls==1,
          "real original adopted COM refs released exactly once");
    std::puts("M105_P0_REAL_LDB_OLD_IMPLICIT_COM_RELEASE_VETO_NATIVE_PASS"
      " genuine_l4d2_swapchain_com_header=1 tracked_old_refs=3"
      " chain_does_not_release_owner0_children=1 extra_host_com_ref_blocks=1"
      " real_com_release_and_host_map_empty=1 lab_only=1 game_reset=0");
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"M105_P0_OLD_IMPLICIT_COM_VETO_NATIVE_FAIL %s\n",e.what());
    return 2;
  }
}
