# SPDX-License-Identifier: MIT
"""Actual S1 Host-owned implicit COM release + source-exact M reset canary veto."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_p0_stage_actual_old_implicit_com_reset_veto as gate
from test_m105_p0_compose_implicit_trace_reset_canary import sample

def original():return gate.join.compose(sample())

class OriginalImplicitComVeto(unittest.TestCase):
    def test_staged_real_host_canary_requires_both_com_proofs(self):
        h=gate.patch_host(original())
        case=h[h.index(gate.CASE_START):h.index(gate.CASE_END)]
        self.assertEqual(h.count(gate.PROOF_MARK),1)
        self.assertEqual(case.count("gSwapchainReferences.m105P0OwnedReferences()"),1)
        self.assertEqual(case.count("m105OldImplicitCOMClean;"),1)
        self.assertIn("actualOwnedReleases()",case)
        self.assertIn("originalReaderTrace().inspect(m105ResetSource)",case)
        self.assertIn("const bool m105OldImplicitCOMClean=false;",case)
        self.assertIn("m105OldImplicitCOMClean;",case)
        self.assertIn("#else\n"+gate.join.canary.ORIGINAL+"\n#endif",case)
        self.assertLess(case.index(gate.PROOF_MARK),case.index("m105Owner.receiveOriginalResetDrain("))
        self.assertLess(case.index("m105OldImplicitCOMClean;"),case.index("m105Owner.receiveOriginalResetDrain("))
    def test_staged_real_host_must_keep_default_s_false(self):
        self.assertIn(gate.join.canary.ORIGINAL,gate.patch_host(original()))
        self.assertNotIn("m105ResetPositiveGateEnabled=true",gate.patch_host(original()))
    def test_no_s1_observer_denies_veto_staging(self):
        with self.assertRaises(RuntimeError):
            gate.patch_host(original().replace(gate.S1_ANCHOR,"NO_COM_TRACE"))
    def test_double_staging_denied(self):
        h=gate.patch_host(original())
        with self.assertRaises(RuntimeError):gate.patch_host(h)
    def test_wrong_original_finalizer_predicate_denied(self):
        with self.assertRaises(RuntimeError):
            gate.patch_host(original().replace(gate.LAB_ANCHOR,
                              "m105ResetPositiveGateEnabled=true;"))
    def test_actual_source_com_map_method_is_readonly(self):
        base=gate.audit.added_file(
            gate.audit.PATCH.read_text("utf-8"),
            "bridge/src/server/swapchain_references.h")+"\n"
        staged=gate.patch_map(base)
        self.assertEqual(staged.count(gate.MAP_MARK),1)
        self.assertIn("return m_entries.size();",staged)
        self.assertEqual(staged.count("object->Release();"),base.count("object->Release();"))
        self.assertEqual(staged.count("m_entries.emplace("),base.count("m_entries.emplace("))
        with self.assertRaises(RuntimeError):gate.patch_map(staged)
    def test_s1_snapshot_plus_real_map_both_required_by_same_gate(self):
        s=(gate.SOURCE).read_text()
        for x in ("AllObservedOldReferencesRetired",
                  "actualOwnedRefReleases==actualOriginalLinks",
                  "actualHostOwnedRefMapEntries==0",
                  "oldRefs.metadataOnly",
                  "oldRefs.liveBackbuffer==0",
                  "oldRefs.liveDepth==0"):
            self.assertIn(x,s)
    def test_no_production_game_reset_or_renderer_change(self):
        s=(ROOT/"scripts/m105_p0_stage_original_host_oneway_reset_canary.py").read_text()
        self.assertIn(gate.join.canary.ORIGINAL,s)
        self.assertIn("CANARY_LOG=",s)
        self.assertNotIn("m105P0OwnedReferences()",s)

if __name__=="__main__":
    unittest.main()
