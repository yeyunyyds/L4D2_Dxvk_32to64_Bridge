# SPDX-License-Identifier: MIT
import subprocess
import tempfile
from pathlib import Path
import unittest


class Probe(unittest.TestCase):
    def test_windows(self):
        source=r"""
#include "m117_probe.h"
#include <cassert>
int main(){
  using namespace ldb117;
  std::string line;
  auto emit=[&](const std::string& s){line=s;};
  mark("client",10,100,emit);
  assert(line.empty());
  enabled=true;
  mark("client",11,110,emit);
  for(unsigned i=2;i<=240;++i){
    ++flushes;
    data[QueryWait].add(100);
    mark("client",10+i,100+i*10,emit);
  }
  assert(line.find("frame=240 uid=250 stamp_ns=2500 elapsed_ns=1200 flush=120")!=std::string::npos);
  assert(line.find("query_wait=120,12000,100")!=std::string::npos);
  assert(data[QueryWait].calls==0);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            exe=Path(tmp)/'probe'
            subprocess.run(['g++','-std=c++17','-pthread','-Wall','-Werror','-I',
                str(Path(__file__).resolve().parents[1]/'scripts'),'-x','c++',
                '-','-o',str(exe)],input=source,text=True,check=True)
            subprocess.run([str(exe)],check=True)
