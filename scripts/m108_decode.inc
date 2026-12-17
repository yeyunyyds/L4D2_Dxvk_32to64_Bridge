  const bool compact=header.reserved!=0;
  const bool checkHash=header.reserved!=NoFnv108 && header.reserved!=Lite112 && header.reserved!=Direct113 && header.reserved!=BatchTag114;
  uint32_t first=0;
  if(compact){
    if(header.payloadBytes<4)return Delivery::PreflightRejectedNoEffects;
    std::memcpy(&first,payload,4);
    if(first>UINT32_MAX-header.recordCount)return Delivery::PreflightRejectedNoEffects;
    const bool direct=(features109(header.reserved)&32u)!=0;
    const size_t prefix=direct?12:4;
    if(direct && (header.payloadBytes<12 || header.recordCount!=1 ||
        std::memcmp(payload+4,"\0\0\0\0\0\0\0\0",8)))return Delivery::PreflightRejectedNoEffects;
    if(!checkHash)pos=4;
    for(;pos<prefix;++pos){hash^=payload[pos];hash*=16777619u;}
  }
  for(uint32_t i=0;i<header.recordCount;++i){
    size_t head=compact?4:sizeof(RecordHeader);
    if(header.payloadBytes-pos<head)return Delivery::PreflightRejectedNoEffects;
    RecordHeader rec{};
    if(compact){
      uint16_t pair[2];std::memcpy(pair,payload+pos,4);
      if((features109(header.reserved)&32u) && Opcode(pair[0])!=Opcode::Update106)
        return Delivery::PreflightRejectedNoEffects;
      if(pair[0]>=0x1110u && pair[0]<=0x1113u){
        const uint32_t pad=4u*(pair[0]-0x1110u);
        if(features109(header.reserved)!=71 || pad>header.payloadBytes-pos-head ||
           std::memcmp(payload+pos+head,"\0\0\0\0\0\0\0\0\0\0\0\0",pad))
          return Delivery::PreflightRejectedNoEffects;
        head+=pad;pair[0]=uint16_t(Opcode::Update106);
      }
      rec.opcode=pair[0];rec.uid=first+i;rec.lane=Lane;
      rec.payloadBytes=Opcode(rec.opcode)==Opcode::Render106?4u:pair[1];
      if(rec.payloadBytes%4)return Delivery::PreflightRejectedNoEffects;
    }else std::memcpy(&rec,payload+pos,sizeof(rec));
    if(rec.lane!=Lane || rec.flags!=0 ||
       rec.payloadBytes>header.payloadBytes-pos-head)return Delivery::PreflightRejectedNoEffects;
    const uint8_t* body=payload+pos+head;
    const bool render=compact && Opcode(rec.opcode)==Opcode::Render106;
