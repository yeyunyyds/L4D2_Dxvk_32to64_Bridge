// SPDX-License-Identifier: MIT
// M80 versioned S1-v5 Host resource-ID snapshot. The x86 wire contains
// only integer IDs; all pointers resolve in the genuine x64 Host maps.
#pragma once
#include "c53_host_resource_snapshot.h"
#include "s1_v5_shader_receiver.h"
#include <cstring>
namespace ldb_m80 {
template<class Resources,class VertexShaders,class PixelShaders>
bool build(const uint8_t* raw,uint32_t bytes,uint32_t records,
    const Resources& resources,const VertexShaders& vertexShaders,
    const PixelShaders& pixelShaders,ldb_c53::Snapshot& out) {
  out.count=0;
  if(!raw || !bytes || !records || records>ldb_s1v5::MaxRecords)
    return false;
  uint32_t cursor=0;
  bool draw=false,constant=false;
  for(uint32_t i=0;i<records;++i) {
    if(cursor>bytes || bytes-cursor<sizeof(ldb_s1v5::Record))return false;
    ldb_s1v5::Record h{};
    std::memcpy(&h,raw+cursor,sizeof(h));
    cursor+=uint32_t(sizeof(h));
    if(h.lane!=ldb_c45::NativeLane || h.bytes>bytes-cursor ||
       !ldb_s1v5::payloadValid(h.opcode,raw+cursor,h.bytes))
      return false;
    draw |= h.opcode==ldb_c50::DrawPrimitive ||
            h.opcode==ldb_c50::DrawIndexedPrimitive;
    constant |= ldb_s1v5::isConst(h.opcode);
    const uint32_t kind=ldb_s1v5::resourceKind(h.opcode);
    if(kind) {
      if(h.bytes>24)return false; // Only resource binder payloads.
      uint32_t data[6]{};
      std::memcpy(data,raw+cursor,h.bytes);
      const uint32_t id=ldb_s1v5::resourceId(h.opcode,data);
      if(id) {
        bool known=false;
        for(uint32_t j=0;j<out.count;++j)
          if(out.refs[j].id==id && out.refs[j].kind==kind)
            {known=true;break;}
        if(!known) {
          if(out.count>=out.refs.size())return false;
          IUnknown* ptr=nullptr;
          switch(kind) {
            case ldb_s1v5::VertexBuffer:
            case ldb_s1v5::IndexBuffer:
            case ldb_s1v5::TextureKind: {
              const auto it=resources.find(id);
              if(it==resources.end()||!it->second)return false;
              ptr=static_cast<IUnknown*>(it->second);break;
            }
            case ldb_s1v5::VertexProgram: {
              const auto it=vertexShaders.find(id);
              if(it==vertexShaders.end()||!it->second)return false;
              ptr=static_cast<IUnknown*>(it->second);break;
            }
            case ldb_s1v5::PixelProgram: {
              const auto it=pixelShaders.find(id);
              if(it==pixelShaders.end()||!it->second)return false;
              ptr=static_cast<IUnknown*>(it->second);break;
            }
            default:return false;
          }
          out.refs[out.count++]={id,kind,ptr};
        }
      }
    }
    cursor+=h.bytes;
  }
  // v5 only adds work if there is a shader constant followed by a Draw.
  // Without both, preserve the original v4 path and its ordinary fallback.
  return cursor==bytes && draw && constant;
}
}
