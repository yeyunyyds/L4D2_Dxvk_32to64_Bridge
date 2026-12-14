# SPDX-License-Identifier: MIT
"""Fail-closed source lock for REAL C53 x86 LinkSwapchain -> SwapChain Present.

This is test-only Host dispatch, NOT the in-game Host switch or compositor.
"""
import hashlib
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_p0_original_swapchain_present_fixture as stage

class OriginalGameShapeSwapChain(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=stage.SOURCE.read_text("utf-8")
        cls.patched=stage.patch(cls.original)

    def test_original_c53_git_blob_and_exact_parent_markers(self):
        raw=stage.SOURCE.read_bytes().replace(b"\r\n",b"\n")
        actual=hashlib.sha1(
            b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        self.assertEqual(
            actual,stage.parent.parent.parent.prior.parent.EXPECTED_BLOB)
        self.assertNotIn("M105_P0_TWO_GENERIC_PRESENT_CLIENT32_PASS",self.patched)
        self.assertNotIn("M105_P0_TWO_GENERIC_PRESENT_DXVK261_HOST64_PASS",self.patched)
        self.assertEqual(
            self.patched.count("M105_P0_TWO_SWAPCHAIN_PRESENT_CLIENT32_PASS"),1)
        self.assertEqual(
            self.patched.count("M105_P0_TWO_REAL_SWAPCHAIN_PRESENT_HOST64_PASS"),1)

    def test_client_follows_actual_swapchain_original_serialize_shape(self):
        s=self.patched
        for anchor in (
          "Commands::IDirect3DDevice9Ex_LinkSwapchain,42u",
          "link.send_data(originalX86SwapHandle)",
          "originalLinkUid==liveV2Uid+1u",
          "Commands::IDirect3DSwapChain9_Present,originalX86SwapHandle",
          "presentUid==originalLinkUid+1u+frame",
          "M105Device::Command::reset_counter();",
          "presentOrdinal==0u",
          "command.send_data(uint32_t(sizeof(RECT)),nullptr);",
          "command.send_data(uint32_t(sizeof(RGNDATA)),nullptr);",
          "M105Device::flushCommands()",
          "WaitForSingleObject(completed,30000)==WAIT_OBJECT_0",
        ):
            self.assertIn(anchor,s)
        self.assertEqual(s.count("command.send_data(uint32_t(sizeof(RECT)),nullptr);"),2)
        self.assertNotIn("Commands::IDirect3DDevice9Ex_Present,42u",s)
        self.assertNotIn("submitNativeScalar(\n          Commands::IDirect3DSwapChain9_Present",s)

    def test_host_linked_map_before_actual_swapchain_present(self):
        s=self.patched
        steps=(
          "owner.receiveOriginalOffer(",
          "owner.consumeOriginalHeadWithLoanFence()",
          "uint16_t(Commands::IDirect3DDevice9Ex_LinkSwapchain)",
          "originalLinkUid=M105Device::get_data()",
          "actualDevice->GetSwapChain(",
          "mappedHostSwapChain->GetDevice(&chainDevice)",
          "uint16_t(Commands::IDirect3DSwapChain9_Present)",
          "m105CurrentOriginalObjectHandle()",
          "mappedHostSwapChain->GetBackBuffer(",
          "mappedHostSwapChain->Present(",
          "mappedHostSwapChain->Release();",
          "m105OriginalResetStopAndLoansStable(",
          "owner.receiveOriginalResetDrain(",
          "actualDevice->Reset(&actualParams)",
        )
        places=[s.index(x) for x in steps]
        # Reading Backbuffer metadata before each new Present FIFO is okay.
        self.assertLess(places[0],places[1])
        self.assertLess(places[1],places[2])
        self.assertLess(places[2],places[3])
        self.assertLess(places[3],places[4])
        self.assertLess(places[4],places[5])
        self.assertLess(places[5],places[6])
        self.assertLess(places[6],places[7])
        self.assertLess(places[7],places[9])
        self.assertLess(places[9],places[10])
        self.assertLess(places[10],places[11])
        self.assertLess(places[11],places[12])
        self.assertLess(places[12],places[13])
        self.assertIn("headObject==hostMappedX86Handle",s)
        self.assertIn("presentUid==originalLinkUid+1u+frame",s)

    def test_gpu_readback_is_implicit_swapchain_not_offscreen(self):
        s=self.patched
        for anchor in (
          "mappedHostSwapChain->GetBackBuffer(",
          "actualDevice->GetRenderTargetData(",
          "displayBackbuffer,stagingSurface",
          "D3DPOOL_SYSTEMMEM",
          "D3DLOCK_READONLY",
          "observedPixel[frame]=",
          "(observedPixel[frame]&0x00ffffffu)==(color&0x00ffffffu)",
          "observedPixel[0]!=observedPixel[1]",
          "mappedHostSwapChain->Present(",
          "actual_dxvk261_swapchain_present_sok=2",
        ):
            self.assertIn(anchor,s)
        self.assertNotIn("actualDevice->Present(",s)
        self.assertNotIn("GetRenderTargetData(rt,stagingSurface)",s)

    def test_guard_no_game_or_compositor_claim(self):
        s=self.patched
        for denied in ("testOnlyOwnerAbsent","test_only_ack=1",
                       "M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS",
                       "m105ResetPositiveGateEnabled=true"):
            self.assertNotIn(denied,s)
        self.assertIn("game_window_pixels=0 compositor_frames=0",s)
        self.assertIn("hostowner_session=1 game_pixels=0",s)
        self.assertIn("hostowner_session=1 game_reset=0",s)
        runner=(ROOT/"scripts"/"run_m105_p0_original_swapchain_present_native_test.py").read_text("utf-8")
        self.assertIn('"production_game_host_map_used":False',runner)
        self.assertIn('"windows_compositor_frames_proven":False',runner)
        self.assertIn('"production_game_present_dispatch_exercised":False',runner)

    def test_parent_original_uid_contract_mutation_rejected(self):
        for originalAnchor in (
           stage.parent.parent.CLIENT_AFTER_CREATE,
           stage.parent.parent.HOST_AFTER_CREATE,
        ):
            # The parent *generates* these markers; removal from the
            # original pinned source is a no-op. Only mutate actual source.
            self.assertNotIn(originalAnchor,self.original)
        for anchor in (stage.parent.parent.parent.CLIENT_OFFER_START,
                       stage.parent.parent.parent.HOST_OFFER_START):
            self.assertIn(anchor,self.original)
            with self.assertRaises(RuntimeError):
                stage.patch(self.original.replace(anchor,"",1))

if __name__=="__main__":
    unittest.main()
