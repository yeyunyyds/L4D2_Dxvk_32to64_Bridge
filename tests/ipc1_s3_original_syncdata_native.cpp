// SPDX-License-Identifier: MIT
// Native MSVC x86/x64 exercise EXACT EXTRACTED NVIDIA original
// util_bridgecommand.cpp::Bridge<...>::syncDataQueue body, compiled against
// REAL NVIDIA IpcChannel, SharedMemory, NamedSemaphore, DataQueue.
//
// This is a deterministic adversarial UNIT fixture, NOT a game DLL, NOT
// a native full BridgeCommand::Command integration, NOT cross-PID.
// The positive ReaderChannel thread posts a semaphore after observing the
// actual original shared marker; its signal is deliberately NOT treated as
// proof of all previous data reads/credits.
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
#include <exception>
#include <stdexcept>
#include <string>
#include <thread>
#include <vector>
#include "util_common.h"
#include "util_commands.h"
#include "util_guid.h"
#include "ipc1_s3_original_sync_timeout_shim.h"
#include "util_circularbuffer.h"
using namespace bridge_util;
#include "util_ipcchannel.h"
#include "log/log_strings.h"
static_assert(sizeof(Header)==12,"original NVIDIA Header width");
bridge_util::Guid gUniqueIdentifier;
namespace {
std::atomic<uint32_t> g_originalErrorLogs{0};
std::atomic<uint32_t> g_originalWarnings{0};
}
namespace bridge_util {
void Logger::debug(const std::string&) {}
void Logger::info(const std::string&) {}
void Logger::warn(const std::string&) {g_originalWarnings.fetch_add(1);}
void Logger::err(const std::string& text){
 if(text.find("Max retries reached waiting on the server")!=std::string::npos)
    g_originalErrorLogs.fetch_add(1);
 else
    std::fprintf(stderr,"IPC1_S3_ORIGINAL_LOG_ERROR %s\n",text.c_str());
}
void Logger::trace(const std::string&) {}
void Logger::errLogMessageBoxAndExit(const std::string& s){
 throw std::runtime_error("ORIGINAL_SYNC_FATAL: "+s);
}
}
struct S3OriginalSyncFixture {
 inline static WriterChannel* s_pWriterChannel=nullptr;
 inline static int32_t s_curBatchStartPos=-1;
 static void syncDataQueue(size_t expectedMemUsage,bool posResetOnLastIndex);
};
// The extraction script pins util_bridgecommand.cpp's ORIGINAL Git blob
// a3bed63a88cbff78b5db8b7213b4373ea50bc8ec and emits its entire
// verbatim syncDataQueue function with no edits to the function body.
// The only macro adapts its class-scoped generated C++ method declaration.
#define DECL_BRIDGE_FUNC(RETURN_T, NAME, ...) RETURN_T S3OriginalSyncFixture::NAME(__VA_ARGS__)
#include "ipc1_s3_original_syncdata.inl"
#undef DECL_BRIDGE_FUNC
namespace {
void require(bool ok,const char* msg){
 if(!ok)throw std::runtime_error(msg);
}
void attachName(const char* n){
 std::string s(n);
 require(s.size()==36,"GUID invalid length");
 for(auto c:s)require((c>='0'&&c<='9')||(c>='a'&&c<='f')||
                      (c>='A'&&c<='F')||c=='-',"GUID invalid chars");
 std::wstring w(s.begin(),s.end());wchar_t* p=&w[0];
 require(gUniqueIdentifier.setGuid(&p),"original NVIDIA GUID setGuid failed");
}
std::vector<uint8_t> fill(size_t n,uint32_t tag) {
 std::vector<uint8_t> bytes(n);
 for(size_t i=0;i<n;++i)bytes[i]=uint8_t((i*17+tag*29+(i>>2))&255);
 return bytes;
}
void batch(WriterChannel& channel,size_t bytes) {
 auto& data=*channel.data;
 S3OriginalSyncFixture::s_curBatchStartPos=static_cast<int32_t>(data.get_pos());
 const auto memUsed=(bytes+3)/4+1;
 S3OriginalSyncFixture::syncDataQueue(memUsed,true);
 const auto b=fill(bytes,static_cast<uint32_t>(data.get_pos()));
 require(data.push(bytes,b.data())==Result::Success,
         "actual original DataQueue push failed while constructing wraps");
}
void testOriginalWait(bool positive,const std::string& name) {
 WriterChannel channel(name,1024,8,0);
 require(channel.m_cmdMemSize==352 && channel.data->get_total_size()==168,
         "actual NVIDIA IpcChannel layout mismatch");
 S3OriginalSyncFixture::s_pWriterChannel=&channel;
 g_originalErrorLogs.store(0);g_originalWarnings.store(0);
 // Original sync invoked *before every push* as in Command::send_data.
 // Three source-algorithm calls construct a real first wrap and maintain
 // the original serverResetPosRequired bit on the shared channel.
 batch(channel,616); // 155 32-bit words including size
 require(channel.data->get_pos()==155,"original first chunk offset");
 batch(channel,124); // original blob wraps at tail, ends word 31
 require(channel.data->get_pos()==31 &&
         *channel.serverResetPosRequired,
         "real original first data wrap was not recorded");
 batch(channel,480); // reaches 152 words, still pending first-wrap flag
 require(channel.data->get_pos()==152 &&
         *channel.serverResetPosRequired,
         "original pending first wrap missing");
 // Next original 124B payload needs a second wrap. With the REAL old
 // first-wrap flag still set, exact original syncDataQueue must wait.
 std::exception_ptr hostFailure=nullptr;
 std::atomic<bool> sawHostMarker{false};
 std::thread reader;
 if(positive) {
  reader=std::thread([&]{
   try{
    ReaderChannel host(name,1024,8,0);
    require(host.sharedMem->data()!=nullptr,"host original mapping not present");
    auto start=GetTickCount64();
    bool marker=false;
    while(GetTickCount64()-start<3000){
      // Same native mapped 64B reserve, observed by the ReaderChannel.
      auto at=static_cast<volatile const int64_t*>(host.clientDataExpectedPos);
      if(*at==151){marker=true;break;}
      Sleep(2);
    }
    require(marker,"host never physically saw pending original overwrite marker");
    require(*host.serverResetPosRequired,"host original pending wrap flag missing");
    sawHostMarker.store(true);
    Sleep(98); // longer than first semaphore timeout, shorter than 3 retries
    host.dataSemaphore->release(); // REAL original NamedSemaphore source
   }catch(...){hostFailure=std::current_exception();}
  });
 }
 S3OriginalSyncFixture::s_curBatchStartPos=152;
 const auto start=GetTickCount64();
 S3OriginalSyncFixture::syncDataQueue(32,true);
 const auto duration=GetTickCount64()-start;
 if(positive){
   reader.join();
   if(hostFailure)std::rethrow_exception(hostFailure);
   require(sawHostMarker.load(),"source marker not observed by original ReaderChannel");
   require(duration>=75 && duration<=2600,"physical original semaphore wait bound");
   require(g_originalWarnings.load()>0,"original overwrite warning not emitted");
   require(g_originalErrorLogs.load()==0,
           "real Host semaphore release reported exhausted retries");
   require(*channel.clientDataExpectedPos==-1 &&
           *channel.serverResetPosRequired,
           "original second-wrap handshake should re-arm required-read-wrap flag");
   std::printf("IPC1_S3_ORIGINAL_BRIDGECOMMAND_SYNC_WAIT_NATIVE_PASS"
               " exact_source_body=1 real_original_ipcchannel=1"
               " first_wrap_source_generated=1 second_wrap_wait=1"
               " original_named_semaphore_release=1"
               " host_physically_saw_wait_marker=1"
               " prior_host_data_credit_verified=0"
               " test_same_process_reader_thread=1 game=0\n");
 }else{
   // No ReaderChannel and no semaphore release. The real NVIDIA function
   // logs exhausted retries, CLEARS shared markers, RETURNS VOID.
   // Caller is therefore free to issue a later original DataQueue.push
   // without any positive proof that a reader released space.
   require(duration>=185 && duration<4000,"negative original retry timeout bound");
   require(g_originalErrorLogs.load()>=1,
           "original exhausted retry diagnostic unexpectedly absent");
   require(*channel.clientDataExpectedPos==-1 &&
           *channel.serverResetPosRequired,
           "original retry negative should preserve the new pending second-wrap flag");
   const auto* old=channel.data->data();
   std::vector<uint32_t> snapshot(old,old+31);
   const auto b=fill(124,0x55aa);
   require(channel.data->push(b.size(),b.data())==Result::Success,
           "real original queue did not permit write after no-reader timeout");
   require(channel.data->get_pos()==31,"original DataQueue second rollover unexpected");
   require(std::memcmp(snapshot.data(),old,31*sizeof(uint32_t))!=0,
           "no-reader original buffer not overwritten after sync returned");
   std::printf("IPC1_S3_ORIGINAL_BRIDGECOMMAND_NO_READER_NEGATIVE_CONFIRMED"
               " exact_source_body=1 original_error_logged=1"
               " waited_finite_retries=1 original_method_returned=1"
               " no_reader_ack=1 original_buffer_overwritten=1"
               " FAIL_OPEN_RISK=1 positive_correctness=0 game=0\n");
 }
 S3OriginalSyncFixture::s_pWriterChannel=nullptr;
}
}
int main(int argc,char** argv){
 try{
  require(argc==4,"usage: --positive|--negative channelName guid");
  attachName(argv[3]);
  const std::string name=argv[2];
  require(name.size()>=3 && name.size()<=56,"bad channel name size");
  if(std::strcmp(argv[1],"--positive")==0)testOriginalWait(true,name);
  else if(std::strcmp(argv[1],"--negative")==0)testOriginalWait(false,name);
  else throw std::runtime_error("invalid native test mode");
  return 0;
 }catch(const std::exception& e){
  std::fprintf(stderr,"IPC1_S3_ORIGINAL_BRIDGECOMMAND_SYNC_NATIVE_FAIL %s\n",e.what());
  return 9;
 }
}
