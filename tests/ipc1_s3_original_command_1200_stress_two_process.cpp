// SPDX-License-Identifier: MIT
// True Win32 (PE32) -> Win64 (PE32+) 1200-packet concurrency STRESS using
// NVIDIA source-exact Bridge::Command ctor/dtor, inline send_data,
// syncDataQueue, original Host Bridge::get_data and server/main.cpp
// post-command credit and named semaphore release. NO simulated queues.
// This is NOT the actual S2 game x86 Client DLL or x64 Host EXE, not FPS.
#ifndef NOMINMAX
#define NOMINMAX 1
#endif
#include <windows.h>
#include <objbase.h>
#include <atomic>
#include <cassert>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string>
#include <vector>
#include "util_common.h"
#include "util_commands.h"
#include "util_guid.h"
#include "ipc1_s3_original_stress_timeout_shim.h"
#include "util_circularbuffer.h"
#include "util_bridge_state.h"
using namespace bridge_util;
#include "util_ipcchannel.h"
#include "log/log_strings.h"
#ifndef ZoneScoped
#define ZoneScoped
#endif
static_assert(sizeof(Header)==12 && offsetof(Header,command)==0
  && offsetof(Header,flags)==2 && offsetof(Header,dataOffset)==4
  && offsetof(Header,pHandle)==8, "Original NVIDIA Header ABI drift");
bridge_util::Guid gUniqueIdentifier;
bool gbBridgeRunning=true;
static bool gOverwriteConditionAlreadyActive=false;
static std::atomic<unsigned> gHostCreditReleases{0};
static std::atomic<unsigned> gWriterWaitWarnings{0};
static std::atomic<unsigned> gWriterWaitExhausted{0};
namespace bridge_util {
void Logger::debug(const std::string&) {}
void Logger::trace(const std::string&) {}
void Logger::info(const std::string& s) {
 if(s.find("DataQueue overwrite condition resolved")!=std::string::npos)
   ++gHostCreditReleases;
}
void Logger::warn(const std::string& s) {
 if(s.find("overwrite condition triggered")!=std::string::npos)
   ++gWriterWaitWarnings;
}
void Logger::err(const std::string& s) {
 if(s.find("Max retries reached waiting on the server")!=std::string::npos)
   ++gWriterWaitExhausted;
 else std::fprintf(stderr,"S3_STRESS_UPSTREAM_LOG_ERROR %s\n",s.c_str());
}
void Logger::errLogMessageBoxAndExit(const std::string& s) {
 throw std::runtime_error("original upstream buffer overflow fatal: "+s);
}
}
struct StressTag {};
template<typename T>struct OriginalBridge {
 using Bridge=OriginalBridge<T>;
 using DataT=uint32_t;
 inline static WriterChannel* s_pWriterChannel=nullptr;
 inline static ReaderChannel* s_pReaderChannel=nullptr;
 inline static int32_t s_curBatchStartPos=-1;
 inline static uint32_t s_cmdUID=0;
 inline static size_t s_cmdCounter=0;
 static ReaderChannel& getReaderChannel(){return *s_pReaderChannel;}
#include "ipc1_s3_original_host_data_reads.inl"
 static void syncDataQueue(size_t,bool);
 struct Command {
  const Commands::D3D9Command m_command;
  const uint32_t m_handle;
  const Commands::Flags m_commandFlags;
  Command(const Commands::D3D9Command,uintptr_t,const Commands::Flags);
  ~Command();
#include "ipc1_s3_original_command_upload.inl"
 };
};
#define DECL_BRIDGE_FUNC(RETURN_T,NAME,...) template<typename T> RETURN_T OriginalBridge<T>::NAME(__VA_ARGS__)
#include "ipc1_s3_original_syncdata.inl"
#undef DECL_BRIDGE_FUNC
#define DECL_COMMAND_FUNC(RETURN_T,NAME,...) template<typename T> RETURN_T OriginalBridge<T>::Command::NAME(__VA_ARGS__)
#include "ipc1_s3_original_command_lifecycle.inl"
#undef DECL_COMMAND_FUNC
namespace {
constexpr uint32_t N=1200,Base=0x700000u,CmdSlots=96;
constexpr size_t SharedBytes=8192;
void ok(bool v,const char* m){if(!v)throw std::runtime_error(m);}
size_t payloadSize(uint32_t i){return 24u+((i*37u+(i%7u)*17u)%421u);}
uint8_t byteAt(uint32_t i,size_t j) {
 return static_cast<uint8_t>((i*97u+j*13u+(j>>3)*19u+(i>>2))&255u);
}
std::vector<uint8_t> payload(uint32_t i) {
 const auto n=payloadSize(i);std::vector<uint8_t> bytes(n);
 for(size_t j=0;j<n;++j)bytes[j]=byteAt(i,j);
 return bytes;
}
uint64_t fnvWord(uint64_t h,uint32_t w){
 for(unsigned i=0;i<4;++i) {
  h^=(w>>(8u*i))&255u;h*=1099511628211ULL;
 }
 return h;
}
uint64_t roll(uint64_t h,uint32_t i,const uint8_t* p,size_t n) {
 h=fnvWord(h,i);h=fnvWord(h,static_cast<uint32_t>(n));
 for(size_t j=0;j<n;++j){h^=p[j];h*=1099511628211ULL;}
 return h;
}
struct Handle {
 HANDLE h=nullptr;
 explicit Handle(HANDLE p=nullptr):h(p){}
 ~Handle(){if(h)CloseHandle(h);}
 Handle(const Handle&)=delete;Handle& operator=(const Handle&)=delete;
 Handle(Handle&& x)noexcept:h(x.h){x.h=nullptr;}
};
std::wstring tag(const char* s){
 std::wstring w;
 for(size_t i=0;s[i];++i){
  const auto c=s[i];ok(i<45 && ((c>='A'&&c<='Z')||
      (c>='a'&&c<='z')||(c>='0'&&c<='9')),
      "unsafe original stress name");
  w.push_back(c);
 }
 ok(!w.empty(),"empty original stress name");return w;
}
void guid(const char* s){
 std::string st(s);ok(st.size()==36,"invalid GUID length");
 std::wstring w(st.begin(),st.end());wchar_t* p=&w[0];
 ok(gUniqueIdentifier.setGuid(&p),"original NVIDIA GUID invalid");
}
std::wstring eventName(const std::wstring& s,const wchar_t* suffix) {
 return L"Local\\S3_ORIGINAL_COMMAND_STRESS_"+s+L"_"+suffix;
}
Handle create(const std::wstring& s,const wchar_t* suffix,bool manualReset=true) {
 Handle h(CreateEventW(nullptr,manualReset?TRUE:FALSE,FALSE,eventName(s,suffix).c_str()));
 ok(h.h,"CreateEventW real original IPC stress failed");return h;
}
Handle open(const std::wstring& s,const wchar_t* suffix) {
 for(int n=0;n<100;++n) {
  HANDLE h=OpenEventW(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,
        eventName(s,suffix).c_str());
  if(h)return Handle(h);
  Sleep(50);
 }
 throw std::runtime_error("OpenEvent original stress timed out");
}
void await(HANDLE h,DWORD timeout,const char* msg){
 ok(h && WaitForSingleObject(h,timeout)==WAIT_OBJECT_0,msg);
}
void writer(const std::string& name,const std::wstring& t,bool paced){
 auto ready=create(t,L"READY"),done=create(t,L"DONE");
 auto drained=create(t,L"DRAIN",false);
 auto hostDone=create(t,L"HOSTDONE");
 WriterChannel channel(name,SharedBytes,CmdSlots,0);
 OriginalBridge<StressTag>::s_pWriterChannel=&channel;
 ok(channel.data->get_total_size()>1400 &&
    channel.data->get_total_size()<2000,
    "unexpected NVIDIA real data-ring capacity");
 await(ready.h,10000,"original Host never opened original channel");
 uint64_t sum=14695981039346656037ULL;
 uint32_t wraps=0,writerBlocked=0;
 for(uint32_t i=0;i<N;++i){
  auto bytes=payload(i);
  const auto old=channel.data->get_pos();
  if(i>=24 && i<=34)
    std::fprintf(stderr,"IPC1_S3_STRESS_BEFORE_SEND index=%u size=%llu"
      " writer_pos=%llu host_pos=%lld expected=%lld reset=%u warnings=%u\n",
      i,static_cast<unsigned long long>(bytes.size()),
      static_cast<unsigned long long>(old),
      static_cast<long long>(*channel.serverDataPos),
      static_cast<long long>(*channel.clientDataExpectedPos),
      static_cast<unsigned>(*channel.serverResetPosRequired?1:0),
      gWriterWaitWarnings.load());
  {
   OriginalBridge<StressTag>::Command cmd(
    Commands::Bridge_DebugMessage,
    static_cast<uintptr_t>(Base+i),0);
   ok(channel.pbCmdInProgress->load(),"original ctor lost active state");
   cmd.send_data(static_cast<uint32_t>(bytes.size()),bytes.data());
  }
  ok(!channel.pbCmdInProgress->load(),"original dtor failed to publish Header");
  if(channel.data->get_pos()<old)++wraps;
  if(i>=24 && i<=34)
    std::fprintf(stderr,"IPC1_S3_STRESS_AFTER_SEND index=%u"
      " writer_pos=%llu host_pos=%lld expected=%lld reset=%u warnings=%u exhausted=%u\n",
      i,static_cast<unsigned long long>(channel.data->get_pos()),
      static_cast<long long>(*channel.serverDataPos),
      static_cast<long long>(*channel.clientDataExpectedPos),
      static_cast<unsigned>(*channel.serverResetPosRequired?1:0),
      gWriterWaitWarnings.load(),gWriterWaitExhausted.load());
  sum=roll(sum,i,bytes.data(),bytes.size());
  writerBlocked=gWriterWaitWarnings.load();
  if(paced && ((i+1)%8)==0)
     await(drained.h,10000,"paced Host64 failed to consume eight original Commands");
  if(gWriterWaitExhausted.load()!=0 || !gbBridgeRunning) {
     std::fprintf(stderr,"IPC1_S3_ORIGINAL_STRESS_WRITER_DIAG"
       " index=%u next_uid=%u warnings=%u exhausted=%u"
       " writer_pos=%llu host_read_pos=%lld expected_pos=%lld reset_needed=%u"
       " command_running=%u bridge_running=%u\n",
       i,OriginalBridge<StressTag>::s_cmdUID,gWriterWaitWarnings.load(),
       gWriterWaitExhausted.load(),
       static_cast<unsigned long long>(channel.data->get_pos()),
       static_cast<long long>(*channel.serverDataPos),
       static_cast<long long>(*channel.clientDataExpectedPos),
       static_cast<unsigned>(*channel.serverResetPosRequired?1:0),
       static_cast<unsigned>(channel.pbCmdInProgress->load()),
       static_cast<unsigned>(gbBridgeRunning?1:0));
     throw std::runtime_error("original NVIDIA sender lost data credit / retry exhaustion");
  }
 }
 ok(OriginalBridge<StressTag>::s_cmdUID==N &&
    OriginalBridge<StressTag>::s_cmdCounter==N,
    "original ctor dtor UID/counter not contiguous for 1200 commands");
 ok(wraps>=10,"original NVIDIA data ring failed to wrap many times");
 if(!paced) ok(writerBlocked>0,"stress did not trigger any original data queue backpressure");
 ok(SetEvent(done.h)!=0,"writer done notification failed");
 await(hostDone.h,30000,"real original Host failed to drain all 1200 Headers/Blobs");
 std::printf(paced?"IPC1_S3_ORIGINAL_COMMAND_1200_X86_WRITER_PASS count=%u"
               " uid_next=%u data_wraps=%u original_wait_warnings=%u"
               " original_wait_exhaustion=0 original_ctor_dtor=1"
               " original_inline_upload=1 original_syncDataQueue=1"
               " fnv64=%016llx mode=paced game=0\n"
    :"IPC1_S3_ORIGINAL_COMMAND_1200_X86_WRITER_PASS count=%u"
   " uid_next=%u data_wraps=%u original_wait_warnings=%u"
   " original_wait_exhaustion=0 original_ctor_dtor=1"
   " original_inline_upload=1 original_syncDataQueue=1"
   " fnv64=%016llx game=0\n",N,
   OriginalBridge<StressTag>::s_cmdUID,wraps,writerBlocked,
   static_cast<unsigned long long>(sum));
 OriginalBridge<StressTag>::s_pWriterChannel=nullptr;
}
void host(const std::string& name,const std::wstring& t,bool paced) {
 auto ready=open(t,L"READY"),done=open(t,L"DONE");
 auto drained=open(t,L"DRAIN");
 auto hostDone=open(t,L"HOSTDONE");
 ReaderChannel channel(name,SharedBytes,CmdSlots,0);
 OriginalBridge<StressTag>::s_pReaderChannel=&channel;
 ok(SetEvent(ready.h)!=0,"Host64 ready signal failed");
 using DeviceBridge=OriginalBridge<StressTag>;
 uint64_t sum=14695981039346656037ULL;
 uint32_t wraps=0;
 for(uint32_t i=0;i<N;++i) {
  bridge_util::Result result=bridge_util::Result::Failure;
  const Header rpcHeader=channel.commands->pull(result,12000);
  if(!(result==bridge_util::Result::Success &&
       rpcHeader.command==Commands::Bridge_DebugMessage &&
       rpcHeader.pHandle==Base+i)) {
    std::fprintf(stderr,"IPC1_S3_ORIGINAL_STRESS_HOST_DIAG"
      " index=%u result=%u expected_pHandle=%u observed_pHandle=%u"
      " observed_opcode=%u reader_pos=%llu writer_read_pos=%lld"
      " protected_pos=%lld needs_reset=%u credit_releases=%u\n",
      i,static_cast<unsigned>(result),Base+i,
      rpcHeader.pHandle,static_cast<unsigned>(rpcHeader.command),
      static_cast<unsigned long long>(channel.data->get_pos()),
      static_cast<long long>(*channel.serverDataPos),
      static_cast<long long>(*channel.clientDataExpectedPos),
      static_cast<unsigned>(*channel.serverResetPosRequired?1:0),
      gHostCreditReleases.load());
    throw std::runtime_error("original Host64 Header UID/order mismatch or queue timeout");
  }
  ok(DeviceBridge::begin_read_data()==Result::Success,
     "original Host begin_read_data failed");
  const auto before=DeviceBridge::get_data_pos();
  const uint32_t originalUID=DeviceBridge::get_data();
  ok(originalUID==i,"original Host received noncontiguous real command UID");
  void* ptr=nullptr;
  const auto blobBytes=DeviceBridge::get_data(&ptr);
  ok(ptr&&blobBytes==payloadSize(i),"original Host blob size/count corrupted");
  const auto* bytes=static_cast<const uint8_t*>(ptr);
  for(size_t j=0;j<blobBytes;++j) {
   if(bytes[j]!=byteAt(i,j))
      throw std::runtime_error("actual original x64 Host observed wrong upload byte");
  }
  if(DeviceBridge::get_data_pos()<before)++wraps;
  sum=roll(sum,i,bytes,blobBytes);
  // This is the EXACT original NVIDIA Host post-command data-credit source.
  // It is solely responsible for unlocking the client's data ring.
#define CHECK_DATA_OFFSET (DeviceBridge::get_data_pos()==rpcHeader.dataOffset)
#include "ipc1_s3_original_host_credit_release.inl"
#undef CHECK_DATA_OFFSET
  if(i>=24 && i<=34)
    std::fprintf(stderr,"IPC1_S3_STRESS_HOST_AFTER_READ index=%u"
      " host_pos=%llu protected=%lld reset=%u releases=%u\n",
      i,static_cast<unsigned long long>(DeviceBridge::get_data_pos()),
      static_cast<long long>(*channel.clientDataExpectedPos),
      static_cast<unsigned>(*channel.serverResetPosRequired?1:0),
      gHostCreditReleases.load());
  if(paced && ((i+1)%8)==0)
     ok(SetEvent(drained.h)!=0,"Host64 paced consumption signal lost");
  if(!paced && i%32==0)Sleep(2); // Deliberate original writer overrun stress.
 }
 await(done.h,10000,"original x86 Client could not finish 1200 sends");
 ok(wraps>=10,"Host original DataQueue did not wrap enough");
 ok(channel.commands->isEmpty(),"original Host command ring not empty after all UID receipts");
 if(!paced)ok(gHostCreditReleases.load()>0,
    "original Host server/main.cpp credit release never exercised");
 ok(SetEvent(hostDone.h)!=0,"host completion not published");
 std::printf(paced?"IPC1_S3_ORIGINAL_COMMAND_1200_X64_HOST_PASS count=%u"
   " data_wraps=%u original_host_credit_releases=%u"
   " original_reader_wrap=1 original_host_credit_logic=verbatim"
   " each_original_uid=1 all_blob_bytes_equal=1"
   " fnv64=%016llx mode=paced game=0\n"
  :"IPC1_S3_ORIGINAL_COMMAND_1200_X64_HOST_PASS count=%u"
   " data_wraps=%u original_host_credit_releases=%u"
   " original_reader_wrap=1 original_host_credit_logic=verbatim"
   " each_original_uid=1 all_blob_bytes_equal=1"
   " fnv64=%016llx game=0\n",
   N,wraps,gHostCreditReleases.load(),
   static_cast<unsigned long long>(sum));
 OriginalBridge<StressTag>::s_pReaderChannel=nullptr;
}
}
int main(int argc,char** argv){
 try {
  ok(argc==5,"usage --writer|--host session GUID --stress|--paced");
  auto t=tag(argv[2]);guid(argv[3]);
  const bool paced=std::strcmp(argv[4],"--paced")==0;
  ok(paced||std::strcmp(argv[4],"--stress")==0,"unsupported stress mode");
  if(std::strcmp(argv[1],"--writer")==0)writer(argv[2],t,paced);
  else if(std::strcmp(argv[1],"--host")==0)host(argv[2],t,paced);
  else throw std::runtime_error("invalid S3 original stress role");
  return 0;
 }catch(const std::exception& e){
  std::fprintf(stderr,"IPC1_S3_ORIGINAL_COMMAND_1200_STRESS_FAIL %s\n",e.what());
  return 19;
 }
}
