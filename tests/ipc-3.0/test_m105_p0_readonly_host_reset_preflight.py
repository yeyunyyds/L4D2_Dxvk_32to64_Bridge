# SPDX-License-Identifier: MIT
"""M105 P0 NEW Host preflight integration only, without replaying old native CI.

The stage emits C++ into an exact source-locked C53 working copy. All gates
remain default-OFF; this suite is not a game Reset, frame or speed test.
"""
import ast
import hashlib
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[2]
HEADER=ROOT/"experiments/ipc-3.0/direct-span/m105_original_create_device_host.h"
STAGE=ROOT/"scripts/prepare_m105_original_create_device_runtime.py"
NATIVE=ROOT/"tests/ipc-3.0/direct-span/m105_original_real_dxvk_host_one_shot_reset.inl"


class RealHostResetPreflight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.header=HEADER.read_text(encoding="utf-8")
        cls.stage=STAGE.read_text(encoding="utf-8")
        cls.native=NATIVE.read_text(encoding="utf-8")
        tree=ast.parse(cls.stage)
        nodes=[n for n in ast.walk(tree) if isinstance(n,ast.Assign)
               and len(n.targets)==1 and isinstance(n.targets[0],ast.Name)
               and n.targets[0].id=="drainCase"]
        assert len(nodes)==1, "exactly one original Host 0xfffc staging block"
        cls.staged_reset=ast.literal_eval(nodes[0].value)

    def test_pinned_real_host_owner_not_unchecked_mock(self):
        raw=HEADER.read_bytes().replace(b"\r\n",b"\n")
        blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
        self.assertIn('"m105_original_create_device_host.h":"'+blob+'"',self.stage)
        self.assertEqual(self.header.count("inspectOriginalResetDrain("),1)
        self.assertIn("session_->canRevokeHostRegistrationsAtOriginalReset(true,true)",self.header)
        self.assertIn("s3_->canBeginOriginalHostEpochRevocation()",self.header)
        self.assertIn("loanFence_->snapshot()",self.header)

    def test_readonly_preflight_does_not_mutate_or_send_ack(self):
        candidate=self.header.split("  enum class ResetDrainPreflight :",1)[1].split(
            "  // Runtime integration seam for 0xfffc",1)[0]
        for forbidden in ("closeToNewBorrows(", "tryOneFinalDrain", "revokeOriginalHostRegistrations(",
                          "detachAfterRealDrain(", "makeAcceptAfterVerifiedHostDetach(",
                          "ServerMessage", "->Reset(", "->ResetEx(", "resetAfterRetirement("):
            self.assertNotIn(forbidden,candidate)
        gates=["!installed()","!authenticOriginalQueueHeadOwned",
               "!authenticatedClientPublicationStopped",
               "!originalPoolLoansAllReturned","loanFence_->snapshot()",
               "canRevokeHostRegistrationsAtOriginalReset(true,true)",
               "canBeginOriginalHostEpochRevocation()",
               "return Gate::ReadyForOneWayFinalizer;"]
        offsets=[candidate.index(t) for t in gates]
        self.assertEqual(offsets,sorted(offsets))

    def test_c53_host_stage_has_actual_newlines_and_fail_closed_ack(self):
        code=self.staged_reset
        self.assertIn("\n",code)
        self.assertNotIn("\\n",code)
        self.assertEqual(code.count("m105Owner.inspectOriginalResetDrain("),1)
        self.assertIn("m105StopObserved,m105StopObserved,m105LoansReturned",code)
        self.assertIn("m105Preflight==M105ResetGate::ReadyForOneWayFinalizer",code)
        self.assertIn("m105ResetPositiveGateEnabled=false; // still fail closed",code)
        self.assertIn("m105ResetPositiveGateEnabled && m105StopObserved",code)
        self.assertIn("m105ResetAccepted?S_OK:S_FALSE",code)
        self.assertIn("preflight=",code)
        self.assertNotIn("IDirect3DDevice9::Reset(",code)
        self.assertNotIn("closeToNewBorrows(",code)

    def test_real_dxvk_fixture_keeps_host_subsystem_positive_not_game(self):
        for n in ("UnattributedHead","SourceStopMissing","PoolOrReaderBusy",
                  "ReadyForOneWayFinalizer","MissingSession"):
            self.assertIn("ResetGate::"+n,self.native)
        self.assertIn("source_stop_physically_proven=0",self.native)
        self.assertIn("backend_reset_executed=0",self.native)


if __name__=="__main__":
    unittest.main()
