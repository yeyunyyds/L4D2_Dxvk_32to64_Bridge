// SPDX-License-Identifier: MIT
// Native real M Registry + VerifiedBinding + Host Ledger and original LoanFence.
// Production new 0xfffd Host creates a FRESH Registry/S3 Owner with fresh
// nonce/hostDeviceId. Earlier S3 #155 deliberately reused the same Registry;
// this regression covers independent owners with colliding Slot/Generation,
// source handle, and binding-local Pin cookie. Synthetic COM, no game/ACK.
#include "m105_host_source_lifecycle_receipts.h"
#include "m102_m105_verified_adapter.h"
#include "m102_m105_original_host_loan_fence.h"
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <stdexcept>

namespace M=ldb_m105;
namespace S=ldb_m102;
namespace H=ldb_m105_host_lifecycle;
namespace L=ldb_m102_original_loan;
using ldb_m100::Kind;
using ldb_m100::ResourceToken;
using Outcome=L::HostLoanFence::FinalDrainOutcome;

static void need(bool p,const char* error) {
  if(!p)throw std::runtime_error(error);
}
static const M::DeviceKey Old{0x10005000abcdULL,7,1,0x20aa50bbULL};
static const M::DeviceKey Next{0x30007000abcdULL,7,2,0x40cc70ddULL};
static constexpr uint32_t X86Source=0xf0000001u;

struct FakeCom {
  std::atomic<int> refs{1};
  uint32_t epoch=0;
  uint64_t owner=0;
  uint16_t kind=0;
};
static void add(void* p) noexcept {
  static_cast<FakeCom*>(p)->refs.fetch_add(1,std::memory_order_relaxed);
}
static void release(void* p) noexcept {
  static_cast<FakeCom*>(p)->refs.fetch_sub(1,std::memory_order_relaxed);
}
static bool proof(void*,const S::Token& token,void* obj,
                  const S::HostDeviceIdentity& identity) noexcept {
  auto* com=static_cast<FakeCom*>(obj);
  return com && com->epoch==identity.deviceEpoch &&
    com->owner==identity.hostDeviceId &&
    com->kind==token.kind &&
    identity.sessionNonce &&
    token.deviceEpoch==identity.deviceEpoch;
}
static bool uid(void*,const M::DeviceKey& d,
                uint64_t ordinal,uint32_t command) {
  return (d.deviceEpoch==Old.deviceEpoch ||
          d.deviceEpoch==Next.deviceEpoch) &&
    ordinal<100 && command==ordinal+101u;
}
struct Reply {
  H::Receipt last{};
  unsigned sent=0;
};
static bool send(void* p,const H::Receipt& event) {
  auto& r=*static_cast<Reply*>(p);
  if(event.originalUid!=event.originalOrdinal+101u ||
     !event.sourceId || event.token.deviceEpoch!=event.device.deviceEpoch ||
     !event.token.slot || !event.token.generation)return false;
  r.last=event;++r.sent;return true;
}
static M::Negotiated negotiated() {
  return {ldb_m100::Abi,0,M::FullV1Capabilities,
    M::FullV1Capabilities,M::FullV1Capabilities,
    M::CanonicalM100V1Fingerprint,true,true,true};
}
static void binding(S::M105VerifiedBinding& b,
                    S::VerifiedDeviceRegistry& registry,
                    const M::DeviceKey& key) {
  b.identity=key;b.verified=&registry;
  b.staticVerifier=&proof;b.originalUid=&uid;
}

int main() {
 try {
  // Both S3 owner objects coexist in this strict native fixture, but next
  // Ledger and original FIFO source are NOT activated until old Reset commits.
  // Construction of an independent fresh Registry cannot authorize reoffer.
  S::VerifiedDeviceRegistry oldRegistry(S::fromM105(Old),{add,release},4);
  S::VerifiedDeviceRegistry nextRegistry(S::fromM105(Next),{add,release},4);
  S::M105VerifiedBinding oldBinding{},nextBinding{};
  binding(oldBinding,oldRegistry,Old);
  binding(nextBinding,nextRegistry,Next);
  const auto oldApi=S::m105VerifiedResourceApi(&oldBinding);
  const auto nextApi=S::m105VerifiedResourceApi(&nextBinding);
  Reply reply{};
  const H::ReplyLane originalLane{&reply,&send};
  H::Ledger<4> oldLedger{},nextLedger{};
  FakeCom oldCom{},nextCom{};
  oldCom.epoch=Old.deviceEpoch;oldCom.owner=Old.hostDeviceId;
  oldCom.kind=uint16_t(Kind::VertexBuffer);
  nextCom.epoch=Next.deviceEpoch;nextCom.owner=Next.hostDeviceId;
  nextCom.kind=uint16_t(Kind::VertexBuffer);
  need(Old.sessionNonce!=Next.sessionNonce &&
       Old.hostDeviceId!=Next.hostDeviceId &&
       Next.deviceEpoch==Old.deviceEpoch+1,
       "actual new 0xfffd must carry independently fresh Host identity");
  need(oldLedger.install(Old,oldApi,originalLane,negotiated()),
       "old Host Ledger binds old original verified registry");
  need(oldLedger.created(Old,X86Source,Kind::VertexBuffer,&oldCom,1,102),
       "old original x86 source registered in old S3 registry");
  const ResourceToken oldToken=reply.last.token;
  need(oldCom.refs.load()==2 && oldToken.slot==1 &&
       oldToken.generation==1 && reply.sent==1,
       "old Host true Registry retains exactly one native COM AddRef");

  M::PinnedResource oldPin{};
  need(oldApi.resolveAndPin(oldApi.context,Old,oldToken,&oldPin) &&
       oldPin.referenceCookie==1 && oldPin.hostLocalObject==&oldCom,
       "old borrowed original Pin is exact first cookie");
  const M::PinnedResource staleOldCookie=oldPin;
  L::HostLoanFence oldFence(Old);
  auto oldTicket=oldFence.acquireBeforeEndpoint(Old);
  need(bool(oldTicket),"old original stream ticket accepted");
  oldFence.closeToNewBorrows();
  bool called=false;
  need(!oldFence.tryOneFinalDrainClassified([&]() -> Outcome {
    called=true;return Outcome::Completed;
  })&&!called,"outstanding old original Loan prevents any finalizer");
  oldTicket.finish(true);
  need(oldFence.drained(),"old original FIFO credit must be returned");

  auto finalizeOld=[&]() -> Outcome {
    if(oldRegistry.preflightOriginalHostRevocation(S::fromM105(Old))
         !=S::Status::Ok)return Outcome::BusyBeforeMutation;
    if(oldLedger.revokeLiveForAuthenticatedReset(Old,true,true)!=
         H::Ledger<4>::EpochRevocation::AllRetired)
      return Outcome::UnknownOrPartiallyCommitted;
    if(oldRegistry.resetAfterRetirement(
         S::fromM105(Old),{Old.sessionNonce,Old.streamId,2,Old.hostDeviceId})
         !=S::Status::Ok)return Outcome::UnknownOrPartiallyCommitted;
    return oldLedger.clearAfterDrain()?Outcome::Completed:
                                      Outcome::UnknownOrPartiallyCommitted;
  };
  need(!oldFence.tryOneFinalDrainClassified(finalizeOld) &&
       !oldFence.poisoned() && oldCom.refs.load()==2,
       "unreleased old S3 Pin MUST block pre-mutation Reset, not poison");
  oldApi.releasePin(oldApi.context,Old,&oldPin);
  need(!oldPin.referenceCookie && oldCom.refs.load()==2,
       "release old Pin only, no double native COM Release");
  need(oldFence.tryOneFinalDrainClassified(finalizeOld) &&
       oldFence.snapshot().committed && oldCom.refs.load()==1 &&
       !oldFence.tryOneFinalDrainClassified(finalizeOld),
       "original old epoch Finalizer executes only once");

  // New original Offer's verified S3 binding is a completely NEW owner.
  // Its first token and first numeric Pin cookie intentionally collide with
  // the old binding. Fresh exact Host Key must distinguish all of them.
  need(nextLedger.install(Next,nextApi,originalLane,negotiated()),
       "new original S3 owner may install only after strict old revocation");
  need(nextLedger.created(Next,X86Source,Kind::VertexBuffer,&nextCom,2,103),
       "new epoch reuses same sparse x86 source ID");
  const ResourceToken nextToken=reply.last.token;
  need(nextToken.slot==oldToken.slot &&
       nextToken.generation==oldToken.generation &&
       nextToken.deviceEpoch!=oldToken.deviceEpoch &&
       nextCom.refs.load()==2 && reply.sent==2,
       "fresh Registry intentionally reuses token Slot/Generation (ABA)");
  need(!oldApi.resolveAndPin(oldApi.context,Old,oldToken,nullptr) &&
       !oldApi.onRegister(oldApi.context,Next,nextToken,&oldCom) &&
       !nextApi.onRegister(nextApi.context,Old,oldToken,&nextCom),
       "no old verified source can register through fresh S3 Owner");
  M::PinnedResource fail{};
  need(!oldApi.resolveAndPin(oldApi.context,Old,nextToken,&fail) &&
       !nextApi.resolveAndPin(nextApi.context,Next,oldToken,&fail) &&
       !fail.referenceCookie,
       "old S3 token never resolves a new COM object despite slot ABA");

  M::PinnedResource newPin{};
  need(nextApi.resolveAndPin(nextApi.context,Next,nextToken,&newPin) &&
       newPin.referenceCookie==staleOldCookie.referenceCookie &&
       newPin.hostDeviceId!=staleOldCookie.hostDeviceId &&
       newPin.hostLocalObject==&nextCom && nextCom.refs.load()==2,
       "binding-local numeric first cookie deliberately collides");
  auto forgedOldCookie=staleOldCookie;
  nextApi.releasePin(nextApi.context,Next,&forgedOldCookie);
  need(nextBinding.releaseRefusals==1 &&
       newPin.referenceCookie==1 && nextCom.refs.load()==2 &&
       !nextBinding.quiescent(),
       "new binding MUST refuse old cookie with same number, different COM");
  oldApi.releasePin(oldApi.context,Old,&newPin);
  need(oldBinding.releaseRefusals==1 && newPin.referenceCookie==1 &&
       nextCom.refs.load()==2 && !nextBinding.quiescent(),
       "old binding MUST refuse live new cookie even with numeric alias");
  oldApi.releasePin(oldApi.context,Next,&newPin);
  nextApi.releasePin(nextApi.context,Old,&newPin);
  need(newPin.referenceCookie==1 && nextCom.refs.load()==2,
       "wrong DeviceKey must NEVER remove live new cookie");

  // New Host's *second* original Reset must again close the new loan gate
  // BEFORE sampling live new native Pins/COM, and be retryable on true Busy.
  L::HostLoanFence nextFence(Next);
  auto nextTicket=nextFence.acquireBeforeEndpoint(Next);
  need(bool(nextTicket),"new original epoch has independently keyed loans");
  nextFence.closeToNewBorrows();
  need(!nextFence.acquireBeforeEndpoint(Next) &&
       !nextFence.acquireBeforeEndpoint(Old) &&
       !nextFence.tryOneFinalDrainClassified([&]()->Outcome {
          return Outcome::Completed;
       }),"second Reset cannot be authorized with new original credit live");
  nextTicket.finish(true);
  auto finalizeNew=[&]() -> Outcome {
    if(nextRegistry.preflightOriginalHostRevocation(S::fromM105(Next))
        !=S::Status::Ok)return Outcome::BusyBeforeMutation;
    if(nextLedger.revokeLiveForAuthenticatedReset(Next,true,true)!=
        H::Ledger<4>::EpochRevocation::AllRetired)
      return Outcome::UnknownOrPartiallyCommitted;
    if(nextRegistry.resetAfterRetirement(S::fromM105(Next),
        {Next.sessionNonce,Next.streamId,3,Next.hostDeviceId})
        !=S::Status::Ok)return Outcome::UnknownOrPartiallyCommitted;
    return nextLedger.clearAfterDrain()?Outcome::Completed:
                                       Outcome::UnknownOrPartiallyCommitted;
  };
  need(!nextFence.tryOneFinalDrainClassified(finalizeNew) &&
       !nextFence.poisoned() && nextCom.refs.load()==2,
       "new S3 Pin blocks second Reset BEFORE any mutation");
  nextApi.releasePin(nextApi.context,Next,&newPin);
  need(!newPin.referenceCookie && nextBinding.quiescent(),
       "only exact next DeviceKey may release its new S3 cookie");
  need(nextFence.tryOneFinalDrainClassified(finalizeNew) &&
       nextFence.snapshot().committed && nextCom.refs.load()==1 &&
       !nextFence.tryOneFinalDrainClassified(finalizeNew) &&
       oldCom.refs.load()==1,
       "second one-way Reset retires new COM once, old native owner untouched");
  std::puts("S3_M105_FRESH_OWNER_CROSS_COOKIE_NATIVE_PASS"
     " old_and_new_independent_registry=1"
     " fresh_nonce_and_host_device_id=1"
     " same_original_x86_source=1 token_slot_generation_aba=1"
     " cookie_numeric_alias=1 stale_cross_owner_release_refused=1"
     " first_and_second_reset_preflight_busy=1"
     " original_pool_loan_credit_returned=1"
     " old_new_native_com_release_exact_once=1"
     " actual_game=0 new_original_host_ack=synthetic");
 } catch(const std::exception& e) {
  std::fprintf(stderr,"S3_M105_FRESH_OWNER_CROSS_COOKIE_NATIVE_FAIL %s\n",
               e.what());
  return 1;
 }
 return 0;
}
