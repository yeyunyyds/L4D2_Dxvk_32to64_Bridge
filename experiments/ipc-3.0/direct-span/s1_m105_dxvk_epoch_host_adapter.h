// SPDX-License-Identifier: MIT
// Original Host x64 integration seam. Boundary-only read of the exact module
// already attested by the active real S3/DXVK session. No module loading.
#pragma once
#if !defined(_WIN64)
#error "S1 DXVK epoch Host adapter is x64-only"
#endif
#include "s1_m105_dxvk_epoch_return_window.h"
#include "m105_host_ordered_v2_runtime.h"
namespace s1_m105_dxvk_epoch {
class HostAdapter {
  Window window_;
  ReadThread cached_=nullptr;
  uintptr_t module_=0;
  static bool context(const ldb_m105_host_runtime::Endpoint& e,
      Key key,ReadThread proc,Context& out,HostCounts& counts) {
    if(!e.ready() || e.trusted.sessionNonce!=key.sessionNonce ||
       e.trusted.streamId!=key.stream || e.trusted.deviceEpoch!=key.epoch ||
       e.trusted.hostDeviceId!=key.hostDeviceId)return false;
    const auto& r=*e.receiver;
    out={key,reinterpret_cast<uintptr_t>(r.actualDxvkD3D9Module),
         uint32_t(GetCurrentThreadId()),proc};
    counts={r.deliveredBlocks,r.decodedRecords,r.preflightRejects,r.noReplayStops};
    return true;
  }
public:
  // Call at successful verified initial or new Host commit on same FIFO.
  // No need to enable diagnostics to use the receiver; no export is Missing.
  Result begin(const ldb_m105_host_runtime::Endpoint& e,Key key,uint32_t uid) {
    if(!e.ready())return Result::ScopeMismatch;
    const auto m=e.receiver->actualDxvkD3D9Module;
    cached_=reinterpret_cast<ReadThread>(
        GetProcAddress(m,"LdbDxvkM105ReadThreadDrawResultV1"));
    module_=reinterpret_cast<uintptr_t>(m);
    Context c{};HostCounts h{};
    if(!context(e,key,cached_,c,h))return Result::ScopeMismatch;
    return window_.begin(c,uid,h);
  }
  // Call only at genuine old Drain, after source stop/loans proof and
  // before actual S3/DXVK detach destroys the active Endpoint.
  Result capture(const ldb_m105_host_runtime::Endpoint& e,Key key,uint32_t uid,
                 bool actualOriginalDrainQuiescent) {
    Context c{};HostCounts h{};
    if(!context(e,key,cached_,c,h) || c.module!=module_)
      return Result::ScopeMismatch;
    return window_.capture(c,uid,h,actualOriginalDrainQuiescent);
  }
  // Call after completed exact old Drain response construction; failure
  // must not affect the actual render path or create a terminal claim.
  Result seal(Key old,uint32_t uid,bool completed,Evidence& out) noexcept {
    return window_.seal(old,uid,completed,out);
  }
};
} // namespace s1_m105_dxvk_epoch
