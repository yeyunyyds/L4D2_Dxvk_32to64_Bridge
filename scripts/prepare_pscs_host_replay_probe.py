#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Candidate 30: opt-in Host replay-stage scopes on prepared experimental Bridge.

Run *after* prepare_pscs_native_hotpath.py overlay and *before* native build.
Touch only generated source tree; no main or patched copyrighted engine sources.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / ".deps/dxvk-remix/bridge/src"
OUTPUT = ROOT / "work/pscs-host-replay-probe"


def replace_exact(source: str, old: str, new: str) -> str:
    actual = source.count(old)
    if actual != 1:
        raise ValueError(f"expected one source seam, found {actual}: {old[:110]!r}")
    return source.replace(old, new, 1)


def instrument(header: str, server: str):
    header = replace_exact(
        header,
        "Serialize, BlobReserve, BlobCommit, PayloadCopy, PayloadCopyHash, Count",
        "Serialize, BlobReserve, BlobCommit, PayloadCopy, PayloadCopyHash, "
        "HostResourceLookup, HostBufferCopy, Count",
    )
    header = replace_exact(
        header,
        '"data_serialize", "blob_reserve", "blob_commit", "payload_copy", "payload_copy_hash"',
        '"data_serialize", "blob_reserve", "blob_commit", "payload_copy", "payload_copy_hash",'
        ' "host_resource_lookup", "host_buffer_copy"',
    )
    for typ in ("Vertex", "Index"):
        variable = f"p{typ}Buffer"
        old = "        const auto resource = lookupHostHandle(gpD3DResources, pHandle);\n"
        # Source contains exactly two lookups; scope each instance using a
        # context with an exact guard that is unique to the specific buffer type.
        marker = f"        const auto {variable} = resource && resource->GetType() == D3DRTYPE_{typ.upper()}BUFFER"
        if server.count(marker) != 1:
            raise ValueError("missing exact Host buffer lookup marker: " + typ)
        begin = server.index(marker)
        prefix_start = server.rfind(old, 0, begin)
        if prefix_start < 0 or begin-prefix_start > 160:
            raise ValueError("Host buffer lookup is no longer adjacent: " + typ)
        server = server[:prefix_start] + (
            "        const auto resource = [&]() {\n"
            "          l4d2_api_wait::Span timing(l4d2_api_wait::Metric::HostResourceLookup);\n"
            "          return lookupHostHandle(gpD3DResources, pHandle);\n"
            "        }();\n"
        ) + server[prefix_start+len(old):]
        old_copy = "        const bool copied = l4d2_upload::copyBuffer(pbData, data, SizeToLock);"
        if server.count(old_copy) < 1:
            raise ValueError("Host copy not found")
        # Only replace the copy in the same command case; do not hit the other.
        case = "case IDirect3D" + typ + "Buffer9_Unlock:"
        if server.count(case) != 1:
            raise ValueError("Host command case count changed: " + typ)
        start = server.index(case)
        finish = server.find("\n      case IDirect3D", start+len(case))
        if finish < 0:
            raise ValueError("No following Host command case: " + typ)
        part = server[start:finish]
        part = replace_exact(part, old_copy,
            "        const bool copied = [&]() {\n"
            "          l4d2_api_wait::Span timing(l4d2_api_wait::Metric::HostBufferCopy);\n"
            "          return l4d2_upload::copyBuffer(pbData, data, SizeToLock);\n"
            "        }();")
        server = server[:start]+part+server[finish:]
    return header, server


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true",
                        help="Read only: confirm all exact seams and compilation-sensitive scope symmetry.")
    args = parser.parse_args()
    files = [SRC / "util/api_wait_diagnostics.h", SRC / "server/main.cpp"]
    before = [f.read_text(encoding="utf-8") for f in files]
    after = instrument(*before)
    assert len(after) == 2
    assert after[0].count("HostResourceLookup") == 1
    assert after[0].count("HostBufferCopy") == 1
    assert after[1].count("Metric::HostResourceLookup") == 2
    assert after[1].count("Metric::HostBufferCopy") == 2
    record = {
        "candidate": 30,
        "runtime_scope": "generated PSCS Native experimental Host only",
        "performance_claim": "none",
        "changes_wire_protocol": False,
        "new_host_lookup_scopes": 2,
        "new_host_copy_scopes": 2,
        "disabled_path": "existing l4d2_api_wait::Span enabled check (no clock, stats, log)",
        "files": [
            {"path": file.relative_to(SRC).as_posix(),
             "before_sha256": hashlib.sha256(orig.encode()).hexdigest(),
             "after_sha256": hashlib.sha256(updated.encode()).hexdigest()}
            for file, orig, updated in zip(files, before, after)
        ],
    }
    if not args.check:
        for file, updated in zip(files, after):
            file.write_text(updated, encoding="utf-8", newline="\n")
        OUTPUT.mkdir(parents=True, exist_ok=True)
        (OUTPUT / "probe-manifest.json").write_text(json.dumps(record, indent=2)+"\n")
    print("PSCS_HOST_REPLAY_PROBE_" + ("CHECK" if args.check else "PREPARED"),
          json.dumps(record), flush=True)


if __name__ == "__main__":
    main()
