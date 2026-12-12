#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S3 raw Host same-session provenance invalid/duplicate/incorrect counter gates."""
import copy
import json
import pathlib
import sys
import unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import audit_m78_s3_raw_host as s

HOST={
 "schema":"ldb.m75.host-route.v1","source":"bounded_session_summary",
 "observer_mode":"summary","session_id":"host-uuid-1","host_pid":321,
 "device_id":"123456","direct":8,"native_scalar":0,"generic_scalar":0,
 "executed_draws":8,"duplicate_uid_count":0,"different_device_draws":0,
 "reset_count":1,"reset_overflow":False,"reset_epochs":[0,1],
 "first_draw_uid":2,"last_draw_uid":19,
}
BINS={k:[0]*8 for k in s.FIELDS}
BINS["discard_calls"][0]=1
BINS["discard_resource_bytes"][0]=4096
BINS["attributed_fence_wait_calls"][0]=1
BINS["attributed_fence_wait_qpc"][0]=100
BINS["max_discard_resource_size_bytes"]=4096
S3={
 "schema":s.S3_SCHEMA,
 "source":"actual_host_loaded_dxvk_export_at_shutdown",
 "session_id":HOST["session_id"],"host_pid":HOST["host_pid"],
 "device_id":HOST["device_id"],"probe_requested":True,
 "exports_available":True,"qpc_frequency":1000000,
 "v5_ingress":2,"discard_calls":1,"discard_resource_bytes":4096,
 "throttle_calls":1,"soft_flush_requests":0,
 "hard_execute_flush_calls":0,"hard_execute_flush_qpc":0,
 "fence_wait_calls":1,"fence_wait_qpc":100,
 "peak_allocated_including_discard_bytes":4096,
 "size_bins":BINS,
}
def log(host=HOST,probe=S3):
    return "M75_ROUTE_SESSION "+json.dumps(host)+"\nM78_S3_DXVK_SESSION "+json.dumps(probe)+"\n"
class StrictM78S3(unittest.TestCase):
    def test_genuine_format_one_device_success_not_fps(self):
        r=s.inspect(log())
        self.assertTrue(r["same_real_Host_session"])
        self.assertEqual(0.1,r["attributable_fence_wait_ms"])
        self.assertTrue(r["s3_original_discard_observed"])
        self.assertIsNone(r["actual_game_speedup_percent"])
    def test_no_real_s3_not_assumed_zero(self):
        with self.assertRaisesRegex(ValueError,"missing or duplicated"):
            s.inspect("M75_ROUTE_SESSION "+json.dumps(HOST))
    def test_mismatched_actual_Host_device_rejected(self):
        x=copy.deepcopy(S3);x["device_id"]="forged"
        with self.assertRaisesRegex(ValueError,"not one device"):
            s.inspect(log(probe=x))
    def test_no_real_loaded_dxvk_export(self):
        x=copy.deepcopy(S3);x["exports_available"]=False
        with self.assertRaisesRegex(ValueError,"missing real S3"):
            s.inspect(log(probe=x))
    def test_s3_environment_profile_only_is_not_route(self):
        x=copy.deepcopy(S3);x["probe_requested"]=False
        with self.assertRaisesRegex(ValueError,"not enabled"):
            s.inspect(log(probe=x))
    def test_observer_off_all_zero_accepted_as_off_not_speedup(self):
        x=copy.deepcopy(S3);x["probe_requested"]=False
        x["v5_ingress"]=x["discard_calls"]=x["discard_resource_bytes"]=0
        x["throttle_calls"]=x["fence_wait_calls"]=x["fence_wait_qpc"]=0
        x["size_bins"]={k:([0]*8 if k in s.FIELDS else 0) for k in BINS}
        r=s.inspect(log(probe=x),require_enabled=False)
        self.assertFalse(r["s3_probe_on"])
        self.assertFalse(r["s3_original_fence_wait_observed"])
    def test_invalid_original_resource_bytes_detected(self):
        x=copy.deepcopy(S3);x["size_bins"]["discard_resource_bytes"][0]=3
        with self.assertRaisesRegex(ValueError,"resource bytes"):
            s.inspect(log(probe=x))
    def test_duplicate_S3_receipts_rejected(self):
        with self.assertRaisesRegex(ValueError,"duplicated"):
            s.inspect(log()+ "M78_S3_DXVK_SESSION "+json.dumps(S3)+"\n")
    def test_fence_bin_cannot_exceed_original_real_wait(self):
        x=copy.deepcopy(S3);x["size_bins"]["attributed_fence_wait_calls"][0]=2
        with self.assertRaisesRegex(ValueError,"exceed actual"):
            s.inspect(log(probe=x))
if __name__=="__main__":unittest.main()
