// SPDX-License-Identifier: MIT
// Source-neutral S1 original Host FIFO Link/Release/Reset sampling model.
// No original game, COM, GPU, RPC, or actual Reset called.
#include "../../experiments/ipc-3.0/direct-span/s1_m105_real_host_implicit_reset_trace.h"
#include <cstdio>
#include <cstdlib>
using namespace s1_m105_actual_implicit;
static void require(bool ok,const char* what){
 if(!ok){std::fprintf(stderr,"S1 REAL HOST TRACE FAIL %s\n",what);std::abort();}
}
int main(){
 {
   ActualHostReaderTrace t;
   require(t.inspect(7).state==State::NoVerifiedImplicitLink,"no fake initial link");
   require(!t.permitsOriginalGameReset(),"metadata cannot permit positive original Reset");
   require(t.onOriginalChainLinked(7,71),"source real LinkSwapchain");
   require(t.onOriginalBackbufferLinked(7,81),"source real LinkBackBuffer owner0");
   require(t.onOriginalDepthLinked(7,82),"source real LinkAutoDepth owner0");
   require(t.originalLinks()==3,"exact owned link events");
   require(t.inspect(7).liveBackbuffer==1 && t.inspect(7).liveDepth==1,
            "both original implicit standalone surfaces observed");
   t.onRealChainReleased(71,true,true);
   auto s=t.inspect(7);
   require(s.liveChain==0 && s.liveBackbuffer==1 && s.liveDepth==1,
           "original chain Release cannot forge separate owner0 ref releases");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "all old real implicit owned refs still live");
   t.onRealSurfaceReleased(81,true,true);
   require(t.inspect(7).liveDepth==1,"auto depth still separately owned");
   t.onRealSurfaceReleased(82,true,true);
   require(t.actualOwnedReleases()==3,"genuine three actual owned releases");
   require(t.inspect(7).state==State::AllObservedOldReferencesRetired,
           "all *observed* source references retired, not full real COM proof");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,false,true,true),
           "backend failure must not rearm");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,false,true),
           "Host COM other references missing proof");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,false),
           "stale or wrong Client UID ACK must not rearm");
   require(t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "only independent M accepted original Reset can advance metadata");
   require(t.inspect(7).state==State::NoVerifiedImplicitLink,
           "new epoch needs actual fresh implicit Link");
   require(t.onOriginalChainLinked(7,71),"old x86 chain handle reused next epoch");
   require(t.onOriginalBackbufferLinked(7,81),"post-Reset new child identity");
   require(!t.permitsOriginalGameReset(),"never delegated Reset authority");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   require(t.onOriginalBackbufferLinked(7,81),"owner0 link");
   t.onRealSurfaceReleased(81,false,true);
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "map erase WITHOUT actual LDB owned COM Release never succeeds");
   require(!t.advanceAfterIndependentlyVerifiedBackendReset(7,true,true,true),
           "bad real release remains poisoned");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   t.onRealChainReleased(71,true,false);
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "owned COM Release without actual gpD3DSwapChains map erase insufficient");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   require(!t.onOriginalBackbufferLinked(8,81),"cross device rejected");
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "cross-device poison preserved on authentic original reader");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   t.onRealSurfaceReleased(999,false,true);
   require(t.inspect(7).state==State::LiveOldImplicitReferences,
           "unrelated surface destruction not fake old-link release");
 }
 {
   ActualHostReaderTrace t;
   require(t.onOriginalChainLinked(7,71),"source chain");
   require(!t.onOriginalBackbufferLinked(7,71),"same live handle conflicting Kind refused");
   require(t.inspect(7).state==State::PoisonedOrOverflow,
           "duplicate live Client32 handle fail closed");
 }
 std::puts("S1_M105_REAL_ORIGINAL_HOST_IMPLICIT_REF_EVENTS_NATIVE_PASS"
           " test_cases=6 real_COM_calls=0 reset_authorized=0"
           " physical_original_game=0 compositor_pixels=0");
 return 0;
}
