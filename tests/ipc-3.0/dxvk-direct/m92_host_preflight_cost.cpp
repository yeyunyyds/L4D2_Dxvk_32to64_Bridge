// SPDX-License-Identifier: MIT
// M92: same compiled public Host snapshot headers and same input records.
// ISOLATED x64 CPU preflight only. NOT an actual game, GPU or whole Host FPS.
#include "m80_host_shader_snapshot.h"
#include "c74_host_texture_snapshot.h"
#include "m89_v5_prefix_gate.h"
#include <windows.h>
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <string>
#include <unordered_map>
#include <vector>
#include <atomic>

template<class P> struct Lookup {
  std::unordered_map<uint32_t,P> values;
  mutable uint64_t finds=0;
  auto find(uint32_t id) const {++finds;return values.find(id);}
  auto end() const {return values.end();}
};
struct Maps {
  Lookup<IDirect3DResource9*> resources;
  Lookup<IDirect3DVertexShader9*> vs;
  Lookup<IDirect3DPixelShader9*> ps;
  uint64_t finds() const {return resources.finds+vs.finds+ps.finds;}
  void clear() {resources.finds=vs.finds=ps.finds=0;}
};
static void need(bool ok,const char* why) {
  if(!ok) {std::fprintf(stderr,"M92_FAIL_CLOSED %s\n",why);std::exit(2);}
}
static void append(std::vector<uint8_t>& b,uint16_t opcode,
                   const std::vector<uint32_t>& fields,uint32_t uid) {
  ldb_c45::Record h{opcode,ldb_c45::NativeLane,uid,2,
                    uint32_t(fields.size()*4)};
  auto pos=b.size();
  b.resize(pos+sizeof(h)+h.bytes);
  std::memcpy(b.data()+pos,&h,sizeof(h));
  if(h.bytes)std::memcpy(b.data()+pos+sizeof(h),fields.data(),h.bytes);
}
static std::vector<uint8_t> workload(uint32_t resources,bool withFloat,
                                     uint32_t& count,Maps& maps) {
  std::vector<uint8_t> b;
  uint32_t uid=1;
  for(uint32_t i=0;i<resources;++i) {
    const auto id=100+i;
    maps.resources.values[id]=reinterpret_cast<IDirect3DResource9*>(
      uintptr_t(0x10000+256*i));
    append(b,ldb_c61::Texture,{i%8,id},uid++);++count;
    append(b,ldb_c50::DrawPrimitive,{4,i,1},uid++);++count;
  }
  if(withFloat){
    append(b,ldb_s1v5::VertexConstF,{5,1,0,0,0,0},uid++);++count;
  }
  return b;
}
struct Result {
  bool valid=false, shader=false;
  uint32_t refs=0;
  uint64_t fingerprint=0,finds=0;
};
static Result evaluate(const std::vector<uint8_t>& raw,uint32_t count,
                       Maps& maps,bool optimized) {
  ldb_c53::Snapshot out{};
  const bool useV5=(!optimized ||
    ldb_m89::eligible(raw.data(),uint32_t(raw.size()),count)) &&
    ldb_m80::build(raw.data(),uint32_t(raw.size()),count,
                   maps.resources,maps.vs,maps.ps,out);
  const bool valid=useV5 || ldb_m74::build(raw.data(),
                     uint32_t(raw.size()),count,
                     maps.resources,maps.vs,maps.ps,out);
  uint64_t fnv=14695981039346656037ull;
  const auto mix=[&fnv](uint64_t v) {
    fnv=(fnv^v)*1099511628211ull;
  };
  mix(valid);mix(useV5);mix(out.count);
  for(uint32_t i=0;i<out.count;++i){
    mix(out.refs[i].id);
    mix(out.refs[i].kind);
  }
  return {valid,useV5,out.count,fnv,maps.finds()};
}
static double time_us() {
  static LARGE_INTEGER freq=[](){LARGE_INTEGER f;QueryPerformanceFrequency(&f);return f;}();
  LARGE_INTEGER now; QueryPerformanceCounter(&now);
  return double(now.QuadPart)*1000000.0/double(freq.QuadPart);
}
struct Trial{double usec=0;uint64_t finds=0;Result final;};
static Trial run(const std::vector<uint8_t>& bytes,uint32_t count,
                 Maps& maps,bool optimized,int n) {
  maps.clear();
  const double begin=time_us();
  Result x{};
  uint64_t checksum=0;
  for(int i=0;i<n;++i) {
    x=evaluate(bytes,count,maps,optimized);
    checksum^=x.fingerprint+uint64_t(i)*0x9e3779b97f4a7c15ULL;
  }
  const double duration=time_us()-begin;
  static volatile uint64_t observable=0;
  observable=observable^checksum;
  x.finds=maps.finds();
  return {duration,x.finds,x};
}
int main(){
  constexpr int Samples=6;
  constexpr int Iterations=6000;
  for(const int idCount:{2,24}){
    for(const bool hasFloat:{false,true}){
      Maps maps;
      uint32_t count=0;
      const auto raw=workload(uint32_t(idCount),hasFloat,count,maps);
      need(count>0 && count<=ldb_m89::MaxRecords,"native max records");
      maps.clear();auto a=evaluate(raw,count,maps,false);
      maps.clear();auto b=evaluate(raw,count,maps,true);
      need(a.valid && b.valid && a.shader==b.shader &&
           a.refs==b.refs && a.fingerprint==b.fingerprint,
           "M89 fastgate changed native Host snapshot semantics");
      need(a.shader==hasFloat,"M80 v5 work selection wrong");
      const uint64_t perOriginal=a.finds;
      const uint64_t perOptimized=b.finds;
      need(perOriginal==(hasFloat?idCount:2*idCount) &&
           perOptimized==uint64_t(idCount),
           "original x64 resource map search reduction inconsistent");
      // Preheat. Time only CPU preflight, do not include startup, shader,
      // receiver/GPU Present or Client IPC. Reverse order every pair.
      run(raw,count,maps,false,1200);
      run(raw,count,maps,true,1200);
      const std::string name=std::string(hasFloat?"v5_float_":"v4_no_float_")
                            +(idCount==2?"sparse":"dense");
      for(int round=0;round<Samples;++round) {
        const bool reversed=round%2;
        for(int seq=0;seq<2;++seq) {
          const bool opt=(seq==0)?reversed:!reversed;
          const auto t=run(raw,count,maps,opt,Iterations);
          need(t.final.valid && t.final.shader==hasFloat &&
               t.final.fingerprint==a.fingerprint,
               "M92 source result changed under timed native workload");
          need(t.finds==perOptimized*Iterations*(opt?1:0)+
                        perOriginal*Iterations*(!opt),
               "M92 actual cumulative map lookups changed");
          std::printf(
            "M92_HOST_PREFLIGHT {\"workload\":\"%s\",\"round\":%d,"
            "\"order\":%d,\"variant\":\"%s\",\"v5_hit\":%s,"
            "\"records\":%u,\"iterations\":%d,\"elapsed_us\":%.3f,"
            "\"map_find_calls\":%llu,\"result_fingerprint\":\"%016llx\","
            "\"total_host_cpu_us\":null,\"game_p99_ms\":null}\n",
            name.c_str(),round,seq,opt?"M89_fastgate":"M88_original",
            hasFloat?"true":"false",count,Iterations,t.usec,
            static_cast<unsigned long long>(t.finds),
            static_cast<unsigned long long>(t.final.fingerprint));
        }
      }
    }
  }
  std::puts("M92_SAME_DXVK_HEADER_SNAPSHOT_CPU_AB_BA_4_WORKLOADS_SIX_PAIRS_PASS");
  return 0;
}
