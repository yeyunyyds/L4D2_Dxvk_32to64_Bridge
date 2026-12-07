# SPDX-License-Identifier: MIT
import pathlib
import unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
class HostExtension(unittest.TestCase):
    def test_patch_contract(self):
        patch=(ROOT/"patches/l4d2-bridge.patch").read_text(encoding="utf-8")
        api=(ROOT/"plugins/host/host_extension_api.h").read_text(encoding="utf-8").strip().splitlines()
        part=patch.split("diff --git a/bridge/src/server/host_extension_api.h b/bridge/src/server/host_extension_api.h\n",1)[1].split("diff --git ",1)[0]
        self.assertEqual([x[1:] for x in part.splitlines() if x.startswith("+") and not x.startswith("+++")],api)
        self.assertIn('Config::getOption<bool>("server.plugins", false)',patch)
        self.assertEqual(patch.count("+        ldb_host::dispatch(ldb_host::BeforeReset"),2)
        self.assertEqual(patch.count("+        ldb_host::dispatch(ldb_host::AfterReset"),2)
        self.assertIn("server.plugins = False",(ROOT/"config/bridge.conf").read_text())
        self.assertIn("ldb_host::active() && SUCCEEDED(pSwapChain->GetDevice",patch)
        self.assertIn("LDBHostExtensionGetApiV1",patch)
        self.assertIn("Bridge_HostExtensionActivate = 0xff01",patch)
        self.assertIn("Bridge_HostExtensionMessage = 0xff02",patch)
        self.assertIn("LDBHostExtensionOnMessageV1",patch)
        self.assertIn("bytes>ldb_extension::MaxPayload",patch)
        self.assertIn("m_hostExtensionThread!=tid",patch)
        self.assertIn('HostPlugins\\\\LDBHostExtension.dll',patch)
if __name__=="__main__":unittest.main()
