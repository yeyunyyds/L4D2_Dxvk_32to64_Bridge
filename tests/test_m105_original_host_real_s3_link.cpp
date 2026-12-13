// SPDX-License-Identifier: MIT
// Actual PR67 m102_registry.cpp + M105 original Host session integration.
// Source-bound real registry/Pin/UID oracle; intentionally NOT a game device.
#include <initguid.h>
#include <atomic>
#include <cstdio>
#include <stdexcept>
namespace Commands {enum D3D9Command:uint16_t{Bridge_Response=0x100};}
#include "../experiments/ipc-3.0/direct-span/m105_original_s3_device_binding.h"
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
