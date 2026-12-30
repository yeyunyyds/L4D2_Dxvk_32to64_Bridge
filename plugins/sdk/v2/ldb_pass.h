// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>
#include <vulkan/vulkan_core.h>

// x64 only. One registration per VkDevice. DXVK calls record once per
// acquired output on its command-stream thread, before the final blit.
// frameId is DXVK's per-window output serial, token is unique per invocation.
// Only token remains valid after record returns. Never retain image handles.
// Return an executable graphics-family SECONDARY command buffer recorded
// outside a render pass, or NULL to skip. Do not submit or call D3D9 here.
// DXVK inserts memory dependencies before/after execution. The plugin must
// restore the supplied image layout, obey usage, and never transfer ownership.
// A write affects subsequent repeated outputs sharing the same source.
// Keep private resources and command buffers alive until retired(token,1).
// retired(token,0) indicates abandonment or device loss, not a completion
// proof. Never recycle these resources on a live device without separate proof.
// Both callbacks can overlap. They must not block, reenter DXVK or throw.
typedef struct LdbPassFrameV2 {
  uint64_t token, frameId;
  VkDevice device;
  VkImage image;
  VkFormat format;
  VkExtent3D extent;
  VkImageLayout layout;
  VkImageUsageFlags usage;
  VkSampleCountFlagBits samples;
} LdbPassFrameV2;

typedef struct LdbPassV2 {
  uint32_t size, version; // sizeof(LdbPassV2), 2
  void* context;
  VkCommandBuffer (*record)(void*, const LdbPassFrameV2*);
  void (*retired)(void*, uint64_t token, uint32_t completed);
} LdbPassV2;

// Resolve LdbHev2RegisterPassV2 and LdbHev2ReleasePassV2 on d3d9vk_x64.dll.
// Register returns 1 on success. Release is nonblocking: 0 wrong owner,
// 1 fully detached, 2 draining (retry later). Stop before device destruction.
// Do not unload callbacks or free context until fully detached.
typedef uint32_t (*LdbHev2RegisterPassFn)(uint64_t, VkDevice, const LdbPassV2*);
typedef uint32_t (*LdbHev2ReleasePassFn)(uint64_t, VkDevice);
