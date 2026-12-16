// Private matched build only. Extension records are singletons.
struct State106 { uint32_t a,b,c; };
struct Update106 { ResourceToken token; uint32_t offset,length,flags; };
constexpr uint32_t Chunk106=MaxPayload-sizeof(RecordHeader)-sizeof(Update106);
static_assert(sizeof(Update106)==28 && sizeof(State106)==12);
inline bool valid106(Opcode op,const void* payload,uint32_t bytes,uint32_t epoch){
  if(!payload)return false;
  if(op==Opcode::Update106){
    if(bytes<=sizeof(Update106))return false;
    Update106 u{};std::memcpy(&u,payload,sizeof(u));
    const auto kind=Kind(u.token.kind);
    return (kind==Kind::VertexBuffer || kind==Kind::IndexBuffer) &&
      validateToken(static_cast<const uint8_t*>(payload),kind,epoch) &&
      u.length==bytes-sizeof(u) && u.length<=Chunk106 &&
      u.offset<=UINT32_MAX-u.length && !(u.flags&~0xb800u) &&
      (u.flags&0x3000u)!=0x3000u;
  }
  if(bytes!=sizeof(State106))return false;
  State106 s{};std::memcpy(&s,payload,sizeof(s));
  switch(op){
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
