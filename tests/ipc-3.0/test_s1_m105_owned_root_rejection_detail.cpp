// SPDX-License-Identifier: MIT
#include <cassert>
#include <cstdio>
#include <unordered_map>
#include "../../experiments/ipc-3.0/direct-span/s1_m105_owned_root_rejection_detail.h"
struct IUnknown {
  unsigned releases=0;
  virtual ~IUnknown()=default;
  virtual void Release(){++releases;}
};
struct OtherBase {virtual ~OtherBase()=default;unsigned marker=1;};
struct Chain:OtherBase,IUnknown{};
struct Surface:OtherBase,IUnknown{};
#include "s1_actual_owned_map_fixture.h"
#include "../../experiments/ipc-3.0/direct-span/m105_p0_old_implicit_com_reset_gate.h"
using namespace s1_m105_current_implicit;
using s1_m105_root_detail::Detail;
struct F {
  Chain chain,otherChain;
  Surface bb,depth,child,other;
  SwapchainReferences owned;
  std::unordered_map<uint32_t,Chain*> chains;
  std::unordered_map<uint32_t,Surface*> surfaces;
  std::array<Link,3> links;
  F(){
    chains[71]=&chain;surfaces[81]=&bb;surfaces[82]=&depth;
    owned.adopt(71,&chain);owned.adopt(81,&bb);owned.adopt(82,&depth);
    links={{{71,Kind::Chain,reinterpret_cast<uintptr_t>(&chain)},
            {81,Kind::Backbuffer,reinterpret_cast<uintptr_t>(&bb)},
            {82,Kind::Depth,reinterpret_cast<uintptr_t>(&depth)}}};
  }
  Detail check()const{return s1_m105_root_detail::classify(links,chains,surfaces,owned);}
  Result strict()const{return verify(links,chains,surfaces,owned);}
};
int main(){
  { F f;const auto d=f.check();assert(d.shapeValid && d.inventoryComplete && d.rootMatches==3);assert(f.strict()==Result::Matched);}
  { F f;f.owned.adopt(90,&f.child,71);f.surfaces[90]=&f.child;
    const auto d=f.check();assert(d.rootMatches==3 && d.currentChainChildMatches==1 && d.inventoryComplete);
    assert(f.strict()==Result::UnexpectedOwnedCount);assert(!f.child.releases);}
  { F f;f.owned.adopt(90,&f.child,71);const auto d=f.check();assert(d.currentChainChildWrong==1 && d.rootMatches==3);}
  { F f;f.owned.adopt(90,&f.child,71);f.surfaces[90]=&f.other;
    const auto d=f.check();assert(d.currentChainChildWrong==1 && !d.currentChainChildMatches);}
  { F f;f.owned.adopt(90,&f.child,99);f.surfaces[90]=&f.child;
    const auto d=f.check();assert(d.extraOtherOwner==1 && !d.currentChainChildMatches);}
  { F f;f.owned.adopt(99,&f.otherChain);f.chains[99]=&f.otherChain;
    const auto d=f.check();assert(d.extraUnscoped==1 && d.rootMatches==3);}
  { F f;f.owned.adopt(90,&f.child,71);f.surfaces[90]=&f.child;
    f.surfaces.erase(81);const auto d=f.check();assert(d.rootMapMissing==1 && d.rootMatches==2);}
  { F f;f.owned.adopt(90,&f.child,71);f.surfaces[90]=&f.child;
    f.surfaces[82]=&f.other;const auto d=f.check();assert(d.rootMapChanged==1 && d.rootMatches==2);}
  { F f;f.owned.adopt(81,&f.other);const auto d=f.check();assert(d.rootOwnedWrong==1 && d.rootMatches==2);}
  { F f;f.owned.adopt(81,&f.bb,71);const auto d=f.check();assert(d.rootOwnedWrong==1 && !d.currentChainChildMatches);}
  { F f;f.owned.release(81);f.owned.adopt(99,&f.other);
    const auto d=f.check();assert(d.rootOwnedWrong==1 && d.extraUnscoped==1);}
  { F f;f.links[2].handle=81;const auto d=f.check();assert(!d.shapeValid && !d.inventoryComplete);}
  { F f;f.links[2].kind=Kind::Backbuffer;assert(!f.check().shapeValid);}
  { F f;f.links[2].borrowedInterface=0;assert(!f.check().shapeValid);}
  { F f;for(uint32_t i=1000;i<1254;++i)f.owned.adopt(i,&f.child,71);
    const auto d=f.check();assert(d.shapeValid && d.rootMatches==3 && !d.inventoryComplete);
    assert(!d.currentChainChildMatches && !d.currentChainChildWrong);}
  { F f;f.owned.adopt(90,&f.child,71);f.surfaces[90]=&f.child;
    f.owned.adopt(91,&f.child,71);f.surfaces[91]=&f.child;
    const auto d=f.check();assert(d.currentChainChildMatches==2 && f.strict()==Result::UnexpectedOwnedCount);
    assert(!f.child.releases && !f.chain.releases);}
  // Actual extracted SwapchainReferences releaseChildren owns retirement.
  // Preserve old drain global-empty veto if any admitted child survives.
  { F f;f.owned.adopt(90,&f.child,71);f.surfaces[90]=&f.child;
    s1_m105_root_detail::ChildWitness witness{};
    assert(s1_m105_root_detail::verifyFieldScope(f.links,f.chains,f.surfaces,f.owned,witness));
    assert(witness.handle==90 && !f.child.releases);
    s1_m105_implicit_reset::Snapshot old{};
    old.sawOriginalLink=true;old.metadataOnly=true;
    old.state=s1_m105_implicit_reset::State::AllObservedOldReferencesRetired;
    f.owned.release(81);f.owned.release(82);
    assert(!ldb_m105_p0_old_implicit::canAttemptOneWayHostReset(old,3,3,f.owned.m105P0OwnedReferences()));
    assert(f.owned.releaseChildren(71,[&](uint32_t handle){f.surfaces.erase(handle);})==1);
    assert(f.child.releases==1 && f.surfaces.count(90)==0);
    assert(f.owned.release(71));
    assert(ldb_m105_p0_old_implicit::canAttemptOneWayHostReset(old,3,3,f.owned.m105P0OwnedReferences()));
    assert(f.owned.releaseChildren(71,[](uint32_t){})==0 && f.child.releases==1);
  }
  { F f;f.owned.adopt(90,&f.child,71);f.surfaces[90]=&f.child;f.chains[90]=&f.otherChain;
    s1_m105_root_detail::ChildWitness w{};assert(!s1_m105_root_detail::verifyFieldScope(f.links,f.chains,f.surfaces,f.owned,w)); }
  std::puts("S1_M105_OWNED_ROOT_REJECTION_DETAIL_PASS cases=18 actual_class=1 real_com=0 game=0");
}
