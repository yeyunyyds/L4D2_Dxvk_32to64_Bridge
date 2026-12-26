// SPDX-License-Identifier: MIT
// Native source-neutral S1 old implicit D3D9 COM reference metadata tests.
// No actual original game, DXVK backend or COM mutation in this fixture.
#include "../../experiments/ipc-3.0/direct-span/s1_m105_original_implicit_reset_lifetime.h"
#include <cstdio>
#include <cstdlib>
using namespace s1_m105_implicit_reset;

static void require(bool condition,const char* what) {
  if(!condition){std::fprintf(stderr,"FAIL %s\n",what);std::abort();}
}
int main() {
  {
    OriginalImplicitLifetime<> a;
    require(a.inspect(80).state==State::NoVerifiedImplicitLink,"empty unknown");
    require(!a.advanceAfterVerifiedBackendReset(80,true,true,true),"no fake reset when unlinked");
  }
  {
    OriginalImplicitLifetime<> a;
    require(a.linkOriginalImplicit(80,11),"real pre-Owner implicit Link");
    require(a.inspect(80).state==State::LiveOldImplicitReferences,"chain still live");
    require(a.linkOriginalBackbuffer(80,21),"LinkBackBuffer unscoped owner 0");
    require(a.linkOriginalAutoDepth(80,22),"LinkAutoDepthStencil unscoped owner 0");
    auto s=a.inspect(80);
    require(s.liveChain==1 && s.liveBackbuffer==1 && s.liveDepth==1,
            "all real implicit owner families accounted");
    require(!a.advanceAfterVerifiedBackendReset(80,true,true,true),"cannot skip COM owned ref retirement");
    require(a.observeActualOwnedReferenceReleased(80,11,Kind::ImplicitChain),
            "actual owned swapchain map erased after Release");
    require(a.inspect(80).liveBackbuffer==1,
            "old parent release cannot falsely retire owner-0 backbuffer");
    require(a.inspect(80).liveDepth==1,
            "old parent release cannot falsely retire owner-0 depth");
    require(!a.advanceAfterVerifiedBackendReset(80,true,true,true),
            "old linked surfaces prohibit healthy reset");
    require(a.observeActualOwnedReferenceReleased(80,21,Kind::Backbuffer),
            "actual old surface destroy releases owner0 COM");
    require(!a.observeActualOwnedReferenceReleased(80,21,Kind::Backbuffer),
            "double destroy is not a new release");
    require(!a.observeActualOwnedReferenceReleased(81,22,Kind::AutoDepth),
            "other x86 device cannot revoke this reference");
    require(a.observeActualOwnedReferenceReleased(80,22,Kind::AutoDepth),
            "actual old auto-depth destroy releases owner0 COM");
    require(a.inspect(80).state==State::AllObservedOldReferencesRetired,
            "all observed old implicit handles have real destroy records");
    require(!a.advanceAfterVerifiedBackendReset(80,false,true,true),
            "backend Reset S_FALSE or failed must not open");
    require(!a.advanceAfterVerifiedBackendReset(80,true,false,true),
            "source metadata cannot stand in for actual Host COM inventory");
    require(!a.advanceAfterVerifiedBackendReset(80,true,true,false),
            "stale or wrong original UID ACK must not reopen");
    require(a.advanceAfterVerifiedBackendReset(80,true,true,true),
            "only independent three positive authority inputs rearm");
    require(a.inspect(80).state==State::NoVerifiedImplicitLink,
            "new epoch must wait for actual freshly linked implicit chain");
    require(a.inspect(80).epoch==2,"epoch strictly advances");
    require(a.linkOriginalImplicit(80,11),"old handle reused only after verified Reset");
    require(a.linkOriginalBackbuffer(80,21),"new backbuffer link");
    require(a.inspect(80).liveBackbuffer==1,"new epoch is separately observed");
  }
  {
    OriginalImplicitLifetime<> a;
    require(!a.linkOriginalBackbuffer(80,21),"unparented LinkBackBuffer rejected");
    require(a.inspect(80).state==State::PoisonedOrOverflow,
            "unparented identity remains fail closed");
  }
  {
    OriginalImplicitLifetime<> a;
    require(a.linkOriginalImplicit(80,11),"initial chain");
    require(!a.linkOriginalImplicit(80,11),"duplicate implicit link rejected");
    require(a.inspect(80).state==State::PoisonedOrOverflow,"sticky duplicate poison");
  }
  {
    OriginalImplicitLifetime<> a;
    require(a.linkOriginalImplicit(80,11),"initial chain before wrong device");
    require(!a.linkOriginalBackbuffer(81,12),"cross-device child cannot be authenticated");
    require(a.inspect(80).state==State::PoisonedOrOverflow,"sticky cross-device poison");
  }
  {
    OriginalImplicitLifetime<> a;
    require(a.linkOriginalImplicit(80,11),"initial chain");
    require(!a.linkOriginalBackbuffer(80,11),"same handle cannot change live kind");
    require(a.inspect(80).state==State::PoisonedOrOverflow,"sticky duplicate handle poison");
  }
  {
    OriginalImplicitLifetime<2> a;
    require(a.linkOriginalImplicit(80,11),"initial chain");
    require(a.linkOriginalBackbuffer(80,12),"bounded slot 2");
    require(!a.linkOriginalBackbuffer(80,13),"overflow refuses rather than forgetting");
    require(a.inspect(80).state==State::PoisonedOrOverflow,"sticky bounded overflow");
    require(!a.advanceAfterVerifiedBackendReset(80,true,true,true),
            "overflow cannot authorize new epoch");
  }
  {
    OriginalImplicitLifetime<> a;
    require(a.linkOriginalImplicit(80,11),"initial chain");
    require(a.observeActualOwnedReferenceReleased(80,11,Kind::ImplicitChain),
            "actual chain Destroy released COM");
    require(!a.linkOriginalImplicit(80,11),
            "same-epoch Link remains unsafe without real backend Reset");
    require(a.inspect(80).state==State::PoisonedOrOverflow,
            "same-epoch re-link sticky poison");
  }
  {
    OriginalImplicitLifetime<> a;
    require(!a.linkOriginalImplicit(0,11),"zero device id fail closed");
    require(a.inspect(80).state==State::PoisonedOrOverflow,
            "no fake chain from null identity");
  }
  std::puts("S1_M105_ORIGINAL_IMPLICIT_RESET_PREOWNER_CHILD_CROSS_EPOCH_NATIVE_PASS"
    " tests=10 release_or_com_getters=0 backend_reset_authorized=0"
    " actual_game=0 compositor_pixels=0");
  return 0;
}
