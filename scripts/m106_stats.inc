      // The same original writer mutex serializes these counters. Compare
      // UID deltas only inside one epoch. No Host command-body scan.
      struct Totals106 {
        uint64_t session=0,first=0,records=0,blocks=0,wire=0,draw=0,vb=0,ib=0;
        uint32_t epoch=0;
      };
      static Totals106 t;
      if(t.session!=authenticatedSession || t.epoch!=authenticatedEpoch) {
        t={};t.session=authenticatedSession;t.epoch=authenticatedEpoch;t.first=uidStart;
      }
      t.records+=count;t.blocks++;t.wire+=prefix+blockBytes;
      if(singleIndexed)++t.draw;
      else if(calls[0].kind==ldb_m101_callsite::CallKind::Extended106 &&
              calls[0].op106==ldb_m100::Opcode::Update106) {
        auto& updated=calls[0].kind106==ldb_m100::Kind::VertexBuffer?t.vb:t.ib;
        updated+=calls[0].bytes106-sizeof(ldb_m100::Update106);
      }
      if(t.blocks==1 || !(t.blocks&0x3ffffu))try {
        Logger::info("M106_SOURCE epoch="+std::to_string(t.epoch)+
          " original_uid_span="+std::to_string(uidStart+count-t.first)+
          " typed_records="+std::to_string(t.records)+
          " typed_blocks="+std::to_string(t.blocks)+
          " typed_bytes="+std::to_string(t.wire)+
          " indexed="+std::to_string(t.draw)+
          " vb_bytes="+std::to_string(t.vb)+" ib_bytes="+std::to_string(t.ib));
      } catch (...) { /* no retry after publication */ }
