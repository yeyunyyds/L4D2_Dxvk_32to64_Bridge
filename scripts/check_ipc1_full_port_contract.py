# SPDX-License-Identifier: MIT
# Copyright (c) 2026 yeyunyyds.
"""F06 independent fail-closed regression gate for staged IPC1 full port.

Run AFTER combined source stage and native compile. The checker does not
modify original NVIDIA transport implementation or create a player package.
It also tests that six deliberate regressions are actually rejected.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import struct
from typing import Callable

from prepare_ipc1_nvidia_original import ROOT, assert_bytes
from prepare_ipc1_full_port_convergence import CREDIT_START, CREDIT_END, CREDIT_SHA

FORBIDDEN = (
    r"\bbridge_data::(?:fields|payload)\s*\(",
    r"\b(?:DeviceBridge|ModuleBridge)::(?:healthy|faultChannel|reportFault|pinRead|unpinRead|reservedData|destroyReadPins)\s*\(",
    r"\b(?:DeviceBridge|ModuleBridge)::get_packet\s*<",
    r"\b(?:c|command)\.(?:finish|abort)\s*\(",
    r"\bldb_c32::ApiEntryScope\b",
)

def require(condition: bool, reason: str) -> None:
    if not condition:
        raise AssertionError(reason)

def read(source: Path, rel: str) -> str:
    return (source / rel).read_text(encoding="utf-8")

def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()

def contract(source: Path) -> dict:
    assert_bytes(source)
    host = read(source, "bridge/src/server/main.cpp")
    require(host.count(CREDIT_START) == 1 and host.count(CREDIT_END) == 1,
            "original Host credit anchors missing")
    credit = host[host.index(CREDIT_START):host.index(CREDIT_END)]
    require(sha(credit.encode("utf-8")) == CREDIT_SHA,
            "original Host credit block changed")
    require('wcscmp(argList[1], BRIDGE_VERSION_W) != 0' in host,
            "Host Client/Host identity rejection removed")

    meson = read(source, "bridge/meson.build")
    for required in (
        "if fork_build_id == ''",
        "error('IPC1 full-port requires L4D2_BRIDGE_BUILD_ID",
        "full_version = 'ipc1-full-port-' + fork_build_id",
    ):
        require(required in meson, "build identity condition missing: " + required)

    control = read(source, "bridge/src/client/pageblock_control.cpp")
    pageblock = read(source, "bridge/src/client/pageblock_runtime.h")
    retention = read(source, "bridge/src/client/retention_runtime.h")
    require("context.policy = Policy::Keep;" in pageblock,
            "IPC1 PageBlock Keep policy missing")
    require("context.supported = false;" in pageblock,
            "IPC1 destructive recovery gate missing")
    require("if (!c.supported) { return E_ACCESSDENIED; }" in control,
            "explicit GC bypassed unsupported recovery gate")
    require(retention.count("context.enabled = false;") >= 2,
            "retention database may be re-enabled")
    device = read(source, "bridge/src/client/d3d9_device.cpp")
    for which in ("indices", "streams", "constants"):
        require(f"m_stateDedup.{which}Enabled = false;" in device,
                "original IPC1 payload-unsafe dedup re-enabled: " + which)
    require("bridge_reset::waitSlice" in device,
            "Reset total-deadline adapter missing")
    require("const auto receivedCreate = [&]()" in
            read(source, "bridge/src/client/d3d9_device_base.cpp"),
            "CreateDevice total-deadline adapter missing")
    require("if (FAILED(syncResult)) { return syncResult; }" in
            read(source, "bridge/src/client/d3d9_swapchain.cpp"),
            "Present may return a positive Win32 error as success")

    files = []
    for role in ("client", "server"):
        for candidate in sorted((source / "bridge/src" / role).rglob("*")):
            if candidate.is_file() and candidate.suffix in (".cpp", ".h"):
                files.append(candidate)
                for lineno, line in enumerate(
                    candidate.read_text(encoding="utf-8", errors="replace").splitlines(), 1
                ):
                    for pattern in FORBIDDEN:
                        if re.search(pattern, line):
                            raise AssertionError(
                                f"newer IPC call: {candidate.relative_to(source)}:{lineno}:{line.strip()}"
                            )
    require(len(files) >= 80, "source inventory unexpectedly small")
    return {"credit_sha256": CREDIT_SHA, "cpp_source_files": len(files),
            "original_seven_unchanged": True, "pageblock_keep_only": True,
            "dedup_disabled": True, "late_ipc_calls": 0}

def pe_machine(path: Path, *, machine: int, optional_magic: int) -> str:
    with path.open("rb") as fp:
        prefix = fp.read(64)
        require(len(prefix) == 64 and prefix[:2] == b"MZ", "missing DOS MZ: " + str(path))
        pe_pos = struct.unpack_from("<I", prefix, 0x3c)[0]
        require(pe_pos > 0 and pe_pos < 16 * 1024 * 1024,
                "PE offset invalid: " + str(path))
        fp.seek(pe_pos)
        header = fp.read(26)
    require(len(header) == 26 and header[:4] == b"PE\x00\x00",
            "missing PE header: " + str(path))
    actual_machine = struct.unpack_from("<H", header, 4)[0]
    actual_magic = struct.unpack_from("<H", header, 24)[0]
    require(actual_machine == machine and actual_magic == optional_magic,
            f"PE architecture mismatch {path}: {actual_machine:#x} {actual_magic:#x}")
    with path.open("rb") as fp:
        digest = hashlib.file_digest(fp, "sha256").hexdigest()
    return digest

def negative_case(source: Path, case: str, rel: str, old: str, new: str) -> None:
    path = source / rel
    original = path.read_bytes()
    decoded = original.decode("utf-8")
    require(old in decoded, "negative test setup drift: " + case)
    mutated = decoded.replace(old, new, 1)
    require(mutated != decoded, "negative test is a no-op: " + case)
    try:
        path.write_text(mutated, encoding="utf-8", newline="\n")
        try:
            contract(source)
        except (AssertionError, RuntimeError):
            pass
        else:
            raise AssertionError("unsafe mutation escaped gate: " + case)
    finally:
        path.write_bytes(original)
    require(path.read_bytes() == original, "negative test failed to restore source: " + case)

def negative_transport_blob(source: Path) -> None:
    path = source / "bridge/src/util/util_bridgecommand.h"
    original = path.read_bytes()
    try:
        path.write_bytes(original + b"\n// gate mutation\n")
        try:
            contract(source)
        except (AssertionError, RuntimeError):
            pass
        else:
            raise AssertionError("corrupted original NVIDIA blob escaped gate")
    finally:
        path.write_bytes(original)
    require(path.read_bytes() == original, "transport blob was not restored")

def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--client", type=Path, required=True)
    parser.add_argument("--host", type=Path, required=True)
    args = parser.parse_args()
    source = args.source.resolve()
    base = contract(source)
    client_sha = pe_machine(args.client.resolve(), machine=0x014C, optional_magic=0x10B)
    host_sha = pe_machine(args.host.resolve(), machine=0x8664, optional_magic=0x20B)
    mutations = [
        ("host-credit", "bridge/src/server/main.cpp",
         CREDIT_START, CREDIT_START + "    // credit regression injection\n"),
        ("build-identity", "bridge/meson.build",
         "full_version = 'ipc1-full-port-' + fork_build_id",
         "full_version = fork_build_id"),
        ("destructive-gc", "bridge/src/client/pageblock_runtime.h",
         "context.supported = false;", "context.supported = true;"),
        ("retention", "bridge/src/client/retention_runtime.h",
         "context.enabled = false;", "context.enabled = true;"),
        ("state-dedup", "bridge/src/client/d3d9_device.cpp",
         "m_stateDedup.indicesEnabled = false;",
         "m_stateDedup.indicesEnabled = true;"),
        ("c19-serializer", "bridge/src/client/d3d9_query.cpp",
         "HRESULT Direct3DQuery9_LSS::Issue(",
         "bridge_data::fields(9);\nHRESULT Direct3DQuery9_LSS::Issue("),
    ]
    for case in mutations:
        negative_case(source, *case)
    negative_transport_blob(source)
    require(contract(source) == base, "staging drift after negative controls")

    # Negative PE machine checks demonstrate the check cannot accept swapped roles.
    for label, path, machine, magic in (
        ("client-as-host", args.client.resolve(), 0x8664, 0x20B),
        ("host-as-client", args.host.resolve(), 0x014C, 0x10B),
    ):
        try:
            pe_machine(path, machine=machine, optional_magic=magic)
        except AssertionError:
            pass
        else:
            raise AssertionError("swapped PE role escaped gate: " + label)
    receipt = {
        **base,
        "profile": "IPC1-full-port-F06-contract-negative-gates",
        "client_x86_sha256": client_sha, "host_x64_sha256": host_sha,
        "negative_source_mutations_rejected": len(mutations) + 1,
        "negative_pe_role_swaps_rejected": 2,
        "original_credit_algorithm_modified": False,
        "runtime_device_created": False,
        "runtime_pixels_verified": False,
        "player_ready": False,
        "original_credit_liveness_rejection_still_applies": True,
    }
    output = ROOT / "work/ipc1-full-port-contract-gate.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                      encoding="utf-8")
    print("IPC1_FULL_PORT_CONTRACT_NEGATIVE_GATE_PASS", json.dumps(receipt, sort_keys=True))

if __name__ == "__main__":
    main()
