#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 GI1: fail-closed source-provenance audit, NOT a live Bridge patch.

Protect against accidentally claiming the actual PSCS Generic source uses
the exact same direct path as an already-optimized Native scalar codec.
"""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]
SOURCES = {
    "scripts/prepare_pscs_bridge_adapter.py":
        "1dc1f98d10575664c6cf59f40bdc32632183def8",
    "scripts/prepare_pscs_native_hotpath.py":
        "d9b3f6958eb941518c28b7bb8ee76bf8371c8137",
    "experiments/ipc-3.0/core/stream.h":
        "bc33f404c32f6c3771c256f86a6ab2b639b9ae32",
    "scripts/prepare_pscs_direct_submit.py":
        "bcaedeaa253c8f1ae4b47a1c3eaf0d6f19e9ad27",
}


def git_blob_sha(source: bytes) -> str:
    return hashlib.sha1(
        b"blob " + str(len(source)).encode("ascii") + b"\x00" + source
    ).hexdigest()


def check() -> dict:
    bodies = {}
    for path, expected in SOURCES.items():
        raw = (ROOT / path).read_bytes()
        actual = git_blob_sha(raw)
        if actual != expected:
            raise RuntimeError(
                "GI1 refuses source drift in " + path
                + " expected=" + expected + " actual=" + actual
            )
        bodies[path] = raw.decode("utf-8")
    adapter = bodies["scripts/prepare_pscs_bridge_adapter.py"]
    native = bodies["scripts/prepare_pscs_native_hotpath.py"]
    stream = bodies["experiments/ipc-3.0/core/stream.h"]
    scalar = bodies["scripts/prepare_pscs_direct_submit.py"]
    requirements = [
        ("Generic uses original Client inline staging", "std::array<uint8_t,InlineBytes> m_inline{}", adapter),
        ("Generic forwards staged bytes", "m_inline.data());", adapter),
        ("Generic source retains original flags", "static_cast<uint32_t>(m_writeHeader.flags)", adapter),
        ("Generic source retains legacy body", "m_writeHeader.pHandle, m_written}, m_inline.data()", adapter),
        ("Native scalar separate from Generic", "submitNativeScalar(Commands::D3D9Command", native),
        ("Native uses separate direct submit", "q->submitNative(", native),
        ("PSCS source header 16 byte ABI", "static_assert(sizeof(Header)==16", stream),
        ("PSCS Generic lane id", "Generic=3", stream),
        ("PSCS generic header uid field", "uint32_t uid;", stream),
        ("Older direct-submit is scalar-only", "appendScalars(", scalar),
    ]
    for name, needle, source in requirements:
        if needle not in source:
            raise RuntimeError("GI1 source seam missing: " + name)
    report = {
        "candidate": "S2-GI1",
        "plan": "Remote-DXVK 2.0",
        "source_locked_git_blob_shas": SOURCES,
        "proven": [
            "original Client Generic inline staging and copy exists",
            "native scalar fast path is separate",
            "original Generic header lane and legacy flags are unchanged",
            "old independent direct candidate covers scalar only",
        ],
        "not_proven": [
            "actual production Client Generic inline semantic bytes",
            "real PSCS credit/deadline under a new reservation API",
            "game/Host/modified DXVK correctness or performance benefit",
        ],
    }
    print("S2_GI1_FROZEN_PUBLIC_SOURCE_GENERIC_STAGING_SEAM_PASS")
    print(json.dumps(report, indent=2, sort_keys=True))
    return report


if __name__ == "__main__":
    check()
