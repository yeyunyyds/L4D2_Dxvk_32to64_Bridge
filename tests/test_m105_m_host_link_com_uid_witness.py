#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Original Host64 three actual COM pointer map and UID staging negatives."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_m_stage_actual_host64_link_com_uid_witness as stage

def fixture():
    return (
      "M105_M_GAME_HOST_NEXT_ORIGINAL_FFFD_PREFLIGHT_CANDIDATE_ONLY\n"
      "m105Owner.m105InspectOriginalNextOffer(\n"
      "m105OriginalHostObserveRealNewImplicitLinks(\n"
      "m105ResetPositiveGateEnabled=false; // still fail closed\n"
      "          (void)s1_m105_actual_implicit::originalReaderTrace().onOriginalChainLinked(uint32_t(pD3DDeviceHandle),uint32_t(pClientSwapchain));\n"
      "          (void)s1_m105_actual_implicit::originalReaderTrace().onOriginalBackbufferLinked(uint32_t(pD3DDeviceHandle),uint32_t(pSurfaceHandle));\n"
      "          (void)s1_m105_actual_implicit::originalReaderTrace().onOriginalDepthLinked(uint32_t(pD3DDeviceHandle),uint32_t(pSurfaceHandle));\n"
      "            m105Shadow.shadowCandidateBackbuffers()>=1u;\n"
      "m105Owner.receiveOriginalOffer(\n"
    )

class MActualHostUIDComShadow(unittest.TestCase):
    def test_real_com_map_uid_three_link_cases(self):
        s=stage.patch_host(fixture())
        self.assertEqual(s.count("m105Trace.onOriginalAttestedShadowLink("),3)
        self.assertEqual(s.count("uint32_t(currentUID)};"),3)
        self.assertEqual(s.count("m105MapMatches?reinterpret_cast<uintptr_t>("),3)
        self.assertIn("gpD3DSwapChains.find(pClientSwapchain)",s)
        self.assertEqual(s.count("gpD3DResources.find(pSurfaceHandle)"),2)
        self.assertIn("s1_m105_actual_implicit::Kind::AutoDepth",s)
        self.assertEqual(s.count("postBackendAllThreeLinkComAndUidObservedOnly()"),1)
        self.assertIn("m105Owner.receiveOriginalOffer(",s)
        self.assertNotIn("originalGameCreateAttempted()",s)
    def test_not_reentrant(self):
        with self.assertRaises(ValueError):stage.patch_host(stage.patch_host(fixture()))
    def test_no_unproven_host_new_accept(self):
        s=stage.patch_host(fixture())
        self.assertNotIn("onActualNewS3AndDxvkInstalled(",s)
        self.assertNotIn("receiveOriginalNextOffer(",s)
        self.assertNotIn("OriginalAccept response",s)
    def test_bare_link_not_allowed_for_new_epoch(self):
        s=stage.patch_host(fixture())
        self.assertIn("if(m105Trace.backendResetSuccessObservedOnly())",s)
        self.assertEqual(s.count("}else\n              (void)m105Trace.onOriginal"),3)
    def test_requires_unmodified_client_ordering(self):
        with self.assertRaises(ValueError):
            stage.patch_host(fixture().replace("m105Owner.m105InspectOriginalNextOffer(","fakeSkipUid("))
    def test_requires_one_real_original_chain(self):
        with self.assertRaises(ValueError):
            stage.patch_host(fixture().replace(
              "onOriginalChainLinked(uint32_t(pD3DDeviceHandle),uint32_t(pClientSwapchain))",
              "onOriginalChainLinked(uint32_t(pD3DDeviceHandle),999)"))
    def test_requires_actual_original_backbuffer(self):
        with self.assertRaises(ValueError):
            stage.patch_host(fixture().replace(
              "onOriginalBackbufferLinked(uint32_t(pD3DDeviceHandle),uint32_t(pSurfaceHandle))",
              "onOriginalBackbufferLinked(uint32_t(pD3DDeviceHandle),77)"))
    def test_requires_actual_original_depth(self):
        with self.assertRaises(ValueError):
            stage.patch_host(fixture().replace(
              "onOriginalDepthLinked(uint32_t(pD3DDeviceHandle),uint32_t(pSurfaceHandle))",
              "onOriginalDepthLinked(uint32_t(pD3DDeviceHandle),77)"))
    def test_s1_native_proof_using_real_uid_not_ordinal(self):
        header=(ROOT/"experiments/ipc-3.0/direct-span/s1_m105_real_host_implicit_reset_trace.h").read_text("utf-8")
        self.assertIn("uint32_t originalFifoUid=UINT32_MAX",header)
        self.assertIn("uint32_t last=p.oldDrainUid;",header)
        self.assertIn("c.originalUid>=p.offerUid",header)
        self.assertIn("m.originalFifoUid==c.originalUid",header)
        self.assertIn("postBackendAllThreeLinkComAndUidObservedOnly()",header)
        self.assertNotIn("c.ordinal>=p.offerOrdinal",header)
        self.assertNotIn("p.offerOrdinal<=p.oldDrainOrdinal",header)

if __name__=="__main__":unittest.main()
