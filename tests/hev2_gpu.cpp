// SPDX-License-Identifier: MIT
// g++ -std=c++17 -Itests/hev2_gpu_mocks -Iplugins/sdk/v2 tests/hev2_gpu.cpp
#include "../plugins/backend/hev2_gpu.h"
#include <cassert>
using namespace ldb_gpu;
static bool locked,flushed;
static int ready=1,submitted,destroyed,submitRc;
struct Vk : Device {
  void handles(void** i,void** p,void** d) override { *i=*p=*d=this; }
  void queue(void** q,uint32_t* i,uint32_t* f) override {*q=this; *i=0; *f=3;}
  void transition(void*,const void*,uint32_t,uint32_t) override {assert(false);}
  void flush() override {assert(!locked); flushed=true;}
  void lockQueue() override {assert(!locked && flushed); locked=true;}
  void unlockQueue() override {assert(locked); locked=false; flushed=false;}
} vk;
struct Dev : IDirect3DDevice9 {
  HRESULT QueryInterface(const GUID& id,void** result) override {
    assert(!locked && id.a==0x2eaa4b89);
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
static int32_t status(void*,uint64_t) {return ready;}
static int32_t waitFence(void*,uint32_t,const uint64_t*,uint32_t,uint64_t) {return 0;}
static int32_t create(void*,const FenceInfo* info,const void*,uint64_t* out) {
  assert(!locked && info->type==8); *out=11; return 0;
}
static int32_t submit(void*,uint32_t,const SubmitInfo* info,uint64_t fence) {
  assert(locked && fence==11 && info->type==4 && info->count==1 && *info->commands==&surface);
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
FARPROC GetProcAddress(HMODULE,const char*) {return reinterpret_cast<FARPROC>(lookup);}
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
  surface.pool=2;
  assert(send(t)==E_NOINTERFACE && !t);
  surface.pool=0;
  assert(send(t)==S_OK && send(t2)==S_OK && t!=t2 && surface.refs==3);
  assert(completion(&another,t)==E_INVALIDARG && completion(&dev,t)==S_FALSE);
  assert(release(&dev,t)==S_OK && release(&dev,t)==E_INVALIDARG);
  poll(&dev); assert(surface.refs==3);
  ready=0; poll(&dev); assert(surface.refs==2 && completion(&dev,t2)==S_OK);
  retire(&dev); assert(surface.refs==1 && completion(&dev,t2)==E_INVALIDARG);
  submitRc=-4; assert(send(t)==D3DERR_DEVICELOST && !t && surface.refs==1);
  submitRc=0; ready=1;
  for(int i=0;i<64;i++) assert(send(t)==S_OK);
  assert(send(t)==D3DERR_WASSTILLDRAWING && surface.refs==65);
  retire(&dev);
  assert(submitted==destroyed && surface.refs==1 && dev.refs==1 && tex.refs==1 && vk.refs==1);
}
