// SPDX-License-Identifier: MIT
// Compile-only x64 check that the actual S3 registry APIs, M105 Host CAS,
// and versioned official261 DXVK receiver agree on types and call signatures.
// Source is experimental only: does not hook the game's original PSCS queue.
#include "../experiments/ipc-3.0/direct-span/m105_host_dxvk_v2_adapter.h"
#include "../experiments/ipc-3.0/direct-span/m105_m102_registry_adapter.h"
#include "../experiments/ipc-3.0/direct-span/m105_win32_shared_state.h"
#include "../experiments/ipc-3.0/direct-span/m105_host_original_queue_dxvk_dispatch.h"
#include "../experiments/ipc-3.0/direct-span/m102_d3d9_attestation.h"
#include "../experiments/ipc-3.0/direct-span/m102_m105_verified_adapter.h"
#include <type_traits>
static_assert(sizeof(ldb_m105uid::RegistryV2)==64,"x64 v2 UID adapter");
static_assert(sizeof(ldb_m105uid::ReceiverV2)==32,"x64 DXVK entry");
static_assert(std::is_same<decltype(&ldb_m105::HostDxvkV2::consume),
   ldb_m105::ConsumeBorrowedFn>::value,"Host-to-DXVK real callback drift");
void m105_compiler_contract(ldb_m105::M102DeviceBinding* binding) {
  ldb_m105::HostDxvkV2 host{};
  auto api=ldb_m105::m102ResourceApi(binding);
  const ldb_m105::Receiver receiver=host.originalReceiver(api);
  (void)receiver;
  auto* sharedStateCas=&ldb_m105::Win32SharedSlotOps::cas;
  (void)sharedStateCas;
}

// Compile-only actual S3 verified ResourceApi -> SAME original PSCS borrowed
// UploadPool UID receipt -> original host DXVK261 x64 v2 adapter types.
void m105_original_s3_checked_bridge_contract(
    ldb_m105::HostDxvkV2* host,
    ldb_m102::M105VerifiedBinding* binding,
    const ldb_m105_provenance::Borrowed* original,
    const ldb_m105::DeviceKey& device,
    const ldb_m105::Negotiated& negotiated) {
  auto api=ldb_m102::m105VerifiedResourceApi(binding);
  auto* trusted=&ldb_m102::verifyD3D9StaticIdentity;
  (void)trusted;
  if(host && original)
    (void)ldb_m105::submitOriginalBorrowedToRealDxvkV2(
      *host,device,*original,api,negotiated);
}
