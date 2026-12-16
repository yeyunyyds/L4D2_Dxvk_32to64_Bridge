  const bool compact=header.reserved!=0;
  const bool checkHash=header.reserved!=NoFnv108;
  uint32_t first=0;
  if(compact){
    if(header.payloadBytes<4)return Delivery::PreflightRejectedNoEffects;
    std::memcpy(&first,payload,4);
    if(first>UINT32_MAX-header.recordCount)return Delivery::PreflightRejectedNoEffects;
    if(!checkHash)pos=4;
    for(;pos<4;++pos){hash^=payload[pos];hash*=16777619u;}
  }
  for(uint32_t i=0;i<header.recordCount;++i){
    const size_t head=compact?4:sizeof(RecordHeader);
    if(header.payloadBytes-pos<head)return Delivery::PreflightRejectedNoEffects;
    RecordHeader rec{};
    if(compact){
      uint16_t pair[2];std::memcpy(pair,payload+pos,4);
      rec.opcode=pair[0];rec.uid=first+i;rec.lane=Lane;
      rec.payloadBytes=Opcode(rec.opcode)==Opcode::Render106?4u:pair[1];
      if(rec.payloadBytes%4)return Delivery::PreflightRejectedNoEffects;
    }else std::memcpy(&rec,payload+pos,sizeof(rec));
    if(rec.lane!=Lane || rec.flags!=0 ||
       rec.payloadBytes>header.payloadBytes-pos-head)return Delivery::PreflightRejectedNoEffects;
    const uint8_t* body=payload+pos+head;
    const bool render=compact && Opcode(rec.opcode)==Opcode::Render106;
