// SPDX-License-Identifier: MIT
// Host-side adapter to the public D3D9 API. Resolver owns the existing
// resource tables and lifetimes; the adapter never owns or releases COM objects.
#pragma once
#include "device_dispatch.h"
#ifdef _WIN32
#include <d3d9.h>
namespace pscs_core {
template<class Resolver> class D3D9Backend {
  Resolver& r;
public:
  explicit D3D9Backend(Resolver& resolver):r(resolver){}
  bool hasDevice(uint32_t id){return r.device(id)!=nullptr;}
  bool hasVertexBuffer(uint32_t id){return r.vertexBuffer(id)!=nullptr;}
  bool hasIndexBuffer(uint32_t id){return r.indexBuffer(id)!=nullptr;}
  bool hasTexture(uint32_t id){return r.texture(id)!=nullptr;}
  bool hasVertexShader(uint32_t id){return r.vertexShader(id)!=nullptr;}
  bool hasPixelShader(uint32_t id){return r.pixelShader(id)!=nullptr;}
  int32_t renderState(uint32_t d,uint32_t type,uint32_t value){
    return r.device(d)->SetRenderState(static_cast<D3DRENDERSTATETYPE>(type),value);
  }
  int32_t streamSource(uint32_t d,uint32_t stream,uint32_t id,uint32_t offset,uint32_t stride){
    return r.device(d)->SetStreamSource(stream,id?r.vertexBuffer(id):nullptr,offset,stride);
  }
  int32_t indices(uint32_t d,uint32_t id){return r.device(d)->SetIndices(id?r.indexBuffer(id):nullptr);}
  int32_t texture(uint32_t d,uint32_t stage,uint32_t id){return r.device(d)->SetTexture(stage,id?r.texture(id):nullptr);}
  int32_t vertexShader(uint32_t d,uint32_t id){return r.device(d)->SetVertexShader(id?r.vertexShader(id):nullptr);}
  int32_t pixelShader(uint32_t d,uint32_t id){return r.device(d)->SetPixelShader(id?r.pixelShader(id):nullptr);}
  int32_t draw(uint32_t d,uint32_t type,uint32_t start,uint32_t count){
    return r.device(d)->DrawPrimitive(static_cast<D3DPRIMITIVETYPE>(type),start,count);
  }
  int32_t drawIndexed(uint32_t d,uint32_t type,int32_t base,uint32_t min,uint32_t vertices,uint32_t start,uint32_t count){
    return r.device(d)->DrawIndexedPrimitive(static_cast<D3DPRIMITIVETYPE>(type),base,min,vertices,start,count);
  }
};
}
#endif
