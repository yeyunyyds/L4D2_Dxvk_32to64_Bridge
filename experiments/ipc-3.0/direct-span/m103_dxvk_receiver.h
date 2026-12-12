// SPDX-License-Identifier: MIT
// S1 M103: native x64 DXVK-only receiver/registry adapter. M100 wire unchanged.
// No x86 pointer crosses PSCS; registry returns x64 COM pins for this call only.
#pragma once
#include "m100_contract.h"
#include <cstdint>
#include <d3d9.h>
namespace ldb_s1m103 {
constexpr uint32_t NativeAbi = 1u;
constexpr uint32_t Fingerprint = 0x3133304du; // separate DLL-local M103 ABI
// A successful ResolvePin returns ONE strong IUnknown ref. The S3 registry
// validates the slot, generation, epoch, device and kind BEFORE yielding it.
// The callback is x64 in-process; never serialize its address into M100.
using ResolvePin = bool (__cdecl *)(void*, const ldb_m100::ResourceToken*,
                                    IDirect3DDevice9*, IUnknown**);
using ReleasePin = void (__cdecl *)(void*, IUnknown*);
struct Registry {
  uint32_t size;
  uint32_t reserved;
  void* context;
  ResolvePin resolvePin;
  ReleasePin releasePin;
};
struct RecordResult {
  uint32_t uid;
  uint32_t hresult;
};
// submit is synchronous: borrowed bytes and all pinned COM objects must
// remain live until this function returns. GPU scheduling may outlive it;
// the DXVK device owns any successfully rebound D3D9 resources.
using Submit = ldb_m100::Delivery (__cdecl *)(
  IDirect3DDevice9*, const uint8_t*, uint32_t,
  const ldb_m100::BlockHeader*, uint32_t, uint32_t,
  const Registry*, RecordResult*, uint32_t, uint32_t*);
struct Receiver {
  uint32_t size;
  uint32_t abi;
  uint32_t fingerprint;
  uint32_t reserved;
  uint32_t maxRecords;
  uint32_t maxTempDescriptors;
  Submit submit;
};
using Query = const Receiver* (__cdecl *)(uint32_t,uint32_t);
inline bool compatible(const Receiver* p) {
  return p && p->size==sizeof(Receiver) && p->abi==NativeAbi &&
    p->fingerprint==Fingerprint && p->reserved==0 &&
    p->maxRecords==ldb_m100::MaxRecords &&
    p->maxTempDescriptors==ldb_m100::MaxRecords && p->submit;
}
static_assert(sizeof(RecordResult)==8,"native record output ABI");
static_assert(sizeof(Registry)==32,"x64-only registry adapter ABI");
static_assert(sizeof(Receiver)==32,"x64-only native receiver ABI");
} // namespace ldb_s1m103
