# SPDX-License-Identifier: MIT
"""Adversarial source-neutral original Reset pre/post epoch log join tests."""
import hashlib
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s1_m105_p0_reset_epoch_log_join as a

CLIENT="""M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=4 source_scope_closed=1 host_delivered=0
S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE count=1 original_uid=7 source_scope_closed=1 host_delivered=0
M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED method=Reset
M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=20 source_scope_closed=1 host_delivered=0
S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE count=3 original_uid=25 source_scope_closed=1 host_delivered=0
"""
HOST="""M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=1 link_seen=1 preowner_link=1 link_uid=4 map_match=1 chain_match=1 owner_match=1 authenticated=1 phase=BEFORE_PRESENT_ON_ORIGINAL_READER
M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1 original_uid=7
M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0 original_uid=7
S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES state=2 links=3 releases=3 live_chain=0 live_backbuffer=0 live_depth=0 original_link_seen=1 reset_authorized=0 game_pixels=0
M105_P0_GAME_HOST_RESET_FINALIZER_CANARY stage=PRE_FINALIZER enabled=1 frame=1 stop=1 pool=1 preflight=7
M105_P0_GAME_HOST_RESET_FINALIZER_CANARY stage=POST_FINALIZER accepted=1 detached=1
event=reset_backend_result api=Reset object_id=0x1234 uid=18 hresult=0x00000000 swapchain_hresult=0x00000000
M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=3 link_seen=1 preowner_link=0 link_uid=20 map_match=1 chain_match=1 owner_match=1 authenticated=1 phase=BEFORE_PRESENT_ON_ORIGINAL_READER
M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=3 original_uid=25
M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=3 hr=0 original_uid=25
"""
def capture(c=CLIENT,h=HOST):
    return {
        "schema":a.INPUT_SCHEMA,
        "same_launch_checked_by_m":True,
        "client_log_sha256":hashlib.sha256(c.encode()).hexdigest(),
        "host_log_sha256":hashlib.sha256(h.encode()).hexdigest(),
        "client_binary_sha256":"a"*64,
        "host_binary_sha256":"b"*64,
        "dxvk261_binary_sha256":"c"*64,
        "launch_receipt_sha256":"d"*64,
    }

class S1OneRunOldToNew(unittest.TestCase):
    def reject(self,reason,c=CLIENT,h=HOST,m=None):
        with self.assertRaisesRegex(ValueError,reason):
            a.audit(c,h,capture(c,h) if m is None else m)

    def test_valid_source_log_fixture_works_but_never_game_or_display_proof(self):
        data=a.audit(CLIENT,HOST,capture())
        self.assertEqual(data["schema"],a.SCHEMA)
        self.assertTrue(data["new_original_host_production_map_matches_client_link_uid"])
        self.assertTrue(data["postreset_original_client_host_swap_present_uid_return_s_ok"])
        self.assertFalse(data["source_logs_same_launch_independently_proven"])
        self.assertFalse(data["original_72b_ack_uid_and_challenge_independently_proven"])
        self.assertFalse(data["entire_d3d9_com_inventory_cleared_independently_proven"])
        self.assertFalse(data["real_game_executed_independently_proven"])
        self.assertFalse(data["compositor_display_frames_changed_proven"])
        self.assertFalse(data["game_reset_authorized"])
        self.assertFalse(data["fps_eligible"])
        self.assertNotIn("20",str(data))  # never leak the raw x86 link UID

    def test_missing_one_launch_assertion_rejected(self):
        m=capture();m["same_launch_checked_by_m"]=False
        self.reject("m_same_launch_assertion_missing",m=m)
    def test_tampered_original_client_log_hash_rejected(self):
        m=capture();m["client_log_sha256"]="a"*64
        self.reject("client_log_hash_drift",m=m)
    def test_tampered_original_host_log_hash_rejected(self):
        m=capture();m["host_log_sha256"]="b"*64
        self.reject("host_log_hash_drift",m=m)
    def test_wrong_or_missing_binary_identity_rejected(self):
        m=capture();m.pop("host_binary_sha256")
        self.reject("digest_host_binary_sha256",m=m)
    def test_wrong_schema_refused(self):
        m=capture();m["schema"]="untrusted"
        self.reject("capture_schema",m=m)
    def test_missing_old_com_proof_refused(self):
        self.reject("real_host_implicit_old_refs",h=HOST.replace(
            "S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES","NO_OLD_REF_PROOF"))
    def test_old_com_ledger_poison_refused(self):
        self.reject("old_original_implicit_refs",h=HOST.replace("state=2","state=3"))
    def test_old_live_backbuffer_refused(self):
        self.reject("old_original_implicit_refs",h=HOST.replace(
            "live_backbuffer=0","live_backbuffer=1"))
    def test_old_live_depth_refused(self):
        self.reject("old_original_implicit_refs",h=HOST.replace(
            "live_depth=0","live_depth=1"))
    def test_missing_owned_release_refused(self):
        self.reject("old_original_implicit_refs",h=HOST.replace(
            "releases=3","releases=2"))
    def test_missing_old_parent_identity_refused(self):
        self.reject("old_original_implicit_refs",h=HOST.replace(
            "original_link_seen=1","original_link_seen=0"))
    def test_host_false_stop_denies(self):
        self.reject("old_epoch_host_stop_pool_s3_preflight",h=HOST.replace(
            "stop=1 pool=1","stop=0 pool=1"))
    def test_host_pool_loan_busy_denies(self):
        self.reject("old_epoch_host_stop_pool_s3_preflight",h=HOST.replace(
            "stop=1 pool=1","stop=1 pool=0"))
    def test_host_s3_busy_denies(self):
        self.reject("old_epoch_host_stop_pool_s3_preflight",h=HOST.replace(
            "preflight=7","preflight=6"))
    def test_oneway_finalizer_rejected_denies(self):
        self.reject("original_host_oneway_finalizer",h=HOST.replace(
            "accepted=1 detached=1","accepted=0 detached=0"))
    def test_host_backend_failed_reset_denies(self):
        self.reject("real_backend_reset_not_s_ok",h=HOST.replace(
            "hresult=0x00000000","hresult=0x8876086C"))
    def test_client_method_mismatch_denies(self):
        self.reject("client_host_reset_method_mismatch",c=CLIENT.replace(
            "method=Reset","method=ResetEx"))
    def test_no_successful_source_ack_branch_denies(self):
        self.reject("client_source_72b_ack_branch",c=CLIENT.replace(
            "M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED","SOURCE_RESET_DENIED"))
    def test_duplicate_host_backend_reset_denied(self):
        self.reject("backend_reset_result_count",h=HOST+HOST.splitlines()[6]+"\n")
    def test_duplicate_72b_source_drain_denied(self):
        self.reject("client_source_72b_ack_branch",c=CLIENT+
            "M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED method=Reset\n")
    def test_reset_without_old_client_present_rejected(self):
        self.reject("client_pre_and_post_reset_swapchain_present_missing",
            c=CLIENT.replace(
            "S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE count=1 original_uid=7 source_scope_closed=1 host_delivered=0\n",""))
    def test_new_implicit_client_link_missing(self):
        self.reject("not_exactly_one_old_and_new_client_implicit_link",
            c=CLIENT.replace(
            "M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=20 source_scope_closed=1 host_delivered=0\n",""))
    def test_stale_client_implicit_handle_uid(self):
        self.reject("new_link_uid_stale_or_reused",c=CLIENT.replace("uid=20","uid=4"))
    def test_old_host_map_wrong_link_uid(self):
        self.reject("old_link_not_matched",h=HOST.replace(
            "preowner_link=1 link_uid=4","preowner_link=1 link_uid=5"))
    def test_post_reset_host_map_wrong_link_uid(self):
        self.reject("new_link_not_matched",h=HOST.replace(
            "preowner_link=0 link_uid=20","preowner_link=0 link_uid=21"))
    def test_new_host_map_unauthenticated(self):
        self.reject("new_link_not_matched",h=HOST.replace(
            "owner_match=1 authenticated=1 phase=BEFORE_PRESENT_ON_ORIGINAL_READER\nM105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=3",
            "owner_match=1 authenticated=0 phase=BEFORE_PRESENT_ON_ORIGINAL_READER\nM105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=3"))
    def test_host_map_observed_before_reset_not_after(self):
        line=HOST.splitlines()[7]+"\n"
        self.reject("real_host_old_new_swapchain_map_missing",
            h=line+HOST.replace(line,""))
    def test_new_original_present_uid_mismatch(self):
        self.reject("no_original_post_reset_client_uid_to_real_host_present_s_ok",
            h=HOST.replace("original_uid=25","original_uid=24"))
    def test_backend_host_present_failed(self):
        self.reject("no_original_post_reset_client_uid_to_real_host_present_s_ok",
            h=HOST.replace("count=3 hr=0","count=3 hr=2289436776"))
    def test_host_reset_order_invalid(self):
        lines=HOST.splitlines(keepends=True)
        lines[3],lines[4]=lines[4],lines[3]
        self.reject("host_same_fifo_preflight_finalizer_backend_order",
                    h="".join(lines))
    def test_client_reset_blocked_in_same_launch(self):
        self.reject("failed_or_mixed_client_reset",
            c=CLIENT+"M105_GAME_CLIENT_RESET_BLOCKED method=Reset reason=unverified-drain\n")
    def test_extra_malformed_client_link_marker_rejected(self):
        self.reject("client_link_malformed_or_duplicate",
                    c=CLIENT+"M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=unparseable\n")
    def test_extra_malformed_host_reset_snapshot_rejected(self):
        self.reject("host_implicit_malformed_or_duplicate",
                    h=HOST+"S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES tampered=1\n")
    def test_extra_malformed_backend_event_rejected(self):
        self.reject("host_backend_malformed_or_duplicate",
                    h=HOST+"event=reset_backend_result api=unknown\n")
    def test_extra_malformed_host_link_map_rejected(self):
        self.reject("host_map_malformed_or_duplicate",
                    h=HOST+"M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=999\n")
    def test_duplicate_host_present_count_different_uid_rejected(self):
        self.reject("host_present_enter_duplicate_count_or_zero",
                    h=HOST+"M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=3 original_uid=99\n")
    def test_duplicate_host_map_count_even_with_bad_link_refused(self):
        self.reject("host_map_duplicate_count_or_zero",
                    h=HOST+HOST.splitlines()[7].replace("link_uid=20","link_uid=21")+"\n")
    def test_duplicate_client_present_count_after_reset_rejected(self):
        self.reject("client_present_duplicate_count_or_zero",
                    c=CLIENT+"S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE count=3 original_uid=29 source_scope_closed=1 host_delivered=0\n")
    def test_no_report_claims_rearming_s1_trace_or_multi_reset_support(self):
        result=a.audit(CLIENT,HOST,capture())
        self.assertFalse(result["host_implicit_trace_new_epoch_rearmed_in_production_proven"])
        self.assertFalse(result["multiple_reset_cycles_supported_by_this_audit"])

    def test_cli_real_file_inputs_produce_redacted_new_report(self):
        import json
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            (p/"client.log").write_text(CLIENT,encoding="utf-8")
            (p/"host.log").write_text(HOST,encoding="utf-8")
            (p/"capture.json").write_text(json.dumps(capture()),encoding="utf-8")
            output=p/"result.json"
            cmd=[sys.executable,str(ROOT/"scripts/s1_m105_p0_reset_epoch_log_join.py"),
                 "--client",str(p/"client.log"),"--host",str(p/"host.log"),
                 "--capture",str(p/"capture.json"),"--out",str(output)]
            run=subprocess.run(cmd,capture_output=True,text=True,timeout=20)
            self.assertEqual(run.returncode,0,run.stderr)
            self.assertIn("SOURCE_LOG_COHERENT_WITH_LIMITS",run.stdout)
            report=json.loads(output.read_text("utf-8"))
            self.assertFalse(report["compositor_display_frames_changed_proven"])
            self.assertNotIn("0x1234",output.read_text("utf-8"))
            self.assertNotIn("original_uid=25",output.read_text("utf-8"))
            self.assertFalse(report["game_reset_authorized"])

    def test_cli_output_never_overwrites_previous_report(self):
        import json
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            p=Path(td)
            (p/"client.log").write_text(CLIENT,encoding="utf-8")
            (p/"host.log").write_text(HOST,encoding="utf-8")
            (p/"capture.json").write_text(json.dumps(capture()),encoding="utf-8")
            output=p/"result.json"
            output.write_text("prior-trusted-receipt",encoding="utf-8")
            run=subprocess.run(
                [sys.executable,str(ROOT/"scripts/s1_m105_p0_reset_epoch_log_join.py"),
                 "--client",str(p/"client.log"),"--host",str(p/"host.log"),
                 "--capture",str(p/"capture.json"),"--out",str(output)],
                capture_output=True,text=True,timeout=20)
            self.assertEqual(run.returncode,2)
            self.assertIn("refuse_overwrite",run.stderr)
            self.assertEqual(output.read_text("utf-8"),"prior-trusted-receipt")

    def test_real_original_m_source_markers_are_not_invented(self):
        refs={
          "scripts/s1_m105_stage_real_host_implicit_reset_trace.py":
              "S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES state=",
          "scripts/m105_p0_stage_original_host_oneway_reset_canary.py":
              "M105_P0_GAME_HOST_RESET_FINALIZER_CANARY",
          "scripts/m105_p0_stage_original_client_swapchain_link_uid.py":
              "M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=",
          "scripts/s1_m105_stage_original_present_uid.py":
              "S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE",
          "scripts/m105_p0_stage_actual_game_host_swap_link.py":
              "M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN",
          "patches/l4d2-bridge.patch":"event=reset_backend_result",
          "scripts/prepare_m105_original_create_device_runtime.py":
              "M105_GAME_CLIENT_RESET_OLD_EPOCH_DRAINED",
        }
        for path,marker in refs.items():
            with self.subTest(path=path):
                self.assertIn(marker,(ROOT/path).read_text("utf-8"))

if __name__=="__main__":
    unittest.main()
