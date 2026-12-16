    // Replace actual GPU inputs after reference capture. The following
    // original direct draw must recover the same pixels from typed uploads.
    {
      RegistryState probe106{};
      probe106.entries=state.entries;
      for(const auto& e:probe106.entries)
        require(probe106.table.registerExact(e.token,e.object)==ldb_m102::Status::Ok,"M106 register");
      auto reg106=registry;
      reg106.resources.context=&probe106;
      reg106.orderedUidContext=&probe106;
      auto apply106=[&](Opcode op,const void* bytes,uint32_t size){
        uint8_t span[4096]{};
        ldb_m101::Writer writer;
        require(writer.begin({span,sizeof(span),1,1000,1,1,1,2,7}),"M106 grant");
        require(writer.append(op,500,bytes,size),"M106 append");
        uint32_t used=0,executed=0;
        require(writer.seal(&used),"M106 seal");
        BlockHeader header{};std::memcpy(&header,span,sizeof(header));
        ldb_s1m103::RecordResult result{};
        require(recv->submit(d.p,span,used,&header,sizeof(span),7,&reg106,&result,1,&executed)
          ==Delivery::Accepted && executed==1 && result.uid==500,"M106 receiver");
      };
      auto recover106=[&](auto* target,unsigned slot,const void* data,uint32_t size){
        void* raw=nullptr;
        checked(target->Lock(0,size,&raw,0),"M106 clear lock");
        std::memset(raw,0,size);
        checked(target->Unlock(),"M106 clear unlock");
        Update106 update{probe106.entries[slot].token,0,size,0};
        std::vector<uint8_t> body(updateBytes106(size),0);
        std::memcpy(body.data(),&update,sizeof(update));
        std::memcpy(body.data()+sizeof(update),data,size);
        apply106(Opcode::Update106,body.data(),uint32_t(body.size()));
      };
      recover106(vb.p,0,Vertices,sizeof(Vertices));
      recover106(ib.p,1,Indices,sizeof(Indices));
      checked(d->SetRenderState(D3DRS_CULLMODE,D3DCULL_CW),"M106 invert state");
      State106 rs{D3DRS_CULLMODE,D3DCULL_NONE,0};
      apply106(Opcode::Render106,&rs,sizeof(rs));
      {
        uint8_t span[4096]{};
        ldb_m101::Writer writer;
        require(writer.begin({span,sizeof(span),1,1000,1,1,1,2,7}) &&
          writer.append(Opcode::Render106,500,&rs,sizeof(rs)),"M108 fixture");
        uint32_t used=0,done=0;
        require(writer.seal(&used),"M108 header");
        BlockHeader h{};std::memcpy(&h,span,sizeof(h));
        h.reserved=Compact108;h.recordCount=2;h.payloadBytes=20;
        const uint32_t op=uint32_t(Opcode::Render106)|(uint32_t(D3DRS_CULLMODE)<<16);
        const uint32_t words[]={500,op,D3DCULL_CW,op,D3DCULL_NONE};
        auto* bytes=span+sizeof(h);std::memcpy(bytes,words,sizeof(words));
        h.fnv1aPayload=2166136261u;
        for(unsigned i=0;i<h.payloadBytes;i++){h.fnv1aPayload^=bytes[i];h.fnv1aPayload*=16777619u;}
        std::memcpy(span,&h,sizeof(h));
        ldb_s1m103::RecordResult rr[2]{};
        require(recv->submit(d.p,span,sizeof(h)+sizeof(words),&h,sizeof(span),7,&reg106,rr,2,&done)
          ==Delivery::Accepted && done==2 && rr[0].uid==500 && rr[1].uid==501,"M108 stream");
        for(auto tag:{Lite108,NoFnv108}){
          h.reserved=tag;
          if(tag==NoFnv108)h.fnv1aPayload=0;
          std::memcpy(span,&h,sizeof(h));
          done=0;
          require(recv->submit(d.p,span,sizeof(h)+sizeof(words),&h,sizeof(span),7,&reg106,rr,2,&done)
            ==Delivery::Accepted && done==2,"M108 Lite stream");
        }
      }
      DWORD actual=0;
      checked(d->GetRenderState(D3DRS_CULLMODE,&actual),"M106 state readback");
      require(actual==D3DCULL_NONE && probe106.releases==2 && probe106.resolves==2,
              "M106 state or pin mismatch");
    }
