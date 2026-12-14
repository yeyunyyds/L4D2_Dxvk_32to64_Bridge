# SPDX-License-Identifier: MIT
"""Original Client32 implicit SwapChain Link UID source without extra IPC."""
import sys
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import m105_p0_stage_original_client_swapchain_link_uid as c

SOURCE='''#include "util_monitor.h"
    m_children.resize(m_presParam.BackBufferCount);
    {
      ClientMessage c(Commands::IDirect3DDevice9Ex_LinkSwapchain, pDevice->getId());
      c.send_data(getId());
    }
    for (size_t childIdx = 0; childIdx < m_children.size(); ++childIdx) {
      // Original real GetBackBuffer constructor commands remain below.
    }
'''

class SourceLockedOriginalClientLink(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.patched=c.patch(SOURCE)

    def test_true_original_command_and_backbuffer_order(self):
        s=self.patched
        self.assertEqual(s.count("ClientMessage c(Commands::IDirect3DDevice9Ex_LinkSwapchain"),1)
        self.assertEqual(s.count("c.send_data(getId());"),1)
        self.assertEqual(s.count("M105_GAME_CLIENT_SWAP_LINK_SOURCE uid="),1)
        self.assertEqual(s.count("m105OriginalLinkUid=uint32_t(c.get_uid());"),1)
        self.assertLess(s.index("c.send_data(getId());"),
                        s.index("M105_GAME_CLIENT_SWAP_LINK_SOURCE uid="))
        self.assertLess(s.index("M105_GAME_CLIENT_SWAP_LINK_SOURCE uid="),
                        s.index("for (size_t childIdx = 0;"))
        self.assertEqual(s.count("host_delivered=0"),1)
        self.assertEqual(s.count("source_scope_closed=1"),1)

    def test_default_off_same_original_client32_compile_only(self):
        s=self.patched
        self.assertEqual(s.count(c.GUARD),4)
        self.assertIn("M105_P0_ORIGINAL_CLIENT_SWAPCHAIN_LINK_UID_AUDIT_COMPILED",s)
        self.assertIn("defined(REMIX_BRIDGE_CLIENT)",c.GUARD)
        self.assertIn("defined(LDB_M105_P0_OWNER_PRESENT_AUDIT)",c.GUARD)
        self.assertIn("defined(LDB_M105_EXPERIMENTAL_QUEUE_HOOK)",c.GUARD)
        self.assertNotIn("flushCommands",s)
        self.assertNotIn("c.finish(",s)
        self.assertNotIn("getReaderChannel",s)
        self.assertNotIn("IsWindow(",s)
        self.assertNotIn("m105ResetPositiveGateEnabled",s)

    def test_no_unsafe_probe_on_source_drift_duplicate_or_reapplication(self):
        for mutated in (
           SOURCE.replace("Commands::IDirect3DDevice9Ex_LinkSwapchain",
                          "Commands::IDirect3DSwapChain9_Present"),
           SOURCE.replace("c.send_data(getId());","c.send_data(0u);"),
           SOURCE.replace("m_children.resize(m_presParam.BackBufferCount);",
                          "m_children.clear();"),
           SOURCE+SOURCE,
           self.patched,
        ):
            with self.assertRaises(ValueError):
                c.patch(mutated)

    def test_expected_real_upstream_original_constructor_source_lock(self):
        s=(ROOT/"patches/l4d2-bridge.patch").read_text(encoding="utf-8")
        self.assertIn("diff --git a/bridge/src/client/d3d9_swapchain.h",s)
        self.assertIn("DeviceBridge::faultChannel(); return;",s)
        self.assertIn("gpD3DSwapChains", (ROOT/"scripts/m105_p0_stage_actual_game_host_swap_link.py").read_text())
        self.assertNotIn("M105_GAME_CLIENT_SWAP_LINK_SOURCE uid=",s)

if __name__=="__main__":
    unittest.main()
