# SPDX-License-Identifier: MIT
"""Synthetic checks only. Native positive requires real Win x64 + Lavapipe CI."""
import hashlib
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s1_m105_stage_actual_hostowner_native_present_target as stage

def sample():
    return (
      '#include "ipc_full/m105_original_create_device_host.h"\n'
      '    std::puts("M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS"\n'
      '       " real_0xfffd=1 real_dxvk261_com=1 real_s3_ledger=1 endpoint=1");\n'
    )
class TestS1TrueOwnerNativePresentProbe(unittest.TestCase):
    def test_exact_test_only_injection_after_genuine_s3_owner(self):
        after=stage.patch(sample())
        self.assertIn('#if defined(_WIN64)\n#include "ipc_full/m105_p0_owner_present_attestation.h"',after)
        self.assertEqual(after.count('ldb_m105_p0_owner_present::deviceOnBackend('),3)
        self.assertEqual(after.count('S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS'),1)
        self.assertIn('owner.installed()',after)
        self.assertIn('s1Claim.key=ownerHostKey;',after)
        self.assertIn('s1Claim.expected=actualDevice;',after)
        self.assertIn('s1DeviceSnapshot.chainBelongsToDevice',after)
        self.assertIn('s1DeviceSnapshot.presentWindowAlive',after)
        self.assertIn('s1DeviceSnapshot.backbufferRead',after)
        self.assertIn('s1DeviceSnapshot.deviceEpoch==ownerHostKey.deviceEpoch',after)
        self.assertIn('noOwner,actualDevice,nullptr',after)
        self.assertIn('s1Claim,reinterpret_cast<IDirect3DDevice9*>(',after)
        self.assertIn('present_issued=0 moving_pixels=0 game_reset=0',after)
        self.assertNotIn('->Present(',after)
        self.assertNotIn('GetRenderTargetData(',after)
        self.assertNotIn('l4d2_api_wait::backend(',after)
        self.assertEqual(after.count('M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS'),1)

    def test_wrong_header_or_missing_real_owner_denied(self):
        with self.assertRaisesRegex(ValueError,'include'):
            stage.patch(sample().replace(
                '#include "ipc_full/m105_original_create_device_host.h"',''))
        with self.assertRaisesRegex(ValueError,'marker'):
            stage.patch(sample().replace(
                'M105_FULL_HOSTOWNER_ORIGINAL_CREATEDEVICE_HOST64_PASS',
                'M105_FAKE_OWNER_DECLINED_PASS'))
        with self.assertRaisesRegex(ValueError,'include'):
            stage.patch(sample().replace('#include "ipc_full/m105_original_create_device_host.h"',
                '#include "ipc_full/m105_original_create_device_host.h"\n'
                '#include "ipc_full/m105_original_create_device_host.h"'))
        with self.assertRaisesRegex(ValueError,'include'):
            stage.patch(sample()+sample())

    def test_no_duplicate_stage(self):
        with self.assertRaisesRegex(ValueError,'duplicate'):
            stage.patch(stage.patch(sample()))
        with self.assertRaisesRegex(ValueError,'duplicate'):
            stage.patch(sample()+
                '// previously injected S1_M105_REAL_HOSTOWNER_DXVK261_PRESENTER_TARGET_NATIVE_PASS\n')

    def test_pinned_s1_probe_blobs_and_privacy(self):
        for name in stage.FILES:
            source=(stage.SRC/name).read_bytes().replace(b'\r\n',b'\n')
            self.assertEqual(stage.gitblob(source),stage.EXPECTED[name])
        src=(stage.SRC/'m105_p0_present_surface_probe.h').read_text()
        self.assertIn('presentBelongsToAuthenticatedSession',src)
        self.assertIn('presentWindowAlive',src)
        self.assertIn('swapchainTag',src)
        self.assertNotIn('GetRenderTargetData',src)

    def test_staged_manifest_and_source_are_off_by_default(self):
        script=Path(stage.__file__).read_text()
        self.assertIn('data.get("real_game_reset") is not False',script)
        self.assertIn('data.get("gameplay_tested") is not False',script)
        self.assertIn('data.get("game_session_reset_positive_enabled") is not False',script)
        self.assertIn('GENERATED.write_bytes(patched)',script)
        self.assertIn('"changed_original_m_sources":False',script)
        self.assertIn('"extra_backend_dispatch":False',script)
        self.assertIn('"real_present_issued":False',script)
        self.assertIn('"moving_game_pixels_proven":False',script)
        self.assertIn('"game_reset_proven":False',script)

if __name__=="__main__":
    unittest.main()
