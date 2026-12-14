#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""A first original x86 Present-command -> real official261 x64 backend pair.

Pinned native C53 physical FIFO + authentic installed HostOwner/S3 + post-arm
M100 V2 path are used unchanged. The pair of original generic Present commands
are consumed in a TEST-ONLY Host handler, which performs real DXVK261
Clear/RenderTarget readback/Device9::Present. This does NOT prove the actual
game Host's production Present switch/callback or user-visible compositor.
No game Reset, no game frame, no real in-game pixel movement is claimed.
"""
import hashlib
import json
import prepare_m105_original_full_owner_postarm_v2_fixture as parent

ROOT=parent.ROOT
OUT=parent.OUT
OUTPUT=parent.OUTPUT
SOURCE=parent.SOURCE
EXACT=parent.parent.prior.exact

CLIENT_ANCHOR=r'''    std::printf("M105_FULL_HOSTOWNER_POSTARM_V2_CLIENT32_PASS"
       " original_uid_after_real_create=1"
       " full_host_nonce=1 one_public_vs_float=1 no_legacy_replay=1\n");
'''
CLIENT_PAIR=r'''    // Original D3D9 Present is NOT an eligible PSCS Native scalar opcode:
    // its real original path is DeviceBridge::Command with the same writer
    // mutex, original UID, four nullable D3D9 presentation parameters and
    // original generic DataQueue. Never expand the Native state/draw whitelist.
    for(uint32_t frame=0;frame<2u;++frame) {
      m105Check(ResetEvent(completed)!=FALSE,
         "source generic Present completion event reset BEFORE publication");
      uint32_t presentUid=UINT32_MAX;
      uint64_t presentOrdinal=UINT64_MAX;
      {
        M105Device::Command command(
            Commands::IDirect3DDevice9Ex_Present,42u);
        presentUid=uint32_t(command.get_uid());
        presentOrdinal=uint64_t(command.get_counter());
        std::fprintf(stderr,
           "M105_P0_GENERIC_PRESENT_CLIENT_DIAG frame=%u"
           " original_uid=%u expected_uid=%u original_ordinal=%llu"
           " command_status=%d writer_healthy=%u\n",
           frame,presentUid,liveV2Uid+1u+frame,
           static_cast<unsigned long long>(presentOrdinal),
           int(command.status()),unsigned(M105Device::healthy()));
        m105Check(command.status()==bridge_util::Result::Success &&
           presentUid==liveV2Uid+1u+frame &&
           presentOrdinal!=UINT64_MAX,
           "authentic C53 original generic Present Command owns exact next UID");
        command.send_many(0u,0u,0u,0u);
      }
      m105Check(M105Device::flushCommands(),
         "original C53 Client32 generic Present published on real FIFO");
      m105Check(WaitForSingleObject(completed,30000)==WAIT_OBJECT_0 &&
         M105Device::healthy(),
         "actual Host64 completed DXVK261 Device9::Present before x86 ACK");
    }
    std::puts("M105_P0_TWO_GENERIC_PRESENT_CLIENT32_PASS"
       " uid_contiguous_after_owner_v2=1 original_generic_fifo=1"
       " host_backend_acks=2 native_whitelist_untouched=1");
'''

HOST_ANCHOR=r'''    std::puts("M105_FULL_HOSTOWNER_POSTARM_V2_LOAN_HOST64_PASS"
       " real_original_fifo=1 owner_loan_fence_ticket=1"
       " real_dxvk261_V2_accepted=1 original_pool_credit_returned=1"
       " s3_endpoint_still_active=1");
'''
HOST_PAIR=r'''    // TEST-ONLY original generic Present handler. It deliberately does
    // NOT impersonate the game's production Host Present implementation.
    // The original x86 transport, physical UID mapping, DXVK261 COM Device9,
    // original HostOwner Endpoint and original 0xfffc STOP/Pool are real.
    IDirect3DSurface9* displayRenderTarget=nullptr;
    IDirect3DSurface9* displayBackbuffer=nullptr;
    m105Check(SUCCEEDED(actualDevice->GetRenderTarget(0,&displayRenderTarget)) &&
       displayRenderTarget &&
       SUCCEEDED(actualDevice->GetBackBuffer(
           0,0,D3DBACKBUFFER_TYPE_MONO,&displayBackbuffer)) &&
       displayBackbuffer,
       "official261 actual Device9 real RT0 and implicit swapchain backbuffer");
    D3DSURFACE_DESC rtDesc{},bbDesc{};
    m105Check(SUCCEEDED(displayRenderTarget->GetDesc(&rtDesc)) &&
       SUCCEEDED(displayBackbuffer->GetDesc(&bbDesc)) &&
       rtDesc.Width==64u && rtDesc.Height==64u &&
       bbDesc.Width==rtDesc.Width && bbDesc.Height==rtDesc.Height &&
       bbDesc.Format==D3DFMT_A8R8G8B8 &&
       rtDesc.Format==bbDesc.Format &&
       rtDesc.MultiSampleType==D3DMULTISAMPLE_NONE,
       "real official261 implicit target matches native 64x64 backbuffer");
    IDirect3DSurface9* stagingSurface=nullptr;
    m105Check(SUCCEEDED(actualDevice->CreateOffscreenPlainSurface(
          rtDesc.Width,rtDesc.Height,rtDesc.Format,D3DPOOL_SYSTEMMEM,
          &stagingSurface,nullptr)) && stagingSurface,
       "real official261 system-memory readback surface for target GPU results");
    // Keep the implicit PRESENTED backbuffer alive across both GPU reads.
    // An unrelated RT0 may change while this SwapChain stays frozen.
    displayRenderTarget->Release();
    // The two RGB patterns differ in ALL channels. Backbuffer readback is
    // an actual DXVK GPU-render-target value, but it is NOT proof a window
    // compositor displayed or changed actual game pixels.
    const std::array<D3DCOLOR,2> requestedColors{{
          D3DCOLOR_XRGB(0x11,0x22,0x33),
          D3DCOLOR_XRGB(0x77,0x99,0xbb)}};
    uint32_t actualReadback[2]{};
    for(uint32_t frame=0;frame<2u;++frame) {
      const auto presentWait=M105Device::waitForCommand(
            Commands::Bridge_Any,30000);
      const uint16_t currentOriginalOpcode=
          presentWait==bridge_util::Result::Success ?
             M105Device::m105OriginalHeadOpcode() : uint16_t(0xffffu);
      std::fprintf(stderr,
          "M105_P0_GENERIC_PRESENT_HOST_DIAG frame=%u"
          " wait_status=%d owner_installed=%u exact_endpoint=%u"
          " typed_marker=%u generic_opcode=0x%x\n",
          frame,int(presentWait),unsigned(owner.installed()),
          unsigned(ldb_m105_host_runtime::active().load(
              std::memory_order_acquire)==installedV2),
          unsigned(M105Device::m105OriginalHeadReady()),
          unsigned(currentOriginalOpcode));
      m105Check(presentWait==bridge_util::Result::Success &&
          owner.installed() &&
          ldb_m105_host_runtime::active().load(
              std::memory_order_acquire)==installedV2 &&
          !M105Device::m105OriginalHeadReady() &&
          currentOriginalOpcode==
              uint16_t(Commands::IDirect3DDevice9Ex_Present),
          "real original generic Present head has exact opcode and authenticated owner");
      const uint32_t genericPresentUid=M105Device::get_data();
      const uint32_t genericSrcRect=M105Device::get_data();
      const uint32_t genericDstRect=M105Device::get_data();
      const uint32_t genericDstWindow=M105Device::get_data();
      const uint32_t genericDirty=M105Device::get_data();
      m105Check(genericPresentUid==newUid+2u+frame &&
          !genericSrcRect && !genericDstRect &&
          !genericDstWindow && !genericDirty &&
          M105Device::end_read_data()==0,
          "original generic C53 Present owns exact UID and four nullable arguments");
      const D3DCOLOR color=requestedColors[frame];
      m105Check(SUCCEEDED(actualDevice->Clear(
          0,nullptr,D3DCLEAR_TARGET,color,1.0f,0)),
          "real official261 backend Clear frame content");
      // Read the actual implicit SwapChain Backbuffer, NOT just RT0:
      // offscreen rendering is not evidence of a displayed frame change.
      const HRESULT gpuRead=actualDevice->GetRenderTargetData(
          displayBackbuffer,stagingSurface);
      m105Check(SUCCEEDED(gpuRead),
          "real official261 implicit PRESENT backbuffer -> systemmem readback");
      D3DLOCKED_RECT rect{};
      m105Check(SUCCEEDED(stagingSurface->LockRect(
              &rect,nullptr,D3DLOCK_READONLY)) &&
         rect.pBits && rect.Pitch>=int(rtDesc.Width*4),
          "actual software Vulkan DXVK261 GPU-readback lock");
      const auto* pixel=reinterpret_cast<const uint32_t*>(
           static_cast<const uint8_t*>(rect.pBits)+
           (rtDesc.Height/2u)*rect.Pitch+(rtDesc.Width/2u)*4u);
      actualReadback[frame]=*pixel;
      const HRESULT unlock=stagingSurface->UnlockRect();
      m105Check(SUCCEEDED(unlock) &&
         (actualReadback[frame]&0x00ffffffu)==(color&0x00ffffffu),
         "pixel bytes read from real GPU RT0 match independently chosen frame color");
      const HRESULT backendPresent=actualDevice->Present(
          nullptr,nullptr,nullptr,nullptr);
      m105Check(backendPresent==D3D_OK,
         "real DXVK261 IDirect3DDevice9::Present returned success");
      m105Check(SetEvent(completed)!=FALSE,
         "physical Host64 signals original Client ONLY AFTER real Present return");
    }
    m105Check(actualReadback[0]!=actualReadback[1] &&
       (actualReadback[0]&0x00ffffffu)!=
       (actualReadback[1]&0x00ffffffu),
       "two distinct real official261 implicit PRESENT backbuffer pixels observed");
    stagingSurface->Release();
    displayBackbuffer->Release();
    std::puts("M105_P0_TWO_GENERIC_PRESENT_DXVK261_HOST64_PASS"
       " client32_original_uid_order=1 actual_hostowner=1"
       " real_backend_present_sok=2 real_gpu_backbuffer_readback_changed=1"
       " main_menu_pixels_observed=0 windows_compositor_observed=0");
'''

def patch(original):
    s=parent.patch(original)
    s=EXACT(s,CLIENT_ANCHOR,CLIENT_ANCHOR+CLIENT_PAIR)
    s=EXACT(s,HOST_ANCHOR,HOST_ANCHOR+HOST_PAIR)
    for required in (
          "Commands::IDirect3DDevice9Ex_Present",
          "M105_P0_TWO_GENERIC_PRESENT_CLIENT32_PASS",
          "M105_P0_TWO_GENERIC_PRESENT_DXVK261_HOST64_PASS",
          "actualDevice->Present(",
          "actualDevice->GetRenderTargetData("):
        if required not in s:
            raise RuntimeError("real physical original generic Present two-frame anchor missing "+required)
    if s.count("actualDevice->Present(")!=1 or \
       s.count("M105_P0_TWO_GENERIC_PRESENT_DXVK261_HOST64_PASS")!=1:
        raise RuntimeError("two-frame Present real Host original generic source inconsistent")
    if ("test_only_ack=1" in s or "testOnlyOwnerAbsent" in s or
        "M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS" in s):
        raise RuntimeError("old artificial owner result may not pass")
    return s

def main():
    parent.main()
    original=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    expected=parent.parent.prior.parent.EXPECTED_BLOB
    originalGit=hashlib.sha1(b"blob "+str(len(original)).encode()+b"\0"+original).hexdigest()
    if originalGit!=expected:
        raise RuntimeError("original x86/x64 C53 physical FIFO pinned source changed")
    patched=patch(original.decode("utf-8"))
    OUTPUT.write_text(patched,encoding="utf-8",newline="\n")
    manifest=OUT/"m105-original-production-fixture.json"
    obj=json.loads(manifest.read_text("utf-8"))
    if obj.get("schema")!="ldb.ipc3.m105.full-owner-postarm-v2-original-loan.v1":
        raise RuntimeError("full owner V2 native source manifest changed")
    obj.update({
      "schema":"ldb.ipc3.m105.full-owner-postarm-two-generic-present-backbuffer.v1",
      "native_fixture_sha256":hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
      "test_only_original_generic_present_commands":2,
      "test_only_host_dxvk261_backend_present_calls":2,
      "test_only_gpu_backbuffer_two_distinct_readbacks_required":True,
      "production_game_present_dispatch_exercised":False,
      "actual_windows_compositor_displayed_pixels_observed":False,
      "in_game_main_menu_motion_proven":False,
      "real_game_reset":False,
      "game_session_reset_positive_enabled":False,
      "real_game_pixels":False,
      "gameplay_tested":False
    })
    manifest.write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_P0_POSTARM_TWO_PRESENT_ORIGINAL_GENERIC_SOURCE_STAGED_PASS"
          " source_x86_generic_uid=1 host_dxvk261_present=1"
          " two_gpu_backbuffer_readbacks=1 main_menu_motion=0 game_reset=0")

if __name__=="__main__":
    main()
