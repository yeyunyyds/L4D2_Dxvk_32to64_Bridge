# SPDX-License-Identifier: MIT
"""Source-only C32 scoped backend coverage and fail-closed tests."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from prepare_pscs_host_state_backend_probe import METHODS, instrument


def synthetic():
    return "\n".join(
        "const auto hr = pD3DDevice->" + name + "(" + args + ");"
        for name, (_, args) in METHODS.items()
    )


class HostStateProbeTests(unittest.TestCase):
    def test_wrap_exact_nine_calls_preserve_arguments_and_order(self):
        before = synthetic()
        after = instrument(before)
        self.assertEqual(len(METHODS), 9)
        self.assertEqual(after.count("l4d2_api_wait::backend([&]()"), 9)
        self.assertEqual(after.count("return pD3DDevice->"), 9)
        for name, (_, args) in METHODS.items():
            self.assertIn("return pD3DDevice->" + name + "(" + args + ");", after)
            self.assertNotIn("= pD3DDevice->" + name + "(" + args + ");", after)
        self.assertEqual(after.count("; });"), 9)

    def test_duplicate_site_refused(self):
        content = synthetic() + "\n" + "pD3DDevice->SetTexture(IN Stage, IN pTexture);"
        with self.assertRaisesRegex(RuntimeError, "SetTexture"):
            instrument(content)

    def test_missing_site_refused(self):
        with self.assertRaisesRegex(RuntimeError, "SetRenderTarget"):
            instrument(synthetic().replace("SetRenderTarget(", "ChangedTarget("))

    def test_already_wrapped_site_refused(self):
        once = instrument(synthetic())
        with self.assertRaisesRegex(RuntimeError, "already instrumented=True"):
            instrument(once)


if __name__ == "__main__":
    unittest.main()
