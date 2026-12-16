# SPDX-License-Identifier: MIT
import io
import unittest
import zipfile

from scripts.analyze_m105_index_lock import analyze, CLIENT, HOST

C = """M105_GAME_CLIENT_ORIGINAL_SESSION_ARMED
client.m105OriginalDrawMode = 0
[02:08:41.900] M105_M_CLIENT_INDEX_LOCK_FAIL stage=device-bridge-unhealthy nth=0 hr=0x88760868 offset=0 size=4 buffer_bytes=256 usage=0x00000000 flags=0x00000000 shared_heap=0 mapped_shadow=0 device_bridge_healthy=0
M105_M_INDEX_LOCK_HRESULT hr=0x88760868 offset=0 size=4 flags=0x00000000 desc_size=256 device_bridge_healthy=0
Sending Terminate"""
D = """M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED
M105_M_HOST_DEVICE_FIFO_EXIT_WITNESS done=1 explicit_terminate=1 terminal_wait_result=-1 bridge_running=1 device_healthy=1 before_module_stop=1 no_retry=1
"""
S = "M105_M_HOST_MODULE_STOP_AFTER_DEVICE signal=1 device_loop_returned=1 module_join_not_yet_done=1\n"
M = "M105_M_ORIGINAL_HOST_MODULE_FIFO_EXIT_WITNESS wait_result=2 signal_end=1 module_healthy=1 destroy_received=0 bridge_running=1 no_retry=1\n"


def report(client=C, host=D+S+M, folder="private/", extra=False):
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as z:
        z.writestr("private/"+CLIENT, client)
        z.writestr(folder+HOST, host)
        if extra:
            z.writestr("other/"+CLIENT, client)
    return analyze(data)


class IndexReport(unittest.TestCase):
    def test_matched(self):
        r = report()
        self.assertTrue(r["mode0_observed"] and r["first_lock_fields_match"])
        self.assertEqual(r["client_events"][0]["time"], "02:08:41.900")
        self.assertEqual(r["device_exit"], "explicit_terminate")
        self.assertNotIn("private", str(r))
        self.assertEqual(r["first_fault"], "undetermined")

    def test_signal_race(self):
        for h in (D+M+S, D+S+M):
            self.assertTrue(report(host=h)["module_signal_consistent_with_shutdown"])
        for h in (M+D+S, D+M, D+S+M.replace("signal_end=1", "signal_end=0")):
            self.assertFalse(report(host=h)["module_signal_consistent_with_shutdown"])

    def test_wait_return(self):
        h = D.replace("done=1 explicit_terminate=1 terminal_wait_result=-1",
                      "done=0 explicit_terminate=0 terminal_wait_result=2")
        self.assertEqual(report(host=h)["device_exit"], "device_wait_ended")

    def test_incomplete(self):
        r = report("", M)
        self.assertEqual(r["device_exit"], "unknown")
        self.assertFalse(r["first_lock_fields_match"] or r["mode0_observed"])

    def test_mismatch(self):
        for c in (C.replace("desc_size=256", "desc_size=512"), C.replace("nth=0", "nth=1")):
            self.assertFalse(report(c)["first_lock_fields_match"])
        self.assertFalse(report(C+"\nM105_GAME_CLIENT_DIRECT_DRAW_MODE=2")["mode0_observed"])

    def test_invalid(self):
        with self.assertRaises(ValueError):
            report(C.replace("nth=0", "nth=0 nth=0"))
        with self.assertRaises(ValueError):
            report(folder="other/")
        with self.assertRaises(ValueError):
            report(extra=True)

    def test_fault_order_is_local(self):
        fault = "IPC_FULL_FAULT build=private command=5 uid=23 request_words=128 result=flush\n"
        r = report(fault+C, fault+D+S+M)
        self.assertTrue(r["client_fault_logged_before_lock_failure"])
        self.assertEqual(r["host_events"][0]["uid"], "23")
        self.assertNotIn("private", str(r))
        self.assertFalse(report(C+"\n"+fault)["client_fault_logged_before_lock_failure"])
        self.assertIsNone(report(host=fault+D)["client_fault_logged_before_lock_failure"])

    def test_healthy_device_can_stop_before_module_without_terminate(self):
        h = D.replace("explicit_terminate=1", "explicit_terminate=0")
        r = report(client="", host=h+S+M)
        self.assertEqual(r["device_exit"], "internal_stop_without_terminate")
        self.assertTrue(r["module_signal_consistent_with_shutdown"])
        self.assertEqual(r["first_fault"], "undetermined")
        self.assertFalse(r["client_events"])

    def test_stop_site_preserves_ledger_evidence(self):
        marker = ("M105_M_DEVICE_INTERNAL_STOP site=1888 op=IDirect3DDevice9Ex_CreateTexture "
                  "reason=lifetime uid=123 live=4096 capacity=4096 poisoned=0 last_rejection=no-slot\n")
        h = D.replace("explicit_terminate=1", "explicit_terminate=0")
        row = report(host=marker+h+S+M)["host_events"][0]
        self.assertEqual(row["last_rejection"], "no-slot")
        self.assertEqual(row["live"], row["capacity"])
        with self.assertRaises(ValueError):
            report(host=marker.replace(" uid=123", "")+h)
        marker = "M105_M_DEVICE_INTERNAL_STOP site=512 op=dispatch reason=typed-head\n"
        self.assertEqual(report(host=marker+h)["host_events"][0]["reason"], "typed-head")
