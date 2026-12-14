// SPDX-License-Identifier: MIT
// S3 M102 verified wrapper: driver callback reentry / Reset / late source
// reply / rebuild assertions against the unchanged original M105 types.
// This is a native controlled race harness, NOT a real game transport.
#include "m102_verified_device.h"
#include "m102_m105_verified_adapter.h"
#include "m102_m105_p0_resource_progress.h"
#include "m105_original_lifecycle_reply_wire.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>
using namespace ldb_m102;
using namespace ldb_m100;
namespace M=ldb_m105;
namespace H=ldb_m105_host_lifecycle;
namespace W=ldb_m105_lifecycle_wire;
namespace S=ldb_m105_source;
namespace C=ldb_m101_callsite;
struct Gate {
  std::mutex m;
  std::condition_variable cv;
  bool armed=false,inside=false,continue_=false;
  void arm(){
    std::lock_guard<std::mutex> lk(m);
    armed=true;inside=false;continue_=false;
  }
  void wait(){
    std::unique_lock<std::mutex> lk(m);
    const bool ok=cv.wait_for(lk,std::chrono::seconds(10),[&]{return inside;});
    assert(ok);
  }
  void unblock(){
    std::lock_guard<std::mutex> lk(m);
    continue_=true;cv.notify_all();
  }
  void enter(){
    std::unique_lock<std::mutex> lk(m);
    if(!armed)return;
    inside=true;cv.notify_all();
    cv.wait(lk,[&]{return continue_;});
    armed=false;
  }
};
struct Obj {
  std::atomic<int> refs{1};
  VerifiedDeviceRegistry* owner=nullptr;
  Gate driverRelease{};
};
static void add(void* p) noexcept {
  auto* o=static_cast<Obj*>(p);
  o->refs.fetch_add(1,std::memory_order_relaxed);
}
static void drop(void* p) noexcept {
  auto* o=static_cast<Obj*>(p);
  const int prior=o->refs.fetch_sub(1,std::memory_order_acq_rel);
  assert(prior>=2);
  // Reentrant access to verified and underlying Registry diagnostics must
  // NOT deadlock when the outer API drops the last native COM reference.
  if(o->owner){
    (void)o->owner->counters();
    (void)o->owner->registryCounters();
  }
  o->driverRelease.enter();
}
struct Verify {
  VerifiedDeviceRegistry* owner=nullptr;
  Gate callback{};
};
static bool verify(void* context,const Token& token,void* obj,
                   const HostDeviceIdentity& key) noexcept {
  auto* v=static_cast<Verify*>(context);
  assert(v && v->owner);
  (void)v->owner->counters(); // reentrant from QueryInterface/GetDevice
  (void)v->owner->registryCounters();
  v->callback.enter();
  return obj && token.kind==uint16_t(Kind::VertexBuffer) &&
         key.hostDeviceId==0x789 && token.deviceEpoch==key.deviceEpoch;
}
static bool dynamic(void* context,const HostDeviceIdentity&) noexcept {
  auto* r=static_cast<VerifiedDeviceRegistry*>(context);
  (void)r->counters(); // real device validation must not hold wrapper lock
  return true;
}
static Token token(uint32_t gen,uint32_t epoch=2){
  return {1,gen,epoch,uint16_t(Kind::VertexBuffer),0};
}
static const HostDeviceIdentity key{0x123456,3,2,0x789};
static const HostDeviceIdentity next{0x123456,3,3,0x789};
static Refs refs{add,drop};
static void testStaticReentry(){
  VerifiedDeviceRegistry reg(key,refs);
  Obj o{};o.owner=&reg;
  Verify v{&reg};v.callback.arm();
  std::atomic<Status> result{Status::Refusal};
  std::thread worker([&]{
    result.store(reg.registerVerified(key,token(1),&o,verify,&v),
                 std::memory_order_release);
  });
  v.callback.wait();
  assert(reg.reset(key,next)==Status::Busy); // in-flight COM QI
  v.callback.unblock();worker.join();
  assert(result.load()==Status::Ok);
  assert(reg.retire(key,token(1))==Status::Ok);
  assert(reg.reset(key,next)==Status::Ok);
  assert(o.refs.load()==1);
}
static void testRetireReentry(){
  VerifiedDeviceRegistry reg(key,refs);
  Obj o{};o.owner=&reg;
  Verify v{&reg};
  assert(reg.registerVerified(key,token(1),&o,verify,&v)==Status::Ok);
  o.driverRelease.arm();
  std::atomic<Status> result{Status::Refusal};
  std::thread worker([&]{
    result.store(reg.retire(key,token(1)),std::memory_order_release);
  });
  o.driverRelease.wait();
  assert(reg.reset(key,next)==Status::Busy);
  o.driverRelease.unblock();worker.join();
  assert(result.load()==Status::Ok);
  assert(reg.reset(key,next)==Status::Ok);
  assert(o.refs.load()==1);
}
static void testPinReleaseReentry(){
  VerifiedDeviceRegistry reg(key,refs);
  Obj o{};o.owner=&reg;
  Verify v{&reg};
  assert(reg.registerVerified(key,token(1),&o,verify,&v)==Status::Ok);
  Pin held;
  assert(reg.acquire(key,token(1),held,dynamic,&reg)==Status::Ok);
  assert(reg.retire(key,token(1))==Status::Ok);
  o.driverRelease.arm();
  const HostDeviceIdentity foreign{key.sessionNonce,key.streamId,key.deviceEpoch,42};
  std::atomic<Status> result{Status::Ok};
  std::thread worker([&]{
    // Failed verification path must release old out-Pin WITHOUT any lock.
    result.store(reg.acquire(foreign,token(1),held,dynamic,&reg),
                 std::memory_order_release);
  });
  o.driverRelease.wait();
  assert(reg.reset(key,next)==Status::Busy);
  o.driverRelease.unblock();worker.join();
  assert(result.load()==Status::Refusal);
  assert(reg.reset(key,next)==Status::Ok);
  assert(o.refs.load()==1);
}
static void testResetConcurrentNewLoss(){
  VerifiedDeviceRegistry reg(key,refs);
  Obj o{};o.owner=&reg;
  Verify v{&reg};
  assert(reg.registerVerified(key,token(1),&o,verify,&v)==Status::Ok);
  o.driverRelease.arm();
  std::atomic<Status> result{Status::Ok};
  std::thread worker([&]{
    result.store(reg.reset(key,next),std::memory_order_release);
  });
  o.driverRelease.wait(); // Reset is destroying prior-epoch object
  assert(reg.reset(key,next)==Status::Busy);
  assert(reg.registerVerified(next,token(1,3),&o,verify,&v)==Status::Busy);
  reg.deviceLost(); // NEW loss during Reset must win
  o.driverRelease.unblock();worker.join();
  assert(result.load()==Status::DeviceLost);
  // Explicit later Reset may recover the prior loss.
  assert(reg.reset(key,next)==Status::Ok);
  assert(reg.registerVerified(key,token(1),&o,verify,&v)==Status::Refusal);
  assert(reg.registerVerified(next,token(1,3),&o,verify,&v)==Status::Ok);
  assert(reg.retire(next,token(1,3))==Status::Ok);
  assert(o.refs.load()==1);
}
static void testShutdownReentry(){
  VerifiedDeviceRegistry reg(key,refs);
  Obj o{};o.owner=&reg;
  Verify v{&reg};
  assert(reg.registerVerified(key,token(1),&o,verify,&v)==Status::Ok);
  o.driverRelease.arm();
  std::thread worker([&]{reg.shutdown();});
  o.driverRelease.wait();
  assert(reg.reset(key,next)==Status::Closed);
  assert(reg.registerVerified(key,token(2),&o,verify,&v)==Status::Closed);
  o.driverRelease.unblock();worker.join();
  assert(o.refs.load()==1);
}
// Strict M original Host detach differs intentionally from a renderer Reset:
// active registered resources are never silently retired by a proof call.
static void testStrictRetiredOnlyConcurrent(){
  {
    VerifiedDeviceRegistry reg(key,refs);
    Obj o{};o.owner=&reg;
    Verify v{&reg};v.callback.arm();
    std::atomic<Status> create{Status::Refusal};
    std::thread worker([&]{
      create.store(reg.registerVerified(key,token(1),&o,verify,&v));
    });
    v.callback.wait();
    assert(reg.resetAfterRetirement(key,next)==Status::Busy);
    v.callback.unblock();worker.join();
    assert(create.load()==Status::Ok);
    // There are no Pins, but a real Host live resource still exists.
    assert(reg.registryCounters().outstandingPins==0);
    assert(reg.registryCounters().liveSlots==1);
    assert(reg.resetAfterRetirement(key,next)==Status::Busy);

    o.driverRelease.arm();
    std::atomic<Status> retireResult{Status::Refusal};
    std::thread retiring([&]{
      retireResult.store(reg.retire(key,token(1)));
    });
    o.driverRelease.wait();
    // Live-slot count may now be zero, but native COM drop has NOT returned.
    assert(reg.registryCounters().liveSlots==0);
    assert(reg.resetAfterRetirement(key,next)==Status::Busy);
    o.driverRelease.unblock();retiring.join();
    assert(retireResult.load()==Status::Ok);
    assert(reg.resetAfterRetirement(key,next)==Status::Ok);
    assert(reg.resetAfterRetirement(key,{key.sessionNonce,key.streamId,4,key.hostDeviceId})
           ==Status::Refusal);
    assert(o.refs==1);
  }
  {
    // Preserve the original renderer semantics: ordinary Reset may itself
    // retire a still-live resource when no CPU Pin/native COM drop remains.
    VerifiedDeviceRegistry reg(key,refs);
    Obj o{};o.owner=&reg;
    Verify v{&reg};
    assert(reg.registerVerified(key,token(1),&o,verify,&v)==Status::Ok);
    assert(reg.registryCounters().liveSlots==1);
    assert(reg.reset(key,next)==Status::Ok);
    assert(o.refs==1);
  }
  std::puts("M102_VERIFIED_STRICT_RETIRED_ONLY_RESET_PASS live_slot_refusal=1 pending_com_refusal=1 in_flight_create_refusal=1 normal_reset_unchanged=1");
}

// The exact M105 opaque-cookie adapter removes its pin map entry BEFORE
// final COM Release. quiescent()==true does not by itself prove COM drained.
static void testM105CookieDrainedButComStillReleasing(){
  VerifiedDeviceRegistry registry(key,refs);
  Obj o{};o.owner=&registry;
  Verify verifier{&registry};
  M105VerifiedBinding binding{};
  const M::DeviceKey device{key.sessionNonce,key.streamId,key.deviceEpoch,key.hostDeviceId};
  binding.identity=device;
  binding.verified=&registry;
  binding.staticVerifier=&verify;
  binding.staticContext=&verifier;
  binding.dynamicVerifier=&dynamic;
  binding.dynamicContext=&registry;
  const auto api=m105VerifiedResourceApi(&binding);
  const Token t=token(1);
  assert(api.onRegister(api.context,device,t,&o));
  M::PinnedResource pinned{};
  assert(api.resolveAndPin(api.context,device,t,&pinned));
  assert(pinned.referenceCookie!=0 && pinned.hostLocalObject==&o);
  assert(api.onRetire(api.context,device,t));
  o.driverRelease.arm();
  std::thread releasing([&]{
    api.releasePin(api.context,device,&pinned);
  });
  o.driverRelease.wait(); // adapter cookie removed but final native COM blocked
  assert(!binding.quiescent()); // detached cookie still executing COM Release
  assert(registry.registryCounters().outstandingPins==1);
  // M MUST use real strict S3 epoch Reset, not binding.quiescent() alone.
  assert(registry.resetAfterRetirement(key,next)==Status::Busy);
  o.driverRelease.unblock();releasing.join();
  assert(binding.quiescent());
  assert(pinned.referenceCookie==0 && pinned.hostLocalObject==nullptr);
  assert(registry.resetAfterRetirement(key,next)==Status::Ok);
  assert(o.refs.load()==1);
  std::puts("M102_M105_COOKIE_RELEASE_QUIESCENCE_BARRIER_PASS map_empty_during_last_release=1 detached_pin_still_busy=1 outstanding_pin=1 strict_reset_busy=1 final_com_return=1");
}

// Two native synthetic phases isolate the P0 question: in Mode0 S3
// Create/Retire may run, but NO official V2 resource Pin callback is legal.
// In a one-shot V2, an unfinished final COM callback is diagnosable with
// lock-free stage skew without making the render thread wait for a log mutex.
static bool authenticUidForProbe(void*,const M::DeviceKey&,
                                  uint64_t ordinal,uint32_t uid){
  return ordinal==7 && uid==19;
}
static void testP0PassiveResourceProbe(){
  const M::DeviceKey device{key.sessionNonce,key.streamId,key.deviceEpoch,key.hostDeviceId};
  // Mode0: original Native Set/Draw is not simulated by this harness.
  // Only the actual M105 checked Host Create/Retire ResourceApi is exercised.
  {
    VerifiedDeviceRegistry reg(key,refs);
    Obj o{};o.owner=&reg;
    Verify v{&reg};
    M105VerifiedBinding binding{};
    binding.identity=device;binding.verified=&reg;
    binding.staticVerifier=&verify;binding.staticContext=&v;
    binding.originalUid=&authenticUidForProbe;
    ldb_m102_p0::ResourceProgressProbe probe(m105VerifiedResourceApi(&binding));
    const auto observed=probe.observed();
    assert(observed.context && observed.onRegister && observed.verifyOriginalUid);
    assert(observed.onRegister(observed.context,device,token(1),&o));
    assert(observed.verifyOriginalUid(observed.context,device,7,19));
    assert(!observed.verifyOriginalUid(observed.context,device,8,19));
    assert(observed.onRetire(observed.context,device,token(1)));
    const auto phase=probe.snapshot();
    assert(phase.registrationsEntered==1 && phase.registrationsReturned==1);
    assert(phase.retiresEntered==1 && phase.retiresReturned==1);
    assert(phase.pinsEntered==0 && phase.pinsReturned==0);
    assert(phase.releasesEntered==0 && phase.releasesReturned==0);
    assert(phase.uidsEntered==2 && phase.uidsRejected==1);
    assert(reg.resetAfterRetirement(key,next)==Status::Ok);
    assert(o.refs==1);
  }
  // Mode1: one optional V2 resource Pin call is represented with REAL M105
  // checked ResourceApi + S3 Registry, using synthetic blocked COM Release.
  {
    VerifiedDeviceRegistry reg(key,refs);
    Obj o{};o.owner=&reg;
    Verify v{&reg};
    M105VerifiedBinding binding{};
    binding.identity=device;binding.verified=&reg;
    binding.staticVerifier=&verify;binding.staticContext=&v;
    binding.originalUid=&authenticUidForProbe;
    ldb_m102_p0::ResourceProgressProbe probe(m105VerifiedResourceApi(&binding));
    const auto observed=probe.observed();
    assert(observed.onRegister(observed.context,device,token(1),&o));
    M::PinnedResource rejected{};
    assert(!observed.resolveAndPin(observed.context,device,token(9),&rejected));
    M::PinnedResource held{};
    assert(observed.resolveAndPin(observed.context,device,token(1),&held));
    assert(held.hostLocalObject==&o && held.referenceCookie);
    assert(observed.onRetire(observed.context,device,token(1)));
    o.driverRelease.arm();
    std::thread releasing([&]{observed.releasePin(observed.context,device,&held);});
    o.driverRelease.wait();
    const auto busy=probe.snapshot();
    assert(busy.registrationsEntered==1 && busy.registrationsReturned==1);
    assert(busy.retiresEntered==1 && busy.retiresReturned==1);
    assert(busy.pinsEntered==2 && busy.pinsReturned==2 && busy.pinsRejected==1);
    assert(busy.releasesEntered==1 && busy.releasesReturned==0);
    assert(!binding.quiescent());
    assert(reg.resetAfterRetirement(key,next)==Status::Busy);
    o.driverRelease.unblock();releasing.join();
    const auto finished=probe.snapshot();
    assert(finished.releasesEntered==1 && finished.releasesReturned==1);
    assert(binding.quiescent());
    assert(reg.resetAfterRetirement(key,next)==Status::Ok);
    assert(o.refs==1);
  }
  std::puts("M102_M105_P0_RESOURCE_PROBE_PASS mode0_resource_create_retire=1 mode0_v2_pins=0 one_shot_v2_pin=1 unfinished_com_release_visible=1 no_probe_mutex=1");
}

static void testLateOriginalRepliesAfterRebuild(){
  // Actual original M Source Receipt class and exact 64-byte reply Wire.
  const M::DeviceKey hostOld{key.sessionNonce,key.streamId,2,key.hostDeviceId};
  const M::DeviceKey hostNew{key.sessionNonce,key.streamId,3,key.hostDeviceId};
  const C::TrustedIdentity srcOld{key.sessionNonce,0x700,3,2,true};
  const C::TrustedIdentity srcNew{key.sessionNonce,0x700,3,3,true};
  S::Receipts<4> source{};
  assert(source.start(srcOld));
  const H::Receipt oldCreate{hostOld,17,91,90,token(4),H::Event::Created};
  H::Receipt oldRetire{hostOld,17,92,91,token(4),H::Event::Retired};
  W::Wire a{},b{};
  assert(W::encode(oldCreate,&a) && W::encode(oldRetire,&b));
  assert(W::applyAuthenticated(source,srcOld,&a,sizeof(a),91,90,true));
  Token observed{};
  assert(source.lookup(srcOld,17,Kind::VertexBuffer,&observed));
  assert(source.beginRetire(srcOld,17,token(4)));
  // Original retired/ACK must be consumed or old lane explicitly poisoned
  // before an actual game would authorize epoch advancement.
  source.reset();
  assert(source.start(srcNew));
  const H::Receipt newCreate{hostNew,17,201,200,token(1,3),H::Event::Created};
  W::Wire nextWire{};
  assert(W::encode(newCreate,&nextWire));
  assert(W::applyAuthenticated(source,srcNew,&nextWire,sizeof(nextWire),201,200,true));
  assert(source.lookup(srcNew,17,Kind::VertexBuffer,&observed));
  assert(observed.deviceEpoch==3 && observed.generation==1);
  // Genuine-looking old x86/Host bytes cannot revive an old token or retire
  // the new same-sourceId binding, even if called as authenticated=true.
  assert(!W::applyAuthenticated(source,srcNew,&a,sizeof(a),91,90,true));
  assert(!W::applyAuthenticated(source,srcNew,&b,sizeof(b),92,91,true));
  assert(!W::applyAuthenticated(source,srcNew,&nextWire,sizeof(nextWire),201,200,false));
  Token after{};
  assert(source.lookup(srcNew,17,Kind::VertexBuffer,&after));
  assert(after.slot==observed.slot && after.deviceEpoch==3 &&
         after.generation==observed.generation);
  assert(!source.lookup(srcOld,17,Kind::VertexBuffer,&after));
}
int main(){
  std::setvbuf(stdout,nullptr,_IONBF,0);
  testStaticReentry();std::puts("M102_VERIFIED_REENTRY_STATIC_PASS");
  testRetireReentry();std::puts("M102_VERIFIED_REENTRY_RETIRE_PASS");
  testPinReleaseReentry();std::puts("M102_VERIFIED_REENTRY_PIN_PASS");
  testResetConcurrentNewLoss();std::puts("M102_VERIFIED_REENTRY_RESET_LOST_REBUILD_PASS");
  testShutdownReentry();std::puts("M102_VERIFIED_REENTRY_SHUTDOWN_PASS");
  testStrictRetiredOnlyConcurrent();
  testM105CookieDrainedButComStillReleasing();
  testP0PassiveResourceProbe();
  testLateOriginalRepliesAfterRebuild();std::puts("M102_M105_REAL_SOURCE_LATE_REPLY_REBUILD_PASS original_wire_bytes=64 epochs=2_to_3");
  std::puts("M102_M105_VERIFIED_SESSION_TEARDOWN_REENTRY_FULL_PASS");
  return 0;
}
