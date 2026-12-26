// SPDX-License-Identifier: MIT
#include "ipc_full/upload_pool.h"
#include <cstdio>
#include <vector>
using namespace ldb_full;
using namespace ldb_ipc_v2;
void check(bool b,const char* msg){if(!b)throw std::runtime_error(msg);}
int main(){
  try{
    Config cfg;
    const std::string name="pscs-pool-contract-"+std::to_string(processId())+"-"+std::to_string(milliseconds());
    constexpr uint32_t budget=2*1024*1024;
    UploadPool producer(name,budget,true,cfg),consumer(name,budget,false,cfg);
    auto alloc=[&](uint32_t size){Descriptor d{};check(producer.allocate(size,d),"alloc");return d;};
    auto publish=[&](Descriptor& d,uint32_t bytes,uint8_t tag){
      std::memset(producer.pointer(d),tag,bytes);d.bytes=bytes;producer.publish(d);
      const auto* p=consumer.acquire(d);for(uint32_t i=0;i<bytes;++i)check(p[i]==tag,"payload");
    };
    // Borrowed pointer cannot relocate while the adjacent span is occupied.
    auto a=alloc(PageBytes);auto b=alloc(PageBytes);
    check(a.offset+PageBytes==b.offset,"adjacent setup");
    std::memset(producer.pointer(a),0x6b,PageBytes);a.bytes=PageBytes;
    check(!producer.grow(a,2*PageBytes,true),"borrowed grow relocated");
    const auto old=a.offset;
    check(producer.grow(a,2*PageBytes,false),"unborrowed relocation");
    check(a.offset!=old&&producer.pointer(a)[PageBytes-1]==0x6b,"relocation data");
    producer.abort(b);producer.abort(a);
    // Full capacity, retain, release out of order, exhaustion and stale descriptor.
    std::vector<Descriptor> all;
    while(true){Descriptor d{};if(!producer.allocate(PageBytes,d))break;
      publish(d,PageBytes,uint8_t(all.size()));all.push_back(d);}
    check(all.size()==producer.capacity()/PageBytes,"full page capacity");
    auto retained=all.front();consumer.retain(retained);
    check(!consumer.release(retained),"premature release");
    for(size_t i=all.size();i-->1;)check(consumer.release(all[i]),"out of order release");
    Descriptor whole{};
    check(!producer.allocate(producer.capacity(),whole),"retained range overwritten");
    check(consumer.release(retained),"final retained release");
    check(producer.allocate(producer.capacity(),whole),"coalesced capacity");
    check(whole.offset==0,"whole pool offset");
    producer.abort(whole);
    bool rejected=false;try{consumer.acquire(retained);}catch(...){rejected=true;}
    check(rejected,"stale descriptor accepted");
    // Slot exhaustion distinct from page exhaustion (large pool).
    const auto name2=name+"-slots";
    UploadPool p2(name2,8*1024*1024,true,cfg),c2(name2,8*1024*1024,false,cfg);
    all.clear();
    for(uint32_t i=0;i<Slots;++i){
      Descriptor d{};check(p2.allocate(1,d),"slot allocate");p2.pointer(d)[0]=uint8_t(i);
      d.bytes=1;p2.publish(d);check(c2.acquire(d)[0]==uint8_t(i),"slot payload");all.push_back(d);
    }
    check(!p2.allocate(1,whole),"slot bound");
    for(uint32_t i=0;i<Slots;i+=2)check(c2.release(all[i]),"even release");
    for(uint32_t i=0;i<Slots/2;++i){Descriptor d{};check(p2.allocate(1,d),"slot reuse");p2.abort(d);}
    for(uint32_t i=1;i<Slots;i+=2)check(c2.release(all[i]),"odd release");
    check(p2.allocate(p2.capacity(),whole),"post-slot full capacity");p2.abort(whole);
    std::printf("PSCS_POOL_CONTRACT_PASS object_bytes=%zu bits=%u\n",sizeof(UploadPool),unsigned(sizeof(void*)*8));
    return 0;
  }catch(const std::exception& e){std::fprintf(stderr,"PSCS_POOL_CONTRACT_FAIL %s\n",e.what());return 1;}
}
