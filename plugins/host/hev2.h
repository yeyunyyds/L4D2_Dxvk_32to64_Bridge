// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>
#include <windows.h>
#include <d3d9.h>
#include "hev2_present.h"

#define LDB_ABI_V2 2u
#define LDB_EVENT_BIT(kind) (UINT64_C(1) << ((kind)-1))
#define LDB_LIFECYCLE_MASK UINT64_C(63)
#define LDB_FIFO_DRAW_MASK UINT64_C(192)
#define LDB_CAP_LIFECYCLE UINT64_C(1)
#define LDB_CAP_ORDERED UINT64_C(2)
#define LDB_CAP_FIFO_DRAW UINT64_C(4)
#define LDB_CAP_GPU_QUERY UINT64_C(8)
#define LDB_CAP_PRESENT_ONCE UINT64_C(16)
#define LDB_CAP_PROVIDER UINT64_C(32)
#define LDB_CAP_EXCHANGE UINT64_C(64)
#define LDB_CAP_TELEMETRY UINT64_C(128)
#define LDB_TELEMETRY_V2 0x54454c32u
#define LDB_EXCHANGE_V2 0x45584332u

enum LDBEventKind {
  LDB_DEVICE_CREATED=1, LDB_DEVICE_DESTROY=2, LDB_BEFORE_PRESENT=3,
  LDB_AFTER_PRESENT=4, LDB_BEFORE_RESET=5, LDB_AFTER_RESET=6,
  LDB_BEFORE_FIFO_DRAW=7, LDB_AFTER_FIFO_DRAW=8
};
enum LDBEventFlags { LDB_SWAP_CHAIN=1, LDB_RESET_EX=2 };

// The FIFO reader owns event/message and all pointed-to data until return.
// Frame numbers delimit Host Present attempts, not GPU completion or display.
// Draw events cover only unbatched D3D9 FIFO calls. Zero means unassigned.
#pragma pack(push,8)
typedef struct LDBEventV2 {
  uint32_t size,version,kind,deviceId,uid;
  int32_t result;
  uint32_t flags,reserved;
  IDirect3DDevice9* device;
  IDirect3DSwapChain9* swapchain;
  uint64_t renderFrameId,drawId,deviceGeneration;
} LDBEventV2;

typedef struct LDBMessageV2 {
  uint32_t size,version,deviceId,uid,channel,type,bytes,reserved;
  IDirect3DDevice9* device;
  const void* data;
  uint64_t renderFrameId,deviceGeneration;
} LDBMessageV2;

// Query LDB_EXCHANGE_V2, revision 1. Host-thread BeforePresent only.
// Publish immutable resources produced on this device's D3D9 stream.
// A later callback may borrow until return. No foreign queue writes.
// The Host releases its references at the end of this dispatch.
typedef struct LDBExchangeV2 {
  uint32_t size,version;
  BOOL (WINAPI *publish)(uint32_t topic, IDirect3DResource9* image);
  IDirect3DResource9* (WINAPI *read)(uint64_t pluginId, uint32_t topic);
} LDBExchangeV2;

// Query LDB_TELEMETRY_V2 revision 1 after requesting LDB_CAP_TELEMETRY.
// FIFO thread only. Times use monotonic Host nanoseconds, unrelated to GPU
// timestamps or actual display. A sample is published AFTER all AfterPresent
// listeners return and replaced on the next attempt, including failed presents.
// callbackNs sums event, ordered message and presenter callbacks on this
// device since the previous attempt or reset, excluding nested native Present.
// latest copies into the caller's storage. FALSE before first sample, after
// successful Reset, or when a device is retired or quarantined.
typedef struct LDBFrameTimingV2 {
  uint32_t size, deviceId, commandUid;
  int32_t result;
  uint64_t deviceGeneration, renderFrameId;
  uint64_t presentBeginNs, presentEndNs, callbackNs, callbackCount;
} LDBFrameTimingV2;
typedef struct LDBTelemetryV2 {
  uint32_t size,version;
  BOOL (WINAPI *latest)(uint32_t deviceId, LDBFrameTimingV2* out);
} LDBTelemetryV2;

typedef struct LDBHostV2 {
  uint32_t size,version;
  uint64_t granted;
  const void* (WINAPI *queryInterface)(uint32_t id,uint32_t version);
} LDBHostV2;

// Query only describes a plugin. Do not start workers during negotiation.
// The host supplies writable size and version. Return the populated prefix
// size, never write beyond the input capacity. Use a nonzero stable pluginId.
// onStart receives a persistent service table. Return FALSE on rejection.
// All callbacks must be bounded and must not reenter the bridge.
typedef struct LDBPluginV2 {
  uint32_t size,version;
  uint64_t pluginId,requiredCaps,optionalCaps,eventMask;
  BOOL (WINAPI *onStart)(const LDBHostV2*);
  void (WINAPI *onEvent)(const LDBEventV2*);
  void (WINAPI *onMessage)(const LDBMessageV2*);
  LDBPresentHandlerV2 onPresent;
} LDBPluginV2;
typedef BOOL (WINAPI *LDBQueryV2)(uint32_t,LDBPluginV2*);
#pragma pack(pop)
#ifdef __cplusplus
extern "C" {
#endif
#if defined(LDB_BUILD_PLUGIN)
__declspec(dllexport)
#endif
BOOL WINAPI LDBHostExtensionGetApiV2(uint32_t version,LDBPluginV2* out);
#ifdef __cplusplus
}
#endif
