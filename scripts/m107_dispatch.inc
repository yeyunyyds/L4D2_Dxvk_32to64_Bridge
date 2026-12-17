  if(times111)mark111(2);
  // The tagged interface is implemented by this DXVK build only.
  struct DeviceRef {
    IDirect3DDevice9Ex* value=nullptr;
    ~DeviceRef() { if(value)value->Release(); }
  } owner;
  if(FAILED(device->QueryInterface(ldb_c45::DeviceMarker,
       reinterpret_cast<void**>(&owner.value))) || !owner.value)
    return Delivery::PreflightRejectedNoEffects;
  auto* native=static_cast<dxvk::D3D9DeviceEx*>(owner.value);
  try {
    auto consume111=[&](IUnknown* const* objects111){
      if(times111)mark111(3);
      const auto state111=native->M107Consume(decoded.records.data(),objects111,decoded.count,
        results,executed,(features109(trusted->reserved)&2u)!=0);
      if(times111)mark111(4);
      return state111;
    };
    // Avoid constructing any pin table for a single resource-free instruction.
    if(decoded.count==1) {
      const auto op=decoded.records[0].opcode;
      if(op==Opcode::Packet110 || op==Opcode::DrawIndexed || op==Opcode::SetVSFloat || op==Opcode::SetPSFloat ||
         op==Opcode::Render106 || op==Opcode::Sampler106 || op==Opcode::Stage106) {
        IUnknown* none=nullptr;
        return consume111(&none);
      }
    }
    const bool reuse112=trusted->reserved==Fast112 || trusted->reserved==Lite112 || trusted->reserved==Direct113 || trusted->reserved==BatchTag114;
    // One-based indices only live as long as this batch's scoped pins.
    uint32_t seen112[16]{};
    ScopedPins pins(provider);
    IUnknown* objects[MaxRecords];
    for(uint32_t i=0;i<decoded.count;++i) {
      const auto& r=decoded.records[i];
      if(!range112 && i && r.uid<=decoded.records[i-1].uid)return Delivery::PreflightRejectedNoEffects;
      auto*& obj=objects[i];
      obj=nullptr;
      switch(r.opcode) {
        case Opcode::BindVB: case Opcode::BindIB: case Opcode::BindTexture: case Opcode::Update106: {
          ResourceToken t;std::memcpy(&t,r.payload,sizeof(t));
          if(reuse112){
            auto& prev=seen112[t.slot&15u];
            if(prev && !std::memcmp(decoded.records[prev-1].payload,&t,sizeof(t))){
              obj=objects[prev-1];
              if(times111)++times111[9];
              break;
            }
            prev=i+1;
          }
          auto& pin=pins.values[pins.count++];
          if(!pinResource(provider,t,device,pin,*trusted))return Delivery::PreflightRejectedNoEffects;
          obj=pin.typed?pin.typed:pin.providerRef;
          break;
        }
        case Opcode::VS106: case Opcode::PS106: case Opcode::Decl106:
        case Opcode::RT106: case Opcode::Depth106: case Opcode::OtherTex106: {
          State106 s;std::memcpy(&s,r.payload,sizeof(s));
          if(!s.a)break;
          if(!lookup106 || !(obj=lookup106(device,uint16_t(r.opcode),s.a)))
            return Delivery::PreflightRejectedNoEffects;
          if(r.opcode==Opcode::RT106 || r.opcode==Opcode::Depth106 || r.opcode==Opcode::OtherTex106) {
            auto type=r.opcode==Opcode::OtherTex106?D3DRESOURCETYPE(s.c):D3DRTYPE_SURFACE;
            if(static_cast<IDirect3DResource9*>(obj)->GetType()!=type)
              return Delivery::PreflightRejectedNoEffects;
          }
          break;
        }
        default:break;
      }
    }
    return consume111(objects);
  } catch(...) {
    return Delivery::PartialExecutionStopNoReplay;
  }
}
