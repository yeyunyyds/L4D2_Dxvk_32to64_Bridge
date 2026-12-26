# SPDX-License-Identifier: MIT
from pathlib import Path
import tempfile
import subprocess
import unittest


class Runs(unittest.TestCase):
    def test_boundaries(self):
        root=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'test'
            subprocess.run(['g++','-std=c++17','-pthread','-I',str(root/'scripts'),
                            '-x','c++','-','-o',str(exe)],check=True,text=True,input=r'''
#include "m119_probe.h"
#include <cassert>
int main(){
  LdbRuns119 r;
  auto lock=[&]{r.gate(std::this_thread::get_id());};
  auto add=[&]{lock();r.submit(1,1,true,false);};
  for(int i=0;i<33;++i)add();
  lock();r.publish(true);r.submit(1,1,true,false);
  add();
  lock(); // intervening non-typed operation without a flush
  add();
  std::thread other([&]{add();add();});
  other.join();
  add();
  lock();r.submit(1,1,false,true);
  add();
  lock();r.submit(1,2,true,false);
  lock();r.publish(false);
  auto text=r.report();
  assert(r.calls==41+1 && r.eligible==41 && r.reuse==34);
  assert(r.longCalls==33 && r.longest==33 && r.shortCalls==8);
  assert(r.switches==2 && r.handoffs==2 && r.others==2 && r.breaks==1);
  assert(r.runs+r.reuse==r.eligible && r.uploads==1);
  assert(r.rollover==1 && r.external==1);
  assert(text.find("M119_RUN frames=120") == 0);
}
''')
            subprocess.run([exe],check=True,cwd=tmp)
