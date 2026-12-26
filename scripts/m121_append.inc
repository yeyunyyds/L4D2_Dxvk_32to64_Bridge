  static bool mode121(){
    static const bool enabled=bridge_util::Config::getOption<bool>("client.m121Inline",false) && mode120();
    return enabled;
  }
  struct Counts121 {uint32_t binds=0,cached=0,draws=0;};
  static Counts121& counts121(){static Counts121 c;return c;}

  // Inside the M120 lease only. Do not borrow a resource pointer across calls.
  template<class Receipts>
  static bool bind121(const ldb_m101_callsite::TrustedIdentity& id,Receipts& receipts,
      ldb_m101_callsite::CallKind k,uint32_t source,uint32_t stage,uint32_t offset,uint32_t stride){
    using K=ldb_m101_callsite::CallKind;
    using Op=ldb_m100::Opcode;
    using Kind=ldb_m100::Kind;
    uint32_t uid;
    return try120(id,uid,[&](ldb_m108::Stream& stream){
      Kind expected;
      switch(k){
        case K::SetTexture:if(stage>=16)return false;expected=Kind::Texture2D;break;
        case K::SetStreamSource:
          if(stage>=16 || !stride || stride>4096)return false;
          expected=Kind::VertexBuffer;break;
        case K::SetIndices:expected=Kind::IndexBuffer;break;
        default:return false;
      }
      ldb_m100::ResourceToken token{};
      bool hit=false;
      if(!receipts.lookup121(id,source,expected,token,hit))return false;
      if(k==K::SetTexture){
        const ldb_m100::BindTexture data{token,stage};
        if(!stream.append(Op::BindTexture,&data,sizeof(data)))return false;
      }else if(k==K::SetStreamSource){
        const ldb_m100::BindVB data{token,stage,offset,stride};
        if(!stream.append(Op::BindVB,&data,sizeof(data)))return false;
      }else{
        const ldb_m100::BindIB data{token};
        if(!stream.append(Op::BindIB,&data,sizeof(data)))return false;
      }
      auto& c=counts121();++c.binds;c.cached+=hit;
      return true;
    });
  }
  // Called after the original mode, device and geometry admission checks.
  static bool draw121(const ldb_m101_callsite::TrustedIdentity& id,
                      const ldb_m100::DrawIndexed& draw,uint32_t& uid){
    return try120(id,uid,[&](ldb_m108::Stream& stream){
      if(!stream.append(ldb_m100::Opcode::DrawIndexed,&draw,sizeof(draw)))return false;
      ++delta116().totals.draws;++counts121().draws;
      return true;
    });
  }
