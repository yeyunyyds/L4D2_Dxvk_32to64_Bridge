// SPDX-License-Identifier: MIT
// M105 original S2 M101 genuine direct writer -> final shared-format sample.
// Offline test export only. This writer does NOT allocate original PSCS credit.
#include "m101_direct_writer.h"
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
using namespace ldb_m100;
struct FloatOne { FloatRange registers; float v[4]; };
static_assert(sizeof(FloatOne)==20,"M100 real x86 FloatRange ABI");
int main(int argc,char** argv) {
  if(argc!=2)return 2;
  std::array<uint8_t,4096> shared{};
  ldb_m101::Grant g{};
  g.mappedBytes=shared.data();g.capacity=4096;
  g.sessionNonce=0xa1a2a3a4a5a6a7a8ULL;
  g.streamId=1;g.deviceEpoch=2;
  g.firstSequence=1000;g.blockSequence=42;
  g.leaseId=0x1122334455667788ULL;
  g.capabilities=SupportedCapabilities;
  ldb_m101::Writer w;
  const BindVB vb{{7,3,2,uint16_t(Kind::VertexBuffer),0},0,0,32};
  const BindIB ib{{8,2,2,uint16_t(Kind::IndexBuffer),0}};
  const BindTexture texture{{9,5,2,uint16_t(Kind::Texture2D),0},0};
  const FloatOne vs{{3,1},{1,2,3,4}};
  const FloatOne ps{{5,1},{.5f,.25f,0,1}};
  const DrawIndexed draw{4,0,0,3,0,1};
  if(!w.begin(g) || !w.append(Opcode::BindVB,500,&vb,sizeof(vb)) ||
     !w.append(Opcode::BindIB,501,&ib,sizeof(ib)) ||
     !w.append(Opcode::BindTexture,502,&texture,sizeof(texture)) ||
     !w.append(Opcode::SetVSFloat,503,&vs,sizeof(vs)) ||
     !w.append(Opcode::SetPSFloat,504,&ps,sizeof(ps)) ||
     !w.append(Opcode::DrawIndexed,505,&draw,sizeof(draw)))return 3;
  uint32_t bytes=0;
  if(!w.seal(&bytes)||bytes!=304 || w.recordCount()!=6)return 4;
  BlockHeader h{};std::memcpy(&h,shared.data(),sizeof(h));
  if(!envelope(shared.data(),304,h,4096,7))return 5;
  DecodedBatch decoded{};
  if(decodeOnce(shared.data(),304,h,decoded)!=Delivery::Accepted)return 6;
  if(!w.publish([](const ldb_m101::Grant&,uint32_t committed){
                  return committed==304;},bytes))return 7;
  FILE* f=nullptr;
#ifdef _MSC_VER
  if(fopen_s(&f,argv[1],"wb")!=0 || !f)return 8;
#else
  f=std::fopen(argv[1],"wb");if(!f)return 8;
#endif
  auto written=std::fwrite(shared.data(),1,bytes,f);
  if(std::fclose(f)!=0 || written!=bytes)return 9;
  const auto& c=w.counters();
  if(c.fnvInputBytes!=224 || c.payloadRescanBytes!=0 ||
     c.payloadWritten!=224 || c.committedBytes!=304 ||
     c.publishCalls!=1 || !w.published())return 10;
  std::puts("M105_ORIGINAL_M101_DIRECT_FINAL_SPAN_PASS"
            " bytes=304 records=6 fnv_read=224 rescan=0 publish=1");
  return 0;
}
