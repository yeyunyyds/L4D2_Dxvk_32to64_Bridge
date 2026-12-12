// SPDX-License-Identifier: MIT
// M78 pure A/B/C contract: no Windows, no game. Source decisions only.
#include <cassert>
#include <cstdio>
#include "m78_profile_logic.h"
int main() {
  using namespace ldb_m78;
  assert(parse("")==Profile::Legacy);
  assert(parse("A")==Profile::A);
  assert(parse("B")==Profile::B);
  assert(parse("C")==Profile::C);
  for(const auto& s:{"invalid","a","D"," A","B "})
    assert(parse(s)==Profile::Invalid);
  const char* flags[]={
    "LDB_C51_DXVK_RESOURCES","LDB_C63_BUFFER_UPLOAD_V5",
    "LDB_M74_TEXTURE_V4","LDB_M75_SUMMARY"};
  for(const auto p:{Profile::A,Profile::B,Profile::C}) {
    for(unsigned i=0;i<4;++i) {
      bool got=false;
      assert(controlled(p,flags[i],got));
      const bool expect=(i==0)?(p!=Profile::A):
        (i==1)?true:(i==2)?(p==Profile::C):true;
      assert(got==expect);
    }
  }
  for(const auto p:{Profile::Legacy,Profile::Invalid}) {
    for(const auto key:flags) {
      bool got=true;
      assert(controlled(p,key,got)==(p==Profile::Invalid));
      if(p==Profile::Invalid)assert(!got);
    }
  }
  bool other=true;
  assert(!controlled(Profile::C,"LDB_DIAGNOSTIC_UNRELATED",other));
  assert(other);
  std::puts("M78_CONFIG_AB_C_EXACT_SOURCE_ROUTE_AND_LEGACY_ENV_PARITY_PASS");
}
