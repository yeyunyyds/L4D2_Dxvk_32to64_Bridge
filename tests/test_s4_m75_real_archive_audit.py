#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Mutation tests against original, REAL five-mode Host/Client M75 CI archive.

S4_M75_ORIGINAL_ARTIFACT must identify run 48905949353's downloaded evidence,
not an internally generated fake substitute. Every test retains a genuine
untampered source ZIP and alters only one independent assertion at a time.
"""
import importlib.util
import json
import os
import tempfile
import unittest
import zipfile
from pathlib import Path

SOURCE=Path(__file__).resolve().parents[1]/"scripts"/"s4_m75_real_archive_audit.py"
spec=importlib.util.spec_from_file_location("s4_m75_real_archive_audit",SOURCE)
m75=importlib.util.module_from_spec(spec)
spec.loader.exec_module(m75)


class ActualRawM75Mutations(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        value=os.environ.get("S4_M75_ORIGINAL_ARTIFACT")
        if not value or not Path(value).is_file():
            raise AssertionError("original genuine M75 x86/x64 CI ZIP required; never invent one")
        cls.path=Path(value)
        with zipfile.ZipFile(cls.path) as z:
            cls.blobs={name:z.read(name) for name in z.namelist() if not name.endswith("/")}
        cls.names=list(cls.blobs)

    def mutate(self,matcher,operation):
        keys=[name for name in self.names if matcher(name)]
        self.assertEqual(1,len(keys))
        key=keys[0]
        bad=dict(self.blobs)
        bad[key]=operation(bad[key])
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/"mutated.zip"
            with zipfile.ZipFile(path,"w",zipfile.ZIP_DEFLATED) as out:
                for name,value in bad.items():
                    out.writestr(name,value)
            return m75.audit_zip(path)

    def test_true_actual_original_full_eight_draw_reaudit_passes(self):
        report=m75.audit_zip(self.path)
        self.assertEqual(5,report["actual_host_modes"])
        self.assertEqual(8,report["draws_per_mode"])
        self.assertTrue(report["uid_bounds_consistent_across_modes"])
        self.assertTrue(report["full_frame_readback_parity"])
        self.assertFalse(report["observer_off_calibration_available"])
        self.assertFalse(report["performance_claim_admissible"])
        self.assertIsNone(report["actual_game_p99_gain_percent"])
        self.assertEqual([0,0,0,0,8],[x["direct"] for x in report["modes"]])
        self.assertEqual([8,8,8,8,0],[x["native_scalar"] for x in report["modes"]])

    def test_duplicate_shutdown_receipt_fails(self):
        def evil(raw):
            line=next(x for x in raw.splitlines(keepends=True) if b"M75_ROUTE_SESSION " in x)
            return raw+line
        with self.assertRaisesRegex(m75.EvidenceError,"not one"):
            self.mutate(lambda n:"ordinary-host" in n and n.endswith("bridge-host-x64.log"),evil)

    def test_host_summary_tampering_fails(self):
        def evil(raw):
            return raw.replace(b'"native_scalar":8',b'"native_scalar":7',1)
        with self.assertRaisesRegex(m75.EvidenceError,"counter|receipt"):
            self.mutate(lambda n:"ordinary-host" in n and n.endswith("bridge-host-x64.log"),evil)

    def test_host_pid_drift_fails(self):
        def evil(raw):
            return raw.replace(b'"host_pid":7228',b'"host_pid":1111',1)
        with self.assertRaisesRegex(m75.EvidenceError,"receipt|identity"):
            self.mutate(lambda n:"ordinary-host" in n and n.endswith("bridge-host-x64.log"),evil)

    def test_host_direct_fallback_replay_detected(self):
        def evil(raw):
            return raw+b"\nM73_SCALAR_ROUTE_POST_RESET_DRAW\n"
        with self.assertRaisesRegex(m75.EvidenceError,"Draw handler"):
            self.mutate(lambda n:"direct-draw-upload-v5" in n and n.endswith("bridge-host-x64.log"),evil)

    def test_host_reset_gap_detected(self):
        def evil(raw):
            return raw.replace(b'"reset_count":1',b'"reset_count":2',1)
        with self.assertRaisesRegex(m75.EvidenceError,"Reset"):
            self.mutate(lambda n:"ordinary-host" in n and n.endswith("bridge-host-x64.log"),evil)

    def test_session_x86_bit_false_detected(self):
        def evil(raw):
            return raw.replace(b"role=client pid=3840 bits=32",
                               b"role=client pid=3840 bits=64",1)
        with self.assertRaisesRegex(m75.EvidenceError,"process/build"):
            self.mutate(lambda n:"ordinary-host" in n and n.endswith("session-info.txt"),evil)

    def test_direct_uid_bounds_drift_detected(self):
        def evil(raw):
            return raw.replace(b'"first_draw_uid":43',b'"first_draw_uid":44',1)
        with self.assertRaisesRegex(m75.EvidenceError,"receipt"):
            self.mutate(lambda n:"direct-draw-upload-v5" in n and n.endswith("bridge-host-x64.log"),evil)

    def test_mode_client_report_pixel_tampering_detected(self):
        def evil(raw):
            row=json.loads(raw)
            row[0]["frames"]["2"]["hash"]="0"*16
            return json.dumps(row).encode()
        with self.assertRaisesRegex(m75.EvidenceError,"pixel"):
            self.mutate(lambda n:n=="c66-process-evidence/c66-results.json",evil)

    def test_readback_cycles_missing_detected(self):
        def evil(raw):
            row=json.loads(raw)
            row[1]["client_log"]=row[1]["client_log"].replace(
                "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_PASS cycle=4",
                "C64_REAL_BRIDGE_DYNAMIC_UPLOAD_PIXEL_MISSING cycle=4",1)
            return json.dumps(row).encode()
        with self.assertRaisesRegex(m75.EvidenceError,"reset|readback|pixel|full-frame"):
            self.mutate(lambda n:n=="c66-process-evidence/c66-results.json",evil)

    def test_source_build_mismatch_detected(self):
        def evil(raw):
            return raw.replace(b"build=ldb-pscs-c53-host+",
                               b"build=foreign-c53-host+",1)
        with self.assertRaisesRegex(m75.EvidenceError,"process/build"):
            self.mutate(lambda n:"ordinary-host" in n and n.endswith("session-info.txt"),evil)

    def test_extra_nonreal_success_row_rejected(self):
        def evil(raw):
            row=json.loads(raw)
            row.append({"mode":"fabricated","success":True,"exit":0})
            return json.dumps(row).encode()
        with self.assertRaisesRegex(m75.EvidenceError,"five-mode"):
            self.mutate(lambda n:n=="c66-process-evidence/c66-results.json",evil)


if __name__=="__main__":
    unittest.main()
