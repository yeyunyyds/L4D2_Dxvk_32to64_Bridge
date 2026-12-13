# SPDX-License-Identifier: MIT
import importlib.util,pathlib,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_m105_reset_transport_readiness.py"
spec=importlib.util.spec_from_file_location("s4_reset_gate",p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def fixture():
 return {
 "protocol":"OriginalDrainOpcode=0xfffc struct OriginalDrainOffer {}; struct OriginalDrainAccept {};",
 "host":'case static_cast<Commands::D3D9Command>(0xfffcu):\n'
        'receiveOriginalResetDrain(m105ResetOffer,uint32_t(currentUID),m105ResetSource,true,false,false,m105ResetAck);\n'
        'M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN',
 "client":"originalResetMustStop()",
 "s3":"verified_.resetAfterRetirement(identity_,next)"
 }
class ResetGate(unittest.TestCase):
 def test_current_real_source_staged_default_deny(self):
  x=m.classify(fixture())
  self.assertEqual(x["status"],"STAGED_DEFAULT_DENY_NO_GAME_RESET")
  self.assertTrue(x["host_hardcoded_unproven_refusal"])
  self.assertFalse(x["reset_success_in_real_game_proven"])
 def test_no_protocol(self):
  d=fixture();d["protocol"]=""
  self.assertEqual(m.classify(d)["status"],"RESET_PROTOCOL_NOT_PROVEN")
 def test_no_host_case(self):
  d=fixture();d["host"]=""
  self.assertEqual(m.classify(d)["status"],"HOST_OR_OWNER_NOT_PROVEN")
 def test_no_strict_s3(self):
  d=fixture();d["s3"]="verified_.reset(identity_,next)"
  self.assertEqual(m.classify(d)["status"],"HOST_OR_OWNER_NOT_PROVEN")
 def test_partial_client_writer_not_ready(self):
  d=fixture();d["client"]="m105OriginalResetDrainWriteUnderOriginalMutex"
  self.assertFalse(m.classify(d)["real_client_writer_ack_disarm_hook_found"])
 def test_source_only_ready_never_promotes_game(self):
  d=fixture();d["host"]=d["host"].replace("true,false,false","true,originalSourceStop,verifiedPoolCredits")
  d["client"]=" ".join(("m105OriginalResetDrainWriteUnderOriginalMutex",
     "m105OriginalResetDrainAuthenticatedAck","m105OriginalResetDisarmAfterQuiescence"))
  x=m.classify(d)
  self.assertEqual(x["status"],"SOURCE_REVIEW_NEEDED_NOT_RUNTIME_PROOF")
  self.assertFalse(x["frozen_display_fixed"])
  self.assertFalse(x["m106_approved"])
 def test_remove_deny_log_not_auto_promote(self):
  d=fixture();d["host"]=d["host"].replace("M105_GAME_HOST_RESET_DRAIN_DENIED_UNPROVEN","")
  self.assertEqual(m.classify(d)["status"],"STAGED_DEFAULT_DENY_NO_GAME_RESET")
 def test_reset_does_not_explain_early_gap(self):
  self.assertFalse(m.classify(fixture())["pre_reset_9_7s_gap_explained"])
if __name__=="__main__":unittest.main()
