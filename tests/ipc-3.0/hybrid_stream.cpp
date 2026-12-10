// SPDX-License-Identifier: MIT
// Standalone hybrid ordering experiment, not a production D3D9 protocol.
#include "ipc_full/upload_pool.h"
#include "pscs_fixed_stream.h"
#include <array>
#include <cstdio>
#include <exception>
#include <memory>
#include <thread>
#ifndef _WIN32
#include <ctime>
#endif
using namespace ldb_ipc_v2;
using namespace ldb_full;
using namespace ldb_pscs;
using Wire=std::array<uint32_t,8>;
constexpr uint32_t Bytes=1024, UploadBudget=2*1024*1024;
void check(bool b,const char* why){if(!b)throw std::runtime_error(why);}
uint64_t ns(){return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(
  std::chrono::steady_clock::now().time_since_epoch()).count());}
uint64_t cpuNs(){
#ifdef _WIN32
  FILETIME a{},b{},k{},u{};
  check(GetProcessTimes(GetCurrentProcess(),&a,&b,&k,&u)!=FALSE,"process CPU");
  return (((uint64_t(k.dwHighDateTime)<<32)|k.dwLowDateTime)+
    ((uint64_t(u.dwHighDateTime)<<32)|u.dwLowDateTime))*100;
#else
  timespec t{};check(clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&t)==0,"process CPU");
  return uint64_t(t.tv_sec)*1000000000+uint64_t(t.tv_nsec);
#endif
}
uint32_t token(uint32_t tid,uint32_t index){return (tid*0x9e3779b9u)^(index*17u+91u);}
uint32_t kind(bool mixed,uint32_t i){
  return !mixed?0u:i%127u==126u?2u:i%31u==30u?1u:0u;
}
std::unique_ptr<Channel> open(const std::string& name,const Config& cfg,bool create){
  const auto t=milliseconds();
  for(;;){
    try{return std::make_unique<Channel>(name,cfg,create);}
    catch(...){if(create||milliseconds()-t>5000)throw;
      std::this_thread::sleep_for(std::chrono::milliseconds(1));}
  }
}
class Gate {
  std::mutex mutex;
  std::atomic_flag busy=ATOMIC_FLAG_INIT;
  const std::string mode;
public:
  explicit Gate(std::string m):mode(std::move(m)){}
  void lock(){
    if(mode=="single")return; // Only permitted for an externally fixed single caller.
    if(mode=="mutex"){mutex.lock();return;}
    if(!busy.test_and_set(std::memory_order_acquire))return;
    const auto start=milliseconds();
    uint32_t spins=0;
    while(busy.test_and_set(std::memory_order_acquire)){
      if(++spins%128==0){
        if(milliseconds()-start>=5000)throw std::runtime_error("producer gate deadline");
        std::this_thread::yield();
      }else pauseCpu();
    }
  }
  void unlock(){
    if(mode=="mutex")mutex.unlock();
    else if(mode=="atomic")busy.clear(std::memory_order_release);
  }
};
int main(int argc,char** argv){
  std::unique_ptr<Channel> forward,reverse;
  try{
    check(argc==8,"role session gate threads per_thread batch workload");
    const std::string role=argv[1],name=std::string("pscs-hybrid-")+argv[2],
      mode=argv[3],workload=argv[7];
    const bool client=role=="client",mixed=workload=="mixed";
    check(client||role=="host","role");
    check(mode=="single"||mode=="mutex"||mode=="atomic","gate");
    check(mixed||workload=="scalar","workload");
    auto number=[&](int i){const auto n=std::stoull(argv[i]);check(n<=10000000,"argument");return uint32_t(n);};
    const auto threads=number(4),per=number(5),batch=number(6);
    check((threads==1||threads==2||threads==4)&&per&&
      (batch==1||batch==8||batch==32)&&(mode!="single"||threads==1),"limits");
    const uint32_t count=threads*per;
    Config cfg;cfg.blockCount=64;cfg.blockBytes=4096;cfg.build[0]^=0x50534335u;
    forward=open(name+"-commands",cfg,client);
    cfg.direction=1;reverse=open(name+"-replies",cfg,client);
    UploadPool pool(name+"-pool",UploadBudget,client,cfg);
    std::array<uint8_t,Bytes> payload{};
    for(uint32_t i=0;i<Bytes;++i)payload[i]=uint8_t(i*13u+7u);
    uint32_t uid=0,uploads=0,rpcs=0;
    uint64_t begin=0,cpu0=0,end=0;
    if(client){
      FixedWriter w(*forward,sizeof(Wire),batch,128);
      Reader replies(*reverse,5000,128);
      const auto ready=milliseconds();
      while(!forward->shared().cold.consumerPid.load(std::memory_order_acquire)||
            !reverse->shared().cold.producerPid.load(std::memory_order_acquire)){
        check(milliseconds()-ready<5000,"startup");pauseCpu();
      }
      Gate gate(mode);
      auto waitReply=[&](uint32_t id,uint32_t value){
        check(replies.consume([&](Message& m){
          uint32_t v=0;return m.header.command==5&&m.header.uid==id&&m.scalar(v)&&v==value;
        })==Result::Success,"ordered reply");
      };
      auto submit=[&](uint32_t tid,uint32_t index,uint32_t op){
        std::lock_guard<Gate> hold(gate);
        check(forward->healthy()&&reverse->healthy(),"session fault");
        const uint32_t id=uid++,value=token(tid,index);
        Wire record{op,tid,index,0,0,0,0,value};
        if(op==1){
          Descriptor d{};
          if(!pool.allocate(Bytes,d)){
            w.flush();Metrics m;bool allocated=false;
            const auto result=forward->wait(true,[&]{
              return !forward->healthy(std::memory_order_seq_cst)||
                forward->shared().cold.consumerClosed.load(std::memory_order_seq_cst)||
                allocated||(allocated=pool.allocate(Bytes,d));
            },5000,128,forward->shared().cold.consumerPid.load(),m);
            check(result==Result::Success&&allocated&&forward->healthy(),"upload credit");
          }
          auto* p=pool.pointer(d);std::memcpy(p,payload.data(),Bytes);
          std::memcpy(p,&value,sizeof(value));d.bytes=Bytes;pool.publish(d);
          record[3]=d.slot;record[4]=d.generation;record[5]=d.offset;record[6]=d.bytes;
          ++uploads;
        }else if(op==0){
          record[3]=value^0x1234u;record[4]=index%4u;record[5]=32u;
        }
        w.append(id,reinterpret_cast<const uint8_t*>(record.data()));
        if(op!=0)w.flush(); // external and control are semantic boundaries
        if(op==2||op==3){waitReply(id,value);if(op==2)++rpcs;}
      };
      std::atomic<bool> go{false};
      std::atomic<uint32_t> registered{0};
      std::mutex failureMutex;std::exception_ptr failure;
      auto worker=[&](uint32_t tid){
        try{
          registered.fetch_add(1,std::memory_order_release);
          while(!go.load(std::memory_order_acquire))pauseCpu();
          for(uint32_t i=0;i<per;++i)submit(tid,i,kind(mixed,i));
        }catch(...){
          forward->fault(Fault::Handler);reverse->fault(Fault::Handler);
          std::lock_guard<std::mutex> hold(failureMutex);
          if(!failure)failure=std::current_exception();
        }
      };
      if(threads==1){
        begin=ns();cpu0=cpuNs();go.store(true,std::memory_order_release);worker(0);
      }else{
        std::vector<std::thread> workers;workers.reserve(threads);
        try{for(uint32_t i=0;i<threads;++i)workers.emplace_back(worker,i);}
        catch(...){
          forward->fault(Fault::Handler);reverse->fault(Fault::Handler);
          go.store(true,std::memory_order_release);
          for(auto& t:workers)t.join();throw;
        }
        while(registered.load(std::memory_order_acquire)!=threads)pauseCpu();
        begin=ns();cpu0=cpuNs();go.store(true,std::memory_order_release);
        for(auto& t:workers)t.join();
      }
      if(failure)std::rethrow_exception(failure);
      // Ordered end fence, not included in logical workload count.
      submit(threads,0,3);
      const auto target=forward->shared().producer.published.load(std::memory_order_acquire);
      Metrics m;
      check(forward->wait(true,[&]{return !forward->healthy(std::memory_order_seq_cst)||
        forward->shared().consumer.completed.load(std::memory_order_seq_cst)==target;
      },5000,128,forward->shared().cold.consumerPid.load(),m)==Result::Success&&
        forward->healthy()&&forward->shared().consumer.completed.load()==target,"end completion");
      end=ns();
    }else{
      Writer replies(*reverse,5000,128);
      FixedReader r(*forward,sizeof(Wire),128);
      std::array<uint32_t,4> expected{};
      begin=ns();cpu0=cpuNs();
      while(uid<count+1){
        r.consume([&](uint32_t id,uint32_t seq,const uint8_t* p,uint32_t size){
          Wire a{};if(size!=sizeof(a)||id!=uid||seq!=uid)return false;
          std::memcpy(a.data(),p,sizeof(a));
          const auto op=a[0],tid=a[1],index=a[2],value=a[7];
          if(value!=token(tid,index))return false;
          if(uid==count){
            if(op!=3||tid!=threads||index||a[3]||a[4]||a[5]||a[6])return false;
            for(uint32_t t=0;t<threads;++t)if(expected[t]!=per)return false;
          }else{
            if(tid>=threads||index!=expected[tid]||index>=per||op!=kind(mixed,index))return false;
            ++expected[tid];
            if(op==0){
              if(a[3]!=(value^0x1234u)||a[4]!=index%4u||a[5]!=32u||a[6])return false;
            }else if(op==1){
              Descriptor d{a[3],a[4],a[5],a[6]};if(d.bytes!=Bytes)return false;
              const auto* bytes=pool.acquire(d);uint32_t first=0;std::memcpy(&first,bytes,sizeof(first));
              if(first!=value||std::memcmp(bytes+sizeof(first),payload.data()+sizeof(first),Bytes-sizeof(first)))return false;
              if(!pool.release(d)||!forward->notifyCredits())return false;
              ++uploads;
            }else if(op==2){
              if(a[3]||a[4]||a[5]||a[6])return false;
              ++rpcs;
            }else return false;
          }
          // Single ordered Host owner validates preceding records before replying.
          if(op==2||op==3){
            auto e=replies.begin(5,0,id,4);
            if(!e.valid()||!e.scalar(value)||e.finish()!=Result::Success)return false;
          }
          ++uid;return true;
        },count+1-uid);
      }
      end=ns();
    }
    check(uid==count+1,"logical count");
    std::printf("{\"role\":\"%s\",\"bits\":%u,\"count\":%u,\"uploads\":%u,\"rpcs\":%u,"
      "\"wall_ns\":%llu,\"cpu_ns\":%llu,\"mapping_bytes\":%u}\n",
      role.c_str(),unsigned(sizeof(void*)*8),count,uploads,rpcs,
      (unsigned long long)(end-begin),(unsigned long long)(cpuNs()-cpu0),
      forward->bytes()+reverse->bytes()+UploadBudget);
    return 0;
  }catch(const std::exception& e){
    if(forward)forward->fault(Fault::Handler);
    if(reverse)reverse->fault(Fault::Handler);
    std::fprintf(stderr,"PSCS_HYBRID_FAIL %s\n",e.what());return 1;
  }
}
