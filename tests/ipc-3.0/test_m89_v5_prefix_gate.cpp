// SPDX-License-Identifier: MIT
#include "../../experiments/ipc-3.0/core/m89_v5_prefix_gate.h"
#include <vector>
#include <cstring>
#include <cstdlib>
#include <cstdio>
static void add(std::vector<uint8_t>& b,uint16_t opcode,uint32_t bytes) {
  ldb_m89::Header h{opcode,ldb_m89::NativeLane,1,7,bytes};
  auto offset=b.size();b.resize(offset+sizeof(h)+bytes);
  std::memcpy(b.data()+offset,&h,sizeof(h));
}
static void need(bool v){if(!v)std::abort();}
int main(){
  std::vector<uint8_t> v4;
  add(v4,113,8);add(v4,129,12);
  need(!ldb_m89::eligible(v4.data(),uint32_t(v4.size()),2));
  auto vs=v4;add(vs,142,24);
  need(ldb_m89::eligible(vs.data(),uint32_t(vs.size()),3));
  auto ps=v4;add(ps,157,24);
  need(ldb_m89::eligible(ps.data(),uint32_t(ps.size()),3));
  std::vector<uint8_t> onlyVS;add(onlyVS,142,24);
  need(!ldb_m89::eligible(onlyVS.data(),uint32_t(onlyVS.size()),1));
  need(!ldb_m89::eligible(vs.data(),uint32_t(vs.size()-1),3));
  need(!ldb_m89::eligible(vs.data(),uint32_t(vs.size()),2));
  need(!ldb_m89::eligible(vs.data(),uint32_t(vs.size()),129));
  need(!ldb_m89::eligible(nullptr,0,0));
  auto invalid=vs;invalid[2]=0;invalid[3]=0;
  need(!ldb_m89::eligible(invalid.data(),uint32_t(invalid.size()),3));
  std::puts("M89_V5_MAP_FREE_PREFIX_GUARD_CPU_NEGATIVE_CONTROL_PASS");
}
