// SPDX-License-Identifier: MIT
// C61 experimental future ABI v4 CONTRACT ONLY; do not install or enable.
// Preserves the proven ABI v3 export unchanged. Texture binder uses original
// x86 resource ID and Host-resolved x64 COM pointer, NEVER cross-process ptr.
#pragma once
#include "c51_bridge_receiver.h"

namespace ldb_c61 {
using ldb_c51::Record;
using ldb_c51::PerRecordResult;
using ldb_c51::Status;
using ldb_c51::ResourceRef;
using ldb_c51::VertexBuffer;
using ldb_c51::IndexBuffer;
using ldb_c51::VertexProgram;
using ldb_c51::PixelProgram;
using ldb_c51::StreamSource;
using ldb_c51::Indices;
using ldb_c51::VertexShader;
using ldb_c51::PixelShader;
constexpr uint32_t Abi=4;
constexpr uint32_t Fingerprint=0xC6106963u;
constexpr uint16_t Texture=113; // Public pinned Bridge SetTexture opcode.
constexpr uint32_t TextureKind=5; // First new typed kind after C51 PixelProgram.
constexpr uint32_t MaxRecords=ldb_c51::MaxRecords;
constexpr uint32_t MaxRefs=ldb_c51::MaxRefs;

// Same argument widths and calling convention as v3: upgrade ONLY through
// this separately negotiated entrypoint, never by replacing the v3 export.
using SubmitV4=Status (__cdecl *)(IDirect3DDevice9*,uint32_t,
    const uint8_t*,uint32_t,uint32_t,
    const ResourceRef*,uint32_t,
    PerRecordResult*,uint32_t,uint32_t*);

struct ReceiverV4 {
  uint32_t size,abi,fingerprint,reserved;
  uint16_t render,sampler,draw,drawIndexed;
  uint16_t stream,indices,vs,ps,texture,reservedOpcode;
  uint32_t maxRecords,maxRefs;
  SubmitV4 submit;
};
using QueryV4=const ReceiverV4* (__cdecl *)(uint32_t,uint32_t);

inline bool compatible(const ReceiverV4* r) {
  return r && r->size==sizeof(ReceiverV4) && r->abi==Abi &&
    r->fingerprint==Fingerprint && r->reserved==0 &&
    r->render==ldb_c50::RenderState &&
    r->sampler==ldb_c50::SamplerState &&
    r->draw==ldb_c50::DrawPrimitive &&
    r->drawIndexed==ldb_c50::DrawIndexedPrimitive &&
    r->stream==ldb_c51::StreamSource &&
    r->indices==ldb_c51::Indices &&
    r->vs==ldb_c51::VertexShader &&
    r->ps==ldb_c51::PixelShader &&
    r->texture==Texture && r->reservedOpcode==0 &&
    r->maxRecords==MaxRecords && r->maxRefs==MaxRefs && r->submit;
}
inline uint32_t words(uint16_t op) {
  return op==Texture?2:ldb_c51::words(op);
}
inline uint32_t resourceKind(uint16_t op) {
  return op==Texture?TextureKind:ldb_c51::resourceKind(op);
}
inline uint32_t resourceId(uint16_t op,const uint32_t* body) {
  // SetTexture(Stage, ResourceId) and SetStreamSource(Stream, ResourceId,...)
  return op==Texture?body[1]:ldb_c51::resourceId(op,body);
}
static_assert(Abi!=ldb_c51::Abi,"C61 must NOT reuse the v3 ABI number");
static_assert(Fingerprint!=ldb_c51::Fingerprint,"C61 v3 fingerprint conflict");
static_assert(TextureKind!=ldb_c51::PixelProgram,"C61 typed kind collides");
static_assert(Texture==ldb_c45::SetRenderState+8,"Public Bridge SetTexture ABI opcode drift");
static_assert(sizeof(ResourceRef)==16,"C61 x64 ResourceRef wire/ABI drift");
static_assert(sizeof(Record)==16,"C61 Native Record layout drift");
}
