// SPDX-License-Identifier: MIT
// Native MSVC x86/x64 source-only harness for ACTUAL latest M-owned
// original Client lifecycle template methods (staged S_OK status patch).
// The original Resource Receipts / 64B reply code is compiled and executed;
// a minimal synthetic OLD Bridge_Response queue owns the old UID/HRESULT
// in this harness. This DOES NOT execute original game or real PSCS IPC.
#define REMIX_BRIDGE_CLIENT 1
#include <Windows.h>
#include <cstdint>
#include <cstring>
#include <cstdio>
#include <stdexcept>
namespace Commands {
  enum D3D9Command:uint32_t { Bridge_Response=0x55 };
}
struct GlobalOptions {
  static uint32_t getAckTimeout()noexcept{return 3000;}
};
namespace bridge_util {
  enum class Result:uint8_t { Success=0,Fail=1 };
}
// Imported from M original research branch and patched ONLY in CI stage.
#include "m105_staged_sok_client.h"
namespace m=ldb_m100;
namespace client=ldb_m105_client_lifecycle;
namespace wire=ldb_m105_lifecycle_wire;
namespace host=ldb_m105_host_lifecycle;
static void check(bool ok,const char* where){
 if(!ok)throw std::runtime_error(where);
}
struct OriginalBridgeFake {
 static inline bridge_util::Result waitStatus=bridge_util::Result::Success;
 static inline HRESULT replyStatus=S_OK;
 static inline wire::Wire resourceWire{};
 static inline uint32_t originalUid=0;
 static inline unsigned timesWaited=0,timesPopped=0,timesReadWire=0;
 static bridge_util::Result waitForCommand(Commands::D3D9Command command,
                             uint32_t,void*,bool,uint32_t uid)noexcept{
   ++timesWaited;
   if(command!=Commands::Bridge_Response || uid!=originalUid)
     return bridge_util::Result::Fail;
   return waitStatus;
 }
 static int32_t get_data()noexcept{return int32_t(replyStatus);}
 static uint32_t get_data(void** out)noexcept{
   ++timesReadWire;
   *out=&resourceWire;return sizeof(resourceWire);
 }
 static void pop_front()noexcept{++timesPopped;}
 template<size_t N>
 static bool m105ApplyOriginalLifecycleReply(
       ldb_m105_source::Receipts<N>& source,
       const ldb_m101_callsite::TrustedIdentity& id,
       const wire::Wire& w,uint32_t uid,uint64_t ordinal) {
   return wire::applyAuthenticated(source,id,&w,sizeof(w),
                                   uid,ordinal,true);
 }
 static void reset(uint32_t uid,HRESULT status,
                   const wire::Wire& w)noexcept{
   originalUid=uid;replyStatus=status;resourceWire=w;
   timesWaited=timesPopped=timesReadWire=0;
   waitStatus=bridge_util::Result::Success;
 }
};
static ldb_m101_callsite::TrustedIdentity identity(){
 return {0x1234567800abcdefULL,0x8805,1,2,true};
}
static m::ResourceToken vboToken(){
 return {7,3,2,uint16_t(m::Kind::VertexBuffer),0};
}
static wire::Wire resource(uint32_t uid,uint64_t ordinal,
                            host::Event action){
 const auto id=identity();
 const ldb_m105::DeviceKey d{id.sessionNonce,id.streamId,
                             id.deviceEpoch,0x5bc};
 const host::Receipt r{d,101,uid,ordinal,vboToken(),action};
 wire::Wire w{};
 check(wire::encode(r,&w),"real 64B original Host source receipt encode");
 return w;
}
static void start(){
 check(client::arm(identity(),true),"M original Client Source Runtime arm");
}
static void finish(){
 check(client::disarmAfterQuiescence(),
       "original M Runtime disarm with fully simulated old loan drain");
}
static bool tokenVisible(){
 m::ResourceToken out{};
 return client::runtime().receipts.lookup(
       identity(),101,m::Kind::VertexBuffer,&out);
}
int main(){
 try{
  using OriginalBridge=OriginalBridgeFake;
  // Positive S_FALSE + valid ResourceToken is NOT S_OK and must never
  // arrive at the second old reply DATA read nor modify Source Receipts.
  for(HRESULT positive:{HRESULT(S_FALSE),HRESULT(2),HRESULT(0x103)}){
    start();
    OriginalBridge::reset(100,positive,resource(100,0,host::Event::Created));
    const HRESULT result=client::originalCreateResponse<OriginalBridge>(
                 101,m::Kind::VertexBuffer,100,0);
    check(result==D3DERR_DEVICELOST &&
          client::runtime().faulted && !tokenVisible() &&
          OriginalBridge::timesWaited==1 &&
          OriginalBridge::timesPopped==1 &&
          OriginalBridge::timesReadWire==0,
          "real original Create S_FALSE / non-S_OK poison before resource data");
    finish();
  }
  // Authentic old negative HRESULT retains old Create wrapper failure
  // handling and does NOT manufacture a token or access second DATA item.
  {
    start();
    OriginalBridge::reset(100,D3DERR_INVALIDCALL,
                          resource(100,0,host::Event::Created));
    const HRESULT result=client::originalCreateResponse<OriginalBridge>(
                 101,m::Kind::VertexBuffer,100,0);
    check(result==D3DERR_INVALIDCALL &&
          !client::runtime().faulted && !tokenVisible() &&
          OriginalBridge::timesPopped==1 &&
          OriginalBridge::timesReadWire==0,
          "original negative HRESULT untouched and no 64B expectation");
    finish();
  }
  // Only S_OK+exact original Host Resource Wire authorizes the token.
  {
    start();
    OriginalBridge::reset(100,S_OK,resource(100,0,host::Event::Created));
    const HRESULT result=client::originalCreateResponse<OriginalBridge>(
                 101,m::Kind::VertexBuffer,100,0);
    check(result==S_OK && tokenVisible() &&
          OriginalBridge::timesWaited==1 &&
          OriginalBridge::timesPopped==1 &&
          OriginalBridge::timesReadWire==1,
          "actual M original resource Create S_OK confirmed token once");
    // Original Retire fence happens before old command is issued, using
    // the SAME real M-owned source table as Draw resource resolution.
    const auto token=vboToken();
    check(client::runtime().receipts.beginRetire(identity(),101,token) &&
          !tokenVisible(),"old token fenced before outgoing Retire");
    // S_FALSE Retire with forged-looking good 64B must not clear the
    // source tombstone. Original M Runtime is poisoned, no legacy replay.
    OriginalBridge::reset(101,S_FALSE,resource(101,1,host::Event::Retired));
    const bool retired=client::originalRetireResponse<OriginalBridge>(
                         101,101,1,token);
    check(!retired && client::runtime().faulted &&
          !tokenVisible() && OriginalBridge::timesPopped==1 &&
          OriginalBridge::timesReadWire==0,
          "real original Retire S_FALSE preserves poison/tombstone");
    finish();
  }
  // S_OK authenticated Retire is still allowed, not blocked by patch.
  {
    start();
    OriginalBridge::reset(100,S_OK,resource(100,0,host::Event::Created));
    check(client::originalCreateResponse<OriginalBridge>(
              101,m::Kind::VertexBuffer,100,0)==S_OK,
          "real original initial Create for Retire control");
    const auto token=vboToken();
    check(client::runtime().receipts.beginRetire(identity(),101,token),
          "retire token is known old source");
    OriginalBridge::reset(101,S_OK,resource(101,1,host::Event::Retired));
    check(client::originalRetireResponse<OriginalBridge>(
              101,101,1,token) &&
          !client::runtime().faulted &&
          !tokenVisible() && OriginalBridge::timesPopped==1 &&
          OriginalBridge::timesReadWire==1,
          "real original S_OK Retire confirmed through exact 64B Wire");
    finish();
  }
  std::puts("M105_S2_REAL_ORIGINAL_CLIENT_SOK_NATIVE_PASS "
    "Create_S_FALSE_no_token=1 Create_positive_nonSOK_poison=1 "
    "old_negative_HRESULT_preserved=1 Create_S_OK_token=1 "
    "Retire_S_FALSE_fence=1 Retire_S_OK=1 "
    "original_UID_wait_and_reply_pop_exact=1 game_runtime=0");
  return 0;
 }catch(const std::exception& e){
  std::fprintf(stderr,"M105_S2_REAL_ORIGINAL_CLIENT_SOK_NATIVE_FAIL %s\n",
               e.what());
  return 1;
 }
}
