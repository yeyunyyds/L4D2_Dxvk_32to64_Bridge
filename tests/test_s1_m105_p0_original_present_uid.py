# SPDX-License-Identifier: MIT
"""S1 true original C53 SwapChain Present UID read-only source + log adversarial."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
import s1_m105_p0_original_present_uid_join as audit
import s1_m105_stage_original_present_uid as stage

CLIENT_SOURCE='''#include "swapchain_map.h"
  // Send present first
  {
    ClientMessage c(Commands::IDirect3DSwapChain9_Present, getId());
    c.send_data(sizeof(RECT), (void*) pSourceRect);
    c.send_data(sizeof(RECT), (void*) pDestRect);
    c.send_data((uint32_t) hDestWindowOverride);
    c.send_data(sizeof(RGNDATA), (void*) pDirtyRegion);
    c.send_data(dwFlags);
  }

  extern HRESULT syncOnPresent();'''
HOST_SOURCE='''#include "ipc_full/m105_p0_actual_host_swap_link_audit.h"
Logger::info("M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count="+std::to_string(m105PresentNum));
Logger::info("M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count="+std::to_string(m105PresentNum)+" hr="+std::to_string(uint32_t(hresult)));'''
CLIENT_LINK="M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=30 source_scope_closed=1 host_delivered=0"
CLIENT_PRESENT="S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE count=1 original_uid=32 source_scope_closed=1 host_delivered=0"
HOST_ENTER="M105_GAME_HOST_PRESENT_ENTER path=SWAPCHAIN count=1 original_uid=32"
HOST_LINK="M105_GAME_HOST_SWAP_LINK path=SWAPCHAIN count=1 link_seen=1 preowner_link=1 link_uid=30 map_match=1 chain_match=1 owner_match=1 authenticated=1 phase=BEFORE_PRESENT_ON_ORIGINAL_READER"
HOST_OWNER="S1_M105_GAME_HOST_PRESENT_OWNER path=SWAPCHAIN count=1 authenticated=1 session_tag=31 stream=1 epoch=2 swapchain_tag=13 window_tag=5 phase=BEFORE_PRESENT_ON_BACKEND"
HOST_RETURN="M105_GAME_HOST_PRESENT_RETURN path=SWAPCHAIN count=1 hr=0 original_uid=32"

def good():
    return CLIENT_LINK+"\n"+CLIENT_PRESENT, "\n".join((HOST_ENTER,HOST_LINK,HOST_OWNER,HOST_RETURN))

class SourceTests(unittest.TestCase):
    def test_true_client_original_message_intact(self):
        result=stage.patch_client(CLIENT_SOURCE)
        self.assertEqual(result.count('ClientMessage c(Commands::IDirect3DSwapChain9_Present, getId());'),1)
        for line in ("c.send_data(sizeof(RECT), (void*) pSourceRect);",
                     "c.send_data(sizeof(RECT), (void*) pDestRect);",
                     "c.send_data((uint32_t) hDestWindowOverride);",
                     "c.send_data(sizeof(RGNDATA), (void*) pDirtyRegion);",
                     "c.send_data(dwFlags);"):
            self.assertEqual(result.count(line),1)
        self.assertLess(result.index("s1OriginalPresentUid=uint32_t(c.get_uid());"),
                        result.index("c.send_data(sizeof(RECT), (void*) pSourceRect);"))
        self.assertLess(result.index("S1_M105_GAME_CLIENT_SWAP_PRESENT_SOURCE"),
                        result.index("extern HRESULT syncOnPresent();"))
        self.assertIn("source_scope_closed=1 host_delivered=0",result)
    def test_real_host_enter_return_both_same_uid(self):
        result=stage.patch_host(HOST_SOURCE)
        self.assertEqual(result.count("original_uid="),2)
        self.assertEqual(result.count("uint32_t(currentUID)"),2)
        self.assertIn("S1_M105_P0_REAL_HOST64_PRESENT_UID_AUDIT_COMPILED",result)
        self.assertNotIn("pSwapChain->Present",result)
    def test_source_mutation_fails_closed(self):
        with self.assertRaises(ValueError):stage.patch_client(CLIENT_SOURCE.replace("c.send_data(dwFlags);","c.send_data(0);"))
        with self.assertRaises(ValueError):stage.patch_host(HOST_SOURCE.replace("SWAPCHAIN","DEVICE"))
    def test_duplicate_stage_rejected(self):
        with self.assertRaises(ValueError):stage.patch_client(stage.patch_client(CLIENT_SOURCE))
        with self.assertRaises(ValueError):stage.patch_host(stage.patch_host(HOST_SOURCE))

class JoinTests(unittest.TestCase):
    def test_real_source_fifo_uid_with_link(self):
        c,h=good();res=audit.inspect(c,h)
        self.assertTrue(res["matched_original_present_uid_with_production_host_provenance"])
        self.assertEqual(res["records"][0]["stage"],audit.SUCCESS)
        self.assertFalse(res["physical_displayed_pixels_proven"])
        self.assertNotIn("'original_uid':",str(res["records"]))
    def test_host_uid_mismatch(self):
        c,h=good();res=audit.inspect(c,h.replace("hr=0 original_uid=32","hr=0 original_uid=33"))
        self.assertEqual(res["records"][0]["stage"],"HOST_ENTER_RETURN_ORIGINAL_UID_MISMATCH")
    def test_client_missing_or_wrong_uid(self):
        c,h=good();c=c.replace("original_uid=32","original_uid=99")
        self.assertEqual(audit.inspect(c,h)["records"][0]["stage"],"CLIENT_PRESENT_UID_NOT_SAMPLED")
    def test_client_duplicate_uid(self):
        c,h=good();c+="\n"+CLIENT_PRESENT.replace("count=1","count=2")
        self.assertEqual(audit.inspect(c,h)["records"][0]["stage"],"CLIENT_ORIGINAL_PRESENT_UID_DUPLICATE_AMBIGUOUS")
    def test_wrong_source_scope_marker(self):
        c,h=good();c=c.replace(CLIENT_PRESENT,CLIENT_PRESENT.replace("source_scope_closed=1","source_scope_closed=0"))
        self.assertEqual(audit.inspect(c,h)["records"][0]["stage"],"CLIENT_PRESENT_UID_SOURCE_INSTRUMENTATION_MALFORMED")
    def test_duplicate_host_enter(self):
        c,h=good();h=HOST_ENTER+"\n"+h
        self.assertEqual(audit.inspect(c,h)["records"][0]["stage"],"HOST_PRESENT_UID_MISSING_DUPLICATE_OR_MALFORMED")
    def test_backend_fail_not_success(self):
        c,h=good();h=h.replace("hr=0 original_uid=32","hr=2289436776 original_uid=32")
        self.assertEqual(audit.inspect(c,h)["records"][0]["stage"],"HOST_PRESENT_BACKEND_HRESULT_NOT_S_OK")
    def test_untrusted_real_map(self):
        c,h=good();h=h.replace("map_match=1","map_match=0")
        self.assertEqual(audit.inspect(c,h)["records"][0]["stage"],"PRODUCTION_HOST_SWAPCHAIN_MAP_OR_OWNER_NOT_ATTESTED")
    def test_source_link_missing_maintains_partial(self):
        c,h=good();c=c.replace(CLIENT_LINK,"")
        self.assertEqual(audit.inspect(c,h)["records"][0]["stage"],"ORIGINAL_CLIENT_PRESENT_UID_CORRELATED_BUT_LINK_UNPROVEN")
    def test_reused_client_count_not_equated_to_host(self):
        c,h=good();c=c.replace("count=1 original_uid=32","count=600 original_uid=32")
        self.assertTrue(audit.inspect(c,h)["matched_original_present_uid_with_production_host_provenance"])
        self.assertEqual(audit.inspect(c,h)["records"][0]["client_source_sample_count"],600)
    def test_wrong_host_path_never_equated(self):
        c,h=good();h=h.replace("path=SWAPCHAIN","path=DEVICE")
        self.assertFalse(audit.inspect(c,h)["matched_original_present_uid_with_production_host_provenance"])
    def test_no_oversize(self):
        c,h=good()
        with self.assertRaises(ValueError):audit.inspect(c,h+"x"*(audit.LIMIT+1))

if __name__=="__main__":
    unittest.main()
