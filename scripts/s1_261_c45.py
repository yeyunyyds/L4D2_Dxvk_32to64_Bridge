#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S1 official DXVK 2.6.1 isolated C45 overlay experiment.

Does NOT modify or package LDB Client/Host, official bridge patches or main.
Input is an already checked-out upstream DXVK at PINNED_DXVK.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
PINNED_DXVK = "2b1a284f8453baa2bd193709b67e5183074c74ba"
BRIDGE_REF = "9aa74f8dfad2188efbd0f717c64d9f8fa909787e"
SRC = ROOT / "experiments/ipc-3.0/dxvk-direct"


def replace_one(text: str, needle: str, replacement: str) -> str:
    if text.count(needle) != 1:
        raise ValueError("C45 upstream DXVK seam changed: " + repr(needle[:90]))
    return text.replace(needle, replacement, 1)


def verify_bridge_commands(text: str) -> None:
    enum = text.split("enum D3D9Command : uint16_t {", 1)[1].split("};", 1)[0]
    current = None
    found = {}
    for line in enum.splitlines():
        line = line.split("//")[0].strip().rstrip(",")
        if not line:
            continue
        if "=" in line:
            name, value = (part.strip() for part in line.split("=",1))
            if name == "Bridge_Terminate":
                current = 65535
            else:
                current = int(value)
        else:
            name = line
            current += 1
        found[name] = current
    expected = {
        "IDirect3DDevice9Ex_SetRenderState": 105,
        "IDirect3DDevice9Ex_SetSamplerState": 117,
    }
    for name, value in expected.items():
        if found.get(name) != value:
            raise ValueError(f"C45 Bridge opcode drift {name}: {found.get(name)} != {value}")


def patch(dxvk: Path, bridge_commands: Path) -> dict:
    current = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=dxvk, text=True).strip()
    if current != PINNED_DXVK:
        raise ValueError("C45 refuses unpinned DXVK checkout: "+current)
    verify_bridge_commands(bridge_commands.read_text(encoding="utf-8"))
    source = dxvk / "src/d3d9"
    target = source / "c45_bridge_receiver.h"
    receiver = source / "c45_dxvk_receiver.cpp"
    if target.exists() or receiver.exists():
        raise ValueError("C45 DXVK overlay already applied")
    shutil.copyfile(SRC / target.name, target)
    shutil.copyfile(SRC / receiver.name, receiver)
    changed = {}
    meson = source / "meson.build"
    device = source / "d3d9_device.cpp"
    original = meson.read_text(encoding="utf-8")
    amended = replace_one(original, "d3d9_src = [\n  'd3d9_main.cpp',",
                          "d3d9_src = [\n  'c45_dxvk_receiver.cpp',\n  'd3d9_main.cpp',")
    meson.write_text(amended,encoding="utf-8",newline="\n")
    changed["meson"] = {
        "before": hashlib.sha256(original.encode()).hexdigest(),
        "after": hashlib.sha256(amended.encode()).hexdigest()}
    original = device.read_text(encoding="utf-8")
    amended = replace_one(original, '#include "d3d9_device.h"',
                          '#include "d3d9_device.h"\n#include "c45_bridge_receiver.h"')
    amended = replace_one(amended,
      "    *ppvObject = nullptr;\n\n    bool extended = m_parent->IsExtended()",
      "    *ppvObject = nullptr;\n\n"
      "    // S1 2.6.1 marker is intercepted before official extended-device logic.\n"
      "    if (riid == ldb_c45::DeviceMarker) {\n"
      "      *ppvObject = ref(this);\n"
      "      return S_OK;\n"
      "    }\n\n"
      "    bool extended = m_parent->IsExtended()")
    device.write_text(amended,encoding="utf-8",newline="\n")
    changed["device"] = {
        "before": hashlib.sha256(original.encode()).hexdigest(),
        "after": hashlib.sha256(amended.encode()).hexdigest()}
    return {
        "dxvk_pin": PINNED_DXVK,
        "bridge_command_source_pin": BRIDGE_REF,
        "abi": 1,
        "current_phase": "DXVK exported DLL receiver; LDB Host not wired",
        "gameplay_validated": False,
        "modified": changed,
        "receiver_header_sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "receiver_cpp_sha256": hashlib.sha256(receiver.read_bytes()).hexdigest(),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dxvk", type=Path, required=True)
    parser.add_argument("--bridge-commands", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=ROOT/"work/c45-dxvk-overlay.json")
    args = parser.parse_args()
    result = patch(args.dxvk.resolve(),args.bridge_commands.resolve())
    args.manifest.parent.mkdir(parents=True,exist_ok=True)
    args.manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print("C45_DXVK_EXPORTED_RECEIVER_OVERLAY_PASS", result["dxvk_pin"])

if __name__ == "__main__":
    main()
