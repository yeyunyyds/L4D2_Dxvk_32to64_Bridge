#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Current original Host S1 verified map → S3 read-only scope fingerprint."""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s3_m105_stage_exact_owned_root_scope_diagnostic as s3

class OriginalOwnedScope(unittest.TestCase):
    def test_real_original_class_source_lock_and_one_exact_accessor(self):
        before,after=s3.originals()
        self.assertEqual(before.count(s3.prior.ACCESSOR),1)
        self.assertNotIn(s3.MARK,before)
        self.assertEqual(after.count(s3.MARK),1)
        self.assertEqual(after.count("m105P0OwnedReferences()"),1)
        self.assertEqual(after.count("m105OwnsExactRootReference("),1)
        self.assertEqual(before.count("object->Release();"),
                         after.count("object->Release();"))
        self.assertIn("entry->second.owner==0",after)
        self.assertNotIn("return true; // next 0xfffd",after)
        self.assertIn("extraOwnerZero",after)
        self.assertIn("extraOwnerTagged",after)

    def test_disposable_stage_refuses_twice_and_stale_canonical(self):
        before,after=s3.originals()
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"swapchain_references.h"
            p.write_text(before,encoding="utf-8",newline="\n")
            s3.stage_original(p)
            self.assertEqual(p.read_text(encoding="utf-8"),after)
            with self.assertRaisesRegex(RuntimeError,"S3_ROOT_SCOPE_FAIL_CLOSED"):
                s3.stage_original(p)
            p.write_text(before.replace("m105P0OwnedReferences()",
                  "m105UntrustedExternalMapSize()"),encoding="utf-8",newline="\n")
            with self.assertRaisesRegex(RuntimeError,"S3_ROOT_SCOPE_FAIL_CLOSED"):
                s3.stage_original(p)

    def test_native_fixture_reuses_real_original_com_owned_class(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"exact.h"
            s3.native_fixture(p)
            content=p.read_text("utf-8")
            self.assertEqual(content.count("class SwapchainReferences {"),1)
            self.assertIn("m_entries.emplace(handle, Entry { object, owner });",content)
            self.assertIn("object->Release();",content)
            self.assertIn("m105S3RootFootprint(",content)
            with self.assertRaisesRegex(RuntimeError,"S3_ROOT_SCOPE_FAIL_CLOSED"):
                s3.native_fixture(p)

if __name__=="__main__":unittest.main()
