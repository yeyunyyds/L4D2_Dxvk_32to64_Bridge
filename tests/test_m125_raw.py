# SPDX-License-Identifier: MIT
from test_m121_inline import BASE, ROOT, Path, stage, m, subprocess, tempfile, unittest, capacity, m121_stage
import m125_stage as raw

CPP=r'''
#include "m108_stream.h"
#include "m105_source_resource_receipts.h"
#include "m120_lease.h"
#include <cassert>
using namespace ldb_m100;
using namespace ldb_m101_callsite;
int main(){
  LdbLease120 gate;
  using Use=LdbOwner124::Use;
  gate.arm(false);assert(!Use(gate.owner).held);
  gate.arm(true);assert(Use(gate.owner).held);
  std::thread other([&]{assert(!Use(gate.owner).held);});other.join();
  gate.revoke();assert(!Use(gate.owner).held);
  gate.arm(false);
  std::atomic<bool> entering{false};
  int payload=0;
  std::thread control;
  {
    Use writing(gate.owner);assert(writing.held);
    control=std::thread([&]{
      entering=true;gate.revoke();assert(payload==17);payload=19;
    });
    while(!entering.load())std::this_thread::yield();
    payload=17;
  }
  control.join();
  gate.arm(true);
  assert(payload==19 && gate.owner.retired && !Use(gate.owner).held);
  TrustedIdentity id{1,7,1,3,true};
  ldb_m105_source::Receipts<16> db;
  assert(db.start(id));
  ResourceToken tex{1,4,3,uint16_t(Kind::Texture2D),0},out{};
  uint32_t misses=0;
  auto get=[&]{return db.resolve125(id,1,Kind::Texture2D,out,misses);};
  assert(db.confirmedCreate(id,1,Kind::Texture2D,tex,true));
  assert(get() && get() && misses==1);
  assert(db.beginRetire(id,1,tex) && !get());
  assert(db.confirmedRetire(id,1,tex,true));
  ++tex.generation;
  assert(db.confirmedCreate(id,1,Kind::Texture2D,tex,true));
  assert(get() && out.generation==5);
  assert(db.freezeForHostEpochRevocation(id,true,true) && !get());
  uint8_t a[9000]{},b[9000]{};
  ldb_m108::Stream x,y;
  x.begin(a,MaxBlockBytes,id,500,1000,7,8,0);
  y.begin(b,MaxBlockBytes,id,500,1000,7,8,0);
  x.header.reserved=y.header.reserved=Direct113;
  State106 rs{7,42,0};
  BindTexture bt{tex,1};
  DrawIndexed d{4,0,0,3,0,1};
  FloatRange r{1,32};float v[128]={1,2,3};
  auto compare=[&](Opcode op,const void* p,unsigned n,const float* values=nullptr){
    assert(x.append(op,p,n,nullptr,values));
    assert(y.fixed125(op,p,n,nullptr,values));
    assert(x.header.payloadBytes==y.header.payloadBytes && x.count()==y.count());
    assert(x.wide==y.wide && !memcmp(a,b,sizeof(a)));
  };
  compare(Opcode::Render106,&rs,sizeof(rs));
  compare(Opcode::BindTexture,&bt,sizeof(bt));
  compare(Opcode::SetVSFloat,&r,4+sizeof(v),v);
  compare(Opcode::SetPSFloat,&r,4+sizeof(v),v);
  while(y.count()<ldb_m108::Limit)compare(Opcode::DrawIndexed,&d,sizeof(d));
  assert(!y.fixed125(Opcode::DrawIndexed,&d,sizeof(d)) && !memcmp(a,b,sizeof(a)));
}
'''

class Raw(unittest.TestCase):
    def test_raw(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name,fn in [('m105_pscs_original_uid_receipt.h',stage.proof),('m100_contract.h',m.wire),
                            ('m101_direct_writer.h',m.writer),('m101_d3d9_typed_mapper.h',lambda s:stage.mapper(m.mapper(s))),
                            ('m105_source_resource_receipts.h',lambda s:raw.receipts(m121_stage.receipts(capacity.client(s))))]:
                (p/name).write_text(fn((BASE/name).read_text()))
            (p/'m108_stream.h').write_text(raw.stream(stage.source('stream.h')))
            (p/'m120_lease.h').write_text(raw.lease((ROOT/'scripts/m120_lease.h').read_text()))
            subprocess.run(['g++','-std=c++17','-pthread','-O2','-I',tmp,'-I',str(ROOT/'scripts'),
                            '-x','c++','-','-o',str(p/'run')],input=CPP,text=True,check=True)
            subprocess.run([str(p/'run')],check=True,timeout=15,cwd=tmp)
