// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>
#include <vulkan/vulkan.h>

// Win64 only. Resolve LdbHev2RegisterWsiV2 and LdbHev2ReleaseWsiV2 from
// the loaded Remote DXVK module. Register before the first swapchain.
// One process-wide provider, snapshotted separately for each new swapchain.
// Registration returns 1 or 0 (invalid/busy). Release returns 0 (wrong ID),
// 1 (fully drained), or 2 (draining, poll again later). Keep callback code
// and state alive until 1. Release does not interrupt a live swapchain.
//
// Calls are synchronous and may run on different DXVK threads. No re-entry
// into the bridge, queue locking or exceptions across the ABI. The native
// PFN is the original DXVK function. Forward every pNext, semaphore, fence,
// image index, present ID and allocator with standard Vulkan semantics.
// Return a real VkSwapchainKHR usable by DXVK's HDR, wait and latency APIs.
// Create may decline *before* acquiring resources with VK_ERROR_FEATURE_NOT_PRESENT.
// All failed Create calls must leave no owned resources. Once accepted the
// provider remains responsible through Destroy. Present is never replayed.
#pragma pack(push,8)
typedef struct LdbWsiProviderV2 {
  uint32_t size,version;
  void* context;
  VkResult (*create)(void*, PFN_vkCreateSwapchainKHR, VkDevice, const VkSwapchainCreateInfoKHR*,
                     const VkAllocationCallbacks*, VkSwapchainKHR*);
  VkResult (*getImages)(void*, PFN_vkGetSwapchainImagesKHR, VkDevice, VkSwapchainKHR, uint32_t*, VkImage*);
  VkResult (*acquire)(void*, PFN_vkAcquireNextImageKHR, VkDevice, VkSwapchainKHR, uint64_t,
                      VkSemaphore, VkFence, uint32_t*);
  VkResult (*present)(void*, PFN_vkQueuePresentKHR, VkQueue, const VkPresentInfoKHR*);
  void (*destroy)(void*, PFN_vkDestroySwapchainKHR, VkDevice, VkSwapchainKHR, const VkAllocationCallbacks*);
} LdbWsiProviderV2;
#pragma pack(pop)
typedef uint32_t (*LdbHev2RegisterWsiFn)(uint64_t, const LdbWsiProviderV2*);
typedef uint32_t (*LdbHev2ReleaseWsiFn)(uint64_t);
