// SPDX-License-Identifier: MIT
#include "ldb_render.h"
#include <atomic>
#include <mutex>

namespace dxvk::hev2render {
struct Slot {
  uint64_t owner;
  void* device;
  LdbRenderSink sink;
  uint32_t active;
  bool closing;
};
static Slot slots[32]{};
static std::mutex gate;
static std::atomic<uint32_t> mask{0};
static uint64_t serial=0;
static void refresh() {
  uint32_t bits=0;
  for (auto& s:slots) if (!s.closing) bits|=s.sink.mask;
  mask.store(bits,std::memory_order_release);
}
struct Pair {
  Slot* list[32];
  unsigned count=0;
  uint64_t id=0;
  Pair(void* device,uint32_t bit) {
    std::lock_guard<std::mutex> lock(gate);
    if (serial==UINT64_MAX) return;
    for (auto& s:slots)
      if (s.device==device && !s.closing && (s.sink.mask&bit)) {
        ++s.active;
        list[count++]=&s;
      }
    if (count) id=++serial;
  }
  Pair(const Pair&)=delete;
  ~Pair() {
    std::lock_guard<std::mutex> lock(gate);
    for (unsigned i=0;i<count;++i) if (list[i]) --list[i]->active;
  }
  void send(LdbRenderEvent& e) {
    for (unsigned i=0;i<count;++i) if (auto* s=list[i]) {
      e.generation=s->sink.generation;
      try { s->sink.observe(s->sink.user,&e); }
      catch (...) {
        std::lock_guard<std::mutex> lock(gate);
        s->closing=true;
        --s->active;
        list[i]=nullptr;
        refresh();
      }
    }
  }
};
template<class State,class Call>
inline int32_t invoke(void* device,const State& state,uint32_t kind,uint32_t index,
                      void* src,void* dst,Call call) {
  const auto bit=LDB_RENDER_BIT(kind);
  if (!(mask.load(std::memory_order_acquire)&bit)) return call(0);
  Pair pair(device,bit);
  if (!pair.count) return call(0);
  auto emit=[&](uint32_t after,int32_t result){
    LdbRenderEvent e{};
    e.size=sizeof(e); e.kind=kind; e.index=index; e.device=device;
    e.operation=pair.id; e.source=src; e.destination=dst;
    e.after=after; e.result=result;
    e.depth=state.depthStencil.ptr();
    for (unsigned i=0;i<4;++i) e.targets[i]=state.renderTargets[i].ptr();
    e.textureCount=21;
    for (unsigned i=0;i<21;++i) e.textures[i]=state.textures[i];
    e.vertexDecl=state.vertexDecl.ptr();
    e.vertexShader=state.vertexShader.ptr();
    e.pixelShader=state.pixelShader.ptr();
    e.indices=state.indices.ptr();
    for (unsigned i=0;i<16;++i) {
      const auto& v=state.vertexBuffers[i];
      e.streams[i]={v.vertexBuffer.ptr(),v.offset,v.stride,state.streamFreq[i]};
    }
    pair.send(e);
  };
  emit(0,0);
  const auto hr=call(pair.id);
  emit(1,hr);
  return hr;
}
}
extern "C" uint32_t LdbHev2RegisterRenderV2(uint64_t owner,void* device,const LdbRenderSink* api) {
  using namespace dxvk::hev2render;
  if (!owner || !device || !api || api->size<sizeof(*api) || api->version!=2 ||
      !api->observe || !api->generation || !api->mask || api->mask>=LDB_RENDER_BIT(LDB_R_COUNT)) return 0;
  std::lock_guard<std::mutex> lock(gate);
  for (auto& s:slots) if (s.owner==owner && s.device==device) return 0;
  for (auto& s:slots) if (!s.owner) {
    s={owner,device,*api,0,false};
    refresh();
    return 1;
  }
  return 0;
}
extern "C" uint32_t LdbHev2ReleaseRenderV2(uint64_t owner,void* device) {
  using namespace dxvk::hev2render;
  if (!owner || !device) return 0;
  std::lock_guard<std::mutex> lock(gate);
  for (auto& s:slots) if (s.owner==owner && s.device==device) {
    s.closing=true;
    refresh();
    if (s.active) return 0;
    s={};
    return 1;
  }
  return 0;
}
