// SPDX-License-Identifier: MIT
// g++ -std=c++17 -Itests/hev2_gpu_mocks -Iplugins/sdk/v2 tests/hev2_gpu.cpp
#include "../plugins/backend/hev2_gpu.h"
#ifdef NDEBUG
#undef NDEBUG
#endif
#include <cassert>
#include "ldb_history.h"
using namespace ldb_gpu;
static bool locked,flushed;
static int ready=1,submitted,destroyed,submitRc;
static int waitRc,waits,createRc,created;
static uint32_t waited;
static bool supported;
static unsigned pinned,epoch=1;
static bool stopped=false,eligible=true;
static unsigned recoveries=0;
struct Vk : GuardDevice {
  bool guardQueue(bool stop) override {
    if (stop) { assert(locked); stopped=true; }
    return !stopped;
  }
  bool canTransfer(void* pin) override {return eligible && pin==this;}
  void* pin(IDirect3DSurface9*,uint64_t h,uint64_t* id,uint64_t* gen) override {
    assert(h==123 && !locked && flushed);
    *id=99; *gen=epoch; ++pinned; return this;
  }
  void drop(void* p) override { assert(p==this && pinned && !locked); --pinned; }
  void lockDevice() override {assert(false);}
  void unlockDevice() override {assert(false);}
  bool waitResource(IDirect3DResource9*,uint32_t) override {assert(false); return false;}
  HRESULT createImage(const void*,IDirect3DResource9**) override {return E_ABORT;}
  void flush() override {assert(false);}
  void handles(void** i,void** p,void** d) override { *i=*p=*d=this; }
  void queue(void** q,uint32_t* i,uint32_t* f) override {*q=this; *i=0; *f=3;}
  void transition(void*,const void*,uint32_t,uint32_t) override {assert(false);}
  void prepareRead() override {assert(!locked); flushed=true;}
  void lockQueue() override {assert(!locked && flushed); locked=true;}
  void unlockQueue() override {assert(locked); locked=false; flushed=false;}
} vk;
struct Dev : IDirect3DDevice9 {
  HRESULT QueryInterface(const GUID& id,void** result) override {
    assert(!locked && (id.a==guardId.a || id.a==pinId.a || id.a==deviceId.a || id.a==readId.a));
    if (id.a==readId.a && !supported) { *result=nullptr; return E_NOINTERFACE; }
    *result=static_cast<Device*>(&vk); vk.AddRef(); return S_OK;
  }
} dev,another;
struct Tex : Texture {
  HRESULT image(uint64_t* image,uint32_t* layout,ImageInfo* info) override {
    assert(!locked && flushed && info->type==14);
    *image=123; *layout=2; info->height=10; info->width=20;
    info->layers=info->mips=1;
    return S_OK;
  }
} tex;
struct Surface : IDirect3DSurface9 {
  uint32_t pool=0;
  HRESULT GetDevice(IDirect3DDevice9** d) override { *d=&dev; dev.AddRef(); return S_OK; }
  uint32_t GetType() override {return D3DRTYPE_SURFACE;}
  HRESULT GetDesc(D3DSURFACE_DESC* d) override {*d={20,10,pool,21}; return S_OK;}
  HRESULT QueryInterface(const GUID& id,void** result) override {
    assert(!locked && !pool && id.a==0xd56344f5);
    *result=static_cast<Texture*>(&tex); tex.AddRef(); return S_OK;
  }
} surface;
static int secondRc,thirdRc,failSecond,failThird;
static bool roundMode;
static uint64_t busy;
static int32_t status(void*,uint64_t f) {return f==busy ? 1 : ready;}
static int32_t waitFence(void*,uint32_t n,const uint64_t* fences,uint32_t all,uint64_t timeout) {
  assert(!locked && n>0 && all==1 && timeout && timeout!=UINT64_MAX);
  for (uint32_t i=0;i<n;i++)
    for (uint32_t k=0;k<i;k++) assert(fences[i]!=fences[k]);
  ++waits; waited=n; return waitRc;
}
static int32_t create(void*,const FenceInfo* info,const void*,uint64_t* out) {
  assert(!locked && info->type==8);
  if (createRc) return createRc;
  *out=++created; return 0;
}
static int32_t submit(void* queue,uint32_t,const SubmitInfo* info,uint64_t fence) {
  if (roundMode) {
    assert(locked);
    ++submitted;
    if (!info->waitCount) {
      assert(queue==&vk && *info->signals==77 && fence+2==uint64_t(created));
      return submitRc;
    }
    assert(*info->stages==0x10000);
    if (info->signalCount) {
      assert(queue==&another && *info->waits==77 && *info->signals==88 && fence+1==uint64_t(created));
      if (*info->commands==&another) ++recoveries;
      if (failSecond) { --failSecond; return -1; }
      return secondRc;
    }
    assert(queue==&vk && *info->waits==88 && *info->commands==&tex && fence==uint64_t(created));
    if (failThird) { --failThird; return -2; }
    return thirdRc;
  }
  if (info->signalCount) {
    assert(locked && queue==&vk && *info->signals==77 && fence+1==uint64_t(created));
    ++submitted;
    return 0;
  }
  if (info->waitCount) {
    assert(locked && queue==&another && *info->waits==77 && *info->stages==0x10000);
    assert(*info->commands==&dev && fence==uint64_t(created));
    ++submitted;
    return secondRc;
  }
  assert(locked && fence==uint64_t(created) && info->type==4 && info->count==1 && *info->commands==&surface);
  ++submitted; return submitRc;
}
static void destroy(void*,uint64_t,const void*) {assert(!locked); ++destroyed;}
static FARPROC lookup(void*,const char* n) {
  if (!strcmp(n,"vkGetFenceStatus")) return reinterpret_cast<FARPROC>(status);
  if (!strcmp(n,"vkWaitForFences")) return reinterpret_cast<FARPROC>(waitFence);
  if (!strcmp(n,"vkQueueSubmit")) return reinterpret_cast<FARPROC>(submit);
  if (!strcmp(n,"vkCreateFence")) return reinterpret_cast<FARPROC>(create);
  if (!strcmp(n,"vkDestroyFence")) return reinterpret_cast<FARPROC>(destroy);
  return nullptr;
}
static uint32_t grant(uint64_t owner,void* d,LdbHev2DeviceGrant* g) {
  if (owner!=42 || d!=&vk) return 0;
  g->queue=&another;
  g->flags=LDB_DEVICE_COMPUTE;
  g->family=5;
  return 1;
}
FARPROC GetProcAddress(HMODULE,const char* name) {
  if (!strcmp(name,"LdbHev2QueryDeviceV2")) return reinterpret_cast<FARPROC>(grant);
  return reinterpret_cast<FARPROC>(lookup);
}
static void* record(void*,const LDBGpuContext* ctx,const LDBGpuImage* images,uint32_t n) {
  assert(!locked && ctx->queueFamily==3 && n==1 && images->image==123);
  return &surface;
}
int main() {
  assert(queryInterface(LDB_GPU_V2,1) && !queryInterface(LDB_GPU_V2,2));
  IDirect3DResource9* in=&surface;
  auto send=[&](uint64_t& token){return submitRead(&dev,&in,1,record,nullptr,&token);};
  uint64_t t=0,t2=0;
  assert(send(t)==E_UNEXPECTED);
  ReadScope scope(&dev);
  assert(send(t)==E_NOINTERFACE && !t && !flushed && !submitted);
  supported=true;
  surface.pool=2;
  assert(send(t)==E_NOINTERFACE && !t);
  surface.pool=0;
  auto bad=[](void*,const LDBGpuContext*,const LDBGpuImage*,uint32_t)->void* {throw 1;};
  assert(submitRead(&dev,&in,1,bad,nullptr,&t)==E_ABORT && !t && !locked);
  auto nested=[](void*,const LDBGpuContext*,const LDBGpuImage*,uint32_t)->void* {
    IDirect3DResource9* inner=&surface;
    uint64_t token=42;
    assert(submitRead(&dev,&inner,1,record,nullptr,&token)==E_UNEXPECTED && !token);
    return nullptr;
  };
  assert(submitRead(&dev,&in,1,nested,nullptr,&t)==E_ABORT && !t && !locked);
  createRc=-1;
  assert(send(t)==E_FAIL && !created && !submitted && !t && surface.refs==1);
  createRc=0;
  assert(send(t)==S_OK && send(t2)==S_OK && t!=t2 && surface.refs==3);
  assert(completion(&another,t)==E_INVALIDARG && completion(&dev,t)==S_FALSE);
  assert(release(&dev,t)==S_OK && release(&dev,t)==E_INVALIDARG);
  poll(); assert(surface.refs==3);
  ready=0; poll(); assert(surface.refs==2 && completion(&dev,t2)==S_OK);
  assert(retire(&another) && !waits && surface.refs==2);
  assert(retire(&dev) && waited==1 && surface.refs==1 && completion(&dev,t2)==E_INVALIDARG);
  submitRc=-4; assert(send(t)==D3DERR_DEVICELOST && !t && surface.refs==1);
  submitRc=0; ready=1;
  for(int i=0;i<64;i++) assert(send(t)==S_OK);
  t2=t;
  assert(send(t)==D3DERR_WASSTILLDRAWING && surface.refs==65);
  waitRc=2;
  assert(!retire(&dev) && waits==2 && waited==64 && surface.refs==65);
  assert(completion(&dev,t2)==E_INVALIDARG);
  ready=-1;
  poll(); assert(surface.refs==65);
  ready=0;
  poll(); assert(surface.refs==1);
  assert(send(t)==S_OK);
  waitRc=-4;
  assert(retire(&dev) && surface.refs==1 && completion(&dev,t)==E_INVALIDARG);
  assert(submitted==destroyed && surface.refs==1 && dev.refs==1 && tex.refs==1 && vk.refs==1);
  auto api=static_cast<const LDBGpuChainApi*>(queryInterface(LDB_GPU_CHAIN_V2,1));
  LDBGpuChain chain{41,77,&dev};
  auto run=[&]{return api->submit(&dev,&in,1,record,nullptr,&t,&chain);};
  assert(api && run()==E_NOINTERFACE && !t);
  chain.owner=42;
  ready=waitRc=0;
  ldb::History<1,2> h;
  unsigned i=99;
  assert(h.advance(1) && h.reserve(1,1,i) && i==0);
  assert(run()==S_OK && t && h.commit(i,1,1,t,true));
  busy=created;
  int recycled=0;
  bool done=false;
  auto collect=[&]{
    h.poll([](uint64_t proof){
      return completion(&dev,proof)==S_OK && release(&dev,proof)==S_OK;
    },[&](uint64_t proof){assert(proof==91); return done;},
    [&](unsigned slot){assert(slot==0); ++recycled;});
    poll();
  };
  collect();
  assert(!h.acquire(1,1,i) && surface.refs==2);
  busy=0;
  collect();
  auto a=h.acquire(1,1,i), b=h.acquire(1,1,i);
  assert(a && b && a!=b && !h.acquire(1,1,i));
  assert(h.advance(2) && !h.advance(1) && !h.acquire(1,1,i));
  assert(h.release(a,91) && !h.release(a,0) && h.release(b,0));
  collect();
  assert(!recycled && !h.reserve(2,1,i));
  done=true;
  collect();
  assert(recycled==1 && h.reserve(2,1,i) && !h.commit(i,1,1,t,true));
  secondRc=-1;
  ready=1;
  assert(run()==S_FALSE && t && h.commit(i,2,1,t,false));
  collect();
  assert(recycled==1 && !h.acquire(2,1,i) && surface.refs==2);
  ready=0;
  collect();
  assert(recycled==2 && surface.refs==1);
  secondRc=0;
  assert(run()==S_OK && retire(&dev) && waited==2 && submitted==destroyed);
  roundMode=true;
  auto round=static_cast<const LDBGpuRoundTripApi*>(queryInterface(LDB_GPU_CHAIN_V2,2));
  LDBGpuRoundTrip r{chain,88,&tex,3,6};
  auto trip=[&]{return round->submit(&dev,&in,1,record,nullptr,&t,&r);};
  assert(round && trip()==E_INVALIDARG && !t);
  r.consumerFamily=5;
  r.returned=77;
  assert(trip()==E_INVALIDARG && !t);
  r.returned=88;
  assert(trip()==S_OK);
  busy=created;
  assert(completion(&dev,t)==S_FALSE && surface.refs==2);
  busy=0;
  assert(completion(&dev,t)==S_OK && retire(&dev) && waited==3);
  thirdRc=-1;
  assert(trip()==S_FALSE && t && retire(&dev) && waited==2);
  secondRc=-1;
  assert(trip()==S_FALSE && t && retire(&dev) && waited==1);
  assert(created==destroyed && surface.refs==1);
  ReadScope genScope(&dev,7);
  auto api3=static_cast<const LDBGpuRecoveryApi*>(queryInterface(LDB_GPU_CHAIN_V2,3));
  LDBGpuIdentity id{};
  LDBGpuOutcome result{};
  auto retry=[&](uint64_t gen=7){return api3->submit(&dev,&in,1,record,nullptr,&t,&r,gen,&id,&result);};
  secondRc=thirdRc=0;
  assert(api3 && retry(6)==E_INVALIDARG && !t && !pinned);
  submitRc=-2;
  assert(retry()==E_FAIL && result.disposition==LDB_GPU_UNTOUCHED && !pinned && !t);
  submitRc=0;
  failSecond=failThird=1;
  assert(retry()==S_OK && result.retries==2 && result.disposition==LDB_GPU_RETURN_QUEUED);
  assert(id.imageId==99 && id.deviceGeneration==7 && id.storageGeneration==1 && pinned==1);
  busy=created; ++epoch;
  assert(release(&dev,t)==S_OK); poll(); assert(pinned==1);
  busy=0; poll(); assert(!pinned);
  secondRc=-1;
  assert(retry()==S_FALSE && result.disposition==LDB_GPU_DISCARD && result.retries==1);
  assert(id.storageGeneration==2 && retire(&dev) && waited==1 && !pinned);
  secondRc=0; thirdRc=-2;
  assert(retry()==S_FALSE && result.disposition==LDB_GPU_DISCARD && retire(&dev) && waited==2);
  thirdRc=-4; waitRc=-4;
  assert(retry()==D3DERR_DEVICELOST && result.disposition==LDB_GPU_LOST && !result.retries);
  assert(retire(&dev) && !pinned);
  thirdRc=-13; waitRc=2;
  assert(retry()==E_FAIL && t && result.disposition==LDB_GPU_UNKNOWN && !result.retries);
  assert(!retire(&dev) && waited==3 && pinned==1);
  ready=-4; poll();
  assert(!pinned && created==destroyed && surface.refs==1 && vk.refs==1);
  ready=waitRc=thirdRc=0;
  auto native=static_cast<const LDBGpuBorrowApi*>(queryInterface(LDB_GPU_BORROW_V2,1));
  auto transfer=[&]{return native->submit(&dev,in,record,nullptr,&t,&r,&another,7,&id,&result);};
  eligible=false;
  assert(native && transfer()==E_NOINTERFACE && !t && !pinned);
  eligible=true;
  assert(transfer()==S_OK && result.disposition==LDB_GPU_RETURN_QUEUED && retire(&dev));
  failSecond=1;
  assert(transfer()==S_FALSE && result.disposition==LDB_GPU_RESCUED && recoveries==1 && !stopped);
  assert(retire(&dev) && waited==3);
  failSecond=2;
  assert(transfer()==E_FAIL && stopped && result.disposition==LDB_GPU_ISOLATED && recoveries==2);
  assert(retire(&dev) && waited==1);
  auto before=submitted;
  assert(send(t)==D3DERR_DEVICELOST && !t && before==submitted);
  stopped=false; failThird=2;
  assert(transfer()==E_FAIL && stopped && result.disposition==LDB_GPU_ISOLATED);
  assert(retire(&dev) && waited==2 && !pinned);
  stopped=false; thirdRc=-13;
  assert(transfer()==E_FAIL && stopped && result.disposition==LDB_GPU_UNKNOWN);
  waitRc=2;
  assert(!retire(&dev) && waited==3 && pinned);
  ready=-4; poll();
  assert(!pinned && created==destroyed && surface.refs==1 && vk.refs==1);
}
