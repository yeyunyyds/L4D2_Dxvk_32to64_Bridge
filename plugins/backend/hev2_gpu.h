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
struct PinDevice : ReadDevice {
  virtual void* STDMETHODCALLTYPE pin(IDirect3DSurface9*,uint64_t,uint64_t*,uint64_t*) = 0;
  virtual void STDMETHODCALLTYPE drop(void*) = 0;
};
constexpr GUID pinId = {0xc875436b,0x6f2b,0x427c,{0xba,0xdf,0xd1,0xd3,0x8a,0x47,0xed,0x12}};
struct GuardDevice : PinDevice {
  virtual bool STDMETHODCALLTYPE guardQueue(bool) = 0;
  virtual bool STDMETHODCALLTYPE canTransfer(void*) = 0;
};
constexpr GUID guardId = {0x4736e1ca,0x29b4,0x4e60,{0x94,0x3e,0x5a,0x48,0x06,0xeb,0xde,0x47}};
struct BufferDevice : GuardDevice {
  virtual void STDMETHODCALLTYPE enableBuffers() = 0;
  virtual void* STDMETHODCALLTYPE pinBuffer(IDirect3DResource9*,uint64_t*) = 0;
};
constexpr GUID bufferId = {0x9e350c38,0x8811,0x47a2,{0xa2,0xed,0x88,0x15,0x3d,0xbf,0x67,0xab}};
struct SnapshotDevice : BufferDevice {
  virtual void* STDMETHODCALLTYPE snapshotBuffer(IDirect3DResource9*,uint64_t*) = 0;
};
constexpr GUID snapshotId = {0x2f0e6352,0x05a3,0x402d,{0xbf,0x49,0x75,0x72,0x4e,0xcd,0xf6,0x86}};
struct Pins {
  PinDevice* api;
  void* handles[LDB_GPU_MAX_IMAGES];
  void reset() {
    if (!api) return;
    for (auto h : handles) if (h) api->drop(h);
    api->Release();
    *this={};
  }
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
  Pins pins;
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
    pins.reset();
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
inline thread_local uint64_t readGeneration=0;
struct ReadScope {
  uint64_t previousGeneration=readGeneration;
  IDirect3DDevice9* previous;
  explicit ReadScope(IDirect3DDevice9* d,uint64_t gen=0) : previous(readDevice) { readDevice=d; readGeneration=gen; }
  ~ReadScope() { readDevice=previous; readGeneration=previousGeneration; }
  ReadScope(const ReadScope&)=delete;
  ReadScope& operator=(const ReadScope&)=delete;
};

inline HRESULT submitImpl(IDirect3DDevice9* d, IDirect3DResource9* const* inputs,
    uint32_t count, LDBGpuRecord record, void* user, uint64_t* token, const LDBGpuChain* chain, const LDBGpuRoundTrip* trip,
    LDBGpuIdentity* identities=nullptr,LDBGpuOutcome* outcome=nullptr,void* rescue=nullptr,
    LDBGpuBufferRecord buffers=nullptr,bool snapshots=false) {
  if (!token) return E_INVALIDARG;
  *token=0;
  if (!inputs || (!record && !buffers) || !count || count>LDB_GPU_MAX_IMAGES || !d) return E_INVALIDARG;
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
  Ref<GuardDevice> gate;
  if (FAILED(gate.query(d,guardId)) && rescue) return E_NOINTERFACE;
  if (gate.p && !gate.p->guardQueue(false)) return D3DERR_DEVICELOST;
  if (rescue && (!trip || !request.owner || family==ctx.queueFamily ||
      request.consumer==rescue || back.reacquire==rescue)) return E_INVALIDARG;
  Ref<ReadDevice> reader;
  if (FAILED(reader.query(d,readId))) return E_NOINTERFACE;
  struct Guard { Pins pins{}; ~Guard(){ pins.reset(); } } guard;
  LDBGpuIdentity ids[LDB_GPU_MAX_IMAGES]{};
  if (identities && FAILED(d->QueryInterface(pinId,reinterpret_cast<void**>(&guard.pins.api))))
    return E_NOINTERFACE;
  Ref<BufferDevice> native;
  if (buffers) {
    if (FAILED(native.query(d,snapshots ? snapshotId : bufferId))) return E_NOINTERFACE;
    guard.pins.api=native.p;
    native.p->AddRef();
  }
  reader.p->prepareRead();
  LDBGpuBuffer slices[LDB_GPU_MAX_IMAGES]{};
  LDBGpuImage images[LDB_GPU_MAX_IMAGES]{};
  for (uint32_t i=0;i<count;++i) {
    pending.resources[i]=inputs[i];
    if (buffers) {
      IDirect3DDevice9* owner=nullptr;
      if (!inputs[i] || FAILED(inputs[i]->GetDevice(&owner)) || !owner) return E_INVALIDARG;
      bool match=owner==d;
      owner->Release();
      if (!match) return E_INVALIDARG;
      uint64_t fields[8]{};
      guard.pins.handles[i]=snapshots ?
        static_cast<SnapshotDevice*>(native.p)->snapshotBuffer(inputs[i],fields) :
        native.p->pinBuffer(inputs[i],fields);
      if (!guard.pins.handles[i]) return E_NOINTERFACE;
      slices[i]={fields[0],fields[1],fields[2],fields[3],fields[4],fields[5],fields[6],
                 readGeneration,uint32_t(inputs[i]->GetType()),uint32_t(fields[7])};
      continue;
    }
    hr=imageInfo(d,inputs[i],images[i]);
    if (FAILED(hr)) return hr;
  }
  if (identities) for (uint32_t i=0;i<count;++i) {
    if (inputs[i]->GetType()!=D3DRTYPE_SURFACE) return E_NOINTERFACE;
    ids[i].deviceGeneration=readGeneration;
    guard.pins.handles[i]=guard.pins.api->pin(static_cast<IDirect3DSurface9*>(inputs[i]),
      images[i].image,&ids[i].imageId,&ids[i].storageGeneration);
    if (!guard.pins.handles[i]) return E_FAIL;
  }
  if (rescue && !gate.p->canTransfer(guard.pins.handles[0])) return E_NOINTERFACE;
  void* command=nullptr;
  try { command=buffers ? buffers(user,&ctx,slices,count) : record(user,&ctx,images,count); }
  catch (...) { return E_ABORT; }
  if (!command) return E_ABORT;
  if (trip && (command==rescue || command==back.reacquire || command==request.consumer)) return E_INVALIDARG;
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
  auto oom=[](int32_t result){ return result==-1 || result==-2; };
  auto leg=[&](void* q,const SubmitInfo& data,uint64_t proof) {
    int32_t result=submit(q,1,&data,proof);
    if (outcome && oom(result)) {
      ++outcome->retries;
      result=submit(q,1,&data,proof);
    }
    return result;
  };
  vk.p->lockQueue();
  if (gate.p && !gate.p->guardQueue(false)) {
    vk.p->unlockQueue();
    pending.clear();
    return D3DERR_DEVICELOST;
  }
  bool rescued=false;
  rc=submit(ctx.queue,1,&info,pending.fence);
  int32_t second=0,third=0;
  if (!rc && chain) {
    const uint32_t allCommands=0x10000u;
    SubmitInfo consume{4,nullptr,1,&request.semaphore,&allCommands,1,&request.consumer,0,nullptr};
    if (trip) { consume.signalCount=1; consume.signals=&back.returned; }
    if (rescue) {
      second=submit(target,1,&consume,pending.consumerFence);
      if (oom(second)) {
        ++outcome->retries;
        consume.commands=&rescue;
        second=submit(target,1,&consume,pending.consumerFence);
        rescued=!second;
      }
    } else second=leg(target,consume,pending.consumerFence);
    if (!second && trip) {
      SubmitInfo acquire{4,nullptr,1,&back.returned,&allCommands,1,&back.reacquire,0,nullptr};
      third=leg(ctx.queue,acquire,pending.returnFence);
    }
  }
  const int32_t failure=rc ? rc : second ? second : third;
  const bool uncertain=(outcome || buffers) && failure && failure!=-4 && !oom(failure);
  const bool isolate=rescue && failure && !(rc && oom(rc));
  if (isolate) gate.p->guardQueue(true);
  vk.p->unlockQueue();
  if (outcome) {
    outcome->result=failure;
    outcome->disposition=uncertain ? LDB_GPU_UNKNOWN : failure==-4 ? LDB_GPU_LOST :
      isolate ? LDB_GPU_ISOLATED : rc ? LDB_GPU_UNTOUCHED : failure ? LDB_GPU_DISCARD :
      rescued ? LDB_GPU_RESCUED : LDB_GPU_RETURN_QUEUED;
  }
  if (rc && !uncertain) {
    pending.clear();
    return rc==-4 ? D3DERR_DEVICELOST : E_FAIL;
  }
  if (trip && (rc || second || (third && !uncertain))) {
    pending.destroy(ctx.device,pending.returnFence,nullptr);
    pending.returnFence=0;
  }
  if (rc || (second && !uncertain)) {
    // The first submission is live. Never wait on an unsubmitted fence.
    pending.destroy(ctx.device,pending.consumerFence,nullptr);
    pending.consumerFence=0;
  }
  if (identities || buffers) {
    pending.pins=guard.pins;
    guard.pins={};
    if (identities) std::memcpy(identities,ids,count*sizeof(*ids));
  }
  pending.token=nextToken++;
  *slot=pending;
  *token=pending.token;
  if (uncertain || (isolate && failure!=-4)) return E_FAIL;
  if (rescued && !failure) return S_FALSE;
  if (outcome && failure==-4) return D3DERR_DEVICELOST;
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
inline HRESULT WINAPI submitPinned(IDirect3DDevice9* d, IDirect3DResource9* const* inputs,
    uint32_t count,LDBGpuRecord record,void* user,uint64_t* token,uint64_t generation,LDBGpuIdentity* ids) {
  if (token) *token=0;
  if (!ids || !generation || generation!=readGeneration) return E_INVALIDARG;
  return submitImpl(d,inputs,count,record,user,token,nullptr,nullptr,ids);
}
inline HRESULT WINAPI submitRecoverable(IDirect3DDevice9* d,IDirect3DResource9* const* inputs,
    uint32_t count,LDBGpuRecord record,void* user,uint64_t* token,const LDBGpuRoundTrip* trip,
    uint64_t generation,LDBGpuIdentity* ids,LDBGpuOutcome* outcome) {
  if (token) *token=0;
  if (outcome) *outcome={};
  if (!trip || !outcome || !ids || !generation || generation!=readGeneration) return E_INVALIDARG;
  auto hr=submitImpl(d,inputs,count,record,user,token,&trip->outbound,trip,ids,outcome);
  if (hr==D3DERR_DEVICELOST) outcome->disposition=LDB_GPU_LOST;
  return hr;
}
inline HRESULT WINAPI borrow(IDirect3DDevice9* d,IDirect3DResource9* input,LDBGpuRecord record,
    void* user,uint64_t* token,const LDBGpuRoundTrip* trip,void* rescue,uint64_t generation,
    LDBGpuIdentity* id,LDBGpuOutcome* outcome) {
  if (token) *token=0;
  if (outcome) *outcome={};
  if (!trip || !rescue || !outcome || !id || !generation || generation!=readGeneration) return E_INVALIDARG;
  auto hr=submitImpl(d,&input,1,record,user,token,&trip->outbound,trip,id,outcome,rescue);
  if (hr==D3DERR_DEVICELOST) outcome->disposition=LDB_GPU_LOST;
  return hr;
}
inline HRESULT WINAPI enableBuffers(IDirect3DDevice9* d) {
  if (!d) return E_INVALIDARG;
  Ref<BufferDevice> api;
  if (FAILED(api.query(d,bufferId))) return E_NOINTERFACE;
  if (!api.p->guardQueue(false)) return D3DERR_DEVICELOST;
  api.p->enableBuffers();
  return S_OK;
}
template<bool Snapshots> inline HRESULT WINAPI submitBuffers(IDirect3DDevice9* d,IDirect3DResource9* const* inputs,
    uint32_t count,LDBGpuBufferRecord record,void* user,uint64_t* token,uint64_t generation) {
  if (token) *token=0;
  if (!generation || generation!=readGeneration || !record) return E_INVALIDARG;
  return submitImpl(d,inputs,count,nullptr,user,token,nullptr,nullptr,nullptr,nullptr,nullptr,record,Snapshots);
}
inline const void* WINAPI queryInterface(uint32_t id,uint32_t version) {
  static const LDBGpuBufferApi buffer{sizeof(LDBGpuBufferApi),1,enableBuffers,submitBuffers<false>};
  static const LDBGpuBufferApi snapshot{sizeof(LDBGpuBufferApi),2,enableBuffers,submitBuffers<true>};
  if (id==LDB_GPU_BUFFER_V2 && version==2) return &snapshot;
  if (id==LDB_GPU_BUFFER_V2 && version==1) return &buffer;
  static const LDBGpuBorrowApi borrowed{sizeof(LDBGpuBorrowApi),1,borrow};
  if (id==LDB_GPU_BORROW_V2 && version==1) return &borrowed;
  static const LDBGpuRecoveryApi recovery{sizeof(LDBGpuRecoveryApi),3,submitRecoverable};
  if (id==LDB_GPU_CHAIN_V2 && version==3) return &recovery;
  static const LDBGpuPinApi pin{sizeof(LDBGpuPinApi),1,submitPinned};
  if (id==LDB_GPU_PIN_V2 && version==1) return &pin;
  static const LDBGpuRoundTripApi roundTrip{sizeof(LDBGpuRoundTripApi),2,submitRoundTrip};
  if (id==LDB_GPU_CHAIN_V2 && version==2) return &roundTrip;
  static const LDBGpuChainApi chain{sizeof(LDBGpuChainApi),1,submitChain};
  if (id==LDB_GPU_CHAIN_V2 && version==1) return &chain;
  static const LDBGpuApi api{sizeof(LDBGpuApi),LDB_GPU_REVISION,context,submitRead,completion,release};
  return id==LDB_GPU_V2 && version==LDB_GPU_REVISION ? &api : nullptr;
}
}
