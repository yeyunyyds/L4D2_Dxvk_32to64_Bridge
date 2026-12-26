# SPDX-License-Identifier: MIT
"""Strict original two-process Link UID match without cross-clock math."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_p0_client_host_swapchain_link_uid_join as audit

def host(count=1,uid=31,preowner=1):
    return "\n".join((
       f"M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count={count}",
       f"M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count={count} "
       f"link_seen=1 preowner_link={preowner} link_uid={uid} "
       "map_match=1 chain_match=1 owner_match=1 authenticated=1 "
       "phase=BEFORE_PRESENT_ON_ORIGINAL_READER",
       f"S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN count={count} "
       "authenticated=1 backbuffer=1 session_tag=20 stream=3 epoch=5 "
       "swapchain_tag=27 phase=BEFORE_PRESENT_ON_BACKEND",
       f"M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count={count} hr=0"
    ))
def client(uid=31):
    return (f"M105_GAME_CLIENT_SWAP_LINK_SOURCE uid={uid} "
            "source_scope_closed=1 host_delivered=0")

class OriginalClientHostLinkJoin(unittest.TestCase):
    def test_unique_source_uid_matches_true_host_map_even_preowner(self):
        result=audit.inspect(client(),host())
        self.assertTrue(result["original_client_host_link_uid_matched_for_any_sample"])
        r=result["records"][0]
        self.assertEqual(r["stage"],
            "ONE_ORIGINAL_LINK_UID_MATCHED_WITH_HOST_OWNER_PRESENT")
        self.assertTrue(r["original_host_map_and_same_owner_attested"])
        self.assertTrue(r["original_client32_host64_link_uid_attested"])
        self.assertEqual(r["link_happened_before_hostowner"],1)
        self.assertFalse(result["client_present_uid_correlated"])
        self.assertFalse(result["client_host_same_run_independently_verified"])
        self.assertFalse(result["physical_windows_compositor_frames_proven"])

    def test_link_uid_zero_is_valid_and_will_not_be_invented(self):
        result=audit.inspect(client(0),host(uid=0))
        self.assertTrue(result["original_client_host_link_uid_matched_for_any_sample"])
        self.assertEqual(result["records"][0]["stage"],
            "ONE_ORIGINAL_LINK_UID_MATCHED_WITH_HOST_OWNER_PRESENT")

    def test_missing_wrong_or_duplicate_original_source_rejected(self):
        for log,expected in (
          ("","CLIENT_LINK_SOURCE_LOG_ABSENT"),
          (client(99),"ORIGINAL_CLIENT_HOST_LINK_UID_MISMATCH"),
          (client()+ "\n"+client(),
            "AMBIGUOUS_REUSED_CLIENT_ORIGINAL_LINK_UID"),
          ("M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=31",
            "CLIENT_LINK_INSTRUMENTATION_INCOMPLETE"),
        ):
            with self.subTest(log=log):
                r=audit.inspect(log,host())
                self.assertFalse(
                   r["original_client_host_link_uid_matched_for_any_sample"])
                self.assertEqual(r["records"][0]["stage"],expected)

    def test_host_map_or_owner_failure_blocks_uid_positive(self):
        for old,new in (
          ("map_match=1","map_match=0"),
          ("owner_match=1","owner_match=0"),
          ("chain_match=1","chain_match=0"),
          ("session_tag=20","session_tag=0"),
          ("hr=0","hr=2289436780"),
        ):
            with self.subTest(new=new):
                r=audit.inspect(client(),host().replace(old,new))
                self.assertFalse(r["original_client_host_link_uid_matched_for_any_sample"])
                self.assertEqual(r["records"][0]["stage"],
                    "ORIGINAL_HOST_LINK_OR_OWNER_PROOF_INCOMPLETE")

    def test_device_counter_or_unsynced_clock_not_evidence(self):
        result=audit.inspect(client(),host().replace("path=SWAPCHAIN","path=DEVICE"))
        self.assertFalse(result["original_client_host_link_uid_matched_for_any_sample"])
        self.assertEqual(result["records"],[])
        self.assertFalse(result["cross_process_wall_clock_subtraction_performed"])
        self.assertFalse(result["game_freeze_fixed_proven"])

    def test_no_sensitive_com_hwnd_pids_in_json(self):
        r=audit.inspect(client(),host()+"\nwindow=0xAABBCC pid=123456")
        dump=str(r)
        self.assertNotIn("0xAABBCC",dump)
        self.assertNotIn("123456",dump)
        self.assertFalse(r["raw_x86_swapchain_handle_com_hwnd_logged"])

if __name__=="__main__":
    unittest.main()
