// SPDX-License-Identifier: MIT
#include "m125_writer.h"
#include <cassert>
#include <vector>
int main(){
  LdbLease120 lease;
  std::mutex normal;
  unsigned uid=0;
  lease.grant<false>(true);
  auto produce=[&]{
    for(unsigned i=0;i<20000;++i){
      std::lock_guard<std::mutex> guard(normal);
      assert(lease.lockedReady && !LdbLease120::span125);
      ++uid;
      if(!(i%29)){
        lease.revoke();
        assert(!lease.lockedReady);
        lease.grant<false>(false);
      }
    }
  };
  std::thread a(produce),b(produce);
  a.join();b.join();
  assert(uid==40000);
  lease.revoke();
  lease.grant<true>(false);
  assert(!LdbLease120::span125);
  lease.grant<true>(true);
  assert(LdbLease120::span125==&lease && !lease.lockedReady);
  std::thread other([]{assert(!LdbLease120::span125);});
  other.join();
  lease.revoke();
  assert(!LdbLease120::span125);
}
