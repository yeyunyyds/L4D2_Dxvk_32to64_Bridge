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
