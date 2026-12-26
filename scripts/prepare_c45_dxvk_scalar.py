#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Prepare C45-only source in a disposable official DXVK v2.6.1 checkout.
This does not build, install or enable a runtime backend.
"""
import argparse
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "experiments/ipc-3.0/dxvk-direct"
SEAMS = (ROOT / "experiments/ipc-3.0/core/stream.h",
         ROOT / "scripts/prepare_pscs_native_hotpath.py")

def once(source: str, old: str, new: str) -> str:
    if source.count(old) != 1:
        raise ValueError("DXVK v2.6.1 source anchor drift: " + old[:75])
    return source.replace(old, new, 1)

def fingerprint() -> int:
    data = b"C45-SCALAR-RS-SS-ABI2-NATIVE4\n"
    for path in SEAMS:
        data += path.relative_to(ROOT).as_posix().encode() + b"\0" + path.read_bytes()
    value = int.from_bytes(hashlib.sha256(data).digest()[:4], "little")
    if not value:
        raise RuntimeError("zero fingerprint")
    return value

def prepare(dxvk: Path):
    src = dxvk / "src/d3d9"
    main, device, meson, exports = [src / name for name in
        ("d3d9_main.cpp", "d3d9_device.cpp", "meson.build", "d3d9.def")]
    originals = {p: p.read_text(encoding="utf-8") for p in (main, device, meson, exports)}
    if "DLLEXPORT IDirect3D9* __stdcall Direct3DCreate9(" not in originals[main]:
        raise ValueError("not the expected D3D9 DXVK frontend")
    edits = {
      main: once(originals[main], '#include "d3d9_interface.h"',
                 '#include "d3d9_interface.h"\n#include "c45_dxvk_scalar.h"'),
      device: once(originals[device], '#include "d3d9_device.h"',
                   '#include "d3d9_device.h"\n#include "c45_dxvk_scalar.h"'),
      meson: once(originals[meson], "  'd3d9_main.cpp',",
                  "  'd3d9_main.cpp',\n  'c45_dxvk_scalar.cpp',"),
      exports: once(originals[exports], "  Direct3DCreate9On12Ex @21",
                    "  Direct3DCreate9On12Ex @21\n  LdbDxvkQueryScalarV2"),
    }
    edits[main] = once(edits[main], 'extern "C" {', '''extern "C" {
  // C45 experimental-only export, absent in stock DXVK.
  DLLEXPORT const ldb_c45::ReceiverV2* __cdecl LdbDxvkQueryScalarV2(
      uint32_t abi, uint32_t fingerprint) {
    return ldb_c45::query(abi, fingerprint);
  }
''')
    edits[device] = once(edits[device],
      '    if (riid == __uuidof(IDxvkD3D8Bridge)) {',
      '''    if (riid == ldb_c45::DeviceMarker) {
      *ppvObject = ref(this);
      return S_OK;
    }

    if (riid == __uuidof(IDxvkD3D8Bridge)) {''')
    edits[src / "c45_dxvk_scalar.h"] = (SOURCE / "c45_dxvk_scalar.h").read_text(encoding="utf-8")
    edits[src / "c45_dxvk_scalar.cpp"] = (SOURCE / "c45_dxvk_scalar.cpp").read_text(encoding="utf-8")
    fp = fingerprint()
    edits[src / "c45_dxvk_identity.h"] = (
       "// SPDX-License-Identifier: MIT\n#pragma once\n"
       "#define LDB_C45_PROTOCOL_FINGERPRINT 0x%08xu\n" % fp)
    for path in edits:
        if path not in originals and path.exists():
            raise ValueError("C45 target already exists: " + str(path))
    # All checks pass BEFORE any source writes.
    for path, content in edits.items():
        path.write_text(content, encoding="utf-8", newline="\n")
    print("C45_DXVK_SOURCE_PREPARED fp=0x%08x files=%d" % (fp, len(edits)))

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dxvk-dir", type=Path, required=True)
    prepare(ap.parse_args().dxvk_dir)
