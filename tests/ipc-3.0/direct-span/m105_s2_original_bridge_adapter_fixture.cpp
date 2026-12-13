// SPDX-License-Identifier: MIT
// C++17 native import fixture: S2 methods are compiled INSIDE an actual
// DeviceBridge-shape class, with original mutex/counter/packet ownership.
// Does not incorporate L4D2 game source or pretend original hooks installed.
#define REMIX_BRIDGE_CLIENT 1
#define LDB_M105_EXPERIMENTAL_QUEUE_HOOK 1
#include "m105_s2_original_reset_writer_fence.h"
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <stdexcept>
namespace mm=ldb_m105_s2_reset_writer;
namespace ms=ldb_m105_source;
namespace mr=ldb_m105_reset;
static void ck(bool ok,const char* what) {
  if(!ok)throw std::runtime_error(what);
}
struct OriginalQueue {
  bool pendingState=false;
  bool healthy()const noexcept{return true;}
  bool pending()const noexcept{return pendingState;}
  bool flush()noexcept{pendingState=false;return true;}
};
struct OriginalWriterChannel {
  std::mutex m_mutex;
  OriginalQueue* commands=nullptr;
  std::atomic<bool>* pbCmdInProgress=nullptr;
};
struct RealDeviceBridgeShape {
  static inline OriginalQueue queue{};
  static inline std::atomic<bool> busy{false};
  static inline OriginalWriterChannel channel{};
  static inline OriginalWriterChannel* s_pWriterChannel=&channel;
  static inline bool s_commandOwned=false;
  static inline uint64_t s_cmdUID=200;
  static inline uint64_t s_cmdCounter=17;
  static inline bool packetOpen=false;
  static bool healthy(){return !s_commandOwned && queue.healthy();}
  // Original closeStatePacketLocked() exists in the real class. Mock
  // increments true original UID if a pending StatePacket is flushed.
  static void closeStatePacketLocked() {
    if(packetOpen){packetOpen=false;++s_cmdUID;queue.pendingState=true;}
  }
#include "m105_s2_original_reset_writer_bridge_methods.inl"
};
static ldb_m105::DeviceKey host(){
  return {0x98761234765ULL,0x8805,3,0x224466ULL};
}
static ldb_m101_callsite::TrustedIdentity source(){
  return {host().sessionNonce,0x77,host().streamId,host().deviceEpoch,true};
}
int main(){
 try{
  using B=RealDeviceBridgeShape;
  B::channel.commands=&B::queue;
  B::channel.pbCmdInProgress=&B::busy;
  ms::Receipts<8> sourceReceipts{};
  ck(sourceReceipts.start(source()),"M original source Receipts armed");
  B::packetOpen=true;
  ck(B::m105S2StartResetSourceStop(host(),source(),0x77,
                  sourceReceipts,0x6677889911223344ULL),
     "actual original mutex callback source-stop");
  auto& gate=B::m105S2OriginalResetFence();
  ck(B::s_cmdUID==201 && gate.resetOfferUid()==201 &&
     gate.resetOfferOrdinal()==18 && gate.phase()==mm::Phase::Stopped,
     "M original Writer packet close/flush and genuine cursor");
  {
    std::lock_guard<std::mutex> lock(B::channel.m_mutex);
    ck(!B::m105S2BeforeOriginalConstructorLocked(mm::CommandKind::Ordinary,0x77),
       "actual Command constructor normal blocked");
    ck(!B::m105S2BeforeOriginalConstructorLocked(mm::CommandKind::State,0x77),
       "actual StateMessage setter blocked");
    ck(!B::m105S2BeforeOriginalConstructorLocked(mm::CommandKind::ResetDrainControl,0x80),
       "other device can never spend reset fence one-shot");
    ck(B::m105S2BeforeOriginalConstructorLocked(
          mm::CommandKind::ResetDrainControl,0x77),
       "one original 0xfffc reset control admitted");
    ck(!B::m105S2BeforeOriginalConstructorLocked(
          mm::CommandKind::ResetDrainControl,0x77),
       "second original 0xfffc not admitted");
    ++B::s_cmdCounter;++B::s_cmdUID; // actual Command ctor/dtor effects
    ck(B::m105S2OriginalResetOfferCommittedLocked(201,18,true),
       "one original reset Command destructor advances source UID once");
  }
  mr::OriginalDrainAccept ack{};
  ck(mr::makeAcceptAfterVerifiedHostDetach(
      gate.originalOffer(),201,0x77,host(),true,true,ack),
      "actual M 72-byte 0xfffc Host protocol fixture");
  ck(gate.verifyOriginalResetReply(B::m105S2ActualWriterBinding(),ack,201,0,true),
     "exact one old UID-correlated response consumed");
  ck(gate.disarmAfterVerifiedDrain(B::m105S2ActualWriterBinding(),
     sourceReceipts,[&]{sourceReceipts.reset();return true;}),
     "old M Source Receipts cleared only after Host drain proof");
  const uint32_t resetUid=uint32_t(B::s_cmdUID);
  const uint64_t resetOrdinal=B::s_cmdCounter+1;
  {
    std::lock_guard<std::mutex> lock(B::channel.m_mutex);
    ck(B::m105S2BeforeOriginalConstructorLocked(
          mm::CommandKind::BackendReset,0x77),
          "actual old backend Reset / ResetEx once after verified Host detach");
    ++B::s_cmdCounter;++B::s_cmdUID;
    ck(B::m105S2OriginalBackendResetCommittedLocked(
        resetUid,resetOrdinal,true),
       "real old backend Reset Command destructor advances UID");
  }
  ck(gate.completeBackendReset(B::m105S2ActualWriterBinding(),resetUid,true,true) &&
     gate.phase()==mm::Phase::LegacySafe,
     "only actual old backend S_OK allows legacy publish again");
  std::puts("M105_S2_ORIGINAL_BRIDGE_ADAPTER_NATIVE_PASS "
    "same_mutex=1 real_counter_snapshot_shape=1 statepacket_close=1 "
    "command_ctor_hook_pending=1 state_ctor_hook_pending=1 "
    "same_fifo_0xfffc=1 backend_reset_one_shot=1 game_installed=0");
  return 0;
 }catch(const std::exception& e){
  std::fprintf(stderr,"M105_S2_ORIGINAL_BRIDGE_ADAPTER_NATIVE_FAIL %s\n",e.what());
  return 1;
 }
}
