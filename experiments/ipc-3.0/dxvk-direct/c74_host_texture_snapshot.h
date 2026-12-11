// SPDX-License-Identifier: MIT
// M74: source-matched x64-only typed resource snapshot for optional ABI v4.
// Uses unchanged original PSCS bytes and original resource IDs. COM pointers
// never leave x64 Host. This header is copied into a DISPOSABLE Host checkout.
#pragma once
#include "c53_host_resource_snapshot.h"
#include "c61_bridge_receiver_contract.h"

namespace ldb_m74 {
template<class Resources,class VertexShaders,class PixelShaders>
bool build(const uint8_t* raw,uint32_t bytes,uint32_t records,
    const Resources& resources,const VertexShaders& vertexShaders,
    const PixelShaders& pixelShaders,ldb_c53::Snapshot& out) {
  out.count=0;
  if(!raw || !bytes || !records || records>ldb_c61::MaxRecords)
    return false;
  uint32_t cursor=0;
  for(uint32_t i=0;i<records;++i) {
    if(cursor>bytes || bytes-cursor<sizeof(ldb_c61::Record))return false;
    ldb_c61::Record h{};
    std::memcpy(&h,raw+cursor,sizeof(h));
    cursor+=uint32_t(sizeof(h));
    const uint32_t words=ldb_c61::words(h.opcode);
    if(!words || words>6 || h.lane!=ldb_c45::NativeLane ||
       h.bytes!=words*sizeof(uint32_t) || h.bytes>bytes-cursor)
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
          IUnknown* ptr=nullptr;
          switch(kind) {
            case ldb_c61::VertexBuffer:
            case ldb_c61::IndexBuffer:
            case ldb_c61::TextureKind: {
              const auto it=resources.find(id);
              if(it==resources.end()||!it->second)return false;
              ptr=static_cast<IUnknown*>(it->second);
              break;
            }
            case ldb_c61::VertexProgram: {
              const auto it=vertexShaders.find(id);
              if(it==vertexShaders.end()||!it->second)return false;
              ptr=static_cast<IUnknown*>(it->second);
              break;
            }
            case ldb_c61::PixelProgram: {
              const auto it=pixelShaders.find(id);
              if(it==pixelShaders.end()||!it->second)return false;
              ptr=static_cast<IUnknown*>(it->second);
              break;
            }
            default:return false;
          }
          // The v4 receiver also validates COM QI, resource kind, matching
          // device identity and complete all-or-nothing payload preflight.
          out.refs[out.count++]={id,kind,ptr};
        }
      }
    }
    cursor+=h.bytes;
  }
  return cursor==bytes;
}
} // namespace ldb_m74
