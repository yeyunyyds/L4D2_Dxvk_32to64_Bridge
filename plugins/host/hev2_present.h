// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>

// x64 Host thread only. All pointers expire when onPresent returns.
// Finish writes to the current backbuffer before calling presentOnce.
// Calling it again returns the cached HRESULT. If omitted, Host calls it.
// No asynchronous retention, recursive D3D9 Present or direct WSI ownership.
typedef struct LDBPresentCallV2 {
    uint32_t size, deviceId, commandUid, flags;
    uint64_t presentId;
    void *device, *swapchain, *context;
    int32_t (*presentOnce)(void* context);
} LDBPresentCallV2;
typedef void (*LDBPresentHandlerV2)(const LDBPresentCallV2*);
