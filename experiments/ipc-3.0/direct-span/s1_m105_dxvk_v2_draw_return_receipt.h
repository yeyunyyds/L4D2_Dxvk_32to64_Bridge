// SPDX-License-Identifier: MIT
// S1 independent M105 ORIGINAL UID-authorized V2 DXVK-side Draw RESULT receipt.
// x64 in-process same-thread diagnostic only. M100 / ReceiverV2 ABI unchanged.
// D3D_OK means CPU-side D3D9 DrawIndexedPrimitive returned D3D_OK;
// it NEVER proves submitted GPU work completed or a displayed pixel changed.
#pragma once
#include <cstdint>
#include <limits>
namespace ldb_s1_m105_draw_return {
constexpr uint32_t Abi=1u;
constexpr uint32_t Fingerprint=0x31523153u; // S1R1, local DXVK x64 ABI
struct Snapshot {
  uint32_t size=sizeof(Snapshot);
  uint32_t abi=Abi;
  uint32_t fingerprint=Fingerprint;
  uint32_t overflow=0;
  uint64_t registryAdmittedV2SubmitCalls=0;
  uint64_t v2DrawCallsReturned=0;
  uint64_t v2DrawD3DOk=0;
  uint64_t v2DrawOtherResult=0;
  uint64_t v2DrawDeviceLost=0;
  uint64_t lastVerifiedOriginalOrdinal=0;
  uint32_t lastVerifiedOriginalUid=0;
  uint32_t lastReturnedHresult=0;
};
static_assert(sizeof(Snapshot)==72,"S1 private local x64 DXVK snapshot size drift");
// Counters are owned by the exact native thread performing synchronous
// Host64 -> official DXVK261 UID V2 submit AND reading the export.
// No locks, global cross-device totals, transient COM pointers or allocations.
struct ThreadCounter {
  Snapshot value{};
  void advance(uint64_t& item) noexcept {
    if(item==std::numeric_limits<uint64_t>::max())value.overflow=1;
    else ++item;
  }
  void onRegistryAdmittedV2Submit() noexcept {
    advance(value.registryAdmittedV2SubmitCalls);
  }
  void onVerifiedDrawReturned(uint64_t ordinal,uint32_t uid,
                             uint32_t hr,uint32_t d3dOk,
                             uint32_t deviceLost) noexcept {
    advance(value.v2DrawCallsReturned);
    if(hr==d3dOk)advance(value.v2DrawD3DOk);
    else advance(value.v2DrawOtherResult);
    if(hr==deviceLost)advance(value.v2DrawDeviceLost);
    value.lastVerifiedOriginalOrdinal=ordinal;
    value.lastVerifiedOriginalUid=uid;
    value.lastReturnedHresult=hr;
  }
  bool read(uint32_t abi,uint32_t fingerprint,Snapshot* target,
            uint32_t bytes) const noexcept {
    if(!target||bytes!=sizeof(Snapshot)||
       abi!=Abi||fingerprint!=Fingerprint||value.overflow)return false;
    *target=value;return true;
  }
};
#if defined(_WIN32)
using ReadThread=bool (__cdecl *)(uint32_t,uint32_t,Snapshot*,uint32_t);
#else
using ReadThread=bool (*)(uint32_t,uint32_t,Snapshot*,uint32_t);
#endif
} // namespace ldb_s1_m105_draw_return
