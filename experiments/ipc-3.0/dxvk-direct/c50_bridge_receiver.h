// SPDX-License-Identifier: MIT
// C50 experimental ABI v2: contiguous original Native PSCS record run.
// This interface is for a matched 64-bit DXVK build; never load into
// official DXVK, standard Bridge Host or mismatched process versions.
#pragma once
#include "c45_bridge_receiver.h"
namespace ldb_c50 {
using ldb_c45::Record;
using ldb_c45::PerRecordResult;
using ldb_c45::Status;
constexpr uint32_t Abi=2;
constexpr uint32_t ProtocolFingerprint=0xC5006963u;
constexpr uint16_t RenderState=ldb_c45::SetRenderState; // 105
constexpr uint16_t SamplerState=ldb_c45::SetSamplerState; // 117
constexpr uint16_t DrawPrimitive=129;
constexpr uint16_t DrawIndexedPrimitive=130;
constexpr uint32_t MaxRecords=ldb_c45::MaxRecords;
constexpr uint32_t MaxRecordBytes=ldb_c45::MaxRecordBytes;
using SubmitV2=ldb_c45::SubmitV1;
struct ReceiverV2 {
  uint32_t structSize;
  uint32_t abi;
  uint32_t protocolFingerprint;
  uint32_t reserved;
  uint16_t opRenderState;
  uint16_t opSamplerState;
  uint16_t opDrawPrimitive;
  uint16_t opDrawIndexedPrimitive;
  uint32_t maxRecords;
  SubmitV2 submit;
};
using QueryV2=const ReceiverV2* (__cdecl *)(uint32_t,uint32_t);
inline bool compatible(const ReceiverV2* r) {
  return r && r->structSize==sizeof(ReceiverV2) &&
    r->abi==Abi && r->protocolFingerprint==ProtocolFingerprint &&
    r->reserved==0 && r->opRenderState==RenderState &&
    r->opSamplerState==SamplerState && r->opDrawPrimitive==DrawPrimitive &&
    r->opDrawIndexedPrimitive==DrawIndexedPrimitive &&
    r->maxRecords==MaxRecords && r->submit;
}
inline uint32_t words(uint16_t opcode) {
  switch(opcode) {
    case RenderState:return 2;
    case SamplerState:return 3;
    case DrawPrimitive:return 3;
    case DrawIndexedPrimitive:return 6;
    default:return 0;
  }
}
static_assert(sizeof(Record)==16,"C50 Native header layout mismatch");
static_assert(sizeof(PerRecordResult)==8,"C50 native reply layout mismatch");
} // namespace ldb_c50
