# SPDX-License-Identifier: MIT
"""Native actual DXVK261 two-Present test-only source negatives, no game logs."""
import sys
from pathlib import Path
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s1_m105_stage_real_double_present_readback as s1

def source():
    return (
      '    m105Check(s1DeviceSnapshot.presentBelongsToAuthenticatedSession &&\n'
      '          owner.installed(),"S1 original native target authenticated");\n'
      '    std::puts("S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS"\n'
      '          " original_fffd=1");\n'
      '#endif\n'
      '    std::puts("M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS"\n'
      '          " real_0xfffd=1");\n'
    )

class TestNativeRealDoublePresent(unittest.TestCase):
    def test_exact_two_native_device_present_calls_and_distinct_gpu_readbacks(self):
        x=s1.patch(source())
        self.assertEqual(x.count('actualDevice->Present('),1)
        # The one callsite runs in a strictly bounded loop 0..1 (two calls).
        self.assertIn('for(unsigned i=0;i<2;++i)',x)
        self.assertIn('GetBackBuffer(',x)
        self.assertIn('actualDevice->GetRenderTargetData(',x)
        self.assertIn('actualDevice->Clear(',x)
        self.assertIn('s1Pixels[0]!=s1Pixels[1]',x)
        self.assertIn('s1PresentHr==D3D_OK',x)
        self.assertIn('real_device9_present_sok=2',x)
        self.assertIn('cpu_backbuffer_readbacks=2',x)
        self.assertIn('compositor_frames_proven=0 game_pixels=0 game_reset=0',x)
        self.assertLess(x.index('S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS'),
                        x.index('S1_M105_REAL_HOSTOWNER_DXVK261_TWO_REAL_PRESENT_READBACK_PASS'))
        self.assertLess(x.index('S1_M105_REAL_HOSTOWNER_DXVK261_TWO_REAL_PRESENT_READBACK_PASS'),
                        x.index('M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS'))
        self.assertEqual(x.count('M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS'),1)

    def test_refuse_no_original_m_owner_and_reused_markers(self):
        with self.assertRaisesRegex(ValueError,'anchors'):
            s1.patch(source().replace('M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS','M105_OWNER_NOT_INSTALLED'))
        with self.assertRaisesRegex(ValueError,'anchors'):
            s1.patch(source().replace('S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS','S1_UNAUTHENTICATED'))
        with self.assertRaisesRegex(ValueError,'anchors'):
            s1.patch(source()+source())

    def test_refuse_missing_original_authenticated_snapshot_and_wrong_sequence(self):
        with self.assertRaisesRegex(ValueError,'snapshot|drift'):
            s1.patch(source().replace('s1DeviceSnapshot.presentBelongsToAuthenticatedSession','unknownSnapshot'))
        reordered=(source().replace(
            '    std::puts("S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS"\n'
            '          " original_fffd=1");\n'
            '#endif\n'
            '    std::puts("M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS"\n'
            '          " real_0xfffd=1");\n',
            '    std::puts("M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS"\n'
            '          " real_0xfffd=1");\n'
            '#endif\n'
            '    std::puts("S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS"\n'
            '          " original_fffd=1");\n'))
        with self.assertRaises(ValueError):
            s1.patch(reordered)

    def test_second_injection_rejected_without_device_present_duplication(self):
        x=s1.patch(source())
        with self.assertRaisesRegex(ValueError,'already staged'):
            s1.patch(x)

    def test_gpu_readback_is_only_native_fixture_not_game(self):
        s=s1.NATIVE
        for required in ("GetRenderTargetData","GetBackBuffer",
                         "D3DPOOL_SYSTEMMEM","D3DLOCK_READONLY",
                         "s1Readback->Release()","s1PresentBB->Release()",
                         "D3DFMT_X8R8G8B8","D3DMULTISAMPLE_NONE",
                         "present_issued"):
            if required=="present_issued":
                self.assertNotIn(required,s)
            else:self.assertIn(required,s)
        self.assertNotIn("l4d2_api_wait::backend(",s)
        self.assertNotIn("Commands::",s)
        self.assertNotIn("originalGameOwner<",s)
        self.assertNotIn("game_positive_gate=1",s)
        self.assertNotIn("compositor_frames_proven=1",s)

    def test_manifest_checks_and_output_never_promotes_pixels(self):
        s=Path(s1.__file__).read_text(encoding="utf-8")
        for token in (
          "test_only_fixture_after_sha256",
          "native_fixture_sha256",
          'manifest.get("gameplay_tested") is not False',
          'manifest.get("real_game_reset") is not False',
          '"original_m_production_runtime_source_changed":False',
          '"compositor_pixels_changed_proven":False',
          '"original_fifo_present_transport_proven":False',
          '"actual_game_pixels_changed_proven":False'
        ):self.assertIn(token,s)

if __name__=="__main__":
    unittest.main()
