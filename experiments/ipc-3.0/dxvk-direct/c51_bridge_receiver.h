// SPDX-License-Identifier: MIT
// C51: same-process x64 Host->DXVK resource snapshot + Native State/Draw.
// ResourceRef pointers MUST NEVER be transmitted through x86 IPC: they are
// resolved from Host-owned maps AFTER receiving the original resource IDs.
#pragma once
#include "c50_bridge_receiver.h"
namespace ldb_c51 {
using ldb_c50::Record;
using ldb_c50::PerRecordResult;
using ldb_c50::Status;
constexpr uint32_t Abi=3;
constexpr uint32_t Fingerprint=0xC5106963u;
constexpr uint16_t StreamSource=148;
constexpr uint16_t Indices=152;
constexpr uint16_t VertexShader=140;
constexpr uint16_t PixelShader=155;
constexpr uint32_t MaxRecords=ldb_c50::MaxRecords;
constexpr uint32_t MaxRefs=128;
enum Kind:uint32_t {VertexBuffer=1,IndexBuffer=2,VertexProgram=3,PixelProgram=4};
struct ResourceRef {
  uint32_t id; // Original x86 resource handle, nonzero
  uint32_t kind;
  IUnknown* hostLocal; // x64 only; caller keeps alive for duration of submit
};
using SubmitV3=Status (__cdecl *)(IDirect3DDevice9*,uint32_t,
    const uint8_t*,uint32_t,uint32_t,
    const ResourceRef*,uint32_t,
    PerRecordResult*,uint32_t,uint32_t*);
struct ReceiverV3 {
  uint32_t size,abi,fingerprint,reserved;
  uint16_t render,sampler,draw,drawIndexed;
  uint16_t stream,indices,vs,ps;
  uint32_t maxRecords,maxRefs;
  SubmitV3 submit;
};
using QueryV3=const ReceiverV3* (__cdecl *)(uint32_t,uint32_t);
inline bool compatible(const ReceiverV3* r) {
  return r && r->size==sizeof(ReceiverV3) && r->abi==Abi &&
   r->fingerprint==Fingerprint && r->reserved==0 &&
   r->render==ldb_c50::RenderState &&
   r->sampler==ldb_c50::SamplerState &&
   r->draw==ldb_c50::DrawPrimitive &&
   r->drawIndexed==ldb_c50::DrawIndexedPrimitive &&
   r->stream==StreamSource && r->indices==Indices &&
   r->vs==VertexShader && r->ps==PixelShader &&
   r->maxRecords==MaxRecords && r->maxRefs==MaxRefs && r->submit;
}
inline uint32_t words(uint16_t opcode) {
  switch(opcode) {
  case StreamSource:return 4;
  case Indices:case VertexShader:case PixelShader:return 1;
  default:return ldb_c50::words(opcode);
  }
}
inline uint32_t resourceKind(uint16_t opcode) {
  switch(opcode) {
  case StreamSource:return VertexBuffer;
  case Indices:return IndexBuffer;
  case VertexShader:return VertexProgram;
  case PixelShader:return PixelProgram;
  default:return 0;
  }
}
inline uint32_t resourceId(uint16_t opcode,const uint32_t* payload) {
  return opcode==StreamSource?payload[1]:payload[0];
}
static_assert(sizeof(ResourceRef)==16,"C51 x64 ResourceRef ABI drift");
static_assert(sizeof(Record)==16,"C51 Native record ABI drift");
} // namespace ldb_c51
