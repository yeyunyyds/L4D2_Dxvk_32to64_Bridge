// SPDX-License-Identifier: MIT
#pragma once
#include "ldb_gpu.h"
#include "ldb_device.h"
#include <cstring>

// DXVK 2.6.1 src/d3d9/d3d9_interfaces.h, COM prefixes only.
// x64 Vulkan 1.0 ABI subset. No static link to vulkan-1.dll.
namespace ldb_gpu {
static_assert(sizeof(void*) == 8, "HEV2 GPU requires Win64");
#pragma pack(push,8)
struct Device : IUnknown {
  virtual void STDMETHODCALLTYPE handles(void**, void**, void**) = 0;
  virtual void STDMETHODCALLTYPE queue(void**, uint32_t*, uint32_t*) = 0;
  virtual void STDMETHODCALLTYPE transition(void*, const void*, uint32_t, uint32_t) = 0;
  virtual void STDMETHODCALLTYPE flush() = 0;
  virtual void STDMETHODCALLTYPE lockQueue() = 0;
  virtual void STDMETHODCALLTYPE unlockQueue() = 0;
};
// Only query this extended vtable by its own IID.
struct ReadDevice : Device {
  virtual void STDMETHODCALLTYPE lockDevice() = 0;
  virtual void STDMETHODCALLTYPE unlockDevice() = 0;
  virtual bool STDMETHODCALLTYPE waitResource(IDirect3DResource9*,uint32_t) = 0;
  virtual HRESULT STDMETHODCALLTYPE createImage(const void*,IDirect3DResource9**) = 0;
  virtual void STDMETHODCALLTYPE prepareRead() = 0;
};
constexpr GUID readId = {0xd8639064,0xfd42,0x4900,{0x97,0x20,0xb0,0x0a,0x43,0x85,0x21,0x88}};
struct ImageInfo {
  uint32_t type; const void* next;
  uint32_t flags, dimension, format, width, height, depth, mips, layers,
    samples, tiling, usage, sharing, familyCount;
  const uint32_t* families;
  uint32_t initialLayout;
};
struct Texture : IUnknown {
  virtual HRESULT STDMETHODCALLTYPE image(uint64_t*, uint32_t*, ImageInfo*) = 0;
};
struct FenceInfo { uint32_t type; const void* next; uint32_t flags; };
struct SubmitInfo {
  uint32_t type; const void* next;
  uint32_t waitCount; const uint64_t* waits; const uint32_t* stages;
  uint32_t count; void* const* commands;
  uint32_t signalCount; const uint64_t* signals;
};
#pragma pack(pop)
static_assert(sizeof(ImageInfo)==88 && sizeof(SubmitInfo)==72 && sizeof(FenceInfo)==24);
constexpr GUID deviceId = {0x2eaa4b89,0x0107,0x4bdb,{0x87,0xf7,0x0f,0x54,0x1c,0x49,0x3c,0xe0}};
constexpr GUID textureId = {0xd56344f5,0x8d35,0x46fd,{0x80,0x6d,0x94,0xc3,0x51,0xb4,0x72,0xc1}};
template<typename T> struct Ref {
  T* p = nullptr;
  Ref() = default;
  Ref(const Ref&) = delete;
  Ref& operator=(const Ref&) = delete;
  ~Ref() { if (p) p->Release(); }
  HRESULT query(IUnknown* obj, const GUID& id) {
    return obj->QueryInterface(id, reinterpret_cast<void**>(&p));
  }
};
template<typename T> inline T proc(FARPROC fn) {
  static_assert(sizeof(T)==sizeof(fn));
  T result;
  std::memcpy(&result,&fn,sizeof(fn));
  return result;
}
inline HRESULT get(IDirect3DDevice9* device, LDBGpuContext* out, Ref<Device>& vk) {
  if (!device || !out) return E_INVALIDARG;
  *out = {};
  if (FAILED(vk.query(device,deviceId))) return E_NOINTERFACE;
  HMODULE loader = GetModuleHandleW(L"vulkan-1.dll");
  if (!loader) return E_NOINTERFACE;
  out->getInstanceProcAddr = GetProcAddress(loader,"vkGetInstanceProcAddr");
  vk.p->handles(&out->instance,&out->physicalDevice,&out->device);
  vk.p->queue(&out->queue,&out->queueIndex,&out->queueFamily);
  return out->getInstanceProcAddr && out->instance && out->physicalDevice &&
    out->device && out->queue ? S_OK : E_NOINTERFACE;
}
inline HRESULT WINAPI context(IDirect3DDevice9* device, LDBGpuContext* out) {
  Ref<Device> vk;
  return get(device,out,vk);
}
struct Job {
  IDirect3DDevice9* owner;
  uint64_t token, fence, consumerFence, returnFence;
  bool abandoned;
  IDirect3DResource9* resources[LDB_GPU_MAX_IMAGES];
  void* device;
  int32_t (WINAPI *status)(void*,uint64_t);
  int32_t (WINAPI *wait)(void*,uint32_t,const uint64_t*,uint32_t,uint64_t);
  void (WINAPI *destroy)(void*,uint64_t,const void*);
  HRESULT check() {
    int32_t rc = status(device,fence);
    if (!rc && consumerFence) rc=status(device,consumerFence);
    if (!rc && returnFence) rc=status(device,returnFence);
    if (rc == -4) return D3DERR_DEVICELOST;
    return rc == 0 ? S_OK : rc == 1 || rc == 2 ? S_FALSE : E_FAIL;
  }
  void clear() {
    if (returnFence) destroy(device,returnFence,nullptr);
    if (consumerFence) destroy(device,consumerFence,nullptr);
    destroy(device,fence,nullptr);
    for (auto* r : resources) if (r) r->Release();
    *this = {};
  }
};
inline Job jobs[64]{};
inline uint64_t nextToken = 1;
inline Job* find(IDirect3DDevice9* d, uint64_t t) {
  for (auto& j : jobs)
    if (t && j.token==t && j.owner==d && !j.abandoned) return &j;
  return nullptr;
}
inline HRESULT WINAPI completion(IDirect3DDevice9* d,uint64_t t) {
  auto* j = find(d,t);
  return j ? j->check() : E_INVALIDARG;
}
inline HRESULT WINAPI release(IDirect3DDevice9* d,uint64_t t) {
  auto* j = find(d,t);
  if (!j) return E_INVALIDARG;
  j->abandoned = true;
  return S_OK;
}
inline void poll() {
  // Include retired devices whose last Reset/Destroy timed out. Their COM
  // references must stay pinned until completion, even across device changes.
  for (auto& j : jobs) if (j.owner && j.abandoned) {
    auto hr = j.check();
    if (hr==S_OK || hr==D3DERR_DEVICELOST) j.clear();
  }
}
inline bool retire(IDirect3DDevice9* d) {
  // One bounded wait per device rather than one timeout per outstanding job.
  uint64_t fences[3*sizeof(jobs)/sizeof(jobs[0])];
  uint32_t count=0;
  Job* first=nullptr;
  for (auto& j : jobs) if (j.owner && j.owner==d) {
    first=&j;
    fences[count++]=j.fence;
    if (j.consumerFence) fences[count++]=j.consumerFence;
    if (j.returnFence) fences[count++]=j.returnFence;
    j.abandoned=true;
  }
  if (!first) return true;
  auto rc=first->wait(first->device,count,fences,1,1000000000ull);
  if (rc!=0 && rc!=-4) return false;
  for (auto& j : jobs) if (j.owner==d) j.clear();
  return true;
}

inline HRESULT imageInfo(IDirect3DDevice9* d,IDirect3DResource9* resource,LDBGpuImage& out) {
  if (!resource) return E_INVALIDARG;
  IDirect3DDevice9* owner = nullptr;
  if (FAILED(resource->GetDevice(&owner)) || !owner) return E_INVALIDARG;
  bool matches = owner == d;
  owner->Release();
  if (!matches) return E_INVALIDARG;
  D3DSURFACE_DESC desc{};
  switch (resource->GetType()) {
    case D3DRTYPE_SURFACE:
      if (FAILED(static_cast<IDirect3DSurface9*>(resource)->GetDesc(&desc))) return E_INVALIDARG;
      break;
    case D3DRTYPE_TEXTURE:
      if (FAILED(static_cast<IDirect3DTexture9*>(resource)->GetLevelDesc(0,&desc))) return E_INVALIDARG;
      break;
    default: return E_NOINTERFACE;
  }
  // DXVK 2.6.1 GetVulkanImageInfo dereferences a null Rc for CPU/NULL surfaces.
  if (desc.Pool != D3DPOOL_DEFAULT || !desc.Format ||
      uint32_t(desc.Format)==MAKEFOURCC('N','U','L','L')) return E_NOINTERFACE;
  Ref<Texture> texture;
  if (FAILED(texture.query(resource,textureId))) return E_NOINTERFACE;
  ImageInfo info{};
  info.type = 14; // VK_STRUCTURE_TYPE_IMAGE_CREATE_INFO
  if (FAILED(texture.p->image(&out.image,&out.layout,&info)) || !out.image || !out.layout ||
      desc.Width!=info.width || desc.Height!=info.height || info.layers!=1 ||
      (resource->GetType()==D3DRTYPE_SURFACE && info.mips!=1)) return E_NOINTERFACE;
  out.format=info.format; out.width=info.width; out.height=info.height; out.depth=info.depth;
  out.samples=info.samples; out.usage=info.usage; out.mipLevels=info.mips; out.layers=info.layers;
  return S_OK;
}

inline thread_local IDirect3DDevice9* readDevice = nullptr;
struct ReadScope {
  IDirect3DDevice9* previous;
  explicit ReadScope(IDirect3DDevice9* d) : previous(readDevice) { readDevice=d; }
  ~ReadScope() { readDevice=previous; }
  ReadScope(const ReadScope&)=delete;
  ReadScope& operator=(const ReadScope&)=delete;
};

inline HRESULT submitImpl(IDirect3DDevice9* d, IDirect3DResource9* const* inputs,
    uint32_t count, LDBGpuRecord record, void* user, uint64_t* token, const LDBGpuChain* chain, const LDBGpuRoundTrip* trip) {
  if (!token) return E_INVALIDARG;
  *token=0;
  if (!inputs || !record || !count || count>LDB_GPU_MAX_IMAGES || !d) return E_INVALIDARG;
  static thread_local bool recording=false;
  if (recording || readDevice!=d) return E_UNEXPECTED;
  struct Scope { bool& flag; ~Scope() {flag=false;} } scope{recording};
  recording=true;
  poll();
  Job* slot=nullptr;
  for (auto& j : jobs) if (!j.owner) {slot=&j; break;}
  if (!slot || !nextToken) return D3DERR_WASSTILLDRAWING;
  Ref<Device> vk;
  LDBGpuContext ctx{};
  HRESULT hr=get(d,&ctx,vk);
  if (FAILED(hr)) return hr;
  uint32_t family=ctx.queueFamily;
  void* target=ctx.queue;
  LDBGpuChain request{};
  if (chain) {
    request=*chain;
    if (!request.consumer || !request.semaphore) return E_INVALIDARG;
    if (request.owner) {
      auto mod=GetModuleHandleW(L"d3d9vk_x64.dll");
      if (!mod) return E_NOINTERFACE;
      auto query=proc<LdbHev2QueryDeviceFn>(GetProcAddress(mod,"LdbHev2QueryDeviceV2"));
      LdbHev2DeviceGrant grant{};
      grant.size=sizeof(grant);
      if (!query || !query(request.owner,ctx.device,&grant) ||
          !(grant.flags & LDB_DEVICE_COMPUTE) || !grant.queue) return E_NOINTERFACE;
      family=grant.family;
      target=grant.queue;
    }
  }
  LDBGpuRoundTrip back{};
  if (trip) {
    back=*trip;
    if (!chain || !back.returned || back.returned==request.semaphore ||
        !back.reacquire || back.reacquire==request.consumer ||
        back.graphicsFamily!=ctx.queueFamily || back.consumerFamily!=family) return E_INVALIDARG;
  }
  using Lookup = FARPROC (WINAPI *)(void*,const char*);
  auto lookup=proc<Lookup>(ctx.getInstanceProcAddr);
  auto fn=[&](const char* name){ return lookup(ctx.instance,name); };
  Job pending{};
  pending.owner=d;
  pending.device=ctx.device;
  pending.status=proc<decltype(pending.status)>(fn("vkGetFenceStatus"));
  pending.wait=proc<decltype(pending.wait)>(fn("vkWaitForFences"));
  pending.destroy=proc<decltype(pending.destroy)>(fn("vkDestroyFence"));
  auto create=proc<int32_t (WINAPI *)(void*,const FenceInfo*,const void*,uint64_t*)>(fn("vkCreateFence"));
  auto submit=proc<int32_t (WINAPI *)(void*,uint32_t,const SubmitInfo*,uint64_t)>(fn("vkQueueSubmit"));
  if (!create || !submit || !pending.status || !pending.wait || !pending.destroy) return E_NOINTERFACE;
  Ref<ReadDevice> reader;
  if (FAILED(reader.query(d,readId))) return E_NOINTERFACE;
  reader.p->prepareRead();
  LDBGpuImage images[LDB_GPU_MAX_IMAGES]{};
  for (uint32_t i=0;i<count;++i) {
    pending.resources[i]=inputs[i];
    hr=imageInfo(d,inputs[i],images[i]);
    if (FAILED(hr)) return hr;
  }
  void* command=nullptr;
  try { command=record(user,&ctx,images,count); }
  catch (...) { return E_ABORT; }
  if (!command) return E_ABORT;
  if (trip && (command==back.reacquire || command==request.consumer)) return E_INVALIDARG;
  FenceInfo fence{8,nullptr,0}; // VK_STRUCTURE_TYPE_FENCE_CREATE_INFO
  int32_t rc=create(ctx.device,&fence,nullptr,&pending.fence);
  if (rc) return rc==-4 ? D3DERR_DEVICELOST : E_FAIL;
  if (chain) {
    rc=create(ctx.device,&fence,nullptr,&pending.consumerFence);
    if (rc) {
      pending.destroy(ctx.device,pending.fence,nullptr);
      return rc==-4 ? D3DERR_DEVICELOST : E_FAIL;
    }
  }
  if (trip) {
    rc=create(ctx.device,&fence,nullptr,&pending.returnFence);
    if (rc) {
      pending.destroy(ctx.device,pending.consumerFence,nullptr);
      pending.destroy(ctx.device,pending.fence,nullptr);
      return rc==-4 ? D3DERR_DEVICELOST : E_FAIL;
    }
  }
  for (auto* r : pending.resources) if (r) r->AddRef();
  SubmitInfo info{4,nullptr,0,nullptr,nullptr,1,&command,0,nullptr}; // VK_STRUCTURE_TYPE_SUBMIT_INFO
  if (chain) {
    info.signalCount=1;
    info.signals=&request.semaphore;
  }
  vk.p->lockQueue();
  rc=submit(ctx.queue,1,&info,pending.fence);
  int32_t second=0,third=0;
  if (!rc && chain) {
    const uint32_t allCommands=0x10000u;
    SubmitInfo consume{4,nullptr,1,&request.semaphore,&allCommands,1,&request.consumer,0,nullptr};
    if (trip) { consume.signalCount=1; consume.signals=&back.returned; }
    second=submit(target,1,&consume,pending.consumerFence);
    if (!second && trip) {
      SubmitInfo acquire{4,nullptr,1,&back.returned,&allCommands,1,&back.reacquire,0,nullptr};
      third=submit(ctx.queue,1,&acquire,pending.returnFence);
    }
  }
  vk.p->unlockQueue();
  if (rc) {
    pending.clear();
    return rc==-4 ? D3DERR_DEVICELOST : E_FAIL;
  }
  if (trip && (second || third)) {
    pending.destroy(ctx.device,pending.returnFence,nullptr);
    pending.returnFence=0;
  }
  if (second) {
    // The first submission is live. Never wait on an unsubmitted fence.
    pending.destroy(ctx.device,pending.consumerFence,nullptr);
    pending.consumerFence=0;
  }
  pending.token=nextToken++;
  *slot=pending;
  *token=pending.token;
  return second || third ? S_FALSE : S_OK;
}
inline HRESULT WINAPI submitChain(IDirect3DDevice9* d, IDirect3DResource9* const* inputs,
    uint32_t count, LDBGpuRecord record, void* user, uint64_t* token, const LDBGpuChain* chain) {
  return submitImpl(d,inputs,count,record,user,token,chain,nullptr);
}
inline HRESULT WINAPI submitRoundTrip(IDirect3DDevice9* d, IDirect3DResource9* const* inputs,
    uint32_t count, LDBGpuRecord record, void* user, uint64_t* token, const LDBGpuRoundTrip* trip) {
  if (!trip) { if (token) *token=0; return E_INVALIDARG; }
  return submitImpl(d,inputs,count,record,user,token,&trip->outbound,trip);
}
inline HRESULT WINAPI submitRead(IDirect3DDevice9* d, IDirect3DResource9* const* inputs,
    uint32_t count, LDBGpuRecord record, void* user, uint64_t* token) {
  return submitChain(d,inputs,count,record,user,token,nullptr);
}
inline const void* WINAPI queryInterface(uint32_t id,uint32_t version) {
  static const LDBGpuRoundTripApi roundTrip{sizeof(LDBGpuRoundTripApi),2,submitRoundTrip};
  if (id==LDB_GPU_CHAIN_V2 && version==2) return &roundTrip;
  static const LDBGpuChainApi chain{sizeof(LDBGpuChainApi),1,submitChain};
  if (id==LDB_GPU_CHAIN_V2 && version==1) return &chain;
  static const LDBGpuApi api{sizeof(LDBGpuApi),LDB_GPU_REVISION,context,submitRead,completion,release};
  return id==LDB_GPU_V2 && version==LDB_GPU_REVISION ? &api : nullptr;
}
}
