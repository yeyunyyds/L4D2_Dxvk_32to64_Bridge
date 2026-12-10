# SPDX-License-Identifier: MIT
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from apply_ldgf_d3d9_command_trace import (
    HOOKS, GUARD, PATTERN, instrument, remove_instrumentation,
    verify_instrumented, _write_lf, instrument_swapchain,
    remove_swapchain, verify_swapchain,
)


def mock_source():
    methods = []
    for method in HOOKS:
        # The exact pin guard is the only accepted integration point.
        methods.append(
            "template<bool EnableSync>\n"
            "HRESULT Direct3DDevice9Ex_LSS<EnableSync>::{0}(void) try {{\n"
            "{1}"
            "  // mock forwarded D3D9 command\n"
            "}}\n".format(method, GUARD)
        )
    return '#include "host_extension_client.h"\n' + "".join(methods)


def mock_swapchain():
    return ('#include "d3d9_swapchain.h"\\n'
            'void Direct3DSwapChain9_LSS::Present() {\\n'
            '    ClientMessage c(Commands::IDirect3DSwapChain9_Present, getId());\\n'
            '    c.send_data(dwFlags);\\n'
            '    if (c.finish() != Result::Success) { return D3DERR_DEVICELOST; }\\n'
            '}\\n')

class Overlay(unittest.TestCase):
    def test_real_swapchain_publish_uid_is_observed_once_and_reversible(self):
        src = mock_swapchain()
        generated = instrument_swapchain(src)
        verify_swapchain(generated)
        self.assertEqual(instrument_swapchain(generated), generated)
        self.assertEqual(remove_swapchain(generated), src)
        self.assertIn("ldgfWireUid", generated)
        self.assertIn("observePublishedPresent", generated)
        self.assertRaises(ValueError, instrument_swapchain,
                          src.replace("c.finish()", "c.cancel()"))
        self.assertRaises(ValueError, instrument_swapchain, src + src)

    def test_full_application_and_exact_removal_roundtrip(self):
        src = mock_source()
        generated = instrument(src)
        verify_instrumented(generated)
        self.assertNotEqual(generated, src)
        self.assertEqual(instrument(generated), generated)
        self.assertEqual(remove_instrumentation(generated), src)
        for method, (op, _) in HOOKS.items():
            self.assertIn("ldgf_command_trace::Op::" + op, generated)

    def test_refuses_unknown_or_ambiguous_commands(self):
        src = mock_source()
        self.assertRaises(ValueError, instrument, src.replace(
            "Direct3DDevice9Ex_LSS<EnableSync>::DrawIndexedPrimitive(",
            "Direct3DDevice9Ex_LSS<EnableSync>::SomeOtherCommand(", 1,
        ))
        self.assertRaises(ValueError, instrument, src + src)

    def test_refuses_partial_insertion(self):
        added = instrument(mock_source())
        altered = added.replace(
            "  ldgf_d3d9_trace::observe(ldgf_command_trace::Op::End);\n", "", 1
        )
        self.assertRaises(ValueError, instrument, altered)
        self.assertRaises(ValueError, remove_instrumentation, altered)

    def test_write_preserves_lf_on_windows_or_linux(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pinned.cpp"
            sample = "one\\ntwo\\n"
            _write_lf(path, sample)
            self.assertEqual(path.read_bytes(), b"one\\ntwo\\n")

    def test_exact_research_patch_anchors(self):
        # Verify the script does not invent a method absent from the *pinned*
        # LDB-specific patch. No upstream engine implementation is imported.
        patch = (Path(__file__).resolve().parents[1] /
                 "patches/l4d2-bridge.patch").read_text(encoding="utf-8")
        for method in HOOKS:
            marker = "Direct3DDevice9Ex_LSS<EnableSync>::" + method + "("
            self.assertIn(marker, patch, marker)


if __name__ == "__main__":
    unittest.main()
