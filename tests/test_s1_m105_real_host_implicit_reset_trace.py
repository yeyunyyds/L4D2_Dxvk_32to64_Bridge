#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 read-only Host actual source hook negative/source-locked tests."""
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s1_m105_stage_real_host_implicit_reset_trace as stage

def original_host():
    return """#include "ipc_full/m105_p0_actual_host_swap_link_audit.h"
#pragma message("S1_M105_P0_REAL_HOST64_PRESENT_UID_AUDIT_COMPILED")
      case IDirect3DDevice9Ex_LinkSwapchain:
      {
        GET_RES(pD3DDevice, gpD3DDevices);
        PULL_HND(pClientSwapchain);
        gSwapchainReferences.adopt(pClientSwapchain, pSwapChain);
          gpD3DSwapChains[pClientSwapchain] = pSwapChain;
        break;
      }
      case IDirect3DDevice9Ex_LinkBackBuffer:
      {
        GET_RES(pD3DDevice, gpD3DDevices);
        gSwapchainReferences.adopt(pSurfaceHandle, pBackbuffer);
          gpD3DResources[pSurfaceHandle] = pBackbuffer;
        break;
      }
      case IDirect3DDevice9Ex_LinkAutoDepthStencil:
      {
        GET_RES(pD3DDevice, gpD3DDevices);
        gSwapchainReferences.adopt(pSurfaceHandle, pDepthStencil);
          gpD3DResources[pSurfaceHandle] = pDepthStencil;
        break;
      }
      case IDirect3DDevice9Ex_QueryInterface:
        break;
      case static_cast<Commands::D3D9Command>(0xfffcu):
      {
        const uint32_t m105ResetSource=rpcHeader.pHandle;
        const bool m105ResetFrame=true;
        const bool m105ResetPositiveGateEnabled=false; // still fail closed
        break;
      }
      case IDirect3DDevice9Ex_Reset:
      {
        const HRESULT hresult = D3D_OK;
        l4d2_color::observe(pD3DDeviceHandle, l4d2_color::State::Reset, 0, currentUID, hresult);
        break;
      }
      case IDirect3DDevice9Ex_ResetEx:
      {
        const HRESULT hresult = D3D_OK;
        l4d2_color::observe(pD3DDeviceHandle, l4d2_color::State::Reset, 1, currentUID, hresult);
        break;
      }
      case IDirect3DDevice9Ex_Present:
        break;
      case IDirect3D9Ex_CreateDeviceEx:
        break;
      case IDirect3DSwapChain9_Destroy:
      {
        const bool ownedReference = gSwapchainReferences.release(pHandle);
        gpD3DSwapChains.erase(pHandle);
        break;
      }
      case IDirect3DSwapChain9_Present:
      {
        const auto hresult = D3D_OK;
#endif
        if(m105PresentSample)Logger::info("M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count="+std::to_string(m105PresentNum)+" hr="+std::to_string(uint32_t(hresult))+" original_uid="+std::to_string(uint32_t(currentUID)));
#endif
        break;
      }
      case IDirect3DSwapChain9_GetFrontBufferData:
        break;
      case IDirect3DSurface9_Destroy:
      {
        const auto& pSurface = (IDirect3DSurface9*) gpD3DResources[pHandle];
        if (!gSwapchainReferences.release(pHandle)) { safeDestroy(pSurface, pHandle); }
        gpD3DResources.erase(pHandle);
        break;
      }
      case IDirect3DSurface9_GetDevice:
        break;
      case Bridge_UnlinkResource:
      {
        GET_HND(pHandle);
        gSwapchainReferences.release(pHandle);
        gpD3DResources.erase(pHandle);
        gResourceInventory.erase(pHandle, true);
        break;
      }
      case Bridge_UnlinkVolumeResource:
        break;
"""

class RealHostImplicitTrace(unittest.TestCase):
    def test_exact_original_host_cases_staged_once_and_guarded(self):
        output=stage.patch(original_host())
        self.assertEqual(output.count("S1_M105_GAME_HOST_IMPLICIT_RESET_OWNED_RELEASES state="),1)
        self.assertEqual(output.count("onRealSurfaceReleased(uint32_t(pHandle)"),2)
        self.assertEqual(output.count("onRealChainReleased(uint32_t(pHandle)"),1)
        self.assertEqual(output.count("onOriginalBackbufferLinked(uint32_t(pD3DDeviceHandle)"),1)
        self.assertEqual(output.count("onOriginalDepthLinked(uint32_t(pD3DDeviceHandle)"),1)
        self.assertEqual(output.count("onOriginalChainLinked(uint32_t(pD3DDeviceHandle)"),1)
        self.assertEqual(output.count("const bool m105ResetPositiveGateEnabled=false;"),1)
        self.assertEqual(output.count("gSwapchainReferences.release(pHandle)"),5)
        # One chain release + two mutually exclusive branches for Surface Destroy
        # + two mutually exclusive branches for Bridge_UnlinkResource.
        self.assertIn("#else\n        gSwapchainReferences.release(pHandle);",output)
        self.assertIn('originalReaderTrace().inspect(m105ResetSource)',output)
        self.assertIn("reset_authorized=0 game_pixels=0",output)
        self.assertIn('S1_M105_P0_REAL_HOST64_IMPLICIT_RESET_TRACE_COMPILED',output)
    def test_true_original_backend_reset_and_resetex_results_only_observed(self):
        output=stage.patch(original_host())
        self.assertEqual(output.count("noteRealBackendResetResult(uint32_t(pD3DDeviceHandle),"),2)
        self.assertEqual(output.count("hresult==D3D_OK"),5)
        self.assertIn("S1_M105_GAME_HOST_RESET_BACKEND_SHADOW api=Reset backend_s_ok=1",output)
        self.assertIn("S1_M105_GAME_HOST_RESET_BACKEND_SHADOW api=ResetEx backend_s_ok=1",output)
        self.assertEqual(output.count("client_ack_proven=0 new_epoch_verified=0"),6)
        self.assertEqual(output.count("S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind="),3)
        self.assertIn("S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind=chain",output)
        self.assertIn("S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind=backbuffer",output)
        self.assertIn("S1_M105_GAME_HOST_POSTBACKEND_IMPLICIT_CANDIDATE kind=depth",output)
        self.assertEqual(output.count("shadowCandidatePoisoned()"),3)
        self.assertNotIn("advanceAfterIndependentlyVerifiedBackendReset(",output)
    def test_shadow_notes_are_only_host_readonly_no_x86_ack(self):
        output=stage.patch(original_host())
        self.assertEqual(output.count("backend_s_ok_seen=1 client_ack_proven=0"),3)
        self.assertIn("new_epoch_verified=0 reset_authorized=0",output)
        self.assertNotIn("advanceAfterIndependentlyVerifiedBackendReset(",output)
        self.assertNotIn("m105ResetPositiveGateEnabled=true",output)
        self.assertEqual(output.count("gpD3DSwapChains[pClientSwapchain] = pSwapChain;"),1)
        self.assertEqual(output.count("gSwapchainReferences.release(pHandle)"),5)
    def test_missing_actual_reset_result_anchor_refused(self):
        altered=original_host().replace(
            "State::Reset, 0, currentUID, hresult);",
            "State::Reset, 0, currentUID, S_OK);")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_missing_actual_resetex_result_anchor_refused(self):
        altered=original_host().replace(
            "State::Reset, 1, currentUID, hresult);",
            "State::Reset, 1, currentUID, S_OK);")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_actual_original_host_postreset_swapchain_present_is_independent_of_endpoint(self):
        output=stage.patch(original_host())
        self.assertIn("S1_M105_GAME_HOST_POSTRESET_REAL_SWAP_PRESENT count=",output)
        self.assertIn("noteRealPostBackendSwapchainPresent(",output)
        self.assertIn("s1PostChainHandle,s1PostMapMatch)",output)
        self.assertIn("s1PostTrace.beginPostBackendSwapchainPresentProbe()",output)
        self.assertIn("s1PostTrace.postBackendSwapchainPresentProbeExhausted()",output)
        self.assertIn("S1_M105_GAME_HOST_POSTRESET_SWAP_PRESENT_PROBE_EXHAUSTED",output)
        self.assertIn("s1PostTrace.postBackendSwapchainPresentAttempts()",output)
        self.assertLess(
            output.index("s1PostTrace.beginPostBackendSwapchainPresentProbe()"),
            output.index("gpD3DSwapChains.find(s1PostChainHandle)"))
        self.assertLess(
            output.index("gpD3DSwapChains.find(s1PostChainHandle)"),
            output.index("noteRealPostBackendSwapchainPresent("))
        self.assertLess(
            output.index("noteRealPostBackendSwapchainPresent("),
            output.index("postBackendSwapchainPresentProbeExhausted()"))
        self.assertEqual(output.count("S1_M105_GAME_HOST_POSTRESET_SWAP_PRESENT_PROBE_EXHAUSTED"),1)
        self.assertIn("gpD3DSwapChains.find(s1PostChainHandle)",output)
        self.assertIn("s1PostActualMap->second==pSwapChain",output)
        self.assertIn("std::to_string(uint32_t(hresult==D3D_OK))",output)
        self.assertIn('" original_uid="+std::to_string(uint32_t(currentUID))',output)
        self.assertIn('" hr="+std::to_string(uint32_t(hresult))',output)
        self.assertIn("client_ack_proven=0 new_epoch_verified=0 game_pixels=0",output)
        self.assertEqual(output.count("M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count="),1)
        self.assertEqual(output.count("S1_M105_GAME_HOST_POSTRESET_REAL_SWAP_PRESENT count="),1)
    def test_absent_real_backend_present_and_map_route_denied(self):
        altered=original_host().replace(
            "M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=",
            "M105_GAME_HOST_PRESENT_RETURN path=DEVICE count=")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_duplicate_original_present_receipt_denied(self):
        altered=original_host().replace(
            'if(m105PresentSample)Logger::info("M105_GAME_HOST_PRESENT_RETURN',
            'if(m105PresentSample)Logger::info("M105_GAME_HOST_PRESENT_RETURN'
            ' path=SWAPCHAIN count="+std::to_string(m105PresentNum)+" hr="+std::to_string(uint32_t(hresult)));'
            '\\n        if(m105PresentSample)Logger::info("M105_GAME_HOST_PRESENT_RETURN')
        with self.assertRaises(ValueError):
            stage.patch(altered)
    def test_total_probe_limit_happens_before_original_host_map_lookup(self):
        output=stage.patch(original_host())
        a=output.index("case IDirect3DSwapChain9_Present:")
        b=output.index("case IDirect3DSwapChain9_GetFrontBufferData:",a)
        original_present=output[a:b]
        self.assertEqual(original_present.count(
            "beginPostBackendSwapchainPresentProbe()"),1)
        self.assertEqual(original_present.count(
            "gpD3DSwapChains.find(s1PostChainHandle)"),1)
        self.assertEqual(original_present.count(
            "postBackendSwapchainPresentProbeExhausted()"),1)
        self.assertLess(original_present.index(
            "beginPostBackendSwapchainPresentProbe()"),
            original_present.index("gpD3DSwapChains.find(s1PostChainHandle)"))
        self.assertIn("client_ack_proven=0 new_epoch_verified=0 game_pixels=0",original_present)
        self.assertNotIn("pSwapChain->Present(",original_present[original_present.index(
            "S1_M105_GAME_HOST_POSTRESET_REAL_SWAP_PRESENT"):])
    def test_original_host_stale_uid_present_anchor_not_accepted(self):
        malformed=original_host().replace(
           '" original_uid="+std::to_string(uint32_t(currentUID))',
           '" old_uid="+std::to_string(uint32_t(currentUID))')
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(malformed)
    def test_terminal_exhaustion_never_labels_pixels_or_epoch_verified(self):
        output=stage.patch(original_host())
        k=output.index("S1_M105_GAME_HOST_POSTRESET_SWAP_PRESENT_PROBE_EXHAUSTED")
        self.assertIn("client_ack_proven=0 new_epoch_verified=0 game_pixels=0",
                      output[k:k+500])
        self.assertEqual(output.count(
            "S1_M105_GAME_HOST_POSTRESET_SWAP_PRESENT_PROBE_EXHAUSTED"),1)
    def test_duplicate_stage_denied(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            stage.patch(stage.patch(original_host()))
    def test_no_actual_owner_adopt_link_ref_denied(self):
        altered=original_host().replace(
            "gpD3DSwapChains[pClientSwapchain] = pSwapChain;",
            "gpD3DSwapChains[pClientSwapchain] = null;")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_no_actual_original_backbuffer_link_denied(self):
        altered=original_host().replace(
            "gpD3DResources[pSurfaceHandle] = pBackbuffer;",
            "gpD3DResources[pSurfaceHandle] = null;")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_no_actual_original_auto_depth_link_denied(self):
        altered=original_host().replace(
            "gpD3DResources[pSurfaceHandle] = pDepthStencil;",
            "gpD3DResources[pSurfaceHandle] = null;")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_no_real_owned_chain_release_denied(self):
        altered=original_host().replace(
            "gpD3DSwapChains.erase(pHandle);",
            "gpD3DSwapChains.clear();")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_missing_real_surface_release_denied(self):
        altered=original_host().replace(
            "if (!gSwapchainReferences.release(pHandle))",
            "if (true)")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_missing_unlink_release_denied(self):
        altered=original_host().replace(
            "gSwapchainReferences.release(pHandle);\n        gpD3DResources.erase(pHandle);",
            "gSwapchainReferences.release(0);\n        gpD3DResources.erase(pHandle);")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_positive_game_reset_gate_cannot_be_rewritten(self):
        altered=original_host().replace(
            "m105ResetPositiveGateEnabled=false",
            "m105ResetPositiveGateEnabled=true")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_original_host_present_stage_receipt_required(self):
        altered=original_host().replace(
            '#pragma message("S1_M105_P0_REAL_HOST64_PRESENT_UID_AUDIT_COMPILED")',
            "// noop")
        with self.assertRaisesRegex(ValueError,"anchor drift"):
            stage.patch(altered)
    def test_source_true_ref_release_with_no_extra_COM_calls(self):
        output=stage.patch(original_host())
        a=original_host()
        # Native Release on real tracked COM class is EXACTLY once per
        # branch. Optional witness only captures original return.
        for original in (
            "gSwapchainReferences.release(pHandle)",
            "gpD3DResources.erase(pHandle)",
            "gpD3DSwapChains.erase(pHandle)",
        ):
            self.assertIn(original,output)
            self.assertIn(original,a)
        self.assertNotIn("->AddRef(",output)
        self.assertNotIn("->GetBackBuffer(",output)
        self.assertNotIn("->Reset(",output)
    def test_no_new_command_uid_send_or_present(self):
        output=stage.patch(original_host())
        for name in ("ClientMessage ","ServerMessage ","new UID","->Present("):
            self.assertNotIn(name,output)
        self.assertIn("no_new_ipc_or_present",Path(stage.__file__).read_text())

if __name__=="__main__":unittest.main()
