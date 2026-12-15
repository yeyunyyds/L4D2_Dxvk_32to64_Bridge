// SPDX-License-Identifier: MIT
// True M #189 S1 current-chain child + original LDB COM-owned reference map
// combined with actual M102 S3 VerifiedRegistry/Ledger/HostLoanFence.
// Source-extracted real Host class; synthetic COM, original FIFO and Reset
// witness, no actual D3D9 game, 0xfffd or pixel claim.
#include "s1_m105_owned_root_rejection_detail.h"
#include "m105_p0_old_implicit_com_reset_gate.h"
#include "m102_m105_verified_adapter.h"
#include "m105_host_source_lifecycle_receipts.h"
#include "m102_m105_original_host_loan_fence.h"
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <stdexcept>
#include <unordered_map>

struct IUnknown {
  unsigned releases=0;
  virtual ~IUnknown()=default;
  virtual void Release() {++releases;}
};
struct OtherBase {virtual ~OtherBase()=default; unsigned marker=1;};
struct Chain:OtherBase,IUnknown {};
struct Surface:OtherBase,IUnknown {};
#include "s1_actual_owned_map_fixture.h"

namespace M=ldb_m105;
namespace S=ldb_m102;
namespace H=ldb_m105_host_lifecycle;
namespace L=ldb_m102_original_loan;
namespace R=s1_m105_current_implicit;
using Kind=ldb_m100::Kind;
using Outcome=L::HostLoanFence::FinalDrainOutcome;

static void need(bool p,const char* what) {
  if(!p)throw std::runtime_error(what);
}
static constexpr uint32_t NativeSource=0xF0000111u;
static const M::DeviceKey New{0x123400000055ULL,4u,2u,0x123400000077ULL};
struct Resource {
  std::atomic<int> refs{1};
  uint32_t epoch=2;
  uint64_t host=New.hostDeviceId;
  uint16_t kind=uint16_t(Kind::VertexBuffer);
};
static void add(void* p) noexcept {
  static_cast<Resource*>(p)->refs.fetch_add(1,std::memory_order_relaxed);
}
static void release(void* p) noexcept {
  static_cast<Resource*>(p)->refs.fetch_sub(1,std::memory_order_relaxed);
}
static bool staticCheck(void*,const S::Token& token,void* p,
                        const S::HostDeviceIdentity& key) noexcept {
  const auto* r=static_cast<const Resource*>(p);
  return r && key.deviceEpoch==r->epoch &&
      key.hostDeviceId==r->host && token.kind==r->kind &&
      token.deviceEpoch==r->epoch;
}
static bool uid(void*,const M::DeviceKey& d,
                uint64_t ordinal,uint32_t actualUid) {
  return d.sessionNonce==New.sessionNonce && d.hostDeviceId==New.hostDeviceId &&
         d.deviceEpoch==2 && actualUid==ordinal+101u;
}
struct SourceReceipt {
  H::Receipt last{};
  unsigned sent=0;
};
static bool send(void* p,const H::Receipt& receipt) {
  auto& r=*static_cast<SourceReceipt*>(p);
  if(receipt.originalUid!=receipt.originalOrdinal+101u ||
     receipt.device.deviceEpoch!=2 || !receipt.sourceId ||
     !receipt.token.slot || !receipt.token.generation)return false;
  r.last=receipt;++r.sent;return true;
}
static M::Negotiated agreed() {
  return {ldb_m100::Abi,0,M::FullV1Capabilities,
          M::FullV1Capabilities,M::FullV1Capabilities,
          M::CanonicalM100V1Fingerprint,true,true,true};
}
static s1_m105_implicit_reset::Snapshot alreadyRetiredOriginalRoots() {
  s1_m105_implicit_reset::Snapshot s{};
  s.sawOriginalLink=true;
  s.metadataOnly=true;
  s.state=s1_m105_implicit_reset::State::AllObservedOldReferencesRetired;
  // Original read-only audit also requires the 3 matching genuine physical
  // Unlink/Destroy releases. The host-owned map must independently be empty.
  return s;
}
int main() {
 try {
  Chain chain{};
  Surface bb{},depth{},child{};
  SwapchainReferences actualHostOwned{};
  std::unordered_map<uint32_t,Chain*> chains{};
  std::unordered_map<uint32_t,Surface*> surfaces{};
  chains[71]=&chain;surfaces[81]=&bb;surfaces[82]=&depth;
  surfaces[90]=&child;
  actualHostOwned.adopt(71,&chain);
  actualHostOwned.adopt(81,&bb);
  actualHostOwned.adopt(82,&depth);
  actualHostOwned.adopt(90,&child,71);
  const std::array<R::Link,3> links={{{
      71,R::Kind::Chain,reinterpret_cast<uintptr_t>(&chain)},{
      81,R::Kind::Backbuffer,reinterpret_cast<uintptr_t>(&bb)},{
      82,R::Kind::Depth,reinterpret_cast<uintptr_t>(&depth)}}};

  s1_m105_root_detail::ChildWitness witnessed{};
  need(s1_m105_root_detail::verifyFieldScope(
       links,chains,surfaces,actualHostOwned,witnessed) &&
       witnessed.handle==90 &&
       witnessed.identity==reinterpret_cast<uintptr_t>(&child) &&
       actualHostOwned.m105P0OwnedReferences()==4 &&
       R::verify(links,chains,surfaces,actualHostOwned)==
           R::Result::UnexpectedOwnedCount,
       "M189 admits only exactly one genuine current-chain child, not S3");

  // The ONE current child is a Host COM-owned implicit surface, not a S3
  // VB/IB/Tex ResourceToken. Its reference is therefore invisible to S3.
  S::VerifiedDeviceRegistry registry(S::fromM105(New),{add,release},4);
  S::M105VerifiedBinding binding{};
  binding.identity=New;
  binding.verified=&registry;
  binding.staticVerifier=&staticCheck;
  binding.originalUid=&uid;
  auto api=S::m105VerifiedResourceApi(&binding);
  SourceReceipt receipts{};
  H::Ledger<4> ledger{};
  const H::ReplyLane lane{&receipts,&send};
  need(ledger.install(New,api,lane,agreed()),
       "actual new original S3 Host Ledger initialized");
  Resource vb{};
  need(ledger.created(New,NativeSource,Kind::VertexBuffer,
                      &vb,1,102) && vb.refs.load()==2 &&
       receipts.sent==1 && registry.registryCounters().liveSlots==1,
       "true new S3 registered exactly one native VB COM owner");
  M::PinnedResource pin{};
  need(api.resolveAndPin(api.context,New,receipts.last.token,&pin) &&
       pin.referenceCookie && pin.hostLocalObject==&vb &&
       registry.registryCounters().outstandingPins==1,
       "true new S3 returned a live verified native Pin");

  const auto old=alreadyRetiredOriginalRoots();
  auto originalMapClean=[&]() noexcept {
    return ldb_m105_p0_old_implicit::canAttemptOneWayHostReset(
        old,3,3,actualHostOwned.m105P0OwnedReferences());
  };
  need(!originalMapClean() &&
       registry.registryCounters().liveSlots==1 &&
       child.releases==0 && vb.refs.load()==2,
       "four matching new implicit refs and live S3 VB are independent");
  // A real original Host only closes the S3/Loan boundary after source
  // stop and original Pool drain proof; here both are explicit fixture inputs.
  L::HostLoanFence loan(New);
  auto ticket=loan.acquireBeforeEndpoint(New);
  need(bool(ticket),"new original Host ticket borrowed");
  loan.closeToNewBorrows();

  unsigned mutationCalls=0;
  auto finalize=[&]() -> Outcome {
    if(!originalMapClean() ||
       registry.preflightOriginalHostRevocation(S::fromM105(New))
           !=S::Status::Ok)
      return Outcome::BusyBeforeMutation; // original Host COM or S3 not empty
    ++mutationCalls;
    if(ledger.revokeLiveForAuthenticatedReset(New,true,true)!=
         H::Ledger<4>::EpochRevocation::AllRetired)
      return Outcome::UnknownOrPartiallyCommitted;
    if(registry.resetAfterRetirement(S::fromM105(New),
         {New.sessionNonce,New.streamId,3,New.hostDeviceId})!=S::Status::Ok)
      return Outcome::UnknownOrPartiallyCommitted;
    return ledger.clearAfterDrain()?Outcome::Completed:
                                    Outcome::UnknownOrPartiallyCommitted;
  };
  need(!loan.tryOneFinalDrainClassified(finalize) && !mutationCalls,
       "original FIFO loan credit prevents Host finalizer");
  ticket.finish(true);
  need(loan.drained(),"real original Loan credit fixture returned");
  need(!loan.tryOneFinalDrainClassified(finalize) && !mutationCalls &&
       !loan.poisoned() && vb.refs.load()==2,
       "even after original Loan drain, current-chain child prevents reset");

  // Real LDB Destroy path: retire child before its parent, not merely the
  // three implicit roots. No duplicate child Release and no fake S3 entry.
  need(actualHostOwned.release(81) && actualHostOwned.release(82) &&
       bb.releases==1 && depth.releases==1,
       "real original implicit surfaces released once");
  need(!originalMapClean() && !loan.tryOneFinalDrainClassified(finalize) &&
       !mutationCalls,
       "two remaining original Host refs still block reset");
  need(actualHostOwned.releaseChildren(71,[&](uint32_t h){
         surfaces.erase(h);
       })==1 &&
       child.releases==1 && surfaces.count(90)==0 &&
       actualHostOwned.releaseChildren(71,[](uint32_t){})==0 &&
       child.releases==1,
       "exact original parent-owned child retired once; no double Release");
  need(!originalMapClean() && !loan.tryOneFinalDrainClassified(finalize) &&
       !mutationCalls,"parent chain still owns final reference");
  need(actualHostOwned.release(71) && chain.releases==1 &&
       actualHostOwned.m105P0OwnedReferences()==0 && originalMapClean(),
       "original Host map empty only AFTER child + three roots returned");

  // This cross-layer case is not exercised by M #189's child-only tests:
  // S3 Pin still blocks even though the original Host map is now empty.
  need(registry.registryCounters().outstandingPins==1 &&
       !loan.tryOneFinalDrainClassified(finalize) && !mutationCalls &&
       !loan.poisoned() && vb.refs.load()==2,
       "zero original Host COM map does NOT bypass real S3 Pin barrier");
  api.releasePin(api.context,New,&pin);
  need(!pin.referenceCookie && binding.quiescent() &&
       registry.registryCounters().outstandingPins==0,
       "only authenticated new Host epoch can return its S3 Pin");
  need(loan.tryOneFinalDrainClassified(finalize) &&
       mutationCalls==1 && loan.snapshot().committed &&
       registry.preflightOriginalHostRevocation(S::fromM105(New))==S::Status::Refusal &&
       vb.refs.load()==1 &&
       !ledger.ready() && !ledger.quiescent() &&
       !loan.tryOneFinalDrainClassified(finalize) &&
       mutationCalls==1,
       "one-way original Host finalizer retires the real S3 AddRef ONCE");
  need(!api.resolveAndPin(api.context,New,receipts.last.token,&pin) &&
       !pin.referenceCookie && child.releases==1 &&
       chain.releases==1 && bb.releases==1 && depth.releases==1,
       "old native resource cannot be repinned after second Reset");

  std::puts("S3_M105_FIELD_CHILD_REAL_S3_SECOND_RESET_JOINT_PASS"
    " original_l4d2_swapchain_owned_class=1"
    " current_chain_child_count4_admission=1"
    " real_verified_registry_and_host_ledger=1"
    " child_not_fake_s3_resource=1"
    " original_child_release_once=1"
    " original_global_empty_and_s3_pin_independent=1"
    " pool_loan_credit_and_pin_returned=1"
    " second_reset_one_way_exact_addref_release=1"
    " no_game_no_80b_ack_no_pixels=1");
 } catch(const std::exception& e) {
   std::fprintf(stderr,"S3_M105_FIELD_CHILD_REAL_S3_SECOND_RESET_JOINT_FAIL %s\n",
                e.what());
   return 1;
 }
 return 0;
}
