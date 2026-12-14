# SPDX-License-Identifier: MIT
"""Synthetic M105 Host preflight parser tests; not a real game/proof of pixels."""
import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
PATH=ROOT/"scripts/analyze_m105_display_freeze.py"
spec=importlib.util.spec_from_file_location("m105_freeze_p0_reset",PATH)
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

CLIENT="client.m105OriginalGameSession = True\nM105_GAME_CLIENT_ORIGINAL_SESSION_ARMED\nM105_GAME_CLIENT_DIRECT_DRAW_MODE=0\n"
HOST="M105_GAME_HOST_ORIGINAL_SESSION_ACCEPTED\n"


def denial(code,stop=1,loans=1):
    return (f"M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN "
            f"loans_returned={loans} stop_observed={stop} preflight={code}\n")


class ResetEvidenceTest(unittest.TestCase):
    def test_all_readonly_reasons_not_an_ack_or_pixels(self):
        names=["MISSING_SESSION","UNATTRIBUTED_HEAD","SOURCE_STOP_MISSING",
               "POOL_OR_READER_BUSY","LOAN_FENCE_BUSY",
               "HOST_ENDPOINT_MISMATCH","VERIFIED_S3_BUSY",
               "READ_ONLY_READY_NO_ACK"]
        host=HOST+"".join(denial(n) for n in range(8))
        row=mod.summarize_session(CLIENT,host,True)
        self.assertEqual(row["host_reset_denied_event_count"],8)
        self.assertEqual([e["preflight_reason"] for e in
                          row["sampled_host_reset_denials"]],names)
        for event in row["sampled_host_reset_denials"]:
            self.assertEqual(event["loans_returned_logged"],1)
            self.assertEqual(event["stop_observed_logged"],1)
            self.assertIs(event["host_reset_ack_proven"],False)
            self.assertIs(event["backend_reset_proven"],False)
            self.assertIs(event["physical_stop_independently_proven"],False)
        self.assertFalse(row["pixels_updated_proven"])
        self.assertFalse(row["frames_per_second_proven"])

    def test_old_and_unknown_logs_never_create_positive_evidence(self):
        host=HOST+"M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN loans_returned=0 stop_observed=0\n"
        host+=denial(999,0,1)
        row=mod.summarize_session(CLIENT,host)
        self.assertEqual(row["host_reset_denied_event_count"],2)
        a,b=row["sampled_host_reset_denials"]
        self.assertIsNone(a["preflight_code"])
        self.assertEqual(a["preflight_reason"],"UNKNOWN_OR_UNINSTRUMENTED")
        self.assertEqual((b["preflight_code"],b["preflight_reason"]),
                         (999,"UNKNOWN_OR_UNINSTRUMENTED"))
        self.assertEqual((b["stop_observed_logged"],b["loans_returned_logged"]),(0,1))

    def test_samples_are_bounded_and_does_not_change_freeze_decision(self):
        host=HOST+denial(7)*40
        row=mod.summarize_session(CLIENT,host,True)
        self.assertEqual(len(row["sampled_host_reset_denials"]),32)
        self.assertEqual(row["host_reset_denied_event_count"],40)
        self.assertEqual(row["evidence_stage"],
                         "CLIENT_SWAP_PRESENT_NOT_OBSERVED_IN_DIAGNOSTIC_LOG")
        self.assertFalse(row["pixels_updated_proven"])


if __name__=="__main__":
    unittest.main()
