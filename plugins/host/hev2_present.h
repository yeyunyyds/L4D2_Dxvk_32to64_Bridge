// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>

// x64 Host thread only. All pointers expire when onPresent returns.
// Finish writes to the current backbuffer before calling presentOnce.
// Calling it again returns the cached HRESULT. If omitted, Host calls it.
// No asynchronous retention, recursive D3D9 Present or direct WSI ownership.
typedef int32_t (*LDBPresentBatchV2)(uint32_t, void*, int32_t (*)(void*));
typedef struct LDBPresentCallV2 {
    uint32_t size, deviceId, commandUid, flags;
    uint64_t presentId;
    void *device, *swapchain, *context;
    int32_t (*presentOnce)(void* context);
    // Optional DXVK 2.6.1 extension. Request 1..4 copies of this frame.
    // Exclusive with presentOnce. Returns D3D9 HRESULT, not output count.
    // GDI, latency tracking and acquisition failures may reduce the count.
    int32_t (*repeatFrame)(void* context, uint32_t count);
} LDBPresentCallV2;
typedef void (*LDBPresentHandlerV2)(const LDBPresentCallV2*);
