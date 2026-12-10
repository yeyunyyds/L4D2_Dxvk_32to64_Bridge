// SPDX-License-Identifier: MIT
#include "pscs_core.h"
#include <array>
#include <cstdio>
using namespace pscs_core;
int main(){
  try{
    ldb_ipc_v2::Config cfg;cfg.blockCount=2;cfg.blockBytes=4096;cfg.build[0]^=BuildTag;
    const std::string name="pscs-core-contract-"+std::to_string(ldb_ipc_v2::processId())+"-"+std::to_string(ldb_ipc_v2::milliseconds());
    {
      Channel tx(name,cfg,true),rx(name,cfg,false);
      StreamWriter w(tx,128);StreamReader r(rx);
      std::array<uint32_t,64> body{};
      for(uint32_t i=0;i<body.size();++i)body[i]=i*17+3;
      // Variable record lengths, generic full-size, zero body, forced boundaries.
      w.append({1,Lane::Scalar,0,42,8},body.data());
      w.append({2,Lane::Scalar,1,43,16},body.data());
      w.append({3,Lane::Generic,2,44,256},body.data());
      require(w.publications()==1,"generic flush");
      uint32_t uid=0;
      r.consume([&](const Header& h,const uint8_t* data){
        const uint32_t expected[]={8,16,256};
        return h.uid==uid&&h.object==42+uid&&h.opcode==uid+1&&h.bytes==expected[uid++]&&
          std::memcmp(data,body.data(),h.bytes)==0;
      },3);
      require(uid==3,"mixed block count");
      w.append({4,Lane::Control,3,0,0},nullptr);
      r.consume([](const Header& h,const uint8_t*){return h.uid==3&&h.bytes==0&&h.lane==Lane::Control;},1);
      // Full blocks repeatedly wrap two slots. No partial packet publication.
      for(uint32_t loop=0;loop<300;++loop){
        for(uint32_t i=0;i<15;++i)w.append({7,Lane::Scalar,i,loop,256},body.data());
        w.flush();
        uint32_t n=0;
        r.consume([&](const Header& h,const uint8_t* p){return h.uid==n++&&h.object==loop&&
          h.bytes==256&&std::memcmp(p,body.data(),256)==0;},15);
        require(n==15,"wrap count");
      }
      bool bad=false;try{w.append({1,Lane::Scalar,0,0,257},body.data());}catch(...){bad=true;}
      require(bad,"invalid length accepted");
    }
    {
      Channel tx(name+"-bad",cfg,true),rx(name+"-bad",cfg,false);
      StreamWriter w(tx,1);StreamReader r(rx);
      uint32_t value=7;w.append({1,Lane::Scalar,0,0,4},&value);
      // Corruption is intentionally injected only into our isolated fixture.
      auto& block=tx.block(0);block.bytes=sizeof(Header);
      bool rejected=false,dispatched=false;
      try{r.consume([&](const Header&,const uint8_t*){dispatched=true;return true;},1);}
      catch(...){rejected=true;tx.fault(Fault::Protocol);}
      require(rejected&&!dispatched&&rx.shared().consumer.completed.load()==0,"invalid block acknowledged");
    }
    std::puts("PSCS_REPLACEMENT_CONTRACT_PASS");
    return 0;
  }catch(const std::exception& e){std::fprintf(stderr,"PSCS_REPLACEMENT_CONTRACT_FAIL %s\n",e.what());return 1;}
}
