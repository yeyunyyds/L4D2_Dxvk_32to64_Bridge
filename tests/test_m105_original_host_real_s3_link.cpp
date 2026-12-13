// SPDX-License-Identifier: MIT
// Actual PR67 m102_registry.cpp + M105 original Host session integration.
// Source-bound real registry/Pin/UID oracle; intentionally NOT a game device.
#include <initguid.h>
#include <atomic>
#include <thread>
#include <cstdio>
#include <stdexcept>
namespace Commands {enum D3D9Command:uint16_t{Bridge_Response=0x100};}
#include "../experiments/ipc-3.0/direct-span/m105_original_s3_device_binding.h"
#include "../experiments/ipc-3.0/direct-span/m105_original_create_device_host.h"
#include "../experiments/ipc-3.0/direct-span/m105_p0_owner_present_attestation.h"
namespace M=ldb_m105;
namespace S=ldb_m102;
namespace H=ldb_m105_s3;
namespace O=ldb_m105_control;
using ldb_m100::Kind;
struct Fake {
 std::atomic<uint32_t> references{1};
 uint16_t kind=uint16_t(Kind::VertexBuffer);
};
static void add(void* p)noexcept {++static_cast<Fake*>(p)->references;}
static void release(void* p)noexcept {--static_cast<Fake*>(p)->references;}
static bool check(void*,const S::Token& token,void* p,
                  const S::HostDeviceIdentity& device)noexcept {
 return p && static_cast<Fake*>(p)->kind==token.kind &&
     device.hostDeviceId==0x1999 && device.deviceEpoch==2;
}
struct TestOriginalBridge {
 struct Command {
   Command(Commands::D3D9Command,uint32_t) {}
   void send_data(uint32_t) {}
   void send_data(uint32_t,const void*) {}
 };
 static bool healthy(){return true;}
};
static void needs(bool x,const char* error) {
 if(!x)throw std::runtime_error(error);
}
int main(){
 try{
  const M::DeviceKey key{0x91359,1,2,0x1999};
  ldb_m105_host_session::OriginalHostSession<TestOriginalBridge> session{};
  // Even a byte-perfect original Reset request, source-stop claims and
  // original queue ownership cannot retire a noninstalled Host session.
  ldb_m105_create_device::OriginalHostCreateDeviceOwner<TestOriginalBridge>
      resetOwner{};
  // The real Owner has NO authenticated original Host session yet.
  // An arbitrary valid-looking D3D9 pointer, even from the current reader,
  // must not be labeled the original game's Presenter. Never dereference it.
  auto* unusedDisplayDevice=reinterpret_cast<IDirect3DDevice9*>(uintptr_t(0x1000));
  needs(!resetOwner.sampledOriginalPresentDeviceOnReader(nullptr) &&
        !resetOwner.sampledOriginalPresentDeviceOnReader(unusedDisplayDevice),
        "uninstalled original Host session cannot attribute Present");
  // Both wrappers must reject an uninstalled Owner before ANY COM call.
  // These deliberately invalid pointers must never be dereferenced.
  const auto unknownDevice=
     ldb_m105_p0_owner_present::deviceOnOriginalReader<TestOriginalBridge>(
       unusedDisplayDevice);
  const auto unknownChain=
     ldb_m105_p0_owner_present::swapchainOnOriginalReader<TestOriginalBridge>(
       reinterpret_cast<IDirect3DSwapChain9*>(uintptr_t(0x1000)));
  needs(!unknownDevice.deviceSupplied && !unknownChain.chainResolved &&
        !unknownDevice.presentBelongsToAuthenticatedSession &&
        !unknownChain.presentBelongsToAuthenticatedSession,
        "uninstalled original Owner must not execute COM getters or attribute any Present");
  std::atomic<bool> foreignReaderRejected{false};
  std::thread foreignReader([&]() {
    foreignReaderRejected.store(
      resetOwner.sampledOriginalPresentDeviceOnReader(unusedDisplayDevice)==nullptr,
      std::memory_order_relaxed);
  });
  foreignReader.join();
  needs(foreignReaderRejected.load(std::memory_order_relaxed),
        "foreign Host callback thread must not receive a borrowed game Device9");
  ldb_m105_reset::OriginalDrainOffer drainOffer{};
  ldb_m105_reset::OriginalDrainAccept drainAck{};
  needs(ldb_m105_reset::makeOffer(key,42,11,0,99,true,true,drainOffer),
        "source-only original Reset offer preflight");
  needs(!resetOwner.receiveOriginalResetDrain(drainOffer,11,42,
             true,true,true,drainAck) &&
        !drainAck.oldSessionNonce,
        "uninstalled Host S3 ledger cannot acknowledge original Reset");
  H::OriginalD3D9S3Device unattached(key,nullptr);
  needs(!unattached.isFor(key,nullptr),"no fabricated original Host COM");
  needs(!unattached.actualVerifiedApi().context,"null D3D9 cannot issue S3 ResourceApi");
  needs(!H::actualDxvkModuleOwnsHostDevice(
            nullptr,GetModuleHandleW(L"kernel32.dll")),
        "module exports without an actual D3D9 COM dispatch never bind");
  needs(!unattached.proveOldEpochDrained(key.deviceEpoch+1) &&
        !unattached.quiescent(),
        "null Host device cannot assert that private S3 pendingDrops drained");
  M::Negotiated agreement{ldb_m100::Abi,0,
      ldb_m100::SupportedCapabilities,ldb_m100::SupportedCapabilities,
      ldb_m100::SupportedCapabilities,M::CanonicalM100V1Fingerprint,
      true,true,true};
  needs(!H::installRealS3OriginalSession(
      session,unattached,key,42,0,0,nullptr,
      GetModuleHandleW(L"kernel32.dll"),agreement,true),
      "wrong/absent actual Host COM always denies binding");
  needs(!session.ready() && !ldb_m105_host_runtime::active().load(),
      "no Host endpoint activated on null real S3 device");

  O::OriginalOrderedWitness witness{};
  needs(witness.arm(key,42,0,0,true),"original UID witness exact original start");
  O::Hint hint{};
  needs(O::create(42,0xf0000001u,Kind::VertexBuffer,
                  O::Event::Create,7,0,hint),"original Create source hint");
  needs(witness.observe(key,7,0xf0000001u,Kind::VertexBuffer,
                        O::Event::Create,&hint,sizeof(hint)),
        "verified original Host same FIFO exact UID+ordinal");
  S::VerifiedDeviceRegistry verified(S::fromM105(key),{add,release},3);
  S::M105VerifiedBinding binding{};
  binding.identity=key;binding.verified=&verified;
  binding.staticVerifier=&check;
  binding.originalUid=&O::OriginalOrderedWitness::verify;
  binding.uidContext=&witness;
  const auto api=S::m105VerifiedResourceApi(&binding);
  Fake good{};
  const ldb_m100::ResourceToken token{
     1,1,key.deviceEpoch,uint16_t(Kind::VertexBuffer),0};
  needs(api.verifyOriginalUid(api.context,key,0,7),
        "S3 checked UID from exact original witness");
  needs(!api.verifyOriginalUid(api.context,key,1,7) &&
        !api.verifyOriginalUid(api.context,key,0,8),
        "S3 refuses guessed/non-matching UID or ordinal");
  needs(api.onRegister(api.context,key,token,&good),
        "real S3 verified registry register actual Host-local slot");
  needs(good.references==2,"real registry acquired one reference");
  M::PinnedResource pin{};
  needs(api.resolveAndPin(api.context,key,token,&pin) &&
        pin.hostLocalObject==&good && !binding.quiescent(),
        "real S3 pin/Host record works under original UID witness");
  needs(api.onRetire(api.context,key,token),
        "real verified S3 retire holds checked COM until pin releases");
  needs(verified.reset(S::fromM105(key),
        {key.sessionNonce,key.streamId,key.deviceEpoch+1,key.hostDeviceId})
        ==S::Status::Busy,"S3 Reset refuses retained COM pin");
  api.releasePin(api.context,key,&pin);
  needs(binding.quiescent() && good.references==1,
        "real S3 COM Pin fully released and old reference quiescent");
  needs(verified.reset(S::fromM105(key),
        {key.sessionNonce,key.streamId,key.deviceEpoch+1,key.hostDeviceId})
        ==S::Status::Ok,"S3 reset honors final COM release before new epoch");
  // Optional genuine Windows D3D9 device exercise. The GitHub CI VM may
  // lack a graphics adapter; if so do NOT claim a positive COM test. The
  // deterministic registry/UID/Pin above remains mandatory everywhere.
  IDirect3D9* runtime=Direct3DCreate9(D3D_SDK_VERSION);
  HWND wnd=CreateWindowExW(0,L"STATIC",L"M105S3COM",
         WS_OVERLAPPEDWINDOW,0,0,64,64,nullptr,nullptr,
         GetModuleHandleW(nullptr),nullptr);
  bool nativeD3D9Positive=false;
  if(runtime && wnd) {
    D3DPRESENT_PARAMETERS pp{};
    pp.Windowed=TRUE;pp.SwapEffect=D3DSWAPEFFECT_DISCARD;
    pp.BackBufferWidth=64;pp.BackBufferHeight=64;pp.hDeviceWindow=wnd;
    IDirect3DDevice9* native=nullptr;
    const HRESULT result=runtime->CreateDevice(
       D3DADAPTER_DEFAULT,D3DDEVTYPE_HAL,wnd,
       D3DCREATE_SOFTWARE_VERTEXPROCESSING,&pp,&native);
    if(SUCCEEDED(result) && native) {
      HMODULE realD3DModule=nullptr;
      const void* const* const vt=
           *reinterpret_cast<const void* const* const*>(native);
      needs(vt && vt[0] && GetModuleHandleExW(
          GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
          GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT,
          reinterpret_cast<LPCWSTR>(vt[0]),&realD3DModule)!=FALSE,
          "real Host D3D9 canonical dispatch module resolves");
      needs(H::actualDxvkModuleOwnsHostDevice(native,realD3DModule) &&
           !H::actualDxvkModuleOwnsHostDevice(
              native,GetModuleHandleW(L"kernel32.dll")),
           "exact D3D9 dispatch owner must match requested module");
      // A real Windows D3D9 COM object is NOT DXVK261 UID-V2. The
      // actual Host acceptance path must reject this physically usable
      // device while leaving the original queue/legacy API untouched.
      ldb_m105_create_device::OriginalOffer candidate{};
      needs(ldb_m105_create_device::makeOffer(
         42,8,0,0x778899,1,2,true,candidate),
         "original Source contract from exact old Command");
      ldb_m105_create_device::OriginalAccept rejected{};
      ldb_m105_create_device::OriginalHostCreateDeviceOwner<
          TestOriginalBridge> gate{};
      needs(!gate.receiveOriginalOffer(
          candidate,8,42,native,rejected) &&
          !gate.installed() &&
          !ldb_m105_host_runtime::active().load(std::memory_order_acquire),
          "real system D3D9 COM without official DXVK261 V2 always legacy");
      const auto sourceUnknown=
         ldb_m105_p0_owner_present::deviceOnOriginalReader<TestOriginalBridge>(
           native,wnd);
      needs(!sourceUnknown.presentBelongsToAuthenticatedSession &&
            !sourceUnknown.deviceSupplied,
            "original Host off mode cannot attribute real unrelated D3D9 Device");
      needs(!gate.sampledOriginalPresentDeviceOnReader(native),
            "genuine native D3D9 COM without accepted M105 session remains unattributed");
      IDirect3DVertexBuffer9* realVB=nullptr;
      needs(SUCCEEDED(native->CreateVertexBuffer(
          96,0,D3DFVF_XYZ,D3DPOOL_MANAGED,&realVB,nullptr)) && realVB,
          "real native x64 Host COM vertex buffer exists");
      {
        H::OriginalD3D9S3Device real(key,native);
        needs(real.isFor(key,native) &&
              real.bindOriginalWitness(
                session.originalWitnessForS3Binding(),key,native),
              "real D3D9 Host + same original session witness");
        auto actual=real.actualVerifiedApi();
        needs(actual.context!=nullptr,
              "true S3 ResourceApi attached to original host owner");
        const ldb_m100::ResourceToken nativeToken{
           1,1,key.deviceEpoch,uint16_t(Kind::VertexBuffer),0};
        needs(actual.onRegister(actual.context,key,nativeToken,realVB),
              "real Win64 VB canonical COM QueryInterface/GetDevice verified");
        M::PinnedResource realPin{};
        needs(actual.resolveAndPin(actual.context,key,nativeToken,&realPin) &&
              realPin.hostLocalObject==realVB,
              "real S3 registry resolves genuine COM VB with pin cookie");
        needs(!real.proveOldEpochDrained(key.deviceEpoch+1),
              "real S3 epoch transition refuses live COM Pin or slot");
        needs(actual.onRetire(actual.context,key,nativeToken),
              "real original Host S3 retirement of COM");
        needs(!real.proveOldEpochDrained(key.deviceEpoch+1),
              "S3 refuses Reset while last receiver pin owns COM");
        actual.releasePin(actual.context,key,&realPin);
        needs(real.proveOldEpochDrained(key.deviceEpoch+1) &&
              real.quiescent(),
              "real COM Release fully returned before trusted epoch barrier");
      }
      realVB->Release();
      native->Release();
      nativeD3D9Positive=true;
    } else if(native) native->Release();
  }
  if(runtime)runtime->Release();
  if(wnd)DestroyWindow(wnd);
  if(nativeD3D9Positive)
    std::puts("M105_ORIGINAL_HOST_REAL_WIN_D3D9_S3_COM_PASS"
              " qinterface=1 canonical_owner=1 pin=1 epoch_drain=1");
  else
    std::puts("M105_ORIGINAL_HOST_REAL_WIN_D3D9_COM_UNAVAILABLE_NOT_POSITIVE");
  std::puts("S1_M105_P0_ORIGINAL_READER_PRESENT_GATE_SOURCE_PASS"
            " uninstalled_unknown=1 wrong_thread_unknown=1"
            " non_dxvk_device_unknown=1 no_com_getter_when_unknown=1 no_game_pixels=1");
  std::puts("M105_ORIGINAL_HOST_REAL_S3_SOURCE_LINK_PASS"
            " verified_registry=1 original_uid=1 pin_release=1"
            " reset_busy=1 s3_pending_drop_gate=1"
            " com_module_owner_gate=1 fail_closed_com=1 no_game_bind=1");
  return 0;
 }catch(const std::exception& e) {
   std::fprintf(stderr,"M105_ORIGINAL_HOST_REAL_S3_SOURCE_LINK_FAIL %s\n",e.what());
   return 1;
 }
}
