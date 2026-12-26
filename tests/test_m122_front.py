# SPDX-License-Identifier: MIT
from pathlib import Path
import sys, unittest, tempfile, subprocess
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import m122_stage as stage

CODE=r'''
#include "m120_lease.h"
#include <cassert>
#include <mutex>
using Front=LdbFront122;
int main(){
  LdbLease120 lease;
  std::recursive_mutex device;
  std::mutex writer;
  std::atomic<int> dev{0},stream{0};
  std::atomic<bool> begin{false},done{false};
  auto arm=[&]{
    std::lock_guard<std::mutex> guard(writer);
    lease.revoke();
    assert(stream.load()==0);
    lease.arm(true);
  };
  auto normal=[&]{
    std::lock_guard<std::recursive_mutex> guard(device);
    Front::acquired();
    assert(dev.fetch_add(1)==0);
    Front::acquired();
    {LdbLease120::Scope nested(lease,true);assert(!nested.held);}
    Front::leaving();
    assert(dev.fetch_sub(1)==1);
    Front::leaving();
  };
  arm();
  {LdbLease120::Scope first(lease,true);assert(first.held);}
  normal();
  std::thread other([&]{
    while(!begin.load())std::this_thread::yield();
    {std::lock_guard<std::recursive_mutex> guard(device);Front::acquired();
     done=true;
     while(begin.load())std::this_thread::yield();
     Front::leaving();}
    for(int i=0;i<80000;++i)normal();
  });
  begin=true;
  while(!done.load())std::this_thread::yield();
  {LdbLease120::Scope blocked(lease,true);assert(!blocked.held);}
  begin=false;
  std::thread reset([&]{
    for(int i=0;i<40000;++i){
      std::lock_guard<std::mutex> guard(writer);
      lease.revoke();
      assert(stream.fetch_add(1)==0);
      assert(stream.fetch_sub(1)==1);
    }
  });
  for(int i=0;i<300000;++i){
    {LdbLease120::Scope s(lease,true);
     if(s.held){
       assert(dev.fetch_add(1)==0 && stream.fetch_add(1)==0);
       assert(dev.fetch_sub(1)==1 && stream.fetch_sub(1)==1);
       continue;
     }}
    arm();
  }
  reset.join();other.join();
  arm();
  {LdbLease120::Scope ok(lease,true);assert(ok.held);}
  lease.revoke();
  {LdbLease120::Scope denied(lease,true);assert(!denied.held);}
}
'''

class Front(unittest.TestCase):
    def test_fused_exclusion(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            src=ROOT/'scripts'
            (p/'m120_lease.h').write_text(stage.lease((src/'m120_lease.h').read_text()))
            subprocess.run(['g++','-O2','-std=c++17','-pthread','-I',tmp,'-I',str(src),
                            '-x','c++','-','-o',str(p/'check')],input=CODE,text=True,check=True,cwd=p)
            subprocess.run([str(p/'check')],cwd=p,timeout=15,check=True)
