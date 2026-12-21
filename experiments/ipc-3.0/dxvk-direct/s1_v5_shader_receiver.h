// SPDX-License-Identifier: MIT
// S1 research-only ABI v5: direct float4 shader constants + v4 texture Draw.
// VERSIONED: never upgrade C51/v3 or C61/v4 entrypoint in place.
// x64 ResourceRef.hostLocal pointers are NEVER serialized over x86 IPC.
#pragma once
#include "c61_bridge_receiver_contract.h"
#include <cstring>
namespace ldb_s1v5 {
using ldb_c61::Record;
using ldb_c61::PerRecordResult;
using ldb_c61::Status;
using ldb_c61::ResourceRef;
using ldb_c61::Texture;
using ldb_c61::TextureKind;
using ldb_c61::StreamSource;
using ldb_c61::Indices;
using ldb_c61::VertexShader;
using ldb_c61::PixelShader;
using ldb_c61::VertexBuffer;
using ldb_c61::IndexBuffer;
using ldb_c61::VertexProgram;
using ldb_c61::PixelProgram;
constexpr uint32_t Abi=5;
constexpr uint32_t Fingerprint=0x51515635u;
constexpr uint16_t VertexConstF=142; // Public pinned Bridge SetVertexShaderConstantF.
constexpr uint16_t PixelConstF=157;  // Public pinned Bridge SetPixelShaderConstantF.
constexpr uint32_t MaxRecords=ldb_c61::MaxRecords;
constexpr uint32_t MaxRefs=ldb_c61::MaxRefs;
constexpr uint32_t MaxConstVec=14; // 8 + 14*16 <= 256 native bytes.
using SubmitV5=Status (__cdecl *)(IDirect3DDevice9*,uint32_t,
  const uint8_t*,uint32_t,uint32_t,
  const ResourceRef*,uint32_t,
  PerRecordResult*,uint32_t,uint32_t*);
struct ReceiverV5 {
  uint32_t size,abi,fingerprint,reserved;
  uint16_t render,sampler,draw,drawIndexed;
  uint16_t stream,indices,vs,ps,texture,vertexConstF,pixelConstF,reservedOpcode;
  uint32_t maxRecords,maxRefs;
  SubmitV5 submit;
};
using QueryV5=const ReceiverV5* (__cdecl *)(uint32_t,uint32_t);
inline bool compatible(const ReceiverV5* r) {
  return r && r->size==sizeof(ReceiverV5) && r->abi==Abi &&
    r->fingerprint==Fingerprint && r->reserved==0 &&
    r->render==ldb_c50::RenderState &&
    r->sampler==ldb_c50::SamplerState &&
    r->draw==ldb_c50::DrawPrimitive &&
    r->drawIndexed==ldb_c50::DrawIndexedPrimitive &&
    r->stream==StreamSource && r->indices==Indices &&
    r->vs==VertexShader && r->ps==PixelShader &&
    r->texture==Texture && r->vertexConstF==VertexConstF &&
    r->pixelConstF==PixelConstF && r->reservedOpcode==0 &&
    r->maxRecords==MaxRecords && r->maxRefs==MaxRefs && r->submit;
}
inline bool isConst(uint16_t op) {
  return op==VertexConstF || op==PixelConstF;
}
// Validate the EXACT native F register-record layout:
// {StartRegister:u32, Vector4Count:u32, 4*Count little-endian f32s}.
// No unbounded allocations, no pointer payloads, no integer wraparound.
inline bool payloadValid(uint16_t opcode,const uint8_t* raw,uint32_t length) {
  if(!raw || !length || length>ldb_c50::MaxRecordBytes || length%4)
    return false;
  if(!isConst(opcode))
    return ldb_c61::words(opcode) &&
      length==4*ldb_c61::words(opcode);
  if(length<24)
    return false;
  uint32_t start=0, count=0;
  std::memcpy(&start,raw,4);
  std::memcpy(&count,raw+4,4);
  if(count==0 || count>MaxConstVec || length!=8+16*count)
    return false;
  // Conservative Direct3D9 Shader Model 3.0 caps; DXVK retains final
  // per-record validity checks and HRESULT handling.
  const uint32_t limit=opcode==VertexConstF ? 256u:224u;
  return start<=limit && count<=limit-start;
}
inline uint32_t resourceKind(uint16_t op) {
  return ldb_c61::resourceKind(op);
}
inline uint32_t resourceId(uint16_t op,const uint32_t* data) {
  return ldb_c61::resourceId(op,data);
}
static_assert(Abi!=ldb_c61::Abi && Abi!=ldb_c51::Abi,
              "S1 v5 must be independently negotiated");
static_assert(Fingerprint!=ldb_c61::Fingerprint &&
              Fingerprint!=ldb_c51::Fingerprint,"S1 protocol collision");
static_assert(VertexConstF==ldb_c50::RenderState+37,
              "S1 pinned Bridge VS constants opcode drift");
static_assert(PixelConstF==ldb_c50::RenderState+52,
              "S1 pinned Bridge PS constants opcode drift");
static_assert(8+16*MaxConstVec<=ldb_c50::MaxRecordBytes,"S1 payload over bound");
static_assert(sizeof(Record)==16 && sizeof(ResourceRef)==16,"S1 x64 ABI drift");
} // namespace ldb_s1v5
