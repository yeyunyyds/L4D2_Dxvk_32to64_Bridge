# SPDX-License-Identifier: MIT
"""Fail closed on ambiguous/missing real Host SWAPCHAIN link attribution."""
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_p0_actual_host_swap_link_join as audit

STAGE="ORIGINAL_HOST_LINK_MAP_OWNER_AND_PRESENT_RETURN_ATTESTED"
def sample(*,count=1,preowner=1,link=1,mapping=1,chain=1,
           owner_link=1,owner=1,hr=0,session=13,epoch=1,swapchain=23):
    return "\n".join((
       f"M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count={count}",
       f"M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count={count} "
       f"link_seen={link} preowner_link={preowner} link_uid=0 "
       f"map_match={mapping} chain_match={chain} owner_match={owner_link} "
       f"authenticated={int(bool(link and mapping and chain and owner_link))} "
       "phase=BEFORE_PRESENT_ON_ORIGINAL_READER",
       f"S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN count={count} "
       f"authenticated={owner} backbuffer=1 hwnd_alive=1 "
       f"session_tag={session} stream=9 epoch={epoch} swapchain_tag={swapchain} "
       "phase=BEFORE_PRESENT_ON_BACKEND",
       f"M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count={count} hr={hr}"
    ))

class LinkToOwnerToPresentWitness(unittest.TestCase):
    def check(self,log,stage):
        result=audit.inspect(log)
        self.assertEqual(len(result["records"]),1,result)
        self.assertEqual(result["records"][0]["stage"],stage,result)
        self.assertFalse(result["physical_windows_compositor_frames_proven"])
        self.assertFalse(result["actual_client32_link_uid_join_proven"])
        self.assertFalse(result["game_freeze_fixed_proven"])
        return result["records"][0]

    def test_true_preowner_link_is_positive_once_authenticated_later(self):
        r=self.check(sample(preowner=1),STAGE)
        self.assertTrue(r["original_production_host_gpD3DSwapChains_link_attested"])
        self.assertEqual(r["link_happened_before_hostowner"],1)
        self.assertEqual(r["original_host_link_uid"],0) # original UID 0 legal
        r=self.check(sample(preowner=0),STAGE)
        self.assertEqual(r["link_happened_before_hostowner"],0)

    def test_distinct_wrong_map_chain_owner_and_unlinked(self):
        for change,expected in (
           (dict(link=0),"ACTUAL_HOST_LINK_NOT_RECORDED"),
           (dict(mapping=0),"ACTUAL_HOST_MAP_CHANGED_SINCE_LINK"),
           (dict(chain=0),"PRESENT_RECEIVER_DIFFERS_FROM_LINKED_CHAIN"),
           (dict(owner_link=0),"NOT_AUTHENTICATED_TO_CURRENT_S3_HOSTOWNER"),
           (dict(owner=0),"NOT_AUTHENTICATED_TO_CURRENT_S3_HOSTOWNER"),
           (dict(session=0),"MISSING_OR_UNATTRIBUTED_HOSTOWNER_SESSION"),
           (dict(epoch=0),"MISSING_OR_UNATTRIBUTED_HOSTOWNER_SESSION"),
           (dict(hr=2289436780),"ACTUAL_HOST_SWAPCHAIN_BACKEND_PRESENT_FAILED"),
        ):
            with self.subTest(change=change):
                self.check(sample(**change),expected)

    def test_refuse_duplicate_reused_session_count(self):
        self.check(sample()+ "\n"+sample(), "AMBIGUOUS_REUSED_HOST_SWAPCHAIN_COUNTER")
        self.check(sample()+ "\n"+sample().splitlines()[2],
             "AMBIGUOUS_REUSED_HOST_SWAPCHAIN_COUNTER")
        self.check(sample()+ "\n"+sample().splitlines()[1],
             "AMBIGUOUS_REUSED_HOST_SWAPCHAIN_COUNTER")

    def test_refuse_missing_or_wrong_order_or_uninstrumented(self):
        logs=sample().splitlines()
        self.check("\n".join(logs[:1]+logs[2:]),
             "NOT_INSTRUMENTED_OR_LINK_WITNESS_ABSENT")
        self.check("\n".join([logs[0],logs[1],logs[3]]),
             "INCOMPLETE_ORIGINAL_HOST_SWAPCHAIN_PRESENT")
        self.check("\n".join([logs[0],logs[2],logs[1],logs[3]]),
             "UNTRUSTED_ORIGINAL_HOST_EVENT_ORDER")
        self.check(sample().replace("phase=BEFORE_PRESENT_ON_BACKEND",
                                    "phase=WRONG"),
             "UNTRUSTED_OR_INCOMPLETE_LINK_OWNER_FIELDS")
        self.check(sample().replace(" map_match=1"," map_invalid=1"),
             "UNTRUSTED_OR_INCOMPLETE_LINK_OWNER_FIELDS")

    def test_device_present_cannot_replace_swapchain_evidence(self):
        only_device=sample().replace("path=SWAPCHAIN","path=DEVICE")
        result=audit.inspect(only_device)
        self.assertEqual(result["records"],[])
        self.assertTrue(result["device9_present_events_ignored"])
        mix=sample()+"\n"+only_device
        r=self.check(mix,STAGE)
        self.assertTrue(r["authenticatedLinkAndPresent"] if
                        "authenticatedLinkAndPresent" in r else
                        r["original_production_host_gpD3DSwapChains_link_attested"])

    def test_no_raw_handle_pid_com_or_cross_process_clocks_in_export(self):
        log=sample()+ "\nsecret=0xDEADBEEF user_process_pid=99999"
        result=audit.inspect(log)
        rendered=str(result)
        self.assertNotIn("0xDEADBEEF",rendered)
        self.assertNotIn("99999",rendered)
        self.assertNotIn("hDeviceWindow",rendered)
        self.assertFalse(result["cross_process_clock_join_attempted"])

if __name__=="__main__":
    unittest.main()
