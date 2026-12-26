// SPDX-License-Identifier: MIT
// Compile the real LDB bridge/src/server/swapchain_references.h extracted
// BYTE-FOR-BYTE from the source-locked tracked l4d2-bridge.patch.
// Stub COM is only an in-memory refcount sensor, no actual D3D9 device.
#include <windows.h>
#include <d3d9.h>
#include <cstdio>
#include <cstdlib>
#include "swapchain_references.h"

static void check(bool yes,const char* message) {
  if(!yes) {std::fprintf(stderr,"S1 native COM FAIL: %s\n",message);
     std::abort();}
}
class Sensor final : public IUnknown {
public:
  ULONG publicRefs=1,actualReleaseCalls=0;
  HRESULT STDMETHODCALLTYPE QueryInterface(REFIID,void** target) override {
    if(target)*target=nullptr;
    return E_NOINTERFACE;
  }
  ULONG STDMETHODCALLTYPE AddRef() override {return ++publicRefs;}
  ULONG STDMETHODCALLTYPE Release() override {
    ++actualReleaseCalls;
    if(!publicRefs){std::abort();}
    return --publicRefs;
  }
};

int main() {
  using l4d2_reset::SwapchainReferences;
  {
    SwapchainReferences actualLdb;
    Sensor chain, linkedBackbuffer, linkedAutoDepth, swapchainChildBackbuffer;
    // Exact LDB actual implicit LinkSwapchain ownership and implicit
    // direct device LinkBackBuffer/LinkAutoDepthStencil owner=0 overloads.
    actualLdb.adopt(11,&chain);
    actualLdb.adopt(21,&linkedBackbuffer);
    actualLdb.adopt(22,&linkedAutoDepth);
    // Separate actual SwapChain9::GetBackBuffer overload, owner explicit.
    actualLdb.adopt(23,&swapchainChildBackbuffer,11);
    uint32_t erased=0;
    auto children=actualLdb.releaseChildren(11,[&](uint32_t handle){
      check(handle==23,"child released by exact owner only");
      ++erased;
    });
    check(children==1 && erased==1,"only explicit swapchain child released");
    check(swapchainChildBackbuffer.actualReleaseCalls==1,
          "owner-tagged backbuffer issued exactly one COM Release");
    check(linkedBackbuffer.actualReleaseCalls==0,
          "implicit direct LinkBackBuffer owner0 STILL has one live COM ref");
    check(linkedAutoDepth.actualReleaseCalls==0,
          "implicit direct LinkAutoDepth owner0 STILL has one live COM ref");
    check(actualLdb.release(11),"actual implicit chain release observed");
    check(chain.actualReleaseCalls==1,
          "LDB releases exactly one owned GetSwapChain reference");
    check(linkedBackbuffer.actualReleaseCalls==0 &&
          linkedAutoDepth.actualReleaseCalls==0,
          "releasing chain DOES NOT clear unscoped child refs");
    check(actualLdb.release(21),"standalone real Surface Destroy releases backbuffer");
    check(actualLdb.release(22),"standalone real Surface Destroy releases depth");
    check(linkedBackbuffer.actualReleaseCalls==1 &&
          linkedAutoDepth.actualReleaseCalls==1,
          "separate old implicit surface Destroy/Unlink mandatory");
    check(!actualLdb.release(21),"not a second COM reference");
  }
  {
    SwapchainReferences actualLdb;
    Sensor oldHandle,newHandle;
    actualLdb.adopt(99,&oldHandle);
    actualLdb.adopt(99,&newHandle);
    check(oldHandle.actualReleaseCalls==1,
          "real owner replacement releases prior generation exactly once");
    check(newHandle.actualReleaseCalls==0,
          "replacement does not prematurely release new generation");
    check(actualLdb.release(99),"new replacement can be released");
    check(newHandle.actualReleaseCalls==1,"new ref released exactly once");
  }
  std::puts("S1_M105_REAL_LDB_IMPLICIT_OWNER0_COM_RELEASE_NATIVE_PASS "
    "real_swapchain_refs_header=1 owner0_survives_parent_destroy=1 "
    "explicit_child_released=1 individual_surface_release_required=1 "
    "game_reset_authorized=0 game_pixels=0");
  return 0;
}
