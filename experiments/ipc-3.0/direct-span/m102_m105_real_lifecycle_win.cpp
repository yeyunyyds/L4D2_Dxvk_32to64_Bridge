// SPDX-License-Identifier: MIT
// S3 M102: live Win32 D3D9 resource ↔ ORIGINAL M105 Host lifecycle Ledger ↔
// original 64-byte reply control ↔ x86 source-token Receipts.
// In-process native integration test, NOT an original-game hook or DXVK pixel.
#include <initguid.h>
#include "m102_d3d9_attestation.h"
#include "m102_m105_verified_adapter.h"
#include "m105_original_lifecycle_reply_wire.h"
#include <Windows.h>
#include <d3d9.h>
#include <array>
#include <cassert>
#include <cstdio>
#include <stdexcept>

namespace M = ldb_m105;
namespace H = ldb_m105_host_lifecycle;
namespace W = ldb_m105_lifecycle_wire;
namespace S = ldb_m105_source;
namespace C = ldb_m101_callsite;
namespace R = ldb_m102;

struct Pair {uint64_t ordinal;uint32_t uid;};
struct TestState {
  M::DeviceKey device{};
  C::TrustedIdentity sourceKey{};
  S::Receipts<16> source{};
  std::array<Pair,12> allowed{{
    {10,100},{20,120},{30,130},{40,140},
    {50,150},{60,160},{70,170},{80,180},
    {90,190},{100,200},{110,210},{120,220}
  }};
  uint64_t expectedAckOrdinal=0;
  uint32_t expectedAckUid=0;
  bool authorizeAck=true;
  uint32_t authenticatedAck=0;
  uint32_t refusedAck=0;
};
static bool sourceUid(void* ptr,const M::DeviceKey& key,
                      uint64_t ordinal,uint32_t uid) {
  auto& state=*static_cast<TestState*>(ptr);
  if(key.sessionNonce!=state.device.sessionNonce ||
     key.streamId!=state.device.streamId ||
     key.deviceEpoch!=state.device.deviceEpoch ||
     key.hostDeviceId!=state.device.hostDeviceId)return false;
  for(const auto& p:state.allowed)
    if(p.ordinal==ordinal)return p.uid==uid;
  return false;
}
// This callback emulates one already authenticated ORIGINAL reply; the fixture
// does not claim real queue authenticity or invent a new control channel.
static bool confirmHostReply(void* ptr,const H::Receipt& receipt) {
  auto& s=*static_cast<TestState*>(ptr);
  if(!s.authorizeAck || receipt.originalUid!=s.expectedAckUid ||
     receipt.originalOrdinal!=s.expectedAckOrdinal) {
    ++s.refusedAck;return false;
  }
  W::Wire wire{};
  if(!W::encode(receipt,&wire) ||
     !W::applyAuthenticated(s.source,s.sourceKey,&wire,sizeof(wire),
             s.expectedAckUid,s.expectedAckOrdinal,true)){
    ++s.refusedAck;return false;
  }
  ++s.authenticatedAck;
  return true;
}
static void comAdd(void* o) noexcept {
  reinterpret_cast<IUnknown*>(o)->AddRef();
}
static void comRelease(void* o) noexcept {
  reinterpret_cast<IUnknown*>(o)->Release();
}
static void needs(bool ok,const char* msg) {
  if(!ok)throw std::runtime_error(msg);
}
static void setupAck(TestState& s,uint64_t ordinal,uint32_t uid) {
  s.expectedAckOrdinal=ordinal;s.expectedAckUid=uid;
}
int main() {
  try {
    const M::DeviceKey deviceKey{0x45788abcc901ULL,3,2,0x8899};
    TestState state{};
    state.device=deviceKey;
    state.sourceKey={deviceKey.sessionNonce,0x701,deviceKey.streamId,
                     deviceKey.deviceEpoch,true};
    needs(state.source.start(state.sourceKey),"source starts only after negotiation");
    R::HostDeviceIdentity identity=R::fromM105(deviceKey);
    IDirect3D9* d3d=Direct3DCreate9(D3D_SDK_VERSION);
    HWND hwnd=CreateWindowExW(0,L"STATIC",L"M102Lifecycle",WS_OVERLAPPEDWINDOW,
                             0,0,64,64,nullptr,nullptr,GetModuleHandleW(nullptr),nullptr);
    if(!d3d||!hwnd){
      if(d3d)d3d->Release();
      if(hwnd)DestroyWindow(hwnd);
      std::puts("M102_M105_REAL_LIFECYCLE_D3D9_DEVICE_UNAVAILABLE_FAIL_CLOSED");
      return 3;
    }
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.hDeviceWindow=hwnd;pp.BackBufferWidth=64;pp.BackBufferHeight=64;
    IDirect3DDevice9* device=nullptr;
    HRESULT hr=d3d->CreateDevice(D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,hwnd,
                  D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,&device);
    if(FAILED(hr)||!device){
      if(device)device->Release();
      d3d->Release();DestroyWindow(hwnd);
      std::puts("M102_M105_REAL_LIFECYCLE_D3D9_DEVICE_UNAVAILABLE_NOT_A_POSITIVE_TEST");
      return 0;
    }
    IDirect3DVertexBuffer9* vb=nullptr;
    IDirect3DVertexBuffer9* vb2=nullptr;
    IDirect3DIndexBuffer9* ib=nullptr;
    IDirect3DTexture9* tx=nullptr;
    needs(SUCCEEDED(device->CreateVertexBuffer(96,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&vb,nullptr)),
          "create real VB");
    needs(SUCCEEDED(device->CreateVertexBuffer(96,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&vb2,nullptr)),
          "create replacement real VB");
    needs(SUCCEEDED(device->CreateIndexBuffer(6,0,D3DFMT_INDEX16,D3DPOOL_MANAGED,&ib,nullptr)),
          "create real IB");
    needs(SUCCEEDED(device->CreateTexture(8,8,1,0,D3DFMT_A8R8G8B8,D3DPOOL_MANAGED,&tx,nullptr)),
          "create real Texture2D");
    {
      R::VerifiedDeviceRegistry registry(identity,{comAdd,comRelease});
      R::D3D9StaticIdentityContext ctx{identity,device};
      R::M105VerifiedBinding binding{};
      binding.identity=deviceKey;binding.verified=&registry;
      binding.staticVerifier=&R::verifyD3D9StaticIdentity;
      binding.staticContext=&ctx;binding.originalUid=&sourceUid;
      binding.uidContext=&state;
      const auto api=R::m105VerifiedResourceApi(&binding);
      M::Negotiated n{ldb_m100::Abi,0,ldb_m100::SupportedCapabilities,
                      ldb_m100::SupportedCapabilities,
                      ldb_m100::SupportedCapabilities,
                      M::CanonicalM100V1Fingerprint,true,true,true};
      H::Ledger<3> ledger;
      needs(ledger.install(deviceKey,api,{&state,&confirmHostReply},n),
            "M-owned exact original Host ledger installed");
      ldb_m100::ResourceToken empty{};
      needs(!ledger.current(deviceKey,101,&empty),"source unregistered before ACK");
      setupAck(state,10,100);
      needs(!ledger.created(deviceKey,101,ldb_m100::Kind::VertexBuffer,
                            vb,10,999),"bad original source UID rejected");
      needs(!state.source.lookup(state.sourceKey,101,ldb_m100::Kind::VertexBuffer,&empty),
            "bad original UID never authorizes source");
      needs(ledger.created(deviceKey,101,ldb_m100::Kind::VertexBuffer,
                           vb,10,100),"actual Host VB + S3 + source ACK");
      setupAck(state,20,120);
      needs(ledger.created(deviceKey,102,ldb_m100::Kind::IndexBuffer,
                           ib,20,120),"actual Host IB + S3 + source ACK");
      setupAck(state,30,130);
      needs(ledger.created(deviceKey,103,ldb_m100::Kind::Texture2D,
                           tx,30,130),"actual Host Texture + S3 + source ACK");
      ldb_m100::ResourceToken tVB{},tIB{},tTX{};
      needs(state.source.lookup(state.sourceKey,101,ldb_m100::Kind::VertexBuffer,&tVB),
            "source VB authorized");
      needs(state.source.lookup(state.sourceKey,102,ldb_m100::Kind::IndexBuffer,&tIB),
            "source IB authorized");
      needs(state.source.lookup(state.sourceKey,103,ldb_m100::Kind::Texture2D,&tTX),
            "source texture authorized");
      ldb_m100::ResourceToken hVB{},hIB{},hTX{};
      needs(ledger.current(deviceKey,101,&hVB)&&
            ledger.current(deviceKey,102,&hIB)&&
            ledger.current(deviceKey,103,&hTX),"all host tokens live");
      needs(std::memcmp(&tVB,&hVB,sizeof(tVB))==0 &&
            std::memcmp(&tIB,&hIB,sizeof(tIB))==0 &&
            std::memcmp(&tTX,&hTX,sizeof(tTX))==0,
            "client and Host exactly agree on slot/gen/epoch/kind/reserved");
      C::ResourceAuthority auth{&state.source,S::Receipts<16>::resolveExisting};
      C::Prepared prepared{};
      C::Call setVB{};
      setVB.kind=C::CallKind::SetStreamSource;
      setVB.originalResourceId=101;setVB.strideBytes=12;
      needs(C::prepare(setVB,state.sourceKey,auth,prepared)==C::Result::FastEligible,
            "real source token makes S2 typed mapper eligible");
      M::PinnedResource oldPin{};
      needs(api.resolveAndPin(api.context,deviceKey,tVB,&oldPin) &&
            oldPin.hostLocalObject==vb,
            "original resource exists through borrowed CPU pin");
      auto foreign=deviceKey;foreign.hostDeviceId++;
      M::PinnedResource foreignPin{};
      needs(!api.resolveAndPin(api.context,foreign,tVB,&foreignPin),
            "same-epoch different host COM identity rejects");
      // Ordered Destroy: source FIRST fences typed lookups; Host THEN retires
      // S3 reference before original COM destruction and confirms source ACK.
      needs(state.source.beginRetire(state.sourceKey,101,tVB),
            "source tombstone prevents post-destroy publish");
      needs(C::prepare(setVB,state.sourceKey,auth,prepared)==C::Result::LegacyBeforePublish,
            "typed SetVB unavailable during retire");
      setupAck(state,40,140);
      needs(ledger.retired(deviceKey,101,40,140),"Host VB retirement and ACK");
      needs(!api.resolveAndPin(api.context,deviceKey,tVB,&foreignPin),
            "retired old token is no longer resolved");
      // Source reuse is legal only with a new Host high-water generation.
      setupAck(state,50,150);
      needs(ledger.created(deviceKey,101,ldb_m100::Kind::VertexBuffer,vb2,50,150),
            "new real VB shares ID with greater Host generation");
      ldb_m100::ResourceToken newVB{};
      needs(state.source.lookup(state.sourceKey,101,ldb_m100::Kind::VertexBuffer,&newVB),
            "source receives new authenticated Host token");
      needs(newVB.slot==tVB.slot && newVB.generation==tVB.generation+1 &&
            newVB.deviceEpoch==tVB.deviceEpoch,"unambiguous slot reuse generation");
      needs(oldPin.hostLocalObject==vb && oldPin.referenceCookie!=0,
            "original COM remains reachable through old Pin");
      M::PinnedResource newPin{};
      needs(api.resolveAndPin(api.context,deviceKey,newVB,&newPin) &&
            newPin.hostLocalObject==vb2,"new token resolves different live COM");
      needs(registry.reset(identity,{identity.sessionNonce,identity.streamId,3,
                  identity.hostDeviceId})==R::Status::Busy,
            "Reset blocks outstanding receiver pins");
      api.releasePin(api.context,deviceKey,&oldPin);
      api.releasePin(api.context,deviceKey,&newPin);
      needs(binding.quiescent(),"all borrowed resource Pins returned");

      needs(state.source.beginRetire(state.sourceKey,101,newVB),"new VB source fenced");
      setupAck(state,60,160);
      needs(ledger.retired(deviceKey,101,60,160),"retire recreated VB");
      needs(state.source.beginRetire(state.sourceKey,102,tIB),"index source fenced");
      setupAck(state,70,170);
      needs(ledger.retired(deviceKey,102,70,170),"retire IB");
      needs(state.source.beginRetire(state.sourceKey,103,tTX),"texture source fenced");
      setupAck(state,80,180);
      needs(ledger.retired(deviceKey,103,80,180),"retire Texture");
      // The latest M original Host Ledger independently allocates bounded
      // ResourceToken.slot. A sparse x86 wrapper ID must never be serialized
      // as the Host slot, and recycled Host slot1 must keep high generation
      // even when a *different* source resource ID owns it.
      constexpr uint32_t sparseSourceId=0xf0000001u;
      setupAck(state,90,190);
      needs(ledger.created(deviceKey,sparseSourceId,
               ldb_m100::Kind::VertexBuffer,vb,90,190),
            "real sparse source wrapper maps to bounded Host slot");
      ldb_m100::ResourceToken sparse{};
      needs(state.source.lookup(state.sourceKey,sparseSourceId,
               ldb_m100::Kind::VertexBuffer,&sparse),
            "sparse source receives Host-authoritative 64B token");
      needs(sparse.slot==tVB.slot && sparse.slot!=sparseSourceId &&
            sparse.generation==newVB.generation+1 &&
            sparse.deviceEpoch==identity.deviceEpoch,
            "bounded Host slot reuse keeps generation high-water across IDs");
      needs(!state.source.lookup(state.sourceKey,101,
               ldb_m100::Kind::VertexBuffer,&empty),
            "old source ID cannot alias newly recycled Host slot");
      M::PinnedResource sparsePin{};
      needs(api.resolveAndPin(api.context,deviceKey,sparse,&sparsePin) &&
            sparsePin.hostLocalObject==vb,
            "sparse ID resolved only to original real Host COM through new token");
      needs(state.source.beginRetire(state.sourceKey,sparseSourceId,sparse),
            "sparse source tombstoned before Host Destroy");
      setupAck(state,100,200);
      needs(ledger.retired(deviceKey,sparseSourceId,100,200),
            "sparse source Host retire ordered ACK");
      needs(!api.resolveAndPin(api.context,deviceKey,sparse,&foreignPin),
            "sparse retired generation cannot be reacquired");
      api.releasePin(api.context,deviceKey,&sparsePin);
      needs(ledger.clearAfterDrain(),"original Host Ledger source refs drained");
      needs(registry.reset(identity,{identity.sessionNonce,identity.streamId,3,
                          identity.hostDeviceId})==R::Status::Ok,
            "Host registry epoch increment requires prior drain");
      state.source.reset();
      needs(!state.source.lookup(state.sourceKey,101,
                      ldb_m100::Kind::VertexBuffer,&empty),
            "client old epoch invalidated");
      const auto stats=registry.registryCounters();
      needs(stats.outstandingPins==0&&stats.pins==3&&stats.releases==3 &&
            stats.liveSlots==0,"exact pins and resource balance");
      needs(state.authenticatedAck==10,
            "original Host receipt ACK 3 creates, 4 retires, 1 recreate, 1 sparse recycle+retire");

      // Isolated distinct original session: S3 registers then Host ACK fails.
      // Receipt never reaches source; Host must roll back the resource and
      // permanently fence the ambiguous sourceID until new device/session.
      const M::DeviceKey failedDevice{deviceKey.sessionNonce+1,3,2,
                                     deviceKey.hostDeviceId};
      R::HostDeviceIdentity failedKey=R::fromM105(failedDevice);
      R::VerifiedDeviceRegistry failedRegistry(failedKey,{comAdd,comRelease});
      R::D3D9StaticIdentityContext failedIdentity{failedKey,device};
      R::M105VerifiedBinding failBinding{};
      failBinding.identity=failedDevice;failBinding.verified=&failedRegistry;
      failBinding.staticVerifier=&R::verifyD3D9StaticIdentity;
      failBinding.staticContext=&failedIdentity;
      TestState failSource{};
      failSource.device=failedDevice;
      failSource.sourceKey={failedDevice.sessionNonce,0x701,failedDevice.streamId,
                            failedDevice.deviceEpoch,true};
      needs(failSource.source.start(failSource.sourceKey),"failed source starts");
      failSource.authorizeAck=false;
      failBinding.originalUid=&sourceUid;failBinding.uidContext=&failSource;
      const auto failedApi=R::m105VerifiedResourceApi(&failBinding);
      H::Ledger<16> failedLedger;
      needs(failedLedger.install(failedDevice,failedApi,
             {&failSource,&confirmHostReply},n),"install separated failure scope");
      needs(!failedLedger.created(failedDevice,101,
             ldb_m100::Kind::VertexBuffer,vb,10,100),
             "lost/ambiguous original ACK rejects creation");
      needs(failedLedger.faulted() && !failedLedger.ready(),
            "ambiguous reply permanently faults Host lane");
      needs(failedRegistry.registryCounters().liveSlots==0,
            "S3 reference rolled back after missing ACK");
      needs(!failSource.source.lookup(failSource.sourceKey,101,
             ldb_m100::Kind::VertexBuffer,&empty),
             "Client never sees token without authentic ACK");
      needs(!failedLedger.created(failedDevice,101,
             ldb_m100::Kind::VertexBuffer,vb2,20,120),
             "poisoned source cannot be reused after ACK failure");

      std::printf("M102_M105_REAL_D3D9_LIFECYCLE_SOURCE_TOKEN_ACK_PASS "
                  "create=5 retire=5 uid_gaps=1 3_types=1 host_slot_bounded=1 sparse_id=1 gen_reuse=1 "
                  "reset_busy=1 stale=1 original_reply_auth_simulated=1 "
                  "ack_failure_rollback=1 pin_balance=1\n");
    }
    vb->Release();vb2->Release();ib->Release();tx->Release();
    device->Release();d3d->Release();DestroyWindow(hwnd);
    return 0;
  }catch(const std::exception& e){
    std::fprintf(stderr,"M102_M105_REAL_D3D9_LIFECYCLE_SOURCE_TOKEN_ACK_FAIL %s\n",e.what());
    return 1;
  }
}
