// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>

// x64 Host thread only. Except updateWorker, pointers expire on return.
// Finish writes to the current backbuffer before calling presentOnce.
// Calling it again returns the cached HRESULT. If omitted, Host calls it.
// No retention of borrowed objects, recursive D3D9 Present or direct WSI ownership.
typedef int32_t (*LDBPresentBatchV2)(uint32_t, void*, int32_t (*)(void*));
// On the device FIFO thread after a successful primary Present and before the
// next command. Return an owned, same-size non-MSAA RT or NULL to stop. Keep the
// RT alive until the next callback; do not return a game swapchain buffer.
typedef void* (*LDBIdleFrameV2)(void* state,void* device,uint64_t sourcePresentId,uint32_t ordinal);
typedef int32_t (*LDBOutputSurfaceV2)(void* device,void* surface);
typedef struct LDBPresentCallV2 {
    uint32_t size, deviceId, commandUid, flags;
    uint64_t presentId;
    void *device, *swapchain, *context;
    int32_t (*presentOnce)(void* context);
    // Optional DXVK 2.6.1 extension. Request 1..4 copies of this frame.
    // Exclusive with presentOnce. Returns D3D9 HRESULT, not output count.
    // GDI, latency tracking and acquisition failures may reduce the count.
    int32_t (*repeatFrame)(void* context, uint32_t count);
    // Arm only during onPresent. The Host schedules idle work after a successful
    // native Device::Present or confirmed primary SwapChain::Present. Keep state
    // valid until the next FIFO command or shutdown.
    void* scheduleContext;
    int32_t (*scheduleIdle)(void*,uint32_t intervalMs,LDBIdleFrameV2,void* state);
    // Check size before reading. Only the @present owner may arm this
    // during onPresent. Cycle 1..4 immutable, plugin-owned RTs at 1..1000 ms
    // after a successful primary Present. The Host pins each surface until
    // replacement retirement, Present, BeforeReset, teardown or disable.
    // Mutually exclusive with scheduleIdle. Zero means unavailable/rejected.
    int32_t (*scheduleWorker)(void*,uint32_t intervalMs,void* const* surfaces,uint32_t count);
    // Only the owner may copy this function pointer and presentId. After
    // arming, publish a ready immutable replacement set from a producer
    // thread (never a backend callback). Nonzero revisions strictly increase.
    // 1 = queued, 0 = inactive/stale/busy/invalid. Latest queued set wins.
    // Admission does not imply display, GPU completion or safe reuse.
    int32_t (*updateWorker)(uint64_t presentId,uint64_t revision,void* const* surfaces,uint32_t count);
} LDBPresentCallV2;
typedef void (*LDBPresentHandlerV2)(const LDBPresentCallV2*);
