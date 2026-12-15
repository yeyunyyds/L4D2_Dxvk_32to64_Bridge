#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Actual original C53 one-FIFO 0xfffd owned COM root source negatives."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_actual_host_owned_roots_at_original_offer as m

def fixture():
    return (
      '#pragma message("S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED")\n'
      '      case static_cast<Commands::D3D9Command>(0xfffdu):\n'
      '        if(m105Frame && m105Offer.expectedDeviceEpoch>1u) {\n'
      '          const auto& m105Shadow=\n'
      '            s1_m105_actual_implicit::originalReaderTrace();\n'
      '          const bool m105ShadowMetadataValid=\n'
      '            m105Shadow.backendResetSuccessObservedOnly() &&\n'
      '            m105Shadow.postBackendAllThreeLinkComAndUidObservedOnly();\n'
      '          const auto m105NextInspection=\n'
      '            m105Owner.m105InspectOriginalNextOffer(\n'
      '          m105Owner.receiveOriginalOffer(\n'
      '      case static_cast<Commands::D3D9Command>(0xfffcu):\n'
    )
class GenuineOwnedMapAtNextOffer(unittest.TestCase):
    def test_actual_head_and_current_root_map(self):
        s=m.patch_host(fixture())
        self.assertIn("m105Shadow.copyUnverifiedAttestedLinksForSameOriginalOffer(",s)
        self.assertIn("l.originalFifoUid>=uint32_t(currentUID)",s)
        self.assertIn("s1_m105_current_implicit::verify(",s)
        self.assertIn("m105RootLinks,gpD3DSwapChains,gpD3DResources,",s)
        self.assertIn("gSwapchainReferences);",s)
        self.assertIn("m105CurrentThreeOwnedRoots;",s)
        self.assertEqual(s.count("m105Owner.receiveOriginalOffer("),1)
        self.assertEqual(s.count("m105Owner.m105InspectOriginalNextOffer("),1)
        self.assertNotIn("onActualNewS3AndDxvkInstalled(",s)
    def test_failed_root_diagnostic_preserves_original_verdict(self):
        s=m.patch_host(fixture())
        self.assertEqual(s.count("M105_M_GAME_HOST_NEXT_FFFD_ROOT_REJECTION"),1)
        for field in ("snapshot_ready=", "link_uid_order=", "root_result=", "owned_count=", "no_gate_override=1"):
            self.assertIn(field,s)
        self.assertIn("int m105RootVerdict=-1",s)
        self.assertIn("m105RootVerdict=static_cast<int>(m105OwnedResult)",s)
        self.assertIn("if(!m105CurrentThreeOwnedRoots)",s)
        self.assertIn("m105OwnedResult==s1_m105_current_implicit::Result::Matched",s)
        self.assertEqual(s.count("s1_m105_current_implicit::verify("),1)
        self.assertLess(s.index("M105_M_GAME_HOST_NEXT_FFFD_ROOT_REJECTION"),
                        s.index("m105Owner.m105InspectOriginalNextOffer("))
    def test_composes_with_actual_old_ack_uid_chronology(self):
        import m105_m_stage_real_host_old_ack_uid_next_offer_chronology as chronology
        s=chronology.patch_host(m.patch_host(fixture()))
        self.assertEqual(s.count(chronology.MARK),1)
        self.assertIn("l.originalFifoUid<=m105OldGenuineAckUid",s)
        self.assertIn("m105OldGenuineAckUid<uint32_t(currentUID)",s)
        self.assertIn("m105RootLinkUidOrder=m105OriginalLinkUidOrder;",s)
        self.assertIn("std::to_string(uint32_t(m105RootLinkUidOrder))",s)
        self.assertLess(s.index("l.originalFifoUid<=m105OldGenuineAckUid"),
                        s.index("m105RootLinkUidOrder=m105OriginalLinkUidOrder;"))
        self.assertEqual(s.count("s1_m105_current_implicit::verify("),1)
    def test_s1_scope_classifier_rejection_only_and_source_pinned(self):
        import m105_m_stage_real_host_old_ack_uid_next_offer_chronology as chronology
        s=chronology.patch_host(m.patch_host(fixture()))
        self.assertEqual(s.count("s1_m105_root_detail::classify("),1)
        self.assertEqual(s.count("M105_M_GAME_HOST_NEXT_FFFD_ROOT_SCOPE"),1)
        self.assertIn("if(!m105CurrentThreeOwnedRoots) {\n                const auto m105RootDetail",s)
        self.assertLess(s.index("m105RootLinkUidOrder=m105OriginalLinkUidOrder;"),
                        s.index("s1_m105_root_detail::classify("))
        self.assertEqual(s.count("s1_m105_current_implicit::verify("),1)
        for field in ("inventory_complete=", "root_matches=", "current_chain_child_matches=", "current_chain_child_wrong=", "extra_unscoped=", "extra_other_owner="):
            self.assertIn(field,s)
        _,strict=m.owned.original_and_staged()
        pre,after=m.detail.original_and_staged()
        self.assertEqual(pre,strict)
        self.assertEqual(after.count("m105VisitOwnedForRejection("),1)
        self.assertIn("m_entries.size()>256u",after)
    def test_field_child_admission_is_narrow_and_rechecked(self):
        s=m.patch_host(fixture())
        self.assertEqual(s.count("M105_M_GAME_HOST_NEXT_FFFD_CURRENT_CHILD_ADMITTED"),1)
        self.assertIn("m105OwnedResult==s1_m105_current_implicit::Result::UnexpectedOwnedCount",s)
        self.assertIn("singleCurrentChainChild(m105RootDetail,",s)
        self.assertLess(s.index("singleCurrentChainChild(m105RootDetail,"),
                        s.index("m105Owner.m105InspectOriginalNextOffer("))
        h=(m.HEADER.parent/"s1_m105_same_offer_shadow_commit.h").read_text("utf-8")
        self.assertIn("sameChild(child_,currentChild)",h)
        self.assertIn("roots<allowCurrentChainChild>(snapshot",h)
        self.assertIn("roots<allowCurrentChainChild>(now",h)
    def test_no_extra_host_ipc_or_com_mutations(self):
        s=m.patch_host(fixture())
        self.assertNotIn("->AddRef(",s)
        self.assertNotIn("->Release(",s)
        self.assertNotIn("GetDevice(",s)
        self.assertNotIn("SendMessage(",s)
        self.assertNotIn("new_0xfffd_ACK=1",s)
    def test_single_header_included(self):
        s=m.patch_host(fixture())
        self.assertEqual(s.count('include "ipc_full/s1_m105_current_implicit_owned_map_proof.h"'),1)
    def test_requires_exact_original_head(self):
        with self.assertRaises(ValueError):
            m.patch_host(fixture().replace("case static_cast<Commands::D3D9Command>(0xfffdu):","case SyntheticOffer:"))
    def test_requires_old_original_finalizer_after_offer(self):
        with self.assertRaises(ValueError):
            m.patch_host(fixture().replace("case static_cast<Commands::D3D9Command>(0xfffcu):","case SyntheticReset:"))
    def test_requires_original_host_owner_readonly(self):
        with self.assertRaises(ValueError):
            m.patch_host(fixture().replace("m105Owner.m105InspectOriginalNextOffer(","fakeNoHostAdmission("))
    def test_requires_s1_true_three_link_witness(self):
        with self.assertRaises(ValueError):
            m.patch_host(fixture().replace("postBackendAllThreeLinkComAndUidObservedOnly()","pretendShadowReady()"))
    def test_cannot_double_stage(self):
        with self.assertRaises(ValueError):m.patch_host(m.patch_host(fixture()))
    def test_exact_pinned_original_map_accessor_matches_source(self):
        a,b=m.owned.original_and_staged()
        self.assertNotIn("m105OwnsExactRootReference",a)
        self.assertEqual(b.count("m105OwnsExactRootReference"),1)
        self.assertIn("entry->second.owner==0",b)
        self.assertIn("entry->second.object==object",b)
        self.assertEqual(a.count("m105P0OwnedReferences()"),1)
    def test_identity_conversion_is_not_reinterpret_cast(self):
        s=m.HEADER.read_text("utf-8")
        self.assertIn("m105OwnsExactRootReference(l.handle,it->second)",s)
        self.assertNotIn("reinterpret_cast<IUnknown*>",s)
        self.assertIn("owned.m105P0OwnedReferences()!=links.size()",s)
        self.assertIn("MissingOrWrongOwnedReference",s)
    def test_snapshot_origin_is_exact_original_link_metadata(self):
        s=m.prev.s1.SOURCE.read_text("utf-8")
        self.assertIn("copyUnverifiedAttestedLinksForSameOriginalOffer(",s)
        self.assertIn("c.originalUid",s)
        self.assertIn("c.identity",s)
        self.assertIn("postBackendAllThreeLinkComAndUidObservedOnly()",s)

if __name__=="__main__":unittest.main()
