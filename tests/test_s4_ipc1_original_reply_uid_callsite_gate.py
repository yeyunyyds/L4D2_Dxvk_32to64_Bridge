# SPDX-License-Identifier: MIT
import importlib.util,pathlib,sys,tempfile,unittest
p=pathlib.Path(__file__).resolve().parents[1]/"scripts/s4_ipc1_original_reply_uid_callsite_gate.py"
sys.path.insert(0,str(p.parent))
s=importlib.util.spec_from_file_location("s4uid",p)
m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
def scenario(code):
 t=tempfile.TemporaryDirectory();r=pathlib.Path(t.name);(r/"bridge/src/client").mkdir(parents=True)
 (r/"bridge/src/client/device.cpp").write_text(code,encoding="utf8")
 return t,r
class VerifyOriginalWait(unittest.TestCase):
 def test_specific_matching_uid_allowed_as_source_only(self):
  t,r=scenario("auto x=DeviceBridge::waitForCommand(Commands::Bridge_Response, 300, nullptr, true, currentUID);")
  with t:
   x=m.scan(r);self.assertEqual(x["status"],"STATIC_RESPONSE_UID_CALLSITES_VERIFIED_BOOTSTRAP_UNVERIFIED")
   self.assertFalse(x["s2_full_handshake_proven"])
 def test_any_with_verify_uid_true_forbidden(self):
  t,r=scenario("auto x=DeviceBridge::waitForCommand(Commands::Bridge_Any, 300, nullptr, true, currentUID);")
  with t:self.assertEqual(len(m.scan(r)["unsafe_bridge_any"]),1)
 def test_any_with_verify_false_still_untrusted(self):
  t,r=scenario("auto x=DeviceBridge::waitForCommand(Commands::Bridge_Any, 300, nullptr, false, uid);")
  with t:self.assertEqual(m.scan(r)["status"],"STATIC_UID_AUTHENTICATION_REVIEW_REQUIRED")
 def test_dynamic_verify_uid_requires_review(self):
  t,r=scenario("auto x=DeviceBridge::waitForCommand(Commands::Bridge_Response, timeout, nullptr, checkUid, uid);")
  with t:self.assertEqual(len(m.scan(r)["ambiguous_verification"]),1)
 def test_missing_uid_requires_review(self):
  t,r=scenario("auto x=ModuleBridge::waitForCommand(Commands::Bridge_Response, timeout, nullptr, true);")
  with t:self.assertEqual(len(m.scan(r)["ambiguous_verification"]),1)
 def test_multiline_arguments(self):
  t,r=scenario("auto x=DeviceBridge::waitForCommand(\nCommands::Bridge_Response, time(4,5), nullptr, true, uid\n);")
  with t:self.assertEqual(m.scan(r)["callsites"][0]["arg_count"],5)
 def test_unclosed_parenthesis_refused(self):
  t,r=scenario("auto x=DeviceBridge::waitForCommand(Commands::Bridge_Response, 20, nullptr, true, uid;")
  with t:
   with self.assertRaises(ValueError):m.scan(r)
 def test_transport_definition_not_a_callsite(self):
  t,r=scenario("int function;")
  with t:
   (r/"bridge/src/client/device.cpp").write_text("no calls")
   (r/"bridge/src/util").mkdir()
   (r/"bridge/src/util/util_bridgecommand.cpp").write_text("DECL_BRIDGE_FUNC(void, waitForCommand, Commands::Bridge_Any)")
   self.assertEqual(len(m.scan(r)["callsites"]),0)
class NonAuthBridgeAny(unittest.TestCase):
 def test_plain_module_any_receive_is_non_auth_only(self):
  t,r=scenario("auto x=ModuleBridge::waitForCommand(Commands::Bridge_Response, 50, nullptr, true, uid);\n"
   "auto y=ModuleBridge::waitForCommand(Commands::Bridge_Any, 100, nullptr);")
  with t:
   d=m.scan(r)
   self.assertEqual(d["status"],"STATIC_RESPONSE_UID_CALLSITES_VERIFIED_BOOTSTRAP_UNVERIFIED")
   self.assertEqual(len(d["non_authenticated_bootstrap_or_general_waits"]),1)
   self.assertFalse(d["s2_full_handshake_proven"])
 def test_bootstrap_ack_not_uid_authenticated(self):
  t,r=scenario("auto x=ModuleBridge::waitForCommand(Commands::Bridge_Ack, 100);")
  with t:
   d=m.scan(r)
   self.assertEqual(len(d["authenticated_response_wait_callsites"]),0)
   self.assertEqual(d["status"],"STATIC_UID_AUTHENTICATION_REVIEW_REQUIRED")
 def test_dynamic_any_with_uid_still_rejected(self):
  t,r=scenario("auto x=ModuleBridge::waitForCommand(Commands::Bridge_Response, 20, nullptr, true, uid);"
   "auto z=DeviceBridge::waitForCommand(Commands::Bridge_Any, 20, nullptr, check, uid);")
  with t:
   d=m.scan(r)
   self.assertEqual(len(d["unsafe_bridge_any"]),1)
   self.assertEqual(d["status"],"STATIC_UID_AUTHENTICATION_REVIEW_REQUIRED")
if __name__=="__main__":unittest.main()
