#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 source-exact current M105 original C53->official DXVK261 V2 classification."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s1_m105_real_dxvk_draw_consumption_source_audit as audit

class RealDxvkConsumptionSource(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.sources=audit.read_exact()

    def changed(self,role,old,new):
        changed=self.sources.copy()
        self.assertIn(old,changed[role])
        changed[role]=changed[role].replace(old,new,1)
        return changed

    def test_current_actual_source_is_exactly_pinned(self):
        self.assertEqual(set(self.sources),set(audit.SOURCES))
        for name,(path,sha) in audit.SOURCES.items():
            raw=(ROOT/path).read_bytes().replace(b"\r\n",b"\n")
            self.assertEqual(audit.blob_sha(raw),sha,name)

    def test_real_host_official261_v2_backend_is_not_internal_draw(self):
        result=audit.audit(self.sources)
        self.assertEqual(result["dxvk261"]["structural_decode_passes"],1)
        self.assertTrue(result["dxvk261"]["public_d3d9_setters_and_drawindexed_reentry"])
        self.assertFalse(result["dxvk261"]["internal_d3d9_draw_body_direct_invocation"])
        self.assertFalse(result["host"]["scalar_host_draw_replay_on_v2_accept"])
        self.assertTrue(result["dxvk261"]["resource_com_query_interface_and_get_device"])
        self.assertFalse(result["proof_limits"]["real_player_session_draw_v2"])
        self.assertFalse(result["proof_limits"]["fps_or_latency_gain"])

    def test_host_decode_replay_reappearance_is_a_source_drift(self):
        changed=self.changed("host_reader",
          "HostDxvkV2::consume(&actualHost,trustedDevice,",
          "HostDxvkV2::debugDecodeAndReplay(&actualHost,trustedDevice,")
        with self.assertRaisesRegex(ValueError,"Host"):
            audit.audit(changed)

    def test_new_dxvk_internal_entry_changes_verdict_failclosed(self):
        changed=self.changed("dxvk_receiver",
          "hr=device->DrawIndexedPrimitive(",
          "hr=C50DrawIndexedPrimitiveUnlocked(")
        with self.assertRaisesRegex(ValueError,"D3D9 DrawIndexedPrimitive"):
            audit.audit(changed)

    def test_extra_dxvk_decode_pass_refused(self):
        changed=self.changed("dxvk_receiver",
          "decodeOnce(borrowed,bytes,*trusted,decoded)",
          "decodeOnce(borrowed,bytes,*trusted,decoded) || "
          "decodeOnce(borrowed,bytes,*trusted,decoded)")
        with self.assertRaisesRegex(ValueError,"structural decode"):
            audit.audit(changed)

    def test_missing_actual_host_receiver_export_refused(self):
        changed=self.changed("host_adapter",
            'GetProcAddress(dxvkModule,"LdbDxvkM105QueryDirectSpanReceiverV2")',
            'GetProcAddress(dxvkModule,"UntrustedReceiver")')
        with self.assertRaisesRegex(ValueError,"same installed"):
            audit.audit(changed)

    def test_missing_dxvk_original_uid_authority_refused(self):
        changed=self.changed("dxvk_receiver",
            "uidAuthority(orderedSource,trusted->firstSequence+i,",
            "trustClientUid(orderedSource,trusted->firstSequence+i,")
        with self.assertRaisesRegex(ValueError,"original UID"):
            audit.audit(changed)

    def test_missing_resource_com_validation_refused(self):
        changed=self.changed("dxvk_receiver",
            "slot.providerRef->QueryInterface(*id,",
            "unsafeCastNoQuery(*id,")
        with self.assertRaisesRegex(ValueError,"QueryInterface"):
            audit.audit(changed)

    def test_postreset_drawmode_rearm_must_be_a_new_source_review(self):
        result=audit.audit(self.sources)
        self.assertTrue(result["routing"]["current_client_source_disarms_v2_on_backend_reset_success"])
        self.assertFalse(result["routing"]["post_reset_automatic_v2_rearm_proven"])
        changed=self.changed("client",
            "s.faulted=false;s.drawMode.store(0,std::memory_order_release);",
            "s.faulted=false;/* deliberate mode persistence */")
        with self.assertRaisesRegex(ValueError,"reset clears"):
            audit.audit(changed)

    def test_mode2_not_a_nonindexed_draw_coverage_claim(self):
        result=audit.audit(self.sources)
        self.assertEqual(result["routing"]["typed_records_per_original_block_in_game_callsite"],1)
        self.assertEqual(result["routing"]["currently_supported_direct_draw_types"],
                         ["DrawIndexedPrimitive"])
        changed=self.changed("wire","DrawIndexed=6","DrawIndexed=6, DrawPrimitive=7")
        with self.assertRaisesRegex(ValueError,"indexed-only"):
            audit.audit(changed)

    def test_refuse_incomplete_source_set(self):
        changed=self.sources.copy()
        changed.pop("host_reader")
        with self.assertRaisesRegex(ValueError,"complete original"):
            audit.audit(changed)

    def test_source_only_cli_outputs_redacted_bounded_contract_no_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"contract.json"
            audit.main(["--out",str(path)])
            result=json.loads(path.read_text("utf-8"))
            self.assertEqual(result["verdict"],
                "SOURCE_PATH_COM_DRAW_REENTRY__NO_ACTUAL_GAME_V2_DRAW_RECEIPT")
            self.assertFalse(result["proof_limits"]["real_display_pixels"])
            with self.assertRaisesRegex(ValueError,"overwrite"):
                audit.main(["--out",str(path)])

if __name__=="__main__":
    unittest.main()
