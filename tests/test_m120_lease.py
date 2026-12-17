# SPDX-License-Identifier: MIT
from test_m108_stream import BASE, STREAM, Path, stage, m, subprocess, tempfile, unittest

ROOT=Path(__file__).resolve().parents[1]
CODE=STREAM.split('int main()')[0]+r'''
#include "m120_lease.h"
#include <mutex>
#include <chrono>
#include <string>
namespace bridge_util {struct Config{
  template<class T> static T getOption(const char* key,T){return std::string(key)=="client.m120Lease";}
};}
struct Channel { struct { LdbLease120 lease120; } m_mutex; };
struct Pending {ldb_m108::Stream stream;};
struct Delta {struct {unsigned draws=0,setters=0;} totals;};
struct Bridge {
  static inline Channel channel;
  static inline Channel* s_pWriterChannel=&channel;
  static inline bool s_commandOwned=false;
  static inline unsigned s_cmdUID=501,s_cmdCounter=1001;
  static Pending& pending108(){static Pending p;return p;}
  static Delta& delta116(){static Delta d;return d;}
  static bool continuous115(){return false;}
  static unsigned mode116(){return 0;}
  static unsigned mode112(){return 4;}
  static unsigned m109Features(){return 71;}
  static bool healthy(){return true;}
#include "m120_append.inc"
};
int main(){
  LdbLease120 lease;
  std::mutex normal;
  std::atomic<int> inside{0};
  std::atomic<bool> go{false};
  int result=0;
  auto step=[&]{
    assert(inside.fetch_add(1)==0);++result;assert(inside.fetch_sub(1)==1);
  };
  auto slow=[&](bool draw){
    std::lock_guard<std::mutex> lock(normal);
    lease.revoke();step();lease.arm(draw);
  };
  std::thread producer([&]{
    slow(true);go=true;
    for(int i=0;i<200000;++i){
      {LdbLease120::Scope access(lease);
       if(access.held){step();continue;}}
      slow(true);
    }
  });
  while(!go.load())std::this_thread::yield();
  for(int i=0;i<50000;++i){
    {LdbLease120::Scope foreign(lease);assert(!foreign.held);}
    slow(true);
  }
  producer.join();slow(true);
  assert(result==250002);
  {LdbLease120::Scope foreign(lease);assert(!foreign.held);}
  auto& l=Bridge::channel.m_mutex.lease120;
  auto& s=Bridge::pending108().stream;
  uint8_t a[9000]{},b[9000]{};
  ldb_m108::Stream ref;
  auto id=runtime().identity;
  s.begin(a,MaxBlockBytes,id,500,1000,7,8,0);
  ref.begin(b,MaxBlockBytes,id,500,1000,7,8,0);
  s.header.reserved=ref.header.reserved=Direct113;
  State106 rs{7,42,0};
  assert(s.append(Opcode::Render106,&rs,sizeof(rs)));
  assert(ref.append(Opcode::Render106,&rs,sizeof(rs)));
  assert(!Bridge::scalar120(id,Opcode::Render106,rs));
  l.arm(true);
  auto stale=id;++stale.deviceEpoch;
  assert(!Bridge::scalar120(stale,Opcode::Render106,rs));
  assert(Bridge::scalar120(id,Opcode::Render106,rs));
  assert(ref.append(Opcode::Render106,&rs,sizeof(rs)));
  float data[8]={1,2,3,4,5,6,7,8};
  FloatRange range{2,2};
  assert(Bridge::floats120(id,CallKind::SetVSFloat,2,data,2));
  assert(ref.append(Opcode::SetVSFloat,&range,36,nullptr,data));
  ResourceAuthority auth{&runtime().receipts,Mock::resolveExisting};
  uint32_t uid=0;
  Call c{};c.kind=CallKind::DrawIndexed;c.indexed={4,0,0,3,0,1};
  assert(Bridge::mapped120(id,auth,c,uid) && uid==503);
  assert(ref.append(Opcode::DrawIndexed,&c.indexed,sizeof(c.indexed)));
  c={};c.kind=CallKind::SetTexture;c.originalResourceId=73;
  Prepared one;
  assert(prepare<true>(c,id,auth,one)==ldb_m101_callsite::Result::FastEligible);
  assert(ref.append(one.opcode,one.body.data(),one.bytes));
  assert(Bridge::mapped120(id,auth,c,uid) && uid==504);
  c.originalResourceId=74;assert(!Bridge::mapped120(id,auth,c,uid));
  assert(s.count()==ref.count() && s.header.payloadBytes==ref.header.payloadBytes);
  assert(!memcmp(a,b,sizeof(a)) && l.hits==4 && Bridge::s_cmdCounter==1005);
  l.revoke();
  assert(!Bridge::scalar120(id,Opcode::Render106,rs));
}
'''

class Lease(unittest.TestCase):
    def test_exclusion_and_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for name,fn in [('m105_pscs_original_uid_receipt.h',stage.proof),('m100_contract.h',m.wire),
                            ('m101_direct_writer.h',m.writer),('m101_d3d9_typed_mapper.h',lambda s:stage.mapper(m.mapper(s)))]:
                (p/name).write_text(fn((BASE/name).read_text()))
            (p/'client.inc').write_text(stage.client(m.inc('client')))
            subprocess.run(['g++','-std=c++17','-pthread','-O2','-I',tmp,'-I',str(ROOT/'scripts'),
                            '-x','c++','-','-o',str(p/'run')],input=CODE,text=True,check=True)
            subprocess.run([str(p/'run')],check=True,timeout=15,cwd=tmp)
