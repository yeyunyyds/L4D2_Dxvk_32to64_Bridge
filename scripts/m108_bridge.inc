  // Access only under the original writer mutex. No application pointer
  // survives append. Ownership transfers only at FIFO publication.
  struct Pending108 {
    ldb_full::MessageQueue::M105OriginalSpan span{};
    ldb_m108::Stream stream{};
    bool failed=false;
  };
  static Pending108& pending108(){static Pending108 p;return p;}
  static bool fail108(){
    auto& p=pending108();
    if(!p.failed){
      p.failed=true;p.stream={};
      try {if(p.span.active)s_pWriterChannel->commands->m105CancelOriginal(p.span);} catch (...) {}
      reportFault("m108-stream",0,0);
    }
    return false;
  }
  static bool m108FlushLocked(){
    auto& p=pending108();
    auto& s=p.stream;
    if(!s.count())return !p.failed;
    ldb_m105_provenance::Envelope proof{};
    try {
      if(!healthy() || !s.seal(proof) ||
         !s_pWriterChannel->commands->m105PublishOriginal(p.span,proof))return fail108();
    }catch(...){return fail108();}
    if(s.header.reserved!=ldb_m100::Compact108){
      static uint64_t blocks=0;
      const bool checked=s.header.reserved==ldb_m100::Lite108;
      s={};
      if((++blocks & 0xfffffu)==1)try {
        Logger::info(std::string("M108_LITE audit=off fnv=")+(checked?"on":"off")+
          " epoch="+std::to_string(proof.deviceEpoch)+" blocks="+std::to_string(blocks));
      }catch(...){}
      return true;
    }
    struct Totals {
      uint64_t session=0,first=0,records=0,blocks=0,wire=0,draw=0,vb=0,ib=0,uploads=0;
      uint32_t epoch=0;
    };
    static Totals t;
    if(t.session!=proof.sessionNonce || t.epoch!=proof.deviceEpoch){
      t={};t.session=proof.sessionNonce;t.epoch=proof.deviceEpoch;t.first=s.first;
    }
    t.records+=s.count();++t.blocks;t.wire+=ldb_m108::Prefix+proof.blockBytes;
    t.draw+=s.draws;t.vb+=s.vb;t.ib+=s.ib;t.uploads+=bool(s.vb || s.ib);
    const auto extent=uint64_t(s.first)+s.count()-t.first;
    s={};
    if(t.blocks==1 || !(t.blocks&0xffffu))try {
      Logger::info("M106_SOURCE epoch="+std::to_string(t.epoch)+
        " original_uid_span="+std::to_string(extent)+
        " typed_records="+std::to_string(t.records)+
        " typed_blocks="+std::to_string(t.blocks)+
        " typed_bytes="+std::to_string(t.wire)+
        " indexed="+std::to_string(t.draw)+
        " vb_bytes="+std::to_string(t.vb)+" ib_bytes="+std::to_string(t.ib)+
        " command_blocks="+std::to_string(t.blocks-t.uploads)+
        " upload_blocks="+std::to_string(t.uploads));
    }catch(...){}
    return true;
  }
