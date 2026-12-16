    auto& p=pending108();
    auto& s=p.stream;
    const uint32_t first=uint32_t(s_cmdUID);
    try {
      if(p.failed || uint64_t(s_cmdUID)>UINT32_MAX-count || uint64_t(s_cmdCounter)>UINT64_MAX-count)
        throw std::runtime_error("M108 invalid cursor");
      const uint64_t now=std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count();
      for(uint32_t i=0;i<count;++i){
        const auto& call=calls[i];
        auto& one=prepared109;
        if(!single109 && ldb_m101_callsite::prepare<true>(call,identity,authority,one)!=ldb_m101_callsite::Result::FastEligible)
          throw std::runtime_error("M108 prepare");
        const bool upload=one.opcode==ldb_m100::Opcode::Update106;
        const auto mask=m109Features();
        const bool separate=upload && !(mask&4u);
        const uint32_t n=4+one.bytes;
        if(s.count() && (separate || s.due(now) || !s.room(n)) && !m108FlushLocked())
          throw std::runtime_error("M108 boundary");
        if(!s.count()){
          if(!q->flush())throw std::runtime_error("M108 predecessor");
          const auto block=q->m105WriterQueueSequence();
          constexpr auto pre=ldb_m108::Prefix;
          const uint32_t cap=(mask&4u || n>4096u-pre-sizeof(ldb_m100::BlockHeader)-4)?ldb_m100::MaxBlockBytes:upload?uint32_t(sizeof(ldb_m100::BlockHeader))+4+n:4096u-pre;
          if(block==UINT64_MAX || !q->m105ReserveOriginal(cap+pre,p.span))
            throw std::runtime_error("M108 reserve");
          s.begin(p.span.bytes+pre,cap,identity,uint32_t(s_cmdUID),uint64_t(s_cmdCounter),block,
            ldb_m105_provenance::originalLeaseId(p.span.upload.slot,p.span.upload.generation),now);
          static const int profile=bridge_util::Config::getOption<int>("client.m108Profile",0);
          s.header.reserved=mask?(ldb_m100::Tag109|mask):profile==2?ldb_m100::NoFnv108:
            profile==1?ldb_m100::Lite108:ldb_m100::Compact108;
        }
        const auto* data=call.kind==ldb_m101_callsite::CallKind::Extended106?call.payload106:one.body.data();
        if(s.first+s.count()!=s_cmdUID || s.header.firstSequence+s.count()!=s_cmdCounter ||
           s.header.sessionNonce!=authenticatedSession || s.header.streamId!=authenticatedStream ||
           s.header.deviceEpoch!=authenticatedEpoch || !s.append(one.opcode,data,one.bytes,call.upload108,call.span109?call.vectors:nullptr))
          throw std::runtime_error("M108 append");
        ++s_cmdUID;++s_cmdCounter;
        if((separate || s.count()==ldb_m108::Limit) && !m108FlushLocked())
          throw std::runtime_error("M108 publish");
      }
    }catch(...){fail108();}
    s_pWriterChannel->pbCmdInProgress->store(false,std::memory_order_relaxed);
    s_commandOwned=false;
    if(p.failed)return Result::Failure;
    firstUidOut=first;
    return Result::Success;
