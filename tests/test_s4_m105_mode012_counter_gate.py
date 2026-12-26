# SPDX-License-Identifier: MIT
import copy
import tempfile
import hashlib
import pathlib
import sys
import unittest

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import s4_m105_mode012_counter_gate as m

def run(mode=2, fast=3, total=10):
    return {
        "run_id":"source-format-unit", "mode":mode,
        "session_guid":"12345678-1234-4234-8234-1234567890ab",
        "source_commit":"a"*40,
        "client_pe_sha256":"b"*64,"host_pe_sha256":"c"*64,
        "dxvk_pe_sha256":"d"*64,"client_log_sha256":"e"*64,
        "host_log_sha256":"f"*64,"dxvk_log_sha256":"0"*64,
        "dxvk_version":"2.6.1","client_bits":32,"host_bits":64,
        "source_path_observed":True,
        "snapshot_kind":"terminal","counter_sampling_overhead_calibrated":False,
        "draw_phase":"no_reset","reset_boundary_observed":False,
        "new_original_offer_verified":False,
        "new_host_owner_epoch_verified":False,
        "postreset_client_ready_verified":False,
        "counters":{
            "client_draw_total":total,"client_eligible":fast,
            "client_fast_sent":fast,"client_legacy_sent":total-fast,
            "client_fallback":0,
            "host_fast_received":fast,"host_fast_delivered":fast,
            "dxvk_fast_consumed":fast,"dxvk_fast_executed":fast},
        "fallback_reasons":{x:0 for x in m.REASONS}
    }
def audit(x):
    return m.audit({"schema":m.SCHEMA,"runs":[x]})
class Gate(unittest.TestCase):
    def test_actual_raw_sha_pair_binds_files_not_declared_hashes(self):
        x=run(2,3)
        with tempfile.TemporaryDirectory() as tmp:
            folder=pathlib.Path(tmp)/x["run_id"]
            folder.mkdir()
            for index,(name,field) in enumerate(m.RAW_FILES.items()):
                content=f"original-{index}".encode("utf8")
                (folder/name).write_bytes(content)
                x[field]=hashlib.sha256(content).hexdigest()
            result=m.audit({"schema":m.SCHEMA,"runs":[x]},raw_root=tmp)
            self.assertTrue(result["runs"][0]["raw_native_log_hashes_independently_verified"])
            self.assertFalse(result["new_draw_path_native_execution_proven"])
            (folder/"host.log").write_bytes(b"tampered")
            with self.assertRaises(ValueError):
                m.audit({"schema":m.SCHEMA,"runs":[x]},raw_root=tmp)
    def test_raw_missing_file_fail_closed(self):
        x=run()
        with tempfile.TemporaryDirectory() as tmp:
            folder=pathlib.Path(tmp)/x["run_id"]; folder.mkdir()
            with self.assertRaises(ValueError):
                m.audit({"schema":m.SCHEMA,"runs":[x]},raw_root=tmp)
    def test_unsafe_run_id_rejected(self):
        x=run();x["run_id"]="../other"
        with self.assertRaises(ValueError):audit(x)
    def test_mode0(self):
        x=run(0,0);self.assertEqual(audit(x)["runs"][0]["fast_sent"],0)
    def test_mode1(self):
        x=run(1,1);self.assertTrue(audit(x)["runs"][0]["mode1_one_hit_observed_in_counters"])
    def test_mode2(self):
        self.assertTrue(audit(run())["runs"][0]["mode2_continuous_hits_observed_in_counters"])
    def test_no_native_or_fps_proof(self):
        x=audit(run());self.assertFalse(x["new_draw_path_native_execution_proven"])
        self.assertFalse(x["fps_p99_comparison_eligible"])
    def test_fast_hit_without_actual_source_route_rejected(self):
        x=run(2,3)
        x["source_path_observed"]=False
        with self.assertRaises(ValueError):audit(x)
    def test_real_postreset_mode2_current_source_fails_closed(self):
        x=run(2,3)
        x["draw_phase"]="after_reset"
        x["reset_boundary_observed"]=True
        with self.assertRaises(ValueError):audit(x)
    def test_postreset_stale_offer_only_fails(self):
        x=run(1,1)
        x["draw_phase"]="after_reset"
        x["reset_boundary_observed"]=True
        x["new_original_offer_verified"]=True
        with self.assertRaises(ValueError):audit(x)
    def test_postreset_new_epoch_declared_not_native_proven(self):
        x=run(2,3)
        x["draw_phase"]="after_reset"
        x["reset_boundary_observed"]=True
        x["new_original_offer_verified"]=True
        x["new_host_owner_epoch_verified"]=True
        x["postreset_client_ready_verified"]=True
        r=audit(x)
        self.assertTrue(r["runs"][0]["new_authenticated_epoch_declared"])
        self.assertFalse(r["new_draw_path_native_execution_proven"])
    def test_postreset_mode0_legacy_expected(self):
        x=run(0,0)
        x["draw_phase"]="after_reset"
        x["reset_boundary_observed"]=True
        self.assertEqual(audit(x)["runs"][0]["fast_sent"],0)
    def test_phase_boundary_mismatch_rejected(self):
        x=run(2,3)
        x["draw_phase"]="after_reset"
        with self.assertRaises(ValueError):audit(x)
    def test_pre_reset_partition_permitted(self):
        x=run(1,1)
        x["draw_phase"]="before_reset"
        x["reset_boundary_observed"]=True
        self.assertEqual(audit(x)["runs"][0]["draw_phase"],"before_reset")
    def test_mode0_unauthorized_fast(self):
        with self.assertRaises(ValueError):audit(run(0,1))
    def test_mode1_multi_hit(self):
        with self.assertRaises(ValueError):audit(run(1,2))
    def test_overreported_dxvk(self):
        x=run();x["counters"]["dxvk_fast_executed"]=4
        with self.assertRaises(ValueError):audit(x)
    def test_unfinished_terminal(self):
        x=run();x["counters"]["dxvk_fast_executed"]=2
        with self.assertRaises(ValueError):audit(x)
    def test_inflight_not_success(self):
        x=run();x["snapshot_kind"]="inflight";x["counters"]["dxvk_fast_executed"]=2
        self.assertEqual(audit(x)["runs"][0]["unretired_fast"],1)
    def test_fallback_count(self):
        x=run(2,2);x["counters"]["client_eligible"]=4
        x["counters"]["client_fallback"]=2;x["fallback_reasons"]["other"]=2
        self.assertEqual(audit(x)["runs"][0]["fast_sent"],2)
    def test_fallback_sum_mismatch(self):
        x=run();x["counters"]["client_fallback"]=1
        with self.assertRaises(ValueError):audit(x)
    def test_missing_log_digest(self):
        x=run();del x["host_log_sha256"]
        with self.assertRaises(ValueError):audit(x)
    def test_wrong_git_sha_width_rejected(self):
        x=run();x["source_commit"]="a"*64
        with self.assertRaises(ValueError):audit(x)
    def test_git_sha40_accepted_separately_from_pe_sha256(self):
        x=run();self.assertEqual(len(x["source_commit"]),40)
        self.assertEqual(audit(x)["runs"][0]["mode"],2)
    def test_wrong_dxvk_version(self):
        x=run();x["dxvk_version"]="3.2.1"
        with self.assertRaises(ValueError):audit(x)
    def test_same_zip_mode0_mode1_mode2(self):
        rows=[run(0,0),run(1,1),run(2,3)]
        for i,row in enumerate(rows):row["run_id"]=f"mode{i}"
        self.assertEqual(len(m.audit({"schema":m.SCHEMA,"runs":rows})["runs"]),3)
    def test_cross_mode_binary_drift_refused(self):
        rows=[run(0,0),run(1,1)]
        rows[1]["host_pe_sha256"]="1"*64
        with self.assertRaises(ValueError):m.audit({"schema":m.SCHEMA,"runs":rows})
    def test_duplicate_run(self):
        x=run()
        with self.assertRaises(ValueError):m.audit({"schema":m.SCHEMA,"runs":[x,x]})
    def test_negative_count(self):
        x=run();x["counters"]["client_legacy_sent"]=-1
        with self.assertRaises(ValueError):audit(x)
if __name__=="__main__": unittest.main()
