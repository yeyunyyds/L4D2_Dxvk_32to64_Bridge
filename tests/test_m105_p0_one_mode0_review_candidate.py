# SPDX-License-Identifier: MIT
"""Strict source/PE review-only packaging contract; no real game or Dxvk run."""
import json
import pathlib
import sys
import tempfile
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import package_m105_p0_one_mode0_review_candidate as p

def pe(machine,markers=()):
    # Header-only synthetic PE for PACKAGER negative tests.
    # CI also validates actual MSVC linked M105 binaries independently.
    b=bytearray(256)
    b[0:2]=b"MZ"
    b[0x3c:0x40]=(128).to_bytes(4,"little")
    b[128:132]=b"PE\x00\x00"
    b[132:134]=machine.to_bytes(2,"little")
    return bytes(b)+b"".join(markers)

def proofs(data):
    p_client=data["client32"];p_host=data["host64"]
    return {
      "source":{
        "schema":p.SOURCE_SCHEMA,
        "source_game":False,"game_reset_or_resetex_executed":False,
        "game_dwm_display_change_proven":False,
        "original_game_host_reset_default_off":True,
        "experimental_host_compiled_canary_lab_only":True,
        "S1_unverified_new_implicit_epoch_has_no_client_ack":True,
        "M_old_real_com_ref_gate_required":True,
        "S2_client_ready_requires_live_bridge_and_local_implicit":True,
        "original_client32_host64_actual_pes":{
          "real_original_game_client32_d3d9_dll":{"sha256":p.sha(p_client),"machine":"0x14c"},
          "real_original_game_host64_exe":{"sha256":p.sha(p_host),"machine":"0x8664"},
        }
      },
      "ready":{
        "schema":p.CLIENT_SCHEMA,
        "actual_ClientState_rejects_detected_failure_during_commit":True,
        "actual_Reset_and_ResetEx_verify_local_implicit_wrappers":True,
        "M105_compile_guard_only":True,
        "postbuild_client_local_only_no_host_link_receipt":True,
        "original_host_reset_positive_gate_default_off":True,
        "original_game_client_executable_launched":False,
      },
      "veto":{
        "schema":p.VETO_SCHEMA,
        "actual_host_adopted_com_map_refcount_read_only":True,
        "actual_s1_host_owned_release_event_receipts_required":True,
        "zero_live_chain_backbuffer_depth_required":True,
        "original_game_reset_default_off":True,
        "entire_production_game_server_executed":False,
        "original_host_before_sha256":"joint-hash",
      },
      "join":{
        "schema":p.JOIN_SCHEMA,
        "host_sha_after":"joint-hash",
        "original_host_owner_trace_and_reset_canary":True,
        "compile_x64_lab_only":True,"game_run":False
      },
      "hostlink":{
        "schema":p.HOST_LINK_SCHEMA,
        "actual_production_gpD3DSwapChains_assignment":True,
        "mapped_actual_host_swapchain_and_verified_owner_compared":True,
        "actual_game_session_executed":False,
        "host_source_sha_after":"host-link-sha",
      },
      "clientlink":{
        "schema":p.CLIENT_LINK_SCHEMA,
        "actual_original_generic_LinkSwapchain_UID_only":True,
        "original_queues_and_uid_unchanged":True,
        "real_host_gpD3DSwapChains_provenance_source_sha":"host-link-sha",
        "real_game_process_executed":False
      }
    }

class Candidate(unittest.TestCase):
    def setUp(self):
        self.data={
          "client32":pe(0x14c,p.CLIENT_MARKERS),
          "host64":pe(0x8664,p.HOST_MARKERS),
          "host32":pe(0x14c),
          "official261":pe(0x8664,(p.original.EXPORT,b"Direct3DCreate9")),
        }
        self.a=proofs(self.data)
        self.joinraw=(json.dumps(self.a["join"],sort_keys=True)+"\n").encode()
        self.a["veto"]["original_joint_receipt_sha256"]=p.sha(self.joinraw)
        self.join={"parsed":self.a["join"],"raw":self.joinraw}
    def positive(self):
        return p.validate_proof(self.a["source"],self.a["ready"],None,None,
            self.a["veto"],self.join,self.a["hostlink"],self.a["clientlink"],self.data)
    def test_pinned_backend_origin_is_unchanged(self):
        self.assertEqual(p.OFFICIAL261_SOURCE_RUN,"49190113773")
        self.assertEqual(p.OFFICIAL261_COMMIT,"2b1a284f8453baa2bd193709b67e5183074c74ba")
        self.assertEqual(len(p.OFFICIAL261_ARTIFACT_ARCHIVE_SHA256),64)
    def test_correct_machine_and_all_real_markers(self):
        for role,marks in (("client32",p.CLIENT_MARKERS),("host64",p.HOST_MARKERS)):
            p.verify_binary(self.data[role],role,marks)
        p.verify_binary(self.data["official261"],"official261",(p.original.EXPORT,b"Direct3DCreate9"))
        self.assertIsNone(self.positive())
    def test_client_missing_guard_and_wrong_machine_rejected(self):
        with self.assertRaises(ValueError):
            p.verify_binary(self.data["client32"].replace(p.CLIENT_MARKERS[0],b"broken",1),
                            "client32",p.CLIENT_MARKERS)
        with self.assertRaises(ValueError):
            p.verify_binary(pe(0x8664,p.CLIENT_MARKERS),"client32",p.CLIENT_MARKERS)
    def test_host_missing_lab_canary_and_old_com_gate_rejected(self):
        for mark in (p.HOST_MARKERS[0],p.HOST_MARKERS[1],p.HOST_MARKERS[4]):
            with self.subTest(mark=mark),self.assertRaises(ValueError):
                p.verify_binary(self.data["host64"].replace(mark,b"missing",1),
                                "host64",p.HOST_MARKERS)
    def test_provenance_must_match_true_original_same_source_pe(self):
        self.a["source"]["original_client32_host64_actual_pes"]["real_original_game_host64_exe"]["sha256"]="0"*64
        with self.assertRaises(ValueError):self.positive()
    def test_reset_cannot_claim_game_or_dwm(self):
        self.a["source"]["game_dwm_display_change_proven"]=True
        with self.assertRaises(ValueError):self.positive()
        self.a["source"]["game_dwm_display_change_proven"]=False
        self.a["ready"]["original_game_client_executable_launched"]=True
        with self.assertRaises(ValueError):self.positive()
    def test_no_fake_cross_source_client_host_link(self):
        self.a["clientlink"]["real_host_gpD3DSwapChains_provenance_source_sha"]="wrong"
        with self.assertRaises(ValueError):self.positive()
    def test_no_fake_host_canary_or_untrusted_veto_receipt(self):
        self.a["veto"]["original_joint_receipt_sha256"]="0"*64
        with self.assertRaises(ValueError):self.positive()
    def test_mode0_default_conf_requires_off_and_exact_draw0(self):
        cfg="client.m105OriginalGameSession = False\nclient.m105OriginalDrawMode = 0\n"
        p.parse_mode0(cfg)
        with self.assertRaises(ValueError):
            p.parse_mode0(cfg.replace("False","True"))
        with self.assertRaises(ValueError):
            p.parse_mode0(cfg.replace(" = 0"," = 1"))
        with self.assertRaises(ValueError):
            p.parse_mode0(cfg+"client.m105OriginalGameSession = False\n")
    def test_candidate_guide_truthful_lab_enable_only_if_optin(self):
        g=p.make_guide().decode()
        self.assertIn("client.m105OriginalGameSession = False",g)
        self.assertIn("contains the compiled M105 one-way Reset canary",g)
        self.assertIn("REVIEW ONLY: do not launch",g)
        self.assertIn("Reset only if original FIFO STOP",g)
        self.assertIn("physical changing displayed pixels",g)
        self.assertNotIn("FPS improved",g)

if __name__=="__main__":
    unittest.main()
