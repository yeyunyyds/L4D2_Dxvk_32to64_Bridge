// SPDX-License-Identifier: MIT
// Exact M host VerifiedDeviceRegistry + M Registry, NOT synthetic Registry.
// Both COM interfaces here are fake callbacks; native Windows/Linux build
// proves multithreaded wrapper/inner private COM preflight integration,
// NOT a game Reset or an executable original Host64 game session.
#include "m102_verified_device.h"
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <stdexcept>
#include <thread>

using ldb_m102::Status;
using ldb_m102::Token;
using ldb_m102::HostDeviceIdentity;
using ldb_m102::VerifiedDeviceRegistry;
using namespace std::chrono_literals;

static void check(bool yes, const char* what) {
  if(!yes) throw std::runtime_error(what);
}
static constexpr HostDeviceIdentity Old{0xabc99881u,1,2,0x8452311u};
static constexpr HostDeviceIdentity Next{Old.sessionNonce,Old.streamId,3,Old.hostDeviceId};
static constexpr Token Token1{7,1,2,uint16_t(ldb_m100::Kind::VertexBuffer),0};

struct Gate {
  std::mutex mu;
  std::condition_variable cv;
  bool inside=false,go=false;
  void arrived() {
    std::unique_lock<std::mutex> l(mu);
    check(cv.wait_for(l,12s,[&]{return inside;}),"callback never entered");
  }
  void release() {
    {std::lock_guard<std::mutex> l(mu);go=true;}
    cv.notify_all();
  }
  void hold() {
    std::unique_lock<std::mutex> l(mu);
    inside=true;cv.notify_all();
    if(!cv.wait_for(l,12s,[&]{return go;}))
      return; // time-out is a refusal, never a fake success.
  }
};
struct MockCom {
  std::atomic<int> refs{1};
  Gate releaseWait;
  bool pauseRelease=false;
};
static void addRef(void* p) noexcept {
  ++static_cast<MockCom*>(p)->refs;
}
static void releaseRef(void* p) noexcept {
  auto& c=*static_cast<MockCom*>(p);
  if(c.pauseRelease)c.releaseWait.hold();
  --c.refs;
}
static bool pendingVerifier(void* ctx,const Token&,void* object,
                           const HostDeviceIdentity&) noexcept {
  static_cast<Gate*>(ctx)->hold();
  return object!=nullptr;
}
static bool staticVerifier(void*,const Token&,void* object,
                           const HostDeviceIdentity&) noexcept {
  return object!=nullptr;
}

static void activeVerifierWhileNoRegistrySlot() {
  VerifiedDeviceRegistry verified(Old,{addRef,releaseRef},8);
  Gate blocked{};
  MockCom obj{};
  std::atomic<Status> result{Status::Refusal};
  std::thread worker([&] {
    result.store(verified.registerVerified(
       Old,Token1,&obj,&pendingVerifier,&blocked));
  });
  blocked.arrived(); // Host actual COM QueryInterface callback in flight.
  const auto before=verified.registryCounters();
  const bool noPublicSlots=before.liveSlots==0 && before.outstandingPins==0;
  const auto activePreflight=verified.preflightOriginalHostRevocation(Old);
  const auto wrongKey=verified.preflightOriginalHostRevocation(
      HostDeviceIdentity{Old.sessionNonce,Old.streamId,Old.deviceEpoch,Old.hostDeviceId+1});
  // Actual Registry loss cannot itself attest to completion of an
  // outstanding external static verifier: still an active Operation.
  verified.deviceLost();
  const auto lostWhileInCallback=verified.preflightOriginalHostRevocation(Old);
  blocked.release();worker.join();
  check(noPublicSlots,"fake outstanding Registry slot hid wrapper callback");
  check(activePreflight==Status::Busy && lostWhileInCallback==Status::Busy,
       "original Host Reset preflight MUST refuse active static COM verifier");
  check(wrongKey==Status::Busy,
       "active verifier admission check is prior to unrelated key matching");
  check(result.load()==Status::DeviceLost,
       "actual Host registration must refuse after concurrent deviceLost");
  check(obj.refs==1,
       "failed Host registration must not leak native COM reference");
  check(verified.preflightOriginalHostRevocation(Old)==Status::Ok,
       "read-only preflight after all actual Operations and callbacks returned");
  check(verified.resetAfterRetirement(Old,Next)==Status::Ok,
       "original Host strict new epoch reset allowed only after complete callback");
  std::puts("M105_M_ATOMIC_S3_STATIC_VERIFIER_OPERATION_FENCE_PASS"
    " original_m_host=1 actual_wrapper=1 no_public_slots=1"
    " callback_in_flight=1 preflight_busy=1 device_lost_busy=1"
    " final_no_com_ref_leak=1 reset_after_credit=1");
}
static void nativeComReleaseDuringDeviceLoss() {
  VerifiedDeviceRegistry verified(Old,{addRef,releaseRef},8);
  MockCom obj{};
  check(verified.registerVerified(Old,Token1,&obj,&staticVerifier)==Status::Ok &&
        obj.refs==2,"actual M S3 Registry must own extra COM AddRef");
  obj.pauseRelease=true;
  std::thread loss([&]{verified.deviceLost();});
  obj.releaseWait.arrived(); // Registry liveSlots already zero, pendingDrops=1
  const auto counters=verified.registryCounters();
  const auto whileReleasing=verified.preflightOriginalHostRevocation(Old);
  obj.releaseWait.release();loss.join();
  check(counters.liveSlots==0 && counters.outstandingPins==0,
       "counter-based fake Host reset must appear ready while Release pending");
  check(whileReleasing==Status::Busy,
       "private COM Release still pending MUST block true Host preflight");
  check(obj.refs==1 &&
        verified.preflightOriginalHostRevocation(Old)==Status::Ok,
       "only actual final native Release return allows original Host reset");
  check(verified.resetAfterRetirement(Old,Next)==Status::Ok,
       "actual new Host device epoch must be strictly disjoint");
  std::puts("M105_M_ATOMIC_S3_PENDING_COM_RELEASE_FRONTIER_PASS"
    " host_live_slots=0 cpu_pins=0 private_pending_com=1"
    " original_preflight_busy=1 callback_return=1 new_epoch=3");
}
int main() {
  try {
    activeVerifierWhileNoRegistrySlot();
    nativeComReleaseDuringDeviceLoss();
    std::puts("M105_M_ATOMIC_S3_WRAPPER_AND_ORIGINAL_REGISTRY_NATIVE_PASS"
       " game_reset=0 positive_production_gate=0 actual_game=0");
    return 0;
  } catch(const std::exception& e) {
    std::fprintf(stderr,"M105_M_ATOMIC_S3_NATIVE_FAIL %s\n",e.what());
    return 2;
  }
}
