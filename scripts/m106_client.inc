namespace hot106 {
using namespace ldb_m101_callsite;
using Op=ldb_m100::Opcode;
inline bool active(uint64_t device) {
  const auto& s=runtime();
  return s.enabled && device && s.identity.sourceDeviceIdentity==device &&
         s.drawMode.load(std::memory_order_acquire)==2;
}
template<class Bridge>
bool send(const Call* calls,uint32_t count) {
  auto& s=runtime();
  if(!ready())return false;
  const ResourceAuthority auth{&s.receipts,decltype(s.receipts)::resolveExisting};
  uint32_t uid=0;
  bool untouched=false;
  if(Bridge::m105SubmitOriginalTyped(s.identity.sessionNonce,s.identity.streamId,
        s.identity.deviceEpoch,calls,count,s.identity,auth,uid,&untouched)==bridge_util::Result::Success)
    return true;
  poison();return false;
}
template<class Bridge>
bool state(Op op,uint32_t a=0,uint32_t b=0,uint32_t c=0) {
  ldb_m100::State106 data{a,b,c};
  Call call{};call.kind=CallKind::Extended106;call.op106=op;
  call.payload106=reinterpret_cast<uint8_t*>(&data);call.bytes106=sizeof(data);
  return send<Bridge>(&call,1);
}
template<class Bridge>
bool bind(CallKind kind,uint32_t id,uint32_t stage=0,uint32_t offset=0,uint32_t stride=0) {
  Call call{};call.kind=kind;call.originalResourceId=id;
  call.streamOrStage=stage;call.offsetBytes=offset;call.strideBytes=stride;
  return send<Bridge>(&call,1);
}
template<class Bridge>
bool constants(CallKind kind,uint32_t start,const float* data,uint32_t n) {
  if(!data || !n || start>=256 || n>256-start)return false;
  Call list[16]{};
  uint32_t count=0;
  for(uint32_t i=0;i<n;i+=16) {
    auto& call=list[count++];call.kind=kind;call.startRegister=start+i;
    call.registerCount=n-i>16?16:n-i;call.vectors=data+4*i;
  }
  return send<Bridge>(list,count);
}
template<class Bridge>
bool upload(bool vertex,uint32_t id,uint32_t offset,const void* src,uint32_t n,uint32_t flags) {
  using namespace ldb_m100;
  if(!src || !n || offset>UINT32_MAX-n)return false;
  uint8_t chunk[sizeof(Update106)+Chunk106];
  Call call{};call.kind=CallKind::Extended106;call.op106=Op::Update106;
  call.kind106=vertex?Kind::VertexBuffer:Kind::IndexBuffer;
  call.originalResourceId=id;call.payload106=chunk;
  for(uint32_t i=0;i<n;) {
    const uint32_t len=n-i>Chunk106?Chunk106:n-i;
    // DISCARD renames the allocation only once. Subsequent ranges are disjoint.
    const uint32_t lockFlags=i && (flags&0x2000u)?(flags&~0x2000u)|0x1000u:flags;
    const Update106 u{{},offset+i,len,lockFlags};
    std::memcpy(chunk,&u,sizeof(u));
    std::memcpy(chunk+sizeof(u),static_cast<const uint8_t*>(src)+i,len);
    call.bytes106=updateBytes106(len);
    const uint32_t used=uint32_t(sizeof(u))+len;
    if(used!=call.bytes106)std::memset(chunk+used,0,call.bytes106-used);
    if(!send<Bridge>(&call,1))return false;
    i+=len;
  }
  return true;
}
template<class Bridge,class T>
bool fixed106(Op op,const T* src) {
  if(!src)return false;
  uint8_t data[sizeof(T)];std::memcpy(data,src,sizeof(T));
  Call c{};c.kind=CallKind::Extended106;c.op106=op;
  c.payload106=reinterpret_cast<uint8_t*>(&data);c.bytes106=sizeof(T);
  return send<Bridge>(&c,1);
}
template<class Bridge>
bool registers106(Op op,uint32_t start,const void* data,uint32_t n) {
  if(!data || !n || start>=16 || n>16-start)return false;
  const uint32_t size=n*((op==Op::VSI106 || op==Op::PSI106)?16:4);
  uint32_t words[66]={start,n};
  std::memcpy(words+2,data,size);
  Call c{};c.kind=CallKind::Extended106;c.op106=op;
  c.payload106=reinterpret_cast<uint8_t*>(words);c.bytes106=8+size;
  return send<Bridge>(&c,1);
}
template<unsigned N,class Bridge>
bool indexed106(Op op,uint32_t index,const void* src) {
  if(!src)return false;
  uint32_t data[N+1];data[0]=index;
  std::memcpy(data+1,src,N*4);
  return fixed106<Bridge>(op,&data);
}
} // namespace hot106
