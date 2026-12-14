# SPDX-License-Identifier: MIT
"""Original production Host LinkSwapchain mapping provenance; synthetic tests.

No game logs are fabricated into authoritative proof. Both original Host
source patches and observable log parser must fail closed on missing origin.
"""
from pathlib import Path
import json
import sys
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import s1_m105_stage_original_host_present_owner as owner
import s1_m105_stage_original_host_swapchain_link_join as patcher
import s1_m105_p0_link_swapchain_present_join as join

def original_host():
    s='#include "ipc_full/m105_original_create_device_host.h"\n'
    s+='      case IDirect3DDevice9Ex_LinkSwapchain:\n'
    s+='      {\n'+patcher.LINK_OLD+'        break;\n      }\n'
    for method,_,_ in owner.PRESENT:
        s+=('        const auto hresult = l4d2_api_wait::backend([&]() { '
            'return '+method+'; });\n')
    return owner.patch(s)

def event(name,n=1):
    return f"[2026-12-14 06:10:00.000] [info] {name}\n"

def sample(handle=13,chain=101,owner_auth=1,owner_at_link=0,
           mapping=1,live=1,count=1):
    link=event("S1_M105_GAME_HOST_SWAPCHAIN_LINK mapped="+str(mapping)+
        " owner_at_link="+str(owner_at_link)+
        " link_handle_tag="+str(handle)+
        " mapped_chain_tag="+str(chain)+
        " phase=AFTER_ORIGINAL_MAP_INSERT")
    present=(
      event(f"M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count={count}")+
      event(f"S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN count={count} "+
         f"authenticated={owner_auth} backbuffer=1 rt0_is_backbuffer=0 "+
         "hwnd_alive=1 window_client_area=1 session_tag=77 stream=3 epoch=1 "+
         f"swapchain_tag={chain} window_tag=88 "+
         f"link_handle_tag={handle} mapped_chain_tag={chain} "+
         f"map_entry_matches={live} phase=BEFORE_PRESENT_ON_BACKEND")+
      event(f"M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count={count} hr=0")
    )
    return link,present

class OriginalHostLinkMappedPresent(unittest.TestCase):
    def test_production_original_host_link_map_assignment_unchanged(self):
        source=original_host()
        result=patcher.patch(source)
        self.assertEqual(result.count(patcher.LINK_OLD),1)
        self.assertEqual(result.count("gpD3DSwapChains[pClientSwapchain] = pSwapChain;"),1)
        self.assertEqual(result.count("gSwapchainReferences.adopt(pClientSwapchain, pSwapChain);"),1)
        self.assertLess(result.index("gSwapchainReferences.adopt(pClientSwapchain, pSwapChain);"),result.index("gpD3DSwapChains[pClientSwapchain] = pSwapChain;"))
        self.assertEqual(result.count("S1_M105_GAME_HOST_SWAPCHAIN_LINK"),1)
        self.assertIn("pD3DDevice->GetSwapChain(0, &pSwapChain)",result)
        self.assertEqual(result.count("s1OriginalLinkSamples++<128u"),1)
        self.assertIn("gpD3DSwapChains.find(pClientSwapchain)",result)
        self.assertIn("gpD3DSwapChains.find(pSwapChainHandle)",result)
        self.assertIn("s1OriginalMapIt->second==pSwapChain",result)
        self.assertEqual(result.count("map_entry_matches="),1)
        self.assertEqual(result.count("link_handle_tag="),2)
        self.assertEqual(result.count("mapped_chain_tag="),2)
        self.assertEqual(result.count("S1_M105_GAME_HOST_PRESENT_OWNER path=DEVICE"),1)
        self.assertEqual(result.count("S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN"),1)
        self.assertEqual(result.count("pSwapChain->Present("),1)
        self.assertEqual(result.count("pD3DDevice->Present("),1)
        self.assertNotIn("GetRenderTargetData(",result)
        self.assertNotIn("GetFrontBufferData(",result)
        self.assertNotIn("s1LinkPtrRaw",result)
        self.assertNotIn("std::to_string(pClientSwapchain)",result)
        self.assertNotIn("AddRef();",result)

    def test_exact_owner_stage_and_link_anchor_drift_denied(self):
        s=original_host()
        with self.assertRaisesRegex(ValueError,"LinkSwapchain"):
            patcher.patch(s.replace(patcher.LINK_OLD,"// drift",1))
        with self.assertRaisesRegex(ValueError,"duplicate"):
            patcher.patch(patcher.patch(s))
        with self.assertRaisesRegex(ValueError,"owner sample"):
            patcher.patch(s.replace(
                "S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN",
                "S1_LINK_WRONG_OWNER",1))
        with self.assertRaisesRegex(ValueError,"reader identity"):
            patcher.patch(s.replace(
                "captureOnOriginalReader<DeviceBridge>()",
                "unknownReaderClaim()",1))

    def test_real_original_upstream_pinned_link_case_exposed(self):
        # This exact map-write statement is the production NVIDIA original
        # Host source being patched, NOT M's #119 test-only local map.
        f=ROOT/"scripts"/"s1_m105_stage_original_host_swapchain_link_join.py"
        x=f.read_text(encoding="utf-8")
        self.assertIn("gpD3DSwapChains[pClientSwapchain] = pSwapChain;",x)
        self.assertIn('"original_host_map_assignment_unchanged":True',x)
        self.assertIn('"original_game_runtime_enabled_by_default":False',x)
        self.assertIn('"new_backend_d3d9_getters":0',x)
        self.assertIn('"extra_present_calls":0',x)
        self.assertIn('"extra_com_refs":0',x)
        self.assertIn('"real_game_moving_pixels_proven":False',x)

    def test_same_host_link_map_to_auth_swapchain_present_positive_metadata_only(self):
        link,present=sample(owner_at_link=0)
        data=join.audit(link+present)
        self.assertEqual(data["original_host_source_link_rows"],1)
        row=data["present_samples_reported"][0]
        self.assertEqual(row["stage"],
          "ORIGINAL_HOST_LINK_MAP_TO_PRESENT_CHAIN_CORRELATED_METADATA_ONLY")
        self.assertIs(row["link_owner_installed_when_linked"],False)
        self.assertTrue(row["host_owner_present_authenticated"])
        self.assertTrue(row["real_original_map_identity_correlated_as_metadata_only"])
        self.assertFalse(data["compositor_frame_change_proven"])
        self.assertFalse(data["game_main_menu_pixels_changed_proven"])
        txt=json.dumps(data)
        for raw in ("link_handle_tag=13","mapped_chain_tag=101",
                    "window_tag=88","session_tag=77"):
            self.assertNotIn(raw,txt)

    def test_missing_link_old_source_and_owner_missing_unknown(self):
        _,present=sample()
        self.assertEqual(join.audit(present)["present_samples_reported"][0]["stage"],
             "ORIGINAL_LINK_BEFORE_CAPTURE_OR_NOT_OBSERVED")
        old=present.replace(" link_handle_tag=13 mapped_chain_tag=101 map_entry_matches=1","")
        self.assertEqual(join.audit(old)["present_samples_reported"][0]["stage"],
             "S1_LINK_PROVENANCE_INSTRUMENTATION_OFF")
        link,pre=sample(owner_auth=0)
        pre=pre.replace("session_tag=77","session_tag=0").replace(
            "stream=3","stream=0").replace(
            "epoch=1","epoch=0").replace(
            "swapchain_tag=101","swapchain_tag=0").replace(
            "window_tag=88","window_tag=0")
        self.assertEqual(join.audit(link+pre)["present_samples_reported"][0]["stage"],
             "HOST_PRESENT_OWNER_OR_COUNT_UNATTRIBUTED")

    def test_foreign_wrong_handle_and_wrong_chain_fail_closed(self):
        link,p=sample()
        wrong_handle=link.replace("link_handle_tag=13","link_handle_tag=14")
        self.assertEqual(join.audit(wrong_handle+p)["present_samples_reported"][0]["stage"],
              "ORIGINAL_LINK_HANDLE_NOT_OBSERVED")
        bad_chain=link.replace("mapped_chain_tag=101","mapped_chain_tag=999")
        self.assertEqual(join.audit(bad_chain+p)["present_samples_reported"][0]["stage"],
              "ORIGINAL_LINK_COM_CHAIN_IDENTITY_MISMATCH")
        bad_map=p.replace("map_entry_matches=1","map_entry_matches=0")
        self.assertEqual(join.audit(link+bad_map)["present_samples_reported"][0]["stage"],
              "ORIGINAL_PRESENT_HOST_MAP_ENTRY_MISMATCH")
        rejected=link.replace("mapped=1","mapped=0")
        self.assertEqual(join.audit(rejected+p)["present_samples_reported"][0]["stage"],
              "ORIGINAL_SWAPCHAIN_LINK_MAP_REJECTED")

    def test_reused_link_handle_and_reordered_source_events_refuse_positive(self):
        link,p=sample()
        r=join.audit(link+link+p)
        self.assertEqual(r["present_samples_reported"][0]["stage"],
                         "ORIGINAL_SWAPCHAIN_LINK_HANDLE_REUSED_AMBIGUOUS")
        r2=join.audit(p+link)
        self.assertEqual(r2["present_samples_reported"][0]["stage"],
                         "ORIGINAL_LINK_BEFORE_CAPTURE_OR_NOT_OBSERVED")

    def test_original_device_counter_cannot_replace_swapchain_present(self):
        link,p=sample()
        fake=p.replace("path=SWAPCHAIN","path=DEVICE")
        r=join.audit(link+fake)
        self.assertEqual(r["present_swapchain_owner_rows"],0)
        self.assertEqual(r["present_samples_reported"],[])

    def test_broken_link_missing_phases_or_no_raw_claims(self):
        link,p=sample()
        missing=link.replace(" mapped_chain_tag=101","")
        self.assertNotEqual(join.audit(missing+p)["present_samples_reported"][0]["stage"],
            "ORIGINAL_HOST_LINK_MAP_TO_PRESENT_CHAIN_CORRELATED_METADATA_ONLY")
        missing_phase=link.replace("phase=AFTER_ORIGINAL_MAP_INSERT","phase=BEFORE_MAP")
        self.assertNotEqual(join.audit(missing_phase+p)["present_samples_reported"][0]["stage"],
            "ORIGINAL_HOST_LINK_MAP_TO_PRESENT_CHAIN_CORRELATED_METADATA_ONLY")
        self.assertNotIn("link_handle_tag",json.dumps(join.audit(link+p)))
        self.assertNotIn("mapped_chain_tag",json.dumps(join.audit(link+p)))

if __name__=="__main__":
    unittest.main()
