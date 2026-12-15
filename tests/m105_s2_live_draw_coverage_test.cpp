// SPDX-License-Identifier: MIT
#include "m105_s2_live_draw_coverage.h"
#include <cassert>
using namespace ldb_m105_s2;
int main() {
  NativeDrawEpoch n; WriterEpochPublications t; PublishedWindow p;
  NativeDrawCut c; PublishedKey a{1,2,3,1},b{5,2,3,2};
  assert(!liveDrawCoverage(n,t,0).valid);
  assert(n.begin(a,10));
  assert(n.note(2,10,true,true));
  auto s=liveDrawCoverage(n,t,10);
  assert(s.valid && s.typed.count==0 && s.native.indexed==1);
  assert(t.note(a,11,p)==PublicationNote::Sample);
  assert(n.note(2,12,false,true));
  s=liveDrawCoverage(n,t,12);
  assert(s.valid && s.typed.count==1 && s.native.indexed==1 && s.native.nonindexed==1);
  assert(!liveDrawCoverage(n,t,11).valid);
  assert(t.closeAtVerifiedDrain(a,13,p));
  assert(!liveDrawCoverage(n,t,13).valid);
  assert(n.close(a,13,c));
  assert(n.begin(b,15));
  assert(t.note(b,15,p)==PublicationNote::Sample);
  s=liveDrawCoverage(n,t,15);
  assert(s.valid && s.typed.count==1 && s.native.indexed==0 && s.native.key==b);
  assert(n.note(2,16,false,false));
  assert(!liveDrawCoverage(n,t,16).valid);
  assert(!n.note(2,17,false,true));
  NativeDrawEpoch other; WriterEpochPublications open;
  assert(other.begin(b,30)); assert(open.note(a,20,p)==PublicationNote::Sample);
  assert(!liveDrawCoverage(other,open,30).valid);
  NativeDrawEpoch overlap; WriterEpochPublications duplicate;
  assert(overlap.begin(a,1)); assert(overlap.note(2,1,true,true));
  assert(duplicate.note(a,1,p)==PublicationNote::Sample);
  assert(!liveDrawCoverage(overlap,duplicate,1).valid);
  NativeDrawEpoch sampling; assert(sampling.begin(a,1));
  for(uint32_t i=1;i<=65536;++i) {
    const bool expected=i==1 || i==2 || i==64 || i==1024 || i==16384 || i==65536;
    assert(sampling.note(2,i,true,true)==expected);
  }
}
