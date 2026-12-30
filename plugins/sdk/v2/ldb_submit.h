// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>

// Win64 Remote DXVK command lists only. No D3D9, Present or plugin submits.
// Register per VkDevice and nonzero epoch. Stop before device destruction.
// BEGIN is an attempt, RESULT is the VkResult (terminal on failure).
// FINISH reports the existing DXVK graphics + transfer timeline wait.
// Only FINISH with result==0 proves completion. frameHint may be zero.
enum LdbSubmitPhase { LDB_Q_BEGIN=1, LDB_Q_RESULT=2, LDB_Q_FINISH=3 };
typedef struct LdbSubmitEvent {
  uint64_t token, epoch, frameHint, graphics, transfer;
  uint32_t phase;
  int32_t result;
} LdbSubmitEvent;
typedef uint32_t (*LdbWatchQueueFn)(uint64_t owner,void* device,uint64_t epoch);
// Returns 1 for a live subscription, including empty reads. Copies up to
// capacity records and reports cumulative omitted attempts since registration.
typedef uint32_t (*LdbReadQueueFn)(uint64_t owner,void* device,LdbSubmitEvent* out,
    uint32_t capacity,uint32_t* count,uint64_t* missed);
// Join operation from LdbRenderEvent to the DXVK command list token.
// A link only means recorded. Require successful FINISH for execution.
// Read on the same watch, independently of the phase event cursor.
typedef struct LdbDrawLink {
  uint64_t operation, token, epoch;
} LdbDrawLink;
typedef uint32_t (*LdbReadDrawLinksFn)(uint64_t owner,void* device,LdbDrawLink* out,
    uint32_t capacity,uint32_t* count,uint64_t* missed);
typedef uint32_t (*LdbStopQueueFn)(uint64_t owner,void* device);
