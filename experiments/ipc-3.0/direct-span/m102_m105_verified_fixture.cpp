// SPDX-License-Identifier: MIT
// M102 x64 adapter receives the genuine M105 interface from pinned M-owned
// source. Compiled fake COM for deterministic negative/reference checks.
#include "m102_m105_verified_adapter.h"
#include <atomic>
#include <cassert>
#include <cstdio>
using namespace ldb_m102;
struct Obj {std::atomic<int> refs{1}; uint16_t kind;};
static void add(void* p) noexcept {++static_cast<Obj*>(p)->refs;}
static void sub(void* p) noexcept {--static_cast<Obj*>(p)->refs;}
static Token token(uint32_t gen,uint16_t kind=uint16_t(Kind::VertexBuffer)){
  return {7u,gen,2u,kind,0u};
}
static bool checkFake(void* ctx,const Token& t,void* raw,
                      const HostDeviceIdentity& expected) noexcept {
  ++*static_cast<unsigned*>(ctx);
  return raw && static_cast<Obj*>(raw)->kind==t.kind &&
    expected.sessionNonce==22 && expected.streamId==3 &&
    expected.hostDeviceId==0x101 && expected.deviceEpoch==2;
}
static bool dynamicFake(void* ctx,const HostDeviceIdentity&) noexcept {
  return *static_cast<bool*>(ctx);
}
static bool uidFake(void*,const ldb_m105::DeviceKey& d,uint64_t ordinal,uint32_t uid){
  return d.hostDeviceId==0x101 && ordinal==900 && uid==123456;
}
int main(){
  const ldb_m105::DeviceKey dev{22,3,2,0x101};
  const ldb_m105::DeviceKey other{22,4,2,0x202}; // same epoch, token
  VerifiedDeviceRegistry verified(fromM105(dev),Refs{add,sub});
  M105VerifiedBinding binding;
  binding.identity=dev;binding.verified=&verified;
  unsigned attests=0; bool dynamic=true;
  binding.staticVerifier=&checkFake;binding.staticContext=&attests;
  binding.dynamicVerifier=&dynamicFake;binding.dynamicContext=&dynamic;
  binding.originalUid=&uidFake;
  auto api=m105VerifiedResourceApi(&binding);
  Obj oldObj{{1},uint16_t(Kind::VertexBuffer)};
  Obj newObj{{1},uint16_t(Kind::VertexBuffer)};
  Obj wrongType{{1},uint16_t(Kind::Texture2D)};
  assert(api.onRegister(api.context,other,token(1),&oldObj)==false);
  assert(attests==0 && oldObj.refs==1);
  assert(api.onRegister(api.context,dev,token(1),&wrongType)==false);
  assert(attests==1 && wrongType.refs==1);
  assert(api.onRegister(api.context,dev,token(1),&oldObj));
  assert(attests==2 && oldObj.refs==2);
  assert(api.verifyOriginalUid(api.context,dev,900,123456));
  assert(!api.verifyOriginalUid(api.context,dev,900,123457));
  ldb_m105::PinnedResource pin{};
  assert(!api.resolveAndPin(api.context,other,token(1),&pin));
  assert(!pin.referenceCookie);
  dynamic=false;
  assert(!api.resolveAndPin(api.context,dev,token(1),&pin));
  dynamic=true;
  assert(api.resolveAndPin(api.context,dev,token(1),&pin));
  assert(pin.hostLocalObject==&oldObj);
  assert(pin.referenceCookie>0 && pin.hostDeviceId==dev.hostDeviceId);
  assert(binding.quiescent()==false);
  // Same output must not silently discard an existing owned Pin.
  assert(!api.resolveAndPin(api.context,dev,token(1),&pin));
  // A tampered cookie or device cannot delete some other active Pin.
  auto tampered=pin;tampered.referenceCookie+=55;
  api.releasePin(api.context,dev,&tampered);
  assert(oldObj.refs==2 && binding.quiescent()==false);
  api.releasePin(api.context,other,&pin);
  assert(oldObj.refs==2 && binding.quiescent()==false);
  // Simulate GPU-side retained COM ownership distinct from CPU callback Pin.
  // This is NOT a real Vulkan fence; DXVK must manage GPU lifetime itself.
  add(&oldObj);
  assert(oldObj.refs==3);
  assert(api.onRegister(api.context,dev,token(2),&newObj));
  assert(attests==3 && newObj.refs==2 && oldObj.refs==3);
  assert(!api.resolveAndPin(api.context,dev,token(1),&tampered));
  auto newPin=ldb_m105::PinnedResource{};
  assert(api.resolveAndPin(api.context,dev,token(2),&newPin));
  assert(newPin.referenceCookie!=pin.referenceCookie);
  assert(api.onRetire(api.context,dev,token(2)));
  assert(newObj.refs==2);
  assert(!api.resolveAndPin(api.context,dev,token(2),&tampered));
  assert(verified.reset(fromM105(dev),
                  HostDeviceIdentity{22,3,3,0x101})==Status::Busy);
  api.releasePin(api.context,dev,&pin);
  assert(!pin.referenceCookie && binding.quiescent()==false);
  assert(oldObj.refs==2); // original external + simulated GPU, CPU Pin gone
  api.releasePin(api.context,dev,&pin); // rejected duplicate; no crash
  api.releasePin(api.context,dev,&newPin);
  assert(binding.quiescent());
  assert(newObj.refs==1);
  sub(&oldObj);
  assert(oldObj.refs==1);
  assert(verified.reset(fromM105(dev),
                  HostDeviceIdentity{22,3,3,0x101})==Status::Ok);
  assert(verified.registryCounters().outstandingPins==0);
  assert(binding.releaseRefusals>=2);
  assert(!api.onRetire(api.context,dev,token(2))); // stale epoch
  std::puts("M102_M105_VERIFIED_ADAPTER_STRICT_PIN_LIFECYCLE_PASS");
  return 0;
}
