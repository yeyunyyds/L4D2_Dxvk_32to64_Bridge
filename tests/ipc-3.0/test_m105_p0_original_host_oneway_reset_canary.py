# SPDX-License-Identifier: MIT
"""No real game action. Source-only fail-closed controls for 0xfffc canary."""
import importlib.util
from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_p0_stage_original_host_oneway_reset_canary as canary

def source():
    return (
      "// original NVIDIA original production Host source scaffold\n"
      "      case static_cast<Commands::D3D9Command>(0xfffcu):\n"
      "      {\n"
      "        const bool m105StopObserved=m105ActualReader.commands->m105HostSeesOriginalResetStop(...);\n"
      "        const bool m105LoansReturned=m105ActualReader.commands->m105OriginalResetStopAndLoansStable(...);\n"
      "        const auto m105Preflight=m105Owner.inspectOriginalResetDrain(...);\n"
      "        using M105ResetGate=decltype(m105Owner)::ResetDrainPreflight;\n"
      "        const bool m105ResetPositiveGateEnabled=false; // still fail closed\n"
      "        const bool m105ResetAccepted=m105ResetFrame &&\n"
      "          m105ResetPositiveGateEnabled &&\n"
      "          m105Preflight==M105ResetGate::ReadyForOneWayFinalizer &&\n"
      "          m105Owner.receiveOriginalResetDrain(...,\n"
      "              m105ResetPositiveGateEnabled && m105StopObserved,\n"
      "              m105LoansReturned,m105ResetAck);\n"
      "        {\n"
      "          ServerMessage reply(Commands::Bridge_Response,currentUID);\n"
      "          reply.send_data(HRESULT(m105ResetAccepted?S_OK:S_FALSE));\n"
      "          if(m105ResetAccepted)reply.send_data(uint32_t(sizeof(m105ResetAck)),&m105ResetAck);\n"
      "        }\n"
      "        break;\n"
      "      }\n"
      "      case IDirect3D9Ex_CreateDeviceEx:\n"
    )

class HostOneWayResetCanary(unittest.TestCase):
    def test_only_compiler_macro_can_enter_verified_real_finalizer(self):
        s=canary.patch(source())
        self.assertIn("M105_P0_ORIGINAL_HOST64_ONEWAY_RESET_CANARY_COMPILED",s)
        self.assertIn("defined(_WIN64) && defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK)",s)
        self.assertIn("defined("+canary.MACRO+") && "+canary.MACRO,s)
        self.assertIn("m105ResetFrame && m105StopObserved && m105LoansReturned",s)
        self.assertIn("m105Preflight==M105ResetGate::ReadyForOneWayFinalizer",s)
        self.assertIn("#else\n"+canary.ORIGINAL+"\n#endif",s)
        self.assertEqual(s.count("M105_P0_GAME_HOST_RESET_FINALIZER_CANARY"),2)
        self.assertEqual(s.count("m105Owner.receiveOriginalResetDrain("),1)
        self.assertEqual(s.count("m105Owner.inspectOriginalResetDrain("),1)
        self.assertEqual(s.count("m105HostSeesOriginalResetStop("),1)
        self.assertEqual(s.count("m105OriginalResetStopAndLoansStable("),1)
        self.assertEqual(s.count("ServerMessage reply(Commands::Bridge_Response,currentUID)"),1)
        self.assertEqual(s.count("m105ResetAccepted?S_OK:S_FALSE"),1)
        self.assertNotIn("m105ResetPositiveGateEnabled=true",s)
        self.assertEqual(s.count("case IDirect3D9Ex_CreateDeviceEx:"),1)
        self.assertIn("m105Owner.installed()",s)

    def test_wrong_host_dispatch_is_terminal(self):
        for damaged in (
          source().replace("m105HostSeesOriginalResetStop(","fakeSourceStop("),
          source().replace("m105OriginalResetStopAndLoansStable(","fakePool("),
          source().replace("m105Owner.inspectOriginalResetDrain(","fakePreflight("),
          source().replace("m105Owner.receiveOriginalResetDrain(","fakeRetire("),
          source().replace("m105ResetAccepted?S_OK:S_FALSE","S_OK"),
          source().replace("m105ResetPositiveGateEnabled=false; // still fail closed",
                           "m105ResetPositiveGateEnabled=true;"),
          source().replace("      case IDirect3D9Ex_CreateDeviceEx:\n",""),
          source().replace("        const bool m105StopObserved=",
                           "        const bool m105StopObserved=")+"\n"+
                 canary.ORIGINAL,
        ):
            with self.subTest(damaged=damaged[:75]):
                with self.assertRaises((ValueError,RuntimeError)):
                    canary.patch(damaged)

    def test_order_violation_rejected(self):
        original=source()
        split1="m105HostSeesOriginalResetStop("
        split2="m105OriginalResetStopAndLoansStable("
        # Make the pool proof appear before authentic source STOP.
        wrong=original.replace(split1,"TEMP(",1).replace(split2,split1,1).replace("TEMP(",split2,1)
        with self.assertRaisesRegex(ValueError,"ordering"):
            canary.patch(wrong)

    def test_canary_cannot_be_staged_twice(self):
        with self.assertRaisesRegex(ValueError,"already staged"):
            canary.patch(canary.patch(source()))

    def test_no_install_or_default_mutation_in_staging_script(self):
        data=(ROOT/"scripts/m105_p0_stage_original_host_oneway_reset_canary.py").read_text()
        self.assertNotIn("bridge.conf",data)
        self.assertNotIn("os.environ",data)
        self.assertNotIn("gameplay=1",data)
        self.assertIn('"positive_production_game_reset_enabled_by_default":False',data)
        self.assertIn('"experimental_build_artifact_not_created":True',data)
        self.assertIn("source_sha_after",data)
        self.assertIn("host_source_sha_after",data)

if __name__=="__main__":
    unittest.main()
