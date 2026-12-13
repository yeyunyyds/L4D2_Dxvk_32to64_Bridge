# SPDX-License-Identifier: MIT
"""S1 optional original Host source staging: all synthetic, no game install."""
import importlib.util
from pathlib import Path
import hashlib
import re
import unittest
import sys

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s1_m105_stage_original_host_present_owner as stage


def original():
    lines=['#include "ipc_full/m105_original_create_device_host.h"']
    for method, path, _ in stage.PRESENT:
        lines.extend([
            '        static uint64_t m105PresentCount=0;',
            '        const bool m105PresentSample=true;',
            '        const auto hresult = l4d2_api_wait::backend([&]() { return '
            +method+'; });'
        ])
    return "\n".join(lines)+"\n"


class S1OptionalOwnerStageTests(unittest.TestCase):
    def test_exact_two_old_backend_calls_unchanged_and_optin_only(self):
        source=original()
        out=stage.patch(source)
        self.assertEqual(out.count(stage.GUARD),3)
        self.assertIn(stage.FLAG,stage.GUARD)
        self.assertEqual(out.count("S1_M105_GAME_HOST_PRESENT_OWNER path="),2)
        self.assertEqual(out.count("sampled"),0)
        self.assertGreaterEqual(out.count("m105P0OwnerPresent"),20)
        for label in ("session_tag=", "stream=", "epoch=",
                      "swapchain_tag=", "window_tag=", "phase=PRE_BACKEND"):
            self.assertEqual(out.count(label),2, "each existing Present sample path")
        for method,path,_ in stage.PRESENT:
            original_backend='        const auto hresult = l4d2_api_wait::backend([&]() { return '+method+'; });'
            self.assertEqual(out.count(original_backend),1)
            self.assertLess(out.index('S1_M105_GAME_HOST_PRESENT_OWNER path='+path),
                            out.index(original_backend))
        self.assertNotIn('GetRenderTargetData',out)
        self.assertNotIn('Flush(',out)

    def test_missing_duplicate_or_noncanonical_original_source_denied(self):
        baseline=original()
        with self.assertRaisesRegex(ValueError,'include'):
            stage.patch(baseline.replace('#include "ipc_full/m105_original_create_device_host.h"',''))
        with self.assertRaisesRegex(ValueError,'duplicate'):
            stage.patch(baseline.replace('#include "ipc_full/m105_original_create_device_host.h"',
                                         '#include "ipc_full/m105_original_create_device_host.h"\n'
                                         '#include "ipc_full/m105_original_create_device_host.h"'))
        with self.assertRaisesRegex(ValueError,'backend Present'):
            stage.patch(baseline.replace('pSwapChain->Present','pSwapChain->PresentModified'))
        with self.assertRaisesRegex(ValueError,'backend Present'):
            stage.patch(baseline + '        const auto hresult = l4d2_api_wait::backend([&]() { return '
                        +stage.PRESENT[1][0]+'; });\n')

    def test_real_m_tracked_owner_unchanged_overlay_is_reader_safe(self):
        owner=ROOT/'experiments/ipc-3.0/direct-span/m105_original_create_device_host.h'
        original_stage=(ROOT/'scripts/prepare_m105_original_create_device_runtime.py').read_text()
        data=owner.read_bytes().replace(b'\r\n',b'\n')
        git_blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        self.assertIn('"m105_original_create_device_host.h":"'+git_blob+'"',original_stage)
        self.assertNotIn('sampledOriginalPresentDeviceOnReader(',data.decode())
        after=stage.patch_owner(data.decode())
        self.assertIn('sampledOriginalPresentDeviceOnReader(',after)
        self.assertIn('originalPresenterOnQueueReaderThread()',after)
        self.assertIn('sampledOriginalPresentKeyOnReader(',after)
        self.assertIn('out=installedKey_;',after)
        self.assertIn('out={};',after)
        self.assertIn('s3_->isFor(installedKey_,actualPresentDevice)',after)
        self.assertIn('presentingOriginalReaderThread_.store(0,',after)
        self.assertLess(after.index('!originalPresenterOnQueueReaderThread()'),
                        after.index('s3_->isFor(installedKey_,actualPresentDevice)'))
        self.assertIn('revokeOriginalHostRegistrations(',after)
        self.assertEqual(data.decode(),owner.read_text(encoding='utf-8'))

    def test_owner_missing_anchor_or_duplicate_fail_closed(self):
        data=(ROOT/'experiments/ipc-3.0/direct-span/m105_original_create_device_host.h').read_text()
        with self.assertRaisesRegex(ValueError,'source drift'):
            stage.patch_owner(data.replace('loanFence_=std::move(verifiedLoans);',
                                           'loanFence_.reset();'))
        with self.assertRaisesRegex(ValueError,'source drift'):
            stage.patch_owner(data.replace('  uint32_t installedOriginalX86DeviceHandle_=0;\npublic:',
                                           '  uint32_t installedOriginalX86DeviceHandle_=0;\nprivate:'))
        with self.assertRaisesRegex(ValueError,'source drift'):
            stage.patch_owner(stage.patch_owner(data))

    def test_opaque_identity_is_diagnostic_not_authority(self):
        surface=(ROOT/'experiments/ipc-3.0/direct-span/m105_p0_present_surface_probe.h').read_text()
        wrapper=(ROOT/'experiments/ipc-3.0/direct-span/m105_p0_owner_present_attestation.h').read_text()
        owner=(ROOT/'scripts/s1_m105_stage_original_host_present_owner.py').read_text()
        self.assertIn('if(!value||!salt)return 0;',surface)
        self.assertIn('s.presentBelongsToAuthenticatedSession && opaqueSessionSalt',surface)
        self.assertIn('s.swapchainTag=opaqueComparisonTag(',surface)
        self.assertIn('s.windowTag=opaqueComparisonTag(',surface)
        self.assertIn('result.deviceEpoch=key.deviceEpoch;',wrapper)
        self.assertIn('result.streamId=key.streamId;',wrapper)
        self.assertIn('key.hostDeviceId,key.sessionNonce',wrapper)
        self.assertIn('static const uint64_t salt=',wrapper)
        self.assertIn('originalHostSecureNonce(random)',wrapper)
        self.assertIn('phase=PRE_BACKEND',owner)
        self.assertNotIn('originalHostSecureNonce(',owner)
        self.assertNotIn('GetRenderTargetData',surface)
        self.assertNotIn('Present(',wrapper)

    def test_uninstalled_owner_has_no_global_active_reader_escape(self):
        text=(ROOT/'experiments/ipc-3.0/direct-span/m105_p0_owner_present_attestation.h').read_text()
        self.assertNotIn('active()',text)
        self.assertGreaterEqual(text.count('if(!owner.originalPresenterOnQueueReaderThread())return Snapshot{};'),2)
        self.assertIn('if(owner.sampledOriginalPresentKeyOnReader(device,verifiedKey))',text)
        self.assertIn('if(!owner.sampledOriginalPresentKeyOnReader(actualDevice,verifiedKey))',text)
        self.assertIn('annotateSession(result,verifiedKey)',text)
        self.assertIn('processComparisonSalt()',text)
        self.assertIn('device->Release()',text)
        self.assertNotIn('GetRenderTargetData',text)


if __name__=='__main__':
    unittest.main()
