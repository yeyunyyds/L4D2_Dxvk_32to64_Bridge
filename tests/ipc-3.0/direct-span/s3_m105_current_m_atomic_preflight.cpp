// SPDX-License-Identifier: MIT
// S3 selective import smoke against ACTUAL current M m102 verified registry.
// A blocked COM identity verifier is not a registered slot: wrapper active
// work must refuse original-Host Reset preflight before and after deviceLost.
// No original FIFO, game, GPU, Reset ACK, or native driver API in this test.
#include "m102_verified_device.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <mutex>
#include <thread>

namespace {
using namespace ldb_m102;
struct Com {
  std::atomic<int> refs{1};
};
void add(void* p) noexcept {
  static_cast<Com*>(p)->refs.fetch_add(1,std::memory_order_relaxed);
}
void release(void* p) noexcept {
  static_cast<Com*>(p)->refs.fetch_sub(1,std::memory_order_relaxed);
}
struct Paused {
  std::mutex mutex;
  std::condition_variable signal;
  bool entered=false;
  bool resume=false;
};
bool verifyPaused(void* context,const Token&,void* object,
                  const HostDeviceIdentity&) noexcept {
  auto& p=*static_cast<Paused*>(context);
  std::unique_lock<std::mutex> lock(p.mutex);
  p.entered=true;
  p.signal.notify_all();
  if(!p.signal.wait_for(lock,std::chrono::seconds(12),
                        [&]{return p.resume;}))return false;
  return object!=nullptr;
}
bool verifyFast(void*,const Token&,void* object,
                const HostDeviceIdentity&) noexcept {
  return object!=nullptr;
}
}
int main() {
  const HostDeviceIdentity oldKey{0x12345678abcdefULL,7,11,0xaabbeeffULL};
  VerifiedDeviceRegistry realM(oldKey,{&add,&release},8);
  Com oldCom;
  Paused p;
  const Token oldToken{1,1,oldKey.deviceEpoch,
                       uint16_t(Kind::VertexBuffer),0};
  std::atomic<Status> result{Status::Ok};
  std::thread background([&]{
    result.store(realM.registerVerified(
       oldKey,oldToken,&oldCom,&verifyPaused,&p),
       std::memory_order_release);
  });
  {
    std::unique_lock<std::mutex> lock(p.mutex);
    assert(p.signal.wait_for(lock,std::chrono::seconds(12),
                             [&]{return p.entered;}));
  }
  // No token was registered, but the Host COM verifier still accesses the
  // old pointer. The old Registry's public counters alone say 'empty'.
  assert(realM.registryCounters().liveSlots==0);
  assert(realM.registryCounters().outstandingPins==0);
  assert(realM.preflightOriginalHostRevocation(oldKey)==Status::Busy);
  realM.deviceLost();
  assert(realM.registryCounters().liveSlots==0);
  assert(realM.preflightOriginalHostRevocation(oldKey)==Status::Busy);
  {
    std::lock_guard<std::mutex> lock(p.mutex);
    p.resume=true;
  }
  p.signal.notify_all();
  background.join();
  assert(result.load(std::memory_order_acquire)==Status::DeviceLost);
  assert(oldCom.refs.load(std::memory_order_relaxed)==1);
  // Original deviceLoss has ended. This is only a no-side-effect preflight.
  assert(realM.preflightOriginalHostRevocation(oldKey)==Status::Ok);
  auto wrong=oldKey;wrong.hostDeviceId++;
  assert(realM.preflightOriginalHostRevocation(wrong)==Status::Refusal);
  auto next=oldKey;next.deviceEpoch++;
  assert(realM.resetAfterRetirement(oldKey,next)==Status::Ok);
  // The exact same Registry is available for the new epoch only after
  // strict resetAfterRetirement. Old tokens cannot be adopted again.
  Com fresh;
  const Token newToken{2,1,next.deviceEpoch,
                       uint16_t(Kind::IndexBuffer),0};
  assert(realM.registerVerified(next,newToken,&fresh,&verifyFast)
         ==Status::Ok);
  assert(realM.registerVerified(oldKey,oldToken,&oldCom,&verifyFast)
         ==Status::Refusal);
  assert(realM.retire(next,newToken)==Status::Ok);
  assert(fresh.refs.load(std::memory_order_relaxed)==1);
  std::puts("S3_M105_CURRENT_M_ATOMIC_HOST_COM_PREFLIGHT_NATIVE_PASS"
     " original_m_registry=1 active_static_verifier=blocked"
     " zero_public_slots_not_authority=1 device_lost=1"
     " after_callback=drained next_epoch=1"
     " player_game=0 reset_ack=0 stable_modified=0");
}
