# SPDX-License-Identifier: MIT
from pathlib import Path
import subprocess,sys,tempfile,unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
import m123_stage


class Detail(unittest.TestCase):
    def test_split(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            (p/'audit.h').write_text(m123_stage.probe((ROOT/'scripts/m117_probe.h').read_text()))
            subprocess.run(['g++','-std=c++17','-Wall','-Werror','-pthread','-x','c++','-','-o','probe'],cwd=p,text=True,check=True,input=r"""
#include "audit.h"
#include <cassert>
#include <vector>
int main(){
  using namespace ldb117;
  std::vector<std::string> lines;
  auto emit=[&](auto s){lines.push_back(s);};
  mark("client",1,100,emit);assert(lines.empty());
  enabled=true;
  mark("client",1,100,emit);
  int64_t ticks[]={100,110,135,165,205,255,130};
  host123(ticks,1000000000);
  ticks[6]=0;host123(ticks,1000000000);
  parts123[VUnlock].add(42);upload123[0]=900;
  for(unsigned i=2;i<=240;++i)mark("client",i,100*i,emit);
  assert(lines.size()==6);
  auto s=lines[3];
  assert(s.find("frame=120 uid=120 invalid=1 vb_bytes=900")!=std::string::npos);
  assert(s.find("dx_decode=1,20,20")!=std::string::npos);
  assert(s.find("dx_uid=1,5,5")!=std::string::npos);
  assert(s.find("vb_unlock=1,42,42")!=std::string::npos);
  assert(lines[5].find("vb_unlock=")==std::string::npos);
  assert(lines[5].find("invalid=0 vb_bytes=0")!=std::string::npos);
}
""")
            subprocess.run([str(p/'probe')],cwd=p,check=True)
