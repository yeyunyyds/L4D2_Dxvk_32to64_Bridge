// SPDX-License-Identifier: MIT
// S3 Original NVIDIA 9aa74f8 IpcChannel<Writer/Reader> actual x86/x64
// separate OS processes, original 12-byte Header and native named
// SharedMemory+NamedSemaphore impl. Only test-only global-option timeout
// shim in staging and optional unused Tracy include stub.
// No original util_ipcchannel, queue, shared memory or semaphore algorithm
// edited. No complete BridgeCommand::syncDataQueue/D3D9/game.
#ifndef NOMINMAX
#define NOMINMAX 1
#endif
#include <windows.h>
#include <objbase.h>
#include <array>
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <exception>
#include <stdexcept>
#include <string>
#include <vector>
#include <thread>
#include "util_common.h"
#include "util_commands.h"
#include "util_guid.h"
#include "ipc1_s3_original_timeout_shim.h"
// Genuine upstream util_ipcchannel.h depends on util_circularqueue.h
// having already declared Accessor, and on a visible bridge_util::align.
// These are ambient include-order assumptions from the full Bridge TU.
// Supply them here without touching any upstream NVIDIA file.
#include "util_circularbuffer.h"
using namespace bridge_util;
#include "util_ipcchannel.h"
static_assert(sizeof(Header)==12,"NVIDIA original cross-arch Header must be 12B");
static_assert(offsetof(Header,command)==0 && offsetof(Header,flags)==2 &&
              offsetof(Header,dataOffset)==4 && offsetof(Header,pHandle)==8,
              "NVIDIA original Header offsets changed");
bridge_util::Guid gUniqueIdentifier;
namespace bridge_util {
void Logger::debug(const std::string&) {}
void Logger::info(const std::string&) {}
void Logger::warn(const std::string&) {}
void Logger::err(const std::string& s) {std::fprintf(stderr,"NVIDIA_IPC_LOG_ERR %s\n",s.c_str());}
void Logger::trace(const std::string&) {}
void Logger::errLogMessageBoxAndExit(const std::string& s) {
 throw std::runtime_error("ORIGINAL_NVIDIA_FATAL_OVERSIZE: "+s);
}
}
namespace {
constexpr uint32_t kSlots=8,kPackets=1100,kInitial=7,kFirstUID=19000;
constexpr size_t kMem=1024;
void check(bool ok,const char* why){if(!ok)throw std::runtime_error(why);}
std::vector<uint8_t> bytesFor(uint32_t uid){
 constexpr size_t sizes[]={1,2,3,4,5,7,13,17,31,33,63,64,97,127,191,257};
 const auto n=sizes[uid%16];
 std::vector<uint8_t> d(n);
 for(size_t i=0;i<n;++i)d[i]=uint8_t((uid*19+i*37+(i>>2))&255u);
 return d;
}
uint32_t digest(const void* buf,size_t n){
 uint32_t x=2166136261u;auto b=static_cast<const uint8_t*>(buf);
 for(size_t i=0;i<n;++i){x^=b[i];x*=16777619u;}
 return x;
}
std::wstring wide(const char* s){
 std::wstring w;
 for(size_t i=0;s[i];++i) {
  char c=s[i]; check(w.size()<60 && ((c>='0'&&c<='9')||
  (c>='a'&&c<='z')||(c>='A'&&c<='Z')||c=='-'||c=='_'),
  "unsafe original test channel name");w+=wchar_t(c);
 }
 check(!w.empty(),"empty name");return w;
}
void guidFrom(const char* ascii) {
 check(std::strlen(ascii)==36,"original GUID must be exact 36 chars");
 std::wstring w;for(size_t i=0;ascii[i];++i)w+=wchar_t(ascii[i]);
 wchar_t* src=&w[0];
 check(gUniqueIdentifier.setGuid(&src),"NVIDIA original Guid set failed");
}
void writer(const std::string& name){
 // Original source constructs its TRUE shared layout: 64B reserved,
 // 256B atomics, 8*12 command header, remaining variable-size data.
 WriterChannel c(name,kMem,kSlots,0);
 check(c.m_cmdMemSize==352 && c.m_dataMemSize==672,
       "original 12B header/channel alignment mismatch x86");
 auto& q=*c.commands;auto& data=*c.data;
 check(data.get_total_size()==168,"unexpected original data words");
 check(*c.serverDataPos==-1 && *c.clientDataExpectedPos==-1 &&
       !*c.serverResetPosRequired,"original writer reserved fields wrong");
 for(uint32_t i=0;i<kInitial;++i) {
  Header h{Commands::Bridge_DebugMessage,0,0,kFirstUID+i};
  check(q.push(h)==bridge_util::Result::Success,"initial original queue fill");
 }
 // No Host yet; the 8th command must fail on real NVIDIA SPSC N-1 ring.
 check(q.push({Commands::Bridge_DebugMessage,0,0,kFirstUID-1})==
       bridge_util::Result::Failure,"original Header full N-1 not honored");
 check(c.dataSemaphore->wait(8000)==bridge_util::Result::Success,
       "original NamedSemaphore initial x64 ACK missing");
 auto* atomicWrite=reinterpret_cast<std::atomic<uint32_t>*>(
     reinterpret_cast<uint8_t*>(c.sharedMem->data())+IpcChannel<bridge_util::Accessor::Writer>::kReservedSpace+128);
 uint32_t priorCmd=atomicWrite->load(std::memory_order_acquire);
 size_t priorData=data.get_pos();
 bool cmdWrap=false,dataWrap=false;
 for(uint32_t i=0;i<kPackets;++i){
  const uint32_t uid=kFirstUID+kInitial+i;
  auto payload=bytesFor(uid);
  const size_t offset=data.get_pos();
  check(data.push(payload.size(),payload.data())==bridge_util::Result::Success,
        "original DataQueue write blob");
  const auto nextData=data.get_pos();dataWrap|=nextData<priorData;priorData=nextData;
  check(q.push({Commands::Bridge_DebugMessage,0,
                static_cast<uint32_t>(offset),uid})==
        bridge_util::Result::Success,"original header after data");
  const auto nextCmd=atomicWrite->load(std::memory_order_acquire);
  cmdWrap|=nextCmd<priorCmd;priorCmd=nextCmd;
  check(c.dataSemaphore->wait(6000)==bridge_util::Result::Success,
        "original real cross-arch semaphore missing");
  check(*c.serverDataPos==(int64_t)data.get_pos(),
        "original shared reserved serverDataPos mismatch");
 }
 check(cmdWrap && dataWrap,"true NVIDIA original channel command/data wrap absent");
 std::printf("IPC1_S3_ACTUAL_NVIDIA_IPCCHANNEL_X86_WRITER_PASS original_header=12"
             " actual_ipcchannel=1 original_sharedmemory=1 original_namedsemaphore=1"
             " original_atomic_cmd_wrap=1 original_data_wrap=1"
             " exact_uid_count=%u original_syncDataQueue=0 original_bridgecommand=0"
             " game_pixels=0\n",kPackets);
}
void reader(const std::string& name){
 // Writer process already created named mapping; Reader uses EXACT upstream
 // SharedMemory impl to open it and original queue Reader actor.
 ReaderChannel c(name,kMem,kSlots,0);
 check(c.m_cmdMemSize==352 && c.m_dataMemSize==672,
       "original 12B header/channel alignment mismatch x64");
 check(c.data->get_total_size()==168,"original x64 data word size mismatch");
 auto& q=*c.commands;auto& data=*c.data;
 bridge_util::Result status=bridge_util::Result::Failure;
 for(uint32_t i=0;i<kInitial;++i){
  const Header h=q.pull(status,6000);
  check(status==bridge_util::Result::Success &&
        h.command==Commands::Bridge_DebugMessage &&
        h.pHandle==kFirstUID+i && h.dataOffset==0,
        "original true x64 Host initial FIFO header mismatch");
 }
 c.dataSemaphore->release(); // SAME genuine original named semaphore
 for(uint32_t i=0;i<kPackets;++i){
  const uint32_t uid=kFirstUID+kInitial+i;
  const Header h=q.pull(status,6000);
  check(status==bridge_util::Result::Success &&
        h.command==Commands::Bridge_DebugMessage &&
        h.pHandle==uid && h.dataOffset==data.get_pos(),
        "original true Host 12B header/data cursor mismatch");
  void* blob=nullptr;
  const uint32_t size=data.pull(&blob);
  const auto expected=bytesFor(uid);
  check(blob && size==expected.size() &&
        digest(blob,size)==digest(expected.data(),expected.size()) &&
        std::memcmp(blob,expected.data(),size)==0,
        "NVIDIA original Host data queue content corruption");
  *c.serverDataPos=static_cast<int64_t>(data.get_pos());
  c.dataSemaphore->release();
 }
 check(q.isEmpty(),"original true x64 channel must drain command queue");
 std::printf("IPC1_S3_ACTUAL_NVIDIA_IPCCHANNEL_X64_READER_PASS original_header=12"
             " actual_ipcchannel=1 original_sharedmemory=1 original_namedsemaphore=1"
             " exact_uid_count=%u original_syncDataQueue=0 original_bridgecommand=0"
             " game_pixels=0\n",kPackets);
}
}
int main(int argc,char** argv){
 try{
  check(argc==4,"usage --writer|--reader name guid");
  (void)wide(argv[2]);guidFrom(argv[3]);
  if(!std::strcmp(argv[1],"--writer"))writer(argv[2]);
  else if(!std::strcmp(argv[1],"--reader"))reader(argv[2]);
  else throw std::runtime_error("invalid original channel role");
  return 0;
 }catch(const std::exception& e){
  std::fprintf(stderr,"IPC1_S3_ACTUAL_NVIDIA_IPCCHANNEL_FAIL %s\n",e.what());
  return 11;
 }
}