// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>

// x64 D3D9 frontend events, synchronous under the device lock. No reentry,
// blocking, retaining pointers, COM calls or queue work. Handles are borrowed
// D3D9 interfaces, not GPU completion proofs. Register after DeviceCreated.
// Release before Destroy and retry until 1 before unloading user data.
enum LdbRenderKind {
  LDB_R_BEGIN=0, LDB_R_END, LDB_R_TARGET, LDB_R_DEPTH, LDB_R_CLEAR,
  LDB_R_STRETCH, LDB_R_RESOLVE, LDB_R_DRAW, LDB_R_INDEXED, LDB_R_UP,
  LDB_R_INDEXED_UP, LDB_R_COUNT
};
#define LDB_RENDER_BIT(k) (1u << (k))
typedef struct LdbRenderEvent {
  uint32_t size, kind, after, index;
  uint64_t operation, generation;
  int32_t result; // valid after only
  uint32_t textureCount;
  void *device, *source, *destination, *depth;
  void *targets[4], *textures[21]; // DXVK sampler order
  // Optional tail. Check size before accessing. D3D9 bindings, not UP data.
  // These are opaque observations, never retained COM references.
  void *vertexDecl, *vertexShader, *pixelShader, *indices;
  struct { void* buffer; uint32_t offset, stride, frequency; } streams[16];
} LdbRenderEvent;
typedef struct LdbRenderSink {
  uint32_t size, version, mask, reserved;
  uint64_t generation; // nonzero caller epoch, replace on Reset
  void* user;
  void (*observe)(void*, const LdbRenderEvent*);
} LdbRenderSink;
typedef uint32_t (*LdbRegisterRenderFn)(uint64_t owner, void* device, const LdbRenderSink*);
typedef uint32_t (*LdbReleaseRenderFn)(uint64_t owner, void* device);
