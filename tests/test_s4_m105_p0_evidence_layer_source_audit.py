# SPDX-License-Identifier: MIT
import importlib.util,pathlib,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m105_p0_evidence_layer_source_audit.py"
spec=importlib.util.spec_from_file_location("s4_layer",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def data():
 return {"host_game":"""const bool m105ResetPositiveGateEnabled=false; // still fail closed
 m105StopObserved m105LoansReturned receiveOriginalResetDrain(""",
 "host_positive":"""// TEST-SUPPLIED
 verifyM105HostS3OneShotWithTestSuppliedStop
 host.receiveOriginalResetDrain(
 S3_LIVE_VB_ONE_SHOT_RETIRE_ACK_PASS
 source_stop_physically_proven=0 pool_physically_proven=0
 backend_reset_executed=0 real_game_pixels=0"""}
class SourceLayer(unittest.TestCase):
 def test_current_negatives(self):
  x=m.stage(data())
  self.assertEqual(x["stage"],"SOURCE_LOCKED_DEFAULT_DENY_POSITIVE_SUBSYSTEM_ONLY")
  self.assertFalse(x["host_subsystem_positive_is_physical_client_host_e2e"])
  self.assertFalse(x["backend_reset_game_verified"])
 def test_no_game_gate_closed(self):
  d=data();d["host_game"]=d["host_game"].replace("=false","=true")
  self.assertEqual(m.stage(d)["stage"],"SOURCE_DRIFT_REVIEW_REQUIRED")
 def test_host_positive_not_real_stop(self):
  d=data();d["host_positive"]=d["host_positive"].replace("TEST-SUPPLIED","PHYSICALLY-OBSERVED")
  self.assertEqual(m.stage(d)["stage"],"SOURCE_DRIFT_REVIEW_REQUIRED")
 def test_host_positive_only_not_reset(self):
  d=data();d["host_positive"]=d["host_positive"].replace("backend_reset_executed=0","backend_reset_executed=1")
  self.assertEqual(m.stage(d)["stage"],"SOURCE_DRIFT_REVIEW_REQUIRED")
 def test_host_positive_only_not_pixels(self):
  d=data();d["host_positive"]=d["host_positive"].replace("real_game_pixels=0","real_game_pixels=1")
  self.assertEqual(m.stage(d)["stage"],"SOURCE_DRIFT_REVIEW_REQUIRED")
 def test_host_without_real_device_owner_not_positive(self):
  d=data();d["host_positive"]=d["host_positive"].replace("verifyM105HostS3OneShotWithTestSuppliedStop","syntheticHostOnly")
  self.assertEqual(m.stage(d)["stage"],"SOURCE_DRIFT_REVIEW_REQUIRED")
 def test_only_physical_negative_does_not_promote(self):
  d=data();d["physical_negative"]="this is one real physical negative test"
  self.assertFalse(m.stage(d)["host_subsystem_positive_is_physical_client_host_e2e"])
 def test_stop_pool_missing_host_callsite(self):
  d=data();d["host_game"]=d["host_game"].replace("m105LoansReturned","")
  self.assertEqual(m.stage(d)["stage"],"SOURCE_DRIFT_REVIEW_REQUIRED")
if __name__=="__main__":unittest.main()
