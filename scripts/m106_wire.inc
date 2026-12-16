// Private matched build only. Extension records are singletons.
struct State106 { uint32_t a,b,c; };
struct Update106 { ResourceToken token; uint32_t offset,length,flags; };
constexpr uint32_t Chunk106=MaxPayload-sizeof(RecordHeader)-sizeof(Update106);
static_assert(sizeof(Update106)==28 && sizeof(State106)==12);
// The outer FIFO measures bodies in DWORDs. Only the inner length reaches Lock.
constexpr uint32_t updateBytes106(uint32_t length) {
  return uint32_t(sizeof(Update106))+((length+3u)&~3u);
}
static_assert(Chunk106%4==0 && updateBytes106(Chunk106)+sizeof(RecordHeader)==MaxPayload);
inline bool valid106(Opcode op,const void* payload,uint32_t bytes,uint32_t epoch){
  if(!payload)return false;
  if(op==Opcode::Update106){
    if(bytes<=sizeof(Update106))return false;
    Update106 u{};std::memcpy(&u,payload,sizeof(u));
    if(!u.length || u.length>Chunk106 || bytes!=updateBytes106(u.length))return false;
    for(uint32_t i=uint32_t(sizeof(u))+u.length;i<bytes;i++)
      if(static_cast<const uint8_t*>(payload)[i])return false;
    const auto kind=Kind(u.token.kind);
    return (kind==Kind::VertexBuffer || kind==Kind::IndexBuffer) &&
      validateToken(static_cast<const uint8_t*>(payload),kind,epoch) &&
      u.offset<=UINT32_MAX-u.length && !(u.flags&~0xb800u) &&
      (u.flags&0x3000u)!=0x3000u;
  }
  if(op==Opcode::Viewport106)return bytes==24;
  if(op==Opcode::Scissor106)return bytes==16;
  if(op==Opcode::VSI106 || op==Opcode::PSI106 || op==Opcode::VSB106 || op==Opcode::PSB106){
    if(bytes<8)return false;
    uint32_t h[2];std::memcpy(h,payload,8);
    return h[0]<16 && h[1] && h[1]<=16-h[0] &&
      bytes==8+h[1]*((op==Opcode::VSI106 || op==Opcode::PSI106)?16:4);
  }
  if(op==Opcode::Transform106 || op==Opcode::Clip106){
    if(bytes!=(op==Opcode::Clip106?20u:68u))return false;
    uint32_t index;std::memcpy(&index,payload,4);
    if(op==Opcode::Clip106)return index<32;
    return index==2 || index==3 || (index>=16 && index<=23) || (index>=256 && index<=511);
  }
  if(bytes!=sizeof(State106))return false;
  State106 s{};std::memcpy(&s,payload,sizeof(s));
  switch(op){
    case Opcode::RT106:return s.b<4 && !s.c;
    case Opcode::OtherTex106:return s.a && (s.b<16 || (s.b>=256 && s.b<=260)) &&
        (s.c==3 || s.c==4 || s.c==5);
    case Opcode::Depth106:case Opcode::Fvf106:case Opcode::VS106:case Opcode::PS106:case Opcode::Decl106:return !s.b && !s.c;
    case Opcode::Render106:return s.a>0 && s.a<=209 && !s.c;
    case Opcode::Sampler106:return (s.a<16 || (s.a>=256 && s.a<=260)) && s.b>0 && s.b<=13;
    case Opcode::Stage106:return s.a<8 && s.b>0 && s.b<=32;
    case Opcode::Freq106:return s.a<16 && !s.c;
    case Opcode::NullTex106:return (s.a<16 || (s.a>=256 && s.a<=260)) && !s.b && !s.c;
    case Opcode::NullVB106:return s.a<16;
    case Opcode::NullIB106:return !s.a && !s.b && !s.c;
    default:return false;
  }
}
