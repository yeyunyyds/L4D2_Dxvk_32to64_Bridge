  static bool mode120(){
    static const bool on=bridge_util::Config::getOption<bool>("client.m120Lease",false)
      && !bridge_util::Config::getOption<bool>("client.m119Probe",false)
      && !continuous115() && !mode116() && mode112()==4 && m109Features()==71;
    return on;
  }
  // Grant only from the locked path. No other Writer entry may retain it.
  // The open span, cursor and reset barrier are invariant until revocation.
  template<class Emit>
  static bool try120(const ldb_m101_callsite::TrustedIdentity& id,uint32_t& uid,Emit emit){
    if(!mode120() || s_commandOwned || !s_pWriterChannel)return false;
    auto& lease=s_pWriterChannel->m_mutex.lease120;
    LdbLease120::Scope scope(lease);
    if(!scope.held)return false;
    auto& stream=pending108().stream;
    const auto n=stream.count();
    const auto& h=stream.header;
    if(n>=ldb_m108::Limit-1 || !healthy() || h.sessionNonce!=id.sessionNonce ||
       h.streamId!=id.streamId || h.deviceEpoch!=id.deviceEpoch ||
       !id.negotiatedFullV1 || !id.sourceDeviceIdentity)return false;
    if(!(n&7u) && stream.due(std::chrono::duration_cast<std::chrono::microseconds>(
        std::chrono::steady_clock::now().time_since_epoch()).count()))return false;
    if(!emit(stream))return false;
    uid=uint32_t(s_cmdUID);
    ++s_cmdUID;++s_cmdCounter;++lease.hits;
    return true;
  }
  static bool scalar120(const ldb_m101_callsite::TrustedIdentity& id,
                        ldb_m100::Opcode op,const ldb_m100::State106& data){
    uint32_t uid;
    return try120(id,uid,[&](ldb_m108::Stream& stream){
      using Op=ldb_m100::Opcode;
      if(!ldb_m100::valid106(op,&data,sizeof(data),id.deviceEpoch) ||
         !stream.append(op,&data,sizeof(data)))return false;
      if(op==Op::Render106 || op==Op::Sampler106 || op==Op::Stage106)
        ++delta116().totals.setters;
      return true;
    });
  }
  static bool floats120(const ldb_m101_callsite::TrustedIdentity& id,
      ldb_m101_callsite::CallKind kind,uint32_t start,const float* data,uint32_t count){
    uint32_t uid;
    return try120(id,uid,[&](ldb_m108::Stream& stream){
      using K=ldb_m101_callsite::CallKind;
      using Op=ldb_m100::Opcode;
      if(kind!=K::SetVSFloat && kind!=K::SetPSFloat)return false;
      const ldb_m100::FloatRange range{uint16_t(start),uint16_t(count)};
      return stream.append(kind==K::SetVSFloat?Op::SetVSFloat:Op::SetPSFloat,
                          &range,4+16*count,nullptr,data);
    });
  }
  static bool mapped120(const ldb_m101_callsite::TrustedIdentity& id,
      const ldb_m101_callsite::ResourceAuthority& auth,const ldb_m101_callsite::Call& call,uint32_t& uid){
    using K=ldb_m101_callsite::CallKind;
    if(call.kind==K::Extended106 || call.loan110 || call.upload108 || call.span109)return false;
    return try120(id,uid,[&](ldb_m108::Stream& stream){
      if(call.kind==K::DrawIndexed){
        const auto& d=call.indexed;
        if(d.primitiveType!=4 || !d.numVertices || !d.primitiveCount ||
           !stream.append(ldb_m100::Opcode::DrawIndexed,&d,sizeof(d)))return false;
        ++delta116().totals.draws;
        return true;
      }
      ldb_m101_callsite::Prepared one;
      return ldb_m101_callsite::prepare<true>(call,id,auth,one)==ldb_m101_callsite::Result::FastEligible
        && stream.append(one.opcode,one.body.data(),one.bytes);
    });
  }
