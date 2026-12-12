#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Freeze C19 Native at v1.3.8 for a real, uniquely identifiable GitHub release."""
import hashlib
import json
import os
from pathlib import Path
import subprocess

ROOT=Path(__file__).resolve().parents[1]
C19="e0136471155648ae5ed7a67fdf39a3c4f8366f4c"
UNCHANGED=(
    "patches/l4d2-bridge.patch",
    "scripts/prepare_pscs_native_hotpath.py",
    "experiments/ipc-3.0/core/stream.h",
    "scripts/package_ipc_full.py",
)
def main():
    if os.environ.get("LDB_V138_OFFICIAL_RELEASE")!="1":
        raise RuntimeError("Official release identity requires explicit CI approval flag")
    subprocess.run(["git","diff","--exit-code",C19,"HEAD","--",*UNCHANGED],
                   cwd=ROOT,check=True)
    assert (ROOT/"VERSION").read_text(encoding="utf-8").strip()=="1.3.8"
    p=ROOT/"work/ipc-full-build.json"
    m=json.loads(p.read_text(encoding="utf-8"))
    if not(m["variant"]=="pscs-native" and m["default_batch"]==8 and
           m["protocol_version"]=="0x00020004" and m["direct_typed_dispatch"] and
           m["upload_leases"] and len(m["native_commands"])==8):
        raise RuntimeError("Not exact C19 Native protocol and eight-command footprint")
    source=m["protocol_source_sha256"]
    if len(source)!=64:raise RuntimeError("Missing native source hash")
    digest=hashlib.sha256(b"LDB-OFFICIAL-v1.3.8-C19\x00"+bytes.fromhex(source)).hexdigest()
    m.update(
        variant="pscs-native-v138-official",
        build_id="l4d2-1.3.8+"+digest[:16],
        protocol_identity_sha256=digest,
        release_version="1.3.8",
        package_suffix="",
        release_candidate=False,
        distribution_intent="github_release_v1.3.8",
        release_gate="POST_BUILD_CI_SUCCESS",
        install_document="docs/RELEASE-V1.3.8.md",
        upstream_baseline_version="1.3.7",
        c19_baseline_sha=C19,
        c19_native_unchanged=True,
        field_observation="C8 same-day screenshot: stable 35 vs RC1 38 FPS crowd flashlight on; variable gain",
        verified_gameplay_gain=False,
        default_batch=8,
        host_receive_spins=512,
        client_receive_spins=128,
        exit_exception_policy="record_only_nonblocking",
        game_tested=True,
        gameplay_validated=False,
    )
    h=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_v2/ipc_v2_build.h"
    h.write_text("".join(f"#define LDB_IPC_V2_BUILD{i} 0x{digest[i*8:i*8+8]}u\n" for i in range(4)),encoding="utf-8")
    p.write_text(json.dumps(m,indent=2)+"\n",encoding="utf-8")
    print("V138_OFFICIAL_NATIVE_SOURCE_AND_IDENTITY_PASS",m["build_id"],flush=True)
if __name__=="__main__":main()
