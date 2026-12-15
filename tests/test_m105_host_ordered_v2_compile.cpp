// SPDX-License-Identifier: MIT
// Compile+execute the real M-owned HostDxvkV2 + S3 ResourceApi attachable
// original-queue-head runtime. Do not synthesize a receiver or game endpoint.
#include "../experiments/ipc-3.0/direct-span/m105_host_ordered_v2_runtime.h"
#include "../experiments/ipc-3.0/direct-span/m105_original_host_resource_callsites.h"
#include <cstdio>
#include <type_traits>
static_assert(std::is_same<decltype(&ldb_m105::HostDxvkV2::consume),
                           ldb_m105::ConsumeBorrowedFn>::value,
              "original Host V2 callback ABI changed");
int main() {
  using namespace ldb_m105_host_runtime;
  Endpoint unbound{};
  if(unbound.ready() || install(&unbound) ||
     active().load(std::memory_order_acquire)!=nullptr)
    return 1;
  unbound.trusted={0x1122334455667788ULL,1,2,9};
  unbound.negotiated={
      ldb_m100::Abi,0,ldb_m100::SupportedCapabilities,
      ldb_m100::SupportedCapabilities,ldb_m100::SupportedCapabilities,
      ldb_m105::CanonicalM100V1Fingerprint,true,true,true};
  // Even correctly formatted trust metadata cannot authorize a missing
  // official V2 export or absent actual COM device and S3 Pin callbacks.
  if(unbound.ready() || install(&unbound) ||
     active().load(std::memory_order_acquire)!=nullptr)
    return 2;
  ldb_m105::HostDxvkV2 receiver{};
  ldb_m105::ResourceApi noRegistry{};
  ldb_m105_host_lifecycle::Ledger<4096> noLifecycle{};
  const auto fakeDxvk=GetModuleHandleW(L"kernel32.dll");
  if(attachVerifiedGameDevice(
      unbound,receiver,unbound.trusted,nullptr,fakeDxvk,
      noRegistry,noLifecycle,unbound.negotiated))
    return 3;
  // A real Host MUST provide its actual D3D9 COM device and checked S3
  // registry before attach; no DXVK version fallback is implied here.
  if(active().load(std::memory_order_acquire)!=nullptr)
    return 4;
  if(ldb_m105_host_runtime::onOriginalCreated(
       42,101,ldb_m100::Kind::VertexBuffer,
       reinterpret_cast<void*>(uintptr_t(1)),0)!=
       ldb_m105_host_runtime::OriginalLifetimeResult::LegacyUnarmed)
    return 5;
  if(ldb_m105_host_runtime::onOriginalRetired(101,1)!=
     ldb_m105_host_runtime::OriginalLifetimeResult::LegacyUnarmed ||
     ldb_m105_host_runtime::originalResetMustStop(42u) ||
     ldb_m105_host_runtime::originalResetMustStop(43u) ||
     ldb_m105_host_runtime::originalCreateHintRequired(42u) ||
     ldb_m105_host_runtime::originalCreateHintRequired(43u) ||
     ldb_m105_host_runtime::originalRetireHintRequired(101u) ||
     ldb_m105_host_runtime::installOriginalLifecycleIngress(
        &unbound,0,nullptr,true))
    return 6;
  std::puts("M105_HOST_V2_RUNTIME_DEFAULT_CLOSED_PASS endpoint_missing=1 source_locked=1");
  return 0;
}
