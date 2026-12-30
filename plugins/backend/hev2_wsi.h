// SPDX-License-Identifier: MIT
#pragma once
#include "ldb_wsi.h"
#include <mutex>

namespace ldb_wsi {
struct Registry {
  std::mutex mutex;
  uint64_t owner=0;
  uint64_t leases=0;
  bool draining=false;
  LdbWsiProviderV2 api{};
};
inline Registry registry;

class Binding {
  LdbWsiProviderV2 api{};
  void detach(bool fault) {
    if (!api.create) return;
    std::lock_guard<std::mutex> guard(registry.mutex);
    registry.draining |= fault;
    --registry.leases;
    api = {};
  }
  VkResult observe(VkResult result) const {
    if (api.create && result<0 && result!=VK_ERROR_OUT_OF_DATE_KHR &&
        result!=VK_ERROR_SURFACE_LOST_KHR) {
      std::lock_guard<std::mutex> guard(registry.mutex);
      registry.draining=true;
    }
    return result;
  }
public:
  Binding() = default;
  Binding(const Binding&) = delete;
  Binding& operator=(const Binding&) = delete;
  ~Binding() { detach(true); }

  VkResult create(PFN_vkCreateSwapchainKHR native, VkDevice device, const VkSwapchainCreateInfoKHR* info,
                  const VkAllocationCallbacks* alloc, VkSwapchainKHR* out) {
    if (api.create) return VK_ERROR_INITIALIZATION_FAILED;
    {
      std::lock_guard<std::mutex> guard(registry.mutex);
      if (registry.owner && !registry.draining) {
        api=registry.api;
        ++registry.leases;
      }
    }
    if (api.create) {
      VkSwapchainKHR handle=VK_NULL_HANDLE;
      VkResult result;
      try { result=api.create(api.context,native,device,info,alloc,&handle); }
      catch (...) { detach(true); return VK_ERROR_DEVICE_LOST; }
      if (result==VK_SUCCESS && handle) {
        *out=handle;
        return VK_SUCCESS;
      }
      const bool decline=result==VK_ERROR_FEATURE_NOT_PRESENT;
      detach(!decline);
      if (!decline) return result==VK_SUCCESS ? VK_ERROR_INITIALIZATION_FAILED : result;
    }
    return native(device,info,alloc,out);
  }

  VkResult getImages(PFN_vkGetSwapchainImagesKHR native, VkDevice d, VkSwapchainKHR s,
                     uint32_t* count, VkImage* images) {
    if (!api.create) return native(d,s,count,images);
    try { return observe(api.getImages(api.context,native,d,s,count,images)); }
    catch (...) { return observe(VK_ERROR_DEVICE_LOST); }
  }
  VkResult acquire(PFN_vkAcquireNextImageKHR native, VkDevice d, VkSwapchainKHR s, uint64_t timeout,
                   VkSemaphore sem, VkFence fence, uint32_t* index) {
    if (!api.create) return native(d,s,timeout,sem,fence,index);
    try { return observe(api.acquire(api.context,native,d,s,timeout,sem,fence,index)); }
    catch (...) { return observe(VK_ERROR_DEVICE_LOST); }
  }
  VkResult present(PFN_vkQueuePresentKHR native, VkQueue q, const VkPresentInfoKHR* info) {
    if (!api.create) return native(q,info);
    try { return observe(api.present(api.context,native,q,info)); }
    catch (...) { return observe(VK_ERROR_DEVICE_LOST); }
  }
  void destroy(PFN_vkDestroySwapchainKHR native, VkDevice d, VkSwapchainKHR s, const VkAllocationCallbacks* alloc) {
    if (!api.create) { native(d,s,alloc); return; }
    try { api.destroy(api.context,native,d,s,alloc); }
    catch (...) { detach(true); return; }
    detach(false);
  }
};
}
