// SPDX-License-Identifier: MIT
// Same original Offer metadata transaction; no actual IPC, COM or ACK.
#include "../../experiments/ipc-3.0/direct-span/s1_m105_same_offer_shadow_commit.h"
#include <cassert>
#include <cstdio>
#include <unordered_map>
using namespace s1_m105_same_offer;
using ldb_m105_create_device::makeOffer;
using ldb_m105_next_host_offer::Observation;
using K=s1_m105_actual_implicit::Kind;
using S=s1_m105_actual_implicit::State;
struct Object {int unused=0;};
struct Owned {
  std::unordered_map<uint32_t,Object*> roots;
  struct Child {Object* object;uint32_t parent;};
  std::unordered_map<uint32_t,Child> children;
  size_t m105P0OwnedReferences() const {return roots.size()+children.size();}
  template<class Visitor> bool m105VisitOwnedForRejection(Visitor visit) const {
    if(m105P0OwnedReferences()>256)return false;
    for(const auto& r:roots)visit(r.first,r.second,0u);
    for(const auto& r:children)visit(r.first,r.second.object,r.second.parent);
    return true;
  }
  bool m105OwnsExactRootReference(uint32_t h,Object* p) const {
    const auto i=roots.find(h);return i!=roots.end() && p && i->second==p;
  }
};
struct F {
  Key old{7,2,1,100,200},next{7,2,2,101,201};
  HostRearmGate gate;
  ActualHostReaderTrace trace;
  Commit c;
  OriginalOffer offer{};
  Observation obs{};
  Object chain,bb,depth,other;
  std::unordered_map<uint32_t,Object*> chains,surfaces;
  Owned owned;
  F(uint32_t drain=100,bool record=true) {
    assert(gate.initialInstalled(old));
    assert(trace.onOriginalChainLinked(7,71));
    assert(trace.onOriginalBackbufferLinked(7,81));
    assert(trace.onOriginalDepthLinked(7,82));
    trace.onRealSurfaceReleased(81,true,true);trace.onRealSurfaceReleased(82,true,true);
    trace.onRealChainReleased(71,true,true);
    assert(gate.onRealHostOldEpochDetached(old,2,true,true));
    if(record)assert(c.recordCompletedDrain(old,drain));
    trace.noteRealBackendResetResult(7,true);
    assert(gate.onBackendResetReturned(7,true));
    chains[71]=&chain;surfaces[81]=&bb;surfaces[82]=&depth;
    owned.roots={{71,&chain},{81,&bb},{82,&depth}};
    assert(trace.onOriginalAttestedShadowLink(7,{71,K::ImplicitChain,reinterpret_cast<uintptr_t>(&chain),110}));
    assert(trace.onOriginalAttestedShadowLink(7,{81,K::Backbuffer,reinterpret_cast<uintptr_t>(&bb),111}));
    assert(trace.onOriginalAttestedShadowLink(7,{82,K::AutoDepth,reinterpret_cast<uintptr_t>(&depth),112}));
    assert(gate.onRealNewImplicitLinks(7,true,true,true));
    assert(makeOffer(7,120,0,12345,2,2,true,offer));
    obs=ldb_m105_next_host_offer::inspect(gate,offer,120,7,true,true,true,true,true);
    assert(obs.onlyReadOnlyCandidate);
  }
  Result prepare(){return c.prepare(gate,trace,offer,120,7,obs,chains,surfaces,owned);}
  Result promote(bool attached=true){return c.promote(gate,trace,offer,120,7,next,attached,chains,surfaces,owned);}
  void addChild(uint32_t parent=71){owned.children[90]={&other,parent};surfaces[90]=&other;}
  Result prepareChild(){return c.prepare<true>(gate,trace,offer,120,7,obs,chains,surfaces,owned);}
  Result promoteChild(){return c.promote<true>(gate,trace,offer,120,7,next,true,chains,surfaces,owned);}
  void unchanged()const {
    assert(trace.inspectSealedOldEpoch(7).epoch==1);
    assert(trace.originalLinks()==3 && trace.actualOwnedReleases()==3);
    assert(trace.shadowCandidateChains()==1 && trace.shadowCandidateBackbuffers()==1 &&
           trace.shadowCandidateDepths()==1);
    assert(gate.phase()==Phase::ImplicitReady);
  }
  void ready(){assert(prepare()==Result::Ready);unchanged();}
};
int main(){
  { F f;f.ready();assert(f.promote()==Result::Promoted);
    const auto s=f.trace.inspect(7);
    assert(s.epoch==2 && s.allObservedReferences==3 && s.state==S::LiveOldImplicitReferences);
    assert(f.gate.phase()==Phase::ImplicitReady); // no ACK/Host arm
    assert(f.promote()==Result::MissingDrain);
  }
  { F f(100,false);assert(f.prepare()==Result::MissingDrain);f.unchanged(); }
  { F f(110);assert(f.prepare()==Result::WrongLinks);f.unchanged(); }
  { F f;f.obs.originalUid=121;assert(f.prepare()==Result::WrongOffer);f.unchanged(); }
  { F f;f.obs.newS3Installed=true;assert(f.prepare()==Result::WrongOffer);f.unchanged(); }
  { F f;f.obs.onlyReadOnlyCandidate=false;assert(f.prepare()==Result::WrongOffer);f.unchanged(); }
  { F f;f.owned.roots[82]=&f.other;assert(f.prepare()==Result::RootsChanged);f.unchanged(); }
  { F f;f.ready();assert(f.promote(false)==Result::AttachNotVerified);f.unchanged();
    assert(f.promote()==Result::Poisoned); }
  { F f;f.ready();f.offer.sourceChallenge++;assert(f.promote()==Result::WrongOffer);f.unchanged(); }
  { F f;f.ready();f.offer.originalCommandOrdinal++;assert(f.promote()==Result::WrongOffer);f.unchanged(); }
  { F f;f.ready();f.offer.originalCommandUid++;assert(f.promote()==Result::WrongOffer);f.unchanged(); }
  { F f;f.ready();f.next.sessionNonce=f.old.sessionNonce;assert(f.promote()==Result::AttachNotVerified);f.unchanged(); }
  { F f;f.ready();f.next.hostDeviceId=f.old.hostDeviceId;assert(f.promote()==Result::AttachNotVerified);f.unchanged(); }
  { F f;f.ready();f.next.epoch=3;assert(f.promote()==Result::AttachNotVerified);f.unchanged(); }
  { F f;f.ready();f.surfaces[81]=&f.other;assert(f.promote()==Result::RootsChanged);f.unchanged(); }
  { F f;f.ready();f.owned.roots[81]=&f.other;assert(f.promote()==Result::RootsChanged);f.unchanged(); }
  { F f;f.ready();f.trace.onRealSurfaceReleased(81,true,true);
    assert(f.promote()==Result::WrongLinks);f.unchanged(); }
  { F f;f.ready();f.trace.noteRealBackendResetResult(7,true);
    assert(f.promote()==Result::WrongLinks);f.unchanged(); }
  { F f;f.ready();assert(f.prepare()==Result::WrongOffer);f.unchanged(); }
  { F f;assert(!f.c.recordCompletedDrain(f.old,101));assert(f.prepare()==Result::Poisoned);f.unchanged(); }
  { F f;f.ready();assert(f.trace.beginPostBackendSwapchainPresentProbe());
    assert(f.promote()==Result::TransferRejected);f.unchanged(); }
  { F f;f.ready();f.gate.onActualNewS3AndDxvkInstalled(f.next,true,true,true);
    assert(f.promote()==Result::WrongOldKey);assert(f.trace.originalLinks()==3); }
  { F f;f.addChild();assert(f.prepare()==Result::RootsChanged); }
  { F f;f.addChild();assert(f.prepareChild()==Result::Ready);assert(f.promoteChild()==Result::Promoted); }
  { F f;f.addChild(99);assert(f.prepareChild()==Result::RootsChanged); }
  { F f;f.addChild();f.surfaces.erase(90);assert(f.prepareChild()==Result::RootsChanged); }
  { F f;f.addChild();assert(f.prepareChild()==Result::Ready);f.owned.children[90]={&f.bb,71};f.surfaces[90]=&f.bb;
    assert(f.promoteChild()==Result::RootsChanged);f.unchanged(); }
  { F f;f.addChild();assert(f.prepareChild()==Result::Ready);f.owned.children.clear();f.surfaces.erase(90);
    assert(f.promoteChild()==Result::RootsChanged);f.unchanged(); }
  { F f;assert(f.prepareChild()==Result::Ready);f.addChild();assert(f.promoteChild()==Result::RootsChanged); }
  { F f;f.addChild();f.owned.children[91]={&f.bb,71};f.surfaces[91]=&f.bb;assert(f.prepareChild()==Result::RootsChanged); }
  std::puts("S1_M105_SAME_OFFER_SHADOW_COMMIT_NATIVE_PASS cases=30 actual_ipc=0 actual_com=0 ack_sent=0 game=0");
  return 0;
}
