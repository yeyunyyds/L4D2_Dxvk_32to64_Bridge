// SPDX-License-Identifier: MIT
#include "c45_native_prefix.h"
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <vector>
using namespace ldb_c45;
static void check(bool yes,const char* why) {if(!yes)throw std::runtime_error(why);}
static void append(std::vector<uint8_t>& raw,uint16_t op,uint16_t lane,uint32_t uid,
                   uint32_t id,uint32_t words) {
  ldb_c44::NativeHeader h{op,lane,uid,id,words*4u};
  const auto* p=reinterpret_cast<const uint8_t*>(&h);
  raw.insert(raw.end(),p,p+sizeof(h));
  for(uint32_t i=0;i<words;++i){
    uint32_t v=uid+i;const auto* word=reinterpret_cast<const uint8_t*>(&v);
    raw.insert(raw.end(),word,word+4);
  }
}
int main(){
  try {
    std::vector<uint8_t> v;
    append(v,105,4,10,42,2);
    append(v,117,4,11,42,3);
    const auto validBytes=v.size();
    append(v,130,4,12,42,6);
    append(v,105,4,13,42,2);
    BorrowedPrefix p{};
    auto result=scanSetters(v.data(),static_cast<uint32_t>(v.size()),4,128,p);
    check(result==Scan::Ready && p.records==2 &&
          p.bytes==validBytes && p.address==v.data() &&
          p.firstUid==10 && p.lastUid==11 && p.object==42,
          "borrowed original prefix / unsupported native draw barrier");
    check(scanSetters(v.data(),static_cast<uint32_t>(v.size()),4,1,p)==Scan::Ready &&
          p.records==1,"bounded group cap");
    check(scanSetters(v.data()+validBytes,static_cast<uint32_t>(v.size()-validBytes),2,128,p)
             ==Scan::NoCandidate && !p.address,
          "other native opcode retained by original reader");
    std::vector<uint8_t> zeroUid;
    append(zeroUid,105,4,0,42,2);
    check(scanSetters(zeroUid.data(),static_cast<uint32_t>(zeroUid.size()),1,128,p)
             ==Scan::Ready && p.firstUid==0 && p.lastUid==0,
          "zero is a valid Bridge UID");
    std::vector<uint8_t> cross;
    append(cross,105,4,10,42,2);
    append(cross,105,4,11,43,2);
    check(scanSetters(cross.data(),static_cast<uint32_t>(cross.size()),2,128,p)
             ==Scan::Ready && p.records==1,
          "no mixed device batch");
    std::vector<uint8_t> mixed;
    append(mixed,105,4,10,42,2);
    append(mixed,105,3,11,42,2);
    check(scanSetters(mixed.data(),static_cast<uint32_t>(mixed.size()),2,128,p)
             ==Scan::Ready && p.records==1,
          "Generic lane barrier");
    mixed.assign(v.begin(),v.begin()+validBytes-1);
    check(scanSetters(mixed.data(),static_cast<uint32_t>(mixed.size()),2,128,p)
             ==Scan::Malformed,"truncated second record fails closed");
    std::puts("C45_HOST_BORROWED_PREFIX_PASS");
    return 0;
  } catch(const std::exception& ex) {
    std::fprintf(stderr,"C45 prefix failure: %s\n",ex.what());
    return 1;
  }
}
