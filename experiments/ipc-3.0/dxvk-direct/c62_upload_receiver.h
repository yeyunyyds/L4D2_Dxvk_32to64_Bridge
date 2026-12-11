// SPDX-License-Identifier: MIT
// C62 isolated x64 Host->DXVK upload ABI v5. NEVER send these pointer fields
// through the x86 IPC. Existing v3/v4 APIs remain completely unchanged.
#pragma once
#include "c51_bridge_receiver.h"
#include <cstddef>
#include <cstdint>
namespace ldb_c62 {
constexpr uint32_t Abi=5;
constexpr uint32_t Fingerprint=0xC6206963u;
constexpr uint32_t MaxUpdates=128;
constexpr uint32_t MaxSingleBytes=64u*1024u;
constexpr uint32_t MaxTotalBytes=1u*1024u*1024u;
using ldb_c51::Status;
enum Kind: uint32_t { VertexBuffer=1, IndexBuffer=2 };
struct Update {
  uint32_t id;                // original 32-bit resource ID, nonzero
  uint32_t kind;              // typed VB/IB; no speculative COM cast
  uint32_t offset;
  uint32_t length;            // exact copy length; 0 is not admitted
  uint32_t flags;             // D3DLOCK_DISCARD or NOOVERWRITE or 0
  IUnknown* hostLocal;        // Host x64 resource, never IPC payload
  const uint8_t* data;        // x64 Host-owned bytes alive until return
};
struct Result { uint32_t id; int32_t hresult; };
using Submit=Status(__cdecl*)(IDirect3DDevice9*,uint32_t,
    const Update*,uint32_t,Result*,uint32_t,uint32_t*);
struct Receiver {
  uint32_t size,abi,fingerprint,reserved;
  uint32_t maxUpdates,maxSingleBytes,maxTotalBytes;
  Submit submit;
};
using Query=const Receiver*(__cdecl*)(uint32_t,uint32_t);
inline bool compatible(const Receiver* r) {
  return r && r->size==sizeof(Receiver) && r->abi==Abi &&
         r->fingerprint==Fingerprint && !r->reserved &&
         r->maxUpdates==MaxUpdates && r->maxSingleBytes==MaxSingleBytes &&
         r->maxTotalBytes==MaxTotalBytes && r->submit;
}
static_assert(Abi!=ldb_c51::Abi,"C62 must never reuse v3 ABI");
static_assert(Fingerprint!=ldb_c51::Fingerprint,"C62 cannot reuse v3 ABI fingerprint");
static_assert(sizeof(Update)==40,"C62 x64 Host upload descriptor layout drift");
static_assert(sizeof(Result)==8,"C62 upload result layout drift");
}
