// SPDX-License-Identifier: MIT
// CPU-only original UID V2 return telemetry contract (no Vulkan/COM/game).
#include "../../experiments/ipc-3.0/direct-span/s1_m105_dxvk_v2_draw_return_receipt.h"
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <limits>
using namespace ldb_s1_m105_draw_return;
static void require(bool ok,const char* name) {
  if(!ok){std::fprintf(stderr,"S1 M105 DRAW RETURN RECEIPT FAIL %s\n",name);std::abort();}
}
int main(){
 { // absent V2: no phantom increment
   ThreadCounter t{};
   Snapshot s{};
   require(t.read(Abi,Fingerprint,&s,sizeof(s)) &&
           s.size==72 && s.abi==Abi && s.fingerprint==Fingerprint &&
           s.registryAdmittedV2SubmitCalls==0 &&
           s.v2DrawCallsReturned==0 && s.v2DrawD3DOk==0 &&
           s.lastVerifiedOriginalUid==0,
           "initial no accepted or fake draw");
 }
 {
   ThreadCounter t{};
   Snapshot s{};
   const auto old=s;
   require(!t.read(Abi+1,Fingerprint,&s,sizeof(s)) &&
           !t.read(Abi,Fingerprint+1,&s,sizeof(s)) &&
           !t.read(Abi,Fingerprint,&s,sizeof(s)-1) &&
           !t.read(Abi,Fingerprint,nullptr,sizeof(s)) &&
           s.v2DrawCallsReturned==old.v2DrawCallsReturned,
           "wrong ABI fingerprint size/null must fail without writing");
 }
 { // Valid registry is NOT enough for real original UID / Draw success.
   ThreadCounter t{};
   t.onRegistryAdmittedV2Submit();
   Snapshot s{};
   require(t.read(Abi,Fingerprint,&s,sizeof(s)) &&
           s.registryAdmittedV2SubmitCalls==1 &&
           s.v2DrawCallsReturned==0 && s.v2DrawD3DOk==0,
           "registry admission not falsely counted as executed Draw");
 }
 {
   ThreadCounter t{};
   constexpr uint32_t D3D_OK_LOCAL=0;
   constexpr uint32_t LOST=0x88760868u;
   t.onRegistryAdmittedV2Submit();
   t.onVerifiedDrawReturned(1005,505,D3D_OK_LOCAL,D3D_OK_LOCAL,LOST);
   Snapshot s{};
   require(t.read(Abi,Fingerprint,&s,sizeof(s)) &&
           s.v2DrawCallsReturned==1 && s.v2DrawD3DOk==1 &&
           s.v2DrawOtherResult==0 && s.v2DrawDeviceLost==0 &&
           s.lastVerifiedOriginalOrdinal==1005 &&
           s.lastVerifiedOriginalUid==505 && s.lastReturnedHresult==0,
           "same-thread actual D3D9 S_OK return snapshot");
   t.onVerifiedDrawReturned(1006,506,LOST,D3D_OK_LOCAL,LOST);
   require(t.read(Abi,Fingerprint,&s,sizeof(s)) &&
           s.v2DrawCallsReturned==2 && s.v2DrawD3DOk==1 &&
           s.v2DrawOtherResult==1 && s.v2DrawDeviceLost==1 &&
           s.lastVerifiedOriginalOrdinal==1006 &&
           s.lastVerifiedOriginalUid==506 && s.lastReturnedHresult==LOST,
           "device lost is separate Draw failure after actual return");
   t.onVerifiedDrawReturned(1007,507,0x8876086Cu,D3D_OK_LOCAL,LOST);
   require(t.read(Abi,Fingerprint,&s,sizeof(s)) &&
           s.v2DrawCallsReturned==3 && s.v2DrawD3DOk==1 &&
           s.v2DrawOtherResult==2 && s.v2DrawDeviceLost==1 &&
           s.lastReturnedHresult==0x8876086Cu,
           "non-device-lost failure never counted as D3D_OK");
 }
 {
   ThreadCounter first{},second{};
   first.onRegistryAdmittedV2Submit();
   first.onVerifiedDrawReturned(2,9,0,0,7);
   Snapshot a{},c{};
   require(first.read(Abi,Fingerprint,&a,sizeof(a)) &&
           second.read(Abi,Fingerprint,&c,sizeof(c)) &&
           a.v2DrawD3DOk==1 && c.v2DrawD3DOk==0,
           "independent per-thread-owned object counters");
 }
 {
   ThreadCounter t{};
   t.value.v2DrawCallsReturned=std::numeric_limits<uint64_t>::max();
   t.onVerifiedDrawReturned(1,1,0,0,7);
   Snapshot s{};
   require(t.value.overflow==1 &&
           !t.read(Abi,Fingerprint,&s,sizeof(s)),
           "uint64 overflow refuses ambiguous delta proof");
 }
 std::puts("S1_M105_DXVK261_ORIGINAL_UID_V2_DRAW_RETURN_PORTABLE_NATIVE_PASS"
           " cases=6 real_dxvk=0 raster=0 game=0 pixels=0");
 return 0;
}
