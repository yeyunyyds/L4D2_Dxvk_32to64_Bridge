  static bool continuous115(){
    static const int enabled=bridge_util::Config::getOption<int>("client.m115Continuous",0);
    return enabled==1 && mode112()==4 && m109Features()==71;
  }

  // The caller holds the channel ticket. No rollover, allocation, publish,
  // loan migration, or external lifetime transition is allowed here.
  static bool append115(const ldb_m101_callsite::Call& call,
      const ldb_m101_callsite::TrustedIdentity& id,
      const ldb_m101_callsite::ResourceAuthority& authority,uint32_t& uid){
    using K=ldb_m101_callsite::CallKind;
    using Op=ldb_m100::Opcode;
    auto& p=pending108();
    auto& stream=p.stream;
    const auto n=stream.count();
    const auto& h=stream.header;
    if(!n || n>=ldb_m108::Limit-1 || p.failed || p.borrowed || !p.span.active ||
       h.reserved!=ldb_m100::Direct113 || call.loan110 || call.upload108 ||
       h.sessionNonce!=id.sessionNonce || h.streamId!=id.streamId || h.deviceEpoch!=id.deviceEpoch ||
       s_cmdUID>=UINT32_MAX || s_cmdCounter>=UINT32_MAX ||
       stream.first+n!=s_cmdUID || h.firstSequence+n!=s_cmdCounter ||
       !healthy() || !m105OriginalResetWriterBarrier().admitTypedPublicationUnderWriterLock() ||
       s_pWriterChannel->pbCmdInProgress->load(std::memory_order_acquire))return false;
    if(!(n&7u) && stream.due(std::chrono::duration_cast<std::chrono::microseconds>(
       std::chrono::steady_clock::now().time_since_epoch()).count()))return false;
    if(call.kind==K::Extended106){
      if(call.op106==Op::Update106 || call.bytes106!=sizeof(ldb_m100::State106) ||
         !ldb_m100::valid106(call.op106,call.payload106,call.bytes106,id.deviceEpoch) ||
         !stream.append(call.op106,call.payload106,call.bytes106))return false;
    }else if(call.kind==K::DrawIndexed){
      const auto& draw=call.indexed;
      if(draw.primitiveType!=4 || !draw.numVertices || !draw.primitiveCount ||
         !stream.append(Op::DrawIndexed,&draw,sizeof(draw)))return false;
    }else if(call.span109 && (call.kind==K::SetVSFloat || call.kind==K::SetPSFloat)){
      if(!call.vectors || !call.registerCount || call.registerCount>256 ||
         call.startRegister>256-call.registerCount)return false;
      const ldb_m100::FloatRange range{uint16_t(call.startRegister),uint16_t(call.registerCount)};
      if(!stream.append(call.kind==K::SetVSFloat?Op::SetVSFloat:Op::SetPSFloat,
         &range,4+16*call.registerCount,nullptr,call.vectors))return false;
    }else{
      ldb_m101_callsite::Prepared one;
      if(ldb_m101_callsite::prepare<true>(call,id,authority,one)!=ldb_m101_callsite::Result::FastEligible ||
         !stream.append(one.opcode,one.body.data(),one.bytes))return false;
    }
    uid=uint32_t(s_cmdUID);
    ++s_cmdUID;++s_cmdCounter;
    return true;
  }
