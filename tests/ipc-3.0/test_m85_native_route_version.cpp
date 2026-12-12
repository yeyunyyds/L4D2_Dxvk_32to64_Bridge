// SPDX-License-Identifier: MIT
// Test only the bounded aggregation contract; real receiver selection is CI.
#include "../../experiments/ipc-3.0/core/m85_native_route_version.h"
#include <cassert>
#include <iostream>
int main(){
  using namespace ldb_m85;
  Recorder r;
  for(int i=0;i<4;++i){
    r.accepted(Version::TextureV4,false);
    r.accepted(Version::TextureV4,true);
  }
  assert(r.count(false,Version::TextureV4)==4);
  assert(r.count(true,Version::TextureV4)==4);
  assert(r.count(false,Version::ShaderV5)==0);
  assert(r.count(false,Version::ResourceV3)==0);
  const auto s=r.json("test",42);
  assert(s.find("\"v4_pre\":4")!=std::string::npos);
  assert(s.find("\"v5_post\":0")!=std::string::npos);
  std::cout<<"M85_TYPED_NATIVE_VERSION_CPU_TEST_PASS\n";
}
