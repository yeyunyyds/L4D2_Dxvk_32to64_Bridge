# SPDX-License-Identifier: MIT
import test_m108_stream as base
import unittest
from pathlib import Path
import tempfile
import subprocess

CPP=base.STREAM.split('int main()')[0]+r"""
#include "m116_delta.h"
int main(){
  using namespace ldb_m105_provenance;
  uint8_t memory[9000]{};
  ldb_m108::Stream s;
  ldb_m116::Delta d;
  auto begin=[&]{
    s.begin(memory+ldb_m108::Prefix,MaxBlockBytes,runtime().identity,500,1000,7,8,5);
    s.header.reserved=Direct113;
  };
  auto put=[&](Opcode op,State106 v,bool recording=false){
    assert(d.append(s,op,&v,sizeof(v),recording,true));
  };
  begin();
  for(unsigned i=1;i<=3;i++){
    put(Opcode::Render106,{7,i,0});
    put(Opcode::Sampler106,{0,1,i});
    put(Opcode::Stage106,{0,1,i});
  }
  assert(s.count()==3 && d.totals.overwrites==6);
  DrawIndexed draw{4,0,0,3,0,1};
  d.freeze();
  assert(s.append(Opcode::DrawIndexed,&draw,sizeof(draw)));
  put(Opcode::Render106,{7,3,0});
  put(Opcode::Render106,{7,1,0});
  assert(s.count()==5 && d.totals.same==1);
  Envelope proof{};assert(s.seal(proof));
  DecodedBatch b{};
  assert(decodeOnce(s.bytes,proof.blockBytes,s.header,b)==Delivery::Accepted);
  for(unsigned i=0;i<5;i++)assert(b.records[i].uid==500+i);
  assert(b.records[0].payload[4]==3 && b.records[1].payload[8]==3 &&
         b.records[2].payload[8]==3 && b.records[4].payload[4]==1);
  d.freeze();begin();
  put(Opcode::Sampler106,{0,1,1});
  put(Opcode::Render106,{7,0,0});
  assert(s.count()==2);
  d.boundary();
  put(Opcode::Render106,{7,0,0});
  put(Opcode::Render106,{7,0,0},true);
  put(Opcode::Render106,{7,0,0},true);
  put(Opcode::Render106,{154,0,0});
  put(Opcode::Render106,{154,0,0});
  assert(s.count()==7 && d.totals.blocked==4);
}
"""


class TestDelta(unittest.TestCase):
    def test_delta(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name,fn in [('m105_pscs_original_uid_receipt.h',base.stage.proof),('m100_contract.h',base.m.wire),
                            ('m101_direct_writer.h',base.m.writer),('m101_d3d9_typed_mapper.h',lambda s:base.stage.mapper(base.m.mapper(s)))]:
                (p/name).write_text(fn((base.BASE/name).read_text()))
            (p/'client.inc').write_text(base.stage.client(base.m.inc('client')))
            subprocess.run(['g++','-std=c++17','-O1','-fsanitize=address,undefined','-no-pie','-I',tmp,
                '-I',str(Path(__file__).resolve().parents[1]/'scripts'),'-x','c++','-','-o',str(p/'run')],
                input=CPP,text=True,check=True)
            subprocess.run([str(p/'run')],check=True)
