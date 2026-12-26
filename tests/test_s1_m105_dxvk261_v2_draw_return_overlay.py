#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Exact genuine M103 official261 receiver and original S3 full-pixel test
overlay guards. Pure source tests; actual GPU/software raster is a separate CI.
"""
import sys
import tempfile
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s1_m105_dxvk261_v2_draw_return_overlay as st
import s1_m105_dxvk_v2_draw_return_raster_fixture as fixture

M103=ROOT/"experiments/ipc-3.0/direct-span/m103_dxvk_receiver.cpp"
RASTER=ROOT/"tests/ipc-3.0/direct-span/m105_m102_m103_real_dxvk.cpp"

class S1DrawReturnReceipt(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m103=M103.read_text("utf-8")
        cls.raster=RASTER.read_text("utf-8")
    def test_original_receiver_git_blob_is_exact_official_261(self):
        self.assertEqual(st.gitblob(M103.read_bytes().replace(b"\r\n",b"\n")),
                         st.RECEIVER_BLOB)
    def test_real_v2_only_counts_actual_public_draw_hresult_and_uid(self):
        s=st.patch(self.m103)
        self.assertEqual(s.count("LdbDxvkM105QueryDirectSpanReceiverV2("),1)
        self.assertEqual(s.count("LdbDxvkM105ReadThreadDrawResultV1("),1)
        self.assertEqual(s.count("onRegistryAdmittedV2Submit()"),1)
        self.assertEqual(s.count("onVerifiedDrawReturned("),1)
        self.assertIn("if(requireOriginalUid)",s)
        self.assertLess(s.index("hr=device->DrawIndexedPrimitive("),
                        s.index("s1M105DrawReturnedOnCurrentThread.onVerifiedDrawReturned("))
        self.assertIn("trusted->firstSequence+i,r.uid,uint32_t(hr)",s)
        self.assertEqual(s.count('hr=device->DrawIndexedPrimitive('),1)
        self.assertIn('uint32_t(D3D_OK),uint32_t(D3DERR_DEVICELOST)',s)
        self.assertIn("return s1M105DrawReturnedOnCurrentThread.read(",s)
    def test_old_v1_receiver_and_v2_abi_not_changed(self):
        s=st.patch(self.m103)
        self.assertIn("LdbDxvkM103QueryDirectSpanReceiverV1(",s)
        self.assertIn("ldb_s1m103::Receiver candidate{",s)
        self.assertIn("ldb_m105uid::ReceiverV2 receiver{",s)
        self.assertIn("ldb_m105uid::Fingerprint?&receiver:nullptr;",s)
        self.assertEqual(s.count("decodeOnce(borrowed,bytes,*trusted,decoded)"),1)
        self.assertNotIn("DrawIndexedPrimitiveUnlocked",s)
    def test_receiver_double_source_stage_refused(self):
        with self.assertRaisesRegex(ValueError,"double-instrumentation"):
            st.patch(st.patch(self.m103))
    def test_missing_original_dxvk_draw_call_refused(self):
        changed=self.m103.replace(
            "hr=device->DrawIndexedPrimitive(",
            "hr=unsafeDevice->DrawIndexedPrimitive(",1)
        with self.assertRaisesRegex(ValueError,"actual public DXVK"):
            st.patch(changed)
    def test_missing_original_uid_registry_guard_refused(self):
        changed=self.m103.replace("!ldb_m105uid::valid(provider)",
                                  "!fakeUidRegistry(provider)",1)
        with self.assertRaisesRegex(ValueError,"registry admission"):
            st.patch(changed)
    def test_source_changed_to_direct_unlocked_draw_refused(self):
        changed=self.m103.replace(
            "hr=device->DrawIndexedPrimitive(",
            "hr=C50DrawIndexedPrimitiveUnlocked(",1)
        with self.assertRaises(ValueError):st.patch(changed)
    def test_canonical_original_raster_fixture_git_blob(self):
        self.assertEqual(fixture.gitblob(RASTER.read_bytes().replace(b"\r\n",b"\n")),
                         fixture.FIXTURE_BLOB)
    def test_true_original_host_s3_pixels_fixture_has_same_thread_receipt(self):
        s=fixture.patch(self.raster)
        self.assertIn(fixture.LABEL,s)
        self.assertIn("s1M105BeforeDirect.v2DrawD3DOk==0",s)
        self.assertIn("s1M105AfterDirect.v2DrawD3DOk==1",s)
        self.assertIn("s1M105AfterHost.v2DrawD3DOk==2",s)
        self.assertIn("s1M105AfterDuplicate.v2DrawCallsReturned==",s)
        self.assertIn("s1M105AfterDirect.lastVerifiedOriginalOrdinal==1005",s)
        self.assertIn("s1M105AfterDirect.lastVerifiedOriginalUid==505",s)
        self.assertEqual(s.count('M105_HOST_LEASE_REAL_S3_DXVK261_UID_V2_FULL_PIXELS_PASS'),1)
    def test_fixture_double_stage_and_missing_actual_host_submit_refused(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):fixture.patch(fixture.patch(self.raster))
        bad=self.raster.replace("const auto hostStatus=deliver();",
                                "const auto hostStatus=none();",1)
        with self.assertRaises(ValueError):fixture.patch(bad)
    def test_only_disposable_output_new_file_is_generated(self):
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)/"receipt-original-s3.cpp"
            fixture.main(["--original",str(RASTER),"--output",str(out)])
            self.assertTrue(out.exists())
            self.assertIn(fixture.LABEL,out.read_text())
            with self.assertRaisesRegex(ValueError,"target drift"):
                fixture.main(["--original",str(RASTER),"--output",str(out)])

if __name__=="__main__":unittest.main()
