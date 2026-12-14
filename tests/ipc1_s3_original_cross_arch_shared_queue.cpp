// SPDX-License-Identifier: MIT
// Real TWO PROCESS Windows x86 writer -> x64 reader. Executes unmodified
// NVIDIA 9aa74f8 original AtomicCircularQueue and CircularBuffer headers.
// This is a test-only minimal Windows mapping adapter, NOT the original
// IpcChannel/CreateDevice/L4D2/D3D9 Lock/Unlock integrated Client/Host.
#include <windows.h>
#include <array>
#include <atomic>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <exception>
#include <new>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
namespace Commands {
enum D3D9Command: uint16_t { Bridge_Invalid=0, Bridge_S3_Test=13 };
}
struct Header {
  Commands::D3D9Command command=Commands::Bridge_Invalid;
  uint16_t flags=0;
  uint32_t uid=0;
};
static_assert(sizeof(Header)==8,"cross-arch transport header width drift");
struct GlobalOptions {
  static DWORD getCommandTimeout() noexcept { return 200; }
};
#include "util_circularqueue.h"
#include "util_atomiccircularqueue.h"
#include "util_circularbuffer.h"
namespace bridge_util {
void Logger::errLogMessageBoxAndExit(const std::string& s) {
  throw std::runtime_error("ORIGINAL_UPSTREAM_FATAL_OVERSIZE: "+s);
}
}
namespace {
using W=bridge_util::AtomicCircularQueue<Header,bridge_util::Accessor::Writer>;
using R=bridge_util::AtomicCircularQueue<Header,bridge_util::Accessor::Reader>;
using bridge_util::Result;
constexpr uint32_t kSlots=8,kDataWords=256,kNormal=1300,kInitialFull=7;
constexpr uint32_t kStartUid=4000;
constexpr size_t kCommandBytes=1024;
constexpr size_t kDataBytes=kDataWords*4;
struct alignas(128) Mapping {
  std::atomic<uint32_t> ready{0};
  std::atomic<uint32_t> ackUid{0};
  std::atomic<uint32_t> ackDigest{0};
  std::atomic<uint32_t> hostError{0};
  std::atomic<uint32_t> writerDone{0};
  alignas(128) unsigned char commands[kCommandBytes]{};
  alignas(64) unsigned char data[kDataBytes]{};
};
static_assert(alignof(Mapping)==128,"shared mapping alignment drift");
static_assert(offsetof(Mapping,commands)%128==0,"wrong original command queue alignment");
static_assert(offsetof(Mapping,data)%64==0,"wrong original DataQueue alignment");
static_assert(sizeof(std::atomic<uint32_t>)==4,"cross-arch atomic size drift");
// Original getExtraMemoryRequirements() is not constexpr; check at runtime.
static_assert(kCommandBytes>=256+kSlots*sizeof(Header),
              "original command ring static memory upper bound");
void demand(bool b,const char* why){if(!b)throw std::runtime_error(why);}
struct Handle {
 HANDLE h=nullptr;
 explicit Handle(HANDLE n=nullptr):h(n){}
 ~Handle(){if(h)CloseHandle(h);}
 Handle(const Handle&)=delete;
 Handle& operator=(const Handle&)=delete;
};
struct View {
 void* p=nullptr;
 explicit View(void* v=nullptr):p(v){}
 ~View(){if(p)UnmapViewOfFile(p);}
 View(const View&)=delete;
 View& operator=(const View&)=delete;
 Mapping* get()const{return reinterpret_cast<Mapping*>(p);}
};
std::wstring widen(const std::string& s){
 demand(!s.empty()&&s.size()<80,"invalid test name length");
 for(char c:s)demand((c>='0'&&c<='9')||(c>='A'&&c<='Z')||
                     (c>='a'&&c<='z')||c=='_'||c=='-',"invalid test name");
 return std::wstring(s.begin(),s.end());
}
std::wstring objectName(const std::wstring& n,const wchar_t* tail){
 return L"Local\\LDB_IPC1_S3_"+n+L"_"+tail;
}
std::vector<uint8_t> payload(uint32_t uid){
 constexpr uint32_t lengths[]{1,3,4,5,7,31,32,33,63,64,96,127,254,257,17,19};
 auto len=lengths[uid%16];
 std::vector<uint8_t> b(len);
 for(size_t j=0;j<len;++j)
  b[j]=static_cast<uint8_t>((uid*29u+j*17u+(j>>3u))&255u);
 return b;
}
uint32_t digest(const uint8_t* d,size_t n) {
 uint32_t v=2166136261u;
 for(size_t i=0;i<n;++i){v^=d[i];v*=16777619u;}
 return v;
}
void waitSignal(HANDLE e,DWORD ms,const char* msg){
 demand(WaitForSingleObject(e,ms)==WAIT_OBJECT_0,msg);
}
void producer(Mapping* m,HANDLE ready,HANDLE ack){
 demand(W::getExtraMemoryRequirements()+kSlots*sizeof(Header)<=kCommandBytes,
        "original source-defined command queue insufficient shared area");
 W cmd("S3-Original-NVIDIA-MappedCommand",m->commands,kCommandBytes,kSlots);
 bridge_util::DataQueue data("S3-Original-NVIDIA-MappedData",
    bridge_util::Accessor::Writer,m->data,kDataBytes,0);
 // Fill exactly N-1 real original SPSC slots before host is unblocked.
 for(uint32_t i=0;i<kInitialFull;++i)
  demand(cmd.push({Commands::Bridge_S3_Test,0,kStartUid+i})==Result::Success,
         "initial full 7/8 real original command ring");
 demand(cmd.push({Commands::Bridge_S3_Test,0,3999})==Result::Failure,
        "original ring full must reject eighth header after finite 200ms");
 m->ready.store(1,std::memory_order_release);
 demand(SetEvent(ready)!=0,"signal x86 writer start");
 waitSignal(ack,9000,"x64 host did not drain original full command ring");
 demand(m->ackUid.load(std::memory_order_acquire)==kStartUid+6,
        "x86 initial full queue ack UID mismatch");
 demand(m->hostError.load()==0,"host error in original initial full ring");
 // Exactly one outstanding payload: original DataQueue has no own atomic
 // command count, so the real original atomic command publishes visibility.
 bool commandWrap=false,dataWrap=false;
 auto* commandProduced=reinterpret_cast<std::atomic<uint32_t>*>(
     m->commands+128);
 uint32_t oldCommand=commandProduced->load(std::memory_order_acquire);
 size_t oldData=0;
 for(uint32_t i=0;i<kNormal;++i){
   const auto uid=kStartUid+kInitialFull+i;
   const auto bytes=payload(uid);
   demand(data.push(bytes.size(),bytes.data())==Result::Success,
          "original data circular buffer payload write failed");
   size_t newData=data.get_pos();
   dataWrap|=newData<oldData;oldData=newData;
   demand(cmd.push({Commands::Bridge_S3_Test,0,uid})==Result::Success,
          "original command publish after data write");
   const auto newCommand=commandProduced->load(std::memory_order_acquire);
   commandWrap|=newCommand<oldCommand;oldCommand=newCommand;
   waitSignal(ack,6000,"cross-arch FIFO ack timeout");
   demand(m->hostError.load()==0,"x64 Host detected blob corruption/UID");
   demand(m->ackUid.load(std::memory_order_acquire)==uid,
          "cross-arch FIFO UID mismatch");
   demand(m->ackDigest.load(std::memory_order_acquire)==
          digest(bytes.data(),bytes.size()),"cross-arch checksum mismatch");
 }
 demand(commandWrap && dataWrap,"physical command+data cursor wrap never observed");
 m->writerDone.store(1,std::memory_order_release);
 demand(SetEvent(ready)!=0,"signal x86 writer terminal");
 std::puts("IPC1_S3_UNMODIFIED_NVIDIA_REAL_X86_WRITER_PASS"
           " physical_shared_mapping=1 cross_arch=1 original_full_n_minus_one=1"
           " original_cmd_wrap=1 original_data_wrap=1"
           " exact_uid_acks=1300 payload_digest=1300"
           " original_ipcchannel=0 d3d9_lock=0 game_pixels=0");
}
void consumer(Mapping* m,HANDLE ready,HANDLE ack){
 // Writer constructs the original ring atomics in the true named mapping.
 waitSignal(ready,10000,"x86 writer never filled original shared ring");
 demand(m->ready.load(std::memory_order_acquire)==1,"mapped ready not visible");
 R cmd("S3-Original-NVIDIA-MappedCommand",m->commands,kCommandBytes,kSlots);
 bridge_util::DataQueue data("S3-Original-NVIDIA-MappedData",
    bridge_util::Accessor::Reader,m->data,kDataBytes,0);
 Result result=Result::Failure;
 for(uint32_t i=0;i<kInitialFull;++i){
   const Header h=cmd.pull(result,5000);
   demand(result==Result::Success && h.uid==kStartUid+i,
          "x64 original full queue order corruption");
 }
 m->ackUid.store(kStartUid+6,std::memory_order_release);
 demand(SetEvent(ack)!=0,"signal full queue consumed");
 for(uint32_t i=0;i<kNormal;++i) {
   const uint32_t uid=kStartUid+kInitialFull+i;
   const Header h=cmd.pull(result,5000);
   if(result!=Result::Success||h.uid!=uid||h.command!=Commands::Bridge_S3_Test) {
     m->hostError.store(10,std::memory_order_release);
     throw std::runtime_error("real x64 FIFO original ring missing/wrong UID");
   }
   void* bytes=nullptr;
   const uint32_t actual=data.pull(&bytes);
   const auto correct=payload(uid);
   if(actual!=correct.size() || !bytes ||
      std::memcmp(bytes,correct.data(),actual)!=0){
     m->hostError.store(20,std::memory_order_release);
     throw std::runtime_error("real x64 data original ring corruption");
   }
   m->ackDigest.store(digest(static_cast<const uint8_t*>(bytes),actual),
                      std::memory_order_release);
   m->ackUid.store(uid,std::memory_order_release);
   demand(SetEvent(ack)!=0,"signal x64 verified host receipt");
 }
 demand(cmd.isEmpty(),"original Host command ring must end empty");
 waitSignal(ready,6000,"x86 writer did not signal terminal");
 demand(m->writerDone.load(std::memory_order_acquire)==1,"writer terminal missing");
 std::puts("IPC1_S3_UNMODIFIED_NVIDIA_REAL_X64_HOST_PASS"
           " physical_shared_mapping=1 cross_arch=1 original_spsc_queue=1"
           " original_dataqueue=1 true_host_receives=1307"
           " exact_uid_data_digest=1300 exit0=1"
           " original_ipcchannel=0 d3d9_lock=0 game_pixels=0");
}
void reader(const std::wstring& name){
 const auto mappingName=objectName(name,L"Memory");
 Handle map,evReady,evAck;
 for(int i=0;i<120 && !map.h;++i){
   map.h=OpenFileMappingW(FILE_MAP_ALL_ACCESS,FALSE,mappingName.c_str());
   if(!map.h)Sleep(50);
 }
 demand(map.h!=nullptr,"x86 writer mapping not created");
 evReady.h=OpenEventW(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,
                    objectName(name,L"Ready").c_str());
 evAck.h=OpenEventW(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,
                    objectName(name,L"Ack").c_str());
 demand(evReady.h&&evAck.h,"x64 reader cannot open original shared event");
 View view(MapViewOfFile(map.h,FILE_MAP_ALL_ACCESS,0,0,sizeof(Mapping)));
 demand(view.p,"x64 reader cannot map original OS memory");
 consumer(view.get(),evReady.h,evAck.h);
}
void writer(const std::wstring& name){
 const auto mappingName=objectName(name,L"Memory");
 Handle map(CreateFileMappingW(INVALID_HANDLE_VALUE,nullptr,
                  PAGE_READWRITE,0,sizeof(Mapping),mappingName.c_str()));
 demand(map.h&&GetLastError()!=ERROR_ALREADY_EXISTS,"mapping name collision");
 View view(MapViewOfFile(map.h,FILE_MAP_ALL_ACCESS,0,0,sizeof(Mapping)));
 demand(view.p,"x86 writer mapping failed");
 new(view.p)Mapping{};
 Handle ready(CreateEventW(nullptr,FALSE,FALSE,objectName(name,L"Ready").c_str()));
 Handle ack(CreateEventW(nullptr,FALSE,FALSE,objectName(name,L"Ack").c_str()));
 demand(ready.h&&ack.h,"shared named event creation failed");
 producer(view.get(),ready.h,ack.h);
}
}
int main(int argc,char** argv){
 try{
   demand(argc==3,"usage: native --writer|--reader unique-ASCII-test-name");
   const auto n=widen(argv[2]);
   if(std::strcmp(argv[1],"--writer")==0)writer(n);
   else if(std::strcmp(argv[1],"--reader")==0)reader(n);
   else throw std::runtime_error("unknown role");
   return 0;
 }catch(const std::exception& e){
   std::fprintf(stderr,"IPC1_S3_CROSS_ARCH_UNMODIFIED_NVIDIA_FAILURE %s\n",e.what());
   return 7;
 }
}
