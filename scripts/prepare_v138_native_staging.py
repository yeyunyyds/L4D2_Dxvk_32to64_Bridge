#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Prepare v1.3.8 patch-only staging from the exact C19 production/native code.

No published release, tag, game-directory writes or runtime source changes.
Run after prepare_pscs_native_hotpath.py overlay and prepare_pscs_native_build.py.
"""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
C19 = "e0136471155648ae5ed7a67fdf39a3c4f8366f4c"
STAGE = b"LDB-1.3.8-C19-PATCH-STAGING-1"
FROZEN = (
    "VERSION",
    "patches/l4d2-bridge.patch",
    "scripts/prepare_pscs_bridge_adapter.py",
    "scripts/prepare_pscs_native_hotpath.py",
    "scripts/prepare_pscs_native_build.py",
    "experiments/ipc-3.0/core/stream.h",
    "scripts/package_ipc_full.py",
)

def main():
    subprocess.run(["git","diff","--exit-code",C19,"HEAD","--",*FROZEN],
                   cwd=ROOT,check=True)
    if (ROOT/"VERSION").read_text(encoding="utf-8").strip()!="1.3.7":
        raise RuntimeError("Frozen source VERSION changed; staging must remain independent")
    path=ROOT/"work/ipc-full-build.json"
    metadata=json.loads(path.read_text(encoding="utf-8"))
    if metadata["variant"]!="pscs-native" or metadata["default_batch"]!=8:
        raise RuntimeError("Not the frozen C19 Native C8 base")
    if (metadata.get("protocol_version")!="0x00020004"
        or not metadata.get("direct_typed_dispatch")
        or not metadata.get("upload_leases")
        or len(metadata.get("native_commands",[]))!=8):
        raise RuntimeError("C19 protocol or eight Native sites differ")
    original=metadata["protocol_source_sha256"]
    if len(original)!=64:
        raise RuntimeError("Missing frozen original source hash")
    digest=hashlib.sha256(STAGE+b"\x00"+bytes.fromhex(original)).hexdigest()
    identity="l4d2-1.3.8-staging+"+digest[:16]
    metadata.update(
        variant="pscs-native-v138-staging",
        build_id=identity,
        protocol_identity_sha256=digest,
        release_version="1.3.8",
        package_suffix="-native-staging",
        release_candidate=True,
        release_gate="MANUAL_RELEASE_APPROVAL",
        distribution_intent="staging_patch_only_not_public_release",
        install_document="docs/RELEASE-V1.3.8-NATIVE-STAGING.md",
        upstream_baseline_version="1.3.7",
        c19_baseline_sha=C19,
        c19_native_unchanged=True,
        priority="crowd_flashlight_stable_performance",
        verified_gameplay_gain=False,
        field_observation="v137-C8 35 vs RC1-C8 38 high-pressure mean FPS, single matched-setting pair",
        default_batch=8,
        optional_high_pressure_batch=32,
        host_receive_spins=512,
        client_receive_spins=128,
        exit_exception_policy="known_exit_only_nonblocking",
    )
    (ROOT/".deps/dxvk-remix/bridge/src/util/ipc_v2/ipc_v2_build.h").write_text(
        "".join(f"#define LDB_IPC_V2_BUILD{i} 0x{digest[i*8:i*8+8]}u\n" for i in range(4)),
        encoding="utf-8")
    path.write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")
    print("V138_STAGING_FROZEN_C19_IDENTITY_PASS",identity,flush=True)

if __name__=="__main__":
    main()
