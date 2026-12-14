# SPDX-License-Identifier: MIT
"""Attest actual native IPC1 x86 Client32 and x64 Host64 binaries.

This is NOT a live IPC handshake, rendering test or a player package.
"""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
import json
import struct

ROOT = Path(__file__).resolve().parents[1]
BINARIES = (
    ("client32", ROOT / ".deps/ipc1-nvidia-original/bridge/_ipc1_x86/src/client/d3d9.dll",
     0x14C, 0x10B),
    ("host64", ROOT / ".deps/ipc1-nvidia-original/bridge/_ipc1_x64/src/server/L4D2Bridge64.exe",
     0x8664, 0x20B),
)

def inspect_binary(label: str, path: Path, machine: int, optional_magic: int) -> dict:
    data = path.read_bytes()
    if len(data) < 1024 or data[:2] != b"MZ":
        raise RuntimeError(f"{label}: invalid DOS/PE executable")
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    if pe_offset + 26 >= len(data) or data[pe_offset:pe_offset+4] != b"PE\0\0":
        raise RuntimeError(f"{label}: missing PE signature")
    observed_machine = struct.unpack_from("<H", data, pe_offset+4)[0]
    observed_magic = struct.unpack_from("<H", data, pe_offset+24)[0]
    if observed_machine != machine or observed_magic != optional_magic:
        raise RuntimeError(
            f"{label}: wrong machine/magic: 0x{observed_machine:04x}/"
            f"0x{observed_magic:04x}, expected 0x{machine:04x}/0x{optional_magic:04x}")
    return {"path": str(path.relative_to(ROOT)).replace("\\", "/"),
            "machine_hex":f"0x{machine:04x}",
            "optional_magic_hex":f"0x{optional_magic:04x}",
            "size_bytes":len(data), "sha256":sha256(data).hexdigest()}

def main():
    source_path = ROOT / "work/ipc1-s2-source-receipt.json"
    compat_path = ROOT / "work/ipc1-s2-outer-abi.json"
    source = json.loads(source_path.read_text(encoding="utf-8"))
    compat = json.loads(compat_path.read_text(encoding="utf-8"))
    if source.get("source_commit") != "9aa74f8dfad2188efbd0f717c64d9f8fa909787e":
        raise RuntimeError("source receipt is not original NVIDIA commit")
    if len(source.get("ipc_blobs", {})) != 7 or not compat.get("transport_seven_unchanged"):
        raise RuntimeError("original seven transport provenance missing")
    if compat.get("legacy_client_c19_constructor_count") != 0:
        raise RuntimeError("later Client C19 constructors remain")
    records = {label:inspect_binary(label, path, machine, magic)
               for label,path,machine,magic in BINARIES}
    manifest = {
        "experiment":"S2 IPC1 NVIDIA upstream compile-only pair",
        "source_commit":source["source_commit"],
        "source_patch_sha256":source["patch_sha256"],
        "original_ipc_blobs":source["ipc_blobs"],
        "original_ipc_blobs_verified":7,
        "native_binaries":records,
        "native_compilation_passed":True,
        "full_bridge_two_process_test_passed":False,
        "d3d9_lock_upload_test_passed":False,
        "game_pixels_verified":False,
        "performance_claim_authorized":False,
        "player_ready":False,
    }
    path = ROOT/"work/ipc1-native/paired-binary-receipt.json"
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(manifest,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print("IPC1_S2_NATIVE_PAIR_PE_PROVENANCE_PASS client32_machine=0x014c "
          "host64_machine=0x8664 exact_upstream_blobs=7 "
          "actual_bridge_two_pid=0 game_pixels=0 player_ready=0")
if __name__=="__main__":
    main()
