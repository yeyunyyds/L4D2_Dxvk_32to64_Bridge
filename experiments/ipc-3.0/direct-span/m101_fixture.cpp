// SPDX-License-Identifier: MIT
// M101 cross-architecture native fixture: compile using MSVC x86 AND x64.
// argv[1] = M100 golden hex file. No game binary is modified.
#include "m101_direct_writer.h"
#ifdef _WIN32
#include "m101_win32_pscs_adapter.h"
#endif
#include <array>
#include <vector>
#include <fstream>
#include <iostream>
#include <iterator>
#include <string>
#include <stdexcept>
#include <cstdlib>
using namespace ldb_m100;
using namespace ldb_m101;
struct F { FloatRange r; float f[4]; };
static std::vector<uint8_t> hex(const char* path) {
  std::ifstream in(path);if(!in)throw std::runtime_error("golden file missing");
  std::string chars((std::istreambuf_iterator<char>(in)),{});
  std::string h;for(char c:chars)if(c!=' '&&c!='\n'&&c!='\r'&&c!='\t')h+=c;
  if(h.size()%2)throw std::runtime_error("odd hex");
  std::vector<uint8_t> bytes;
  for(size_t i=0;i<h.size();i+=2)bytes.push_back(uint8_t(std::stoul(h.substr(i,2),nullptr,16)));
  return bytes;
}
static void require(bool v,const char* message) {
  if(!v)throw std::runtime_error(message);
}
int main(int argc,char** argv) {
  try {
    require(argc==2,"usage: fixture m100-golden.hex");
    std::array<uint8_t,4096> shared{};Writer w;
    Grant g{};
    g.mappedBytes=shared.data();g.capacity=4096;
    g.sessionNonce=0xa1a2a3a4a5a6a7a8ULL;
    g.streamId=1;g.deviceEpoch=2;g.firstSequence=1000;g.blockSequence=42;
    g.leaseId=0x1122334455667788ULL;g.capabilities=SupportedCapabilities;
    require(w.begin(g),"lease");
    const BindVB vb{{7,3,2,uint16_t(Kind::VertexBuffer),0},0,0,32};
    const BindIB ib{{8,2,2,uint16_t(Kind::IndexBuffer),0}};
    const BindTexture tex{{9,5,2,uint16_t(Kind::Texture2D),0},0};
    const F vs{{3,1},{1,2,3,4}},ps{{5,1},{0.5f,0.25f,0,1}};
    const DrawIndexed draw{4,0,0,3,0,1};
    require(w.append(Opcode::BindVB,500,&vb,sizeof(vb)),"VB");
    require(w.append(Opcode::BindIB,501,&ib,sizeof(ib)),"IB");
    require(w.append(Opcode::BindTexture,502,&tex,sizeof(tex)),"Texture");
    require(w.append(Opcode::SetVSFloat,503,&vs,sizeof(vs)),"VS");
    require(w.append(Opcode::SetPSFloat,504,&ps,sizeof(ps)),"PS");
    require(w.append(Opcode::DrawIndexed,505,&draw,sizeof(draw)),"Draw");
    uint32_t total=0;require(w.seal(&total),"seal");
    auto expected=hex(argv[1]);
    require(total==304 && expected.size()==total,"304 byte golden size");
    require(std::memcmp(shared.data(),expected.data(),total)==0,"M100 byte parity");
    BlockHeader h{};std::memcpy(&h,shared.data(),sizeof(h));
    DecodedBatch decoded;
    require(envelope(shared.data(),total,h,g.capacity,SupportedCapabilities),"Host envelope");
    require(decodeOnce(shared.data(),total,h,decoded)==Delivery::Accepted && decoded.count==6,"DXVK preflight");
    unsigned publish=0;
    require(w.publish([&](const Grant&,uint32_t bytes) {++publish;return bytes==total;},total),"publish");
    require(publish==1 && w.counters().publishCalls==1,"one publish");
    require(w.counters().payloadWritten==224 && w.counters().fnvInputBytes==224 &&
            w.counters().payloadRescanBytes==0 && w.counters().copiedFromTemporary==128,
            "cost accounting");
    // Fail closed before effects: no publish on malformed / over-capacity.
    Writer shortLease;Grant s=g;s.capacity=303;
    require(shortLease.begin(s),"small lease");
    require(shortLease.append(Opcode::BindVB,500,&vb,sizeof(vb)),"small first");
    require(!shortLease.append(Opcode::BindIB,500,&ib,sizeof(ib)),"duplicate UID refused");
    require(shortLease.cancel([](const Grant&){return true;}),"cancel");
    Writer wrong;require(wrong.begin(g),"epoch test begin");
    BindVB invalid=vb;invalid.resource.deviceEpoch=3;
    require(!wrong.append(Opcode::BindVB,500,&invalid,sizeof(invalid)),"wrong epoch rejected");
    require(wrong.cancel([](const Grant&){return true;}),"wrong epoch cancel");
    // Ordinals and UIDs are distinct: original filter may create an UID gap.
    Writer gaps;
    require(gaps.begin(g),"noncontiguous UID begin");
    require(gaps.append(Opcode::BindVB,600,&vb,sizeof(vb)),"noncontiguous first");
    require(gaps.append(Opcode::BindIB,602,&ib,sizeof(ib)),"noncontiguous second");
    uint32_t nGap=0;require(gaps.seal(&nGap),"noncontiguous seal");
    BlockHeader gh{};std::memcpy(&gh,shared.data(),sizeof(gh));
    DecodedBatch gd{};
    require(decodeOnce(shared.data(),nGap,gh,gd)==Delivery::Accepted &&
            gd.count==2 && gd.records[0].uid==600 && gd.records[1].uid==602,
            "UID gap preserved without change to original logical count");
    require(gaps.cancel([](const Grant&){return true;}),"noncontiguous cancel");
    Writer over;
    Grant tooLarge=g;tooLarge.capacity=MaxBlockBytes+1;
    require(!over.begin(tooLarge),"M100 capacity bound");
    Writer empty;require(empty.begin(g),"empty begin");
    uint32_t noRecords=0;require(!empty.seal(&noRecords),"empty force publish refused");
    require(empty.cancel([](const Grant&){return true;}),"empty cancel");
    require(!w.cancel([](const Grant&){return true;}),"published cannot refund");
#ifdef _WIN32
    // Real Win32 Interlocked state transition, using a stand-in slot from the
    // existing-allocator interface. This is not a real cross-process lease.
    alignas(8) SlotDescriptor desc{};
    desc.state=uint32_t(SlotState::Reserved);desc.leaseGeneration=7;
    desc.offset=0;desc.capacityBytes=4096;desc.ownerBlockSequence=42;
    ExistingPscsLease lease{shared.data(),shared.size(),&desc,7,0,4096,42};
    require(ownsReservedLease(lease),"reserved CAS ownership");
    require(publishReserved(lease,total),"publish CAS");
    require(desc.committedBytes==304 && desc.state==uint32_t(SlotState::Published),"published state");
    require(!publishReserved(lease,total),"duplicate publication rejected");
    desc.state=uint32_t(SlotState::Reserved);
    require(cancelReserved(lease),"reserved cancellation CAS");
    require(desc.state==uint32_t(SlotState::Free),"credit returned");
#endif
    std::cout<<"M101_GOLDEN_304_PASS; x86/x64 native; publishes=1; "
             <<"source_payload_copies=128; fnv_reads=224; rescans=0\n";
    return 0;
  }catch(const std::exception& e){std::cerr<<"M101 FAIL: "<<e.what()<<"\n";return 1;}
}
