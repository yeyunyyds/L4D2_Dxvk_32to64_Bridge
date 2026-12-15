// SPDX-License-Identifier: MIT
// S1 P0 default-unattached D3D9 Host-local presentation target audit.
// NO readback, Flush, Query, Present, Reset, allocation, lock, thread or IPC.
// The caller chooses sparse original Host Present events. A successful
// inspection does NOT prove a displayed frame or any GUI compositor change.
#pragma once
#if !defined(_WIN64)
#error "S1 M105 P0 original Host presentation target is x64-only"
#endif
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include <d3d9.h>
#include <cstdint>
namespace ldb_m105_p0_surface {
struct Snapshot {
  bool deviceSupplied=false;
  bool chainResolved=false;
  bool chainBelongsToDevice=false;
  bool authenticatedSessionDeviceSupplied=false;
  bool presentBelongsToAuthenticatedSession=false;
  bool creationParametersRead=false;
  bool presentParametersRead=false;
  bool backbufferRead=false;
  bool renderTargetRead=false;
  bool rtIsPresentBackbuffer=false;
  bool backbufferValidDimensions=false;
  bool renderTargetValidDimensions=false;
  bool presentWindowResolved=false;
  bool presentWindowAlive=false;
  bool presentWindowVisible=false;
  bool presentWindowOwnProcess=false;
  bool presentWindowHasClientArea=false;
  bool presentWindowHasMonitor=false;
  bool explicitDestWindowOverride=false;
  bool presentWindowEqualsFocus=false;
  bool surfaceDimensionsEqual=false;
  uint32_t backbufferWidth=0,backbufferHeight=0;
  uint32_t rtWidth=0,rtHeight=0;
  uint32_t clientWidth=0,clientHeight=0;
  uint32_t swapEffect=0;
  uint32_t backbufferFormat=0;
  uint32_t rtFormat=0;
  uint32_t backbufferHRESULT=0;
  uint32_t rtHRESULT=0;
  uint32_t presentParametersHRESULT=0;
  uint32_t creationParametersHRESULT=0;
  uint32_t chainDeviceHRESULT=0;
  // Correlation-only opaque tokens, NEVER raw COM pointer/HWND, never visual
  // proof. Zero denotes absent/unattributed. Session + epoch survive the
  // original 0xfffc transition ONLY if independently re-authenticated.
  uint64_t sessionTag=0,swapchainTag=0,windowTag=0;
  uint32_t streamId=0,deviceEpoch=0;
};
// A process-local opaque comparison token, not an authentication primitive
// and not a cryptographic privacy guarantee. Caller supplies a unique,
// UNLOGGED session-specific salt from the verified original Host Owner.
// Do not use this value to authorize a queue, resource, or Reset.
inline uint64_t opaqueComparisonTag(uint64_t value,uint64_t salt) noexcept {
  if(!value||!salt)return 0;
  uint64_t x=(value^salt)+UINT64_C(0x9e3779b97f4a7c15);
  x=(x^(x>>30))*UINT64_C(0xbf58476d1ce4e5b9);
  x=(x^(x>>27))*UINT64_C(0x94d049bb133111eb);
  return (x^(x>>31))|uint64_t(1);
}
inline Snapshot inspect(
    IDirect3DDevice9* device,
    IDirect3DSwapChain9* suppliedChain=nullptr,
    HWND destinationOverride=nullptr,
    IDirect3DDevice9* authenticatedSessionDevice=nullptr,
    uint64_t opaqueSessionSalt=0) noexcept {
  Snapshot s{};
  if(!device)return s;
  s.deviceSupplied=true;
  IDirect3DSwapChain9* chain=suppliedChain;
  bool releaseChain=false;
  if(!chain) {
    if(SUCCEEDED(device->GetSwapChain(0,&chain))&&chain)
      releaseChain=true;
  }
  s.chainResolved=chain!=nullptr;
  if(!chain)return s;
  IDirect3DDevice9* chainDevice=nullptr;
  const HRESULT ownerHr=chain->GetDevice(&chainDevice);
  s.chainDeviceHRESULT=static_cast<uint32_t>(ownerHr);
  s.chainBelongsToDevice=SUCCEEDED(ownerHr)&&chainDevice==device;
  // A global active M105 Endpoint says nothing about whether THIS Present
  // belongs to it. The expected pointer must come from an independently
  // lifetime-protected original Host Owner/endpoint, not an unguarded global
  // active() load that might race with Reset/teardown. Never dereference it.
  s.authenticatedSessionDeviceSupplied=authenticatedSessionDevice!=nullptr;
  s.presentBelongsToAuthenticatedSession=
      s.authenticatedSessionDeviceSupplied && s.chainBelongsToDevice &&
      device==authenticatedSessionDevice;
  if(s.presentBelongsToAuthenticatedSession && opaqueSessionSalt)
    s.swapchainTag=opaqueComparisonTag(
       static_cast<uint64_t>(reinterpret_cast<uintptr_t>(chain)),
       opaqueSessionSalt);
  if(chainDevice)chainDevice->Release();

  D3DDEVICE_CREATION_PARAMETERS creation{};
  const HRESULT creationHr=device->GetCreationParameters(&creation);
  s.creationParametersHRESULT=static_cast<uint32_t>(creationHr);
  s.creationParametersRead=SUCCEEDED(creationHr);
  D3DPRESENT_PARAMETERS pp{};
  const HRESULT ppHr=chain->GetPresentParameters(&pp);
  s.presentParametersHRESULT=static_cast<uint32_t>(ppHr);
  s.presentParametersRead=SUCCEEDED(ppHr);
  if(s.presentParametersRead)s.swapEffect=uint32_t(pp.SwapEffect);
  s.explicitDestWindowOverride=destinationOverride!=nullptr;
  const HWND effective=destinationOverride?destinationOverride:
         s.presentParametersRead&&pp.hDeviceWindow?pp.hDeviceWindow:
         s.creationParametersRead?creation.hFocusWindow:nullptr;
  s.presentWindowResolved=effective!=nullptr;
  if(s.presentBelongsToAuthenticatedSession && opaqueSessionSalt &&
     s.presentWindowResolved)
    s.windowTag=opaqueComparisonTag(
        static_cast<uint64_t>(reinterpret_cast<uintptr_t>(effective)),
        opaqueSessionSalt);
  s.presentWindowAlive=effective&&IsWindow(effective)!=FALSE;
  if(s.presentWindowAlive) {
    s.presentWindowVisible=IsWindowVisible(effective)!=FALSE;
    DWORD ownerPid=0;
    GetWindowThreadProcessId(effective,&ownerPid);
    s.presentWindowOwnProcess=ownerPid==GetCurrentProcessId();
    RECT client{};
    if(GetClientRect(effective,&client)) {
      const LONG w=client.right-client.left,h=client.bottom-client.top;
      s.presentWindowHasClientArea=w>0&&h>0;
      if(w>0)s.clientWidth=uint32_t(w);
      if(h>0)s.clientHeight=uint32_t(h);
    }
    s.presentWindowHasMonitor=
      MonitorFromWindow(effective,MONITOR_DEFAULTTONULL)!=nullptr;
  }
  s.presentWindowEqualsFocus=s.creationParametersRead &&
     effective==creation.hFocusWindow && effective!=nullptr;
  IDirect3DSurface9* bb=nullptr;
  const HRESULT bbHr=chain->GetBackBuffer(0,D3DBACKBUFFER_TYPE_MONO,&bb);
  s.backbufferHRESULT=static_cast<uint32_t>(bbHr);
  s.backbufferRead=SUCCEEDED(bbHr)&&bb!=nullptr;
  D3DSURFACE_DESC desc{};
  if(s.backbufferRead&&SUCCEEDED(bb->GetDesc(&desc))) {
    s.backbufferWidth=desc.Width;
    s.backbufferHeight=desc.Height;
    s.backbufferFormat=uint32_t(desc.Format);
    s.backbufferValidDimensions=desc.Width>0&&desc.Height>0;
  }
  IDirect3DSurface9* rt=nullptr;
  const HRESULT rtHr=device->GetRenderTarget(0,&rt);
  s.rtHRESULT=static_cast<uint32_t>(rtHr);
  s.renderTargetRead=SUCCEEDED(rtHr)&&rt!=nullptr;
  if(s.renderTargetRead&&SUCCEEDED(rt->GetDesc(&desc))) {
    s.rtWidth=desc.Width;
    s.rtHeight=desc.Height;
    s.rtFormat=uint32_t(desc.Format);
    s.renderTargetValidDimensions=desc.Width>0&&desc.Height>0;
  }
  // Both interfaces are IDirect3DSurface9, returned from the same D3D9
  // Device9; this equality is identity of the backend surface in this
  // diagnostic. Mismatch may be perfectly legitimate offscreen rendering:
  // it must NOT be labeled a bug without a final blit/presenter trace.
  s.rtIsPresentBackbuffer=s.backbufferRead&&s.renderTargetRead&&rt==bb;
  s.surfaceDimensionsEqual=s.backbufferValidDimensions&&
    s.renderTargetValidDimensions&&s.rtWidth==s.backbufferWidth&&
    s.rtHeight==s.backbufferHeight;
  if(rt)rt->Release();
  if(bb)bb->Release();
  if(releaseChain)chain->Release();
  return s;
}
} // namespace ldb_m105_p0_surface
