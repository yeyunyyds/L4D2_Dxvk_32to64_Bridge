# SPDX-License-Identifier: MIT
from test_m120_lease import CODE, BASE, ROOT, Path, stage, m, subprocess, tempfile, unittest
import m105_stage_resource_capacity as capacity
import m121_stage

CPP=CODE.split('int main()')[0].replace('#include "m120_append.inc"',
    '#include "m120_append.inc"\n#include "m121_append.inc"').replace(
    '=="client.m120Lease"', '!="client.m119Probe"')+r'''
#include "m105_source_resource_receipts.h"
int main(){
  using K=CallKind;
  ldb_m105_source::Receipts<16> db;
  auto id=runtime().identity;
  assert(db.start(id));
  uint8_t a[9000]{},b[9000]{};
  ldb_m108::Stream ref;
  auto& s=Bridge::pending108().stream;
  auto& lease=Bridge::channel.m_mutex.lease120;
  auto start=[&]{
    s.begin(a,MaxBlockBytes,id,500,1000,7,8,0);
    ref.begin(b,MaxBlockBytes,id,500,1000,7,8,0);
    s.header.reserved=ref.header.reserved=Direct113;
    State106 rs{7,42,0};
    for(auto* p:{&s,&ref})assert(p->append(Opcode::Render106,&rs,sizeof(rs)));
    lease.arm(true);
  };
  start();
  ResourceAuthority auth{&db,decltype(db)::resolveExisting};
  auto compare=[&](K k,unsigned name,unsigned stage,unsigned stride){
    Call c{};c.kind=k;c.originalResourceId=name;c.streamOrStage=stage;c.offsetBytes=24;c.strideBytes=stride;
    Prepared one;
    assert(prepare<true>(c,id,auth,one)==ldb_m101_callsite::Result::FastEligible);
    assert(ref.append(one.opcode,one.body.data(),one.bytes));
    assert(Bridge::bind121(id,db,k,name,stage,24,stride));
    assert(s.count()==ref.count() && s.header.payloadBytes==ref.header.payloadBytes && !memcmp(a,b,sizeof(a)));
  };
  ResourceToken tex{1,4,3,uint16_t(Kind::Texture2D),0};
  assert(db.confirmedCreate(id,1,Kind::Texture2D,tex,true));
  assert(db.confirmedCreate(id,256,Kind::VertexBuffer,{2,1,3,uint16_t(Kind::VertexBuffer),0},true));
  assert(db.confirmedCreate(id,3,Kind::IndexBuffer,{3,1,3,uint16_t(Kind::IndexBuffer),0},true));
  compare(K::SetTexture,1,1,0);compare(K::SetTexture,1,2,0);
  assert(Bridge::counts121().cached==1);
  assert(!Bridge::bind121(id,db,K::SetIndices,1,0,0,0));
  assert(!Bridge::bind121(id,db,K::SetTexture,1,16,0,0));
  assert(!Bridge::bind121(id,db,K::SetStreamSource,256,0,0,0));
  compare(K::SetStreamSource,256,2,40);compare(K::SetIndices,3,0,0);
  compare(K::SetTexture,1,0,0);
  assert(Bridge::counts121().cached==1);
  DrawIndexed draw{4,0,0,3,0,1};uint32_t uid=0;
  assert(Bridge::draw121(id,draw,uid) && uid==506);
  assert(ref.append(Opcode::DrawIndexed,&draw,sizeof(draw)) && !memcmp(a,b,sizeof(a)));
  lease.revoke();
  assert(!Bridge::draw121(id,draw,uid));
  ResourceToken out{};bool hit=false;
  assert(db.beginRetire(id,1,tex));
  assert(!db.lookup121(id,1,Kind::Texture2D,out,hit));
  assert(db.confirmedRetire(id,1,tex,true));
  ++tex.generation;
  assert(db.confirmedCreate(id,1,Kind::Texture2D,tex,true));
  assert(db.lookup121(id,1,Kind::Texture2D,out,hit) && !hit && out.generation==5);
  assert(db.lookup121(id,1,Kind::Texture2D,out,hit) && hit);
  assert(db.freezeForHostEpochRevocation(id,true,true));
  assert(!db.lookup121(id,1,Kind::Texture2D,out,hit));
  assert(db.acknowledgeHostEpochRevocation(id,true,true));
  assert(db.finishAfterBackendReset(id,true,true));
  ++id.deviceEpoch;assert(db.start(id));
  assert(!db.lookup121(id,1,Kind::Texture2D,out,hit));
}
'''

class Inline(unittest.TestCase):
    def test_bytes_and_lifetime(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name,fn in [('m105_pscs_original_uid_receipt.h',stage.proof),('m100_contract.h',m.wire),
                            ('m101_direct_writer.h',m.writer),('m101_d3d9_typed_mapper.h',lambda s:stage.mapper(m.mapper(s))),
                            ('m105_source_resource_receipts.h',lambda s:m121_stage.receipts(capacity.client(s)))]:
                (p/name).write_text(fn((BASE/name).read_text()))
            (p/'client.inc').write_text(stage.client(m.inc('client')))
            subprocess.run(['g++','-std=c++17','-pthread','-O2','-I',tmp,'-I',str(ROOT/'scripts'),
                            '-x','c++','-','-o',str(p/'run')],input=CPP,text=True,check=True)
            subprocess.run([str(p/'run')],check=True,timeout=15,cwd=tmp)
