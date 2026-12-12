#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 first cutover gate: verify exact OFFICIAL DXVK v2.6.1 source identity.

This is deliberately a source-only gate. It does NOT apply C45/C48/C50/
C51/C61/v5 overlays, compile a DLL, measure timings, or validate pixels.
All prior research transform scripts stay pinned to their original source.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys

OFFICIAL_DXVK261 = "2b1a284f8453baa2bd193709b67e5183074c74ba"
EXPECTED = {
    "src/d3d9/d3d9_device.h": (
        "D3D9DeviceEx",
        "LockDevice()",
    ),
    "src/d3d9/d3d9_device.cpp": (
        "D3D9DeviceEx::SetVertexShaderConstantF(",
        "D3D9DeviceEx::SetPixelShaderConstantF(",
        "D3D9DeviceEx::SetShaderConstants(",
        "D3D9DeviceEx::CreateTexture(",
        "D3D9DeviceLock lock = LockDevice();",
    ),
    "src/d3d9/meson.build": (
        "'d3d9_device.cpp'",
    ),
}

def verify(root: Path) -> dict:
    if not (root / ".git").exists():
        raise ValueError("S1 2.6.1 verification requires actual git checkout")
    sha = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if sha != OFFICIAL_DXVK261:
        raise ValueError(
            "S1 refuses mismatched official DXVK 2.6.1 source: " + sha
        )
    dirty = subprocess.check_output(
        ["git", "-C", str(root), "status", "--porcelain"], text=True
    ).strip()
    if dirty:
        raise ValueError("S1 official DXVK 2.6.1 source must be pristine")
    outputs = {}
    for name, markers in EXPECTED.items():
        path = root / name
        data = path.read_bytes()
        source = data.decode("utf-8")
        absent = [marker for marker in markers if marker not in source]
        if absent:
            raise ValueError(f"S1 2.6.1 upstream anchor drift in {name}: {absent}")
        outputs[name] = {
            "sha256": hashlib.sha256(data).hexdigest(),
            "bytes": len(data),
            "source_anchors_found": len(markers),
        }
    return {
        "schema": "ldb.s1.dxvk261.official-source.v1",
        "official": True,
        "dxvk_release": "2.6.1",
        "source_commit": sha,
        "custom_overlay_applied": False,
        "actual_d3d9_compiled": False,
        "graphics_pixel_parity": None,
        "performance_claim": None,
        "files": outputs,
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dxvk", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = verify(args.dxvk.resolve())
        args.out.write_text(json.dumps(result, sort_keys=True, indent=2) + "\n",
                            encoding="utf-8")
        print("S1_OFFICIAL_DXVK261_SOURCE_LOCK_PASS "
              "commit=" + result["source_commit"] + " "
              "overlay_applied=false compiled=false game_fps_claim=false")
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print("S1_OFFICIAL_DXVK261_SOURCE_LOCK_FAIL", error, file=sys.stderr)
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
