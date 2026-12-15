# SPDX-License-Identifier: MIT
import copy
import pathlib
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/"scripts"))
import s4_m105_mode02_presentmon_abba as m
import s4_m105_mode012_counter_gate as cg

def baseline():
    rows=[]
    for i,mode in enumerate((0,2,2,0)):
        counters={k:0 for k in cg.FIELDS}
        counters.update(client_draw_total=10,client_legacy_sent=10)
        if mode==2:
            counters.update(client_eligible=3,client_fast_sent=3,
                            client_legacy_sent=7,host_fast_received=3,
                            host_fast_delivered=3,dxvk_fast_consumed=3,
                            dxvk_fast_executed=3)
        row={"schema":cg.SCHEMA,"run_id":f"ab{i}","mode":mode,
             "session_guid":f"12345678-1234-4234-8234-{i+1:012x}",
             "source_commit":"a"*40, "client_pe_sha256":"b"*64,
             "host_pe_sha256":"c"*64,"dxvk_pe_sha256":"d"*64,
             "client_log_sha256":"e"*64,"host_log_sha256":"f"*64,
             "dxvk_log_sha256":"0"*64,"dxvk_version":"2.6.1",
             "client_bits":32,"host_bits":64,
             "source_path_observed":bool(mode),
             "snapshot_kind":"terminal",
             "counter_sampling_overhead_calibrated":True,
             "draw_phase":"no_reset","reset_boundary_observed":False,
             "new_original_offer_verified":False,
             "new_host_owner_epoch_verified":False,
             "postreset_client_ready_verified":False,
             "counters":counters,
             "fallback_reasons":{x:0 for x in cg.REASONS}}
        rows.append({"run_id":f"ab{i}","mode":mode,"counter_run":row,
                     "game_map":"c1m1","mods_sha256":"1"*64,
                     "game_quality_profile":"high","resolution":"1920x1200",
                     "capture_clock":"PresentMon",
                     "client_pid":100+i,"moving_game_content_confirmed":True,
                     "no_visible_misdraw":True,"swapchain":"0x123",
                     "capture_tool":"PresentMon",
                     "presentmon_raw_csv":"orig.csv",
                     "presentmon_provenance":"receipt.json",
                     "samples_csv":"display.csv",
                     "sample_loss_reported":0})
    return {"schema":m.SCHEMA,"runs":rows}

METRICS={scene:{"displayed_frame_count":4000,
                "displayed_duration_seconds":70,
                "displayed_mean_fps":4000/70,"displayed_p99_ms":18,
                "long_over_50ms_per_min":0} for scene in m.SCENES}
SOURCE={"actual_collector_etw_zero_loss_verified":True,
        "undisplayed_original_rows":0,
        "display_swapchain":"0x123"}
def call(data):
    with patch.object(m,"verify_against_original",return_value=SOURCE),\
         patch.object(m,"segment_metrics",return_value=METRICS),\
         patch.object(m,"count_audit",return_value={
             "runs":[{"unretired_fast":0} for _ in range(4)]}):
        return m.audit(data,pathlib.Path("unused"))

class ABBA(unittest.TestCase):
    def test_four_matched_only_review_not_promotion(self):
        a=call(baseline())
        self.assertEqual(a["status"],"SOURCE_MATCHED_DISPLAYED_ABBA_REVIEW_ONLY")
        self.assertFalse(a["performance_claim_authorized"])
    def test_alternation_required(self):
        d=baseline()
        d["runs"][1]["mode"]=0
        with self.assertRaises(ValueError):call(d)
    def test_mismatched_run_refused(self):
        d=baseline();d["runs"][1]["run_id"]="wrong"
        with self.assertRaises(ValueError):call(d)
    def test_reused_guid_refused(self):
        d=baseline()
        d["runs"][2]["counter_run"]["session_guid"]=d["runs"][1]["counter_run"]["session_guid"]
        with self.assertRaises(ValueError):call(d)
    def test_mismatched_map_refused(self):
        d=baseline();d["runs"][3]["game_map"]="c2m1"
        with self.assertRaises(ValueError):call(d)
    def test_cannot_promote_inflight(self):
        d=baseline();d["runs"][2]["counter_run"]["snapshot_kind"]="inflight"
        with self.assertRaises(ValueError):call(d)
    def test_motion_not_confirmed_refused(self):
        d=baseline();d["runs"][0]["moving_game_content_confirmed"]=False
        with self.assertRaises(ValueError):call(d)
    def test_wrong_swapchain_refused(self):
        d=baseline();d["runs"][1]["swapchain"]="0x999"
        with self.assertRaises(ValueError):call(d)
    def test_dropped_display_rows_refused(self):
        d=baseline();d["runs"][0]["sample_loss_reported"]=2
        with self.assertRaises(ValueError):call(d)
    def test_same_capture_mismatch_refused(self):
        d=baseline();d["runs"][0]["resolution"]="1280x720"
        with self.assertRaises(ValueError):call(d)
    def test_frame_csv_real_parser(self):
        with tempfile.TemporaryDirectory() as tmp:
            file=pathlib.Path(tmp)/"frames.csv"
            rows=["frame_id,section,frame_us"]
            index=0
            for scene in m.SCENES:
                for _ in range(3200):
                    index+=1;rows.append(f"{index},{scene},20000")
            file.write_text("\n".join(rows)+"\n")
            result=m.segment_metrics(file)
            self.assertEqual(result["on"]["displayed_p99_ms"],20)
    def test_short_frame_window_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=pathlib.Path(tmp)/"short.csv"
            f.write_text("frame_id,section,frame_us\n1,empty,50000\n")
            with self.assertRaises(ValueError):m.segment_metrics(f)

if __name__=="__main__":unittest.main()
