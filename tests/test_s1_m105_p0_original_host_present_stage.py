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
        self.assertEqual(out.count("m105P0OwnerPresent"),12)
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

    def test_unmodified_m_source_lock_matches_new_owner(self):
        owner=ROOT/'experiments/ipc-3.0/direct-span/m105_original_create_device_host.h'
        original_stage=(ROOT/'scripts/prepare_m105_original_create_device_runtime.py').read_text()
        data=owner.read_bytes().replace(b'\r\n',b'\n')
        git_blob=hashlib.sha1(b'blob '+str(len(data)).encode()+b'\0'+data).hexdigest()
        self.assertIn('"m105_original_create_device_host.h":"'+git_blob+'"',
                      original_stage)
        self.assertIn('sampledOriginalPresentDeviceOnReader(',data.decode())
        self.assertIn('originalPresenterOnQueueReaderThread()',data.decode())

    def test_uninstalled_owner_has_no_global_active_reader_escape(self):
        text=(ROOT/'experiments/ipc-3.0/direct-span/m105_p0_owner_present_attestation.h').read_text()
        self.assertNotIn('active()',text)
        self.assertGreaterEqual(text.count('if(!owner.originalPresenterOnQueueReaderThread())return Snapshot{};'),2)
        self.assertIn('if(proven)',text)
        self.assertIn('device->Release()',text)
        self.assertNotIn('GetRenderTargetData',text)


if __name__=='__main__':
    unittest.main()
