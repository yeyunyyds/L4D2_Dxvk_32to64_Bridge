// SPDX-License-Identifier: MIT
#pragma once
#include <stdint.h>
#include <windows.h>
#include <d3d9.h>

#define LDB_GPU_V2 0x47505532u
#define LDB_GPU_REVISION 1u
#define LDB_GPU_MAX_IMAGES 8u

// x64 only. Handles are borrowed, represented here without requiring Vulkan SDK.
// Cast getInstanceProcAddr to PFN_vkGetInstanceProcAddr. Queue access is
// restricted to the Host submission service. No independent queue operations.
#pragma pack(push,8)
typedef struct LDBGpuContext {
  void *instance, *physicalDevice, *device, *queue;
  uint32_t queueIndex, queueFamily;
  FARPROC getInstanceProcAddr;
} LDBGpuContext;

typedef struct LDBGpuImage {
  uint64_t image;
  uint32_t layout, format, width, height, depth, samples, usage, mipLevels, layers;
} LDBGpuImage;

// Called synchronously after flushing the producer. Return an executable
// primary VkCommandBuffer from this graphics family, or NULL to cancel.
// Record read-only access to the indicated full images. Insert both barriers
// (previous writes -> read, read -> following DXVK work) and restore layouts.
// No D3D, queue calls, reentrancy or retained image handles. Keep command
// buffers, descriptors and plugin-owned resources alive until completion.
typedef void* (WINAPI *LDBGpuRecord)(void*, const LDBGpuContext*, const LDBGpuImage*, uint32_t);

// Host dispatch thread only. submitRead is valid during BeforePresent only.
// Requires the HEV2 read overlay (E_NOINTERFACE if unavailable). Before
// recording, DXVK ends suspended passes and materializes deferred clears in
// command-stream order. Queue locking orders submissions, not GPU completion.
// Accepts default-pool standalone surfaces and whole 2D textures. One fence
// token per submission, pins all inputs. Never cache the image across calls.
// completion returns S_FALSE while pending, S_OK when complete. Call release
// once after observing completion or to abandon a token (deferred reclaim).
// Reset / Destroy invalidate tokens and drain outstanding work before callbacks.
// A timeout or indeterminate drain result suppresses further plugin callbacks
// for that device. The Host retains inputs until verified completion or loss.
// A record callback returning NULL or throwing causes E_ABORT without a submit.
// No historical content retention or cross-queue ownership is implied.
typedef struct LDBGpuApi {
  uint32_t size, version;
  HRESULT (WINAPI *context)(IDirect3DDevice9*, LDBGpuContext*);
  HRESULT (WINAPI *submitRead)(IDirect3DDevice9*, IDirect3DResource9* const*,
    uint32_t, LDBGpuRecord, void*, uint64_t*);
  HRESULT (WINAPI *completion)(IDirect3DDevice9*, uint64_t);
  HRESULT (WINAPI *release)(IDirect3DDevice9*, uint64_t);
} LDBGpuApi;
// Optional snapshot chain. Query by its own ID. Same scope as submitRead.
// Supply a fresh unsignalled binary semaphore and an executable consumer.
// owner=0 uses graphics, otherwise the owner's exclusive compute grant.
// Serialize all access to that grant. Use plugin-owned concurrent resources
// across families. Never reference DXVK images from the consumer. Keep both
// commands, semaphore and snapshot alive until completion(token)==S_OK.
// S_FALSE with nonzero token means only the producer ran. Drain that token,
// discard the snapshot and destroy (do not reuse) the signalled semaphore.
#define LDB_GPU_CHAIN_V2 0x43484e32u
typedef struct LDBGpuChain {
  uint64_t owner, semaphore;
  void* consumer;
} LDBGpuChain;
typedef struct LDBGpuChainApi {
  uint32_t size, version;
  HRESULT (WINAPI *submit)(IDirect3DDevice9*, IDirect3DResource9* const*,
    uint32_t, LDBGpuRecord, void*, uint64_t*, const LDBGpuChain*);
} LDBGpuChainApi;
// LDB_GPU_CHAIN_V2 revision 2. A plugin-owned exclusive image may
// leave graphics only with a matching return submission. Record paired
// release/acquire barriers (ldb_ownership.h) in the three command buffers.
// Never transfer a borrowed DXVK image. Both binary semaphores are fresh.
// S_FALSE means partial submission: drain the token, then DESTROY the
// private snapshot and semaphores. No ownership or re-use is guaranteed.
typedef struct LDBGpuRoundTrip {
  LDBGpuChain outbound;
  uint64_t returned;
  void* reacquire;
  uint32_t graphicsFamily, consumerFamily;
} LDBGpuRoundTrip;
typedef struct LDBGpuRoundTripApi {
  uint32_t size, version;
  HRESULT (WINAPI *submit)(IDirect3DDevice9*, IDirect3DResource9* const*,
    uint32_t, LDBGpuRecord, void*, uint64_t*, const LDBGpuRoundTrip*);
} LDBGpuRoundTripApi;
// BeforePresent only. Same read contract as submitRead, standalone surfaces
// only. The Host pins each precise allocation through fence retirement.
// Pass Event.deviceGeneration (nonzero). Identities are returned on S_OK,
// never handles or permission to sample prior content. Compare all fields.
// No foreign-family ownership transfer of the originals is authorized.
#define LDB_GPU_PIN_V2 0x50494e32u
typedef struct LDBGpuIdentity {
  uint64_t deviceGeneration, imageId, storageGeneration;
} LDBGpuIdentity;
typedef struct LDBGpuPinApi {
  uint32_t size, version;
  HRESULT (WINAPI *submit)(IDirect3DDevice9*, IDirect3DResource9* const*,
    uint32_t, LDBGpuRecord, void*, uint64_t*, uint64_t, LDBGpuIdentity*);
} LDBGpuPinApi;
// CHAIN revision 3 combines pinned graphics inputs with revision 2
// private-image barriers. Retry the failed consumer or return exactly once
// only for Vulkan OOM (no submitted work). Never replay a successful leg.
// RETURN_QUEUED requires completion()==S_OK before reuse. DISCARD means
// drain token then destroy private objects. LOST requires device teardown.
// UNKNOWN: keep objects isolated until completion or confirmed device loss.
// A nonzero token must be retired even on a failed HRESULT.
enum LDBGpuDisposition {
  LDB_GPU_UNTOUCHED, LDB_GPU_RETURN_QUEUED, LDB_GPU_DISCARD, LDB_GPU_LOST, LDB_GPU_UNKNOWN,
  LDB_GPU_RESCUED, LDB_GPU_ISOLATED
};
typedef struct LDBGpuOutcome {
  uint32_t disposition, retries;
  int32_t result;
} LDBGpuOutcome;
typedef struct LDBGpuRecoveryApi {
  uint32_t size, version;
  HRESULT (WINAPI *submit)(IDirect3DDevice9*, IDirect3DResource9* const*,
    uint32_t, LDBGpuRecord, void*, uint64_t*, const LDBGpuRoundTrip*,
    uint64_t, LDBGpuIdentity*, LDBGpuOutcome*);
} LDBGpuRecoveryApi;
// Optional trusted x64 original-image transfer, BeforePresent only.
// One exclusive non-shared single-sample color RT. Distinct granted compute
// family required. Allocate four distinct primaries before calling. In record,
// encode graphics release (return it), consumer acquire + read + release,
// rescue acquire + release WITHOUT reads, and graphics reacquire.
// Use identical full ranges and family/layout pairs on each side, restore
// original layout, ALL_COMMANDS semaphore dependencies supplied by Host.
// No other access until graphics reacquire. No retained raw image handles.
// S_FALSE + RESCUED: no read ran. Wait for token before reusing commands.
// ISOLATED/UNKNOWN/LOST: terminal device teardown, no fallback on this device.
// Retire any nonzero token including on failed HRESULT. See HEV2.md.
#define LDB_GPU_BORROW_V2 0x42525732u
typedef struct LDBGpuBorrowApi {
  uint32_t size, version;
  HRESULT (WINAPI *submit)(IDirect3DDevice9*, IDirect3DResource9*, LDBGpuRecord,
    void*, uint64_t*, const LDBGpuRoundTrip*, void* rescue, uint64_t,
    LDBGpuIdentity*, LDBGpuOutcome*);
} LDBGpuBorrowApi;
// Enable on DeviceCreated before creating resources. Applies to future
// DEFAULT pool, staging-backed vertex and index buffers only. BeforePresent
// record sees borrowed slices, not entire VkBuffers. Read-only graphics queue,
// plugin records write->read and read->later writes barriers. Never retain
// handles. Copy identities only. uploadSerial counts D3D9 staging uploads,
// not arbitrary GPU writes. Drain any nonzero token even on unknown failure.
#define LDB_GPU_BUFFER_V2 0x42465532u
// Revision 2 additionally accepts unlocked direct dynamic inputs up to 1 MiB.
// A snapshot is a separate transfer source. Identity and uploadSerial describe
// the original. Only consume initialized ranges. Direct serial counts accepted
// writable locks. No concurrent CPU writes or outstanding GPU writes allowed.
#define LDB_GPU_BUFFER_SNAPSHOT 1u
typedef struct LDBGpuBuffer {
  uint64_t buffer, offset, length, usage;
  uint64_t bufferId, storageGeneration, uploadSerial, deviceGeneration;
  uint32_t resourceType, flags;
} LDBGpuBuffer;
typedef void* (WINAPI *LDBGpuBufferRecord)(void*,const LDBGpuContext*,const LDBGpuBuffer*,uint32_t);
typedef struct LDBGpuBufferApi {
  uint32_t size,version;
  HRESULT (WINAPI *enable)(IDirect3DDevice9*);
  HRESULT (WINAPI *submit)(IDirect3DDevice9*,IDirect3DResource9* const*,uint32_t,
    LDBGpuBufferRecord,void*,uint64_t*,uint64_t);
} LDBGpuBufferApi;
#pragma pack(pop)
