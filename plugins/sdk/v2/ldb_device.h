// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>

// Optional Win64 exports in d3d9vk_x64.dll. Resolve both via GetProcAddress.
// Register once before device creation using your nonzero plugin ID. Requests
// apply to future devices only. Pass flags=0 to withdraw future requests.
// A nonzero return indicates registration, not a grant. Query the VkDevice
// after DeviceCreated. Unknown IDs/devices yield zero. Requery on recreation.
// DXVK owns the queue. Serialize access and drain all private submissions
// before Reset/Destroy. Only submit plugin-owned resources: no shared image
// ownership transfer is implied. Never submit independently on DXVK's queues.
// Opt in before creation. Enables D3D9 device locking for worker output.
#define LDB_DEVICE_WORKER       32u
#define LDB_DEVICE_COMPUTE       1u
#define LDB_DEVICE_TIMESTAMPS    2u  // VK_EXT_calibrated_timestamps
#define LDB_DEVICE_SEMAPHORE_NT  4u  // VK_KHR_external_semaphore_win32
#define LDB_DEVICE_MEMORY_NT     8u  // VK_KHR_external_memory_win32
#define LDB_DEVICE_TIMELINE     16u  // Vulkan 1.2 timelineSemaphore
#pragma pack(push,8)
typedef struct LdbHev2DeviceGrant {
  uint32_t size, flags, family, index;
  void* queue;
} LdbHev2DeviceGrant;
#pragma pack(pop)
typedef uint32_t (*LdbHev2RequestDeviceFn)(uint64_t ownerId, uint32_t flags);
typedef uint32_t (*LdbHev2QueryDeviceFn)(uint64_t ownerId, void* vkDevice, LdbHev2DeviceGrant* out);
