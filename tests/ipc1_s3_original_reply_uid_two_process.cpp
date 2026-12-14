// SPDX-License-Identifier: MIT
// Original NVIDIA two-PID reply UID test: x64 Host original Command sends
// Bridge_Response; x86 Client executes original exact waitForCommand.
// Actual original IpcChannel, Header12, shared memory and semaphore source.
// NOT the actual game executable handshake.
#ifndef NOMINMAX
#define NOMINMAX 1
#endif
#include <windows.h>
#include <objbase.h>
#include <atomic>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <stdexcept>
#include <string>
#include "util_common.h"
#include "util_commands.h"
#include "util_guid.h"
#include "ipc1_s3_original_reply_timeout_shim.h"
#include "util_circularbuffer.h"
#include "util_bridge_state.h"
using namespace bridge_util;
#include "util_ipcchannel.h"
#include "log/log_strings.h"
#ifndef ZoneScoped
#define ZoneScoped
#endif
static_assert(sizeof(Header)==12 && offsetof(Header,dataOffset)==4
              && offsetof(Header,pHandle)==8,"NVIDIA Header12 ABI drift");
bridge_util::Guid gUniqueIdentifier;
bool gbBridgeRunning=true;
namespace bridge_util {
void Logger::debug(const std::string&) {}
void Logger::info(const std::string&) {}
void Logger::warn(const std::string&) {}
void Logger::err(const std::string& s){std::fprintf(stderr,"UPSTREAM_ERR %s\n",s.c_str());}
void Logger::trace(const std::string&) {}
void Logger::errLogMessageBoxAndExit(const std::string& s){throw std::runtime_error(s);}
}
struct OriginalTag {};
template<typename BridgeId> struct S3OriginalBridge {
 using DataT=uint32_t;
 inline static WriterChannel* s_pWriterChannel=nullptr;
 inline static ReaderChannel* s_pReaderChannel=nullptr;
 inline static int32_t s_curBatchStartPos=-1;
 inline static size_t s_cmdCounter=0;
 inline static uint32_t s_cmdUID=0;
 static ReaderChannel& getReaderChannel(){return *s_pReaderChannel;}
 static void syncDataQueue(size_t,bool);
 static Result waitForCommand(const Commands::D3D9Command&,DWORD,
                              std::atomic<bool>*,bool,UID);
 struct Command {
  const Commands::D3D9Command m_command;
  const uint32_t m_handle;
  const Commands::Flags m_commandFlags;
  Command(const Commands::D3D9Command,uintptr_t,const Commands::Flags);
  ~Command();
#include "ipc1_s3_original_command_upload.inl"
 };
};
#define DECL_BRIDGE_FUNC(RETURN_T,NAME,...) template<typename BridgeId> RETURN_T S3OriginalBridge<BridgeId>::NAME(__VA_ARGS__)
#include "ipc1_s3_original_syncdata.inl"
#include "ipc1_s3_original_reply_wait.inl"
#undef DECL_BRIDGE_FUNC
#define DECL_COMMAND_FUNC(RETURN_T,NAME,...) template<typename BridgeId> RETURN_T S3OriginalBridge<BridgeId>::Command::NAME(__VA_ARGS__)
#include "ipc1_s3_original_command_lifecycle.inl"
#undef DECL_COMMAND_FUNC
namespace {
constexpr uint32_t kExpected=76002,kStale=76001;
constexpr uint32_t kBadValue=0x34128759,kGoodValue=0x97148263;
void ck(bool b,const char* why){if(!b)throw std::runtime_error(why);}
struct Handle {
 HANDLE x=nullptr;
 explicit Handle(HANDLE h=nullptr):x(h){}
 Handle(Handle&& o)noexcept:x(o.x){o.x=nullptr;}
 Handle(const Handle&)=delete;Handle& operator=(const Handle&)=delete;
 ~Handle(){if(x)CloseHandle(x);}
};
std::wstring identifier(const char* c){
 std::wstring w;
 for(size_t i=0;c[i];++i){char v=c[i];
  ck(i<45 && ((v>='A'&&v<='Z')||(v>='a'&&v<='z')||
          (v>='0'&&v<='9')),"unsafe reply test session name");
  w.push_back(static_cast<wchar_t>(v));
 }
 ck(!w.empty(),"empty session name");return w;
}
void setGUID(const char* c) {
 std::string s(c);ck(s.size()==36,"GUID length");
 std::wstring w(s.begin(),s.end());wchar_t* p=&w[0];
 ck(gUniqueIdentifier.setGuid(&p),"NVIDIA GUID setup rejected");
}
std::wstring ev(const std::wstring& t,const wchar_t* part){
 return L"Local\\IPC1_S3_REPLY_ORIGINAL_"+t+L"_"+part;
}
void wait(HANDLE h,DWORD ms,const char* why){
 ck(h && WaitForSingleObject(h,ms)==WAIT_OBJECT_0,why);
}
Handle make(const std::wstring& t,const wchar_t* what){
 Handle h(CreateEventW(nullptr,FALSE,FALSE,ev(t,what).c_str()));
 ck(h.x!=nullptr,"CreateEvent failed");return h;
}
Handle open(const std::wstring& t,const wchar_t* what){
 for(int i=0;i<100;++i){
  HANDLE h=OpenEventW(SYNCHRONIZE|EVENT_MODIFY_STATE,FALSE,
                      ev(t,what).c_str());
  if(h)return Handle(h);
  Sleep(40);
 }
 throw std::runtime_error("OpenEvent Host64 event missing");
}
void publish(WriterChannel& channel,uint32_t uid,uint32_t payload){
 {
  S3OriginalBridge<OriginalTag>::Command c(
     Commands::Bridge_Response,uintptr_t(uid),0);
  ck(channel.pbCmdInProgress->load(),"original Host ctor lacked in-progress flag");
  c.send_data(4,&payload);
  // NVIDIA ORIGINAL destructor must publish the 12B response Header.
 }
 ck(!channel.pbCmdInProgress->load(),"original Host destructor left active batch");
}
void sender(const std::string& name,const std::wstring& tag){
 auto stale=make(tag,L"STALE");
 auto staleRead=make(tag,L"STALE_READ");
 auto good=make(tag,L"GOOD");
 auto goodRead=make(tag,L"GOOD_READ");
 WriterChannel w(name,1024,8,0);
 ck(w.m_cmdMemSize==352 && w.data->get_total_size()==168,
    "NVIDIA reverse WriterChannel layout incorrect");
 S3OriginalBridge<OriginalTag>::s_pWriterChannel=&w;
 publish(w,kStale,kBadValue);
 ck(w.data->get_pos()==2 && !w.commands->isEmpty(),
    "original first response not published by destructor");
 ck(SetEvent(stale.x)!=0,"signal stale failed");
 wait(staleRead.x,10000,"original Client32 never drained stale response");
 publish(w,kExpected,kGoodValue);
 ck(w.data->get_pos()==4 && !w.commands->isEmpty(),
    "original second response offset incorrect");
 ck(SetEvent(good.x)!=0,"signal correct response failed");
 wait(goodRead.x,10000,"original Client32 never accepted genuine reply");
 ck(S3OriginalBridge<OriginalTag>::s_cmdCounter==2,
    "original Host command constructor counter mismatch");
 std::puts("IPC1_S3_ORIGINAL_HOST64_RESPONSE_COMMAND_PUBLISH_PASS"
   " original_ctor_dtor=1 original_inline_send_data=1"
   " genuine_original_reverse_channel=1 original_header12=1"
   " original_two_responses=1 original_host64=1 game=0");
 S3OriginalBridge<OriginalTag>::s_pWriterChannel=nullptr;
}
void pop(ReaderChannel& c,uint32_t uid,uint32_t value){
 Result status=Result::Failure;
 const Header h=c.commands->pull(status,200);
 ck(status==Result::Success && h.command==Commands::Bridge_Response
    && h.pHandle==uid,"wrong NVIDIA response Header UID");
 void* p=nullptr;const uint32_t n=c.data->pull(&p);
 ck(n==4 && p && *static_cast<const uint32_t*>(p)==value,
    "original NVIDIA reply payload changed");
 ck(h.dataOffset==c.data->get_pos(),"original reply data offset mismatch");
 *c.serverDataPos=static_cast<int64_t>(c.data->get_pos());
}
void receiver(const std::string& name,const std::wstring& tag){
 auto stale=open(tag,L"STALE");
 auto staleRead=open(tag,L"STALE_READ");
 auto good=open(tag,L"GOOD");
 auto goodRead=open(tag,L"GOOD_READ");
 wait(stale.x,10000,"original Host64 first reply absent");
 ReaderChannel c(name,1024,8,0);
 ck(c.m_cmdMemSize==352 && c.data->get_total_size()==168,
    "original Client32 reverse ReaderChannel layout incorrect");
 S3OriginalBridge<OriginalTag>::s_pReaderChannel=&c;
 auto s=S3OriginalBridge<OriginalTag>::waitForCommand(
     Commands::Bridge_Response,20,nullptr,true,kExpected);
 ck(s==Result::Timeout && !c.commands->isEmpty(),
    "original exact UID-specific response wait did not reject stale UID");
 // ORIGINAL NVIDIA Bridge_Any shortcircuits verifyUID: record expected
 // negative semantics, NEVER accept this as an authenticated reply.
 s=S3OriginalBridge<OriginalTag>::waitForCommand(
     Commands::Bridge_Any,20,nullptr,true,kExpected);
 ck(s==Result::Success && !c.commands->isEmpty(),
    "original Any/verifyUID shortcircuit behavior drifted");
 pop(c,kStale,kBadValue);
 ck(SetEvent(staleRead.x)!=0,"signal stale read failed");
 wait(good.x,10000,"Host64 exact response missing");
 s=S3OriginalBridge<OriginalTag>::waitForCommand(
     Commands::Bridge_Response,200,nullptr,true,kExpected);
 ck(s==Result::Success,"original expected UID response not accepted");
 pop(c,kExpected,kGoodValue);
 ck(c.commands->isEmpty(),"original two-reply queue did not drain");
 ck(SetEvent(goodRead.x)!=0,"signal matched response drain failed");
 std::puts("IPC1_S3_ORIGINAL_CLIENT32_REPLY_WAIT_SOURCE_EXACT_PASS"
    " original_waitForCommand=1 original_header12=1"
    " stale_uid_timeout=1 stale_reply_preserved=1"
    " Bridge_Any_verifyUID_bypass_expected_negative=1"
    " explicit_stale_discard=1 matched_uid_response=1"
    " original_reverse_blob_payload_checks=2 game=0");
 S3OriginalBridge<OriginalTag>::s_pReaderChannel=nullptr;
}
}
int main(int argc,char** argv){
 try{
  ck(argc==4,"usage --host|--client sessionName GUID");
  auto tag=identifier(argv[2]);setGUID(argv[3]);
  if(std::strcmp(argv[1],"--host")==0)sender(argv[2],tag);
  else if(std::strcmp(argv[1],"--client")==0)receiver(argv[2],tag);
  else throw std::runtime_error("unknown reply test role");
  return 0;
 }catch(const std::exception& e){
  std::fprintf(stderr,"IPC1_S3_ORIGINAL_REPLY_TWO_PROCESS_FAIL %s\n",e.what());
  return 14;
 }
}
