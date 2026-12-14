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
constexpr uint32_t kPackets=4;
constexpr uint32_t sizes[kPackets]={616,124,480,124};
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
void writer(const std::string& name,const std::wstring& tag,
            bool withheld){
 WinHandle first(CreateEventW(nullptr,FALSE,FALSE,
                    eventName(tag,L"FIRST").c_str()));
 WinHandle firstAck(CreateEventW(nullptr,FALSE,FALSE,
                    eventName(tag,L"FIRST_ACK").c_str()));
 WinHandle second(CreateEventW(nullptr,FALSE,FALSE,
                    eventName(tag,L"SECOND").c_str()));
 WinHandle fourth(CreateEventW(nullptr,FALSE,FALSE,
                    eventName(tag,L"FOURTH").c_str()));
 WinHandle finished(CreateEventW(nullptr,FALSE,FALSE,
                    eventName(tag,L"FOURTH_ACK").c_str()));
 check(first.x&&firstAck.x&&second.x&&fourth.x&&finished.x,
       "original source events creation failed");
 WriterChannel c(name,1024,8,0);
 check(c.m_cmdMemSize==352 && c.m_dataMemSize==672 &&
       c.data->get_total_size()==168,
       "original channel physical layout drift on Client32");
 S3OriginalBridge<S3OriginalBridgeTag>::s_pWriterChannel=&c;
 send(c,0);  // pos 155, original first blob still live
 check(c.data->get_pos()==156 && !*c.serverResetPosRequired,
       "first original writer cursor wrong");
 signal(first.x,"initial original command/event not published");
 await(firstAck.x,10000,"x64 Host never read true first blob");
 check(*c.serverDataPos==156,"first Host credit cursor never published");
 send(c,1); // byte header at 155, blob wraps to pos 31
 check(c.data->get_pos()==31 && *c.serverResetPosRequired,
       "true first-wrap flag absent after source send");
 send(c,2); // pos 152, still FIRST pending wrap
 check(c.data->get_pos()==153 && *c.serverResetPosRequired,
       "true original third-payload cursor mismatch");
 signal(second.x,"two pending original blobs not signalled");
 // Force second real original wrap. Before attempting to publish fourth,
 // this MUST enter original syncDataQueue::handleOverwriteCondition.
 g_retryExhausted.store(0);g_overwriteWarnings.store(0);
 auto start=GetTickCount64();
 send(c,3);
 const auto elapsed=GetTickCount64()-start;
 if(!(g_overwriteWarnings.load()>0 && elapsed>=65 && elapsed<10000))
   std::fprintf(stderr,"IPC1_S3_ORIGINAL_SYNC_POSITIVE_DIAGNOSTIC elapsed_ms=%llu overwrite_warnings=%u retry_exhausted=%u server_pos=%lld need_reset=%u\n",
         static_cast<unsigned long long>(elapsed),
         g_overwriteWarnings.load(),g_retryExhausted.load(),
         static_cast<long long>(*c.serverDataPos),
         *c.serverResetPosRequired?1u:0u);
 check(g_overwriteWarnings.load()>0 && elapsed>=65 && elapsed<10000,
       "genuine original overwrite wait not reached/finite");
 check(*c.clientDataExpectedPos==-1 && *c.serverResetPosRequired,
       "original post-second-wrap markers incorrect");
 if(withheld){
  check(g_retryExhausted.load()>=1,
        "original NO-READER retry exhaustion was not observed");
  check(*c.serverDataPos==156,
        "Host advanced credit despite intentional no-reader stage");
 }else{
  check(g_retryExhausted.load()==0,
        "original prior Host credit reported retry exhaustion");
  check(*c.serverDataPos==153,
        "Host released semaphore without consuming both old blobs");
 }
 signal(fourth.x,"fourth original Header/overwritten data not published");
 await(finished.x,10000,"x64 Host failed final original data read");
 if(withheld){
  std::puts("IPC1_S3_ORIGINAL_HOST_CREDIT_NO_READER_NEGATIVE"
   " original_method_verbatim=1 original_command_ctor_dtor=1 original_inline_upload=1 real_client32=1 real_host64=1"
   " actual_named_memory=1 actual_12B_headers=1 original_destructor_publication=1"
   " no_reader_credit=1 finite_retry_exhausted=1"
   " method_returns_and_writes=1 original_blob_corrupted=host_attested"
   " fail_open_risk=1 expected_negative_not_perf=1 game=0");
 }else{
  std::puts("IPC1_S3_ORIGINAL_HOST_CREDIT_REAL_OS_POSITIVE"
   " original_method_verbatim=1 original_command_ctor_dtor=1 original_inline_upload=1 real_client32=1 real_host64=1"
   " actual_named_memory=1 actual_12B_headers=1"
   " host_read_3_before_original_wake=1"
   " original_named_semaphore=1 exact_original_server_credit=1 preserved_all_blobs=1"
   " true_two_pid_original_wait=1 game=0");
 }
 S3OriginalBridge<S3OriginalBridgeTag>::s_pWriterChannel=nullptr;
}
void hostReader(const std::string& name,const std::wstring& tag,
                bool withheld){
 WinHandle first,firstAck,second,fourth,finished;
 auto open=[&](const wchar_t* suffix)->HANDLE{
  for(unsigned i=0;i<120;++i){
   HANDLE h=OpenEventW(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,
                       eventName(tag,suffix).c_str());
   if(h)return h;
   Sleep(50);
  }
  return nullptr;
 };
 first.x=open(L"FIRST");firstAck.x=open(L"FIRST_ACK");
 second.x=open(L"SECOND");fourth.x=open(L"FOURTH");
 finished.x=open(L"FOURTH_ACK");
 check(first.x&&firstAck.x&&second.x&&fourth.x&&finished.x,
       "original OS host cannot open writer events");
 await(first.x,10000,"writer did not publish first original blob");
 ReaderChannel c(name,1024,8,0);
 S3OriginalBridge<S3OriginalBridgeTag>::s_pReaderChannel=&c;
 check(c.data->get_total_size()==168 && c.m_cmdMemSize==352,
       "real original Host64 channel layout mismatches Client32");
 receive(c,0,false);
 check(c.data->get_pos()==156,"actual first Host Reader cursor not 156");
 signal(firstAck.x,"real initial Host read ack failed");
 await(second.x,10000,"x86 writer never sent two more original payloads");
 // Ensure REAL original process sees ORIGINAL syncDataQueue wait marker
 // before reading either old data. This is not a fabricated semaphore ack.
 const auto start=GetTickCount64();
 while(*c.clientDataExpectedPos!=152){
  check(GetTickCount64()-start<6000,
        "x86 original syncDataQueue never published expected-position marker");
  Sleep(1);
 }
 check(*c.serverResetPosRequired,
       "source second-wrap pending flag absent in Host64 map");
 if(!withheld){
  check(receive(c,1,false),"actual original Host corrupted second packet");
  check(*c.clientDataExpectedPos!=-1 && 
        !*c.serverResetPosRequired && *c.serverDataPos==31,
        "ORIGINAL NVIDIA Host released before protected cursor could be passed");
  // Host sleeps *before* consuming Blob2. The only permitted signal release
  // is the exact original NVIDIA post-command Host source included inside
  // receive() after Blob2 has been consumed. 95ms ensures writer really
  // entered wait (original semaphore timeout 70ms).
  Sleep(95);
  check(receive(c,2,false),"actual original Host corrupted third packet");
  check(c.data->get_pos()==153 && *c.serverDataPos==153,
        "ORIGINAL NVIDIA Host credit cursor mismatched after Blob2");
  check(*c.clientDataExpectedPos==-1,
        "ORIGINAL NVIDIA Host exact credit release failed to clear wait marker");
 }
 await(fourth.x,10000,"x86 writer failed to complete original fourth send");
 if(withheld){
  // Sender's earlier first-wrap left original packet2 data at words 0..30.
  // Its second-wrap write puts packet4 bytes in same words 0..30.
  // The x64 Host must attest bytes of packet2 are now CORRUPTED.
  receive(c,1,true);
  std::puts("IPC1_S3_ORIGINAL_HOST_CREDIT_HOST64_OVERWRITE_ATTESTED"
      " Host_actual_original_12B_header=1"
      " no_old_read_before_timeout=1"
      " original_old_blob_corrupt=1 original_host_credit_source=1 expected_negative=1 game=0");
 }else{
  check(receive(c,3,false),"actual original Host corrupted fourth payload");
  check(c.commands->isEmpty(),
        "real original Host ring did not drain four commands");
  std::puts("IPC1_S3_ORIGINAL_HOST_CREDIT_REAL_HOST64_CONSUMED_PASS"
      " all_four_blobs_checksum=1 original_header_end_cursor=1"
      " original_reader_credit_before_semaphore=1 game=0");
 }
 signal(finished.x,"original Host final acknowledged completion");
}
}
int main(int argc,char** argv){
 try{
  check(argc==5,"usage --writer|--reader uniqueTestName GUID --positive|--negative");
  const auto tag=wstring(argv[2]);
  setGuid(argv[3]);
  const bool withheld=std::strcmp(argv[4],"--negative")==0;
  check(withheld||std::strcmp(argv[4],"--positive")==0,
        "invalid genuine syncDataQueue mode");
  const auto name=std::string(argv[2]);
  if(std::strcmp(argv[1],"--writer")==0)writer(name,tag,withheld);
  else if(std::strcmp(argv[1],"--reader")==0)hostReader(name,tag,withheld);
  else throw std::runtime_error("unknown original IPC native role");
  return 0;
 }catch(const std::exception& e){
  std::fprintf(stderr,"IPC1_S3_ORIGINAL_COMMAND_REAL_TWO_PROCESS_FAILURE %s\n",e.what());
  return 17;
 }
}
