// SPDX-License-Identifier: MIT
// PR #82 source-only original Offer/Accept gate + PR #81 original M Runtime
// arm/retire gate: tests ONE genuine future integration call path, no new
// process or game COM proof; all Host OriginalAck authentication inputs
// are EXPLICIT simulations.
#include "m105_s2_mup1_prearm_postarm_interop.h"
#include <cstdint>
#include <cstdio>
#include <stdexcept>
namespace A=ldb_m105_create_device;
namespace B=ldb_m105_client_barrier;
namespace C=ldb_m105_s2_client_gate;
namespace I=ldb_m105_s2_mup1_interop;
namespace R=ldb_m105_source;
namespace M=ldb_m105;
static void ck(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
static uint32_t realRuntimePoisonCallbacks=0;
static void actualRuntimePoison()noexcept{++realRuntimePoisonCallbacks;}
using Gate=C::ClientActivationGate<16>;
using Source=R::Receipts<16>;
struct Cursor {
 uint32_t nextUid=21;
 uint64_t nextOrdinal=0;
 bool driftAfterFirstRead=false;
 uint32_t reads=0;
 static bool peek(void* ctx,uint32_t* outUid,uint64_t* outOrdinal)noexcept {
   auto& x=*static_cast<Cursor*>(ctx);
   if(!outUid || !outOrdinal)return false;
   *outUid=x.nextUid+(x.driftAfterFirstRead && x.reads!=0?1u:0u);
   *outOrdinal=x.nextOrdinal;++x.reads;return true;
 }
 C::OriginalCursor callback(){return {this,&peek};}
};
static A::OriginalOffer offer(uint32_t epoch=2,uint32_t uid=11) {
 A::OriginalOffer p{};
 ck(A::makeOffer(0x8805,uid,100,
         0x76543211223344ULL,1,epoch,true,p),
         "source ORIGINAL CreateDevice offer");
 return p;
}
static M::DeviceKey hostKey(uint32_t epoch=2,uint64_t device=0x3391) {
 return {0xa1a2a3a4a5a6a7a8ULL,1,epoch,device};
}
static M::Negotiated caps() {
 M::Negotiated n{};
 n.wireAbi=ldb_m100::Abi;
 n.clientCaps=n.hostCaps=n.receiverCaps=ldb_m100::SupportedCapabilities;
 n.sourceFingerprint=M::CanonicalM100V1Fingerprint;
 n.clientReady=n.hostReady=n.receiverReady=true;
 return n;
}
static A::OriginalAccept accept(const A::OriginalOffer& o,
                                uint64_t hostDevice=0x3391) {
 A::OriginalAccept a{};
 ck(A::makeAccept(o,o.originalCommandUid,o.originalX86DeviceHandle,
                  hostKey(o.expectedDeviceEpoch,hostDevice),caps(),
                  true,true,a),"Host produced original exact 80B Accept");
 return a;
}
static C::HostConfirmedBarrier proof(const A::OriginalOffer& o,
                                    uint64_t hostDevice=0x3391) {
 C::HostConfirmedBarrier p{};
 p.actualHost=hostKey(o.expectedDeviceEpoch,hostDevice);
 p.agreed=caps();p.sourceDeviceHandle=o.originalX86DeviceHandle;
 p.nextOriginalUid=21;p.nextOriginalOrdinal=0;
 p.originalHandshakeReplyUid=o.originalCommandUid;
 p.originalReplyUidAuthenticated=true;
 p.originalReplyFullyConsumed=true;
 p.officialDxvk261V2BoundToThisHostDevice=true;
 p.sameHostS3LedgerInstalled=true;
 p.originalHostReplyLaneInstalled=true;
 p.originalFifoAtQuiescentBarrier=true;
 return p;
}
static bool start(B::OriginalAckGate& pre,const A::OriginalOffer& o){
 return pre.begin(o,true,true);
}
static bool complete(B::OriginalAckGate& pre,Gate& post,
                     const A::OriginalOffer& o,
                     const A::OriginalAccept& a,
                     const C::HostConfirmedBarrier& p,
                     Cursor& cursor,Source& actualSource,
                     uint32_t& realArmCalls,
                     bool ackActuallyConsumed=true) {
 return I::completeOriginalAckAndArmOnce(
    pre,post,o,a,o.originalCommandUid,ackActuallyConsumed,
    p,cursor.callback(),21,0,true,true,
    [&](const ldb_m101_callsite::TrustedIdentity& id,bool authorized){
       ++realArmCalls;
       return authorized && actualSource.start(id);
    },&actualRuntimePoison);
}
int main() {
 try {
  {
   B::OriginalAckGate pre{};Gate post{};Source src{};Cursor cursor{};
   auto o=offer();auto a=accept(o);auto p=proof(o);
   ck(start(pre,o),"original offer pending");
   ck(!I::maySubmitActualMup1(pre,post,0x8805,true,true),
      "valid M Runtime alone cannot bypass unconfirmed original Ack");
   ck(!I::shouldUseUnextendedLegacy(pre,post,false,true),
      "old Native cannot replay an original Offer while Host reply pending");
   uint32_t arms=0;
   ck(!complete(pre,post,o,a,p,cursor,src,arms,false) &&
      pre.phase()==B::Phase::WaitingOriginalReply && arms==0,
      "forged not-dequeued Host Accept cannot arm");
   ck(complete(pre,post,o,a,p,cursor,src,arms) &&
      pre.phase()==B::Phase::ReadyToArm && arms==1 &&
      post.readyForDevice(0x8805),
      "same original Accept consumed, source cursor verified, ONLY one arm");
   ck(I::maySubmitActualMup1(pre,post,0x8805,true,true) &&
      !I::maySubmitActualMup1(pre,post,0x8805,false,true) &&
      !I::maySubmitActualMup1(pre,post,0x8805,true,false) &&
      !I::maySubmitActualMup1(pre,post,0x8888,true,true),
      "actual M Draw requires PRE/POST/runtime/host readiness AND device");
   ck(!I::shouldUseUnextendedLegacy(pre,post,false,true),
      "a successfully armed Client can never switch by re-dispatching Native");
   ck(!complete(pre,post,o,a,p,cursor,src,arms) &&
      arms==1,"no duplicate original Client Runtime::arm");
   // Old ACK handling: exact original command UID after host Verified
   // Create, only then M-owned Source Receipts may see the token.
   const auto id=post.identity();
   ck(!I::maySubmitActualMup1(pre,post,0x8805,true,false),
      "Host disconnect prevents even an already armed typed submit");
   ck(post.stopPublication(true,[](){return true;}) &&
      !I::maySubmitActualMup1(pre,post,0x8805,true,true),
      "Reset source publication gate disables the already-armed stream");
   ck(post.completeDisarmAfterDrain(src,true,true,true,true,true,true,true,
                 [](){return true;}),
      "no second source arm while old Host credits outstanding");
   ck(!src.lookup(id,101,ldb_m100::Kind::VertexBuffer,
      nullptr),"retired source handles do not leak into next session");
  }
  // PR #82 ready must NOT imply real M Runtime arm: if M #81 callback
  // fails, PR #82 remains ReadyToArm and could report sourceMaySubmitM100.
  // Only interop maySubmitActualMup1() safely joins all state.
  {
    B::OriginalAckGate pre{};Gate post{};Source src{};Cursor cur{};
    auto o=offer();auto a=accept(o);auto p=proof(o);
    uint32_t armAttempts=0;
    ck(start(pre,o),"fail-closed callback setup");
    ck(!I::completeOriginalAckAndArmOnce(pre,post,o,a,o.originalCommandUid,
          true,p,cur.callback(),21,0,true,true,
          [&](const ldb_m101_callsite::TrustedIdentity&,bool){
            ++armAttempts;return false;},&actualRuntimePoison) &&
       armAttempts==1 && pre.sourceMaySubmitM100() &&
       post.phase()==C::Phase::Off &&
       !I::maySubmitActualMup1(pre,post,0x8805,true,true),
       "pre-arm ReadyToArm cannot bypass real source arm callback failure");
    ck(!I::shouldUseUnextendedLegacy(pre,post,true,true),
       "after any ambiguous original publication never use legacy fallback");
  }
  // The M Runtime callback may *partially* initialize its real
  // Receipts and then return false or throw. Even though PR #82 has
  // already approved an original Host Accept, the S2 combined gate
  // must call M's real runtime poison callback and never publish.
  {
    B::OriginalAckGate pre{};Gate post{};Source source{};Cursor cursor{};
    auto o=offer();auto a=accept(o);auto p=proof(o);
    ck(start(pre,o),"partial original M Runtime arm");
    uint32_t armAttempts=0;
    const uint32_t poisonBefore=realRuntimePoisonCallbacks;
    ck(!I::completeOriginalAckAndArmOnce(
           pre,post,o,a,o.originalCommandUid,true,p,
           cursor.callback(),21,0,true,true,
           [&](const ldb_m101_callsite::TrustedIdentity& id,bool ok){
             ++armAttempts;
             ck(ok&&source.start(id),"M Source Receipts did start");
             return false; // ambiguous partial original Client activation
           },&actualRuntimePoison) &&
       realRuntimePoisonCallbacks==poisonBefore+1 &&
       source.lookup({hostKey().sessionNonce,0x8805,1,2,true},
            101,ldb_m100::Kind::VertexBuffer,nullptr)==false &&
       armAttempts==1 &&
       post.phase()==C::Phase::Off &&
       !I::maySubmitActualMup1(pre,post,0x8805,true,true),
       "partial original M Runtime arm failure must poison real Runtime");
  }
  // Unwinding out of the original M source arm callback after its
  // source Receipts were initialized is an equally ambiguous session.
  {
    B::OriginalAckGate pre{};Gate post{};Source source{};Cursor cursor{};
    auto o=offer();auto a=accept(o);auto p=proof(o);
    const uint32_t beforePoison=realRuntimePoisonCallbacks;
    uint32_t armAttempt=0;
    volatile bool throwAfterOriginalStart=true; // source-only negative
    ck(start(pre,o),"exceptional source callback setup");
    ck(!I::completeOriginalAckAndArmOnce(
           pre,post,o,a,o.originalCommandUid,true,p,
           cursor.callback(),21,0,true,true,
           [&](const ldb_m101_callsite::TrustedIdentity& id,bool ok)->bool{
             ++armAttempt;
             ck(ok&&source.start(id),"partial real original Receipts start");
             if(throwAfterOriginalStart)
               throw std::runtime_error("original M Source Runtime arm threw");
             return true;
           },&actualRuntimePoison) &&
       armAttempt==1 &&
       realRuntimePoisonCallbacks==beforePoison+1 &&
       post.phase()==C::Phase::Off &&
       !I::maySubmitActualMup1(pre,post,0x8805,true,true),
       "exception after partial original Client arm must poison actual Runtime");
  }
  // A later different, individually valid Host Accept must NOT be
  // substituted for the accepted original Host COM key after the fact.
  {
    B::OriginalAckGate pre{};Gate post{};Source src{};Cursor cur{};
    auto o=offer();auto a=accept(o,0x3311);auto p=proof(o,0x3391);
    uint32_t arms=0;
    ck(start(pre,o) &&
       !complete(pre,post,o,a,p,cur,src,arms) &&
       pre.phase()==B::Phase::Poisoned && arms==0 &&
       !I::maySubmitActualMup1(pre,post,0x8805,true,true),
       "same Offer/challenge but DIFFERENT real Host DeviceKey must poison");
  }
  // Actual old writer next cursor changes after PR #82 tested it, before
  // M #81 source arm. Need fresh snapshot under the original old mutex.
  {
    B::OriginalAckGate pre{};Gate post{};Source src{};Cursor cur{};
    auto o=offer();auto a=accept(o);auto p=proof(o);
    cur.driftAfterFirstRead=true;uint32_t arms=0;
    ck(start(pre,o) && !complete(pre,post,o,a,p,cur,src,arms) &&
       pre.sourceMaySubmitM100() && post.phase()==C::Phase::Off &&
       arms==0 && !I::maySubmitActualMup1(pre,post,0x8805,true,true),
       "unpublished old Native source UID drift cannot enable actual Draw");
  }
  // PR #82 explicitly accepted S_FALSE Host decline before MUP1.
  // It may allow old unextended legacy only when NO fast command was
  // previously published (even if the original source remains healthy).
  {
    B::OriginalAckGate pre{};Gate post{};
    auto o=offer();
    ck(start(pre,o) && pre.onOriginalReply(o.originalCommandUid,true,1) &&
      I::shouldUseUnextendedLegacy(pre,post,false,true) &&
      !I::shouldUseUnextendedLegacy(pre,post,true,true) &&
      !I::shouldUseUnextendedLegacy(pre,post,false,false),
      "original UID-matched S_FALSE permits ONLY no-publication legacy");
    ck(!I::maySubmitActualMup1(pre,post,0x8805,true,true),
      "declined Host must never satisfy typed MUP1 gate");
  }
  // An already consumed original Bridge_Response with WRONG UID is
  // not a pending reply that may be retried: PR82 must be poisoned.
  {
    B::OriginalAckGate pre{};Gate post{};Source source{};Cursor cursor{};
    auto o=offer();auto a=accept(o);auto p=proof(o);
    uint32_t arms=0;
    ck(start(pre,o),"foreign old UID before source arm");
    ck(!I::completeOriginalAckAndArmOnce(pre,post,o,a,
           o.originalCommandUid+1,true,p,cursor.callback(),
           21,0,true,true,
           [&](const ldb_m101_callsite::TrustedIdentity&,bool){
             ++arms;return true;
           },&actualRuntimePoison) &&
       pre.phase()==B::Phase::Poisoned && arms==0 &&
       !I::maySubmitActualMup1(pre,post,0x8805,true,true),
       "wrong CONSUMED old original Reply UID must poison, no second attempt");
  }
  // Original reply already consumed, but M cannot prove the original
  // source Writer mutex or original queue drained. Poison rather than
  // leaving a potentially reusable accepted Reply in WaitingOriginalReply.
  {
    B::OriginalAckGate pre{};Gate post{};Source source{};Cursor cursor{};
    auto o=offer();auto a=accept(o);auto p=proof(o);
    uint32_t arms=0;
    ck(start(pre,o),"missing Source old lock setup");
    ck(!I::completeOriginalAckAndArmOnce(pre,post,o,a,
           o.originalCommandUid,true,p,cursor.callback(),
           21,0,false,true,
           [&](const ldb_m101_callsite::TrustedIdentity&,bool){
             ++arms;return true;
           },&actualRuntimePoison) &&
       pre.phase()==B::Phase::Poisoned && arms==0,
       "consumed old ACK with no source Writer lock must be terminal");
  }
  // A mismatched source/Host frontier at original Writer mutex cannot be
  // 'corrected' from offerUID+1 or offer ordinal+1. PR #82 faults first.
  {
    B::OriginalAckGate pre{};Gate post{};Source src{};Cursor cur{};
    auto o=offer();auto a=accept(o);auto p=proof(o);
    uint32_t arms=0;
    ck(start(pre,o) &&
       !I::completeOriginalAckAndArmOnce(pre,post,o,a,
          o.originalCommandUid,true,p,cur.callback(),22,0,true,true,
          [&](const ldb_m101_callsite::TrustedIdentity&,bool){
             ++arms;return true;},&actualRuntimePoison) &&
       pre.phase()==B::Phase::Poisoned && arms==0 &&
       !I::maySubmitActualMup1(pre,post,0x8805,true,true),
       "independent Host NEXT mismatch faults before first real arm");
  }
  ck(realRuntimePoisonCallbacks>=2,
    "source arm failure and drift must poison actual M Runtime");
  std::puts("S2_M105_PR82_PR81_ONE_ARM_INTEROP_PASS "
   "original_one_reply=1 original_uid=not_ordinal "
   "actual_source_arm_once=1 prearm_not_draw_ready=1 "
   "swapped_host_device=reject source_cursor_drift=reject "
   "host_decline_legacy_only_before_publish=1 game=not_installed");
  return 0;
 }catch(const std::exception& e){
  std::fprintf(stderr,
    "S2_M105_PR82_PR81_ONE_ARM_INTEROP_FAIL %s\n",e.what());
  return 1;
 }
}
