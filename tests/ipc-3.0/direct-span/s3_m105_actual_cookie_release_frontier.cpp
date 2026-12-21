// SPDX-License-Identifier: MIT
// S3: current M original ResourceApi cookie + actual VerifiedRegistry Pin
// release frontier. Synthetic native COM callback, no DXVK, game or FIFO.
#include "m102_m105_verified_adapter.h"
#include <atomic>
#include <cassert>
#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstdio>
#include <mutex>
#include <thread>
using namespace ldb_m102;
using ldb_m100::Kind;
using ldb_m100::ResourceToken;
namespace {
const ldb_m105::DeviceKey oldKey{0x10203040506070ULL, 9, 2, 0x88776655ULL};
const HostDeviceIdentity oldHost{
    oldKey.sessionNonce,oldKey.streamId,oldKey.deviceEpoch,oldKey.hostDeviceId};
struct Gate {
  std::mutex mu;
  std::condition_variable cv;
  bool inside=false;
  bool proceed=false;
  bool entered() {
    std::unique_lock<std::mutex> l(mu);
    return cv.wait_for(l,std::chrono::seconds(12),[&]{return inside;});
  }
  void unblock() {
    {std::lock_guard<std::mutex> l(mu);proceed=true;}
    cv.notify_all();
  }
  bool pause() {
    std::unique_lock<std::mutex> l(mu);
    inside=true;
    cv.notify_all();
    return cv.wait_for(l,std::chrono::seconds(12),[&]{return proceed;});
  }
};
struct FakeCom {
  std::atomic<int> refs{1};
  std::atomic<int> addCalls{0};
  std::atomic<int> dropCalls{0};
  std::atomic<bool> pauseTimedOut{false};
  Gate lastRelease;
};
void addRef(void* raw) noexcept {
  auto& o=*static_cast<FakeCom*>(raw);
  o.addCalls.fetch_add(1,std::memory_order_relaxed);
  o.refs.fetch_add(1,std::memory_order_relaxed);
}
void releaseRef(void* raw) noexcept {
  auto& o=*static_cast<FakeCom*>(raw);
  // The last Registry-owned COM AddRef is released ONLY after the Pin is
  // removed from its cookie map and the Pin destructor releases Object.
  if(!o.lastRelease.pause())o.pauseTimedOut.store(true);
  o.dropCalls.fetch_add(1,std::memory_order_relaxed);
  o.refs.fetch_sub(1,std::memory_order_relaxed);
}
bool checkIdentity(void*,const ResourceToken& token,void* raw,
                   const HostDeviceIdentity& id) noexcept {
  return raw && token.deviceEpoch==id.deviceEpoch &&
     token.kind==uint16_t(Kind::VertexBuffer) && id.hostDeviceId==oldHost.hostDeviceId;
}
}
int main() {
  VerifiedDeviceRegistry verified(oldHost,{&addRef,&releaseRef},8);
  M105VerifiedBinding binding{};
  binding.identity=oldKey;
  binding.verified=&verified;
  binding.staticVerifier=&checkIdentity;
  const auto api=m105VerifiedResourceApi(&binding);
  FakeCom resource{};
  const ResourceToken token{3,1,oldHost.deviceEpoch,
                            uint16_t(Kind::VertexBuffer),0};
  assert(api.onRegister(api.context,oldKey,token,&resource));
  assert(resource.refs.load()==2 && resource.addCalls.load()==1);
  ldb_m105::PinnedResource pin{};
  assert(api.resolveAndPin(api.context,oldKey,token,&pin));
  assert(pin.referenceCookie!=0 && pin.hostLocalObject==&resource);
  assert(!binding.quiescent());
  // Drop the table owner: the only remaining Host COM AddRef lives inside
  // the receiver's cookie-owned Pin, which Release must dispose of.
  assert(api.onRetire(api.context,oldKey,token));
  assert(verified.registryCounters().liveSlots==0);
  assert(verified.registryCounters().outstandingPins==1);
  auto staleCookie=pin;
  std::thread worker([&] {
    api.releasePin(api.context,oldKey,&pin);
  });
  assert(resource.lastRelease.entered());
  // Real M adapter has ALREADY erased the cookie; the actual native COM
  // Release still runs. Neither the cookie map alone nor liveSlots==0
  // may authorize Reset, even if the old original UID looked completed.
  assert(binding.inFlight.empty());
  assert(binding.releasingPins==1);
  assert(!binding.quiescent());
  assert(verified.registryCounters().liveSlots==0);
  assert(verified.registryCounters().outstandingPins==1);
  assert(verified.preflightOriginalHostRevocation(oldHost)==Status::Busy);
  auto next=oldHost;next.deviceEpoch++;
  assert(verified.resetAfterRetirement(oldHost,next)==Status::Busy);
  api.releasePin(api.context,oldKey,&staleCookie);
  assert(binding.releaseRefusals==1);
  assert(resource.dropCalls.load()==0);
  resource.lastRelease.unblock();
  worker.join();
  assert(!resource.pauseTimedOut.load());
  assert(!pin.referenceCookie && !pin.hostLocalObject && !pin.hostDeviceId);
  assert(resource.refs.load()==1 && resource.dropCalls.load()==1);
  assert(binding.releasingPins==0 && binding.quiescent());
  assert(verified.registryCounters().outstandingPins==0);
  assert(verified.preflightOriginalHostRevocation(oldHost)==Status::Ok);
  assert(verified.resetAfterRetirement(oldHost,next)==Status::Ok);
  // The old original ResourceApi binding cannot silently reuse the S3 COM
  // owner in the next epoch. A new trusted Owner/witness must be installed.
  assert(!api.onRegister(api.context,oldKey,token,&resource));
  assert(!api.onRegister(api.context,{oldKey.sessionNonce,oldKey.streamId,
        next.deviceEpoch,oldKey.hostDeviceId},
        {3,1,next.deviceEpoch,uint16_t(Kind::VertexBuffer),0},&resource));
  assert(resource.refs.load()==1 && resource.addCalls.load()==1);
  std::puts("S3_M105_ACTUAL_M_COOKIE_RELEASE_FRONTIER_PASS"
       " original_m_api=1 cookie_map_empty=1 native_release_in_flight=1"
       " releasing_pins_busy=1 registry_pins_busy=1"
       " atomic_host_preflight_busy=1 strict_reset_busy=1"
       " stale_double_release_denied=1 native_com_drop_once=1"
       " old_epoch_denied=1 game=0 reset_ack=0 player_ready=0");
}
