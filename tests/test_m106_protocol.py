# SPDX-License-Identifier: MIT
from pathlib import Path
import sys, tempfile, subprocess, unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import m106_stage as m
BASE=ROOT/'experiments/ipc-3.0/direct-span'

CPP=r'''
#include "m101_d3d9_typed_mapper.h"
#include "m105_pscs_original_uid_receipt.h"
#include <atomic>
#include <cassert>
#include <vector>
using namespace ldb_m100;
using namespace ldb_m101_callsite;
namespace bridge_util {enum class Result {Success,Failure};}
struct Mock {
  static bool resolveExisting(void*,const TrustedIdentity& id,uint32_t name,Kind k,ResourceToken* t){
    *t={name,4,id.deviceEpoch,uint16_t(k),0};return name==73;
  }
};
struct Runtime {
  Mock receipts;
  TrustedIdentity identity{1,7,1,3,true};
  bool enabled=true,failed=false;
  std::atomic<int> drawMode{2};
};
Runtime& runtime(){static Runtime s;return s;}
bool ready(){return !runtime().failed;}
void poison(){runtime().failed=true;}
#include "client.inc"
struct Bridge {
  static inline unsigned calls=0,failAt=0;
  static inline std::vector<uint8_t> data;
  static inline Kind kind=Kind::VertexBuffer;
  static inline Opcode expected{};
  static bridge_util::Result m105SubmitOriginalTyped(uint64_t session,uint32_t stream,uint32_t epoch,
      const Call* list,uint32_t n,const TrustedIdentity& id,const ResourceAuthority& auth,uint32_t&,bool*) {
    using R=bridge_util::Result;
    if(++calls==failAt || preflightBatch(list,n,id,auth)!=Result::FastEligible)return R::Failure;
    uint8_t bytes[MaxBlockBytes]{};
    uint32_t ids[MaxRecords]{};
    for(unsigned i=0;i<n;i++)ids[i]=i+1;
    ldb_m101::Writer w;
    assert(w.begin({bytes,sizeof(bytes),session,1,1,1,stream,epoch,SupportedCapabilities}));
    assert(appendBatchAuthorized(w,list,n,id,auth,ids));
    uint32_t size=0;assert(w.seal(&size));
    const auto total=ldb_m105_provenance::prefixBytes(n)+size;
    assert(total%4==0);
    BlockHeader h{};std::memcpy(&h,bytes,sizeof(h));
    DecodedBatch b{};
    assert(decodeOnce(bytes,size,h,b)==Delivery::Accepted && b.count==n);
    for(unsigned i=0;i<n;i++){
      auto& r=b.records[i];assert(r.opcode==expected && r.uid==i+1);
      if(expected==Opcode::Update106){
        Update106 u{};std::memcpy(&u,r.payload,sizeof(u));
        assert(u.token.slot==73 && u.token.deviceEpoch==3 && Kind(u.token.kind)==kind);
        assert(u.offset==data.size()+9 && u.flags==(data.empty()?0x2000u:0x1000u));
        if(u.length==6)assert(total==200);
        const auto used=sizeof(u)+u.length;
        assert(r.bytes>=used && r.bytes-used<4);
        if(used<r.bytes) {
          assert(!valid106(expected,r.payload,uint32_t(used),epoch));
          std::vector<uint8_t> bad(r.payload,r.payload+r.bytes);
          bad.back()=1;
          assert(!valid106(expected,bad.data(),r.bytes,epoch));
        }
        data.insert(data.end(),r.payload+sizeof(u),r.payload+used);
      }else if(expected==Opcode::SetVSFloat || expected==Opcode::SetPSFloat){
        assert(std::memcmp(r.payload+4,list[i].vectors,list[i].registerCount*16)==0);
      }else if(expected==Opcode::Render106){
        State106 state{};std::memcpy(&state,r.payload,sizeof(state));
        assert(state.a==7 && state.b==42);
      }
    }
    bytes[size-1]^=1;
    assert(decodeOnce(bytes,size,h,b)!=Delivery::Accepted);
    return R::Success;
  }
};
int main(){
  using namespace hot106;
  assert(active(7) && !active(8));
  float f[1024];for(int i=0;i<1024;i++)f[i]=float(i);
  for(auto k:{CallKind::SetVSFloat,CallKind::SetPSFloat}){
    Bridge::expected=k==CallKind::SetVSFloat?Op::SetVSFloat:Op::SetPSFloat;
    for(unsigned n:{1u,16u,17u,256u})assert(constants<Bridge>(k,0,f,n));
    assert(!constants<Bridge>(k,255,f,2));
  }
  Bridge::expected=Op::Render106;assert(state<Bridge>(Op::Render106,7,42));
  for(auto op:{Op::Sampler106,Op::Stage106,Op::Freq106,Op::NullTex106,Op::NullVB106,Op::NullIB106}){
    Bridge::expected=op;
    assert(state<Bridge>(op,0,op==Op::NullIB106||op==Op::NullTex106?0:1));
  }
  for(auto op:{Op::VS106,Op::PS106,Op::Decl106,Op::Fvf106}){
    Bridge::expected=op;assert(state<Bridge>(op,42));
  }
  int vals[64]{};
  for(auto op:{Op::VSI106,Op::PSI106,Op::VSB106,Op::PSB106}){
    Bridge::expected=op;assert(registers106<Bridge>(op,0,vals,16));
    assert(!registers106<Bridge>(op,15,vals,2));
  }
  Bridge::expected=Op::RT106;assert(state<Bridge>(Op::RT106,231,2));
  Bridge::expected=Op::Depth106;assert(state<Bridge>(Op::Depth106,400));
  Bridge::expected=Op::OtherTex106;assert(state<Bridge>(Op::OtherTex106,120,1,5));
  Bridge::expected=Op::Transform106;assert((indexed106<16,Bridge>(Op::Transform106,256,f)));
  Bridge::expected=Op::Clip106;assert((indexed106<4,Bridge>(Op::Clip106,2,f)));
  uint32_t viewport[6]={0,0,1200,900,0,0};
  Bridge::expected=Op::Viewport106;assert(fixed106<Bridge>(Op::Viewport106,&viewport));
  Bridge::expected=Op::BindVB;assert(bind<Bridge>(CallKind::SetStreamSource,73,0,0,16));
  Bridge::expected=Op::BindIB;assert(bind<Bridge>(CallKind::SetIndices,73));
  Bridge::expected=Op::BindTexture;assert(bind<Bridge>(CallKind::SetTexture,73,3));
  Bridge::expected=Op::Update106;
  std::vector<uint8_t> src(100000);
  for(unsigned i=0;i<src.size();i++)src[i]=uint8_t(i*37);
  for(auto k:{Kind::VertexBuffer,Kind::IndexBuffer}){
    Bridge::kind=k;
    for(unsigned n:{1u,2u,3u,4u,6u,Chunk106-1,Chunk106,Chunk106+1,Chunk106+6,100000u}){
      Bridge::data.clear();
      assert(upload<Bridge>(k==Kind::VertexBuffer,73,9,src.data(),n,0x2000));
      assert(Bridge::data.size()==n && std::memcmp(src.data(),Bridge::data.data(),n)==0);
    }
  }
  Bridge::data.clear();Bridge::failAt=Bridge::calls+2;
  assert(!upload<Bridge>(false,73,9,src.data(),100000,0x2000));
  assert(runtime().failed && Bridge::data.size()==Chunk106);
  assert(!upload<Bridge>(false,73,9,src.data(),100000,0x2000));
  assert(Bridge::calls==Bridge::failAt);
}
'''

class Protocol(unittest.TestCase):
    def test_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name,fn in [('m105_pscs_original_uid_receipt.h',str),('m100_contract.h',m.wire),('m101_direct_writer.h',m.writer),
                            ('m101_d3d9_typed_mapper.h',m.mapper)]:
                (p/name).write_text(fn((BASE/name).read_text()))
            (p/'client.inc').write_text(m.inc('client'))
            subprocess.run(['g++','-std=c++17','-O2','-I',tmp,'-x','c++','-','-o',str(p/'run')],
                           input=CPP,text=True,check=True)
            subprocess.run([str(p/'run')],check=True)
