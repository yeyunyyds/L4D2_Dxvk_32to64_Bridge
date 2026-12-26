#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Candidate 30 default-off Host-only VB/IB source/copy timing.

Run AFTER prepare_pscs_native_hotpath.py overlay and BEFORE build identity.
Only edits prepared dependency checkout; never changes stable runtime patch.
"""
from pathlib import Path
import hashlib
import json
from prepare_pscs_bridge_adapter import ROOT, once

BRIDGE = ROOT / ".deps/dxvk-remix/bridge"
MANIFEST = ROOT / "work/pscs-native-hotpath/overlay-manifest.json"
OUT = ROOT / "work/pscs-host-buffer-probe"


def install():
    if not MANIFEST.exists():
        raise RuntimeError("Candidate30 requires prepared native overlay first")
    edits = json.loads(MANIFEST.read_text(encoding="utf-8"))
    util_path = BRIDGE / "src/util/api_wait_diagnostics.h"
    before = util_path.read_text(encoding="utf-8")
    s = once(
        before,
        "  Serialize, BlobReserve, BlobCommit, PayloadCopy, PayloadCopyHash, Count",
        "  Serialize, BlobReserve, BlobCommit, PayloadCopy, PayloadCopyHash, HostBufferPrepare, HostBufferCopy, Count",
    )
    s = once(s,
        '  "data_serialize", "blob_reserve", "blob_commit", "payload_copy", "payload_copy_hash"',
        '  "data_serialize", "blob_reserve", "blob_commit", "payload_copy", "payload_copy_hash",\n'
        '  "host_buffer_prepare", "host_buffer_copy"')
    s = once(s, "schema=2 render_classification=1",
             "schema=3 render_classification=1 host_buffer_probe=1")
    s = once(s, "struct ThreadStats {",
    """// Host-only successful upload bytes, kept separate from generic API counters.
    // Bins are declared byte counts: 0, 1-64, 65-256, 257-1024,
    // 1025-4096, 4097-65536, >65536; no sampling of buffer contents.
    struct HostBufferHistogram {
      std::atomic<uint64_t> calls { 0 }, bytes { 0 };
      std::atomic<uint64_t> bins[7] {};
    };
    struct ThreadStats {""")
    s = once(s, "  Stats rows[kApis][kMetrics];",
             "  Stats rows[kApis][kMetrics];\n  HostBufferHistogram hostBuffer[2];")
    s = once(s, "inline void queued() {",
    """inline void hostBufferUploaded(bool index, uint32_t declaredBytes) {
      if (!enabled.load(std::memory_order_relaxed)) { return; }
      auto* thread = threadStats();
      if (!thread) { return; }
      const unsigned bucket = declaredBytes == 0 ? 0 :
        declaredBytes <= 64 ? 1 : declaredBytes <= 256 ? 2 :
        declaredBytes <= 1024 ? 3 : declaredBytes <= 4096 ? 4 :
        declaredBytes <= 65536 ? 5 : 6;
      auto& stats = thread->hostBuffer[index ? 1 : 0];
      stats.bytes.fetch_add(declaredBytes, std::memory_order_relaxed);
      stats.bins[bucket].fetch_add(1, std::memory_order_relaxed);
      stats.calls.fetch_add(1, std::memory_order_release);
    }
    inline void queued() {""")
    # New histogram rows are opt-in, written only by the existing snapshot worker.
    seam = '      write(line);\n      for (unsigned api = 0; api < kApis; ++api) {'
    s = once(s, seam,
    """      write(line);
      for (unsigned kind = 0; kind < 2; ++kind) {
        const auto& hist = thread.hostBuffer[kind];
        const uint64_t count = hist.calls.load(std::memory_order_acquire);
        if (!count) { continue; }
        std::snprintf(line, sizeof(line),
          "L4D2_API_WAIT_BUFFER snapshot=%llu tid=%lu kind=%s calls=%llu declared_bytes=%llu b0=%llu b1_64=%llu b65_256=%llu b257_1024=%llu b1025_4096=%llu b4097_65536=%llu b65537_plus=%llu\\r\\n",
          sequence, tid, kind ? "index" : "vertex", count,
          hist.bytes.load(std::memory_order_relaxed),
          hist.bins[0].load(std::memory_order_relaxed),
          hist.bins[1].load(std::memory_order_relaxed),
          hist.bins[2].load(std::memory_order_relaxed),
          hist.bins[3].load(std::memory_order_relaxed),
          hist.bins[4].load(std::memory_order_relaxed),
          hist.bins[5].load(std::memory_order_relaxed),
          hist.bins[6].load(std::memory_order_relaxed));
        write(line);
      }
      for (unsigned api = 0; api < kApis; ++api) {""")
    util_path.write_text(s, encoding="utf-8", newline="\n")
    edits[util_path.relative_to(ROOT).as_posix()] = {
        "before": hashlib.sha256(before.encode()).hexdigest(),
        "after": hashlib.sha256(s.encode()).hexdigest(),
    }

    server_path = BRIDGE / "src/server/main.cpp"
    before = server_path.read_text(encoding="utf-8")
    s = before
    # No RPC or API arguments changed. Scope begin includes record decoding and
    # resource/source checks; ends BEFORE the first DXVK Lock scope.
    for kind in ("Vertex", "Index"):
        label = f"IDirect3D{kind}Buffer9_Unlock"
        begin = f"      case {label}:\n      {{\n        GET_HND(pHandle);"
        start = f"""      case {label}:
      {{
        l4d2_api_wait::Span sourceCost(l4d2_api_wait::Metric::HostBufferPrepare);
        GET_HND(pHandle);"""
        s = once(s, begin, start)
        var = f"p{kind}Buffer"
        lock = (f"        void* pbData = nullptr;\n"
                f"        const auto lockResult = l4d2_api_wait::backend([&]() {{ return {var}->Lock")
        replacement = (f"        sourceCost.finish();\n"
                       f"        void* pbData = nullptr;\n"
                       f"        const auto lockResult = l4d2_api_wait::backend([&]() {{ return {var}->Lock")
        s = once(s, lock, replacement)
    # Replaces exactly the TWO Buffer copy sites, no Surface/Texture copies.
    copy = "        const bool copied = l4d2_upload::copyBuffer(pbData, data, SizeToLock);"
    if s.count(copy) != 2:
        raise RuntimeError(f"Expected two original Buffer copy calls, found {s.count(copy)}")
    s = s.replace(copy,
        """        const bool copied = [&]() {
          l4d2_api_wait::Span copyCost(l4d2_api_wait::Metric::HostBufferCopy);
          return l4d2_upload::copyBuffer(pbData, data, SizeToLock);
        }();""")
    # Called only after the original backend Unlock and error checks complete.
    # Deliberately do not alter the success/failure branch.
    for kind, next_case in (("Vertex", "IDirect3DVertexBuffer9_GetDesc:"),
                            ("Index", "IDirect3DIndexBuffer9_GetDesc:")):
        case_start = s.index(f"      case IDirect3D{kind}Buffer9_Unlock:")
        case_end = s.index(f"      case {next_case}", case_start)
        original = s[case_start:case_end]
        needle = "        break;\n      }\n"
        if original.count(needle) != 1:
            raise RuntimeError(f"Missing exact Host {kind} buffer success seam")
        modified = original.replace(needle,
            f"        l4d2_api_wait::hostBufferUploaded({'true' if kind == 'Index' else 'false'}, SizeToLock);\n" + needle)
        s = s[:case_start] + modified + s[case_end:]
    server_path.write_text(s, encoding="utf-8", newline="\n")
    edits[server_path.relative_to(ROOT).as_posix()] = {
        "before": hashlib.sha256(before.encode()).hexdigest(),
        "after": hashlib.sha256(s.encode()).hexdigest(),
    }
    MANIFEST.write_text(json.dumps(edits, indent=2) + "\n", encoding="utf-8")
    OUT.mkdir(parents=True, exist_ok=True)
    receipt = {
        "schema": "pscs-host-buffer-probe-1",
        "default_off": True,
        "runtime_semantics_unchanged": True,
        "metrics": ["host_buffer_prepare", "host_buffer_copy", "backend_call"],
        "upload_histogram": ["0", "1-64", "65-256", "257-1024",
                             "1025-4096", "4097-65536", "65537+"],
        "scope": "Host VB/IB Unlock only",
        "source_hashes": {key: edits[key] for key in
            (util_path.relative_to(ROOT).as_posix(),
             server_path.relative_to(ROOT).as_posix())},
    }
    (OUT / "manifest.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    print("PSCS_HOST_BUFFER_PROBE_PREPARED", json.dumps(receipt), flush=True)


if __name__ == "__main__":
    install()
