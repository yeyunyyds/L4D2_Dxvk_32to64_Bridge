# SPDX-License-Identifier: MIT
"""Synthetic negative package-contract checks, NOT genuine PE game execution."""
import json
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import package_m105_p0_unified_diagnostic as diag

def pe(machine,payload=b""):
    data=bytearray(512);data[:2]=b"MZ"
    struct.pack_into("<I",data,0x3c,128)
    data[128:132]=b"PE\0\0"
    struct.pack_into("<H",data,132,machine)
    return bytes(data)+payload

class UnifiedM105P0Package(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory();self.addCleanup(tmp.cleanup)
        base=Path(tmp.name)
        self.c=base/"client.dll";self.h=base/"host64.exe"
        self.legacy=base/"host32.exe";self.dxvk=base/"dxvk.dll"
        self.config=base/"bridge.conf";self.hp=base/"host.json"
        self.cp=base/"client.json";self.out=base/"unified.zip"
        self.c.write_bytes(pe(0x014c,b"|".join(diag.CLIENT_MARKERS)))
        self.h.write_bytes(pe(0x8664,b"|".join(diag.HOST_MARKERS)))
        self.legacy.write_bytes(pe(0x014c))
        self.dxvk.write_bytes(pe(0x8664,diag.base.EXPORT+b" Direct3DCreate9"))
        self.config.write_text(
            "client.targetProcess = left4dead2.exe\n"
            "forceX64Server = True\n"
            "client.m105OriginalGameSession = False\n"
            "client.m105OriginalDrawMode = 0\n",encoding="utf-8")
        self.host_record={
          "schema":"ldb.m105.p0.actual-original-host-swap-link-provenance.v1",
          "actual_production_gpD3DSwapChains_assignment":True,
          "actual_production_host_swapchain_present_reader":True,
          "s1_original_present_owner_reader_required":True,
          "mapped_actual_host_swapchain_and_verified_owner_compared":True,
          "reset_and_destroy_invalidate_stale_link":True,
          "read_only_preowner_link_preserved":True,
          "runtime_default_off":True,
          "actual_game_session_executed":False,
          "main_menu_pixels_changed_proven":False,
          "host_source_sha_after":"a"*64,
        }
        self.client_record={
          "schema":"ldb.m105.p0.original-client-implicit-link-uid-joined-v1",
          "actual_original_client_swapchain_constructor":True,
          "actual_original_generic_LinkSwapchain_UID_only":True,
          "link_before_getbackbuffer_required":True,
          "original_link_command_body_unchanged":True,
          "link_source_scope_closed_does_not_claim_host_delivery":True,
          "original_queues_and_uid_unchanged":True,
          "runtime_default_off":True,
          "real_game_process_executed":False,
          "physical_game_pixels_proven":False,
          "real_host_gpD3DSwapChains_provenance_source_sha":"a"*64,
          "original_client_sha_after":"b"*64,
        }
        self.write_reports()

    def write_reports(self):
        self.hp.write_text(json.dumps(self.host_record),encoding="utf-8")
        self.cp.write_text(json.dumps(self.client_record),encoding="utf-8")

    def run_build(self):
        diag.build(self.c,self.h,self.legacy,self.dxvk,self.config,
                   self.out,"1"*40,"native-123",self.hp,self.cp,ROOT/"scripts")

    def test_exact_matched_PE_plus_privacy_readmes_and_source_checksums(self):
        self.run_build()
        with zipfile.ZipFile(self.out) as f:
            names=set(f.namelist())
            self.assertEqual(len(names),len(f.namelist()))
            self.assertEqual(names & set(diag.base.FILES),set(diag.base.FILES))
            self.assertIn("M105-DIAGNOSTIC-INFO.json",names)
            self.assertIn("M105-DIAGNOSTICS/READ-ME.txt",names)
            meta=json.loads(f.read("M105-DIAGNOSTIC-INFO.json"))
            legacy=json.loads(f.read("M105-BUILD-INFO.json"))
            self.assertEqual(meta["schema"],diag.SCHEMA)
            self.assertTrue(meta["actual_original_client32_link_source_compiled"])
            self.assertTrue(meta["actual_original_host64_map_and_present_source_compiled"])
            self.assertFalse(meta["positive_game_reset_enabled"])
            self.assertFalse(meta["game_window_pixels_observed"])
            self.assertFalse(meta["gameplay_compatible_proven"])
            self.assertFalse(meta["compositor_physical_frame_change_proven"])
            self.assertFalse(legacy["default_opt_in_enabled"])
            self.assertFalse(legacy["gameplay_validated"])
            self.assertIn(b"= False",f.read("bin/.l4d2bridge/bridge.conf"))
            self.assertIn(b"= True",f.read("M105-EXPLICIT-OPTIN.bridge.conf"))
            self.assertIn(b"FROZEN",f.read("M105-DIAGNOSTICS/READ-ME.txt"))
            for key,value in meta["auditors_sha256"].items():
                self.assertEqual(diag.sha(f.read(key)),value)
        self.assertFalse(self.out.with_name(self.out.name+".base-temp.zip").exists())

    def test_no_original_client_compiled_link_marker_fail_closed(self):
        self.c.write_bytes(pe(0x014c,b"|".join(diag.CLIENT_MARKERS[1:])))
        with self.assertRaisesRegex(ValueError,"Client32 missing COMPILED"):
            self.run_build()
        self.assertFalse(self.out.exists())

    def test_missing_real_host_present_return_marker_fail_closed(self):
        self.h.write_bytes(pe(0x8664,b"|".join(diag.HOST_MARKERS[:-2]+diag.HOST_MARKERS[-1:])))
        with self.assertRaisesRegex(ValueError,"Host64 missing COMPILED"):
            self.run_build()
        self.assertFalse(self.out.exists())

    def test_wrong_architecture_and_unofficial_dxvk_denied(self):
        self.c.write_bytes(pe(0x8664,b"|".join(diag.CLIENT_MARKERS)))
        with self.assertRaisesRegex(ValueError,"architecture"):self.run_build()
        self.c.write_bytes(pe(0x014c,b"|".join(diag.CLIENT_MARKERS)))
        self.dxvk.write_bytes(pe(0x8664,b"Direct3DCreate9"))
        with self.assertRaisesRegex(ValueError,"export absent"):self.run_build()
        self.assertFalse(self.out.exists())

    def test_cross_stage_source_mismatch_is_terminal(self):
        self.client_record["real_host_gpD3DSwapChains_provenance_source_sha"]="wrong"
        self.write_reports()
        with self.assertRaisesRegex(ValueError,"same fully staged Host"):
            self.run_build()
        self.assertFalse(self.out.exists())

    def test_source_manifest_never_uses_gameplay_as_ci_proof(self):
        self.host_record["actual_game_session_executed"]=True
        self.write_reports()
        with self.assertRaisesRegex(ValueError,"source proof"):self.run_build()
        self.host_record["actual_game_session_executed"]=False
        self.client_record["physical_game_pixels_proven"]=True
        self.write_reports()
        with self.assertRaisesRegex(ValueError,"source proof"):self.run_build()
        self.assertFalse(self.out.exists())

    def test_reset_and_autostart_cannot_be_smuggled_into_package(self):
        self.config.write_text(self.config.read_text().replace(
            "client.m105OriginalGameSession = False",
            "client.m105OriginalGameSession = True"))
        with self.assertRaisesRegex(ValueError,"default game mode"):
            self.run_build()
        self.assertFalse(self.out.exists())

    def test_replacement_of_existing_zip_denied(self):
        self.run_build()
        with self.assertRaisesRegex(ValueError,"refuse replacing"):
            self.run_build()

if __name__=="__main__":
    unittest.main()
