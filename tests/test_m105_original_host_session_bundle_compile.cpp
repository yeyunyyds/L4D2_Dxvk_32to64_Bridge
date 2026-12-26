// SPDX-License-Identifier: MIT
// Native x64 real Host session bundle compile/link. No game COM device,
// official DXVK module, or trusted IPC handshake exists in this test.
// Production is strictly default OFF; refusing fake module is required.
#include <cstdint>
namespace Commands {
  enum D3D9Command:uint16_t {Bridge_Response=0x100};
}
#include "../experiments/ipc-3.0/direct-span/m105_original_host_session_bundle.h"
#include <cstdio>
struct StubOriginalDeviceBridge {
  struct Command {
    Command(Commands::D3D9Command,uint32_t) {}
    void send_data(uint32_t) {}
    void send_data(uint32_t,const void*) {}
  };
  static bool healthy() {return true;}
};
struct FakeS3 {
  static bool create(void*,const ldb_m105::DeviceKey&,
                     const ldb_m100::ResourceToken&,void*) {return false;}
  static bool retire(void*,const ldb_m105::DeviceKey&,
                     const ldb_m100::ResourceToken&) {return false;}
  static bool pin(void*,const ldb_m105::DeviceKey&,
                  const ldb_m100::ResourceToken&,
                  ldb_m105::PinnedResource*) {return false;}
  static void release(void*,const ldb_m105::DeviceKey&,
                      ldb_m105::PinnedResource*) {}
  static bool uid(void*,const ldb_m105::DeviceKey&,
                  uint64_t,uint32_t) {return false;}
};
int main(){
  using namespace ldb_m105;
  using namespace ldb_m105_host_session;
  OriginalHostSession<StubOriginalDeviceBridge> session{};
  if(session.ready() ||
     ldb_m105_host_runtime::active().load(std::memory_order_acquire))
    return 1;
  const DeviceKey d{0xa1a2a3a4a5a6a7a8ULL,1,2,0x54321};
  Negotiated n{ldb_m100::Abi,0,ldb_m100::SupportedCapabilities,
     ldb_m100::SupportedCapabilities,ldb_m100::SupportedCapabilities,
     CanonicalM100V1Fingerprint,true,true,true};
  int state=1;
  ResourceApi api{&state,&FakeS3::create,&FakeS3::retire,
     &FakeS3::pin,&FakeS3::release,&FakeS3::uid};
  auto* pretendD3D=reinterpret_cast<IDirect3DDevice9*>(uintptr_t(1));
  const auto wrongDll=GetModuleHandleW(L"kernel32.dll");
  if(!wrongDll)return 2;
  if(session.installAfterAuthenticatedOriginalHandshake(
         d,42,0,0,pretendD3D,wrongDll,api,n,false) || session.ready())
    return 3; // no original Client/Host handshake
  if(session.installAfterAuthenticatedOriginalHandshake(
         d,42,0,0,nullptr,wrongDll,api,n,true) || session.ready())
    return 4; // genuine Host device is mandatory
  if(session.installAfterAuthenticatedOriginalHandshake(
         d,42,0,0,pretendD3D,wrongDll,api,n,true) || session.ready())
    return 5; // wrong DLL has no official DXVK261 V2 export
  // Even three user-provided "drained" booleans do NOT constitute a
  // genuine original Host endpoint/UID/ingress/ledger proof. In particular,
  // S3 cannot mutate its registry to the next epoch before this preflight.
  if(session.canRevokeHostRegistrationsAtOriginalReset(true,true) ||
     session.revokeOriginalHostRegistrations(true,true)!=
         OriginalHostSession<StubOriginalDeviceBridge>::ResetRevocation::Denied)
    return 8;
  if(session.canDetachAfterOriginalQueueDrained(true,true,true) ||
     session.canDetachAfterOriginalQueueDrained(false,true,true) ||
     session.canDetachAfterOriginalQueueDrained(true,false,true) ||
     session.canDetachAfterOriginalQueueDrained(true,true,false))
    return 6;
  if(ldb_m105_host_runtime::active().load(std::memory_order_acquire) ||
     session.detachAfterOriginalQueueDrained(true,true,true))
    return 7;
  std::puts("M105_HOST_ORIGINAL_SESSION_BUNDLE_FAIL_CLOSED_PASS handshake=required dxvk_v2=required no_endpoint=1");
  return 0;
}
