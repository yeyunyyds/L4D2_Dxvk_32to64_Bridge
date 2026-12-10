#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Use the exact C23 experimental producer/consumer for a buffer upload A/B.

Only augments the generated test fixture; never patches installed game binaries.
"""
from pathlib import Path
import hashlib
import json
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/ipc-full-native"
TEST = ROOT / "tests/ipc-3.0/buffer_unlock_transport_bench.h"

def once(value, old, new):
    if value.count(old) != 1:
        raise RuntimeError("Buffer fixture seam drifted: " + old[:120])
    return value.replace(old, new, 1)

def main():
    subprocess.run([sys.executable, str(ROOT / "scripts/prepare_pscs_native_hotpath.py"), "interleave"],
                   cwd=ROOT, check=True)
    dst = OUT / TEST.name
    shutil.copy2(TEST, dst)
    p = OUT / "full_bridge_cases.cpp"
    before = p.read_text(encoding="utf-8")
    after = once(before, '#include "ipc_reply_budget_cases.h"',
                 '#include "ipc_reply_budget_cases.h"\n#include "' + TEST.name + '"')
    after = once(after,
                 'else if(std::wstring(argv[2])==L"handshake"){handshake<Device>();handshake<Module>();}',
                 'else if(std::wstring(argv[2])==L"buffer-unlock-bench"){bufferUnlockTransportBench();}\n'
                 '    else if(std::wstring(argv[2])==L"handshake"){handshake<Device>();handshake<Module>();}')
    p.write_text(after, encoding="utf-8", newline="\n")
    manifest = {
        "scope": "test-only",
        "paired_variants": ["packed", "incremental"],
        "unchanged_production_transport": True,
        "original_full_fixture_sha256": hashlib.sha256(before.encode()).hexdigest(),
        "extended_full_fixture_sha256": hashlib.sha256(after.encode()).hexdigest(),
        "bench_sha256": hashlib.sha256(dst.read_bytes()).hexdigest(),
        "basis": "C23 existing ClientMessage/bridge_data::payload vs incremental send_many/send_data",
    }
    folder = ROOT / "work/pscs-buffer-unlock"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "source-manifest.json").write_text(json.dumps(manifest, indent=2)+"\n")
    print("PSCS_BUFFER_FIXTURE_PREPARED", json.dumps(manifest), flush=True)

if __name__ == "__main__":
    main()
