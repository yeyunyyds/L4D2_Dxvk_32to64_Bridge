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
      {
        // Real mapped resource updates plus contiguous bone-like constants in one lease.
        uint8_t span[4096]{};
        ldb_m101::Writer writer;
        require(writer.begin({span,sizeof(span),1,1000,1,1,1,2,7}) &&
          writer.append(Opcode::Render106,500,&rs,sizeof(rs)),"M109 grant");
        uint32_t used=0;
        require(writer.seal(&used),"M109 seal");
        BlockHeader h{};std::memcpy(&h,span,sizeof(h));
        h.reserved=Tag111;h.recordCount=5;
        int64_t marks111[10]{};reg106.times111=marks111;
        uint8_t* cursor=span+sizeof(h);
        auto put=[&](const void* ptr,size_t n){
          require(n<=size_t(span+sizeof(span)-cursor),"M109 overflow");
          std::memcpy(cursor,ptr,n);cursor+=n;
        };
        uint32_t uid=500;put(&uid,4);
        auto update=[&](unsigned slot,const void* ptr,uint32_t n){
          uint16_t prefix[]={uint16_t(0x1111u+slot),uint16_t(updateBytes106(n))};
          Update106 u{probe106.entries[slot].token,0,n,0};
          uint32_t pad111[2]{};put(prefix,4);put(pad111,4+4*slot);put(&u,sizeof(u));put(ptr,n);
          uint32_t zero=0;put(&zero,updateBytes106(n)-sizeof(u)-n);
        };
        update(0,Vertices,sizeof(Vertices));update(0,Vertices,sizeof(Vertices));update(1,Indices,sizeof(Indices));
        float original109[183*4]{},values109[183*4]{},read109[183*4]{};
        checked(d->GetVertexShaderConstantF(0,original109,183),"M109 backup");
        for(unsigned i=0;i<183*4;++i)values109[i]=float(i+1);
        for(auto range:{FloatRange{0,180},FloatRange{180,3}}){
          uint16_t prefix[]={uint16_t(Opcode::SetVSFloat),uint16_t(4+16*range.registerCount)};
          put(prefix,4);put(&range,4);put(values109+4*range.startRegister,16*range.registerCount);
        }
        h.payloadBytes=uint32_t(cursor-span-sizeof(h));h.fnv1aPayload=2166136261u;
        for(auto* q=span+sizeof(h);q<cursor;q++){h.fnv1aPayload^=*q;h.fnv1aPayload*=16777619u;}
        std::memcpy(span,&h,sizeof(h));
        for(auto tag112:{Tag111,Range112,Fast112,Lite112,Direct113,BatchTag114}){
          h.reserved=tag112;
          const auto before112=probe106.checkedUids;
          if(tag112>=Lite112)h.fnv1aPayload=0;
          std::memcpy(span,&h,sizeof(h));
          uint32_t done=0;ldb_s1m103::RecordResult rr[5]{};
          require(recv->submit(d.p,span,uint32_t(cursor-span),&h,sizeof(span),7,&reg106,rr,5,&done)
            ==Delivery::Accepted && done==5 && rr[4].uid==504,"M109 mixed block");
          require(probe106.checkedUids-before112==(tag112==Tag111?5u:2u) &&
            marks111[9]==(tag112==Fast112 || tag112>=Lite112?1:0),"M112 UID and pin counts");
        }
        require(marks111[1]>0 && marks111[1]<=marks111[6] && marks111[6]<=marks111[2] && marks111[2]<=marks111[3] &&
          marks111[3]<=marks111[4],"M111 phase timestamps");
        reg106.times111=nullptr;
        std::printf("M114_BATCH_PASS updates=18 timing=1\n");
        checked(d->GetVertexShaderConstantF(0,read109,183),"M109 readback");
        require(!std::memcmp(values109,read109,sizeof(values109)),"M109 constants");
        checked(d->SetVertexShaderConstantF(0,original109,183),"M109 restore");
        std::printf("M109_MIXED_PASS registers=183 updates=18\n");
      }
      {
        // Exercise the actual packet consumer including a second use of
        // earlier constants, then compare the entire image against D3D9.
        uint8_t bytes110[4096]{};
        BlockHeader h=expected;
        h.reserved=Tag110|31u;h.recordCount=2;h.reservedCapacity=sizeof(bytes110);
        h.firstSequence=1000;h.deviceEpoch=2;
        auto* start110=bytes110+sizeof(h);auto* p=start110;
        auto emit=[&](const void* v,size_t n){std::memcpy(p,v,n);p+=n;};
        uint32_t uid=500;emit(&uid,4);
        const float values[12]={1,2,3,4,5,6,7,8,9,10,11,12};
        uint16_t first[]={uint16_t(Opcode::Packet110),52};
        emit(first,4);Step110 firstStep{VS110,12,3};emit(&firstStep,4);
        auto* prior=p;emit(values,48);
        auto* second=p;p+=4;
        Step110 ref{RefVS110,12,3};emit(&ref,4);
        uint32_t back=uint32_t(p-prior);emit(&back,4);
        Step110 state110{Render110,uint8_t(D3DRS_CULLMODE),0};emit(&state110,4);
        uint32_t cull=D3DCULL_NONE;emit(&cull,4);
        Step110 vs110{VS110,3,1},ps110{PS110,5,1},draw110{Draw110,0,0};
        emit(&vs110,4);emit(a,16);emit(&ps110,4);emit(b,16);emit(&draw110,4);
        ldb_m100::DrawIndexed triangle{4,0,0,3,0,1};emit(&triangle,sizeof(triangle));
        uint16_t pair[]={uint16_t(Opcode::Packet110),uint16_t(p-second-4)};
        std::memcpy(second,pair,4);
        h.payloadBytes=uint32_t(p-start110);h.fnv1aPayload=2166136261u;
        for(auto* q=start110;q<p;++q){h.fnv1aPayload^=*q;h.fnv1aPayload*=16777619u;}
        std::memcpy(bytes110,&h,sizeof(h));
        checked(d->SetVertexShaderConstantF(3,wrong,1),"M110 pre VS");
        checked(d->SetPixelShaderConstantF(5,wrong,1),"M110 pre PS");
        checked(d->Clear(0,nullptr,D3DCLEAR_TARGET,Background,1.f,0),"M110 clear");
        checked(d->BeginScene(),"M110 begin");
        uint32_t done=0;ldb_s1m103::RecordResult rr[2]{};
        require(recv->submit(d.p,bytes110,uint32_t(p-bytes110),&h,sizeof(bytes110),7,&reg106,rr,2,&done)
          ==Delivery::Accepted && done==2 && rr[1].uid==501,"M110 packet");
        checked(d->EndScene(),"M110 end");
        require(pixels(d.p,rt.p,readback.p)==original,"M110 full pixels");
        std::printf("M110_PACKET_PIXEL_PASS packets=2 reuse=1 draws=1\n");
      }
      DWORD actual=0;
      checked(d->GetRenderState(D3DRS_CULLMODE,&actual),"M106 state readback");
      require(actual==D3DCULL_NONE && probe106.releases==16 && probe106.resolves==16,
              "M106 state or pin mismatch");
    }
