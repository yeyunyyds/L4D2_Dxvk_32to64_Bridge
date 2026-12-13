// SPDX-License-Identifier: MIT
// Genuine S3 Registry/VerifiedDeviceRegistry COM pendingDrops preflight test.
// A read-only liveSlots=0/outstandingPins=0 sample is NOT sufficient while
// native COM Release callback has not returned. No C53/real Reset enabled.
#include "m102_registry.h"
#include "m102_verified_device.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>
using namespace ldb_m102;
namespace {
constexpr Token tok{3,1,2,uint16_t(Kind::VertexBuffer),0};
constexpr HostDeviceIdentity host{0x113355772244ULL,2,2,0x992288ULL};
struct SlowCom {
  std::atomic<int> refs{1};
  std::mutex mutex;
  std::condition_variable cv;
  bool shouldPause=false,insideRelease=false,mayFinish=false;
  void waitForNativeRelease(){
    std::unique_lock<std::mutex> lock(mutex);
    const bool ready=cv.wait_for(lock,std::chrono::seconds(8),
                                 [&]{return insideRelease;});
    assert(ready);
  }
  void allowNativeRelease(){
    {std::lock_guard<std::mutex> lock(mutex);mayFinish=true;}
    cv.notify_all();
  }
};
void addRef(void* p) noexcept {
  static_cast<SlowCom*>(p)->refs.fetch_add(1,std::memory_order_relaxed);
}
void release(void* p) noexcept {
  auto& com=*static_cast<SlowCom*>(p);
  std::unique_lock<std::mutex> lock(com.mutex);
  if(com.shouldPause){
    com.insideRelease=true;
    com.cv.notify_all();
    com.cv.wait(lock,[&]{return com.mayFinish;});
  }
  lock.unlock();
  com.refs.fetch_sub(1,std::memory_order_relaxed);
}
bool verifyStatic(void*,const Token&,void*,
                  const HostDeviceIdentity&) noexcept {return true;}

void realRegistryCallbackStillInFlight(){
  SlowCom native;
  Registry registry(2,{&addRef,&release},8);
  assert(registry.registerExact(tok,&native)==Status::Ok);
  assert(native.refs==2);
  assert(registry.preflightHostEpochRevocation(2)==Status::Ok);
  assert(registry.preflightHostEpochRevocation(1)==Status::WrongEpoch);
  // With a CPU Pin, even if a source has stopped, old epoch revoke must wait.
  Pin pin;
  assert(registry.acquire(tok,pin)==Status::Ok);
  assert(registry.preflightHostEpochRevocation(2)==Status::Busy);
  pin.release();
  assert(registry.preflightHostEpochRevocation(2)==Status::Ok);
  // Return to source old COM ownership? Native Registry retains one AddRef.
  native.shouldPause=true;
  Status result=Status::Refusal;
  std::thread retire([&](){result=registry.unregisterExact(tok);});
  native.waitForNativeRelease();
  const auto publicCounts=registry.counters();
  // The exact dangerous window: zero public liveSlots and zero public Pins,
  // yet the native Release is still executing outside the Registry mutex.
  assert(publicCounts.liveSlots==0 && publicCounts.outstandingPins==0);
  assert(registry.preflightHostEpochRevocation(2)==Status::Busy);
  assert(registry.reset(3)==Status::Busy);
  native.allowNativeRelease();retire.join();
  assert(result==Status::Ok && native.refs==1);
  // Pre-existing native device loss is NOT a reason to reject recovery.
  // DeviceLost has returned all old strong refs and native callbacks first.
  registry.deviceLost();
  assert(registry.preflightHostEpochRevocation(2)==Status::Ok);
  assert(registry.reset(3)==Status::Ok);
  assert(registry.preflightHostEpochRevocation(2)==Status::WrongEpoch);
}
void genuineVerifiedHostWrapperPreflight(){
  SlowCom native;
  VerifiedDeviceRegistry verified(host,{&addRef,&release},8);
  assert(verified.registerVerified(host,tok,&native,&verifyStatic)
         ==Status::Ok);
  assert(verified.preflightOriginalHostRevocation(host)==Status::Ok);
  auto foreign=host;foreign.hostDeviceId++;
  assert(verified.preflightOriginalHostRevocation(foreign)==Status::Refusal);
  Pin pin;
  assert(verified.acquire(host,tok,pin)==Status::Ok);
  assert(verified.preflightOriginalHostRevocation(host)==Status::Busy);
  pin.release();
  native.shouldPause=true;
  Status result=Status::Refusal;
  std::thread retire([&](){result=verified.retire(host,tok);});
  native.waitForNativeRelease();
  const auto publicCounts=verified.registryCounters();
  assert(publicCounts.liveSlots==0 && publicCounts.outstandingPins==0);
  assert(verified.preflightOriginalHostRevocation(host)==Status::Busy);
  native.allowNativeRelease();retire.join();
  assert(result==Status::Ok && native.refs==1);
  // A preexisting deviceLost clears old owners yet next Reset is the
  // intended recovery path. Host preflight must allow this after Release.
  verified.deviceLost();
  assert(verified.preflightOriginalHostRevocation(host)==Status::Ok);
  auto next=host;next.deviceEpoch=3;
  assert(verified.resetAfterRetirement(host,next)==Status::Ok);
  assert(verified.preflightOriginalHostRevocation(host)==Status::Refusal);
  assert(verified.preflightOriginalHostRevocation(next)==Status::Ok);
}
} // namespace
int main(){
  realRegistryCallbackStillInFlight();
  genuineVerifiedHostWrapperPreflight();
  std::puts("S3_M105_HOST_PENDING_COM_DROP_PREFLIGHT_PASS"
            " real_registry=1 real_verified_wrapper=1"
            " public_pins_zero_but_drop_busy=1 native_callback_no_mutex=1"
            " wrong_epoch_refused=1 prior_device_lost_recoverable=1"
            " original_source_stop=0"
            " game_reset=0");
}
