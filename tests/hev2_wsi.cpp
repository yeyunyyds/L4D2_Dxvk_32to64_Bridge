// SPDX-License-Identifier: MIT
// Standalone provider test. Requires Vulkan headers but neither a loader nor a GPU.
#ifdef NDEBUG
#undef NDEBUG
#endif
#define VK_NO_PROTOTYPES
#include "hev2_wsi.h"
#include "ldb_display.h"
#include "hev2_wsi_exports.inc"
#include <cassert>
#include <cstdio>

static unsigned creates, nativePresents, callbacks, destroys, attempts;
static bool decline, fault;
static VkSwapchainKHR swap = reinterpret_cast<VkSwapchainKHR>(uintptr_t(1));

static VKAPI_ATTR VkResult VKAPI_CALL create(VkDevice, const VkSwapchainCreateInfoKHR*,
    const VkAllocationCallbacks*, VkSwapchainKHR* out) {
  ++creates;
  *out=swap;
  return VK_SUCCESS;
}
static VKAPI_ATTR void VKAPI_CALL destroy(VkDevice,VkSwapchainKHR s,const VkAllocationCallbacks*) {
  assert(s==swap);
  ++destroys;
}
static VKAPI_ATTR VkResult VKAPI_CALL present(VkQueue,const VkPresentInfoKHR*) {
  ++nativePresents;
  return VK_SUCCESS;
}
static LdbWsiProviderV2 provider{
  sizeof(LdbWsiProviderV2),2,nullptr,
  [](void*,PFN_vkCreateSwapchainKHR f,VkDevice d,const VkSwapchainCreateInfoKHR* info,
      const VkAllocationCallbacks* a,VkSwapchainKHR* out) {
    ++attempts;
    if (decline) return VK_ERROR_FEATURE_NOT_PRESENT;
    return f(d,info,a,out);
  },
  [](void*,PFN_vkGetSwapchainImagesKHR f,VkDevice d,VkSwapchainKHR s,uint32_t* n,VkImage* images) {
    return f(d,s,n,images);
  },
  [](void*,PFN_vkAcquireNextImageKHR f,VkDevice d,VkSwapchainKHR s,uint64_t timeout,
      VkSemaphore sem,VkFence fence,uint32_t* index) { return f(d,s,timeout,sem,fence,index); },
  [](void*,PFN_vkQueuePresentKHR f,VkQueue q,const VkPresentInfoKHR* info) {
    ++callbacks;
    auto r=f(q,info);
    if (fault) throw 1;
    return r;
  },
  [](void*,PFN_vkDestroySwapchainKHR f,VkDevice d,VkSwapchainKHR s,const VkAllocationCallbacks* a) {
    f(d,s,a);
  }
};
int main() {
  ldb::DisplayTracker tracker;
  auto generation=tracker.created(swap);
  assert(generation && !tracker.created(swap));
  auto acquiredA=tracker.acquired(swap,1);
  auto acquiredB=tracker.acquired(swap,0);
  auto first=tracker.presenting(swap,0,{9,17,101});
  auto second=tracker.presenting(swap,1,{9,17,102});
  assert(first.acquireId==acquiredB.acquireId && second.acquireId==acquiredA.acquireId);
  assert(first.presentId!=second.presentId && first.source.renderFrameId==second.source.renderFrameId);
  assert(!tracker.presenting(swap,1).presentId && !tracker.acquired(swap,32).acquireId);
  assert(tracker.acquired(swap,1).acquireId);
  tracker.retiring(swap);
  assert(tracker.created(swap)>generation && !tracker.presenting(swap,1).presentId);
  VkDevice device=reinterpret_cast<VkDevice>(uintptr_t(1));
  VkImage handles[]={reinterpret_cast<VkImage>(uintptr_t(5)),reinterpret_cast<VkImage>(uintptr_t(9))};
  assert(tracker.images(device,swap,2,handles));
  LdbLinkedFrameV2 f{};
  f.output.pass.stage=LDB_PASS_FINAL;
  f.output.pass.base.device=device;
  f.output.pass.base.frameId=42;
  f.output.origin={7,1,9,123,21,5,3};
  f.target=handles[1];
  uint64_t client=0x100000003ull;
  struct Marker {
    uint32_t channel,type,deviceId,bytes;
    uint64_t deviceGeneration,renderFrameId;
    const void* data;
  } msg{41,22,7,8,9,123,&client};
  assert(!tracker.clientMessage(msg,42,22));
  msg.bytes=4;
  assert(!tracker.clientMessage(msg,41,22));
  msg.bytes=8;
  assert(tracker.clientMessage(msg,41,22) && tracker.clientMessage(msg,41,22));
  assert(!tracker.link(f));
  tracker.acquired(swap,1);
  tracker.acquired(swap,0);
  assert(tracker.link(f) && !tracker.link(f));
  assert(!tracker.presenting(swap,0).origin.presentId);
  auto linked=tracker.presenting(swap,1);
  assert(linked.source.clientFrameId==client);
  auto output=[&] {
    assert(tracker.acquired(swap,1).acquireId && tracker.link(f));
    return tracker.presenting(swap,1).source.clientFrameId;
  };
  ++f.output.pass.base.frameId;
  assert(output()==client);
  f.output.origin.deviceGeneration=10;
  assert(!output());
  f.output.origin.deviceGeneration=9;
  ++client;
  assert(!tracker.clientMessage(msg,41,22) && !output());
  msg.renderFrameId=f.output.origin.renderFrameId=124;
  assert(tracker.clientMessage(msg,41,22) && output()==client);
  assert(tracker.acquired(swap,1).acquireId && tracker.link(f));
  for (int i=0;i<64;++i) {
    ++msg.renderFrameId;
    assert(tracker.clientMessage(msg,41,22));
  }
  assert(tracker.presenting(swap,1).source.clientFrameId==client && !output());
  std::puts("HEV2_CLIENT_MARKER_PASS repeated conflict reset eviction");
  assert(linked.origin.revision==5 && linked.source.renderFrameId==123 && linked.source.outputFrameId==42);
  tracker.acquired(swap,1);
  assert(!tracker.presenting(swap,1).origin.presentId);
  ldb_wsi::Binding a,b;
  VkSwapchainKHR image{};
  auto build=[&](auto& binding) {
    image=VK_NULL_HANDLE;
    assert(binding.create(create,nullptr,nullptr,nullptr,&image)==VK_SUCCESS && image==swap);
  };
  auto drop=[&](auto& binding){binding.destroy(destroy,nullptr,swap,nullptr);};
  auto show=[&](auto& binding){return binding.present(present,nullptr,nullptr);};
  auto incomplete=provider;
  incomplete.present=nullptr;
  assert(!LdbHev2RegisterWsiV2(1,&incomplete) && !LdbHev2RegisterWsiV2(0,&provider));
  assert(LdbHev2RegisterWsiV2(1,&provider)==1 && !LdbHev2RegisterWsiV2(2,&provider));
  decline=true;
  build(a);
  assert(show(a)==VK_SUCCESS && !callbacks && nativePresents==1);
  drop(a);
  decline=false;
  build(a);
  build(b);
  assert(!LdbHev2ReleaseWsiV2(2) && LdbHev2ReleaseWsiV2(1)==2);
  drop(a);
  assert(LdbHev2ReleaseWsiV2(1)==2);
  build(a);
  assert(attempts==3 && show(a)==VK_SUCCESS && !callbacks);
  assert(show(b)==VK_SUCCESS && callbacks==1);
  drop(b);
  assert(LdbHev2ReleaseWsiV2(1)==1);
  drop(a);
  assert(LdbHev2RegisterWsiV2(3,&provider)==1);
  build(a);
  fault=true;
  assert(show(a)==VK_ERROR_DEVICE_LOST && callbacks==2 && nativePresents==4);
  drop(a);
  build(a);
  assert(show(a)==VK_SUCCESS && callbacks==2 && nativePresents==5);
  drop(a);
  assert(LdbHev2ReleaseWsiV2(3)==1 && destroys==creates && creates==6);
  std::puts("HEV2_WSI_REGISTRY_PASS");
}
