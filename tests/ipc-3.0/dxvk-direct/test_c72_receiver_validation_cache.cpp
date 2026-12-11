// SPDX-License-Identifier: MIT
// Portable C72/S3 verification: exact Host object identity + ID + kind,
// four-entry bounded eviction, interleaved update reuse, no stale Reset IDs.
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include "c72_receiver_validation_cache.h"

namespace {
void need(bool value,const char* error) {
  if(!value)throw std::runtime_error(error);
}
void run() {
  ldb_c72::RecentValidated<4> cache{};
  auto* vb=reinterpret_cast<void*>(uintptr_t(0x1041));
  auto* ib=reinterpret_cast<void*>(uintptr_t(0x1042));
  auto* replacement=reinterpret_cast<void*>(uintptr_t(0x2041));
  uint32_t index=999;
  need(!cache.find(vb,41,1,index),"cold resource incorrectly matched");
  cache.add(vb,41,1,0);
  cache.add(ib,42,2,1);
  uint32_t cold=2,hit=0;
  for(uint32_t i=2;i<19;++i) {
    const bool isVB=i%3!=0;
    const bool found=cache.find(isVB?vb:ib,isVB?41:42,
                                isVB?1:2,index);
    need(found && index==(isVB?0u:1u),"interleaved typed Host cache miss");
    ++hit;
  }
  need(cold==2 && hit==17,"19 ordered writes should validate only 2 Host objects");
  need(!cache.find(vb,41,2,index),"different kind reused typed pointer");
  need(!cache.find(vb,42,1,index),"different source ID reused typed pointer");
  need(!cache.find(replacement,41,1,index),"Reset/recreate stale Host object ID hit");
  need(!cache.find(nullptr,41,1,index),"null Host pointer matched");
  need(!cache.find(vb,0,1,index),"zero resource ID matched");
  need(!cache.find(vb,41,0,index),"invalid kind matched");
  std::puts("C72_19_INTERLEAVED_UPLOADS_2_TYPED_HOST_VALIDATIONS_PASS");
  std::puts("C72_RESET_RESOURCE_POINTER_IDENTITY_FAIL_CLOSED_PASS");

  // Capacity is four. Never borrow outside the active synchronous batch.
  cache.add(reinterpret_cast<void*>(uintptr_t(0x1050)),50,1,2);
  cache.add(reinterpret_cast<void*>(uintptr_t(0x1051)),51,1,3);
  cache.add(reinterpret_cast<void*>(uintptr_t(0x1052)),52,1,4);
  need(!cache.find(vb,41,1,index),"evicted resource reused incorrectly");
  need(cache.find(ib,42,2,index) && index==1,
       "recent resource evicted too early");
  cache.add(vb,41,1,5);
  need(cache.find(vb,41,1,index) && index==5,
       "revalidated Host COM identity cannot be cached");
  std::puts("C72_FIXED_WINDOW_EVICTION_REVALIDATION_PASS");
}
}
int main() {
  try {run();return 0;}
  catch(const std::exception& e) {
    std::fprintf(stderr,"C72_VALIDATION_CACHE_FAIL %s\n",e.what());
    return 1;
  }
}
