#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
import copy
import json
from pathlib import Path
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import audit_m78_conf_profile as x
HOST={
 "schema":"ldb.m75.host-route.v1","source":"bounded_session_summary",
 "observer_mode":"summary","session_id":"guid-test-42","host_pid":432,
 "device_id":"777","direct":8,"native_scalar":0,"generic_scalar":0,
 "executed_draws":8,"duplicate_uid_count":0,"different_device_draws":0,
 "reset_count":1,"reset_epochs":[0,1],"reset_overflow":False,
 "first_draw_uid":4,"last_draw_uid":51,
}
PROFILE={
 "schema":"ldb.m78.conf-profile.v1","session_id":"guid-test-42",
 "host_pid":432,"device_id":"777","config_profile":"B",
 "requested_from_bridge_conf":True,"invalid_config":False,
 "c51_direct":True,"c63_upload_v5":True,
 "m74_texture_v4":False,"m75_summary":True
}
def log(h=HOST,p=PROFILE):
 return "M75_ROUTE_SESSION "+json.dumps(h)+"\nM78_PROFILE_SESSION "+json.dumps(p)+"\n"
class M78ConfAudit(unittest.TestCase):
 def test_valid_direct_b_observed(self):
  a=x.inspect(log(),expected="B")
  self.assertTrue(a["direct_mode_confirmed_with_actual_executed_draws"])
  self.assertFalse(a["x86_client_mode_independently_attested"])
  self.assertIsNone(a["speedup_percent"])
 def test_valid_A_scalar(self):
  p=copy.deepcopy(PROFILE);p.update(config_profile="A",c51_direct=False)
  h=copy.deepcopy(HOST);h.update(direct=0,native_scalar=8)
  self.assertFalse(x.inspect(log(h,p),expected="A")["direct_mode_confirmed_with_actual_executed_draws"])
 def test_valid_C_v4(self):
  p=copy.deepcopy(PROFILE);p.update(config_profile="C",m74_texture_v4=True)
  self.assertTrue(x.inspect(log(HOST,p),expected="C")["direct_mode_confirmed_with_actual_executed_draws"])
 def test_wrong_mode_rejected(self):
  with self.assertRaisesRegex(ValueError,"differs"):
   x.inspect(log(),expected="C")
 def test_wrong_actual_route_rejected(self):
  p=copy.deepcopy(PROFILE);p.update(config_profile="A",c51_direct=False)
  with self.assertRaisesRegex(ValueError,"scalar requested"):
   x.inspect(log(HOST,p),expected="A")
 def test_duplicate_profile_rejected(self):
  with self.assertRaisesRegex(ValueError,"exactly one"):
   x.inspect(log()+"M78_PROFILE_SESSION "+json.dumps(PROFILE))
 def test_different_session_rejected(self):
  p=copy.deepcopy(PROFILE);p["session_id"]="other"
  with self.assertRaisesRegex(ValueError,"same process"):
   x.inspect(log(HOST,p))
 def test_no_direct_execution_not_treated_as_verified(self):
  h=copy.deepcopy(HOST);h.update(direct=0,native_scalar=8)
  result=x.inspect(log(h,PROFILE))
  self.assertTrue(result["selected_direct_but_no_eligible_draw_observed"])
  self.assertFalse(result["direct_mode_confirmed_with_actual_executed_draws"])
 def test_invalid_config_disallowed(self):
  p=copy.deepcopy(PROFILE);p["invalid_config"]=True
  with self.assertRaisesRegex(ValueError,"explicit valid"):
   x.inspect(log(HOST,p))
 def test_duplicate_m75_disallowed(self):
  with self.assertRaises(Exception):
   x.inspect(log()+"M75_ROUTE_SESSION "+json.dumps(HOST))
if __name__=="__main__":unittest.main()
