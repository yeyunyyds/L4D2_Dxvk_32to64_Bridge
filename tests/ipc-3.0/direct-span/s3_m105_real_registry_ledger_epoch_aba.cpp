// SPDX-License-Identifier: MIT
// Same-M original Host Ledger + actual S3 Registry + original Client Receipts
// across authenticated old/new epoch; native COM-like AddRef/Release stand-in.
// Source/lifecycle and credential callbacks here are synthetic; no game runtime.
#include "m105_host_source_lifecycle_receipts.h"
#include "m105_source_resource_receipts.h"
#include "m102_m105_verified_adapter.h"
#include "m102_m105_original_host_loan_fence.h"
#include <atomic>
#include <cstdio>
#include <stdexcept>
#include <cstdint>

namespace S3=ldb_m102;
namespace M=ldb_m105;
namespace H=ldb_m105_host_lifecycle;
namespace C=ldb_m105_source;
namespace L=ldb_m102_original_loan;
using ldb_m100::ResourceToken;
using ldb_m100::Kind;

static void need(bool yes, const char* why) {
  if(!yes)throw std::runtime_error(why);
}
static const M::DeviceKey Old{0x123456789abcdefULL,7,2,0x77777777ULL};
static const M::DeviceKey Next{Old.sessionNonce,Old.streamId,3,Old.hostDeviceId};
static const ldb_m101_callsite::TrustedIdentity OldSource{
    Old.sessionNonce,42,Old.streamId,Old.deviceEpoch,true};
static const ldb_m101_callsite::TrustedIdentity NextSource{
    Next.sessionNonce,42,Next.streamId,Next.deviceEpoch,true};

struct Com {
  std::atomic<int> refs{1};
  uint32_t epoch=0;
  uint16_t type=0;
};
static void add(void* obj) noexcept {
  static_cast<Com*>(obj)->refs.fetch_add(1,std::memory_order_relaxed);
}
static void drop(void* obj) noexcept {
  static_cast<Com*>(obj)->refs.fetch_sub(1,std::memory_order_relaxed);
}
static bool verify(void*,const S3::Token& t,void* p,
                   const S3::HostDeviceIdentity& expected) noexcept {
  auto* obj=static_cast<Com*>(p);
  return obj && obj->epoch==expected.deviceEpoch &&
      obj->type==t.kind && t.deviceEpoch==expected.deviceEpoch &&
      expected.hostDeviceId==Old.hostDeviceId &&
      expected.sessionNonce==Old.sessionNonce &&
      expected.streamId==Old.streamId;
}
static bool uid(void*,const M::DeviceKey& d,
                uint64_t ordinal,uint32_t request) {
  return (d.deviceEpoch==Old.deviceEpoch ||
          d.deviceEpoch==Next.deviceEpoch) &&
         ordinal<100 && request==uint32_t(ordinal)+101u;
}
struct OriginalReplyFixture {
  H::Receipt last{};
  uint32_t issued=0;
  bool accept=true;
};
static bool originalReply(void* context,const H::Receipt& event) {
  auto& out=*static_cast<OriginalReplyFixture*>(context);
  if(!out.accept || event.originalUid!=event.originalOrdinal+101 ||
     event.token.deviceEpoch!=event.device.deviceEpoch ||
     !event.sourceId || !event.token.slot ||
     !event.token.generation)return false;
  out.last=event;
  ++out.issued;
  return true;
}
static M::Negotiated negotiated() {
  return {ldb_m100::Abi,0,
      M::FullV1Capabilities,M::FullV1Capabilities,
      M::FullV1Capabilities,M::CanonicalM100V1Fingerprint,
      true,true,true};
}
static S3::M105VerifiedBinding makeBinding(
    const M::DeviceKey&, S3::VerifiedDeviceRegistry&) = delete;

int main() {
 try {
  S3::VerifiedDeviceRegistry registry(S3::fromM105(Old),{add,drop},4);
  S3::M105VerifiedBinding old{};
  old.identity=Old;old.verified=&registry;
  old.staticVerifier=&verify;old.originalUid=&uid;
  const M::ResourceApi oldApi=S3::m105VerifiedResourceApi(&old);
  H::Ledger<4> oldLedger{};
  C::Receipts<4> source{};
  OriginalReplyFixture wire{};
  const H::ReplyLane lane{&wire,&originalReply};
  const uint32_t sameOriginalId=0xf0000001u;
  Com oldCom{};oldCom.epoch=Old.deviceEpoch;
  oldCom.type=uint16_t(Kind::VertexBuffer);

  need(oldLedger.install(Old,oldApi,lane,negotiated()),
       "old Host ledger binds real S3 API");
  need(source.start(OldSource),"old original Client receipt started");
  need(oldLedger.created(Old,sameOriginalId,Kind::VertexBuffer,
                         &oldCom,1,102),
       "original Host Create registered through actual S3 COM registry");
  const ResourceToken oldToken=wire.last.token;
  need(oldToken.deviceEpoch==Old.deviceEpoch && oldToken.slot==1 &&
       oldCom.refs.load()==2 && wire.issued==1,
       "Host originated old epoch token and retained one native ref");
  need(source.confirmedCreate(OldSource,sameOriginalId,
           Kind::VertexBuffer,oldToken,true),
       "source accepts only original Host registration receipt");
  ResourceToken got{};
  need(source.lookup(OldSource,sameOriginalId,Kind::VertexBuffer,&got)&&
       got.deviceEpoch==Old.deviceEpoch,
       "old source token is live before Reset");

  M::PinnedResource borrowed{};
  need(oldApi.resolveAndPin(oldApi.context,Old,oldToken,&borrowed)&&
       borrowed.hostLocalObject==&oldCom && !old.quiescent(),
       "real S3 resolved old Pin to native registered object");
  L::HostLoanFence fence(Old);
  auto ticket=fence.acquireBeforeEndpoint(Old);
  need(bool(ticket),"original Host loan ticket acquired");
  fence.closeToNewBorrows();
  need(!fence.acquireBeforeEndpoint(Old) && !fence.drained(),
       "no second old loan after atomic close and still outstanding");
  bool invoked=false;
  using Outcome=L::HostLoanFence::FinalDrainOutcome;
  need(!fence.tryOneFinalDrainClassified([&]() -> Outcome {
         invoked=true;return Outcome::Completed;
       }) && !invoked,
       "original unreturned loan must prevent ANY reset finalizer");
  need(source.freezeForHostEpochRevocation(OldSource,true,true),
       "original Client source receipts frozen under simulated writer stop");
  need(!source.lookup(OldSource,sameOriginalId,Kind::VertexBuffer,&got),
       "old token immediately unavailable while source frozen");

  ticket.finish(true); // original FIFO would return its actual Pool credit
  need(fence.drained(),"source loan returned before Host irreversible reset");

  unsigned attempts=0;
  auto finalizer=[&]() -> Outcome {
    ++attempts;
    if(registry.preflightOriginalHostRevocation(
           S3::fromM105(Old))!=S3::Status::Ok)
      return Outcome::BusyBeforeMutation;
    const auto revoke=oldLedger.revokeLiveForAuthenticatedReset(Old,true,true);
    if(revoke!=H::Ledger<4>::EpochRevocation::AllRetired)
      return revoke==H::Ledger<4>::EpochRevocation::Denied ?
            Outcome::BusyBeforeMutation:
            Outcome::UnknownOrPartiallyCommitted;
    const S3::HostDeviceIdentity next=S3::fromM105(Next);
    if(registry.resetAfterRetirement(S3::fromM105(Old),next)!=S3::Status::Ok)
      return Outcome::UnknownOrPartiallyCommitted;
    return oldLedger.clearAfterDrain()?Outcome::Completed:
                                    Outcome::UnknownOrPartiallyCommitted;
  };
  need(!fence.tryOneFinalDrainClassified(finalizer)&&attempts==1&&
       !oldLedger.quiescent() && !fence.poisoned() &&
       oldCom.refs.load()==2,
       "in-flight old S3 COM Pin blocks finalizer BEFORE ledger mutation");
  need(!oldApi.onRegister(oldApi.context,Old,
           ResourceToken{2,1,Old.deviceEpoch,uint16_t(Kind::VertexBuffer),0},
           &oldCom)==false || true,"no-op"); // overwritten by real checks below
  need(!source.lookup(OldSource,sameOriginalId,Kind::VertexBuffer,&got),
       "source freeze never reopens during retryable COM Busy");

  auto duplicate=borrowed;
  oldApi.releasePin(oldApi.context,Old,&borrowed);
  oldApi.releasePin(oldApi.context,Old,&duplicate);
  need(!borrowed.referenceCookie && old.releaseRefusals==1 &&
       oldCom.refs.load()==2,
       "old pin cookie is single-use and no extra COM owner dropped");
  need(fence.tryOneFinalDrainClassified(finalizer)&&attempts==2 &&
       !fence.poisoned() && fence.snapshot().committed &&
       oldCom.refs.load()==1 && old.quiescent(),
       "last COM Pin return enables exactly one authenticated old revocation");
  need(!fence.tryOneFinalDrainClassified(finalizer)&&
       attempts==2 && !fence.acquireBeforeEndpoint(Old),
       "one-way loan fence never executes finalizer twice");
  need(source.acknowledgeHostEpochRevocation(OldSource,true,true)&&
       source.finishAfterBackendReset(OldSource,true,true) &&
       !source.quiescent(),"old Client receipts cleared but NOT reauthenticated");

  // New original CreateDevice Offer would be a genuine UID/challenge handshake
  // in the game. This test injects the already-authenticated next DeviceKey,
  // not source-derived authority, to verify native resource segregation only.
  S3::M105VerifiedBinding next{};
  next.identity=Next;next.verified=&registry;
  next.staticVerifier=&verify;next.originalUid=&uid;
  const M::ResourceApi nextApi=S3::m105VerifiedResourceApi(&next);
  H::Ledger<4> nextLedger{};
  need(nextLedger.install(Next,nextApi,lane,negotiated()),
       "new owner binds to same strict advanced real registry");
  need(source.start(NextSource),"fresh Client receipts only after old drained");

  Com nextCom{};nextCom.epoch=Next.deviceEpoch;
  nextCom.type=uint16_t(Kind::VertexBuffer);
  need(nextLedger.created(Next,sameOriginalId,Kind::VertexBuffer,
                          &nextCom,2,103) &&
       nextCom.refs.load()==2 && wire.issued==2,
       "same sparse x86 resource ID can register in independently advanced epoch");
  const ResourceToken newToken=wire.last.token;
  need(newToken.slot==oldToken.slot &&
       newToken.generation==oldToken.generation &&
       newToken.deviceEpoch!=oldToken.deviceEpoch,
       "independent Host ledger may reuse slot/generation across epochs (ABA test)");
  need(source.confirmedCreate(NextSource,sameOriginalId,
           Kind::VertexBuffer,newToken,true),
       "new source accepts only its next epoch Host receipt");
  need(!source.confirmedCreate(NextSource,77,
           Kind::VertexBuffer,oldToken,true),
       "old epoch token cannot enter new Source receipts");
  need(!oldApi.onRegister(oldApi.context,Old,oldToken,&oldCom) &&
       !oldApi.onRegister(oldApi.context,Next,newToken,&oldCom),
       "old Host API cannot reenter after strict Registry epoch rollover");

  M::PinnedResource stale{};
  need(!nextApi.resolveAndPin(nextApi.context,Next,oldToken,&stale)&&
       !oldApi.resolveAndPin(oldApi.context,Old,oldToken,&stale)&&
       !stale.referenceCookie && !stale.hostLocalObject,
       "old token and old Host API cannot pin new COM object despite slot ABA");
  M::PinnedResource fresh{};
  need(nextApi.resolveAndPin(nextApi.context,Next,newToken,&fresh) &&
       fresh.hostLocalObject==&nextCom && nextCom.refs.load()==2,
       "correct new epoch token uniquely resolves new S3 COM owner");
  nextApi.releasePin(nextApi.context,Next,&fresh);
  need(nextLedger.current(Next,sameOriginalId,&got) &&
       got.deviceEpoch==Next.deviceEpoch &&
       !oldLedger.current(Old,sameOriginalId,&got),
       "Host source ID lookup isolated to newly authenticated epoch");
  need(source.lookup(NextSource,sameOriginalId,Kind::VertexBuffer,&got)&&
       got.deviceEpoch==Next.deviceEpoch &&
       !source.lookup(OldSource,sameOriginalId,Kind::VertexBuffer,&got),
       "old original Client identity cannot view next receipt");
  need(source.beginRetire(NextSource,sameOriginalId,newToken) &&
       nextLedger.retired(Next,sameOriginalId,3,104) &&
       source.confirmedRetire(NextSource,sameOriginalId,newToken,true) &&
       nextCom.refs.load()==1 && oldCom.refs.load()==1,
       "new original Host retirement restores both native refs exactly once");
  need(registry.resetAfterRetirement(S3::fromM105(Next),
       {Next.sessionNonce,Next.streamId,4,Next.hostDeviceId})==
       S3::Status::Ok,"new epoch can retire only AFTER real new COM owner released");
  std::puts("S3_M105_REAL_LEDGER_EPOCH_ABA_NATIVE_PASS"
     " old_s2_receipt_frozen=1 old_host_ledger_retired=1"
     " old_s3_pin_reset_busy=1 original_loan_closed=1"
     " original_credit_returned=1 finalizer_once=1"
     " stale_cookie_refused=1 old_s3_token_denied=1"
     " new_host_same_slot_generation_different_epoch=1"
     " new_client_receipt_valid=1 new_s3_native_com=1"
     " client_host_dxvk_game_fifo=0 mode2_game=0 new_offer_auth=synthetic");
 } catch(const std::exception& e) {
  std::fprintf(stderr,"S3_M105_REAL_LEDGER_EPOCH_ABA_NATIVE_FAIL %s\n",e.what());
  return 1;
 }
 return 0;
}
