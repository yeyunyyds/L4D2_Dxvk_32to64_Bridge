// SPDX-License-Identifier: MIT
#pragma once
#include <windows.h>
#include <unknwn.h>
#include <cstdint>
namespace ldb_extension {
inline constexpr GUID StreamGuid={0x7e3a7bf2,0xa8c1,0x43d3,{0xb1,0x65,0x38,0x8f,0xf1,0x2b,0x65,0x02}};
constexpr uint32_t Version=2,MaxPayload=16384;
// QueryInterface on the actual bridge proxy device. Caller owns COM lifetime.
// Activate is synchronous, once per device. Submit acknowledges publication
// only; all calls must be on the render command producer thread.
struct IStream : IUnknown {
 virtual HRESULT STDMETHODCALLTYPE Activate(uint32_t version)=0;
 virtual HRESULT STDMETHODCALLTYPE Submit(uint32_t channel,uint32_t type,const void* bytes,uint32_t size)=0;
};
}

// Optional producer frame marker. Agree on a dedicated channel/type with
// the receiver. On the render producer thread, send once before Present.
namespace ldb_extension {
inline HRESULT SubmitFrame(IStream* stream,uint32_t channel,uint32_t type,uint64_t frameId) {
  if (!stream || !channel || !type || !frameId) return E_INVALIDARG;
  return stream->Submit(channel,type,&frameId,sizeof(frameId));
}
}
