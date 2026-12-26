// SPDX-License-Identifier: MIT
// Typed dispatch seam. Opcode table is supplied by the caller, not guessed
// from a particular game binary. All object resolution stays in the Host.
#pragma once
#include "stream.h"
#include <array>
namespace pscs_core {
enum class DeviceOp : uint16_t {
  RenderState, StreamSource, Indices, Texture, VertexShader, PixelShader,
  Draw, DrawIndexed, Count
};
constexpr uint32_t fieldCount(DeviceOp op) {
  switch(op){
    case DeviceOp::RenderState:case DeviceOp::Texture:return 2;
    case DeviceOp::StreamSource:return 4;
    case DeviceOp::Indices:case DeviceOp::VertexShader:case DeviceOp::PixelShader:return 1;
    case DeviceOp::Draw:return 3;
    case DeviceOp::DrawIndexed:return 6;
    default:return 0;
  }
}
struct DeviceOpcodes {
  std::array<uint16_t,static_cast<size_t>(DeviceOp::Count)> values{};
  void validate()const{
    for(size_t i=0;i<values.size();++i){
      require(values[i]!=0,"missing device opcode");
      for(size_t j=0;j<i;++j)require(values[i]!=values[j],"duplicate device opcode");
    }
  }
  DeviceOp lookup(uint16_t opcode)const{
    for(size_t i=0;i<values.size();++i)
      if(values[i]==opcode)return static_cast<DeviceOp>(i);
    return DeviceOp::Count;
  }
};
enum class DispatchResult { Executed, Unsupported, Invalid };
inline int32_t signedWord(uint32_t v){
  int32_t out=0;std::memcpy(&out,&v,4);return out;
}
// Backend implements typed calls and resource validation. Reply policy belongs
// to the session, and receives the actual HRESULT even on backend failure.
// Unsupported record is NOT acknowledged here; a caller must explicitly
// handle the slow path or fault the session. No rollback after execution.
template<class Backend,class Completion>
DispatchResult dispatchDevice(const DeviceOpcodes& codes,Backend& backend,
    Completion&& complete,const Header& h,const uint8_t* bytes){
  if(h.lane!=Lane::Scalar)return DispatchResult::Unsupported;
  const auto op=codes.lookup(h.opcode);
  if(op==DeviceOp::Count)return DispatchResult::Unsupported;
  const auto n=fieldCount(op);
  if(h.bytes!=n*4||!bytes||!h.object||!backend.hasDevice(h.object))return DispatchResult::Invalid;
  std::array<uint32_t,6> a{};
  std::memcpy(a.data(),bytes,h.bytes);
  int32_t hr=0;
  switch(op){
    case DeviceOp::RenderState:hr=backend.renderState(h.object,a[0],a[1]);break;
    case DeviceOp::StreamSource:
      if(a[1]&&!backend.hasVertexBuffer(a[1]))return DispatchResult::Invalid;
      hr=backend.streamSource(h.object,a[0],a[1],a[2],a[3]);break;
    case DeviceOp::Indices:
      if(a[0]&&!backend.hasIndexBuffer(a[0]))return DispatchResult::Invalid;
      hr=backend.indices(h.object,a[0]);break;
    case DeviceOp::Texture:
      if(a[1]&&!backend.hasTexture(a[1]))return DispatchResult::Invalid;
      hr=backend.texture(h.object,a[0],a[1]);break;
    case DeviceOp::VertexShader:
      if(a[0]&&!backend.hasVertexShader(a[0]))return DispatchResult::Invalid;
      hr=backend.vertexShader(h.object,a[0]);break;
    case DeviceOp::PixelShader:
      if(a[0]&&!backend.hasPixelShader(a[0]))return DispatchResult::Invalid;
      hr=backend.pixelShader(h.object,a[0]);break;
    case DeviceOp::Draw:hr=backend.draw(h.object,a[0],a[1],a[2]);break;
    case DeviceOp::DrawIndexed:
      hr=backend.drawIndexed(h.object,a[0],signedWord(a[1]),a[2],a[3],a[4],a[5]);break;
    default:return DispatchResult::Unsupported;
  }
  complete(h,hr);
  return DispatchResult::Executed;
}
}
