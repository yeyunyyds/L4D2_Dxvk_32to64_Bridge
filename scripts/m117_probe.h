// SPDX-License-Identifier: MIT
#pragma once
#include <atomic>
#include <chrono>
#include <cstdint>
#include <mutex>
#include <string>

// No shared memory or wire changes. MSVC steady_clock uses machine-wide QPC.
namespace ldb117 {
enum Metric { Response, QueryWait, QueryApi, QueryBackend, DeviceLock, Draw, State,
  Binding, Constants, Credit, Pool, Empty, Typed, Legacy, Present, Publish, Count };
inline constexpr const char* labels[]={"reply","query_wait","query_api","query_backend",
  "device_lock","draw","state","binding","constants","credit","pool","empty",
  "typed","legacy","present","publish"};
struct Counter {
  std::atomic<uint64_t> calls{0},ns{0},peak{0};
  void add(uint64_t dt) noexcept {
    calls.fetch_add(1,std::memory_order_relaxed);
    ns.fetch_add(dt,std::memory_order_relaxed);
    auto v=peak.load(std::memory_order_relaxed);
    while(v<dt && !peak.compare_exchange_weak(v,dt,std::memory_order_relaxed)){}
  }
};
inline Counter data[Count];
inline std::atomic<bool> enabled{false};
inline thread_local bool deviceReader=false;
inline std::atomic<uint32_t> flushes{0},pending{0};
inline bool on() noexcept {return enabled.load(std::memory_order_relaxed);}
inline uint64_t now() noexcept {
  return uint64_t(std::chrono::duration_cast<std::chrono::nanoseconds>(
    std::chrono::steady_clock::now().time_since_epoch()).count());
}
inline bool sampled() noexcept {
  if(!on())return false;
  static thread_local uint32_t seed=0xaf2c5821u;
  seed=1664525u*seed+1013904223u;
  return (seed>>23)==0;
}
struct Scope {
  Metric metric;
  uint64_t begin;
  explicit Scope(Metric m,bool active=on()) noexcept:metric(m),begin(active?now():0){}
  void finish() noexcept {
    if(begin){const auto dt=now()-begin;begin=0;data[metric].add(dt);}
  }
  ~Scope(){finish();}
};
template<class Emit>
void mark(const char* side,uint32_t uid,uint64_t stamp,Emit emit) noexcept {
  if(!on())return;
  try{
    static std::mutex guard;
    static uint64_t frames=0,last=0;
    std::lock_guard<std::mutex> hold(guard);
    if(++frames!=1 && frames%120!=0)return;
    std::string line=std::string("M117_WINDOW side=")+side+" frame="+std::to_string(frames)+
      " uid="+std::to_string(uid)+" stamp_ns="+std::to_string(stamp)+
      " elapsed_ns="+std::to_string(last && stamp>last?stamp-last:0)+
      " flush="+std::to_string(flushes.exchange(0))+" pending="+std::to_string(pending.exchange(0));
    last=stamp;
    for(unsigned i=0;i<Count;++i){
      auto& v=data[i];
      auto n=v.calls.exchange(0),ns=v.ns.exchange(0),peak=v.peak.exchange(0);
      if(n || ns)line+=" "+std::string(labels[i])+"="+std::to_string(n)+","+
        std::to_string(ns)+","+std::to_string(peak);
    }
    emit(line);
  }catch(...){}
}
}
