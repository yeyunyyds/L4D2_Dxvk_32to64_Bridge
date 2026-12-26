      // Host owns these type-specific maps on this ordered reader thread.
      // Borrow only across the synchronous receiver call, including Set*.
      ldb_m105uid::localObjects106=[](IDirect3DDevice9* expected,uint16_t tag,
                                      uint32_t id)->IUnknown* {
        auto lookup=[&](auto& objects)->IUnknown* {
          const auto it=objects.find(id);
          if(it==objects.end() || !it->second)return nullptr;
          IDirect3DDevice9* owner=nullptr;
          const auto hr=it->second->GetDevice(&owner);
          const bool valid=SUCCEEDED(hr) && owner && owner==expected;
          if(owner)owner->Release();
          return valid?it->second:nullptr;
        };
        switch(ldb_m100::Opcode(tag)){
          case ldb_m100::Opcode::VS106:return lookup(gpD3DVertexShaders);
          case ldb_m100::Opcode::PS106:return lookup(gpD3DPixelShaders);
          case ldb_m100::Opcode::Decl106:return lookup(gpD3DVertexDeclarations);
          case ldb_m100::Opcode::RT106:case ldb_m100::Opcode::Depth106:
          case ldb_m100::Opcode::OtherTex106:return lookup(gpD3DResources);
          default:return nullptr;
        }
      };
