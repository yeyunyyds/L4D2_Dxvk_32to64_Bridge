// SPDX-License-Identifier: MIT
// M105 private x64-DXVK receiver v2: original PSCS UID authorization oracle.
// Pointer-bearing LOCAL ABI only. M100 304B wire/80B header remain untouched.
#pragma once
#include "m103_dxvk_receiver.h"
#include <cstdint>
namespace ldb_m105uid {
constexpr uint32_t NativeAbi=2u;
constexpr uint32_t Fingerprint=0x3530314du; // M105 private receiver v2
constexpr uint32_t RequiredCapabilities=ldb_m100::SupportedCapabilities;
using VerifyOriginalUid=bool (__cdecl *)(void* originalOrderedSource,
                                          uint64_t originalOrdinal,uint32_t uid);
// The original S3/COM x64-only adapter is embedded, not serialized.
struct RegistryV2 {
  uint32_t size=sizeof(RegistryV2);
  uint32_t abi=NativeAbi;
  uint32_t reserved=0;
  uint32_t capabilities=RequiredCapabilities;
  ldb_s1m103::Registry resources{};
  void* orderedUidContext=nullptr;
  VerifyOriginalUid verifyOriginalUid=nullptr;
};
using SubmitV2=ldb_m100::Delivery (__cdecl *)(
  IDirect3DDevice9*,const uint8_t*,uint32_t,
  const ldb_m100::BlockHeader*,uint32_t,uint32_t,
  const RegistryV2*,ldb_s1m103::RecordResult*,uint32_t,uint32_t*);
struct ReceiverV2 {
  uint32_t size=sizeof(ReceiverV2);
  uint32_t abi=NativeAbi;
  uint32_t fingerprint=Fingerprint;
  uint32_t reserved=0;
  uint32_t requiredCapabilities=RequiredCapabilities;
  uint32_t maxRecords=ldb_m100::MaxRecords;
  SubmitV2 submit=nullptr;
};
using QueryV2=const ReceiverV2* (__cdecl *)(uint32_t,uint32_t);
inline bool compatible(const ReceiverV2* r) {
  return r && r->size==sizeof(ReceiverV2) && r->abi==NativeAbi &&
    r->fingerprint==Fingerprint && !r->reserved &&
    r->requiredCapabilities==RequiredCapabilities &&
    r->maxRecords==ldb_m100::MaxRecords && r->submit;
}
inline bool valid(const RegistryV2* r) {
  return r && r->size==sizeof(RegistryV2) && r->abi==NativeAbi &&
    !r->reserved && r->capabilities==RequiredCapabilities &&
    r->verifyOriginalUid && r->orderedUidContext &&
    r->resources.size==sizeof(ldb_s1m103::Registry) &&
    r->resources.reserved==0 && r->resources.resolvePin &&
    r->resources.releasePin;
}
static_assert(sizeof(RegistryV2)==64,"M105 private x64 UID registry ABI");
static_assert(sizeof(ReceiverV2)==32,"M105 private x64 UID query ABI");
} // namespace ldb_m105uid
