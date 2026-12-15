// SPDX-License-Identifier: MIT
// Extend exact M #189 same-Offer fixture with full two-Reset lifecycle.
// No new IPC, COM, backend GPU or success claims.
#define main s1_m105_previous_single_epoch_test_main
#include "test_s1_m105_same_offer_shadow_commit.cpp"
#undef main
#include "../../experiments/ipc-3.0/direct-span/m105_p0_old_implicit_com_reset_gate.h"
#include <cassert>
#include <cstdio>
using ldb_m105_p0_old_implicit::canAttemptOneWayHostReset;
struct SecondCycle {
  F f;
  Object nextChain,nextBb,nextDepth,nextChild;
  Key third{7,2,3,102,202};
  uint32_t nextDrain=130,nextOffer=150;
  SecondCycle(){
    f.addChild();  // first field-confirmed 3 roots + one chain child
    assert(f.prepareChild()==Result::Ready);
    assert(f.promoteChild()==Result::Promoted);
    assert(f.trace.inspect(7).epoch==2);
    assert(f.trace.inspect(7).state==S::LiveOldImplicitReferences);
    assert(f.gate.onActualNewS3AndDxvkInstalled(f.next,true,true,true));
    assert(f.gate.phase()==Phase::Live);
    assert(f.trace.originalLinks()==6);
    assert(f.trace.actualOwnedReleases()==3);
  }
  void retireSecondEpochRoots(bool retireChild){
    f.trace.onRealSurfaceReleased(81,true,true);
    f.trace.onRealSurfaceReleased(82,true,true);
    f.trace.onRealChainReleased(71,true,true);
    f.owned.roots.clear();
    f.chains.clear();f.surfaces.erase(81);f.surfaces.erase(82);
    // The child is not an S1 ledger root; it is still a real COM
    // adoption and MUST block the global-empty old drain.
    const auto old=f.trace.inspectSealedOldEpoch(7);
    assert(old.epoch==2 && old.state==S::AllObservedOldReferencesRetired);
    assert(f.trace.originalLinks()==6 && f.trace.actualOwnedReleases()==6);
    assert(f.owned.m105P0OwnedReferences()==1);
    assert(!canAttemptOneWayHostReset(old,6,6,f.owned.m105P0OwnedReferences()));
    if(retireChild){
      f.owned.children.erase(90);
      f.surfaces.erase(90);
      assert(f.owned.m105P0OwnedReferences()==0);
      assert(canAttemptOneWayHostReset(old,6,6,f.owned.m105P0OwnedReferences()));
    }
  }
  void beginThirdEpoch(){
    assert(f.gate.onRealHostOldEpochDetached(f.next,3,true,true));
    assert(f.gate.onGenuineOldHostResetAckBuilt(nextDrain,true));
    assert(f.c.recordCompletedDrain(f.next,nextDrain));
    f.trace.noteRealBackendResetResult(7,true);
    assert(f.gate.onBackendResetReturned(7,true));
    f.chains[71]=&nextChain;
    f.surfaces[81]=&nextBb;f.surfaces[82]=&nextDepth;
    f.owned.roots={{71,&nextChain},{81,&nextBb},{82,&nextDepth}};
    assert(f.trace.onOriginalAttestedShadowLink(7,{
      71,K::ImplicitChain,reinterpret_cast<uintptr_t>(&nextChain),140}));
    assert(f.trace.onOriginalAttestedShadowLink(7,{
      81,K::Backbuffer,reinterpret_cast<uintptr_t>(&nextBb),141}));
    assert(f.trace.onOriginalAttestedShadowLink(7,{
      82,K::AutoDepth,reinterpret_cast<uintptr_t>(&nextDepth),142}));
    assert(f.gate.onRealNewImplicitLinks(7,true,true,true));
    assert(makeOffer(7,nextOffer,0,67890,2,3,true,f.offer));
    f.obs=ldb_m105_next_host_offer::inspect(
      f.gate,f.offer,nextOffer,7,true,true,true,true,true);
    assert(f.obs.onlyReadOnlyCandidate);
  }
  Result prepareThird(){
    return f.c.prepare<true>(f.gate,f.trace,f.offer,nextOffer,7,
      f.obs,f.chains,f.surfaces,f.owned);
  }
  Result promoteThird(){
    return f.c.promote<true>(f.gate,f.trace,f.offer,nextOffer,7,
      third,true,f.chains,f.surfaces,f.owned);
  }
  void adoptThirdChild(){
    f.owned.children[90]={&nextChild,71};
    f.surfaces[90]=&nextChild;
  }
};
int main(){
  // Valid sequence: second epoch owns one genuine current-chain child.
  // Old drain is globally empty before backend Reset. New third epoch
  // reuses the numerical handles but requires fresh Link COM identities.
  {
    SecondCycle t;
    t.retireSecondEpochRoots(true);
    t.beginThirdEpoch();t.adoptThirdChild();
    assert(t.prepareThird()==Result::Ready);
    assert(t.promoteThird()==Result::Promoted);
    assert(t.f.trace.inspect(7).epoch==3);
    assert(t.f.trace.inspect(7).state==S::LiveOldImplicitReferences);
    assert(t.f.trace.originalLinks()==9);
    assert(t.f.trace.actualOwnedReleases()==6);
    assert(t.f.gate.onActualNewS3AndDxvkInstalled(t.third,true,true,true));
    assert(t.f.gate.phase()==Phase::Live);
  }
  // A child survived second old drain -> must not be authorized as
  // fully retired even when the three S1 ledger roots are released.
  {
    SecondCycle t;
    t.retireSecondEpochRoots(false);
    const auto old=t.f.trace.inspectSealedOldEpoch(7);
    assert(old.state==S::AllObservedOldReferencesRetired);
    assert(t.f.owned.m105P0OwnedReferences()==1);
    assert(!canAttemptOneWayHostReset(old,6,6,1));
  }
  // Child substituted after Prepare, before irreversible Attach: reject.
  {
    SecondCycle t;t.retireSecondEpochRoots(true);
    t.beginThirdEpoch();t.adoptThirdChild();
    assert(t.prepareThird()==Result::Ready);
    t.f.owned.children[90]={&t.nextBb,71};t.f.surfaces[90]=&t.nextBb;
    assert(t.promoteThird()==Result::RootsChanged);
    assert(t.f.trace.inspectSealedOldEpoch(7).epoch==2);
    assert(t.f.c.poisoned());
  }
  // Child deleted after Prepare -> refuse new COM promotion.
  {
    SecondCycle t;t.retireSecondEpochRoots(true);
    t.beginThirdEpoch();t.adoptThirdChild();
    assert(t.prepareThird()==Result::Ready);
    t.f.owned.children.clear();t.f.surfaces.erase(90);
    assert(t.promoteThird()==Result::RootsChanged);
    assert(t.f.trace.inspectSealedOldEpoch(7).epoch==2);
  }
  // Extra unowned 5th adopted reference is never a candidate.
  {
    SecondCycle t;t.retireSecondEpochRoots(true);
    t.beginThirdEpoch();t.adoptThirdChild();
    t.f.owned.children[91]={&t.nextBb,71};t.f.surfaces[91]=&t.nextBb;
    assert(t.prepareThird()==Result::RootsChanged);
    assert(t.f.c.poisoned());
  }
  // Spoofed third child with other parent rejected.
  {
    SecondCycle t;t.retireSecondEpochRoots(true);
    t.beginThirdEpoch();t.f.owned.children[90]={&t.nextChild,99};
    t.f.surfaces[90]=&t.nextChild;
    assert(t.prepareThird()==Result::RootsChanged);
  }
  std::puts("S1_M105_CURRENT_CHILD_DOUBLE_RESET_PASS cases=6 epochs=3 no_game=1 gate_override=0");
}
