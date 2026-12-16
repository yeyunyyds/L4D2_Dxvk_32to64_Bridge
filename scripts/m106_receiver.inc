      case Opcode::Fvf106: {
        uint32_t fvf;std::memcpy(&fvf,r.payload,4);hr=device->SetFVF(fvf);break;
      }
      case Opcode::Viewport106: {
        D3DVIEWPORT9 v{};static_assert(sizeof(v)==24);
        std::memcpy(&v,r.payload,sizeof(v));hr=device->SetViewport(&v);break;
      }
      case Opcode::Scissor106: {
        RECT rect{};static_assert(sizeof(rect)==16);
        std::memcpy(&rect,r.payload,sizeof(rect));hr=device->SetScissorRect(&rect);break;
      }
      case Opcode::VSI106: case Opcode::PSI106:
      case Opcode::VSB106: case Opcode::PSB106: {
        int words[66];std::memcpy(words,r.payload,r.bytes);
        const auto start=UINT(words[0]),n=UINT(words[1]);
        if(r.opcode==Opcode::VSI106)hr=device->SetVertexShaderConstantI(start,words+2,n);
        else if(r.opcode==Opcode::PSI106)hr=device->SetPixelShaderConstantI(start,words+2,n);
        else if(r.opcode==Opcode::VSB106)hr=device->SetVertexShaderConstantB(start,words+2,n);
        else hr=device->SetPixelShaderConstantB(start,words+2,n);
        break;
      }
      case Opcode::VS106: case Opcode::PS106: case Opcode::Decl106: {
        State106 s{};std::memcpy(&s,r.payload,sizeof(s));
        IUnknown* obj=s.a && lookup106?lookup106(device,uint16_t(r.opcode),s.a):nullptr;
        if(s.a && !obj)return Delivery::PreflightRejectedNoEffects;
        if(r.opcode==Opcode::VS106)hr=device->SetVertexShader(static_cast<IDirect3DVertexShader9*>(obj));
        else if(r.opcode==Opcode::PS106)hr=device->SetPixelShader(static_cast<IDirect3DPixelShader9*>(obj));
        else hr=device->SetVertexDeclaration(static_cast<IDirect3DVertexDeclaration9*>(obj));
        break;
      }
      case Opcode::Update106: {
        Update106 u{};std::memcpy(&u,r.payload,sizeof(u));
        auto* object=pins.values[size_t(resourceIndex[i])].typed;
        auto write=[&](auto* buffer,auto desc)->HRESULT {
          HRESULT result=buffer->GetDesc(&desc);
          if(FAILED(result))return result;
          if(u.offset>desc.Size || u.length>desc.Size-u.offset)return D3DERR_INVALIDCALL;
          void* target=nullptr;
          result=buffer->Lock(u.offset,u.length,&target,u.flags);
          if(FAILED(result))return result;
          if(target)std::memcpy(target,r.payload+sizeof(u),u.length);
          result=buffer->Unlock();
          return target?result:D3DERR_INVALIDCALL;
        };
        hr=Kind(u.token.kind)==Kind::VertexBuffer?
          write(static_cast<IDirect3DVertexBuffer9*>(object),D3DVERTEXBUFFER_DESC{}):
          write(static_cast<IDirect3DIndexBuffer9*>(object),D3DINDEXBUFFER_DESC{});
        break;
      }
      case Opcode::Render106: case Opcode::Sampler106: case Opcode::Stage106:
      case Opcode::Freq106: case Opcode::NullTex106: case Opcode::NullVB106:
      case Opcode::NullIB106: {
        State106 s{};std::memcpy(&s,r.payload,sizeof(s));
        switch(r.opcode){
          case Opcode::Render106:hr=device->SetRenderState(D3DRENDERSTATETYPE(s.a),s.b);break;
          case Opcode::Sampler106:hr=device->SetSamplerState(s.a,D3DSAMPLERSTATETYPE(s.b),s.c);break;
          case Opcode::Stage106:hr=device->SetTextureStageState(s.a,D3DTEXTURESTAGESTATETYPE(s.b),s.c);break;
          case Opcode::Freq106:hr=device->SetStreamSourceFreq(s.a,s.b);break;
          case Opcode::NullTex106:hr=device->SetTexture(s.a,nullptr);break;
          case Opcode::NullVB106:hr=device->SetStreamSource(s.a,nullptr,s.b,s.c);break;
          case Opcode::NullIB106:hr=device->SetIndices(nullptr);break;
          default:break;
        }
        break;
      }
