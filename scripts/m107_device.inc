// Decoded operands are borrowed from one authenticated ordered span. All
// resources have been resolved before locking. No D3D9 method dispatch.
ldb_m100::Delivery D3D9DeviceEx::M107Consume(const ldb_m100::Decoded* records,
    IUnknown* const* objects, uint32_t count, ldb_s1m103::RecordResult* results,
    uint32_t* executed, bool merge109) {
  using namespace ldb_m100;
  using Op = ldb_m100::Opcode;
  D3D9DeviceLock lock = LockDevice();
  auto texture = [&](DWORD stage, IDirect3DBaseTexture9* value) -> HRESULT {
    if (InvalidSampler(stage)) return D3D_OK;
    return C61SetStateTextureUnlocked(RemapSamplerState(stage), value);
  };
  for (uint32_t i = 0; i < count; ++i) {
    const auto& r = records[i];
    auto* object = objects[i];
    uint32_t last=i;
    auto apply = [&]() -> HRESULT {
      switch (r.opcode) {
        case Op::Packet110:{
          const auto* p=r.payload;
          const auto* end=p+r.bytes;
          while(p<end){
            Step110 x;std::memcpy(&x,p,4);p+=4;
            HRESULT hr=D3D_OK;
            if(x.kind==Draw110){
              ldb_m100::DrawIndexed d;std::memcpy(&d,p,sizeof(d));
              return C50DrawIndexedPrimitiveUnlocked(D3DPRIMITIVETYPE(d.primitiveType),
                d.baseVertex,d.minVertex,d.numVertices,d.startIndex,d.primitiveCount);
            }
            if(x.kind==Render110 || x.kind==Sampler110){
              uint32_t value;std::memcpy(&value,p,4);p+=4;
              if(x.kind==Render110)hr=C48SetRenderStateUnlocked(D3DRENDERSTATETYPE(x.index),value);
              else if(!InvalidSampler(x.index))
                hr=C48SetStateSamplerStateUnlocked(RemapSamplerState(x.index),D3DSAMPLERSTATETYPE(x.count),value);
            }else{
              const auto* src=p;
              if(x.kind==RefVS110 || x.kind==RefPS110){
                uint32_t back;std::memcpy(&back,p,4);src=p-back;p+=4;
              }else p+=16u*x.count;
              float v[1024];std::memcpy(v,src,16u*x.count);
              hr=(x.kind==VS110 || x.kind==RefVS110)
                ? SetShaderConstants<DxsoProgramTypes::VertexShader,D3D9ConstantType::Float>(x.index,v,x.count)
                : SetShaderConstants<DxsoProgramTypes::PixelShader,D3D9ConstantType::Float>(x.index,v,x.count);
            }
            if(FAILED(hr))return hr;
          }
          return D3D_OK;
        }
        case Op::DrawIndexed: {
          ldb_m100::DrawIndexed d;
          std::memcpy(&d, r.payload, sizeof(d));
          return C50DrawIndexedPrimitiveUnlocked(D3DPRIMITIVETYPE(d.primitiveType),
            d.baseVertex, d.minVertex, d.numVertices, d.startIndex, d.primitiveCount);
        }
        case Op::BindVB: {
          ldb_m100::BindVB v;
          std::memcpy(&v, r.payload, sizeof(v));
          return C51SetStreamSourceUnlocked(v.stream,
            static_cast<IDirect3DVertexBuffer9*>(object), v.offset, v.stride);
        }
        case Op::BindIB:
          return C51SetIndicesUnlocked(static_cast<IDirect3DIndexBuffer9*>(object));
        case Op::BindTexture: {
          ldb_m100::BindTexture t;
          std::memcpy(&t, r.payload, sizeof(t));
          return texture(t.stage, static_cast<IDirect3DTexture9*>(object));
        }
        case Op::Update106: {
          Update106 u;
          std::memcpy(&u, r.payload, sizeof(u));
          auto* buffer = ldb_m100::Kind(u.token.kind)==ldb_m100::Kind::VertexBuffer
            ? static_cast<D3D9VertexBuffer*>(static_cast<IDirect3DVertexBuffer9*>(object))->GetCommonBuffer()
            : static_cast<D3D9IndexBuffer*>(static_cast<IDirect3DIndexBuffer9*>(object))->GetCommonBuffer();
          const auto size = buffer->Desc()->Size;
          if (u.offset > size || u.length > size-u.offset) return D3DERR_INVALIDCALL;
          void* mapped = nullptr;
          HRESULT hr = C62LockBufferUnlocked(buffer, u.offset, u.length, &mapped, u.flags);
          if (FAILED(hr)) return hr;
          if (mapped) std::memcpy(mapped, r.payload+sizeof(u), u.length);
          hr = C62UnlockBufferUnlocked(buffer);
          return mapped ? hr : D3DERR_INVALIDCALL;
        }
        case Op::SetVSFloat: case Op::SetPSFloat: {
          FloatRange range;
          std::memcpy(&range, r.payload, sizeof(range));
          float values[1024];
          std::memcpy(values,r.payload+sizeof(range),range.registerCount*16u);
          // Only adjacent consecutive ranges in the same stage, never cross a draw or update.
          while(merge109 && last+1<count && records[last+1].opcode==r.opcode){
            const auto& next=records[last+1];
            FloatRange tail;std::memcpy(&tail,next.payload,sizeof(tail));
            if(range.startRegister+range.registerCount!=tail.startRegister ||
               uint32_t(range.registerCount)+tail.registerCount>256u)break;
            std::memcpy(values+range.registerCount*4,next.payload+sizeof(tail),tail.registerCount*16u);
            range.registerCount=uint16_t(range.registerCount+tail.registerCount);
            ++last;
          }
          return r.opcode==Op::SetVSFloat
            ? SetShaderConstants<DxsoProgramTypes::VertexShader,D3D9ConstantType::Float>(range.startRegister,values,range.registerCount)
            : SetShaderConstants<DxsoProgramTypes::PixelShader,D3D9ConstantType::Float>(range.startRegister,values,range.registerCount);
        }
        case Op::VSI106: case Op::PSI106: case Op::VSB106: case Op::PSB106: {
          int v[66];
          std::memcpy(v,r.payload,r.bytes);
          if (r.opcode==Op::VSI106) return SetShaderConstants<DxsoProgramTypes::VertexShader,D3D9ConstantType::Int>(v[0],v+2,v[1]);
          if (r.opcode==Op::PSI106) return SetShaderConstants<DxsoProgramTypes::PixelShader,D3D9ConstantType::Int>(v[0],v+2,v[1]);
          if (r.opcode==Op::VSB106) return SetShaderConstants<DxsoProgramTypes::VertexShader,D3D9ConstantType::Bool>(v[0],v+2,v[1]);
          return SetShaderConstants<DxsoProgramTypes::PixelShader,D3D9ConstantType::Bool>(v[0],v+2,v[1]);
        }
        case Op::Transform106: {
          uint32_t index; D3DMATRIX matrix;
          std::memcpy(&index,r.payload,4); std::memcpy(&matrix,r.payload+4,64);
          return M107SetStateTransform(GetTransformIndex(D3DTRANSFORMSTATETYPE(index)),&matrix);
        }
        case Op::Clip106: {
          uint32_t index; float plane[4];
          std::memcpy(&index,r.payload,4); std::memcpy(plane,r.payload+4,16);
          return M107SetClipPlane(index,plane);
        }
        case Op::Viewport106: {
          D3DVIEWPORT9 v; std::memcpy(&v,r.payload,sizeof(v)); return M107SetViewport(&v);
        }
        case Op::Scissor106: {
          RECT rect; std::memcpy(&rect,r.payload,sizeof(rect)); return M107SetScissorRect(&rect);
        }
        default: break;
      }
      if (r.opcode==Op::Render106 && r.bytes==8) {
        uint16_t state;uint32_t value;
        std::memcpy(&state,r.payload+2,2);std::memcpy(&value,r.payload+4,4);
        return C48SetRenderStateUnlocked(D3DRENDERSTATETYPE(state),value);
      }
      if (r.bytes!=sizeof(State106)) return D3DERR_INVALIDCALL;
      State106 s; std::memcpy(&s,r.payload,sizeof(s));
      switch (r.opcode) {
        case Op::Render106: return C48SetRenderStateUnlocked(D3DRENDERSTATETYPE(s.a),s.b);
        case Op::Sampler106:
          if (InvalidSampler(s.a)) return D3D_OK;
          return C48SetStateSamplerStateUnlocked(RemapSamplerState(s.a),D3DSAMPLERSTATETYPE(s.b),s.c);
        case Op::Stage106: return M107SetStateTextureStageState(s.a,RemapTextureStageStateType(D3DTEXTURESTAGESTATETYPE(s.b)),s.c);
        case Op::Freq106: return M107SetStreamSourceFreq(s.a,s.b);
        case Op::NullTex106: return texture(s.a,nullptr);
        case Op::NullVB106: return C51SetStreamSourceUnlocked(s.a,nullptr,s.b,s.c);
        case Op::NullIB106: return C51SetIndicesUnlocked(nullptr);
        case Op::VS106: return C51SetVertexShaderUnlocked(static_cast<IDirect3DVertexShader9*>(object));
        case Op::PS106: return C51SetPixelShaderUnlocked(static_cast<IDirect3DPixelShader9*>(object));
        case Op::Decl106: return M107SetVertexDeclaration(static_cast<IDirect3DVertexDeclaration9*>(object));
        case Op::Fvf106: return M107SetFVF(s.a);
        case Op::RT106: return M107SetRenderTarget(s.b,static_cast<IDirect3DSurface9*>(object));
        case Op::Depth106: return M107SetDepthStencilSurface(static_cast<IDirect3DSurface9*>(object));
        case Op::OtherTex106: return texture(s.b,static_cast<IDirect3DBaseTexture9*>(object));
        default: return D3DERR_INVALIDCALL;
      }
    };
    const HRESULT hr=apply();
    for(uint32_t k=i;k<=last;++k)results[k]={records[k].uid,uint32_t(hr)};
    i=last;
    if (FAILED(hr)) return hr==D3DERR_DEVICELOST ? Delivery::DeviceLost : Delivery::PartialExecutionStopNoReplay;
    *executed=i+1;
  }
  return Delivery::Accepted;
}
