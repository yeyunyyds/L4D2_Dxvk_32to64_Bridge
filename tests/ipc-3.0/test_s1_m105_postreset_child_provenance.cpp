// SPDX-License-Identifier: MIT
#include <cassert>
#include <cstdint>
#include <cstdio>
#include <unordered_map>
struct IUnknown {
  unsigned releases=0;
  virtual ~IUnknown()=default;
  virtual void Release() {++releases;}
};
struct OtherBase {virtual ~OtherBase()=default;uint32_t marker=0x1234;};
struct Chain:OtherBase,IUnknown{};
struct Surface:OtherBase,IUnknown{};
#include "../../experiments/ipc-3.0/direct-span/s1_m105_postreset_child_provenance.h"
using namespace s1_m105_child_provenance;
struct Owned {
  struct Entry{IUnknown* object;uint32_t parent;};
  std::unordered_map<uint32_t,Entry> refs;
  void adopt(uint32_t h,IUnknown* p,uint32_t parent=0){refs[h]={p,parent};}
  size_t m105P0OwnedReferences()const{return refs.size();}
  bool m105OwnsExactRootReference(uint32_t h,IUnknown* p)const{
    const auto it=refs.find(h);
    return p && it!=refs.end() && it->second.object==p && it->second.parent==0;
  }
  template<class V>bool m105VisitOwnedForRejection(V visit)const{
    if(refs.size()>256)return false;
    for(const auto& it:refs)visit(it.first,it.second.object,it.second.parent);
    return true;
  }
};
struct F{
  Tracker tracker;
  Chain chain,otherChain;
  Surface bb,depth,child,child2,foreign;
  Owned owned;
  std::unordered_map<uint32_t,Chain*> chains;
  std::unordered_map<uint32_t,Surface*> surfaces;
  std::array<s1_m105_current_implicit::Link,3> links{};
  F(){
    chains[71]=&chain;
    surfaces[81]=&bb;surfaces[82]=&depth;
    owned.adopt(71,&chain);owned.adopt(81,&bb);owned.adopt(82,&depth);
    using s1_m105_current_implicit::Kind;
    links={{{71,Kind::Chain,reinterpret_cast<uintptr_t>(&chain)},
            {81,Kind::Backbuffer,reinterpret_cast<uintptr_t>(&bb)},
            {82,Kind::Depth,reinterpret_cast<uintptr_t>(&depth)}}};
  }
  void arm(){assert(tracker.armAfterRealOldDrain(7,100,true));}
  void backend(){assert(tracker.onActualBackendSuccess(7));}
  void childOne(uint32_t uid=110,uint32_t parent=71){
    assert(tracker.onOriginalGetBackBufferAdopt(
      7,90,parent,reinterpret_cast<uintptr_t>(&child),uid));
    surfaces[90]=&child;owned.adopt(90,&child,parent);
  }
  Result inspect(uint32_t uid=120,uint32_t source=7)const{
    return tracker.inspectCandidate(source,uid,links,chains,surfaces,owned);
  }
  void zeroReleases()const {
    assert(!chain.releases && !bb.releases && !depth.releases &&
           !child.releases && !child2.releases);
  }
};
int main(){
  {F f;f.arm();f.backend();f.childOne();
   assert(f.inspect()==Result::CandidateOnly);
   assert(s1_m105_current_implicit::verify(f.links,f.chains,f.surfaces,f.owned)==
     s1_m105_current_implicit::Result::UnexpectedOwnedCount);
   f.zeroReleases();}
  {F f;assert(f.inspect()==Result::OldDrainNotCertified);}
  {F f;f.arm();assert(f.inspect()==Result::BackendNotCertified);}
  {F f;f.arm();f.backend();assert(f.inspect()==Result::MissingOriginalWitness);}
  {F f;assert(!f.tracker.armAfterRealOldDrain(7,100,false));
   assert(f.inspect()==Result::Poisoned);}
  {F f;f.arm();assert(!f.tracker.armAfterRealOldDrain(7,101,true));}
  {F f;f.arm();assert(!f.tracker.onActualBackendSuccess(8));}
  {F f;f.arm();f.backend();f.childOne();
   assert(f.inspect(120,8)==Result::OldDrainNotCertified);}
  {F f;f.arm();f.backend();f.childOne(110,99);
   assert(f.inspect()==Result::WrongChild);}
  {F f;f.arm();f.backend();f.childOne();
   assert(f.inspect(110)==Result::WrongChild);}
  {F f;f.arm();f.backend();f.childOne();
   assert(f.inspect(100)==Result::OldDrainNotCertified);}
  {F f;f.arm();f.backend();f.childOne();
   f.surfaces[90]=&f.foreign;assert(f.inspect()==Result::WrongChild);}
  {F f;f.arm();f.backend();f.childOne();
   f.owned.refs[90].parent=99;assert(f.inspect()==Result::UnexpectedOwnedEntry);}
  {F f;f.arm();f.backend();f.childOne();
   f.owned.refs[90].object=&f.foreign;assert(f.inspect()==Result::UnexpectedOwnedEntry);}
  {F f;f.arm();f.backend();f.childOne();
   f.owned.refs.erase(90);assert(f.inspect()==Result::UnexpectedOwnedEntry);}
  {F f;f.arm();f.backend();f.childOne();
   f.owned.adopt(91,&f.child2,71);f.surfaces[91]=&f.child2;
   assert(f.inspect()==Result::UnexpectedOwnedEntry);}
  {F f;f.arm();f.backend();f.childOne();
   f.owned.adopt(91,&f.child2);f.surfaces[91]=&f.child2;
   assert(f.inspect()==Result::UnexpectedOwnedEntry);}
  {F f;f.arm();f.backend();f.childOne();
   f.chains.erase(71);assert(f.inspect()==Result::RootMapOrOwnedMismatch);}
  {F f;f.arm();f.backend();f.childOne();
   f.owned.refs[82].parent=71;assert(f.inspect()==Result::RootMapOrOwnedMismatch);}
  {F f;f.arm();f.backend();f.childOne();
   f.links[2].handle=81;assert(f.inspect()==Result::BadRootShape);}
  {F f;f.arm();f.backend();f.childOne();
   f.links[2].kind=static_cast<s1_m105_current_implicit::Kind>(255);
   assert(f.inspect()==Result::BadRootShape);}
  {F f;f.arm();f.backend();f.childOne();
   f.tracker.onOriginalOwnedRelease(90);
   assert(f.inspect()==Result::Poisoned);}
  {F f;f.arm();f.backend();f.childOne();
   assert(!f.tracker.onOriginalGetBackBufferAdopt(7,90,71,
     reinterpret_cast<uintptr_t>(&f.child),111));
   assert(f.inspect()==Result::Poisoned);}
  {F f;f.arm();f.backend();
   assert(!f.tracker.onOriginalGetBackBufferAdopt(7,90,71,
     reinterpret_cast<uintptr_t>(&f.child),100));}
  {F f;f.arm();f.backend();
   assert(!f.tracker.onOriginalGetBackBufferAdopt(8,90,71,
     reinterpret_cast<uintptr_t>(&f.child),110));}
  {F f;f.arm();f.backend();f.childOne();
   assert(f.tracker.onOriginalGetBackBufferAdopt(7,91,71,
     reinterpret_cast<uintptr_t>(&f.child2),111));
   f.surfaces[91]=&f.child2;f.owned.adopt(91,&f.child2,71);
   assert(f.inspect()==Result::CandidateOnly);f.zeroReleases();}
  {F f;f.arm();f.backend();f.childOne();
   assert(!f.tracker.onOriginalGetBackBufferAdopt(7,91,71,
     reinterpret_cast<uintptr_t>(&f.child2),109));}
  std::puts("S1_M105_POSTRESET_CHILD_PROVENANCE_NATIVE_PASS cases=27 gate_override=0 no_com=1 no_game=1");
}
