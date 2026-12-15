// SPDX-License-Identifier: MIT
// M105 original Host x64 concrete S3 device owner / canonical D3D9 verifier.
// Pinned S3 PR67 VerifiedDeviceRegistry + M105VerifiedBinding are used here,
// NOT a simulated ResourceApi. Default OFF until real CreateDevice negotiation.
#pragma once
#if !defined(_WIN64)
#error "Original M105 verified D3D9 S3 owner is Host x64 only"
#endif
#include "m105_original_host_session_bundle.h"
#include "m102_d3d9_attestation.h"
#include "m102_m105_verified_adapter.h"
#include <cstdint>
namespace ldb_m105_s3 {
using ldb_m105::DeviceKey;
using ldb_m105_control::OriginalOrderedWitness;
using ldb_m102::HostDeviceIdentity;

// Host COM device must outlive VerifiedRegistry + every returned S3 COM Pin.
struct OwnedHostDevice {
  IDirect3DDevice9* value=nullptr;
  explicit OwnedHostDevice(IDirect3DDevice9* p) noexcept:value(p) {
    if(value)value->AddRef();
  }
  OwnedHostDevice(const OwnedHostDevice&)=delete;
  OwnedHostDevice& operator=(const OwnedHostDevice&)=delete;
  ~OwnedHostDevice()noexcept{if(value)value->Release();}
};
inline void comAddRef(void* p)noexcept {
  if(p)reinterpret_cast<IUnknown*>(p)->AddRef();
}
inline void comRelease(void* p)noexcept {
  if(p)reinterpret_cast<IUnknown*>(p)->Release();
}
// A valid export alone is not proof that the D3D9 device actually belongs
// to the same DXVK261 module. Check the canonical vtable's first dispatch
// address at the original Host CreateDevice gate. A proxy/wrapper or unknown
// module must stay on legacy; never authorize another DLL's receiver.
inline bool actualDxvkModuleOwnsHostDevice(IDirect3DDevice9* device,
                                           HMODULE module)noexcept {
  if(!device || !module)return false;
  const void* const* const vtable=
      *reinterpret_cast<const void* const* const*>(device);
  if(!vtable || !vtable[0])return false;
  HMODULE owner=nullptr;
  const DWORD flags=GET_MODULE_HANDLE_EX_FLAG_FROM_ADDRESS |
                    GET_MODULE_HANDLE_EX_FLAG_UNCHANGED_REFCOUNT;
  if(!GetModuleHandleExW(flags,
       reinterpret_cast<LPCWSTR>(vtable[0]),&owner))return false;
  return owner==module;
}
inline bool same(const DeviceKey& a,const DeviceKey& b)noexcept {
  return a.sessionNonce==b.sessionNonce && a.streamId==b.streamId &&
         a.deviceEpoch==b.deviceEpoch && a.hostDeviceId==b.hostDeviceId;
}

class OriginalD3D9S3Device {
  // Order is important: binding Pins released before Registry, Registry
  // destroyed before the retained actual Host COM IDirect3DDevice9.
  OwnedHostDevice device_;
  const DeviceKey key_;
  const HostDeviceIdentity identity_;
  ldb_m102::D3D9StaticIdentityContext attestation_{};
  ldb_m102::VerifiedDeviceRegistry verified_;
  ldb_m102::M105VerifiedBinding binding_{};
  OriginalOrderedWitness* originalWitness_=nullptr;
  bool retiredEpoch_=false;
public:
  OriginalD3D9S3Device(const DeviceKey& key,IDirect3DDevice9* actualHostDevice)
      :device_(actualHostDevice),key_(key),
       identity_(ldb_m102::fromM105(key)),
       attestation_{identity_,device_.value},
       verified_(identity_,{&comAddRef,&comRelease},4096) {
    binding_.identity=key_;
    binding_.verified=&verified_;
    binding_.staticVerifier=&ldb_m102::verifyD3D9StaticIdentity;
    binding_.staticContext=&attestation_;
  }
  OriginalD3D9S3Device(const OriginalD3D9S3Device&)=delete;
  OriginalD3D9S3Device& operator=(const OriginalD3D9S3Device&)=delete;
  // Original Host DeviceKey.hostDeviceId is not an original x86 handle.
  bool isFor(const DeviceKey& k,IDirect3DDevice9* dev)const noexcept {
    return !retiredEpoch_ && device_.value && dev && device_.value==dev &&
      key_.sessionNonce && key_.streamId && key_.deviceEpoch &&
      key_.hostDeviceId && same(key_,k);
  }
  bool bindOriginalWitness(OriginalOrderedWitness* witness,
                           const DeviceKey& trusted,
                           IDirect3DDevice9* actualDevice)noexcept {
    if(!witness||!isFor(trusted,actualDevice) ||
       (originalWitness_ && originalWitness_!=witness))
      return false;
    // The witness is owned and subsequently armed by OriginalHostSession;
    // refuse another witness or an unrelated device. It is NOT an
    // independent source verification oracle.
    originalWitness_=witness;
    binding_.originalUid=&OriginalOrderedWitness::verify;
    binding_.uidContext=witness;
    return true;
  }
  ldb_m105::ResourceApi actualVerifiedApi() noexcept {
    if(!device_.value || !originalWitness_)return {};
    return ldb_m102::m105VerifiedResourceApi(&binding_);
  }
  // Real S3 PRE-MUTATION proof: counters do not observe pending COM Release.
  // Look inside verified Registry for pendingDrops, active operations, and
  // old epoch state. A PREEXISTING DeviceLost can still be Reset-recovered.
  // The strict resetAfterRetirement rechecks native callbacks; source STOP
  // and original FIFO/UploadPool proof are separate mandatory Host gates.
  bool canBeginOriginalHostEpochRevocation() const noexcept {
    return device_.value && !retiredEpoch_ && binding_.quiescent() &&
      verified_.preflightOriginalHostRevocation(identity_)==
        ldb_m102::Status::Ok;
  }
  // Exact already-lost original Host S3 owner proof only. This calls the
  // ACTUAL installed VerifiedRegistry lost+Pin+pending COM Release frontier,
  // not a wire flag or user-provided D3DERR_DEVICELOST HRESULT.
  // Original FIFO Writer STOP and Host LoanFence are independent gates.
  bool canReconcileOriginalHostLostLedger() const noexcept {
    return device_.value && !retiredEpoch_ && binding_.quiescent() &&
      verified_.preflightOriginalHostLostOwnershipDrained(identity_)==
        ldb_m102::Status::Ok;
  }
  // S3 Reset alone observes the private pendingDrops counter, which
  // covers COM Release callbacks still executing outside the Registry
  // mutex. Public outstandingPins/liveSlots counters are insufficient.
  // This is a one-way old-epoch retirement, never an auto-Reset/auto-arm.
  bool proveOldEpochDrained(uint32_t nextEpoch)noexcept {
    if(!device_.value || retiredEpoch_ || !nextEpoch ||
       nextEpoch<=key_.deviceEpoch || !binding_.quiescent())return false;
    const HostDeviceIdentity next{key_.sessionNonce,key_.streamId,
                                  nextEpoch,key_.hostDeviceId};
    if(verified_.resetAfterRetirement(identity_,next)!=ldb_m102::Status::Ok)
      return false; // Busy on live Pin OR in-flight COM Release/drop
    retiredEpoch_=true;
    return true;
  }
  bool quiescent()const noexcept {
    if(!retiredEpoch_ || !binding_.quiescent())return false;
    const auto counts=verified_.registryCounters();
    return counts.outstandingPins==0 && counts.liveSlots==0;
  }
  const HostDeviceIdentity& identity()const noexcept{return identity_;}
  const ldb_m102::VerifiedDeviceRegistry& registry()const noexcept {
    return verified_;
  }
};

// One S2+S3 onboarding call. Caller must own both objects beyond all
// original Host traffic and must have authenticated the original control
// source cursor and official DXVK261 COM/module on the original stream.
// This does NOT invent the handshake or arm the Client source.
template<class OriginalBridge>
bool installRealS3OriginalSession(
    ldb_m105_host_session::OriginalHostSession<OriginalBridge>& session,
    OriginalD3D9S3Device& s3,const DeviceKey& trusted,
    uint32_t originalX86DeviceHandle,
    uint32_t nextOriginalUid,uint64_t nextOriginalOrdinal,
    IDirect3DDevice9* actualHostDevice,HMODULE actualDxvkModule,
    const ldb_m105::Negotiated& agreement,
    bool originalClientReadyAndStoppedAtBarrier,
    bool observedCompletedOriginalControlFence=false) {
  if(!originalClientReadyAndStoppedAtBarrier ||
     !s3.isFor(trusted,actualHostDevice) ||
     !actualDxvkModuleOwnsHostDevice(actualHostDevice,actualDxvkModule))
     return false;
  auto* witness=session.originalWitnessForS3Binding();
  if(!s3.bindOriginalWitness(witness,trusted,actualHostDevice))return false;
  return session.installAfterAuthenticatedOriginalHandshake(
      trusted,originalX86DeviceHandle,
      nextOriginalUid,nextOriginalOrdinal,
      actualHostDevice,actualDxvkModule,s3.actualVerifiedApi(),
      agreement,originalClientReadyAndStoppedAtBarrier,
      observedCompletedOriginalControlFence);
}
// M's checked teardown counterpart. Never trust a raw booleans-only
// "pins released" assertion: require a successful S3 epoch transition,
// which itself waits for all final COM Release callbacks/pendingDrops.
template<class OriginalBridge>
bool detachRealS3OriginalSession(
    ldb_m105_host_session::OriginalHostSession<OriginalBridge>& session,
    OriginalD3D9S3Device& s3,uint32_t nextEpoch,
    bool originalClientStopped,bool allOriginalLoansReturned) {
  // All non-mutating checks must run before VerifiedRegistry advances its
  // epoch. Otherwise a later failure to detach Host ingress could leave a
  // half-retired S3 registry behind an apparently live original endpoint.
  if(!session.canDetachAfterOriginalQueueDrained(originalClientStopped,
       allOriginalLoansReturned,true) ||
     !s3.proveOldEpochDrained(nextEpoch) || !s3.quiescent())
    return false;
  // No further old-epoch Host S3 callback is legal once the S3 registry
  // has advanced its epoch. Host Endpoint is detached immediately.
  return session.detachAfterOriginalQueueDrained(true,true,true);
}
} // namespace ldb_m105_s3
