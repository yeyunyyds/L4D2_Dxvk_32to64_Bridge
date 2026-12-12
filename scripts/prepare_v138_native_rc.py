#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Prepare a non-published v1.3.8 Native release candidate from the frozen C19 path.

Run immediately after prepare_pscs_native_build.py and before compiling fixtures.
The C19 native transport and renderer are intentionally NOT modified here.
"""
import hashlib
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[1]
C19 = "e0136471155648ae5ed7a67fdf39a3c4f8366f4c"
RC = "v1.3.8-native-rc1"
FROZEN_PATHS = (
    "VERSION",
    "patches/l4d2-bridge.patch",
    "scripts/prepare_pscs_bridge_adapter.py",
    "scripts/prepare_pscs_native_hotpath.py",
    "experiments/ipc-3.0/core/stream.h",
)

def main():
    # Never silently change the C19 performance-sensitive command path.
    subprocess.run(["git", "diff", "--exit-code", C19, "HEAD", "--", *FROZEN_PATHS],
                   cwd=ROOT, check=True)
    assert (ROOT / "VERSION").read_text(encoding="utf-8").strip() == "1.3.7"
    p = ROOT / "work/ipc-full-build.json"
    m = json.loads(p.read_text(encoding="utf-8"))
    assert m["variant"] == "pscs-native"
    assert m["default_batch"] == 8
    assert len(m["native_commands"]) == 8
    assert m["protocol_version"] == "0x00020004"
    assert m["direct_typed_dispatch"] and m["upload_leases"]
    original = m["protocol_source_sha256"]
    assert len(original) == 64 and all(c in "0123456789abcdef" for c in original)

    # Salt the actual cross-process build identity. The RC cannot handshake
    # accidentally with a differently labeled C19 development binary.
    identity = hashlib.sha256(RC.encode("ascii") + b"\x00" + bytes.fromhex(original)).hexdigest()
    m.update(
        variant="pscs-native-rc1",
        build_id="l4d2-1.3.8-native-rc1+" + identity[:16],
        protocol_identity_sha256=identity,
        release_version="1.3.8",
        package_suffix="-native-rc1",
        release_candidate=True,
        release_gate="FIELD_TEST_REQUIRED",
        distribution_intent="candidate_only",
        install_document="docs/V138-NATIVE-RC-TEST.md",
        upstream_baseline_version="1.3.7",
        c19_baseline_sha=C19,
        c19_native_unchanged=True,
        priority="high_model_crowd_flashlight",
        verified_gameplay_gain=False,
        default_batch=8,
        optional_high_pressure_batch=32,
        host_receive_spins=512,
        client_receive_spins=128,
        exit_exception_policy="record_only_not_fix_in_rc",
    )
    header = ROOT / ".deps/dxvk-remix/bridge/src/util/ipc_v2/ipc_v2_build.h"
    header.write_text("".join(
        f"#define LDB_IPC_V2_BUILD{i} 0x{identity[i*8:i*8+8]}u\n"
        for i in range(4)), encoding="utf-8")
    p.write_text(json.dumps(m, indent=2) + "\n", encoding="utf-8")
    print("V138_NATIVE_RC_IDENTITY_PASS", m["build_id"], flush=True)

if __name__ == "__main__":
    main()
