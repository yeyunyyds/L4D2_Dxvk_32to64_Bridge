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

// Extension of the same registration entry. Pass &stages.base with version=3
// and size=sizeof(LdbStagePassV2). The record argument then points to the
// first member of LdbStageFrameV2. Legacy version 2 remains final-blit only.
// Draw boundaries require a matching subscribed D3D9 render operation.
// operation is its ID. frameId is zero outside the final blit. A boundary
// denotes a draw attempt, not proof that the driver executed a draw.
// Draw RT0 is borrowed read-only. Single-layer, single-mip color targets
// only. Run outside a render pass. Restore layout and never retain handles.
enum LdbPassStage {
  LDB_PASS_FINAL=1, LDB_PASS_BEFORE_DRAW=2, LDB_PASS_AFTER_DRAW=4
};
typedef struct LdbStagePassV2 {
  LdbPassV2 base;
  uint32_t stages, reserved;
} LdbStagePassV2;
typedef struct LdbStageFrameV2 {
  LdbPassFrameV2 base;
  uint64_t operation;
  uint32_t stage, reserved;
} LdbStageFrameV2;

// Version 4 uses the same LdbStagePassV2 registration. Final blit only:
// mode 1 native/repeat, 2 idle, 3 worker. Zero means unavailable.
// Host scheduling ancestry is not the pixel provenance of a generated RT.
typedef struct LdbOutputOrigin {
  uint64_t deviceId, commandUid, deviceGeneration, renderFrameId, presentId, revision, mode;
} LdbOutputOrigin;
typedef struct LdbOutputFrameV2 {
  LdbStageFrameV2 pass;
  LdbOutputOrigin origin;
} LdbOutputFrameV2;

// Version 5 extends version 4. target is an identity key only. Never record
// commands targeting it. Pass the frame synchronously to DisplayTracker::link.
typedef struct LdbLinkedFrameV2 {
  LdbOutputFrameV2 output;
  VkImage target;
} LdbLinkedFrameV2;

// Version 6. select runs synchronously on the D3D9 frontend under the
// device lock, after the corresponding before-event, only for operations
// reaching CS emission. Return zero to skip both boundaries without a
// render pass break. This never suppresses the original draw. Non-blocking,
// no reentry. The record frame has the version 5 layout.
typedef uint32_t (*LdbSelectDrawV2)(void* context,uint64_t operation);
typedef struct LdbFilteredPassV2 {
  LdbStagePassV2 stages;
  LdbSelectDrawV2 select;
} LdbFilteredPassV2;
