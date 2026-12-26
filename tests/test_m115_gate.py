# SPDX-License-Identifier: MIT
from pathlib import Path
import subprocess
import tempfile
import unittest


class TestGate(unittest.TestCase):
    def test_handoff(self):
        source=r"""
#include "m115_gate.h"
#include <cassert>
#include <vector>
int main(){
  LdbWriter115 channel;
  {LdbWriter115::Ticket cold(channel);assert(!cold.held);}
  {
    std::lock_guard<LdbWriter115> slow(channel);
    channel.enableLocked();
    LdbWriter115::Ticket blocked(channel);assert(!blocked.held);
  }
  {
    LdbWriter115::Ticket first(channel),second(channel);
    assert(first.held && !second.held);
  }
  unsigned uid=0,reset=0;
  std::atomic<int> overlap{0};
  auto step=[&](bool control){
    assert(overlap.fetch_add(1)==0);
    if(control)++reset;
    ++uid;
    assert(overlap.fetch_sub(1)==1);
  };
  auto run=[&](bool control){
    for(unsigned i=0;i<20000;++i){
      if(!control){
        LdbWriter115::Ticket t(channel);
        if(t.held){step(false);continue;}
      }
      std::lock_guard<LdbWriter115> slow(channel);
      step(control);
    }
  };
  std::vector<std::thread> workers;
  for(unsigned i=0;i<5;++i)workers.emplace_back(run,i==0);
  for(auto& t:workers)t.join();
  assert(uid==100000 && reset==20000);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'handoff'
            subprocess.run(['g++','-std=c++17','-O2','-pthread','-I',
                str(Path(__file__).resolve().parents[1]/'scripts'),'-x','c++',
                '-','-o',str(exe)],input=source,text=True,check=True)
            subprocess.run([str(exe)],check=True,timeout=20)
