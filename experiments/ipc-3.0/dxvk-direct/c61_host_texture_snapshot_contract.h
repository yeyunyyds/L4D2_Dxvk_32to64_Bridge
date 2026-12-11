// SPDX-License-Identifier: MIT
// C61: one source-level snapshot algorithm for the actual x64 Bridge Host
// and the isolated x86->x64 DXVK joint test. All object pointers remain
// entirely in the x64 process; no new IPC representation is introduced.
#pragma once
#include "c61_bridge_receiver_contract.h"
#include <array>
#include <cstdint>
#include <cstring>

namespace ldb_c61 {
struct Snapshot {
  std::array<ldb_c61::ResourceRef,ldb_c61::MaxRefs> refs{};
  uint32_t count=0;
};

// Resources (including textures), VS and PS are Host-local maps from original x86 ID
// to the Host-owned typed COM interface pointer. The real Host supplies
// gpD3DResources, gpD3DVertexShaders, gpD3DPixelShaders unchanged.
// A FUTURE v4 receiver MUST QI the texture for IDirect3DBaseTexture9,
 // call GetDevice to validate same-device ownership, and retain COM refs
 // synchronously. Source snapshots alone do not prove COM lifetime safety.
 // This C61 header is contract-only and is not used by production Host.
template<class Resources,class VertexShaders,class PixelShaders>
bool build(const uint8_t* raw,uint32_t bytes,uint32_t records,
    const Resources& resources,const VertexShaders& vertexShaders,
    const PixelShaders& pixelShaders,Snapshot& out) {
  out.count=0;
  if(!raw || !records || records>ldb_c61::MaxRecords || !bytes)
    return false;
  uint32_t cursor=0;
  for(uint32_t i=0;i<records;++i) {
    if(cursor>bytes || bytes-cursor<sizeof(ldb_c61::Record))
      return false;
    ldb_c61::Record h{};
    std::memcpy(&h,raw+cursor,sizeof(h));
    cursor+=uint32_t(sizeof(h));
    const uint32_t width=ldb_c61::words(h.opcode);
    if(!width || width>6 || h.lane!=ldb_c45::NativeLane ||
       h.bytes!=width*sizeof(uint32_t) || h.bytes>bytes-cursor)
      return false;
    const uint32_t kind=ldb_c61::resourceKind(h.opcode);
    if(kind) {
      uint32_t body[6]{};
      std::memcpy(body,raw+cursor,h.bytes);
      const uint32_t id=ldb_c61::resourceId(h.opcode,body);
      if(id) {
        bool known=false;
        for(uint32_t j=0;j<out.count;++j)
          if(out.refs[j].id==id && out.refs[j].kind==kind) {
            known=true;break;
          }
        if(!known) {
          if(out.count>=out.refs.size())return false;
          IUnknown* pointer=nullptr;
          switch(kind) {
            case ldb_c51::VertexBuffer:
            case ldb_c51::IndexBuffer:
            case ldb_c61::TextureKind: {
              const auto it=resources.find(id);
              if(it==resources.end()||!it->second)return false;
              pointer=static_cast<IUnknown*>(it->second);
              break;
            }
            case ldb_c61::VertexProgram: {
              const auto it=vertexShaders.find(id);
              if(it==vertexShaders.end()||!it->second)return false;
              pointer=static_cast<IUnknown*>(it->second);
              break;
            }
            case ldb_c61::PixelProgram: {
              const auto it=pixelShaders.find(id);
              if(it==pixelShaders.end()||!it->second)return false;
              pointer=static_cast<IUnknown*>(it->second);
              break;
            }
            default:return false;
          }
          out.refs[out.count++]={id,kind,pointer};
        }
      }
    }
    cursor+=h.bytes;
  }
  return cursor==bytes;
}
} // namespace ldb_c61
