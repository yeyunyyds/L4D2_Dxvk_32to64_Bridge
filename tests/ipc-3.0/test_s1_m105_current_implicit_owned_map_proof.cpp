// SPDX-License-Identifier: MIT
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <unordered_map>
#include "../../experiments/ipc-3.0/direct-span/s1_m105_current_implicit_owned_map_proof.h"
// Test-only IUnknown stand-in, intentionally with a potentially adjusted
// base address. The owned-map implementation below is extracted verbatim
// from the pinned actual LDB patch plus the read-only accessors.
struct IUnknown {
  unsigned releases=0;
  virtual ~IUnknown()=default;
  virtual void Release(){++releases;}
};
struct OtherBase {virtual ~OtherBase()=default; unsigned marker=1;};
struct Chain: OtherBase,IUnknown {};
struct Surface: OtherBase,IUnknown {};
#include "s1_actual_owned_map_fixture.h"
using namespace s1_m105_current_implicit;
static void require(bool ok,const char* msg) {
  if(!ok){std::fprintf(stderr,"owned map proof failure: %s\n",msg);std::abort();}
}
struct Fixture {
  Chain chain,otherChain;
  Surface bb,depth,other;
  SwapchainReferences owned;
  std::unordered_map<uint32_t,Chain*> chains;
  std::unordered_map<uint32_t,Surface*> surfaces;
  std::array<Link,3> links;
  Fixture() {
    chains.emplace(71,&chain);surfaces.emplace(81,&bb);surfaces.emplace(82,&depth);
    owned.adopt(71,&chain);owned.adopt(81,&bb);owned.adopt(82,&depth);
    links={{{71,Kind::Chain,reinterpret_cast<uintptr_t>(&chain)},
            {81,Kind::Backbuffer,reinterpret_cast<uintptr_t>(&bb)},
            {82,Kind::Depth,reinterpret_cast<uintptr_t>(&depth)}}};
  }
  Result check() const {return verify(links,chains,surfaces,owned);}
  void releaseCount(unsigned total) const {
    require(chain.releases+otherChain.releases+bb.releases+depth.releases+
            other.releases==total,"verification cannot invoke Release");
  }
};
int main(){
  {Fixture f;require(f.check()==Result::Matched,"three exact root refs");f.releaseCount(0);}
  {Fixture f;f.chains.erase(71);require(f.check()==Result::MissingMap,"chain missing");f.releaseCount(0);}
  {Fixture f;f.surfaces[81]=nullptr;require(f.check()==Result::MissingMap,"null surface");}
  {Fixture f;f.chains[71]=&f.otherChain;require(f.check()==Result::MapIdentityChanged,"chain remapped");}
  {Fixture f;f.surfaces[82]=&f.other;require(f.check()==Result::MapIdentityChanged,"depth remapped");}
  {Fixture f;f.owned.release(81);require(f.check()==Result::UnexpectedOwnedCount,"adopted ref absent");f.releaseCount(1);}
  {Fixture f;f.owned.adopt(81,&f.other);require(f.check()==Result::MissingOrWrongOwnedReference,"map old but owned changed");f.releaseCount(1);}
  {Fixture f;f.owned.adopt(81,&f.bb,71);require(f.check()==Result::MissingOrWrongOwnedReference,"child owner not root");f.releaseCount(1);}
  {Fixture f;f.owned.adopt(99,&f.other);require(f.check()==Result::UnexpectedOwnedCount,"unexpected fourth owned ref");f.releaseCount(0);}
  {Fixture f;f.owned.release(81);f.owned.adopt(99,&f.other);require(f.check()==Result::MissingOrWrongOwnedReference,"equal count wrong key");f.releaseCount(1);}
  {Fixture f;f.links[1].kind=Kind::Chain;require(f.check()==Result::BadShape,"duplicate kind");}
  {Fixture f;f.links[2].handle=81;require(f.check()==Result::BadShape,"duplicate handle");}
  {Fixture f;f.links[2].borrowedInterface=f.links[1].borrowedInterface;require(f.check()==Result::BadShape,"duplicate interface");}
  {Fixture f;f.links[0].borrowedInterface=0;require(f.check()==Result::BadShape,"no witness");}
  {Fixture f;f.links[0].kind=static_cast<Kind>(255);require(f.check()==Result::BadShape,"invalid kind");}
  {Fixture f;f.owned.adopt(81,&f.other);f.surfaces[81]=&f.other;require(f.check()==Result::MapIdentityChanged,"both maps agree on replacement but Link witness differs");}
  std::puts("S1_M105_CURRENT_IMPLICIT_OWNED_MAP_PROOF_PASS cases=16 actual_class=1 real_com=0 real_offer=0 game=0");
}
