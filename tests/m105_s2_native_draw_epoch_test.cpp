// SPDX-License-Identifier: MIT
#include "m105_s2_native_draw_epoch.h"
#include <cassert>
using namespace ldb_m105_s2;
int main(){
  NativeDrawEpoch n;
  NativeDrawCut c;
  PublishedKey a{1,2,3,1}, b{5,2,3,2};
  n.note(2,1,true,true); // outside authenticated window
  assert(n.begin(a,2));
  n.note(99,3,true,true); // unrelated device
  n.note(2,4,true,true);
  n.note(2,7,false,true);
  assert(n.close(a,8,c) && c.valid && c.indexed==1 && c.nonindexed==1 && c.firstUid==4 && c.lastUid==7);
  n.note(2,9,false,true); // Reset gap, not attributed
  assert(n.begin(b,10));
  assert(n.close(b,10,c) && c.indexed==0 && c.nonindexed==0);
  NativeDrawEpoch bad;
  assert(bad.begin(a,2));
  bad.note(2,3,true,false);
  assert(!bad.close(a,4,c));
  NativeDrawEpoch duplicate;
  assert(duplicate.begin(a,2));
  duplicate.note(2,3,true,true);duplicate.note(2,3,false,true);
  assert(!duplicate.close(a,4,c));
  NativeDrawEpoch wrong;
  assert(wrong.begin(a,2));
  assert(!wrong.close(b,4,c));
  NativeDrawEpoch reuse;
  assert(reuse.begin(a,2));assert(reuse.close(a,4,c));
  assert(!reuse.begin(a,5));
  NativeDrawEpoch cut;
  assert(cut.begin(a,2));cut.note(2,3,true,true);
  assert(!cut.close(a,3,c));
}
