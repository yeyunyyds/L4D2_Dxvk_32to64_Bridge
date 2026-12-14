// SPDX-License-Identifier: MIT
// S3 M105 P0 frozen-display RESOURCE/WAIT observation only.
// Optional Host x64 wrapper around the EXACT M105 ResourceApi. No original
// queue/ABI mutations, no game hook, no new waiting lock or frame timer.
// This wrapper MUST be installed before original Host Session activation and
// outlive every callback. Disabled unless M explicitly opts into diagnosis.
#pragma once
#include "m105_integration_seam.h"
#include <atomic>
#include <cstdint>
namespace ldb_m102_p0 {
using ldb_m105::DeviceKey;
using ldb_m105::ResourceApi;
using ldb_m105::PinnedResource;
using ldb_m100::ResourceToken;
struct ProgressSnapshot {
  uint64_t registrationsEntered=0,registrationsReturned=0,registrationsRejected=0;
  uint64_t retiresEntered=0,retiresReturned=0,retiresRejected=0;
  uint64_t pinsEntered=0,pinsReturned=0,pinsRejected=0;
  uint64_t releasesEntered=0,releasesReturned=0;
  uint64_t uidsEntered=0,uidsReturned=0,uidsRejected=0;
};
class ResourceProgressProbe {
  ResourceApi backing_{};
  std::atomic<uint64_t> re_{0},rr_{0},rf_{0};
  std::atomic<uint64_t> de_{0},dr_{0},df_{0};
  std::atomic<uint64_t> pe_{0},pr_{0},pf_{0};
  std::atomic<uint64_t> xe_{0},xr_{0};
  std::atomic<uint64_t> ue_{0},ur_{0},uf_{0};
  static uint64_t value(const std::atomic<uint64_t>& a) noexcept {
    return a.load(std::memory_order_relaxed);
  }
  static bool onRegister(void* context,const DeviceKey& key,
                         const ResourceToken& token,void* localCom) {
    auto& self=*static_cast<ResourceProgressProbe*>(context);
    self.re_.fetch_add(1,std::memory_order_relaxed);
    const bool ok=self.backing_.onRegister &&
      self.backing_.onRegister(self.backing_.context,key,token,localCom);
    if(!ok)self.rf_.fetch_add(1,std::memory_order_relaxed);
    self.rr_.fetch_add(1,std::memory_order_release);
    return ok;
  }
  static bool onRetire(void* context,const DeviceKey& key,
                       const ResourceToken& token) {
    auto& self=*static_cast<ResourceProgressProbe*>(context);
    self.de_.fetch_add(1,std::memory_order_relaxed);
    const bool ok=self.backing_.onRetire &&
      self.backing_.onRetire(self.backing_.context,key,token);
    if(!ok)self.df_.fetch_add(1,std::memory_order_relaxed);
    self.dr_.fetch_add(1,std::memory_order_release);
    return ok;
  }
  static bool onPin(void* context,const DeviceKey& key,
                    const ResourceToken& token,PinnedResource* pin) {
    auto& self=*static_cast<ResourceProgressProbe*>(context);
    self.pe_.fetch_add(1,std::memory_order_relaxed);
    const bool ok=self.backing_.resolveAndPin &&
      self.backing_.resolveAndPin(self.backing_.context,key,token,pin);
    if(!ok)self.pf_.fetch_add(1,std::memory_order_relaxed);
    self.pr_.fetch_add(1,std::memory_order_release);
    return ok;
  }
  static void onRelease(void* context,const DeviceKey& key,
                        PinnedResource* pin) {
    auto& self=*static_cast<ResourceProgressProbe*>(context);
    self.xe_.fetch_add(1,std::memory_order_relaxed);
    if(self.backing_.releasePin)
      self.backing_.releasePin(self.backing_.context,key,pin);
    self.xr_.fetch_add(1,std::memory_order_release);
  }
  static bool onUid(void* context,const DeviceKey& key,
                    uint64_t ordinal,uint32_t uid) {
    auto& self=*static_cast<ResourceProgressProbe*>(context);
    self.ue_.fetch_add(1,std::memory_order_relaxed);
    const bool ok=self.backing_.verifyOriginalUid &&
      self.backing_.verifyOriginalUid(self.backing_.context,key,ordinal,uid);
    if(!ok)self.uf_.fetch_add(1,std::memory_order_relaxed);
    self.ur_.fetch_add(1,std::memory_order_release);
    return ok;
  }
public:
  explicit ResourceProgressProbe(const ResourceApi& original) noexcept
      :backing_(original) {}
  ResourceProgressProbe(const ResourceProgressProbe&)=delete;
  ResourceProgressProbe& operator=(const ResourceProgressProbe&)=delete;
  bool valid() const noexcept {
    return backing_.context && backing_.onRegister && backing_.onRetire &&
      backing_.resolveAndPin && backing_.releasePin &&
      backing_.verifyOriginalUid;
  }
  ResourceApi observed() noexcept {
    if(!valid())return {};
    return {this,&onRegister,&onRetire,&onPin,&onRelease,&onUid};
  }
  ProgressSnapshot snapshot() const noexcept {
    // Independent relaxed loads deliberately do NOT pretend to be an atomic
    // cross-field snapshot. An entering callback may be visible before its
    // corresponding return. Use stage skew only as diagnostic evidence:
    // NEVER as an automatic deadlock/pixel/Reset/release decision.
    ProgressSnapshot s{};
    s.registrationsEntered=value(re_);s.registrationsReturned=value(rr_);
    s.registrationsRejected=value(rf_);
    s.retiresEntered=value(de_);s.retiresReturned=value(dr_);
    s.retiresRejected=value(df_);
    s.pinsEntered=value(pe_);s.pinsReturned=value(pr_);
    s.pinsRejected=value(pf_);
    s.releasesEntered=value(xe_);s.releasesReturned=value(xr_);
    s.uidsEntered=value(ue_);s.uidsReturned=value(ur_);
    s.uidsRejected=value(uf_);
    return s;
  }
};
// Production logging integration is owned by M. Log only at existing Host
// Present 1/120/600 breadcrumbs, rather than every Draw/Set/Release. Mode0
// expects zero V2 Pin calls but CAN have S3 Create/Retire activity. Do not
// equate zero V2 Pin with a healthy Present, or nonzero resource count with a
// resource leak while the device is in use. Classify runtime vs exit separately.
} // namespace ldb_m102_p0
