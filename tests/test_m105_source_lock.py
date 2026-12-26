# SPDX-License-Identifier: MIT
"""Independent CI guard: M105 Host-local common API remains SHA-matched to M100 ABI."""
import hashlib
import json
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
DIR=ROOT/"experiments/ipc-3.0/direct-span"
INFO=DIR/"M105-INTEGRATION-INTERFACE-LOCK.json"

def sha(path):
    # Git's canonical LF remains stable even if checkout on Windows uses CRLF.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n",b"\n")).hexdigest()

class M105SourceLock(unittest.TestCase):
    def setUp(self):
        self.meta=json.loads(INFO.read_text("utf-8"))

    def test_single_source_interface_is_pinned(self):
        m=self.meta
        self.assertEqual(m["schema"],"ldb.ipc3.m105.integration-seam.v1")
        self.assertEqual(sha(DIR/"m100_contract.h"),m["base_contract_sha256"])
        self.assertEqual(sha(DIR/"m105_integration_seam.h"),
                         m["common_host_local_interface_sha256"])
        self.assertEqual(sha(DIR/"m105_win32_shared_state.h"),
                         m["windows_shared_memory_adapter_sha256"])
        binary=bytes.fromhex((DIR/"m100-golden.hex").read_text().strip())
        self.assertEqual(hashlib.sha256(binary).hexdigest(),
                         m["golden_binary_sha256"])
        self.assertEqual(len(binary),304)

    def test_no_fabricated_native_integration_claim(self):
        m=self.meta
        for flag in ("original_m90_m99_changed","real_gameplay_tested",
                     "real_dxvk_pixel_equivalence_proven",
                     "real_game_fps_gain_proven","new_unordered_queue_added"):
            self.assertIs(m[flag],False)
        self.assertIs(m["original_pscs_queue_and_allocator_authoritative"],True)
        self.assertIs(m["source_fingerprint_not_security_digest"],True)
        self.assertEqual(m["source_fingerprint_64bit_only"],
                         "0x1126135a2ab931b0")

if __name__=="__main__":
    unittest.main()
