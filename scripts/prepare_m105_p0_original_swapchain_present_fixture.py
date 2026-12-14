#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Actual x86 original C53 LinkSwapchain -> SwapChain9::Present to Host64.

Both generic Bridge Command messages and their ordered C53 queue are real.
Host dispatch/mapping is the test-only faithful handler, NOT the game's Host
main.cpp or user-visible DWM. Source-pinned parent #117 full Owner/V2/Reset
is mandatory and no production Native/Reset/Present code is altered.
"""
import hashlib
import json
import prepare_m105_p0_postarm_two_present_native_fixture as parent

ROOT=parent.ROOT
SOURCE=parent.SOURCE
OUTPUT=parent.OUTPUT
OUT=parent.OUT
EXACT=parent.EXACT

CLIENT=r'''    // The game Device9::Present calls Client SwapChain9::Present, which
    // uses its OWN x86 swapchain handle after IDirect3DDevice9Ex_LinkSwapchain.
    // This is NOT Device9::Present and NEVER the PSCS Native scalar lane.
    constexpr uint32_t originalX86SwapHandle=345u;
    uint32_t originalLinkUid=UINT32_MAX;
    {
      M105Device::Command link(
          Commands::IDirect3DDevice9Ex_LinkSwapchain,42u);
      originalLinkUid=uint32_t(link.get_uid());
      m105Check(link.status()==bridge_util::Result::Success &&
         originalLinkUid==liveV2Uid+1u,
         "authentic original Client32 LinkSwapchain has exact next UID");
      link.send_data(originalX86SwapHandle);
    }
    m105Check(M105Device::flushCommands(),
       "original C53 x86 LinkSwapchain must precede both Present heads");
    for(uint32_t frame=0;frame<2u;++frame) {
      // Match NVIDIA's actual Direct3DSwapChain9_LSS::Present:
      // reset the frame-local ordinal, NEVER the monotonically increasing UID.
      M105Device::Command::reset_counter();
      m105Check(ResetEvent(completed)!=FALSE,
         "source SwapChain Present event reset before issuing generic command");
      uint32_t presentUid=UINT32_MAX;
      uint64_t presentOrdinal=UINT64_MAX;
      {
        M105Device::Command command(
            Commands::IDirect3DSwapChain9_Present,originalX86SwapHandle);
        presentUid=uint32_t(command.get_uid());
        presentOrdinal=uint64_t(command.get_counter());
        m105Check(command.status()==bridge_util::Result::Success &&
           presentUid==originalLinkUid+1u+frame &&
           presentOrdinal==0u,
           "x86 original SwapChain::Present UID continues while frame ordinal resets to 0");
        // Byte-for-byte API shape of NVIDIA's original Client swapchain
        // present call (two optional RECT blobs, HWND, dirty RGNDATA, flags).
        command.send_data(uint32_t(sizeof(RECT)),nullptr);
        command.send_data(uint32_t(sizeof(RECT)),nullptr);
        command.send_data(uint32_t(0));
        command.send_data(uint32_t(sizeof(RGNDATA)),nullptr);
        command.send_data(uint32_t(0));
      }
      m105Check(M105Device::flushCommands(),
         "actual x86 original generic SwapChain Present command flushed");
      m105Check(WaitForSingleObject(completed,30000)==WAIT_OBJECT_0 &&
         M105Device::healthy(),
         "actual Host64 Sync return after real DXVK261 SwapChain::Present");
      std::fprintf(stderr,
          "M105_P0_SWAPCHAIN_CLIENT_DIAG frame=%u uid=%u link_uid=%u\n",
          frame,presentUid,originalLinkUid);
    }
    std::puts("M105_P0_TWO_SWAPCHAIN_PRESENT_CLIENT32_PASS"
       " original_link_swapchain=1 exact_x86_swap_handle=1"
       " generic_present_uids=2 original_fifo=1 host_present_ack=2"
       " native_scalar_whitelist_unchanged=1");
'''

HOST=r'''    // Prove original LinkSwapchain generic FIFO precedes each Present.
    // The Host's actual game switch uses gpD3DSwapChains[pClientHandle].
    // This isolated native TU cannot import server/main.cpp's process
    // global table, so bind exact same 32-bit handle to a REAL DXVK261
    // implicit chain in a test-only local slot. No production map claimed.
    m105Check(M105Device::waitForCommand(
          Commands::Bridge_Any,30000)==bridge_util::Result::Success &&
       M105Device::m105OriginalHeadOpcode()==
         uint16_t(Commands::IDirect3DDevice9Ex_LinkSwapchain) &&
       !M105Device::m105OriginalHeadReady() &&
       owner.installed(),
       "Host64 owns the original generic LinkSwapchain queue head");
    const uint32_t originalLinkUid=M105Device::get_data();
    const uint32_t linkedX86SwapHandle=M105Device::get_data();
    m105Check(originalLinkUid==newUid+2u &&
       linkedX86SwapHandle==345u &&
       M105Device::end_read_data()==0,
       "Host64 reads exact original LinkSwapchain UID and x86 handle");
    IDirect3DSwapChain9* mappedHostSwapChain=nullptr;
    m105Check(SUCCEEDED(actualDevice->GetSwapChain(
          0,&mappedHostSwapChain)) && mappedHostSwapChain,
       "real Host64 DXVK261 GetSwapChain(0) from installed HostOwner Device9");
    // This test-only binding mirrors original gpD3DSwapChains mapping.
    // Neither the fake x86 handle nor any host pointer is trusted without
    // checking actual same-epoch COM ownership on this Host FIFO reader.
    IDirect3DDevice9* chainDevice=nullptr;
    m105Check(SUCCEEDED(mappedHostSwapChain->GetDevice(&chainDevice)) &&
       chainDevice==actualDevice,
       "real implicit chain COM Device9 identity equals accepted HostOwner");
    if(chainDevice)chainDevice->Release();
    D3DPRESENT_PARAMETERS originalChainParams{};
    m105Check(SUCCEEDED(mappedHostSwapChain->GetPresentParameters(
        &originalChainParams)) && originalChainParams.hDeviceWindow &&
        IsWindow(originalChainParams.hDeviceWindow) &&
        originalChainParams.BackBufferWidth==64u &&
        originalChainParams.BackBufferHeight==64u,
        "real Host swapchain owner/window dimensions agree with native Device9");
    constexpr uint32_t hostMappedX86Handle=345u;
    IDirect3DSurface9* displayBackbuffer=nullptr;
    m105Check(SUCCEEDED(mappedHostSwapChain->GetBackBuffer(
          0,D3DBACKBUFFER_TYPE_MONO,&displayBackbuffer)) &&
          displayBackbuffer,
       "real linked Host64 SwapChain::GetBackBuffer(0) must exist");
    D3DSURFACE_DESC bbDesc{};
    m105Check(SUCCEEDED(displayBackbuffer->GetDesc(&bbDesc)) &&
        bbDesc.Width==64u && bbDesc.Height==64u &&
        (bbDesc.Format==D3DFMT_A8R8G8B8 ||
         bbDesc.Format==D3DFMT_X8R8G8B8) &&
        bbDesc.MultiSampleType==D3DMULTISAMPLE_NONE,
        "real SwapChain presentable backbuffer is non-MSAA 32bpp 64x64");
    IDirect3DSurface9* stagingSurface=nullptr;
    m105Check(SUCCEEDED(actualDevice->CreateOffscreenPlainSurface(
          bbDesc.Width,bbDesc.Height,bbDesc.Format,
          D3DPOOL_SYSTEMMEM,&stagingSurface,nullptr)) &&
          stagingSurface,
        "official261 GPU->CPU swapchain staging surface");
    const std::array<D3DCOLOR,2> requestedColors{{
          D3DCOLOR_XRGB(0x13,0x31,0x54),
          D3DCOLOR_XRGB(0x92,0x64,0x27)}};
    uint32_t observedPixel[2]{};
    for(uint32_t frame=0;frame<2u;++frame) {
      const auto presentWait=M105Device::waitForCommand(
          Commands::Bridge_Any,30000);
      const uint16_t originalOpcode=
          presentWait==bridge_util::Result::Success ?
              M105Device::m105OriginalHeadOpcode():uint16_t(0xffffu);
      m105Check(presentWait==bridge_util::Result::Success &&
         owner.installed() &&
         ldb_m105_host_runtime::active().load(
             std::memory_order_acquire)==installedV2 &&
         originalOpcode==uint16_t(Commands::IDirect3DSwapChain9_Present) &&
         !M105Device::m105OriginalHeadReady(),
         "actual FIFO original generic SwapChain::Present, not Device Present");
      const uint32_t headObject=M105Device::getReaderChannel().commands->m105CurrentOriginalObjectHandle();
      const uint32_t presentUid=M105Device::get_data();
      void* srcRect=nullptr; void* dstRect=nullptr;
      void* dirtyRegion=nullptr;
      const uint32_t srcLength=M105Device::get_data(&srcRect);
      const uint32_t dstLength=M105Device::get_data(&dstRect);
      const uint32_t dstWindow=M105Device::get_data();
      const uint32_t dirtyLength=M105Device::get_data(&dirtyRegion);
      const uint32_t flags=M105Device::get_data();
      m105Check(headObject==hostMappedX86Handle &&
         presentUid==originalLinkUid+1u+frame &&
         srcLength==0 && dstLength==0 && !dstWindow &&
         dirtyLength==0 && !flags &&
         M105Device::end_read_data()==0,
         "original SwapChain Present actual UID/handle/NULL geometry/flags");
      // Read THIS SwapChain's actual implicit backbuffer, not a generic RT0.
      const D3DCOLOR color=requestedColors[frame];
      m105Check(SUCCEEDED(actualDevice->Clear(
          0,nullptr,D3DCLEAR_TARGET,color,1.0f,0)),
         "DXVK261 real same-device Clear before SwapChain Present");
      m105Check(SUCCEEDED(actualDevice->GetRenderTargetData(
          displayBackbuffer,stagingSurface)),
         "real GPU same-swapchain Backbuffer readback before Present");
      D3DLOCKED_RECT readback{};
      m105Check(SUCCEEDED(stagingSurface->LockRect(
          &readback,nullptr,D3DLOCK_READONLY)) &&
         readback.pBits && readback.Pitch>=int(bbDesc.Width*4),
         "actual DXVK261 CPU readback lock for same linked swapchain");
      observedPixel[frame]=*reinterpret_cast<const uint32_t*>(
          static_cast<const uint8_t*>(readback.pBits)+
          (bbDesc.Height/2u)*readback.Pitch+(bbDesc.Width/2u)*4u);
      m105Check(SUCCEEDED(stagingSurface->UnlockRect()) &&
          (observedPixel[frame]&0x00ffffffu)==(color&0x00ffffffu),
         "real implicit swapchain pixel equals independent RGB frame input");
      const HRESULT hr=mappedHostSwapChain->Present(
          nullptr,nullptr,nullptr,nullptr,0u);
      m105Check(hr==D3D_OK,
         "official DXVK261 real IDirect3DSwapChain9::Present returned success");
      m105Check(SetEvent(completed)!=FALSE,
         "real Host64 signals x86 only after matching SwapChain Present return");
      std::fprintf(stderr,
         "M105_P0_SWAPCHAIN_HOST_DIAG frame=%u uid=%u"
         " opcode=0x%x present_sok=1 linked_implicit_chain=1\n",
         frame,presentUid,unsigned(originalOpcode));
    }
    m105Check(observedPixel[0]!=observedPixel[1],
       "two distinct real DXVK261 implicit SwapChain Backbuffer pixels");
    stagingSurface->Release();
    displayBackbuffer->Release();
    // This extra Host GetSwapChain AddRef MUST retire before the already
    // proven 0xfffc HostOwner COM epoch detach + actual backend Reset.
    mappedHostSwapChain->Release();
    std::puts("M105_P0_TWO_REAL_SWAPCHAIN_PRESENT_HOST64_PASS"
       " true_client_link_swapchain=1 original_swapchain_opcode=1"
       " real_implicit_com_device_owner=1 hwnd_alive=1"
       " actual_dxvk261_swapchain_present_sok=2"
       " distinct_presentable_gpu_backbuffer=1"
       " game_window_pixels=0 compositor_frames=0");
'''

def patch(original):
    source=parent.patch(original)
    source=EXACT(source,parent.CLIENT_PAIR,CLIENT)
    source=EXACT(source,parent.HOST_PAIR,HOST)
    if (source.count("M105_P0_TWO_REAL_SWAPCHAIN_PRESENT_HOST64_PASS")!=1 or
        source.count("M105_P0_TWO_SWAPCHAIN_PRESENT_CLIENT32_PASS")!=1 or
        "M105_P0_TWO_GENERIC_PRESENT_CLIENT32_PASS" in source or
        "M105_P0_TWO_GENERIC_PRESENT_DXVK261_HOST64_PASS" in source or
        "actualDevice->Present(" in source or
        "submitNativeScalar(\n          Commands::IDirect3DSwapChain9_Present" in source):
        raise RuntimeError("new original SwapChain test did not fully replace Device9 test")
    return source

def main():
    parent.main()
    raw=SOURCE.read_bytes().replace(b"\r\n",b"\n")
    expected=parent.parent.parent.prior.parent.EXPECTED_BLOB
    blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
    if blob!=expected:raise RuntimeError("original native C53 source blob changed")
    source=patch(raw.decode("utf-8"))
    # TEST ONLY: the original Host queue's current generic header owns
    # pHandle, but the existing M105 probe exported only its opcode. Expose
    # this read-only field in the fixture's already copied header. No new
    # peek, buffer cursor, UID, serialization or production source changes.
    originalQueue=OUT/"ipc_full"/"message_queue.h"
    q=originalQueue.read_text(encoding="utf-8")
    probe=("  uint16_t m105CurrentOriginalOpcode() const {\n"
           "    return m_current?static_cast<uint16_t>(m_header.command):0xffffu;\n"
           "  }")
    if q.count(probe)!=1 or "m105CurrentOriginalObjectHandle()" in q:
        raise RuntimeError("real original C53 header current-head accessor drift")
    q=q.replace(probe,probe+"\n"
       "  uint32_t m105CurrentOriginalObjectHandle() const {\n"
       "    return m_current ? uint32_t(m_header.pHandle) : 0u;\n"
       "  }",1)
    originalQueue.write_text(q,encoding="utf-8",newline="\n")
    OUTPUT.write_text(source,encoding="utf-8",newline="\n")
    manifest=OUT/"m105-original-production-fixture.json"
    obj=json.loads(manifest.read_text("utf-8"))
    if obj.get("schema")!="ldb.ipc3.m105.full-owner-postarm-two-generic-present-backbuffer.v1":
        raise RuntimeError("original parent device9-present manifest drift")
    obj.update({
        "schema":"ldb.ipc3.m105.original-link-swapchain-two-present.v1",
        "native_fixture_sha256":hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
        "real_original_link_swapchain_uid":True,
        "two_original_swapchain_present_uid":True,
        "test_only_original_generic_present_commands":2,
        "real_com_same_owner_swapchain_mapped_for_x86_handle":True,
        "original_device9_present_test_reused":False,
        "actual_game_host_swapchain_switch_executed":False,
        "windows_compositor_game_pixels_proven":False,
        "real_game_reset":False,
        "game_session_reset_positive_enabled":False,
        "gameplay_tested":False,
        "real_game_pixels":False
    })
    manifest.write_text(json.dumps(obj,sort_keys=True,indent=2)+"\n",
                       encoding="utf-8")
    print("M105_P0_REAL_ORIGINAL_SWAPCHAIN_STAGE_PASS"
          " original_link_swapchain=1 real_swapchain_present_uids=2"
          " actual_com_chain_owner=1 synthetic_game_hwnd=0"
          " game_pixels=0 game_reset=0")

if __name__=="__main__":
    main()
