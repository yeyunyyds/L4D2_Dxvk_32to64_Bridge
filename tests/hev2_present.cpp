// SPDX-License-Identifier: MIT
#include "hev2_route.h"
#include <cassert>
static unsigned mode;
static uint64_t last;
static void plugin(const LDBPresentCallV2* c) {
  assert(c->presentId > last && c->deviceId == 1 && c->commandUid == 42);
  last = c->presentId;
  if (mode == 0) return;
  if (mode == 1) throw 1;
  assert(c->presentOnce(c->context) == -5);
  if (mode == 2) throw 2;
  assert(c->presentOnce(c->context) == -5);
}
static int32_t batch(uint32_t n, void* ctx, int32_t (*present)(void*)) {
  assert(n==3);
  return present(ctx);
}
static void request(const LDBPresentCallV2* c) {
  assert(c->repeatFrame);
  assert(c->repeatFrame(c->context,5)==-2147024809);
  assert(c->repeatFrame(c->context,3)==17);
  assert(c->presentOnce(c->context)==17);
  assert(c->repeatFrame(c->context,2)==17);
}
int main() {
  for (mode=0; mode!=6; ++mode) {
    unsigned calls=0, faults=0;
    auto hr=ldb_host::routePresent(mode==4?nullptr:plugin,mode==5?0:1,42,&calls,
      mode%2?&calls:nullptr,0,[&]{++calls; return -5;},[&]{++faults;});
    assert(hr == -5 && calls == 1 && faults == (mode==1 || mode==2));
  }
  assert(last==4);
  unsigned count=0;
  assert(ldb_host::routePresent(request,1,42,&count,nullptr,0,
    [&]{++count;return 17;},[]{assert(false);},batch)==17);
  assert(count==1);
}
