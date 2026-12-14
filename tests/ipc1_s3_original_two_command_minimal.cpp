// SPDX-License-Identifier: MIT
// Source-EXACT upstream NVIDIA BridgeCommand::syncDataQueue function executed
// by REAL Windows PE32 x86 writer while a separate PE32+ x64 Host process
// owns the genuine upstream IpcChannel<Reader>/SharedMemory/NamedSemaphore.
// Both roles use untouched NVIDIA 12-byte Header and DataQueue algorithms.
//
// The method body is extracted byte-for-byte at pinned 9aa74f8 source.
// A TEST-ONLY S3OriginalSyncFixture supplies the private Bridge static data.
// This is NOT the full original BridgeCommand constructor/destructor, not an
// actual game D3D9 Lock/Unlock implementation, and does not prove game pixels.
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
#include <exception>
#include <stdexcept>
#include <string>
#include <vector>
#include "util_common.h"
#include "util_commands.h"
#include "util_guid.h"
#include "ipc1_s3_original_sync_timeout_shim.h"
#include "util_circularbuffer.h"
#include "util_bridge_state.h"
using namespace bridge_util;
#include "util_ipcchannel.h"
#include "log/log_strings.h"
static_assert(sizeof(Header)==12,"NVIDIA original Header must remain 12 bytes");
static_assert(offsetof(Header,command)==0 && offsetof(Header,flags)==2 &&
              offsetof(Header,dataOffset)==4 && offsetof(Header,pHandle)==8,
              "NVIDIA original 12-byte Header ABI offsets");
bridge_util::Guid gUniqueIdentifier;
bool gbBridgeRunning=true;
#ifndef ZoneScoped
#define ZoneScoped
#endif
namespace {
std::atomic<uint32_t> g_retryExhausted{0};
std::atomic<uint32_t> g_overwriteWarnings{0};
}
namespace bridge_util {
void Logger::debug(const std::string&) {}
void Logger::info(const std::string&) {}
void Logger::trace(const std::string&) {}
void Logger::warn(const std::string& s) {
 if(s.find("overwrite condition")!=std::string::npos)
  g_overwriteWarnings.fetch_add(1,std::memory_order_relaxed);
}
void Logger::err(const std::string& s) {
 if(s.find("Max retries reached waiting on the server")!=std::string::npos)
  g_retryExhausted.fetch_add(1,std::memory_order_relaxed);
 else std::fprintf(stderr,"IPC1_S3_UPSTREAM_LOG_ERROR %s\n",s.c_str());
}
void Logger::errLogMessageBoxAndExit(const std::string& s){
 throw std::runtime_error("NVIDIA_UPSTREAM_FATAL_OVERSIZE: "+s);
}
}
struct S3OriginalBridgeTag {};
static bool gOverwriteConditionAlreadyActive=false;
template<typename BridgeId> struct S3OriginalBridge {
 using Bridge=S3OriginalBridge<BridgeId>;
 using DataT=uint32_t;
 inline static ReaderChannel* s_pReaderChannel=nullptr;
 static ReaderChannel& getReaderChannel(){return *s_pReaderChannel;}
#include "ipc1_s3_original_host_data_reads.inl"
 inline static WriterChannel* s_pWriterChannel=nullptr;
 inline static int32_t s_curBatchStartPos=-1;
 inline static size_t s_cmdCounter=0;
 inline static uint32_t s_cmdUID=0;
 static void syncDataQueue(size_t expectedMemUsage,bool posResetOnLastIndex);
 struct Command {
  const Commands::D3D9Command m_command;
  const uint32_t m_handle;
  const Commands::Flags m_commandFlags;
  Command(const Commands::D3D9Command command,uintptr_t pHandle,
          const Commands::Flags commandFlags);
  ~Command();
#include "ipc1_s3_original_command_upload.inl"
 };
};
#define DECL_BRIDGE_FUNC(RETURN_T,NAME,...) template<typename BridgeId> RETURN_T S3OriginalBridge<BridgeId>::NAME(__VA_ARGS__)
#include "ipc1_s3_original_syncdata.inl"
#undef DECL_BRIDGE_FUNC
#define DECL_COMMAND_FUNC(RETURN_T,NAME,...) template<typename BridgeId> RETURN_T S3OriginalBridge<BridgeId>::Command::NAME(__VA_ARGS__)
#include "ipc1_s3_original_command_lifecycle.inl"
#undef DECL_COMMAND_FUNC
namespace {
constexpr uint32_t kUID=43000;
constexpr uint32_t kPackets=2;
constexpr uint32_t sizes[kPackets]={616,124};
void check(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
struct WinHandle {
 HANDLE x=nullptr;
 explicit WinHandle(HANDLE h=nullptr):x(h){}
 ~WinHandle(){if(x)CloseHandle(x);}
 WinHandle(const WinHandle&)=delete;
 WinHandle& operator=(const WinHandle&)=delete;
};
std::vector<uint8_t> expected(uint32_t i){
 std::vector<uint8_t> b(sizes[i]);
 for(size_t p=0;p<b.size();++p)
   b[p]=static_cast<uint8_t>((p*23u+i*59u+(p>>3))&0xffu);
 return b;
}
void setGuid(const char* guid){
 std::string s(guid);
 check(s.size()==36,"invalid original NVIDIA GUID length");
 std::wstring w(s.begin(),s.end());wchar_t* ptr=&w[0];
 check(gUniqueIdentifier.setGuid(&ptr),"original Guid parser declined");
}
std::wstring wstring(const char* s){
 std::wstring r;for(size_t i=0;s[i];++i){
  char c=s[i];
  check((c>='A'&&c<='Z')||(c>='a'&&c<='z')||
        (c>='0'&&c<='9')||c=='_',"unsafe test name");
  check(i<48,"test name too large");
  r.push_back(static_cast<wchar_t>(c));
 }
 check(!r.empty(),"missing test name");return r;
}
std::wstring eventName(const std::wstring& n,const wchar_t* suffix){
 return L"Local\\S3_ORIGINAL_SYNC_2PID_"+n+L"_"+suffix;
}
void signal(HANDLE h,const char* message){
 check(h&&SetEvent(h)!=0,message);
}
void await(HANDLE h,DWORD ms,const char* message){
 check(h && WaitForSingleObject(h,ms)==WAIT_OBJECT_0,message);
}
void send(WriterChannel& c,uint32_t i){
 const auto bytes=expected(i);
 const auto beforeCount=S3OriginalBridge<S3OriginalBridgeTag>::s_cmdCounter;
 const auto beforeUID=S3OriginalBridge<S3OriginalBridgeTag>::s_cmdUID;
 {
  S3OriginalBridge<S3OriginalBridgeTag>::Command cmd(
      Commands::Bridge_DebugMessage,uintptr_t(kUID+i),0);
  check(c.pbCmdInProgress->load(),"original ctor did not mark command in progress");
  // The exact inline send_data() from NVIDIA original HEADER is included
  // byte-for-byte in S3OriginalBridge<...>::Command above.
  cmd.send_data(static_cast<uint32_t>(bytes.size()),bytes.data());
  // Only the original destructor MUST publish its command Header:
  // no explicit test-side commands->push is allowed.
 }
 check(!c.pbCmdInProgress->load(),"original destructor failed to clear active command");
 check(S3OriginalBridge<S3OriginalBridgeTag>::s_cmdCounter==beforeCount+1 &&
       S3OriginalBridge<S3OriginalBridgeTag>::s_cmdUID==beforeUID+1,
       "original NVIDIA Command ctor/dtor UID/counter mismatch");
}
bool receive(ReaderChannel& host,uint32_t i,bool expectCorrupt){
 using DeviceBridge=S3OriginalBridge<S3OriginalBridgeTag>;
 Result status=Result::Failure;
 const Header rpcHeader=host.commands->pull(status,5000);
 check(status==Result::Success &&
       rpcHeader.command==Commands::Bridge_DebugMessage &&
       rpcHeader.pHandle==kUID+i,
       "cross-PID ORIGINAL NVIDIA 12B Header UID mismatch");
 check(DeviceBridge::begin_read_data()==Result::Success,
       "ORIGINAL NVIDIA Host begin_read_data failed");
 const auto originalUID=DeviceBridge::get_data();
 check(originalUID==i,
       "ORIGINAL NVIDIA Command constructor prefixed UID mismatch");
 void* ptr=nullptr;
 const uint32_t actual=DeviceBridge::get_data(&ptr);
 check(ptr && actual==sizes[i],
       "ORIGINAL NVIDIA Host data read blob length mismatch");
 const auto known=expected(i);
 const bool same=std::memcmp(ptr,known.data(),known.size())==0;
 if(expectCorrupt)
   check(!same,"original no-reader expected overwritten old blob not observed");
 else
   check(same,"ORIGINAL NVIDIA Host lost untouched payload bytes");
 // Compile the EXACT NVIDIA Host post-command source from server/main.cpp.
 // It checks rpcHeader.dataOffset, updates mapped serverDataPos, AND only
 // releases the genuine NamedSemaphore if data cursor has passed protected
 // clientDataExpectedPos with the actual Reader wrap flag already cleared.
 // No fixture-written dataSemaphore->release is present in positive path.
#define CHECK_DATA_OFFSET (DeviceBridge::get_data_pos() == rpcHeader.dataOffset)
#include "ipc1_s3_original_host_credit_release.inl"
#undef CHECK_DATA_OFFSET
 check(rpcHeader.dataOffset==DeviceBridge::get_data_pos(),
       "ORIGINAL NVIDIA Host Header dataOffset not aligned");
 return same;
}
// The real source-exact 2-command original NVIDIA minimal trigger:
// A 616B payload occupies 156/168 data words, no Host wrap.
// The second 124B payload needs 33 words and would wrap to 31.
// If Host consumes Command0 before Command1, original source runs normally.
// If Host waits until Client starts Command1, original syncDataQueue first
// enters original semaphore wait BEFORE its destructor can publish Header1,
// but the Host's only available Command0 finishes at 156/168 (no wrap).
// Original Host credit requires reset flag cleared by a *future* read, which
// cannot happen until original Header1 is published. This is liveness RED.
// Only bounded TEST-ONLY GlobalOptions allows the method to eventually
// fail-open and publish Header1. With default infinite timeout semantics,
// do NOT infer the same wall clock duration or return behavior.
void writer(const std::string& name,const std::wstring& tag,bool late) {
 WinHandle first(CreateEventW(nullptr,FALSE,FALSE,eventName(tag,L"FIRST").c_str()));
 WinHandle hostReady(CreateEventW(nullptr,FALSE,FALSE,eventName(tag,L"HOSTREADY").c_str()));
 WinHandle read(CreateEventW(nullptr,FALSE,FALSE,eventName(tag,L"READ").c_str()));
 WinHandle second(CreateEventW(nullptr,FALSE,FALSE,eventName(tag,L"SECOND").c_str()));
 WinHandle finished(CreateEventW(nullptr,FALSE,FALSE,eventName(tag,L"FINISHED").c_str()));
 check(first.x&&hostReady.x&&read.x&&second.x&&finished.x,"original minimal event creation");
 WriterChannel c(name,1024,8,0);
 check(c.data->get_total_size()==168 && c.m_cmdMemSize==352,
   "original minimal 168 word data ring invariant");
 S3OriginalBridge<S3OriginalBridgeTag>::s_pWriterChannel=&c;
 send(c,0);
 check(c.data->get_pos()==156 && !*c.serverResetPosRequired,
   "first original 616 byte Command cursor wrong");
 signal(first.x,"original first Command header absent");
 // Real OS start/visibility barrier BEFORE entering original second
 // command: the x64 Reader MUST have opened the channel or the bounded
 // test-only retry may expire before it can inspect the original wait.
 if(late)await(hostReady.x,10000,"real x64 Host was not ready before original wait");
 if(!late) {
   await(read.x,10000,"healthy control real Host64 did not consume first Command");
   check(*c.serverDataPos==156,"healthy Host64 original credit not really published");
 }
 const auto start=GetTickCount64();
 send(c,1);
 const auto elapsed=GetTickCount64()-start;
 check(c.data->get_pos()==31,"second original 124 byte command must wrap at 168 words");
 if(late) {
   check(g_overwriteWarnings.load()>0 && g_retryExhausted.load()>0 &&
     elapsed>=65,
     "original late-reader deadlock not forced and then bounded retries not exhausted");
 } else {
   check(g_overwriteWarnings.load()==0 && g_retryExhausted.load()==0,
     "already-read original healthy control unexpectedly stalled");
 }
 signal(second.x,"second real original Command publication absent");
 await(finished.x,10000,"original Host64 second Command read verification missing");
 check(*c.clientDataExpectedPos==-1,
       "original minimal pending overwrite marker not cleared after both commands");
 if(late) {
   std::printf("IPC1_S3_ORIGINAL_MIN2_X86_EXPECTED_NEGATIVE"
    " commands=2 original_ctor_dtor=1 actual_original_syncDataQueue=1"
    " physical_writer32=1 data_words=168 first_end=156"
    " second_end=31 original_retry_exhausted=1"
    " elapsed_ms=%llu original_no_game=1"
    " NOT_FULL_ORIGINAL_CONFIGURATION=1\n",
    static_cast<unsigned long long>(elapsed));
 } else {
   std::puts("IPC1_S3_ORIGINAL_MIN2_X86_PACED_POSITIVE"
    " commands=2 original_ctor_dtor=1 original_inline_blob=1"
    " physical_writer32=1 data_words=168 first_end=156 second_end=31"
    " no_overwrite_wait=1 original_retry_exhausted=0 game=0");
 }
 S3OriginalBridge<S3OriginalBridgeTag>::s_pWriterChannel=nullptr;
}
void hostReader(const std::string& name,const std::wstring& tag,bool late) {
 WinHandle first,hostReady,read,second,finished;
 auto open=[&](const wchar_t* suffix)->HANDLE{
  for(unsigned i=0;i<120;++i){
   HANDLE h=OpenEventW(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,
                       eventName(tag,suffix).c_str());
   if(h)return h;
   Sleep(50);
  }
  return nullptr;
 };
 first.x=open(L"FIRST");hostReady.x=open(L"HOSTREADY");read.x=open(L"READ");
 second.x=open(L"SECOND");finished.x=open(L"FINISHED");
 check(first.x&&hostReady.x&&read.x&&second.x&&finished.x,
       "original Host64 event open failure");
 await(first.x,10000,"original Writer32 first Header absent");
 ReaderChannel c(name,1024,8,0);
 S3OriginalBridge<S3OriginalBridgeTag>::s_pReaderChannel=&c;
 signal(hostReady.x,"real original Host channel-open acknowledgement failed");
 if(late) {
   const auto begin=GetTickCount64();
   while(*c.clientDataExpectedPos!=155) {
     check(GetTickCount64()-begin<6000,
       "Client32 original Command1 did not enter real overwrite wait");
     Sleep(1);
   }
   check(*c.serverResetPosRequired,
     "original NVIDIA writer data reset flag not set on wrap");
   check(c.commands->isEmpty()==false,
     "original source Command0 missing before Host consumes it");
 }
 check(receive(c,0,false),"Host64 actual first original Blob0 failed");
 check(c.data->get_pos()==156 && *c.serverDataPos==156,
       "Host64 actually consumed Command0 bytes but cursor wrong");
 if(late) {
   check(*c.clientDataExpectedPos==155 && *c.serverResetPosRequired,
     "original Host64 incorrectly released prior to reaching next read wrap");
   check(c.commands->isEmpty(),
     "original Command1 somehow published before source syncDataQueue finishes");
   // The standalone fixture's Host does NOT release an artificial semaphore.
   // Its source-verbatim Host credit release may legally wake writer only after
   // a real read wrap: which is impossible until Command1's Header exists.
   Sleep(20);
   check(c.commands->isEmpty() && *c.clientDataExpectedPos==155,
     "original Header1 appeared even though writer should still be waiting");
 }
 signal(read.x,"Host first consume notice failed");
 await(second.x,10000,"Client second original Header never published");
 check(receive(c,1,false),"Host64 actual second original Blob1 failed");
 check(c.data->get_pos()==31 && c.commands->isEmpty(),
       "original Host64 next read wrap failed");
 if(late)
   std::puts("IPC1_S3_ORIGINAL_MIN2_HOST64_CIRCULAR_WAIT_ATTESTED"
     " first_header_consumed=1 original_host_data_pos=156"
     " protected_pos=155 pending_reset=1 no_second_header_before_timeout=1"
     " host_source_credit_cannot_release=1"
     " eventual_second_header_after_finite_retries=1"
     " second_blob_bytes_correct=1 expected_negative_not_perf=1 game=0");
 else
   std::puts("IPC1_S3_ORIGINAL_MIN2_HOST64_PACED_RECEIVE_PASS"
     " original_source_read_wrap=1 original_header12=1"
     " first_blob_bytes_correct=1 second_blob_bytes_correct=1"
     " real_host64=1 original_no_error=1 game=0");
 signal(finished.x,"Host second completion not signalled");
 S3OriginalBridge<S3OriginalBridgeTag>::s_pReaderChannel=nullptr;
}
}
int main(int argc,char** argv) {
 try {
  check(argc==5,"usage --writer|--reader SessionName GUID --paced|--late");
  auto t=wstring(argv[2]);setGuid(argv[3]);
  const bool late=std::strcmp(argv[4],"--late")==0;
  check(late||std::strcmp(argv[4],"--paced")==0,
        "unknown original minimal mode");
  if(std::strcmp(argv[1],"--writer")==0)writer(argv[2],t,late);
  else if(std::strcmp(argv[1],"--reader")==0)hostReader(argv[2],t,late);
  else throw std::runtime_error("invalid two-command native role");
  return 0;
 } catch(const std::exception& e) {
  std::fprintf(stderr,"IPC1_S3_ORIGINAL_MIN2_NATIVE_FAIL %s\n",e.what());
  return 23;
 }
}
