# SPDX-License-Identifier: MIT
"""Fail-closed S1 single M105 real package overlay tests (synthetic PE only)."""
import json
import struct
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"scripts"))
import package_m105_p0_unified_diagnostic as original
import s1_m105_package_present_uid_overlay as s1

def pe(arch,markers=b""):
    out=bytearray(512)
    out[:2]=b"MZ"
    struct.pack_into("<I",out,0x3c,128)
    out[128:132]=b"PE\0\0"
    struct.pack_into("<H",out,132,arch)
    return bytes(out)+markers

class S1MatchedPackage(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir=Path(temp.name)
        d=self.dir
        self.client=d/"client.dll"
        self.host=d/"host.exe"
        self.legacy=d/"legacy.exe"
        self.dxvk=d/"backend.dll"
        self.conf=d/"bridge.conf"
        self.hostproof=d/"host.json"
        self.clientproof=d/"client.json"
        self.present=d/"present.json"
        self.basezip=d/"base.zip"
        self.out=d/"final.zip"
        self.client.write_bytes(pe(0x014c,b"|".join(original.CLIENT_MARKERS)+b"|" + s1.MARKER_CLIENT))
        self.host.write_bytes(pe(0x8664,b"|".join(original.HOST_MARKERS)+b"|" + s1.MARKER_HOST))
        self.legacy.write_bytes(pe(0x014c))
        self.dxvk.write_bytes(pe(0x8664,original.base.EXPORT+b"|Direct3DCreate9"))
        self.conf.write_text(
            "client.targetProcess = left4dead2.exe\n"
            "forceX64Server = True\n"
            "client.m105OriginalGameSession = False\n"
            "client.m105OriginalDrawMode = 0\n",encoding="utf-8")
        self.host_data={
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
        self.client_data={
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
        self.present_data={
            "schema":s1.SOURCE_SCHEMA,
            "host_before_sha256":"a"*64,
            "host_after_sha256":"c"*64,
            "client_before_sha256":"d"*64,
            "client_after_sha256":"e"*64,
            "true_original_client_message_uid":True,
            "true_original_host_fifo_uid":True,
            "source_command_scope_closed_not_host_delivery":True,
            "host_original_production_swapchain_present":True,
            "same_path_count_uid_host_enter_and_return":True,
            "extra_ipc_commands":0,
            "extra_present_calls":0,
            "extra_com_operations":0,
            "runtime_default_off":True,
            "real_game_process_executed":False,
            "moving_display_pixels_proven":False,
            "game_reset_positive_enabled":False,
        }
        self.hostproof.write_text(json.dumps(self.host_data))
        self.clientproof.write_text(json.dumps(self.client_data))
        self.present.write_text(json.dumps(self.present_data))
        original.build(self.client,self.host,self.legacy,self.dxvk,
            self.conf,self.basezip,"1"*40,"synthetic-only",
            self.hostproof,self.clientproof,ROOT/"scripts")
    def wrap(self):
        return s1.produce(self.basezip,self.out,self.present,ROOT/"scripts")
    def rewrite(self):
        self.present.write_text(json.dumps(self.present_data))
    def test_one_matched_archive_reuses_all_original_m_binaries_and_auditors(self):
        receipt=self.wrap()
        self.assertTrue(receipt["original_m_archive_remains_unchanged"])
        self.assertFalse(receipt["game_window_pixels_proven"])
        with zipfile.ZipFile(self.basezip) as z:
            before={n:z.read(n) for n in z.namelist()}
        with zipfile.ZipFile(self.out) as z:
            after={n:z.read(n) for n in z.namelist()}
        for name,blob in before.items():
            if name!="M105-DIAGNOSTIC-INFO.json":
                self.assertEqual(after[name],blob)
        self.assertEqual(before["bin/dxvk_d3d9.dll"],after["bin/dxvk_d3d9.dll"])
        self.assertEqual(before["bin/.l4d2bridge/L4D2Bridge64.exe"],after["bin/.l4d2bridge/L4D2Bridge64.exe"])
        meta=json.loads(after["M105-DIAGNOSTIC-INFO.json"])
        self.assertTrue(meta["s1_original_swapchain_present_uid_client32_host64_compiled"])
        self.assertFalse(meta["s1_present_uid_compositor_frame_change_proven"])
        self.assertFalse(meta["positive_game_reset_enabled"])
        self.assertIn(s1.NEW_ANALYZER,after)
        for name,sha in meta["auditors_sha256"].items():
            self.assertEqual(s1.digest(after[name]),sha)
        self.assertEqual(len(after),len(set(after)))
    def test_missing_client_uid_literal_refused(self):
        with zipfile.ZipFile(self.basezip) as z:
            members={n:z.read(n) for n in z.namelist()}
        members["bin/dxvk_d3d9.dll"]=members["bin/dxvk_d3d9.dll"].replace(s1.MARKER_CLIENT,b"")
        meta=json.loads(members["M105-DIAGNOSTIC-INFO.json"])
        meta["binary_sha256"]["Client32"]=s1.digest(members["bin/dxvk_d3d9.dll"])
        members["M105-DIAGNOSTIC-INFO.json"]=json.dumps(meta).encode()
        self.basezip.unlink()
        with zipfile.ZipFile(self.basezip,"w") as z:
            for n,v in members.items():z.writestr(n,v)
        with self.assertRaisesRegex(ValueError,"Client Present UID"):self.wrap()
        self.assertFalse(self.out.exists())
    def test_wrong_host_original_uid_literal_refused(self):
        with zipfile.ZipFile(self.basezip) as z:
            members={n:z.read(n) for n in z.namelist()}
        members["bin/.l4d2bridge/L4D2Bridge64.exe"]=members["bin/.l4d2bridge/L4D2Bridge64.exe"].replace(s1.MARKER_HOST,b"")
        meta=json.loads(members["M105-DIAGNOSTIC-INFO.json"])
        meta["binary_sha256"]["Host64"]=s1.digest(members["bin/.l4d2bridge/L4D2Bridge64.exe"])
        members["M105-DIAGNOSTIC-INFO.json"]=json.dumps(meta).encode()
        self.basezip.unlink()
        with zipfile.ZipFile(self.basezip,"w") as z:
            for n,v in members.items():z.writestr(n,v)
        with self.assertRaisesRegex(ValueError,"Host FIFO Present UID"):self.wrap()
    def test_source_receipt_must_join_actual_m_host(self):
        self.present_data["host_before_sha256"]="f"*64;self.rewrite()
        with self.assertRaisesRegex(ValueError,"EXACT SAME prepared M"):self.wrap()
    def test_untrusted_reset_or_runtime_optin_denied(self):
        self.present_data["game_reset_positive_enabled"]=True;self.rewrite()
        with self.assertRaisesRegex(ValueError,"source proof drift"):self.wrap()
        self.present_data["game_reset_positive_enabled"]=False
        self.present_data["runtime_default_off"]=False;self.rewrite()
        with self.assertRaisesRegex(ValueError,"source proof drift"):self.wrap()
    def test_m_present_client_host_binary_digest_tamper_denied(self):
        with zipfile.ZipFile(self.basezip) as z:
            members={n:z.read(n) for n in z.namelist()}
        members["bin/dxvk_d3d9.dll"]+=b"BAD"
        self.basezip.unlink()
        with zipfile.ZipFile(self.basezip,"w") as z:
            for n,v in members.items():z.writestr(n,v)
        with self.assertRaisesRegex(ValueError,"binary hashes"):self.wrap()
    def test_repeat_package_denied(self):
        self.wrap()
        with self.assertRaisesRegex(ValueError,"cannot overwrite"):self.wrap()
    def test_original_analysis_script_integrity_must_remain(self):
        with zipfile.ZipFile(self.basezip) as z:
            members={n:z.read(n) for n in z.namelist()}
        members["M105-DIAGNOSTICS/m105_p0_actual_host_swap_link_join.py"]+=b"\n# TAMPER"
        self.basezip.unlink()
        with zipfile.ZipFile(self.basezip,"w") as z:
            for n,v in members.items():z.writestr(n,v)
        with self.assertRaisesRegex(ValueError,"auditor modified"):self.wrap()
    def test_client_link_source_uid_does_not_imply_host_received(self):
        self.present_data["source_command_scope_closed_not_host_delivery"]=False;self.rewrite()
        with self.assertRaisesRegex(ValueError,"source proof drift"):self.wrap()
    def test_same_input_output_rejected(self):
        with self.assertRaisesRegex(ValueError,"cannot overwrite"):s1.produce(
            self.basezip,self.basezip,self.present,ROOT/"scripts")

if __name__=="__main__":
    unittest.main()
