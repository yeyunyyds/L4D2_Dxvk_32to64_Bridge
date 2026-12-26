  static ldb_m116::Delta& delta116(){static ldb_m116::Delta v;return v;}
  static int mode116(){
    static const int mode=bridge_util::Config::getOption<int>("client.m116Mode",0);
    return mode;
  }
  static bool append116(ldb_m108::Stream& s,ldb_m100::Opcode op,const void* body,
      uint32_t bytes,const ldb_m101_callsite::Call& call){
    using Op=ldb_m100::Opcode;
    auto& d=delta116();
    const bool active=mode116()==2 && s.header.reserved==ldb_m100::Direct113;
    if(op==Op::Render106 || op==Op::Sampler106 || op==Op::Stage106)
      return d.append(s,op,body,bytes,call.recording116,active);
    if(op==Op::DrawIndexed)++d.totals.draws;
    if(active){
      switch(op){
        case Op::DrawIndexed:d.freeze();break;
        case Op::SetVSFloat: case Op::SetPSFloat: case Op::BindVB: case Op::BindIB:
        case Op::BindTexture: case Op::VS106: case Op::PS106: case Op::Decl106:
        case Op::NullTex106: case Op::NullVB106: case Op::NullIB106:break;
        default:d.boundary();break;
      }
    }
    return s.append(op,body,bytes,call.upload108,call.span109?call.vectors:nullptr);
  }
  static void present116() noexcept {
    auto& t=delta116().totals;
    if(++t.frames%120)return;
    const auto upstream=ldb_m116::upstream.exchange(0,std::memory_order_relaxed);
    if(t.records)try{
      Logger::info("M116_DELTA frames=120 mode="+std::to_string(mode116())+
        " setters="+std::to_string(t.setters+upstream)+" upstream="+std::to_string(upstream)+
        " same="+std::to_string(t.same)+" overwritten="+std::to_string(t.overwrites)+
        " blocked="+std::to_string(t.blocked)+" draws="+std::to_string(t.draws)+
        " records="+std::to_string(t.records));
    }catch(...){}
    t={};
  }
