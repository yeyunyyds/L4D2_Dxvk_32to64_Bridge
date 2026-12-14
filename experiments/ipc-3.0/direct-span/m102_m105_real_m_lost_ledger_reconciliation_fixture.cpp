// SPDX-License-Identifier: MIT
// Actual pinned M Ledger compiled against real S3 VerifiedDeviceRegistry/Registry.
// COM resources are synthetic objects with actual AddRef/Release callbacks.
// Physical x86/Host Producer STOP and original PSCS FIFO here are TEST MOCKS;
// this does not emit original 72B ACK or execute actual backend Reset.
#include "m105_host_source_lifecycle_receipts.h"
#include "m102_verified_device.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>
using namespace ldb_m105_host_lifecycle;
using ldb_m100::Kind;
using ldb_m100::ResourceToken;
using ldb_m105::DeviceKey;
using ldb_m102::Status;
namespace {
constexpr DeviceKey kOld{0x7744aa88ULL,5,2,0x99abcaedULL};
constexpr ldb_m102::HostDeviceIdentity kHost{
    kOld.sessionNonce,kOld.streamId,kOld.deviceEpoch,kOld.hostDeviceId};
constexpr ldb_m105::Negotiated kAgreement{
    ldb_m100::Abi,0,
    ldb_m105::FullV1Capabilities,
    ldb_m105::FullV1Capabilities,
    ldb_m105::FullV1Capabilities,
    ldb_m105::CanonicalM100V1Fingerprint,true,true,true
};
struct FakeCom {
  std::atomic<int> refs{1};
  std::mutex mu;
  std::condition_variable cv;
  bool pause=false,inside=false,allow=false;
  void waitRelease(){
    std::unique_lock<std::mutex> lock(mu);
    assert(cv.wait_for(lock,std::chrono::seconds(12),[&]{return inside;}));
  }
  void finishRelease(){
    {std::lock_guard<std::mutex> lock(mu);allow=true;}
    cv.notify_all();
  }
};
void addRef(void* p) noexcept {
  static_cast<FakeCom*>(p)->refs.fetch_add(1,std::memory_order_relaxed);
}
void releaseRef(void* p) noexcept {
  auto& obj=*static_cast<FakeCom*>(p);
  std::unique_lock<std::mutex> lock(obj.mu);
  if(obj.pause){
    obj.inside=true;obj.cv.notify_all();
    obj.cv.wait(lock,[&]{return obj.allow;});
  }
  lock.unlock();
  obj.refs.fetch_sub(1,std::memory_order_relaxed);
}
bool verifiedIdentity(void*,const ResourceToken&,void* actual,
                      const ldb_m102::HostDeviceIdentity&) noexcept {
  return actual!=nullptr; // tested resource is a synthetic COM stand-in
}
struct BlockedStaticVerifier {
  std::mutex mu;
  std::condition_variable cv;
  bool inside=false,allow=false;
};
bool pendingStaticIdentity(void* context,const ResourceToken&,void* actual,
                           const ldb_m102::HostDeviceIdentity&) noexcept {
  auto& wait=*static_cast<BlockedStaticVerifier*>(context);
  std::unique_lock<std::mutex> lock(wait.mu);
  wait.inside=true;wait.cv.notify_all();
  if(!wait.cv.wait_for(lock,std::chrono::seconds(12),
                       [&]{return wait.allow;}))return false;
  return actual!=nullptr;
}
struct RealS3 {
  ldb_m102::VerifiedDeviceRegistry verified{kHost,{&addRef,&releaseRef},16};
  unsigned originalReplies=0,actualRetires=0;
  bool failReplies=false;
  static ldb_m102::HostDeviceIdentity convert(const DeviceKey& d){
    return {d.sessionNonce,d.streamId,d.deviceEpoch,d.hostDeviceId};
  }
  static bool create(void* p,const DeviceKey& d,
                     const ResourceToken& t,void* actual) {
    auto& s=*static_cast<RealS3*>(p);
    return s.verified.registerVerified(convert(d),t,actual,
              &verifiedIdentity)==Status::Ok;
  }
  static bool retire(void* p,const DeviceKey& d,const ResourceToken& t) {
    auto& s=*static_cast<RealS3*>(p);
    ++s.actualRetires;
    return s.verified.retire(convert(d),t)==Status::Ok;
  }
  static bool uid(void*,const DeviceKey&,uint64_t,uint32_t){
    return true; // synthetic original UID oracle, not real FIFO
  }
  static bool pin(void*,const DeviceKey&,const ResourceToken&,
                  ldb_m105::PinnedResource*){return false;}
  static void releasePin(void*,const DeviceKey&,ldb_m105::PinnedResource*){}
  static bool reply(void* p,const Receipt&) {
    auto& s=*static_cast<RealS3*>(p);
    ++s.originalReplies;
    return !s.failReplies;
  }
  ldb_m105::ResourceApi api(){
    return {this,&create,&retire,&pin,&releasePin,&uid};
  }
  ReplyLane lane(){return {this,&reply};}
  Status lostProof(const DeviceKey& d){
    return verified.preflightOriginalHostLostOwnershipDrained(convert(d));
  }
};
using L=Ledger<8>;
void lostLiveVbIbTextureMustReconcileOnce(){
  RealS3 s;L ledger;
  assert(ledger.install(kOld,s.api(),s.lane(),kAgreement));
  FakeCom vb,ib,texture;
  assert(ledger.created(kOld,101,Kind::VertexBuffer,&vb,1,7));
  assert(ledger.created(kOld,102,Kind::IndexBuffer,&ib,2,8));
  assert(ledger.created(kOld,103,Kind::Texture2D,&texture,3,9));
  assert(s.originalReplies==3 && s.verified.registryCounters().liveSlots==3);
  assert(vb.refs==2 && ib.refs==2 && texture.refs==2);
  assert(s.lostProof(kOld)==Status::Refusal); // empty/public counters not proof
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,s.lostProof(kOld)==Status::Ok)==L::EpochRevocation::Denied);
  s.verified.deviceLost(); // actual S3 returns each extra Host COM ref
  assert(vb.refs==1 && ib.refs==1 && texture.refs==1);
  assert(s.verified.registryCounters().liveSlots==0);
  ResourceToken oldToken{};
  assert(ledger.current(kOld,101,&oldToken)); // SOURCE OF THE BUG: stale Ledger
  assert(s.lostProof(kOld)==Status::Ok);
  auto wrong=kOld;wrong.hostDeviceId++;
  assert(s.lostProof(wrong)==Status::Refusal);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      wrong,true,true,true)==L::EpochRevocation::Denied);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,false,true,true)==L::EpochRevocation::Denied);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,false,true)==L::EpochRevocation::Denied);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,false)==L::EpochRevocation::Denied);
  assert(ledger.current(kOld,101,&oldToken));
  // Source STOP/Pool booleans are synthetic here; the genuine S3 proof
  // is from the real original VerifiedDeviceRegistry's lost state.
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,s.lostProof(kOld)==Status::Ok)
         ==L::EpochRevocation::AllRetired);
  assert(ledger.quiescent() && ledger.ready() && !ledger.faulted());
  assert(!ledger.current(kOld,101,&oldToken));
  FakeCom late;
  assert(!ledger.created(kOld,104,Kind::Texture2D,&late,4,10));
  assert(!ledger.retired(kOld,101,5,11));
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,true)==L::EpochRevocation::Denied);
  assert(s.actualRetires==0 && s.originalReplies==3 &&
         late.refs==1 && vb.refs==1);
  auto nextHost=kHost;nextHost.deviceEpoch++;
  assert(s.verified.resetAfterRetirement(kHost,nextHost)==Status::Ok);
  assert(ledger.clearAfterDrain());
  // Prove the *same* original Ledger can be reinstalled on a legal new
  // device epoch only AFTER the existing final Host detach/clear barrier.
  auto nextKey=kOld;nextKey.deviceEpoch++;
  assert(ledger.install(nextKey,s.api(),s.lane(),kAgreement));
  FakeCom fresh;
  assert(ledger.created(nextKey,201,Kind::VertexBuffer,&fresh,7,13));
  assert(fresh.refs==2 && s.verified.registryCounters().liveSlots==1);
  assert(ledger.retired(nextKey,201,8,14) && fresh.refs==1);
  assert(ledger.quiescent() && ledger.clearAfterDrain());
}
void hiddenComReleaseAndPinMustBlockLostProof(){
  RealS3 s;L ledger;
  assert(ledger.install(kOld,s.api(),s.lane(),kAgreement));
  FakeCom vb;
  vb.pause=true;
  assert(ledger.created(kOld,123,Kind::VertexBuffer,&vb,1,7));
  std::thread lost([&](){s.verified.deviceLost();});
  vb.waitRelease();
  assert(s.verified.registryCounters().liveSlots==0);
  assert(s.verified.registryCounters().outstandingPins==0);
  assert(s.lostProof(kOld)==Status::Busy);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,s.lostProof(kOld)==Status::Ok)
         ==L::EpochRevocation::Denied);
  assert(!ledger.quiescent() && vb.refs==2);
  vb.finishRelease();lost.join();
  assert(vb.refs==1 && s.lostProof(kOld)==Status::Ok);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,true)==L::EpochRevocation::AllRetired);
  assert(ledger.quiescent());
  auto next=kHost;next.deviceEpoch++;
  assert(s.verified.resetAfterRetirement(kHost,next)==Status::Ok);
  assert(ledger.clearAfterDrain());
}
void cpuPinStillHoldingLostComRefMustBlock(){
  RealS3 s;L ledger;
  assert(ledger.install(kOld,s.api(),s.lane(),kAgreement));
  FakeCom tex;
  assert(ledger.created(kOld,55,Kind::Texture2D,&tex,1,7));
  ResourceToken t{};
  assert(ledger.current(kOld,55,&t));
  ldb_m102::Pin pin;
  assert(s.verified.acquire(kHost,t,pin)==Status::Ok);
  s.verified.deviceLost();
  assert(tex.refs==2 && s.verified.registryCounters().liveSlots==0);
  assert(s.lostProof(kOld)==Status::Busy);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,s.lostProof(kOld)==Status::Ok)
         ==L::EpochRevocation::Denied);
  pin.release();
  assert(tex.refs==1 && s.lostProof(kOld)==Status::Ok);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,true)==L::EpochRevocation::AllRetired);
  assert(ledger.quiescent());
  auto next=kHost;next.deviceEpoch++;
  assert(s.verified.resetAfterRetirement(kHost,next)==Status::Ok);
  assert(ledger.clearAfterDrain());
}
void ordinaryRetireOnAlreadyLostIsNotSafe(){
  RealS3 s;L ledger;
  assert(ledger.install(kOld,s.api(),s.lane(),kAgreement));
  FakeCom vb;
  assert(ledger.created(kOld,80,Kind::VertexBuffer,&vb,1,7));
  s.verified.deviceLost();
  assert(s.lostProof(kOld)==Status::Ok && vb.refs==1);
  // Without the new authenticated lost-ownership path, the ordinary
  // retire callback returns DEVICELOST and must poison (not fake success).
  assert(ledger.revokeLiveForAuthenticatedReset(kOld,true,true)
          ==L::EpochRevocation::Indeterminate);
  assert(ledger.faulted() && !ledger.quiescent() &&
         s.actualRetires==1);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,true)==L::EpochRevocation::Denied);
}
void runningStaticComVerifierMustBlockLostPreflight(){
  // The old Host COM pointer is being checked but has no Registry slot yet.
  // liveSlots==0 and pendingDrops==0 do NOT imply no wrapper operations.
  RealS3 s;
  FakeCom old;
  BlockedStaticVerifier wait;
  const ResourceToken t{4,1,kOld.deviceEpoch,
                        uint16_t(Kind::VertexBuffer),0};
  std::atomic<Status> outcome{Status::Ok};
  std::thread worker([&]{
    outcome.store(s.verified.registerVerified(kHost,t,&old,
                  &pendingStaticIdentity,&wait));
  });
  {
    std::unique_lock<std::mutex> lock(wait.mu);
    assert(wait.cv.wait_for(lock,std::chrono::seconds(12),
                            [&]{return wait.inside;}));
  }
  s.verified.deviceLost();
  assert(s.verified.registryCounters().liveSlots==0);
  assert(s.verified.registryCounters().outstandingPins==0);
  assert(s.lostProof(kOld)==Status::Busy);
  assert(s.verified.preflightOriginalHostRevocation(kHost)==Status::Busy);
  {
    std::lock_guard<std::mutex> lock(wait.mu);
    wait.allow=true;
  }
  wait.cv.notify_all();
  worker.join();
  assert(outcome.load()==Status::DeviceLost && old.refs==1);
  assert(s.lostProof(kOld)==Status::Ok);
  auto next=kHost;next.deviceEpoch++;
  assert(s.verified.resetAfterRetirement(kHost,next)==Status::Ok);
  std::puts("S3_M105_ATOMIC_LOST_PREFLIGHT_ACTIVE_CALLBACK_BLOCKED");
}
void nonLostEmptyRegistryNeverGrantsReconcile(){
  RealS3 s;L ledger;
  assert(ledger.install(kOld,s.api(),s.lane(),kAgreement));
  assert(s.lostProof(kOld)==Status::Refusal);
  assert(ledger.reconcileAlreadyLostHostRegistrationsForReset(
      kOld,true,true,s.lostProof(kOld)==Status::Ok)
          ==L::EpochRevocation::Denied);
  assert(ledger.quiescent() && ledger.clearAfterDrain());
}
}
int main(){
  lostLiveVbIbTextureMustReconcileOnce();
  hiddenComReleaseAndPinMustBlockLostProof();
  cpuPinStillHoldingLostComRefMustBlock();
  ordinaryRetireOnAlreadyLostIsNotSafe();
  nonLostEmptyRegistryNeverGrantsReconcile();
  runningStaticComVerifierMustBlockLostPreflight();
  std::puts("S3_M105_ACTUAL_M_LOST_LEDGER_COM_RECONCILE_PASS"
            " real_verified_registry=1 original_m_ledger=1"
            " live_vb_ib_texture=3 actual_loss_released_addrefs=3"
            " no_synthetic_destroy_uid=1 stale_old_callbacks_denied=1"
            " hidden_pending_release_busy=1 cpu_pin_busy=1"
            " normal_lost_retire_would_poison=1"
            " new_epoch_reinstall=1 physical_source_stop=0 game_reset=0");
}
