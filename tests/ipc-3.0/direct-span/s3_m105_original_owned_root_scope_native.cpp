// SPDX-License-Identifier: MIT
// Actual source-extracted LDB SwapchainReferences, plus a source-locked
// read-only scope accessor. COM objects are STAND-INS, no live game/DXVK.
// This is DIAGNOSTIC ONLY: existing S1 hard veto remains unchanged.
#include <array>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <unordered_map>
#include "s1_m105_current_implicit_owned_map_proof.h"

struct IUnknown {
  unsigned releaseCalls=0;
  virtual ~IUnknown()=default;
  virtual void Release() {++releaseCalls;}
};
struct OtherBase {virtual ~OtherBase()=default; unsigned marker=8;};
struct Chain:OtherBase,IUnknown{};
struct Surface:OtherBase,IUnknown{};
#include "s3_original_owned_root_scope_fixture.h"

namespace S=s1_m105_current_implicit;
using S::Kind;
using S::Link;
using S::Result;
static void need(bool p,const char* msg) {
  if(!p)throw std::runtime_error(msg);
}

struct Fixture {
  Chain chain;
  Surface bb,depth,otherRoot,otherChild;
  SwapchainReferences owned;
  std::unordered_map<uint32_t,Chain*> chains;
  std::unordered_map<uint32_t,Surface*> surfaces;
  std::array<Link,3> links{};
  Fixture() {
    chains.emplace(71,&chain);
    surfaces.emplace(81,&bb);
    surfaces.emplace(82,&depth);
    owned.adopt(71,&chain);
    owned.adopt(81,&bb);
    owned.adopt(82,&depth);
    links={{{71,Kind::Chain,reinterpret_cast<uintptr_t>(&chain)},
            {81,Kind::Backbuffer,reinterpret_cast<uintptr_t>(&bb)},
            {82,Kind::Depth,reinterpret_cast<uintptr_t>(&depth)}}};
  }
  auto count() const noexcept {
    return owned.m105S3RootFootprint(71,81,82);
  }
  auto check() const {return S::verify(links,chains,surfaces,owned);}
  unsigned releaseCalls() const noexcept {
    return chain.releaseCalls+bb.releaseCalls+depth.releaseCalls+
           otherRoot.releaseCalls+otherChild.releaseCalls;
  }
};

int main() {
 try {
  {Fixture f;
   const auto before=f.releaseCalls();
   const auto c=f.count();
   need(c.total==3 && c.ownerZero==3 && c.ownerTagged==0 &&
        c.candidatePresent==3 && c.candidateOwnerZero==3 &&
        c.candidateOwnerTagged==0 && c.extraOwnerZero==0 &&
        c.extraOwnerTagged==0,
        "exact three original implicit Host roots classify perfectly");
   need(f.check()==Result::Matched && f.releaseCalls()==before,
        "existing original S1 owned-root hard verifier still matches");
  }
  {Fixture f;
   // The REAL LDB SwapChain9::GetBackBuffer path calls adopt(surface, p, chain)
   // with a nonzero owner, independent from the three implicit roots.
   f.owned.adopt(101,&f.otherChild,71);
   const auto before=f.releaseCalls();
   const auto c=f.count();
   need(c.total==4 && c.ownerZero==3 && c.ownerTagged==1 &&
        c.candidatePresent==3 && c.candidateOwnerZero==3 &&
        c.extraOwnerZero==0 && c.extraOwnerTagged==1,
        "extra chain-owned child is NOT a fourth implicit root");
   need(f.check()==Result::UnexpectedOwnedCount &&
        f.releaseCalls()==before,
        "global 4 !=3 is a conservative S1 refusal despite 3 matching roots");
  }
  {Fixture f;
   // The real CreateAdditionalSwapChain path can also adopt owner=0.
   f.owned.adopt(102,&f.otherRoot);
   const auto before=f.releaseCalls();
   const auto c=f.count();
   need(c.total==4 && c.ownerZero==4 && c.ownerTagged==0 &&
        c.candidateOwnerZero==3 && c.extraOwnerZero==1 &&
        c.extraOwnerTagged==0,
        "independent extra owner-zero root classified separately");
   need(f.check()==Result::UnexpectedOwnedCount &&
        f.releaseCalls()==before,
        "extra root is not permission to bypass global conservative veto");
  }
  {Fixture f;
   // Global count equal to 3 cannot certify all three wanted roots.
   need(f.owned.release(81),"remove actual target backbuffer owner");
   f.owned.adopt(102,&f.otherRoot);
   const auto before=f.releaseCalls();
   const auto c=f.count();
   need(c.total==3 && c.ownerZero==3 && c.candidatePresent==2 &&
        c.candidateOwnerZero==2 && c.extraOwnerZero==1,
        "global count==3 masks one missing candidate and one foreign root");
   need(f.check()==Result::MissingOrWrongOwnedReference &&
        f.releaseCalls()==before,
        "existing S1 hard verifier rejects wrong handle despite total three");
  }
  {Fixture f;
   // Same map identity, but the candidate's original owned entry is now a
   // nonzero-parent reference. Not a root and must never be promoted.
   f.owned.adopt(81,&f.bb,71);
   const auto before=f.releaseCalls();
   const auto c=f.count();
   need(c.total==3 && c.ownerZero==2 && c.ownerTagged==1 &&
        c.candidatePresent==3 && c.candidateOwnerZero==2 &&
        c.candidateOwnerTagged==1 && !c.extraOwnerZero &&
        !c.extraOwnerTagged,
        "candidate present is not necessarily owner-zero root reference");
   need(f.check()==Result::MissingOrWrongOwnedReference &&
        f.releaseCalls()==before,
        "existing hard veto continues to deny a parent-owned candidate");
  }
  {Fixture f;
   f.owned.adopt(102,&f.otherRoot);
   f.owned.adopt(103,&f.otherChild,71);
   const auto before=f.releaseCalls();
   const auto c=f.count();
   need(c.total==5 && c.ownerZero==4 && c.ownerTagged==1 &&
        c.candidateOwnerZero==3 && c.extraOwnerZero==1 &&
        c.extraOwnerTagged==1 && f.releaseCalls()==before,
        "extra owner-zero roots and child-owned entries counted separately");
   need(f.check()==Result::UnexpectedOwnedCount,
        "unaccounted mixed extra refs still fail the original S1 gate");
  }
  {Fixture f;
   f.chains[71]=nullptr;
   const auto before=f.releaseCalls();
   const auto c=f.count();
   need(c.total==3 && c.candidateOwnerZero==3 &&
        f.check()==Result::MissingMap && f.releaseCalls()==before,
        "footprint does NOT claim map/COM identity correctness");
  }
  std::puts("S3_M105_REAL_ORIGINAL_OWNER_SCOPE_DIAGNOSTIC_NATIVE_PASS"
    " real_source_extracted_host_class=1"
    " global_owned_total_not_equal_to_three_roots=1"
    " extra_root_vs_child_separated=1"
    " missing_candidate_at_global_three_rejected=1"
    " candidate_parent_owned_rejected=1"
    " zero_diagnostic_com_calls=1 no_gate_change=1"
    " actual_game_result5_cause_unknown=1");
 } catch(const std::exception& e) {
  std::fprintf(stderr,"S3_M105_REAL_OWNER_SCOPE_DIAGNOSTIC_NATIVE_FAIL %s\n",
               e.what());
  return 1;
 }
 return 0;
}
