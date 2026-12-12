#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Synthetic negative receipts for real Host M75 shutdown parsing only."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

SOURCE=Path(__file__).resolve().parents[1]/"scripts"/"m75_host_attest.py"
spec=importlib.util.spec_from_file_location("m75_host_attest",SOURCE)
attest=importlib.util.module_from_spec(spec)
spec.loader.exec_module(attest)

def source(mode="summary",direct=False,resets=1):
    row={
        "schema":"ldb.m75.host-route.v1","source":"bounded_session_summary",
        "observer_mode":mode,"session_id":"fixture-guid","host_pid":222,
        "device_id":"1234567",
        "direct":16 if direct else 0,
        "native_scalar":0 if direct else 16,"generic_scalar":0,
        "executed_draws":16,"duplicate_uid_count":0,"different_device_draws":0,
        "reset_count":resets, "reset_epochs":list(range(resets+1)),
        "reset_overflow":False
    }
    if mode=="summary":
        row.update(first_draw_uid=100,last_draw_uid=199)
    return row

def log(row):
    return "INFO x64 M75_ROUTE_SESSION "+json.dumps(row)+"\n"

class HostAttestation(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.file=Path(temp.name)/"host.log"
        self.row=source()
        self.declared={
            "session_id":"fixture-guid","host_pid":222,"device_id":"1234567",
            "observer_mode":"summary","expected_profile":"scalar-v5",
            "route":{k:self.row[k] for k in ("source","direct","native_scalar",
                      "generic_scalar","executed_draws","duplicate_uid_count",
                      "reset_epochs")}}
        self.file.write_text(log(self.row),encoding="utf-8")

    def check(self):
        return attest.validate_attested_route(self.declared,self.file)

    def test_expected_real_host_accounting(self):
        record=self.check()
        self.assertEqual(16,record["native_scalar"])
        self.assertEqual(0,record["direct"])
        self.assertEqual(1,record["reset_count"])
        self.assertEqual(64,len(record["sha256"]))

    def test_direct_mode_actual_renderer_path(self):
        self.row=source(direct=True)
        self.file.write_text(log(self.row),encoding="utf-8")
        self.declared["expected_profile"]="direct-v3-v5"
        self.declared["route"]["direct"]=16
        self.declared["route"]["native_scalar"]=0
        self.assertEqual(16,self.check()["direct"])
        self.declared["expected_profile"]="scalar-v5"
        with self.assertRaisesRegex(attest.HostReceiptError,"profile"):
            self.check()

    def test_zero_reset_gameplay_is_valid(self):
        self.row=source(resets=0)
        self.file.write_text(log(self.row),encoding="utf-8")
        self.declared["route"]["reset_epochs"]=[0]
        self.assertEqual(0,self.check()["reset_count"])

    def test_observer_off_minimal_is_still_attested(self):
        self.row=source(mode="off")
        self.file.write_text(log(self.row),encoding="utf-8")
        self.declared["observer_mode"]="off"
        self.assertIsNone(self.check()["first_draw_uid"])

    def test_duplicate_shutdown_receipt_rejected(self):
        self.file.write_text(log(self.row)+log(self.row),encoding="utf-8")
        with self.assertRaisesRegex(attest.HostReceiptError,"exactly one"):
            self.check()

    def test_missing_shutdown_receipt_rejected(self):
        self.file.write_text("HOST_RUNTIME_START\n",encoding="utf-8")
        with self.assertRaisesRegex(attest.HostReceiptError,"graceful"):
            self.check()

    def test_route_change_or_missing_upload_not_accepted(self):
        self.row["direct"]=2
        self.file.write_text(log(self.row),encoding="utf-8")
        with self.assertRaisesRegex(attest.HostReceiptError,"totals"):
            self.check()
        self.row=source()
        self.row["native_scalar"]=15
        self.file.write_text(log(self.row),encoding="utf-8")
        with self.assertRaisesRegex(attest.HostReceiptError,"totals"):
            self.check()

    def test_real_host_identity_mismatch_rejected(self):
        for field,value in (("session_id","fake"),("host_pid",333),("device_id","77")):
            with self.subTest(field=field):
                before=self.declared[field]
                self.declared[field]=value
                with self.assertRaisesRegex(attest.HostReceiptError,"identity"):
                    self.check()
                self.declared[field]=before

    def test_declared_route_cannot_overrule_original_host(self):
        self.declared["route"]["direct"]=16
        with self.assertRaisesRegex(attest.HostReceiptError,"contradicts"):
            self.check()

    def test_m73_text_log_rejected_for_timing(self):
        self.file.write_text(log(self.row)+"M73_SCALAR_ROUTE_PRE_RESET_DRAW\n",
                            encoding="utf-8")
        with self.assertRaisesRegex(attest.HostReceiptError,"per-Draw"):
            self.check()

    def test_reset_overflow_and_uid_repetition_rejected(self):
        for field,value,reason in (("reset_overflow",True,"Reset"),
                                   ("duplicate_uid_count",1,"UID"),
                                   ("different_device_draws",1,"UID")):
            with self.subTest(field=field):
                bad=dict(self.row);bad[field]=value
                self.file.write_text(log(bad),encoding="utf-8")
                with self.assertRaisesRegex(attest.HostReceiptError,reason):
                    self.check()

    def test_invalid_reset_epoch_sequence_rejected(self):
        bad=dict(self.row);bad["reset_epochs"]=[0,2]
        self.file.write_text(log(bad),encoding="utf-8")
        with self.assertRaisesRegex(attest.HostReceiptError,"Reset"):
            self.check()

    def test_summary_uid_bounds_required(self):
        bad=dict(self.row);bad["first_draw_uid"]=300
        self.file.write_text(log(bad),encoding="utf-8")
        with self.assertRaisesRegex(attest.HostReceiptError,"UID"):
            self.check()

    def test_minimal_summary_must_exclude_expanded_uid_fields(self):
        bad=dict(self.row);bad["observer_mode"]="off"
        self.file.write_text(log(bad),encoding="utf-8")
        self.declared["observer_mode"]="off"
        with self.assertRaisesRegex(attest.HostReceiptError,"expanded"):
            self.check()

if __name__=="__main__":
    unittest.main()
