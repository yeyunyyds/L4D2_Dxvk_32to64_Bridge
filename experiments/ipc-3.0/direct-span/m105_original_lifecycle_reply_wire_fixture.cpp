// SPDX-License-Identifier: MIT
#include "m105_original_lifecycle_reply_wire.h"
#include <cstdio>
#include <stdexcept>
using namespace ldb_m100;
using namespace ldb_m101_callsite;
using namespace ldb_m105_source;
using namespace ldb_m105_host_lifecycle;
using namespace ldb_m105_lifecycle_wire;
static void ck(bool b,const char* s){if(!b)throw std::runtime_error(s);}
int main() {
 try {
  const ldb_m105::DeviceKey host{0x1122334455667788ULL,1,4,0xc001};
  const TrustedIdentity source{host.sessionNonce,99,host.streamId,host.deviceEpoch,true};
  Receipts<3> receipts;
  ck(receipts.start(source),"start source scope");
  const ResourceToken vb{301,6,4,uint16_t(Kind::VertexBuffer),0};
  const Receipt created{host,101,32,40,vb,Event::Created};
  Wire wire{};
  ck(encode(created,&wire),"host encodes authenticated create");
  ck(wire.bytes==64 && sizeof(wire)==64,"wire ABI 64");
  ck(!applyAuthenticated(receipts,source,&wire,sizeof(wire),32,40,false),
     "no original reply authentication");
  ck(!applyAuthenticated(receipts,source,&wire,sizeof(wire),33,40,true),
     "wrong original uid fails");
  ck(!applyAuthenticated(receipts,source,&wire,sizeof(wire),32,41,true),
     "wrong ordinal fails");
  auto bad=wire;bad.sessionNonce++;
  ck(!applyAuthenticated(receipts,source,&bad,sizeof(bad),32,40,true),
     "forged session rejected");
  bad=wire;bad.token.generation=0;
  ck(!applyAuthenticated(receipts,source,&bad,sizeof(bad),32,40,true),
     "zero generation rejected");
  bad=wire;bad.event=9;
  ck(!applyAuthenticated(receipts,source,&bad,sizeof(bad),32,40,true),
     "unsupported event rejected");
  ResourceToken got{};
  ck(!receipts.lookup(source,101,Kind::VertexBuffer,&got),
     "rejected receipts cannot become visible");
  ck(applyAuthenticated(receipts,source,&wire,sizeof(wire),32,40,true),
     "authenticated Host create makes source token visible");
  ck(receipts.lookup(source,101,Kind::VertexBuffer,&got)&&got.slot==301,
     "original Host-issued slot preserved");
  ck(receipts.beginRetire(source,101,vb),
     "source Destroy fences before original command");
  ck(!receipts.lookup(source,101,Kind::VertexBuffer,&got),
     "pre-reply retire invisible");
  const Receipt retire{host,101,42,43,vb,Event::Retired};
  ck(encode(retire,&wire),"Host retire encoding");
  ck(!applyAuthenticated(receipts,source,&wire,sizeof(wire)-1,42,43,true),
     "truncated reply rejected");
  ck(applyAuthenticated(receipts,source,&wire,sizeof(wire),42,43,true),
     "Host retire authenticated reply");
  const ResourceToken newvb{301,7,4,uint16_t(Kind::VertexBuffer),0};
  const Receipt newcreate{host,101,44,45,newvb,Event::Created};
  ck(encode(newcreate,&wire) &&
     applyAuthenticated(receipts,source,&wire,sizeof(wire),44,45,true),
     "same source ID only new Host generation after confirmed retire");
  ck(receipts.lookup(source,101,Kind::VertexBuffer,&got) &&
     got.generation==7,"fresh generation");
  std::puts("M105_LIFECYCLE_CONTROL_REPLY_PASS wire64=1 old_queue_auth=1 uid=1 generation=1 retire_fence=1");
  return 0;
 }catch(const std::exception& e) {
  std::fprintf(stderr,"M105_LIFECYCLE_CONTROL_REPLY_FAIL %s\n",e.what());return 1;
 }
}
