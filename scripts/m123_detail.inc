// M123 uses the M117 window clock. Avoid logging, allocating, or updating
// shared counters inside a leased append. Phase times are inclusive wall time.
enum Part123 { LeaseIn, LeaseEmit, LeaseOut, LeaseMiss, ClockCost, SlowEnter,
  SlowBody, VLock, VUnlock, ILock, IUnlock, TextureApi, ShaderApi, GeometryApi,
  HEnter, HDecode, HUid, HResolve, HExecute, HRelease, PartCount };
inline constexpr const char* names123[]={"lease_in","lease_emit","lease_out","lease_miss",
  "clock_pair","slow_enter","slow_body","vb_lock","vb_unlock","ib_lock","ib_unlock",
  "texture_api","shader_api","geometry_api","host_enter","dx_decode","dx_uid",
  "dx_resolve","dx_execute","host_release"};
static_assert(sizeof(names123)/sizeof(*names123)==PartCount);
inline Counter parts123[PartCount];
inline std::atomic<uint64_t> upload123[2]{},work123[4]{};
inline std::atomic<unsigned> invalid123{0};
inline bool pick123() noexcept {
  if(!on())return false;
  static thread_local uint32_t seed=0xc451a76bu;
  seed=1664525u*seed+1013904223u;
  return (seed>>28)==0; // 1/16
}
struct Span123 {
  Part123 part;
  uint64_t start;
  Span123(Part123 p,bool sample) noexcept:part(p),start(sample?now():0){}
  ~Span123(){if(start)parts123[part].add(now()-start);}
};
struct Lease123 {
  uint64_t start=sampled()?now():0,enter=0,emitted=0;
  ~Lease123(){
    if(!start)return;
    const uint64_t end=now(),again=now();
    parts123[ClockCost].add(again-end);
    if(!emitted){parts123[LeaseMiss].add(end-start);return;}
    parts123[LeaseIn].add(enter-start);
    parts123[LeaseEmit].add(emitted-enter);
    parts123[LeaseOut].add(end-emitted);
  }
};
struct Slow123 {
  uint64_t start=pick123()?now():0,held=0;
  ~Slow123(){
    if(!held)return;
    const uint64_t end=now();
    parts123[SlowEnter].add(held-start);
    parts123[SlowBody].add(end-held);
  }
};
inline void host123(const int64_t* ticks,int64_t frequency) noexcept {
  const unsigned seq[]={0,1,6,2,3,4,5};
  if(frequency<=0 || ticks[0]<=0){++invalid123;return;}
  for(unsigned i=0;i<6;++i)
    if(ticks[seq[i+1]]<ticks[seq[i]]){++invalid123;return;}
  for(unsigned i=0;i<6;++i){
    const auto dt=ticks[seq[i+1]]-ticks[seq[i]];
    parts123[HEnter+i].add(uint64_t(double(dt)*1.e9/double(frequency)));
  }
}
inline std::string detail123(const char* side,uint64_t frame,uint32_t uid){
  std::string line=std::string("M123_DETAIL side=")+side+" frame="+std::to_string(frame)+
    " uid="+std::to_string(uid)+" invalid="+std::to_string(invalid123.exchange(0));
  if(side[0]=='c'){
    line+=" vb_bytes="+std::to_string(upload123[0].exchange(0))+
      " ib_bytes="+std::to_string(upload123[1].exchange(0));
    const char* keys[]={"hits","slow","draws","records"};
    for(unsigned i=0;i<4;++i)line+=" "+std::string(keys[i])+"="+std::to_string(work123[i].exchange(0));
  }
  for(unsigned i=0;i<PartCount;++i){
    auto& p=parts123[i];
    const auto n=p.calls.exchange(0),ns=p.ns.exchange(0),peak=p.peak.exchange(0);
    if(n || ns)line+=" "+std::string(names123[i])+"="+std::to_string(n)+","+
      std::to_string(ns)+","+std::to_string(peak);
  }
  return line+" complete=1";
}
