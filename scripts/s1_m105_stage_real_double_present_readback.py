#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 test-only double real D3D9 Present + distinct GPU backbuffer readbacks.

Runs ONLY in the generated x64 original M HostOwner C53 native fixture AFTER
S1's genuine official261 Device9/SwapChain/Window target positive. Never
touches the original game, M100 ABI, original M owners/Reset or DXVK code.
CPU readback is deliberately native-fixture-only, NEVER in game audit.
"""
import hashlib
import json
from pathlib import Path
import s1_m105_stage_actual_hostowner_native_present_target as parent

GENERATED=parent.GENERATED
MANIFEST=parent.MANIFEST
OUT=parent.OUT
WITNESS=OUT/"s1-m105-real-backbuffer-double-present-fixture.json"
PREVIOUS=parent.OUT_MANIFEST
MARKER="S1_M105_REAL_HOSTOWNER_DXVK261_TWO_REAL_PRESENT_READBACK_PASS"

def sha(data):
    return hashlib.sha256(data).hexdigest()

# M's original genuine 0xfffd HostOwner local Device9 is created before
# the real S3 VB, V2 and 0xfffc Reset. On that SAME native Host64 thread,
# Clear two DIFFERENT colors into the explicit implicit swapchain backbuffer,
# CPU read them through the official DXVK261 D3D9 GetRenderTargetData, and
# call the TRUE IDirect3DDevice9::Present exactly twice. It is intentional
# testing readback, not production diagnostic instrumentation.
NATIVE=r'''#if defined(_WIN64)
     m105Check(owner.installed() &&
       s1DeviceSnapshot.presentBelongsToAuthenticatedSession &&
       s1DeviceSnapshot.chainBelongsToDevice &&
       s1DeviceSnapshot.backbufferRead &&
       s1DeviceSnapshot.presentWindowAlive,
       "S1 true original HostOwner required before two native D3D9 Presents");
     IDirect3DSurface9* s1PresentBB=nullptr;
     m105Check(SUCCEEDED(actualDevice->GetBackBuffer(
          0,0,D3DBACKBUFFER_TYPE_MONO,&s1PresentBB)) && s1PresentBB,
          "S1 actual DXVK261 implicit swapchain backbuffer required");
     D3DSURFACE_DESC s1PresentDesc{};
     m105Check(SUCCEEDED(s1PresentBB->GetDesc(&s1PresentDesc)) &&
          s1PresentDesc.Width>0 && s1PresentDesc.Height>0 &&
          s1PresentDesc.MultiSampleType==D3DMULTISAMPLE_NONE &&
          (s1PresentDesc.Format==D3DFMT_X8R8G8B8 ||
           s1PresentDesc.Format==D3DFMT_A8R8G8B8),
          "S1 test needs ordinary nonmultisampled 32bpp real backbuffer");
     IDirect3DSurface9* s1Readback=nullptr;
     m105Check(SUCCEEDED(actualDevice->CreateOffscreenPlainSurface(
          s1PresentDesc.Width,s1PresentDesc.Height,s1PresentDesc.Format,
          D3DPOOL_SYSTEMMEM,&s1Readback,nullptr)) && s1Readback,
          "S1 native TEST ONLY staging readback surface failed");
     uint32_t s1Pixels[2]={0,0};
     const D3DCOLOR s1Colors[2]={
       D3DCOLOR_XRGB(224,24,48),D3DCOLOR_XRGB(24,224,48)
     };
     for(unsigned i=0;i<2;++i) {
       m105Check(SUCCEEDED(actualDevice->Clear(
            0,nullptr,D3DCLEAR_TARGET,s1Colors[i],1.0f,0)),
            "S1 actual DXVK261 Clear in native C53 Host64 failed");
       m105Check(SUCCEEDED(actualDevice->GetRenderTargetData(
            s1PresentBB,s1Readback)),
            "S1 official DXVK261 TEST ONLY backbuffer CPU readback failed");
       D3DLOCKED_RECT s1Locked{};
       m105Check(SUCCEEDED(s1Readback->LockRect(
            &s1Locked,nullptr,D3DLOCK_READONLY)) && s1Locked.pBits,
            "S1 official DXVK261 systemmem readback LockRect failed");
       // Native 32bpp format is explicitly checked before reading.
       s1Pixels[i]=static_cast<const uint32_t*>(s1Locked.pBits)[0];
       m105Check(SUCCEEDED(s1Readback->UnlockRect()),
            "S1 native official DXVK261 readback UnlockRect failed");
       const HRESULT s1PresentHr=actualDevice->Present(
            nullptr,nullptr,nullptr,nullptr);
       m105Check(s1PresentHr==D3D_OK,
            "S1 real IDirect3DDevice9::Present returned failure");
     }
     m105Check(s1Pixels[0]!=s1Pixels[1],
          "S1 distinct native real DXVK261 GPU backbuffer pixels not proven");
     s1Readback->Release();
     s1PresentBB->Release();
     std::puts("S1_M105_REAL_HOSTOWNER_DXVK261_TWO_REAL_PRESENT_READBACK_PASS"
          " original_fffd=1 actual_device9=1 same_host_epoch=1"
          " real_clear=2 cpu_backbuffer_readbacks=2 unique_pixels=2"
          " real_device9_present_sok=2 second_present_returned=1"
          " compositor_frames_proven=0 game_pixels=0 game_reset=0");
#endif
'''

def patch(source):
    if MARKER in source:
        raise ValueError("S1 double native Present already staged")
    anchor='    std::puts("M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS"\n'
    marker='    std::puts("S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS"\n'
    if source.count(anchor)!=1 or source.count(marker)!=1:
        raise ValueError("real S1 + M original HostOwner source anchors absent/duplicated")
    if source.index(marker)>=source.index(anchor):
        raise ValueError("S1 owner provenance must precede M HostOwner marker")
    if source.count("s1DeviceSnapshot.presentBelongsToAuthenticatedSession")!=1:
        raise ValueError("S1 real native Present metadata source drift")
    # Do NOT replace any M positive marker, original C53 UID/queue logic,
    # original Creator, original real Reset or S3 lane: append only to
    # generated x64 test body in the same actual accepted Owner epoch.
    return source.replace(anchor,NATIVE+anchor,1)

def main():
    original=GENERATED.read_bytes()
    manifest=json.loads(MANIFEST.read_text("utf-8"))
    s1=json.loads(PREVIOUS.read_text("utf-8"))
    if manifest.get("schema")!="ldb.ipc3.m105.physical-real-full-hostowner.v1" or \
       manifest.get("s1_present_probe_test_only") is not True or \
       manifest.get("s1_present_probe_issued_present") is not False or \
       manifest.get("gameplay_tested") is not False or \
       manifest.get("real_game_reset") is not False or \
       manifest.get("game_session_reset_positive_enabled") is not False:
        raise ValueError("refuse non-original or game-enabled M S1 fixture")
    if sha(original)!=manifest.get("native_fixture_sha256") or \
       sha(original)!=s1.get("test_only_fixture_after_sha256"):
        raise ValueError("actual merged M + S1 source SHA lock mismatch")
    updated=patch(original.decode("utf-8")).encode("utf-8")
    GENERATED.write_bytes(updated)
    manifest["native_fixture_sha256"]=sha(updated)
    manifest["s1_present_probe_issued_present"]=True
    manifest["s1_double_present_test_only"]=True
    manifest["real_game_pixels"]=False
    manifest["real_game_reset"]=False
    MANIFEST.write_text(json.dumps(manifest,sort_keys=True,indent=2)+"\n")
    WITNESS.write_text(json.dumps({
        "schema":"ldb.s1.m105.real-hostowner-two-native-present-readback.v1",
        "source_after_real_owner":sha(original),
        "source_after_test_native_double_present":sha(updated),
        "native_test_has_two_real_device_present_calls":True,
        "test_only_gpu_cpu_backbuffer_readbacks":True,
        "original_m_production_runtime_source_changed":False,
        "actual_game_present_calls_proven":False,
        "actual_game_pixels_changed_proven":False,
        "compositor_pixels_changed_proven":False,
        "original_fifo_present_transport_proven":False,
        "game_reset_enabled":False
    },sort_keys=True,indent=2)+"\n")
    print("S1_M105_NATIVE_TWO_REAL_D3D9_PRESENT_STAGED_PASS"
          " original_hostowner=1 game_positive_gate=0 test_only=1"
          " real_present_calls=2 native_gpu_readbacks=2 displayed_pixels=0")

if __name__=="__main__":
    main()
