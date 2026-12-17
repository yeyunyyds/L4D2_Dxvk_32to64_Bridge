    auto& p=pending108();
    auto& s=p.stream;
    uint32_t first=uint32_t(s_cmdUID);
    uint64_t open113=0;unsigned opens113=0;
    try {
      if(p.failed || uint64_t(s_cmdUID)>UINT32_MAX-count || uint64_t(s_cmdCounter)>UINT64_MAX-count)
        throw std::runtime_error("M108 invalid cursor");
      // Time budget is checked on block open and every eighth record.
      const bool tick=!mode111() || !(s.count()&7u);
      const uint64_t now=!tick?s.opened:std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
      for(uint32_t i=0;i<count;++i){
        const auto& call=calls[i];
        auto& one=prepared109;
        if(!single109 && ldb_m101_callsite::prepare<true>(call,identity,authority,one)!=ldb_m101_callsite::Result::FastEligible)
          throw std::runtime_error("M108 prepare");
        const bool upload=one.opcode==ldb_m100::Opcode::Update106;
        const auto mask=m109Features();
        auto* loan=static_cast<Loan110*>(call.loan110);
        const bool tail=loan && loan->tail;
        if(tail && (mask!=71 || !upload || count!=1 || !loan->span.active ||
           loan->session!=authenticatedSession || loan->epoch!=authenticatedEpoch ||
           loan->owner!=&*q || loan->tail!=call.upload108 ||
           one.bytes!=ldb_m100::updateBytes106(loan->size)))
          throw std::runtime_error("M111 stale upload");
        const bool inPlace=tail && p.borrowed==loan;
        if(p.borrowed && !inPlace && !detach111())throw std::runtime_error("M111 move");
        const bool separate=(loan && !tail) || (upload && !(mask&4u));
        const uint32_t n=4+one.bytes;
        if(!inPlace && s.count() && (separate || s.due(now) || !s.room(n)) && !m108FlushLocked())
          throw std::runtime_error("M108 boundary");
        if(!s.count()){
          const auto start113=sample111?Clock111::now():Clock111::time_point{};
          if(!q->flush())throw std::runtime_error("M108 predecessor");
          const auto block=q->m105WriterQueueSequence();
          constexpr auto pre=ldb_m108::Prefix;
          const uint32_t cap=(mask&4u || n>4096u-pre-sizeof(ldb_m100::BlockHeader)-4)?ldb_m100::MaxBlockBytes:upload?uint32_t(sizeof(ldb_m100::BlockHeader))+4+n:4096u-pre;
          if(loan && !tail){
            if(!upload || mask!=31 || count!=1 || !loan->span.active || loan->owner!=&*q ||
               loan->session!=authenticatedSession || loan->epoch!=authenticatedEpoch ||
               loan->span.bytes+192!=call.upload108 || loan->span.reserved!=cap+pre ||
               one.bytes!=ldb_m100::updateBytes106(loan->size) || block==UINT64_MAX)
              throw std::runtime_error("M110 stale loan");
            p.span=loan->span;loan->span={};
          }else if(block==UINT64_MAX || !q->m105ReserveOriginal(cap+pre,p.span))
            throw std::runtime_error("M108 reserve");
          s.begin(p.span.bytes+pre,cap,identity,uint32_t(s_cmdUID),uint64_t(s_cmdCounter),block,
            ldb_m105_provenance::originalLeaseId(p.span.upload.slot,p.span.upload.generation),
            tick?now:std::chrono::duration_cast<std::chrono::microseconds>(
              std::chrono::steady_clock::now().time_since_epoch()).count());
          if(sample111){++opens113;open113+=std::chrono::duration_cast<std::chrono::nanoseconds>(Clock111::now()-start113).count();}
          static const int profile=bridge_util::Config::getOption<int>("client.m108Profile",0);
          s.header.reserved=mask==71?
            (mode112()?ldb_m100::Range112+mode112()-1:ldb_m100::Tag111):mask?((mask&8u?ldb_m100::Tag110:ldb_m100::Tag109)|mask):profile==2?ldb_m100::NoFnv108:
            profile==1?ldb_m100::Lite108:ldb_m100::Compact108;
          if(loan && !tail){
            s.header.reserved=ldb_m100::Tag110|63u;
            std::memset(s.bytes+sizeof(s.header)+4,0,8);s.header.payloadBytes=12;
          }
        }
        const auto* data=call.kind==ldb_m101_callsite::CallKind::Extended106?call.payload106:one.body.data();
        const uint32_t before=s.count();
        if(s.first+s.count()!=s_cmdUID || s.header.firstSequence+s.count()!=s_cmdCounter ||
           s.header.sessionNonce!=authenticatedSession || s.header.streamId!=authenticatedStream ||
           s.header.deviceEpoch!=authenticatedEpoch ||
           !(inPlace?s.commit111(loan->tail,loan->size,data):
             s.append(one.opcode,data,one.bytes,call.upload108,call.span109?call.vectors:nullptr)))
          throw std::runtime_error("M108 append");
        if(tail){
          if(inPlace)p.borrowed=nullptr;
          else q->m105CancelOriginal(loan->span);
          *loan={};
        }
        // A folded async call belongs to the last unpublished packet.
        if(s.count()!=before){++s_cmdUID;++s_cmdCounter;}
        else if(!i)first=uint32_t(s_cmdUID-1);
        if((separate || (inPlace && s.due(now)) || s.count()==ldb_m108::Limit) && !m108FlushLocked())
          throw std::runtime_error("M108 publish");
      }
    }catch(...){fail108();}
    s_pWriterChannel->pbCmdInProgress->store(false,std::memory_order_relaxed);
    s_commandOwned=false;
    if(p.failed)return Result::Failure;
    if(sample111){
      auto end111=Clock111::now();
      using Ns111=std::chrono::nanoseconds;
      static thread_local uint64_t samples=0,waitNs=0,writeNs=0,openNs=0,opens=0;
      opens+=opens113;openNs+=open113;
      waitNs+=std::chrono::duration_cast<Ns111>(locked111-start111).count();
      writeNs+=std::chrono::duration_cast<Ns111>(end111-locked111).count();
      if((++samples&1023u)==0)try{
        Logger::info("M111_CLIENT n=1024 lock_ns="+std::to_string(waitNs/1024)+
          " write_ns="+std::to_string(writeNs/1024)+" opens="+std::to_string(opens)+" open_ns="+std::to_string(opens?openNs/opens:0)+" epoch="+std::to_string(authenticatedEpoch));
        waitNs=writeNs=openNs=opens=0;
      }catch(...){}
    }
    firstUidOut=first;
    return Result::Success;
