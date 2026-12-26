// SPDX-License-Identifier: MIT
// Included by the mechanically extracted v1.3.7 transport fixture.
// One device, one producer, scalar state commands only; no actual D3D9 calls.
#include "pscs_fixed_stream.h"
#include <array>
#include <memory>

namespace pscs_matched {
using Device=Bridge<BridgeId::Device>;
using Words=std::array<uint32_t,6>;
constexpr uint32_t Warm=8192;
void check(bool b,const char* why){if(!b)throw std::runtime_error(why);}
uint64_t nowNs(){
  return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(
      std::chrono::steady_clock::now().time_since_epoch()).count());
}
uint64_t cycles(){
  ULONG64 v=0;check(QueryThreadCycleTime(GetCurrentThread(),&v)!=FALSE,"thread cycles");return v;
}
class Signal {
  HANDLE h=nullptr;
public:
  explicit Signal(const std::wstring& name){
    h=CreateEventW(nullptr,TRUE,FALSE,name.c_str());check(h!=nullptr,"fixture signal");
  }
  ~Signal(){if(h)CloseHandle(h);}
  Signal(const Signal&)=delete;
  void set(){check(SetEvent(h)!=FALSE,"signal set");}
  void wait(){check(WaitForSingleObject(h,15000)==WAIT_OBJECT_0,"signal deadline");}
};
struct Signals {
  Signal ready,warmDone,start,done;
  explicit Signals(const std::wstring& base)
    :ready(base+L"-ready"),warmDone(base+L"-warm"),start(base+L"-start"),done(base+L"-done"){}
};
Words command(uint32_t uid,bool mixed){
  if(mixed&&(uid&1u)){
    return {uint32_t(Commands::IDirect3DDevice9Ex_SetStreamSource),42u,
      uid%4u,100u+uid%31u,(uid%16u)*32u,32u};
  }
  return {uint32_t(Commands::IDirect3DDevice9Ex_SetRenderState),42u,7u,(uid>>1)&1u,0u,0u};
}
bool streamSource(const Words& a){
  return a[0]==uint32_t(Commands::IDirect3DDevice9Ex_SetStreamSource);
}
struct Measure {
  uint64_t submit=0,complete=0,threadCycles=0;
};
template<class Run,class Flush> Measure drive(bool client,Signals& s,uint32_t count,Run run,Flush flush){
  if(client)s.ready.wait();else s.ready.set();
  run(0,Warm);flush();
  if(client){s.warmDone.wait();}else{s.warmDone.set();s.start.wait();}
  const auto c0=cycles(),t0=nowNs();
  if(client)s.start.set();
  run(Warm,count);flush();
  const auto t1=nowNs(),c1=cycles();
  if(client)s.done.wait();else s.done.set();
  return {t1-t0,nowNs()-t0,c1-c0};
}
Measure production(bool client,Signals& signals,uint32_t count,uint32_t batch,bool mixed){
  constexpr size_t memory=2*1024*1024;
#ifdef REMIX_BRIDGE_CLIENT
  WriterChannel dw("DeviceClient2Server",memory,256,32768);
  ReaderChannel dr("DeviceServer2Client",memory,256,32768);
  dw.commands->configureBatch(batch,true);
  check(dw.commands->batchSize()==batch,"production gear");
#else
  ReaderChannel dr("DeviceClient2Server",memory,256,32768);
  WriterChannel dw("DeviceServer2Client",memory,256,32768);
  (void)batch;
#endif
  Device::install(&dw,&dr);
  auto run=[&](uint32_t base,uint32_t n){
    for(uint32_t uid=base;uid<base+n;++uid){
      const auto a=command(uid,mixed);
#ifdef REMIX_BRIDGE_CLIENT
      ldb_c32::ApiEntryScope entry;
      if(streamSource(a)){
        Device::Command c(Commands::IDirect3DDevice9Ex_SetStreamSource,a[1],0,
            bridge_data::fields(a[2],a[3],a[4],a[5]));
        check(c.get_uid()==uid&&c.finish()==bridge_util::Result::Success,"source submit");
      }else{
        Device::Command c(Commands::IDirect3DDevice9Ex_SetRenderState,a[1],0,
            bridge_data::fields(a[2],a[3]));
        check(c.get_uid()==uid&&c.finish()==bridge_util::Result::Success,"state submit");
      }
#else
      check(Device::waitForCommand(Commands::Bridge_Any,5000)==bridge_util::Result::Success,"production receive");
      auto h=Device::pop_front();
      check(uint32_t(h.command)==a[0]&&h.pHandle==a[1]&&Device::get_data()==uid,"production header/uid");
      if(streamSource(a)){
        const auto p=Device::get_packet<4>(false);
        for(uint32_t j=0;j<4;++j)check(p.fields[j]==a[j+2],"source fields");
      }else{
        const auto p=Device::get_packet<2>(false);
        for(uint32_t j=0;j<2;++j)check(p.fields[j]==a[j+2],"state fields");
      }
      Device::end_read_data();
#endif
    }
  };
  auto flush=[&]{
#ifdef REMIX_BRIDGE_CLIENT
    check(Device::flushCommands(),"production flush");
#endif
  };
  return drive(client,signals,count,run,flush);
}
Measure fixed(bool client,const std::string& name,Signals& signals,uint32_t count,
    uint32_t batch,bool mixed,bool locked){
  using namespace ldb_pscs;
  ldb_ipc_v2::Config cfg;cfg.blockCount=64;cfg.blockBytes=4096;
  cfg.build[0]^=0x50534334u;
  std::unique_ptr<ldb_ipc_v2::Channel> ch;
  const auto setup=ldb_ipc_v2::milliseconds();
  while(!ch){
    try{ch.reset(new ldb_ipc_v2::Channel("pscs-matched-"+name,cfg,client));}
    catch(...){
      if(client||ldb_ipc_v2::milliseconds()-setup>5000)throw;
      std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
  }
  std::unique_ptr<FixedWriter> w;std::unique_ptr<FixedReader> r;
  if(client)w.reset(new FixedWriter(*ch,sizeof(Words),batch,128));
  else r.reset(new FixedReader(*ch,sizeof(Words),128));
  std::mutex mutex;
  auto run=[&](uint32_t base,uint32_t n){
    if(client){
      for(uint32_t uid=base;uid<base+n;++uid){
        const auto a=command(uid,mixed);
        auto append=[&]{w->append(uid,reinterpret_cast<const uint8_t*>(a.data()));};
        if(locked){std::lock_guard<std::mutex> lock(mutex);append();}
        else append();
      }
    }else{
      uint32_t uid=base;
      while(uid<base+n)r->consume([&](uint32_t id,uint32_t seq,const uint8_t* p,uint32_t bytes){
        const auto a=command(uid,mixed);
        if(id!=uid||seq!=uid||bytes!=sizeof(Words)||std::memcmp(p,a.data(),sizeof(Words)))return false;
        ++uid;return true;
      },base+n-uid);
    }
  };
  auto flush=[&]{if(client)w->flush();};
  try{return drive(client,signals,count,run,flush);}
  catch(...){ch->fault(ldb_ipc_v2::Fault::Handler);throw;}
}
}
int wmain(int argc,wchar_t** argv){
  using namespace pscs_matched;
  try{
    check(argc==6,"GUID variant workload count batch");
    const std::wstring wide=argv[1],variant=argv[2],workload=argv[3];
    const std::string name(wide.begin(),wide.end());
    const auto n=std::stoull(argv[4]),b=std::stoull(argv[5]);
    check(n>0&&n<10000000&&(b==1||b==8||b==32),"limits");
    check(variant==L"production"||variant==L"fixed-lock"||variant==L"fixed-spsc","variant");
    check(workload==L"state"||workload==L"mixed","workload");
#ifdef REMIX_BRIDGE_CLIENT
    constexpr bool client=true;
#else
    constexpr bool client=false;
#endif
    check(gUniqueIdentifier.setGuid(&argv[1]),"GUID");
    Signals signals(L"Local\\LDB-PSCS-Matched-"+wide);
    const auto m=variant==L"production"?production(client,signals,uint32_t(n),uint32_t(b),workload==L"mixed"):
      fixed(client,name,signals,uint32_t(n),uint32_t(b),workload==L"mixed",variant==L"fixed-lock");
    std::printf("{\"role\":\"%s\",\"bits\":%u,\"count\":%llu,\"submit_ns\":%llu,"
      "\"complete_ns\":%llu,\"cycles\":%llu}\n",client?"client":"host",unsigned(sizeof(void*)*8),
      (unsigned long long)n,(unsigned long long)m.submit,(unsigned long long)m.complete,
      (unsigned long long)m.threadCycles);
    return 0;
  }catch(const std::exception& e){std::fprintf(stderr,"PSCS_MATCHED_FAIL %s\n",e.what());return 1;}
}
