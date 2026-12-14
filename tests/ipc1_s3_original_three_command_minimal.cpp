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
constexpr uint32_t kPackets=3;
constexpr uint32_t sizes[kPackets]={4,604,124};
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
// The actual THREE original NVIDIA Commands are the smallest independent
// scenario that can establish a non-sentinel real OS Host reader cursor:
// C0 is 4B -> original DataQueue pos 3 (UID + size + payload).
// x64 HOST MUST consume C0 -> real serverDataPos 3, eliminating -1 sentinel.
// C1 is 604B -> original cursor 156/168 (no wrap, Host may lag).
// C2 is 124B -> original cursor would wrap to 31/168.
// On LATE path the C2 source syncDataQueue sees Host readerPos=3,
// expected wrapped pos=31, original batchStart=156, and blocks before
// destructor can publish C2 Header. Host consumes C1 pos156 but cannot
// clear reset flag without C2 Header to read across wrap. CIRCULAR WAIT.
// PACED path consumes C1 first, Host readerPos=156, and C2 can wrap.
// Original NVIDIA executable source bodies, no artificial semaphore credit.
void writer(const std::string& name,const std::wstring& tag,bool late) {
 auto event=[&](const wchar_t* suffix)->WinHandle {
   return WinHandle(CreateEventW(nullptr,FALSE,FALSE,
                                 eventName(tag,suffix).c_str()));
 };
 WinHandle first=event(L"FIRST"),firstAck=event(L"FIRST_ACK");
 WinHandle second=event(L"SECOND"),secondAck=event(L"SECOND_ACK");
 WinHandle third=event(L"THIRD"),finished=event(L"FINISHED");
 check(first.x&&firstAck.x&&second.x&&secondAck.x&&third.x&&finished.x,
   "original minimal event creation");
 WriterChannel c(name,1024,8,0);
 check(c.m_cmdMemSize==352 && c.data->get_total_size()==168,
    "original NVIDIA tiny IpcChannel dimensions drifted");
 S3OriginalBridge<S3OriginalBridgeTag>::s_pWriterChannel=&c;
 send(c,0);
 check(c.data->get_pos()==3 && !*c.serverResetPosRequired,
    "C0 original small command position must be 3");
 signal(first.x,"C0 original Header publication failed");
 await(firstAck.x,10000,"C0 original Host64 must consume and credit FIRST");
 check(*c.serverDataPos==3,
    "C0 original Host64 credit must remove -1 sentinel before wrap experiment");
 send(c,1);
 check(c.data->get_pos()==156 && !*c.serverResetPosRequired,
    "C1 original 604-byte upload must fill 156/168 words");
 signal(second.x,"C1 original Header publication failed");
 if(!late) {
   await(secondAck.x,10000,"C1 healthy control original Host64 did not consume before C2");
   check(*c.serverDataPos==156,
     "original healthy Host cursor never reached 156 before C2");
 }
 g_retryExhausted.store(0);g_overwriteWarnings.store(0);
 const auto begin=GetTickCount64();
 send(c,2);
 const auto elapsed=GetTickCount64()-begin;
 check(c.data->get_pos()==31,"C2 original payload must wrap from 156 to 31");
 if(late) {
   if(!(g_retryExhausted.load()>0 && g_overwriteWarnings.load()>0 && elapsed>=65))
      std::fprintf(stderr,"IPC1_S3_MIN3_WRITER_NEGATIVE_DIAG elapsed=%llu warnings=%u exhausted=%u hostPos=%lld expectedPos=%lld reset=%u\n",
        static_cast<unsigned long long>(elapsed),
        g_overwriteWarnings.load(),g_retryExhausted.load(),
        static_cast<long long>(*c.serverDataPos),
        static_cast<long long>(*c.clientDataExpectedPos),
        static_cast<unsigned>(*c.serverResetPosRequired?1:0));
   check(g_retryExhausted.load()>0 && g_overwriteWarnings.load()>0 && elapsed>=65,
        "C2 original source failed to expose bounded circular wait before Header publication");
 } else {
   check(g_retryExhausted.load()==0 && g_overwriteWarnings.load()==0,
        "paced real Host credit should prevent original C2 wait");
 }
 signal(third.x,"C2 original Header publication failed");
 await(finished.x,10000,"original Host64 final C2 read not attested");
 check(*c.clientDataExpectedPos==-1,
    "original Client expected-pos marker was not cleared after commands");
 if(late)
   std::printf("IPC1_S3_ORIGINAL_MIN3_X86_CIRCULAR_WAIT_EXPECTED_NEGATIVE"
     " actual_original_Command=1 actual_original_syncDataQueue=1"
     " real_x86_writer=1 commands=3 size_bytes=4_604_124"
     " positions=3_156_31 original_writer_retry_exhausted=1"
     " original_host_reader_precondition=3 original_host_read_c1_before_wake=1"
     " finite_test_wait_elapsed_ms=%llu"
     " expected_negative_not_perf=1 game=0\n",
     static_cast<unsigned long long>(elapsed));
 else
   std::puts("IPC1_S3_ORIGINAL_MIN3_X86_PACED_POSITIVE"
     " real_original_ctor_inline_dtor=1 source_exact_syncDataQueue=1"
     " real_x86_writer=1 commands=3 size_bytes=4_604_124"
     " positions=3_156_31 real_host_read_credit_before_C2=1"
     " original_retry_exhaustion=0 game=0");
 S3OriginalBridge<S3OriginalBridgeTag>::s_pWriterChannel=nullptr;
}
void hostReader(const std::string& name,const std::wstring& tag,bool late) {
 auto open=[&](const wchar_t* suffix)->WinHandle {
   for(unsigned i=0;i<120;++i){
     HANDLE h=OpenEventW(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,
                         eventName(tag,suffix).c_str());
     if(h)return WinHandle(h);
     Sleep(50);
   }
   throw std::runtime_error("real original Host64 minimal event missing");
 };
 WinHandle first=open(L"FIRST"),firstAck=open(L"FIRST_ACK");
 WinHandle second=open(L"SECOND"),secondAck=open(L"SECOND_ACK");
 WinHandle third=open(L"THIRD"),finished=open(L"FINISHED");
 await(first.x,10000,"original C0 header never published");
 ReaderChannel c(name,1024,8,0);
 S3OriginalBridge<S3OriginalBridgeTag>::s_pReaderChannel=&c;
 check(receive(c,0,false),"original C0 4B payload corrupted");
 check(c.data->get_pos()==3 && *c.serverDataPos==3,
    "original real Host64 must advertise non-sentinel reader pos3");
 signal(firstAck.x,"Host64 first real read receipt missing");
 await(second.x,10000,"original C1 604-byte command not published");
 if(late) {
   const auto start=GetTickCount64();
   while(*c.clientDataExpectedPos!=155) {
     check(GetTickCount64()-start<6500,
       "original C2 did not publish batchStart-1 wait marker");
     Sleep(1);
   }
   check(*c.serverResetPosRequired,
     "original C2 wrap reset-required flag not published");
   check(c.commands->isEmpty()==false,
     "original C1 Header missing while C2 blocks");
 }
 check(receive(c,1,false),"original C1 Host64 payload corrupted");
 check(c.data->get_pos()==156 && *c.serverDataPos==156,
    "original Host64 C1 reader cursor not at 156");
 if(late) {
   check(*c.clientDataExpectedPos==155 && *c.serverResetPosRequired,
     "original server should not release credit until it has crossed data wrap");
   check(c.commands->isEmpty(),
     "original C2 Header published before source wait was resolved");
   Sleep(20);
   check(c.commands->isEmpty() && *c.clientDataExpectedPos==155,
     "source-exact original Host release unexpectedly unlocked the future header");
 }
 signal(secondAck.x,"Host64 C1 consumed notice failed");
 await(third.x,10000,"original C2 header did not eventually publish");
 check(receive(c,2,false),"original Host64 C2 after wrap payload corrupted");
 check(c.data->get_pos()==31 && c.commands->isEmpty(),
   "original Host64 C2 must physically read at wrapped offset31");
 if(late)
   std::puts("IPC1_S3_ORIGINAL_MIN3_HOST64_CIRCULAR_WAIT_ATTESTED"
     " actual_original_read_path=1 actual_original_host_credit_logic=1"
     " real_x64_host=1 commands=3 before_wrap=156 protected_pos=155"
     " original_host_credit_release_denied=1"
     " no_new_header_when_writer_waits=1"
     " eventual_C2_after_test_only_timeout=1 all_bytes_equal=1"
     " expected_negative_not_perf=1 game=0");
 else
   std::puts("IPC1_S3_ORIGINAL_MIN3_HOST64_PACED_POSITIVE"
     " actual_original_get_data=1 actual_original_post_command_credit=1"
     " real_x64_host=1 commands=3"
     " original_byte_parity=1 UID_sequence_0_1_2=1 header12=1"
     " true_host_reader_wrap=1 no_timeout=1 game=0");
 signal(finished.x,"original Host64 final receipt event failed");
 S3OriginalBridge<S3OriginalBridgeTag>::s_pReaderChannel=nullptr;
}
}
int main(int argc,char** argv) {
 try {
  check(argc==5,"usage --writer|--reader SessionName GUID --paced|--late");
  auto t=wstring(argv[2]);setGuid(argv[3]);
  const bool late=std::strcmp(argv[4],"--late")==0;
  check(late||std::strcmp(argv[4],"--paced")==0,
        "invalid source-exact original minimum mode");
  if(std::strcmp(argv[1],"--writer")==0)writer(argv[2],t,late);
  else if(std::strcmp(argv[1],"--reader")==0)hostReader(argv[2],t,late);
  else throw std::runtime_error("invalid real OS process role");
  return 0;
 } catch(const std::exception& e) {
  std::fprintf(stderr,"IPC1_S3_ORIGINAL_MIN3_NATIVE_FAIL %s\n",e.what());
  return 23;
 }
}
