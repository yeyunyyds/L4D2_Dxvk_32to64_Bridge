# SPDX-License-Identifier: MIT
"""C45 source-preparation positive and fail-closed cases."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "prepare_c45", ROOT / "scripts/prepare_c45_dxvk_scalar.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

MAIN = '#include "d3d9_interface.h"\nDLLEXPORT IDirect3D9* __stdcall Direct3DCreate9(UINT v) {return 0;}\nextern "C" {\n'
DEVICE = '#include "d3d9_device.h"\n    if (riid == __uuidof(IDxvkD3D8Bridge)) {\n'
MESON = "d3d9_src = [\n  'd3d9_main.cpp',\n]\n"
EXPORTS = "LIBRARY D3D9.DLL\nEXPORTS\n  Direct3DCreate9On12Ex @21\n"

class SourcePatchTests(unittest.TestCase):
    def tree(self, temp):
        src = Path(temp) / "src/d3d9"
        src.mkdir(parents=True)
        for name, value in (("d3d9_main.cpp", MAIN),
                            ("d3d9_device.cpp", DEVICE),
                            ("meson.build", MESON),
                            ("d3d9.def", EXPORTS)):
            (src / name).write_text(value, encoding="utf-8")
        return src

    def test_prepare_and_no_double_application(self):
        with tempfile.TemporaryDirectory() as temp:
            src = self.tree(temp)
            module.prepare(Path(temp))
            self.assertIn("LdbDxvkQueryScalarV2",
                          (src / "d3d9_main.cpp").read_text())
            self.assertIn("DeviceMarker", (src / "d3d9_device.cpp").read_text())
            self.assertIn("c45_dxvk_scalar.cpp", (src / "meson.build").read_text())
            self.assertIn("LdbDxvkQueryScalarV2", (src / "d3d9.def").read_text())
            self.assertIn("%08x" % module.fingerprint(),
                          (src / "c45_dxvk_identity.h").read_text())
            with self.assertRaises(ValueError):
                module.prepare(Path(temp))

    def test_refuse_drift_without_partial_writes(self):
        with tempfile.TemporaryDirectory() as temp:
            src = self.tree(temp)
            (src / "d3d9_device.cpp").write_text("unmatched", encoding="utf-8")
            with self.assertRaises(ValueError):
                module.prepare(Path(temp))
            self.assertEqual((src / "d3d9_main.cpp").read_text(), MAIN)
            self.assertFalse((src / "c45_dxvk_scalar.cpp").exists())
            self.assertEqual((src / "d3d9.def").read_text(), EXPORTS)

if __name__ == "__main__":
    unittest.main()
