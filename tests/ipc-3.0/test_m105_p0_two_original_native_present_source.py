# SPDX-License-Identifier: MIT
"""M105 P0 two-frame original generic C53 Present Backbuffer contract.

Source-only gates do not claim real runtime or visible compositor pixels.
Windows native CI MUST separately compile and execute actual PE32/PE32+.
"""
import hashlib
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import prepare_m105_p0_postarm_two_present_native_fixture as p

class OriginalGenericPresentTwoFrame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source=p.SOURCE.read_text(encoding="utf-8")
        cls.staged=p.patch(cls.source)

    def test_pinned_real_original_c53_blob(self):
        raw=p.SOURCE.read_bytes().replace(b"\r\n",b"\n")
        blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        self.assertEqual(blob,p.parent.parent.prior.parent.EXPECTED_BLOB)

    def test_one_actual_original_x86_present_publisher_in_loop(self):
        c=self.staged
        self.assertEqual(c.count("M105_P0_TWO_GENERIC_PRESENT_CLIENT32_PASS"),1)
        self.assertIn("for(uint32_t frame=0;frame<2u;++frame)",c)
        self.assertIn("M105Device::Command command(",c)
        self.assertIn("Commands::IDirect3DDevice9Ex_Present,42u",c)
        self.assertIn("presentUid==liveV2Uid+1u+frame",c)
        self.assertIn("command.send_many(0u,0u,0u,0u)",c)
        self.assertNotIn("nativePresentUid",c)
        self.assertNotIn("submitNativeScalar(\n          Commands::IDirect3DDevice9Ex_Present",c)
        self.assertIn("M105Device::flushCommands()",c)
        self.assertIn("WaitForSingleObject(completed,30000)==WAIT_OBJECT_0",c)
        self.assertIn("presentOrdinal!=UINT64_MAX",c)

    def test_owner_v2_then_original_generic_present_then_physical_reset(self):
        c=self.staged
        offer=c.index("owner.receiveOriginalOffer(")
        postarm_v2=c.index("owner.consumeOriginalHeadWithLoanFence()",offer)
        original_generic=c.index("uint16_t(Commands::IDirect3DDevice9Ex_Present)",postarm_v2)
        gpu_clear=c.index("actualDevice->Clear(",original_generic)
        gpu_capture=c.index("actualDevice->GetRenderTargetData(",gpu_clear)
        actual_present=c.index("actualDevice->Present(",gpu_capture)
        physical_stop=c.index("m105OriginalResetStopAndLoansStable(",actual_present)
        owner_reset=c.index("owner.receiveOriginalResetDrain(",physical_stop)
        backend_reset=c.index("actualDevice->Reset(&actualParams)",owner_reset)
        self.assertEqual([offer,postarm_v2,original_generic,gpu_clear,gpu_capture,
                          actual_present,physical_stop,owner_reset,backend_reset],
                         sorted([offer,postarm_v2,original_generic,gpu_clear,gpu_capture,
                                 actual_present,physical_stop,owner_reset,backend_reset]))
        self.assertIn("genericPresentUid==newUid+2u+frame",c)
        self.assertIn("M105Device::end_read_data()==0",c)
        self.assertEqual(c.count("actualDevice->Present("),1)
        self.assertEqual(c.count("owner.receiveOriginalResetDrain("),1)

    def test_readback_requires_actual_gpu_and_changed_colors(self):
        c=self.staged
        self.assertNotIn("GetRenderTargetData(rt,stagingSurface)",c)
        for anchor in (
           "actualDevice->GetRenderTarget(0,&displayRenderTarget)",
           "actualDevice->GetBackBuffer(",
           "rtDesc.Width==64u && rtDesc.Height==64u",
           "D3DFMT_A8R8G8B8",
           "D3DMULTISAMPLE_NONE",
           "D3DCOLOR_XRGB(0x11,0x22,0x33)",
           "D3DCOLOR_XRGB(0x77,0x99,0xbb)",
           "D3DPOOL_SYSTEMMEM",
           "displayBackbuffer,stagingSurface",
           "displayBackbuffer->Release();",
           "stagingSurface->LockRect(",
           "actualReadback[frame]=*pixel;",
           "(actualReadback[frame]&0x00ffffffu)==(color&0x00ffffffu)",
           "actualReadback[0]!=actualReadback[1]",
           "backendPresent==D3D_OK",
           "M105_P0_TWO_GENERIC_PRESENT_DXVK261_HOST64_PASS",
        ):
            self.assertIn(anchor,c)

    def test_fail_closed_game_and_display_not_claimed(self):
        c=self.staged
        for denied in ("testOnlyOwnerAbsent","test_only_ack=1",
                       "M105_ORIGINAL_CREATEDEVICE_INBAND_HOST64_DECLINE_PASS",
                       "m105ResetPositiveGateEnabled=true"):
            self.assertNotIn(denied,c)
        self.assertIn("main_menu_pixels_observed=0 windows_compositor_observed=0",c)
        self.assertIn("hostowner_session=1 game_pixels=0",c)
        self.assertIn("hostowner_session=1 game_reset=0",c)
        runner=(ROOT/"scripts"/"run_m105_p0_postarm_two_present_native_test.py").read_text("utf-8")
        self.assertIn('"in_game_main_menu_motion_proven":False',runner)
        self.assertIn('"windows_compositor_frame_change_proven":False',runner)
        self.assertIn('"production_game_present_dispatch_exercised":False',runner)
        self.assertIn("physical_full_owner_pair([host,client],first)",runner)

    def test_exact_source_anchor_drift_does_not_silently_execute(self):
        # These are original C53 source anchors, not strings generated
        # later by the parent HostOwner stage. The old test silently
        # replaced no text and therefore never exercised fail-closed.
        for source_anchor in (p.parent.parent.CLIENT_OFFER_START,
                              p.parent.parent.HOST_OFFER_START):
            self.assertIn(source_anchor,self.source)
            with self.assertRaises(RuntimeError):
                p.patch(self.source.replace(source_anchor,"",1))
        self.assertEqual(self.staged.count("M105_P0_TWO_GENERIC_PRESENT_DXVK261_HOST64_PASS"),1)

if __name__=="__main__":
    unittest.main()
