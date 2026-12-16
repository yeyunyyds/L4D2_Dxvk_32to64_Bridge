from test_m106_protocol import BASE, m, CPP, Path, unittest, subprocess, tempfile
import m108_stage as stage

STREAM=CPP.split('struct Bridge {')[0]+r'''
#include "m108_stream.h"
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
