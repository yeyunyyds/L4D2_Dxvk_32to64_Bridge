// SPDX-License-Identifier: MIT
// ACTUAL M Reset 72B offer/accept and Source Receipts + S2 mutex gate.
// A deterministic mock emulates original DeviceBridge writer counters/mutex,
// NOT a live x86 game Command constructor or authenticated x64 Host loan.
#include "m105_s2_original_reset_writer_fence.h"
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <stdexcept>
#include <thread>
#include <vector>

using namespace ldb_m105_s2_reset_writer;
namespace mr=ldb_m105_reset;
namespace ms=ldb_m105_source;
namespace mc=ldb_m100;
namespace mm=ldb_m101_callsite;
static void ck(bool yes,const char* error) {
  if(!yes)throw std::runtime_error(error);
}
struct OriginalWriter {
  std::mutex originalMutex;
  bool healthy=true;
  bool activeCommand=false;
  bool pendingState=false;
  bool flushWorks=true;
  uint64_t nextUid=100;
  uint64_t frameCounter=47;
  uint32_t flushCount=0;
  static bool healthyFn(void* v) {
    return static_cast<OriginalWriter*>(v)->healthy;
  }
  static bool busy(void* v) {
    return static_cast<OriginalWriter*>(v)->activeCommand;
  }
  static bool flush(void* v) {
    auto& w=*static_cast<OriginalWriter*>(v);
    if(!w.flushWorks)return false;
    ++w.flushCount;
    if(w.pendingState) {
      ++w.nextUid;w.pendingState=false;
    }
    return true;
  }
  static uint64_t uid(void* v) {
    return static_cast<OriginalWriter*>(v)->nextUid;
  }
  static uint64_t ordinalCounter(void* v) {
    return static_cast<OriginalWriter*>(v)->frameCounter;
  }
  OriginalWriterBinding bind() {
    return {&originalMutex,this,&healthyFn,&busy,&flush,&uid,
            &ordinalCounter};
  }
};
static DeviceKey hostKey(uint32_t epoch=7){
  return {0x9911aa22cc33dd44ULL,0x8805,epoch,0xabcd2233ULL};
}
static mm::TrustedIdentity sourceId(uint32_t epoch=7){
  return {hostKey(epoch).sessionNonce,0x77,
          hostKey(epoch).streamId,epoch,true};
}
static mc::ResourceToken vbToken(uint32_t epoch=7){
  return {1,2,epoch,uint16_t(mc::Kind::VertexBuffer),0};
}
static bool attempt(OriginalWriterFence& fence,OriginalWriter& w,
                    CommandKind kind,uint32_t handle=0x77) {
  std::lock_guard<std::mutex> lock(w.originalMutex);
  const auto uid=w.nextUid;
  const auto prev=w.frameCounter;
  if(!fence.admitOriginalWriterCommandLocked(kind,handle,uint32_t(uid),prev))
    return false;
  ++w.frameCounter;
  ++w.nextUid;
  return true;
}
static OriginalDrainAccept goodHostReply(const OriginalWriterFence& f) {
  OriginalDrainAccept reply{};
  ck(mr::makeAcceptAfterVerifiedHostDetach(
       f.originalOffer(),f.resetOfferUid(),0x77,hostKey(),
       true,true,reply),"fixture M real 72B Host response construct");
  return reply;
}
static void confirmPublished(OriginalWriterFence& g,OriginalWriter& w) {
  std::lock_guard<std::mutex> lock(w.originalMutex);
  ck(g.noteActualResetOfferPublishedLocked(
        g.resetOfferUid(),g.resetOfferOrdinal(),w.nextUid,true),
     "actual original offer UID committed once");
}
static void start(OriginalWriterFence& g,OriginalWriter& w,
                  const ms::Receipts<8>& source) {
  ck(g.requestStop(w.bind(),hostKey(),sourceId(),0x77,source,
                   0x123456789abcdef1ULL),
     "genuine original source writer stop requested");
  ck(g.phase()==Phase::Stopped &&
     g.originalOffer().originalCommandUid==w.nextUid &&
     g.originalOffer().originalCommandOrdinal==w.frameCounter+1 &&
     g.originalOffer().originalCommandUid!=
        g.originalOffer().originalCommandOrdinal,
     "source UID and original frame ordinal independent");
}
static void offered(OriginalWriterFence& g,OriginalWriter& w) {
  ck(!attempt(g,w,CommandKind::Ordinary),"deny old Normal Command");
  ck(!attempt(g,w,CommandKind::State),"deny batched StateMessage");
  const auto before=w.nextUid;
  ck(attempt(g,w,CommandKind::ResetDrainControl),
     "allow exactly one original 0xfffc at old source UID");
  ck(!attempt(g,w,CommandKind::ResetDrainControl),
     "deny second original 0xfffc");
  ck(w.nextUid==before+1,"no UID consumed by rejected original writers");
  confirmPublished(g,w);
  ck(g.phase()==Phase::AwaitingOldReply,
     "wait for old UID correlated Reset host receipt outside mutex");
}
static ms::Receipts<8> sourceReady(){
  ms::Receipts<8> r{};
  ck(r.start(sourceId()),"source receipt table legitimately armed");
  return r;
}
int main(){
  try{
    // Unarmed/returned-to-legacy may use old native commands/state,
    // but must NEVER originate the reserved experimental 0xfffc control.
    {
      OriginalWriter w;OriginalWriterFence g;
      ck(attempt(g,w,CommandKind::Ordinary) &&
         attempt(g,w,CommandKind::State),
         "legacy command and StateMessage unchanged before opt-in");
      const auto originalUid=w.nextUid;
      ck(!attempt(g,w,CommandKind::ResetDrainControl) &&
         !attempt(g,w,CommandKind::BackendReset) &&
         w.nextUid==originalUid,
         "unarmed source cannot create forged old Reset drain control");
    }
    // 1. Real M Source Receipts gate: active VB, then retiring tombstone,
    // both BUSY. A simple client-side empty boolean cannot bypass it.
    {
      OriginalWriter w;OriginalWriterFence g;auto source=sourceReady();
      ck(source.confirmedCreate(sourceId(),301,mc::Kind::VertexBuffer,
          vbToken(),true),"verified real M ResourceToken");
      ck(!g.requestStop(w.bind(),hostKey(),sourceId(),0x77,source,8) &&
         g.phase()==Phase::Unarmed,"live authenticated token blocks stop");
      ck(source.beginRetire(sourceId(),301,vbToken()),
         "tombstone prior to real old Retire ACK");
      ck(!g.requestStop(w.bind(),hostKey(),sourceId(),0x77,source,8),
         "Retire Host ACK outstanding blocks stop");
      ck(source.confirmedRetire(sourceId(),301,vbToken(),true),
         "retire original confirmed ACK clears tombstone");
      start(g,w,source);
    }
    // 2. Original state packet close changes UID, but original frame
    // ordinal is separate. No offerUid+1/UID==ordinal approximation.
    {
      OriginalWriter w;OriginalWriterFence g;auto source=sourceReady();
      w.pendingState=true;start(g,w,source);
      ck(g.resetOfferUid()==101 && g.resetOfferOrdinal()==48 &&
         w.flushCount==1,"original pending state drained before snapshot");
      offered(g,w);
      auto ack=goodHostReply(g);
      ck(g.verifyOriginalResetReply(w.bind(),ack,g.resetOfferUid(),0,true),
         "actual original old ACK S_OK exact challenge validated");
      ck(g.disarmAfterVerifiedDrain(w.bind(),source,[&](){
           source.reset();return true;}),
         "M exact old Source Runtime disarmed under mutex");
      ck(g.phase()==Phase::BackendResetReady,
         "Host accepted drain but no legacy Reset automatically published");
      ck(!attempt(g,w,CommandKind::Ordinary) &&
         !attempt(g,w,CommandKind::State),
         "no legacy old source publication before original backend Reset");
      const uint32_t resetUid=uint32_t(w.nextUid);
      const uint64_t resetOrdinal=w.frameCounter+1;
      ck(attempt(g,w,CommandKind::BackendReset),
         "exactly one original D3D9 Reset transport allowed");
      ck(!attempt(g,w,CommandKind::BackendReset),
         "no second Reset or replay before first result");
      {
        std::lock_guard<std::mutex> lock(w.originalMutex);
        ck(g.noteActualBackendResetPublishedLocked(resetUid,resetOrdinal,
              w.nextUid,true),"Backend Reset original UID published once");
      }
      ck(!g.completeBackendReset(w.bind(),resetUid+1,true,true),
         "wrong backend Reset UID cannot confirm next epoch");
      ck(g.phase()==Phase::Poisoned,"bad old backend Reset reply terminal");
    }
    // 3. Full source-only positive chain. Host has been called through
    // actual M Reset wire but real COM/Host quiescence are SYNTHETIC here.
    {
      OriginalWriter w;OriginalWriterFence g;auto source=sourceReady();
      start(g,w,source);offered(g,w);
      auto ack=goodHostReply(g);
      ck(g.verifyOriginalResetReply(w.bind(),ack,g.resetOfferUid(),0,true),
         "genuine old UID S_OK+72B accepted");
      ck(!g.verifyOriginalResetReply(w.bind(),ack,g.resetOfferUid(),0,true),
         "duplicate Host Reset ACK cannot reenter");
      ck(g.disarmAfterVerifiedDrain(w.bind(),source,[&](){
            source.reset();return true;}),
         "verified original writer mutex disarm");
      const uint32_t resetUid=uint32_t(w.nextUid);
      const uint64_t originalOrdinal=w.frameCounter+1;
      ck(attempt(g,w,CommandKind::BackendReset),
         "one real original D3D9 Reset command admitted");
      {
        std::lock_guard<std::mutex> lock(w.originalMutex);
        ck(g.noteActualBackendResetPublishedLocked(resetUid,
              originalOrdinal,w.nextUid,true),"old backend Reset committed");
      }
      ck(g.completeBackendReset(w.bind(),resetUid,true,true),
         "original backend D3D9 S_OK reply consumed once");
      ck(g.phase()==Phase::LegacySafe &&
         attempt(g,w,CommandKind::Ordinary) &&
         attempt(g,w,CommandKind::State),
         "only after Host detached and backend Reset S_OK may old legacy resume");
      ck(!g.resetAfterAllOldLifetimeGone(w.bind(),true,false),
         "never re-enable old MUP1 without proven source gone");
      ck(g.resetAfterAllOldLifetimeGone(w.bind(),true,true) &&
         g.phase()==Phase::Unarmed,"new epoch requires new explicit handshake");
    }
    // 4. Wrong challenge / copied epoch / wrong old UID / non-S_OK /
    // partial old 72B / timeout and lost reply all remain fail-closed.
    for(int test=0;test<6;++test) {
      OriginalWriter w;OriginalWriterFence g;auto source=sourceReady();
      start(g,w,source);offered(g,w);
      auto ack=goodHostReply(g);
      uint32_t uid=g.resetOfferUid();int32_t hr=0;bool consumed=true;
      if(test==0)++uid;
      if(test==1)++ack.echoedChallenge;
      if(test==2)++ack.nextEpoch;
      if(test==3)hr=1; // S_FALSE: Host Busy/denied
      if(test==4)consumed=false;
      if(test==5)++ack.originalCommandOrdinal;
      ck(!g.verifyOriginalResetReply(w.bind(),ack,uid,hr,consumed) &&
         g.phase()==Phase::Poisoned &&
         !attempt(g,w,CommandKind::Ordinary),
         "stale/partial/denied/reset replay terminally blocked");
    }
    {
      OriginalWriter w;OriginalWriterFence g;auto source=sourceReady();
      start(g,w,source);offered(g,w);
      g.oldReplyTimeoutOrDisconnect(w.bind());
      ck(g.phase()==Phase::Poisoned &&
         !attempt(g,w,CommandKind::ResetDrainControl),
         "timeout cannot silently publish old epoch or retry Reset");
    }
    // 5. Real mutex concurrency harness: old Command+State constructors
    // attempt exactly that mutex after stop, all rejected, UID unchanged.
    {
      OriginalWriter w;OriginalWriterFence g;auto source=sourceReady();
      start(g,w,source);
      constexpr int WorkerCount=12;
      std::atomic<unsigned> accepted{0};
      std::vector<std::thread> jobs;
      for(int n=0;n<WorkerCount;++n) {
        jobs.emplace_back([&,n]{
          if(attempt(g,w,n%2?CommandKind::State:CommandKind::Ordinary))
            accepted.fetch_add(1,std::memory_order_relaxed);
        });
      }
      for(auto& task:jobs)task.join();
      ck(accepted.load()==0 && w.nextUid==100 && w.frameCounter==47 &&
         g.checkedWriterAdmissions()==WorkerCount,
         "real mutex serializes and refuses all concurrently arriving publishers");
      ck(attempt(g,w,CommandKind::ResetDrainControl),
         "one ordered Reset control still accepted after concurrent rejection");
      confirmPublished(g,w);
    }
    // An old Host ACK completion and many ordinary original publishers
    // race for the SAME actual Writer mutex; they cannot see an unprotected
    // phase transition or advance old UID while Awaiting/Verified.
    {
      OriginalWriter w;OriginalWriterFence g;auto source=sourceReady();
      start(g,w,source);offered(g,w);
      auto ack=goodHostReply(g);
      std::atomic<unsigned> accidentallyAdmitted{0};
      std::atomic<unsigned> ackSuccess{0};
      std::vector<std::thread> jobs;
      jobs.emplace_back([&]{
        if(g.verifyOriginalResetReply(w.bind(),ack,g.resetOfferUid(),0,true))
          ackSuccess.fetch_add(1,std::memory_order_relaxed);
      });
      for(int n=0;n<12;++n)jobs.emplace_back([&,n]{
        if(attempt(g,w,n%2?CommandKind::Ordinary:CommandKind::State))
          accidentallyAdmitted.fetch_add(1,std::memory_order_relaxed);
      });
      for(auto& j:jobs)j.join();
      ck(ackSuccess.load()==1 && accidentallyAdmitted.load()==0 &&
         g.phase()==Phase::VerifiedHostDetached &&
         w.nextUid==uint64_t(g.resetOfferUid())+1,
         "ACK and ordinary publication race serialized by same writer mutex");
    }
    // 6. Invalid original queue/pending command cannot pretend stopped.
    {
      OriginalWriter w;OriginalWriterFence g;auto source=sourceReady();
      w.activeCommand=true;
      ck(!g.requestStop(w.bind(),hostKey(),sourceId(),0x77,source,11) &&
         g.phase()==Phase::Unarmed,"active original Command blocks fence");
      w.activeCommand=false;w.flushWorks=false;w.pendingState=true;
      ck(!g.requestStop(w.bind(),hostKey(),sourceId(),0x77,source,11) &&
         g.phase()==Phase::Poisoned,"original flush failure is terminal");
    }
    std::puts("M105_S2_ORIGINAL_WRITER_RESET_FENCE_NATIVE_PASS "
      "real_original_mutex_simulated=1 m_source_receipts_real=1 "
      "m_72b_reset_wire_real=1 concurrent_command_state_denied=1 "
      "source_UID_ordinal_distinct=1 one_0xfffc=1 "
      "late_ack_timeout_failed_hr=1 concurrent_ack_no_publication=1 unarmed_reset_control_denied=1 no_native_replay=1 "
      "reset_backend_one_shot=1 game_constructor_hook_installed=0 "
      "host_s3_pool_drain_game_proven=0");
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"M105_S2_ORIGINAL_WRITER_RESET_FENCE_NATIVE_FAIL %s\n",e.what());
    return 1;
  }
}
