// SPDX-License-Identifier: MIT
// Native cross-process contract: bounded upload backpressure and independent
// concurrent reply ownership. Not a game session or graphics FPS benchmark.
#include "pscs-core/packet.h"
#include "pscs-core/replies.h"
#include <cstdio>
#include <exception>
#include <memory>
#include <thread>
#include <vector>
using namespace pscs_core;
constexpr uint32_t PoolBytes=2*1024*1024,Threads=4,Rounds=128;
constexpr uint16_t Upload=101,Request=102,Response=103;
std::unique_ptr<Channel> connect(const std::string& n,const ldb_ipc_v2::Config& c,bool create){
  const auto start=ldb_ipc_v2::milliseconds();
  for(;;){try{return std::make_unique<Channel>(n,c,create);}
    catch(...){if(create||ldb_ipc_v2::milliseconds()-start>=5000)throw;
      std::this_thread::sleep_for(std::chrono::milliseconds(1));}}
}
void routerLocalTests(){
  ReplyRouter r;require(r.expect(7,Response,42,4),"register local");
  require(!r.expect(71,Response,42,4),"slot collision");
  uint32_t value=7;
  require(r.deliver({Response,Lane::Control,7,42,4},reinterpret_cast<const uint8_t*>(&value)),"early reply");
  auto got=r.wait(7,100);require(got.bytes==4&&!std::memcmp(got.data.data(),&value,4),"early reply read");
  require(r.expect(71,Response,42,4),"slot reuse");
  require(!r.deliver({Response,Lane::Control,7,42,4},reinterpret_cast<const uint8_t*>(&value)),"stale reply");
  bool rejected=false;try{r.wait(71,100);}catch(...){rejected=true;}
  require(rejected,"fault did not wake waiter");
  ReplyRouter t;require(t.expect(1,Response,42,4),"timeout register");
  rejected=false;try{t.wait(1,5);}catch(...){rejected=true;}
  require(rejected&&!t.expect(2,Response,42,4),"timeout must fail session");
}
int main(int argc,char** argv){
  std::unique_ptr<Channel> fwd,rev;
  try{
    require(argc==3,"role session");
    const bool client=std::string(argv[1])=="client";
    require(client||std::string(argv[1])=="host","role");
    const std::string name="pscs-session-"+std::string(argv[2]);
    ldb_ipc_v2::Config cfg;cfg.blockCount=4;cfg.blockBytes=4096;cfg.build[0]^=BuildTag^0x53455353u;
    fwd=connect(name+"-fwd",cfg,client);cfg.direction=1;rev=connect(name+"-rev",cfg,client);
    UploadPool pool(name+"-pool",PoolBytes,client,cfg);
    const uint32_t big=(pool.capacity()/4)*3-4;
    // Payload fits only once, forcing producer wait while first lease is held.
    std::vector<uint8_t> bytes(big,0x5a);
    uint32_t waitCount=0,replies=0;
    if(client){
      routerLocalTests();
      StreamWriter w(*fwd,8);StreamReader r(*rev);
      UploadWait backpressure(*fwd,w,5000);
      const auto start=ldb_ipc_v2::milliseconds();
      while(!fwd->shared().cold.consumerPid.load(std::memory_order_acquire)||
            !rev->shared().cold.producerPid.load(std::memory_order_acquire)){
        require(ldb_ipc_v2::milliseconds()-start<5000,"session startup");ldb_ipc_v2::pauseCpu();
      }
      for(uint32_t i=0;i<2;++i){
        PacketBuilder p(pool,&backpressure);
        bytes[0]=uint8_t(i);require(p.blob(bytes.data(),big),"backpressure allocation");
        p.publish(w,Upload,i,42);
      }
      waitCount=backpressure.waitCount();require(waitCount>=1,"backpressure was not exercised");
      ReplyRouter router;
      std::mutex submit,errors;
      std::exception_ptr failure;
      auto fault=[&]{
        router.fail();fwd->fault(Fault::Handler);rev->fault(Fault::Handler);
        std::lock_guard<std::mutex> lock(errors);if(!failure)failure=std::current_exception();
      };
      std::atomic<uint32_t> completed{0};
      // Four callers, each waits independently after publishing. One reverse
      // consumer can deliver out of order; no submission mutex held in wait.
      std::thread pump([&]{
        try{
          uint32_t remaining=Threads*Rounds;
          while(remaining)r.consume([&](const Header& h,const uint8_t* p){
            if(!router.deliver(h,p))return false;
            --remaining;return true;
          },remaining);
        }catch(...){fault();}
      });
      std::vector<std::thread> workers;workers.reserve(Threads);
      // Force replies to come from different threads without relying on exact
      // scheduling. Each group is admitted only once all four have registered.
      std::atomic<uint32_t> groupDone{0};
      uint32_t nextUid=2;
      try{
        for(uint32_t tid=0;tid<Threads;++tid)workers.emplace_back([&,tid]{
          try{
            for(uint32_t round=0;round<Rounds;++round){
              uint32_t uid=0,value=round*Threads+tid;
              {
                std::lock_guard<std::mutex> lock(submit);
                require(fwd->healthy()&&rev->healthy(),"session failed");
                uid=nextUid++;
                require(router.expect(uid,Response,42,4),"reply admission");
                w.append({Request,Lane::Control,uid,42,4},&value);
              }
              auto reply=router.wait(uid,5000);
              uint32_t got=0;std::memcpy(&got,reply.data.data(),4);
              require(reply.bytes==4&&got==(value^0x12345678u),"reply owner");
              completed.fetch_add(1,std::memory_order_relaxed);
              groupDone.fetch_add(1,std::memory_order_release);
              const auto t=ldb_ipc_v2::milliseconds();
              while(groupDone.load(std::memory_order_acquire)<(round+1)*Threads){
                require(fwd->healthy()&&ldb_ipc_v2::milliseconds()-t<5000,"group barrier");
                std::this_thread::yield();
              }
            }
          }catch(...){fault();}
        });
      }catch(...){fault();}
      for(auto& thread:workers)thread.join();
      pump.join();
      if(failure)std::rethrow_exception(failure);
      replies=completed.load();require(replies==Threads*Rounds,"reply count");
    }else{
      StreamReader r(*fwd);StreamWriter w(*rev,1);
      uint32_t uid=0;
      for(uint32_t i=0;i<2;++i){
        r.consume([&](const Header& h,const uint8_t* p){
          require(h.opcode==Upload&&h.uid==uid++&&h.object==42,"upload sequence");
          PacketView view(pool,*fwd,h,p);uint32_t n=0;const auto* data=view.blob(n);
          bytes[0]=uint8_t(i);require(n==big&&std::memcmp(data,bytes.data(),n)==0,"upload body");
          if(i==0)std::this_thread::sleep_for(std::chrono::milliseconds(100));
          view.finish();return true;
        },1);
      }
      for(uint32_t round=0;round<Rounds;++round){
        std::array<uint32_t,Threads> ids{},values{};uint32_t n=0,seen=0;
        while(n<Threads)r.consume([&](const Header& h,const uint8_t* p){
          require(h.opcode==Request&&h.lane==Lane::Control&&h.object==42&&h.bytes==4&&h.uid==uid++,"RPC request order");
          uint32_t value=0;std::memcpy(&value,p,4);
          require(value/Threads==round&&!(seen&(1u<<(value%Threads))),"caller ownership");
          seen|=1u<<(value%Threads);ids[n]=h.uid;values[n++]=value^0x12345678u;return true;
        },Threads-n);
        // Host executes in request order, but returns this group's results in
        // reverse order to verify that UID routing, not FIFO, owns replies.
        for(uint32_t j=Threads;j>0;--j){w.append({Response,Lane::Control,ids[j-1],42,4},&values[j-1]);++replies;}
      }
      // Don't close reverse producer before the final response credit.
      const auto last=rev->shared().producer.published.load(std::memory_order_acquire);
      Metrics m;
      require(rev->wait(true,[&]{return !rev->healthy(std::memory_order_seq_cst)||
        rev->shared().consumer.completed.load(std::memory_order_seq_cst)==last;},
        5000,128,rev->shared().cold.consumerPid.load(),m)==ldb_ipc_v2::Result::Success&&
        rev->healthy()&&rev->shared().consumer.completed.load()==last,"reverse completion");
    }
    std::printf("PSCS_SESSION_PASS role=%s bits=%u replies=%u upload_waits=%u mapped_bytes=%u\n",
      client?"client":"host",unsigned(sizeof(void*)*8),replies,waitCount,fwd->bytes()+rev->bytes()+PoolBytes);
    return 0;
  }catch(const std::exception& e){
    if(fwd)fwd->fault(Fault::Handler);
    if(rev)rev->fault(Fault::Handler);
    std::fprintf(stderr,"PSCS_SESSION_FAIL %s\n",e.what());return 1;
  }
}
