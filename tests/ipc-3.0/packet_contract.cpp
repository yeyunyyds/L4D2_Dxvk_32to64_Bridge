// SPDX-License-Identifier: MIT
#include "pscs-core/packet.h"
#include <cstdio>
#include <vector>
int main(){
  using namespace pscs_core;
  try{
    ldb_ipc_v2::Config cfg;cfg.blockCount=4;cfg.blockBytes=4096;cfg.build[0]^=BuildTag^0x5041434bu;
    const std::string name="pscs-packet-"+std::to_string(ldb_ipc_v2::processId())+"-"+std::to_string(ldb_ipc_v2::milliseconds());
    Channel tx(name,cfg,true),rx(name,cfg,false);
    UploadPool producer(name+"-pool",2*1024*1024,true,cfg),consumer(name+"-pool",2*1024*1024,false,cfg);
    StreamWriter w(tx,8);StreamReader r(rx);
    std::array<uint8_t,1027> payload{};
    for(uint32_t i=0;i<payload.size();++i)payload[i]=uint8_t(i*13);
    {PacketBuilder p(producer);require(p.scalar(11)&&p.blob(payload.data(),7)&&p.scalar(22),"inline packet");
      require(!p.isExternal(),"unexpected external");p.publish(w,101,0,42);}
    {PacketBuilder p(producer);require(p.scalar(33)&&p.blob(payload.data(),uint32_t(payload.size()))&&p.scalar(44),"external packet");
      require(p.isExternal(),"missing external");p.publish(w,102,1,42);}
    Descriptor pinned{};
    r.consume([&](const Header& h,const uint8_t* b){
      require(h.uid==0&&h.lane==Lane::Generic,"inline order");
      PacketView p(consumer,rx,h,b);require(p.scalar()==11,"inline scalar");
      uint32_t n=0;const auto* bytes=p.blob(n);
      require(n==7&&std::memcmp(bytes,payload.data(),n)==0&&p.scalar()==22,"inline blob/tail");
      p.finish();return true;
    },1);
    r.consume([&](const Header& h,const uint8_t* b){
      require(h.uid==1&&h.lane==Lane::Upload,"external order");
      PacketView p(consumer,rx,h,b);require(p.scalar()==33,"external scalar");
      uint32_t n=0;const auto* bytes=p.blob(n);
      require(n==payload.size()&&std::memcmp(bytes,payload.data(),n)==0&&p.scalar()==44,"external blob/tail");
      pinned=p.retain();p.finish();return true;
    },1);
    Descriptor whole{};
    require(!producer.allocate(producer.capacity(),whole),"pinned storage recycled");
    require(std::memcmp(consumer.pointer(pinned)+8,payload.data(),payload.size())==0,"retained bytes");
    releasePin(consumer,rx,pinned);
    require(producer.allocate(producer.capacity(),whole),"pin not released");
    producer.abort(whole);
    {PacketBuilder p(producer);require(p.scalar(55),"reserved prefix");
      auto* bytes=p.reserveBlob(1027,4);require(bytes!=nullptr,"borrowed pointer");
      std::memcpy(bytes,payload.data(),payload.size());p.endBlob();
      require(p.scalar(66),"reserved tail");p.publish(w,103,2,42);}
    r.consume([&](const Header& h,const uint8_t* b){
      PacketView p(consumer,rx,h,b);require(p.scalar()==55,"reserved prefix");
      uint32_t n=0;auto* data=p.blob(n);
      require(n==payload.size()&&std::memcmp(data,payload.data(),n)==0&&p.scalar()==66,"reserved contents");
      p.finish();return true;
    },1);
    // Aborted, unpublished builder returns its pages; no packet is emitted.
    {PacketBuilder p(producer);require(p.blob(payload.data(),uint32_t(payload.size())),"abort setup");}
    require(producer.allocate(producer.capacity(),whole),"aborted lease not reclaimed");producer.abort(whole);
    // A failed append may not publish a partial packet.
    {PacketBuilder p(producer);require(p.scalar(7),"failed packet prefix");
      require(!p.blob(nullptr,4),"null blob accepted");
      bool rejected=false;try{p.publish(w,104,3,42);}catch(...){rejected=true;}
      require(rejected,"failed packet published");}
    // Read-side malformed body fails before exposure of an out-of-range pointer.
    uint32_t fake=128;bool rejected=false;
    try{PacketView bad(consumer,rx,{104,Lane::Generic,3,42,4},reinterpret_cast<uint8_t*>(&fake));
      uint32_t n=0;bad.blob(n);}catch(...){rejected=true;}
    require(rejected,"malformed blob accepted");
    std::puts("PSCS_PACKET_CONTRACT_PASS inline/external/borrowed/pin/abort/bounds");
    return 0;
  }catch(const std::exception& e){std::fprintf(stderr,"PSCS_PACKET_CONTRACT_FAIL %s\n",e.what());return 1;}
}
