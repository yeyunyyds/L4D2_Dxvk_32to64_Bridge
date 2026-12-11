# SPDX-License-Identifier: MIT
"""Fail-closed independent packaging of an isolated, matched Bridge research trio.

NEVER a public LDB release. No official gameplay/VAC/FSR3 claims.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from package_release import machine

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def build_id() -> str:
    version = (ROOT / "VERSION").read_text().strip()
    if not re.fullmatch(r"\d+\.\d+\.\d+(?:-dev\.\d+)?", version):
        raise RuntimeError("Unrecognized version; no research build published")
    return f"l4d2-{version}+{sha(ROOT / 'patches/l4d2-bridge.patch')[:16]}-ldgf-uid3"

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("client", "host64", "host32", "dxvk64", "dxvk32", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise RuntimeError("Refused to overwrite existing test package")
    expected_id = build_id()
    files = {
        "bin/dxvk_d3d9.dll": (args.client, 0x14C),
        "bin/.l4d2bridge/L4D2Bridge64.exe": (args.host64, 0x8664),
        "bin/.l4d2bridge/L4D2Bridge32.exe": (args.host32, 0x14C),
        "bin/.l4d2bridge/d3d9vk_x64.dll": (args.dxvk64, 0x8664),
        "bin/.l4d2bridge/d3d9vk_x86.dll": (args.dxvk32, 0x14C),
    }
    for rel, (path, architecture) in files.items():
        if not path.is_file() or machine(path) != architecture:
            raise RuntimeError(f"Missing or wrong PE architecture: {rel}")
        if rel.endswith(("dxvk_d3d9.dll", "L4D2Bridge64.exe", "L4D2Bridge32.exe")):
            if expected_id.encode() not in path.read_bytes():
                raise RuntimeError(f"Research-only build identity missing: {rel}")
    client = args.client.read_bytes()
    if b"LDB_D3D9_COMMAND schema=3 origin=client_publish" not in client:
        raise RuntimeError("Client does not contain compiled UID3 published-Present observer")
    if "LDGF_BRIDGE_D3D9_COMMAND_TRACE".encode("utf-16le") not in client:
        raise RuntimeError("Client research observer runtime gate missing")
    if b"LDB_HOST_EXTENSION V1 active" not in args.host64.read_bytes():
        raise RuntimeError("x64 Host lacks pinned Host extension adapter")
    # A separate runtime config is packaged for an ISOLATED test install.
    # Never merge it over a user's live configuration without a backup.
    staged = {name: sha(path) for name, (path, _) in files.items()}
    output = args.output
    for rel, (src, _) in files.items():
        dest = output / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
    shutil.copyfile(ROOT / "config/bridge.conf", output / "bin/.l4d2bridge/bridge.conf")
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    manifest = {
        "research_only": True,
        "not_a_production_release": True,
        "gameplay_validated": False,
        "fsr3_dispatch_enabled": False,
        "build_id": expected_id,
        "source_commit": commit,
        "upstream_commit": "9aa74f8dfad2188efbd0f717c64d9f8fa909787e",
        "overlay": "scripts/apply_ldgf_d3d9_command_trace.py",
        "artifacts": staged,
    }
    (output / "BUILD-INFO.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    (output / "SHA256SUMS.txt").write_text(
        "".join(f"{digest}  {name}\n" for name, digest in sorted(staged.items())),
        encoding="ascii")
    (output / "README-RESEARCH.txt").write_text(
        "LDGF UID3 ISOLATED BRIDGE RESEARCH - NOT AN LDB RELEASE\n"
        "Back up the full game installation; only install in an isolated test copy.\n"
        "The three Bridge binaries in bin/ are matched and have a unique research Build ID.\n"
        "Their default-off Client observer is opt-in with LDGF_BRIDGE_D3D9_COMMAND_TRACE=1.\n"
        "Optional Host Present UID evidence requires matching LDGF research Host plugin,\n"
        "server.plugins=True in bin/.l4d2bridge/bridge.conf, x64 Host,\n"
        "and LDGF_HOST_WIRE_PRESENT=1 inherited BEFORE launching the game.\n"
        "Place LDBHostExtension.dll in bin/.l4d2bridge/HostPlugins/.\n"
        "Enable -insecure for isolated gameplay; VAC safety is not established.\n"
        "Client log: game/bin/LDBCommandTrace.log\n"
        "Host log: game/bin/.l4d2bridge/HostPlugins/LDGFHost.log\n"
        "Normal exit recommended for complete Host STOP records.\n"
        "This test does not authenticate world/HUD boundaries, native depth pixels or FSR3.\n"
        "DO NOT MIX WITH ANY OFFICIAL LDB CLIENT OR HOST BINARY.\n",
        encoding="utf-8")
    print(json.dumps({"result": "PASS", "output": str(output), "build_id": expected_id,
                      "files": sorted(staged)}, indent=2))

if __name__ == "__main__":
    main()
