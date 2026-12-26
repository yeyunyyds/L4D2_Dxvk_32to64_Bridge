  // Access only under the original writer mutex. No application pointer
  // survives append. Ownership transfers only at FIFO publication.
  static uint32_t mode112(){
    static const int v=bridge_util::Config::getOption<int>("client.m112Mode",0);
    return v>=1 && v<=5?uint32_t(v):0u;
  }
  static uint32_t mode111(){
    static const int mode=bridge_util::Config::getOption<int>("client.m111Mode",0);
    return mode==1 || mode==2?uint32_t(mode):0u;
  }
  static uint32_t m109Features(){
    static const int mask=bridge_util::Config::getOption<int>("client.m109Features",0);
    static const int profile=bridge_util::Config::getOption<int>("client.m110Packet",0);
    if(mask==7 && mode111())return 71;
    if(mask==7 && (profile==1 || profile==2))return profile==1?15u:31u;
    return mask>0 && mask<=7?uint32_t(mask):0u;
  }
  struct Loan110 {
    ldb_full::MessageQueue::M105OriginalSpan span{};
    uint64_t session=0;
    uint32_t epoch=0,size=0;
    const void* owner=nullptr;
    uint8_t* tail=nullptr;
  };
  // The first Update106 payload starts at 68+80+12+4+28 = 192.
  static_assert(ldb_m108::Prefix+sizeof(ldb_m100::BlockHeader)+12+4+sizeof(ldb_m100::Update106)==192);
  static void* direct110(Loan110& loan,uint32_t size,uint64_t session,uint32_t epoch){
    static const int on=bridge_util::Config::getOption<int>("client.m110Direct",0);
    if(mode111()==2 && m109Features()==71 && size && size<4096 && !loan.span.active &&
       !s_commandOwned && healthy()){
      std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
      auto& p=pending108();
      auto& s=p.stream;
      if(p.failed || p.borrowed || s.header.sessionNonce!=session || s.header.deviceEpoch!=epoch ||
         !m105OriginalResetWriterBarrier().admitTypedPublicationUnderWriterLock())return nullptr;
      auto* dst=s.tail111(size);
      if(!dst)return nullptr;
      loan.session=session;loan.epoch=epoch;loan.size=size;
      loan.owner=&*s_pWriterChannel->commands;
      loan.span=p.span;loan.tail=dst;p.borrowed=&loan;
      return dst;
    }
    if(on!=1 || m109Features()!=31 || s_commandOwned || !healthy() ||
       size<4096 || size>ldb_m100::Chunk106 || loan.span.active)return nullptr;
    std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex);
    auto& q=s_pWriterChannel->commands;
    if(!healthy() || !m105OriginalResetWriterBarrier().admitTypedPublicationUnderWriterLock() ||
       !q->m105ReserveOriginal(ldb_m100::MaxBlockBytes+ldb_m108::Prefix,loan.span))return nullptr;
    auto* dst=loan.span.bytes+192;
    if(uintptr_t(dst)%16){q->m105CancelOriginal(loan.span);return nullptr;}
    loan.session=session;loan.epoch=epoch;loan.size=size;loan.owner=&*q;
    return dst;
  }
  static void abandon110(Loan110& loan) noexcept {
    if(!loan.span.active || !s_pWriterChannel)return;
    try{
      std::unique_lock<std::mutex> lock(s_pWriterChannel->m_mutex,std::defer_lock);
      if(!s_commandOwned)lock.lock();
      auto& q=s_pWriterChannel->commands;
      if(pending108().borrowed==&loan){
        pending108().borrowed=nullptr;loan={};return;
      }
      if(q && loan.owner==&*q)q->m105CancelOriginal(loan.span);
    }catch(...){}
  }
  struct Pending108 {
    ldb_full::MessageQueue::M105OriginalSpan span{};
    ldb_m108::Stream stream{};
    Loan110* borrowed=nullptr;
    bool failed=false;
  };
  static Pending108& pending108(){static Pending108 p;return p;}
  // A barrier or another writer may arrive while the game holds a pointer.
  // Move only the committed prefix. Leave the old lease with the application
  // until its Unlock copies that range, or destruction cancels the lease.
  static bool detach111(){
    auto& p=pending108();
    if(!p.borrowed)return true;
    auto& s=p.stream;
    if(ldb_m100::features109(s.header.reserved)!=71 || !s.count())return false;
    ldb_full::MessageQueue::M105OriginalSpan fresh{};
    if(!s_pWriterChannel->commands->m105ReserveOriginal(p.span.reserved,fresh))return false;
    auto* dst=fresh.bytes+ldb_m108::Prefix;
    std::memcpy(dst+sizeof(s.header),s.bytes+sizeof(s.header),s.header.payloadBytes);
    s.bytes=dst;s.header.leaseId=ldb_m105_provenance::originalLeaseId(fresh.upload.slot,fresh.upload.generation);
    p.span=fresh;p.borrowed=nullptr;++s.bounced;return true;
  }
  static bool fail108(){
    auto& p=pending108();
    if(!p.failed){
      p.failed=true;p.stream={};
      if(p.borrowed){p.borrowed=nullptr;p.span={};}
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
      if(!healthy() || !detach111() || !s.seal(proof) ||
         !s_pWriterChannel->commands->m105PublishOriginal(p.span,proof))return fail108();
    }catch(...){return fail108();}
    if(auto mask=ldb_m100::features109(s.header.reserved)){
      struct Counts{uint64_t blocks=0,records=0,uploads=0,mixed=0,wide=0,packets=0,folded=0,paired=0,refs=0,saved=0,merged=0,direct=0,smallUpdates=0,hits=0,bounced=0;uint32_t epoch=0;};
      static Counts v;
      if(v.epoch!=proof.deviceEpoch){v={};v.epoch=proof.deviceEpoch;}
      ++v.blocks;v.records+=s.count();v.uploads+=s.updates;
      v.mixed+=bool(s.updates && s.count()>s.updates);v.wide+=s.wide;
      v.packets+=s.packets;v.folded+=s.folded;v.paired+=s.paired;
      v.refs+=s.refs;v.saved+=s.saved;v.merged+=s.merged;v.direct+=s.direct;v.smallUpdates+=s.smallUpdates;v.hits+=s.hits;v.bounced+=s.bounced;
      s={};
      if((v.blocks&0x3ffffu)==1)try{
        Logger::info("M109_SOURCE mask="+std::to_string(mask)+" epoch="+std::to_string(v.epoch)+
          " blocks="+std::to_string(v.blocks)+" records="+std::to_string(v.records)+
          " updates="+std::to_string(v.uploads)+" mixed="+std::to_string(v.mixed)+
          " wide="+std::to_string(v.wide)+" packets="+std::to_string(v.packets)+
          " folded="+std::to_string(v.folded)+" paired="+std::to_string(v.paired)+
          " refs="+std::to_string(v.refs)+" saved="+std::to_string(v.saved)+
          " merged="+std::to_string(v.merged)+" direct="+std::to_string(v.direct)+
          " small="+std::to_string(v.smallUpdates)+" hits="+std::to_string(v.hits)+
          " bounced="+std::to_string(v.bounced)+" mode111="+std::to_string(mode111())+" mode112="+std::to_string(mode112())+" continuous115="+std::to_string(continuous115()));
      }catch(...){}
      return true;
    }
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
