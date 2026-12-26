from test_m106_protocol import BASE, m, CPP, Path, unittest, subprocess, tempfile
import m108_stage as stage

STREAM=CPP.split('struct Bridge {')[0]+r'''
#define small char
#include "m108_stream.h"
#undef small
int main(){
  using namespace ldb_m105_provenance;
  uint8_t span[9000]{};
  ldb_m108::Stream s;
  auto start=[&]{s.begin(span+ldb_m108::Prefix,MaxBlockBytes,runtime().identity,500,1000,7,8,5);};
  DecodedBatch b{};
  auto check=[&]{
    Envelope e{};
    assert(s.seal(e));
    Borrowed view{};
    assert(borrow(span,ldb_m108::Prefix+e.blockBytes,MaxBlockBytes+ldb_m108::Prefix,1,1,3,8,7,view));
    assert(decodeOnce(view.block,e.blockBytes,s.header,b)==Delivery::Accepted && b.count==s.count());
    for(unsigned i=0;i<b.count;i++){
      assert(originalUid(view,1000+i,b.records[i].uid));
      assert(!originalUid(view,1000+i,b.records[i].uid+1));
    }
    s.bytes[e.blockBytes-1]^=1;
    DecodedBatch bad{};
    assert(decodeOnce(view.block,e.blockBytes,s.header,bad)!=Delivery::Accepted && !bad.count);
    s.bytes[e.blockBytes-1]^=1;
  };
  start();
  State106 rs{7,42,0};
  DrawIndexed d{4,0,0,3,0,1};
  for(int i=0;i<32;i++){
    assert(s.append(Opcode::Render106,&rs,sizeof(rs)));
    assert(s.append(Opcode::DrawIndexed,&d,sizeof(d)));
  }
  assert(s.due(155) && !s.due(154) && !s.room(4));
  check();
  assert(b.records[0].bytes==8 && b.records[0].payload[4]==42 && b.records[63].uid==563);
  for(auto first:{UINT32_MAX-1,UINT32_MAX,0u}){
    s.begin(span+ldb_m108::Prefix,MaxBlockBytes,runtime().identity,first,1000,7,8,5);
    for(int i=0;i<4;++i)assert(s.append(Opcode::Render106,&rs,sizeof(rs)));
    check();
    Envelope proof{};
    assert(s.seal(proof));
    uint32_t ids[]{first,first+1,first+2,first+3};
    assert(writePrefix(span,sizeof(span),proof,ids));
    for(unsigned i=0;i<4;++i)assert(b.records[i].uid==ids[i]);
    ids[2]++;
    assert(!writePrefix(span,sizeof(span),proof,ids));
    Borrowed view{};
    assert(borrow(span,ldb_m108::Prefix+proof.blockBytes,MaxBlockBytes+ldb_m108::Prefix,1,1,3,8,7,view));
    assert(!originalUid(view,999,first-1) && !originalUid(view,1004,first+4));
  }
  for(auto mode:{Lite108,NoFnv108}){
    start();s.header.reserved=mode;
    assert(s.append(Opcode::Render106,&rs,sizeof(rs)));
    Envelope e{};assert(s.seal(e));
    assert(decodeOnce(s.bytes,e.blockBytes,s.header,b)==Delivery::Accepted);
    s.bytes[e.blockBytes-1]^=1;
    assert((decodeOnce(s.bytes,e.blockBytes,s.header,b)==Delivery::Accepted)==(mode==NoFnv108));
    s.bytes[sizeof(BlockHeader)+4]=0xff;
    assert(decodeOnce(s.bytes,e.blockBytes,s.header,b)!=Delivery::Accepted);
  }
  start();
  s.header.reserved=Tag109|7u;
  Update106 index{{1,4,3,uint16_t(Kind::IndexBuffer),0},0,6,0};
  uint8_t src[6]={1,2,3,4,5,6};
  assert(s.append(Opcode::Update106,&index,updateBytes106(6),src));
  assert(s.append(Opcode::Update106,&index,updateBytes106(6),src));
  float data[1024]{};
  data[1023]=42;
  FloatRange full{0,256};
  assert(s.append(Opcode::SetVSFloat,&full,4100,nullptr,data));
  assert(s.append(Opcode::DrawIndexed,&d,sizeof(d)));
  check();assert(b.count==4 && s.updates==2 && s.wide==1);
  assert(!std::memcmp(b.records[2].payload+4,data,sizeof(data)));
  for(auto mask:{1u,3u,5u}){
    s.header.reserved=Tag109|mask;
    Envelope e{};assert(s.seal(e));
    assert(decodeOnce(s.bytes,e.blockBytes,s.header,b)!=Delivery::Accepted);
  }
  start();s.header.reserved=Tag110|31u;
  FloatRange part{3,3},tail{6,3},both{3,6};
  assert(s.append(Opcode::SetVSFloat,&part,52,nullptr,data));
  assert(s.append(Opcode::SetVSFloat,&tail,52,nullptr,data+12));
  assert(s.append(Opcode::Render106,&rs,sizeof(rs)));
  assert(s.append(Opcode::DrawIndexed,&d,sizeof(d)));
  assert(s.append(Opcode::SetVSFloat,&both,100,nullptr,data));
  assert(s.append(Opcode::DrawIndexed,&d,sizeof(d)));
  assert(s.count()==2 && s.folded==4 && s.merged==1 && s.paired==2 && s.refs==1 && s.saved==92);
  check();
  assert(b.records[1].opcode==Opcode::Packet110);
  uint32_t badRef=0xffffffffu;
  std::memcpy(const_cast<uint8_t*>(b.records[1].payload)+4,&badRef,4);
  Envelope badProof{};assert(s.seal(badProof));
  assert(decodeOnce(s.bytes,badProof.blockBytes,s.header,b)!=Delivery::Accepted);
  start();s.header.reserved=Tag110|31u;
  assert(s.append(Opcode::SetVSFloat,&both,100,nullptr,data));
  assert(s.append(Opcode::Update106,&index,updateBytes106(6),src));
  data[19]=9;
  assert(s.append(Opcode::SetVSFloat,&both,100,nullptr,data));
  assert(!s.refs && s.count()==3);
  check();
  for(unsigned j=0;j<64;++j)assert(s.append(Opcode::Render106,&rs,sizeof(rs)));
  assert(s.count()==4);
  check();
  start();s.header.reserved=Tag110|63u;
  std::memset(s.bytes+sizeof(s.header)+4,0,8);s.header.payloadBytes=12;
  auto* mapped=s.bytes+sizeof(s.header)+12+4+sizeof(Update106);
  std::memset(mapped,0x57,Chunk106);
  index.length=Chunk106;
  assert(s.append(Opcode::Update106,&index,updateBytes106(Chunk106),mapped));
  assert(s.header.payloadBytes==MaxPayload && s.direct==Chunk106);
  check();assert(b.records[0].payload+sizeof(Update106)==mapped);
  for(unsigned len:{1u,6u,13u,256u,585u,4095u}){
    start();s.header.reserved=Tag111;
    assert(!s.tail111(len));
    assert(s.append(Opcode::DrawIndexed,&d,sizeof(d)));
    auto* dst=s.tail111(len);
    assert(dst && !(uintptr_t(dst)%16));std::memset(dst,37,len);
    index.length=len;
    assert(s.commit111(dst,len,&index));
    assert(s.append(Opcode::Render106,&rs,sizeof(rs)));
    check();
    assert(s.direct==len && s.hits==1 && b.count==3);
    assert(b.records[1].opcode==Opcode::Update106 && b.records[1].payload+sizeof(index)==dst);
    assert(dst[len-1]==37);
    s.header.reserved=Tag109|7u;
    Envelope e{};assert(s.seal(e));
    assert(decodeOnce(s.bytes,e.blockBytes,s.header,b)!=Delivery::Accepted);
  }
  for(auto len:{6u,Chunk106}){
    start();
    Update106 u{{1,4,3,uint16_t(Kind::IndexBuffer),0},0,len,0};
    std::vector<uint8_t> data(len,33);
    assert(s.append(Opcode::Update106,&u,updateBytes106(len),data.data()));
    data.clear();check();
    assert(b.records[0].payload[sizeof(u)+len-1]==33 && s.ib==len);
  }
}
'''

class TestStream(unittest.TestCase):
    def test_stream(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name,fn in [('m105_pscs_original_uid_receipt.h',stage.proof),('m100_contract.h',m.wire),
                            ('m101_direct_writer.h',m.writer),('m101_d3d9_typed_mapper.h',lambda s:stage.mapper(m.mapper(s)))]:
                (p/name).write_text(fn((BASE/name).read_text()))
            (p/'client.inc').write_text(stage.client(m.inc('client')))
            (p/'m108_stream.h').write_text(stage.source('stream.h'))
            subprocess.run(['g++','-std=c++17','-O2','-I',tmp,'-x','c++','-','-o',str(p/'run')],
                           input=STREAM,text=True,check=True)
            subprocess.run([str(p/'run')],check=True)

class TestControlWrap(unittest.TestCase):
    def test_control(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name,fn in [('m105_original_control_uid_witness.h',stage.control197),
                            ('m105_original_reset_source_barrier.h',stage.reset197)]:
                (p/name).write_text(fn((BASE/name).read_text()))
            subprocess.run(['g++','-std=c++17','-I',tmp,'-I',str(BASE),'-x','c++','-','-o',str(p/'run')],
                           input=r'''
#include "m105_original_control_uid_witness.h"
#include "m105_original_reset_source_barrier.h"
#include <cassert>
int main(){
  using namespace ldb_m105_control;
  ldb_m105::DeviceKey d{1,2,3,4};
  OriginalOrderedWitness w;
  assert(w.armAfterObservedOriginalFence(d,7,UINT32_MAX-2,10,true));
  auto observe=[&](uint32_t uid,uint64_t ordinal,Event event){
    Hint h{};
    auto k=ldb_m100::Kind::Texture2D;
    assert(create(7,9,k,event,uid,ordinal,h));
    return w.observe(d,uid,9,k,event,&h,sizeof(h));
  };
  assert(observe(UINT32_MAX,12,Event::Create));
  assert(observe(0,0,Event::Retire));
  assert(!w.originalUid(d,12,UINT32_MAX) && w.originalUid(d,0,0));
  assert(observe(1,1,Event::Create));
  auto saved=w;
  assert(!observe(1,1,Event::Create));
  w=saved;
  assert(!observe(UINT32_MAX,12,Event::Create));
  for(uint32_t u:{UINT32_MAX-1,UINT32_MAX}){
    ldb_m105_reset::OriginalSourceWriterBarrier gate;
    assert(gate.seal(7,u,3,true,true,true));
    assert(gate.admitOriginalCommand(0xfffc,u,true,7));
    assert(gate.completeAfterVerifiedAck(7,u,u+1,true,true,[]{return true;}));
    assert(gate.admitOriginalCommand(2,u+1,true,7,2,3));
    assert(gate.completeAfterVerifiedBackendReset(7,u+1,u+2,true,true));
  }
}
''',text=True,check=True)
            subprocess.run([str(p/'run')],check=True)
