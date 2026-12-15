# SPDX-License-Identifier: MIT
"""Actual production Host C53 source seam after original S1 Present stage.

Unittest reconstructs exact original switch snippets, checks all actual
Host gpD3DSwapChains Link/Destroy/Reset/Present sites (not #119 handler).
The separate CI compiles the FULL prepared original Host64 with the audit on.
"""
import hashlib
import sys
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_p0_stage_actual_game_host_swap_link as m
import s1_m105_stage_original_host_present_owner as s1

def original_host():
    src='''#include "ipc_full/m105_original_create_device_host.h"
      case IDirect3DDevice9Ex_LinkSwapchain:
      {
        GET_RES(pD3DDevice, gpD3DDevices);
        PULL_HND(pClientSwapchain);
        IDirect3DSwapChain9* pSwapChain = nullptr;
        const auto hresult = pD3DDevice->GetSwapChain(0, &pSwapChain);
        if (SUCCEEDED(hresult)) {
          gpD3DSwapChains[pClientSwapchain] = pSwapChain;
        }
        break;
      }
      case IDirect3DDevice9Ex_LinkBackBuffer:
        break;
      case IDirect3DDevice9Ex_Reset:
      {
        GET_RES(pD3DDevice, gpD3DDevices);
        const auto hresult = l4d2_api_wait::backend([&]() { return pD3DDevice->Reset(&PresentationParameters); });
        break;
      }
      case IDirect3DDevice9Ex_ResetEx:
      {
        GET_RES(pD3DDevice, gpD3DDevices);
        const auto hresult = l4d2_api_wait::backend([&]() { return ((IDirect3DDevice9Ex*)pD3DDevice)->ResetEx(&PresentationParameters,nullptr); });
        break;
      }
      case IDirect3DDevice9Ex_Present:
      {
        GET_RES(pD3DDevice, gpD3DDevices);
        static uint64_t m105PresentCount=0;
        const bool m105PresentSample=true;
        const auto hresult = l4d2_api_wait::backend([&]() { return pD3DDevice->Present(pSourceRect, pDestRect, hwnd, pDirtyRegion); });
        break;
      }
      case IDirect3DSwapChain9_Destroy:
      {
        GET_HND(pHandle);
        const auto& pSwapChain = gpD3DSwapChains[pHandle];
        // Actual LDB Host release includes backbuffer child COM ownership.
        const auto backbufferReferences = gSwapchainReferences.releaseChildren(pHandle, [](uint32_t handle) {
          gpD3DResources.erase(handle);
        });
        const bool ownedReference = gSwapchainReferences.release(pHandle);
        if (!ownedReference) { safeDestroy(pSwapChain, pHandle); }
        gpD3DSwapChains.erase(pHandle);
        break;
      }
      case IDirect3DSwapChain9_Present:
      {
        GET_RES(pSwapChain, gpD3DSwapChains);
        static uint64_t m105PresentCount=0;
        const bool m105PresentSample=true;
        const auto hresult = l4d2_api_wait::backend([&]() { return pSwapChain->Present(pSourceRect, pDestRect, hwnd, pDirtyRegion, dwFlags); });
        break;
      }
      case IDirect3DSwapChain9_GetFrontBufferData:
        break;
'''
    return src

class ActualOriginalHostSwapLinkStage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original=s1.patch(original_host())
        cls.observed=m.patch(cls.original)

    def test_actual_gpD3DSwapChains_witness_only_after_real_map_assignment(self):
        src=self.observed
        a=src.index("gpD3DSwapChains[pClientSwapchain] = pSwapChain;")
        b=src.index("ldb_m105_p0_swap_link::originalReaderLinks().record(")
        self.assertLess(a,b)
        self.assertIn("uint32_t(currentUID)",src[b:b+350])
        self.assertIn("pD3DDevice,pSwapChain",src[b:b+350])
        self.assertIn("originalGameOwner<DeviceBridge>().installed()",src[b:b+350])
        self.assertIn("M105_P0_ACTUAL_GAME_HOST_SWAPCHAIN_LINK_AUDIT_COMPILED",src)
        self.assertEqual(src.count("gpD3DSwapChains[pClientSwapchain] = pSwapChain;"),1)

    def test_preowner_link_is_kept_as_untrusted_candidate(self):
        src=self.observed
        self.assertNotIn("if(owner.installed())gpD3DSwapChains",src)
        self.assertIn("originalGameOwner<DeviceBridge>().installed()",src)
        header=(ROOT/"experiments/ipc-3.0/direct-span/m105_p0_actual_host_swap_link_audit.h").read_text()
        self.assertIn("hostOwnerInstalledAtLink",header)
        self.assertIn("result.preOwnerLink=!row.hostOwnerInstalledAtLink",header)
        self.assertIn("row.originalHostDevice==authenticatedHostDevice",header)
        self.assertIn("result.activeMappingMatchesOriginalLink &&",header)
        self.assertIn("result.originalChainMatchesLinkedChain &&",header)
        self.assertIn("result.linkParentIsAuthenticatedOwner;",header)

    def test_actual_swapchain_present_source_order_and_single_backend_call(self):
        src=self.observed
        start=src.index("      case IDirect3DSwapChain9_Present:")
        end=src.index("      case IDirect3DSwapChain9_GetFrontBufferData:")
        section=src[start:end]
        owner=section.index("captureOnOriginalReader<DeviceBridge>()")
        mapped=section.index("m105MappedLink=m105PresentSample ?")
        real=section.index("return pSwapChain->Present(")
        s1owner=section.index("S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN")
        self.assertLess(owner,mapped)
        self.assertLess(mapped,real)
        self.assertLess(real,s1owner)
        self.assertIn("uint32_t(rpcHeader.pHandle),pSwapChain",section)
        self.assertIn("m105PresentClaim.expected,gpD3DSwapChains",section)
        self.assertIn("M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=",section)
        self.assertIn("phase=BEFORE_PRESENT_ON_ORIGINAL_READER",section)
        self.assertEqual(section.count("return pSwapChain->Present("),1)
        self.assertEqual(section.count("l4d2_api_wait::backend([&]() {"),1)
        self.assertNotIn("GetRenderTargetData(",section)
        self.assertNotIn("->GetDevice(",section)
        self.assertNotIn("->AddRef(",section)

    def test_forget_original_destroy_reset_and_overflow(self):
        src=self.observed
        self.assertEqual(src.count("originalReaderLinks().forgetHandle("),1)
        self.assertEqual(src.count("originalReaderLinks().forgetDevice("),2)
        self.assertLess(src.index("originalReaderLinks().forgetHandle("),
                        src.index("safeDestroy(pSwapChain, pHandle);"))
        for label in ("IDirect3DDevice9Ex_Reset:","IDirect3DDevice9Ex_ResetEx:"):
            start=src.index("case "+label)
            end=src.index("case ",start+len(label))
            section=src[start:end]
            self.assertEqual(section.count("originalReaderLinks().forgetDevice("),1)
            self.assertLess(section.index("originalReaderLinks().forgetDevice("),
                            section.index("const auto hresult ="))
        header=(ROOT/"experiments/ipc-3.0/direct-span/m105_p0_actual_host_swap_link_audit.h").read_text()
        self.assertIn("std::array<LinkRecord,128>",header)
        self.assertIn("overflow_=true",header)
        self.assertIn("if(!row.valid)",header)
        self.assertIn("overflow_)return result;",header)

    def test_default_off_and_no_runtime_or_game_claim(self):
        src=self.observed
        self.assertIn("LDB_M105_P0_OWNER_PRESENT_AUDIT",src)
        self.assertIn("LDB_M105_EXPERIMENTAL_QUEUE_HOOK",src)
        self.assertNotIn("m105ResetPositiveGateEnabled=true",src)
        self.assertEqual(src.count("S1_M105_GAME_HOST_PRESENT_OWNER path="),2)
        self.assertEqual(src.count("M105_GAME_HOST_SWAP_LINK path="),1)
        self.assertEqual(src.count("pSwapChain->Present("),1) # same one original real backend Present
        self.assertNotIn("WindowFromPoint(",src)
        self.assertNotIn("GetRenderTargetData(",src)

    def test_source_drift_cannot_silently_instrument_unknown_switch(self):
        samples=(
          self.original.replace(
            "gpD3DSwapChains[pClientSwapchain] = pSwapChain;","gpD3DSwapChains[pClientSwapchain] = other;"),
          self.original.replace(
            "const auto& pSwapChain = gpD3DSwapChains[pHandle];",
            "const auto& pSwapChain = gpD3DSwapChains[changed];"),
          self.original.replace(
            "case IDirect3DSwapChain9_Present:","case IDirect3DSwapChain9_PresentModified:"),
          self.original.replace(
            "case IDirect3DDevice9Ex_ResetEx:","case IDirect3DDevice9Ex_ResetAlternative:"),
          self.original.replace(
            "m105P0OwnerPresent=ldb_m105_p0_owner_present::swapchainOnBackend(",
            "m105P0OwnerPresent=ldb_m105_p0_owner_present::wrongOwner("),
        )
        for sample in samples:
            with self.subTest(sample=hashlib.sha256(sample.encode()).hexdigest()[:10]):
                with self.assertRaises(ValueError):
                    m.patch(sample)
        with self.assertRaises(ValueError):
            m.patch(self.observed)

if __name__=="__main__":
    unittest.main()
