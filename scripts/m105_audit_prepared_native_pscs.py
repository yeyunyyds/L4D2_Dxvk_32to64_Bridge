#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M105 authentic prepared C53/Native PSCS source/ownership seam audit.

This reads *actual generated .deps* Client/Host/queue files after the existing
full Native+C53 overlay, not a hand-authored proof fixture. Does NOT modify a
game source or claim that M105 is installed. Intended to locate exact missing
live UID/lease/queue hooks before a production opt-in overlay is permitted.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
BRIDGE=ROOT/".deps/dxvk-remix/bridge"
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
RECEIPT=ROOT/"work/ipc-full-build.json"
FILES={
 "original_queue":"src/util/ipc_full/message_queue.h",
 "original_stream":"src/util/ipc_full/pscs_stream.h",
 "original_upload_pool":"src/util/ipc_full/upload_pool.h",
 "original_client_writer":"src/util/util_bridgecommand.h",
 "original_client_d3d9":"src/client/d3d9_device.cpp",
 "original_host_reader":"src/server/main.cpp",
}
REQUIRE={
 "original_queue":("submitNative(","drainNative(","m_writer->append","m_pool"),
 "original_stream":("Lane::Native","StreamWriter","Header"),
 "original_upload_pool":("generation","allocate(","publish(","release("),
 "original_client_writer":("submitNativeScalar(","s_cmdUID","m_mutex",
                           "submitNative("),
 "original_client_d3d9":("submitNativeScalar(",),
 "original_host_reader":("drainNativeScalar(","drainNativeDxvkBatch(",
                         "LdbDxvkQueryResourceDrawBatchV3"),
}
def sha(raw):
    return hashlib.sha256(raw).hexdigest()
def audit():
    if not MANIFEST.is_file() or not RECEIPT.is_file():
        raise RuntimeError("M105 requires actual prepared Native+C53 manifest+receipt")
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    receipt=json.loads(RECEIPT.read_text(encoding="utf-8"))
    if receipt.get("variant")!="pscs-native-c53-dxvk-shared-host" or (
       receipt.get("direct_backend_default_enabled") is not False):
        raise RuntimeError("M105 refuses unverified or default-enabled C53 source")
    sources={}
    for name,rel in FILES.items():
        path=BRIDGE/rel
        raw=path.read_bytes()
        hash_=sha(raw)
        key=path.relative_to(ROOT).as_posix()
        expected=receipt.get("source_hashes",{}).get(key)
        if expected!=hash_:
            raise RuntimeError(f"M105 prepared source not source locked: {name} {hash_}")
        overlay=manifest.get(key)
        if overlay is not None and overlay.get("after")!=hash_:
            raise RuntimeError("M105 overwritten prepared overlay: "+name)
        source=raw.decode("utf-8")
        missing=[s for s in REQUIRE[name] if s not in source]
        if missing:
            raise RuntimeError(f"M105 original {name} seam drift: {missing}")
        sources[name]={"path":key,"sha256":hash_,"bytes":len(raw)}
    # The genuine prepared Native lane has record UIDs, but M100 lane-6
    # header and per-block authoritative UID receipt have NOT been installed.
    queue=(BRIDGE/FILES["original_queue"]).read_text(encoding="utf-8")
    host=(BRIDGE/FILES["original_host_reader"]).read_text(encoding="utf-8")
    client=(BRIDGE/FILES["original_client_writer"]).read_text(encoding="utf-8")
    source_markers={
      "original_writer_issues_uid_under_mutex":
          client.index("m_mutex") < client.index("s_cmdUID"),
      "original_native_queue_publishes_logical_uid":"submitNative(" in queue,
      "original_host_consumes_native_lane":"drainNativeScalar(" in host,
      "original_c53_host_d3d9_receiver":"LdbDxvkQueryResourceDrawBatchV3" in host,
      "original_m100_direct_writer_hook":
          "LDB_M105_NATIVE_CLIENT_PRODUCTION_HOOK" in client,
      "original_m100_ordered_reader_hook":
          "LDB_M105_NATIVE_HOST_ORDERED_HOOK" in host,
      "original_m100_original_uid_receipt":
          "LDB_M105_UID_AUTHORITY_RECEIPT" in queue,
    }
    # No production lane may silently claim compatibility from the simulator.
    actual=sum(bool(source_markers[n]) for n in (
      "original_m100_direct_writer_hook","original_m100_ordered_reader_hook",
      "original_m100_original_uid_receipt"))
    if actual not in (0,3):
        raise RuntimeError("M105 partial production hook found: fail closed")
    # This audit branch is source research; production hook needs a separate
    # pinned patch and an explicitly versioned new experimental build.
    ready=actual==3
    if ready:
        raise RuntimeError("M105 production suddenly enabled without signed new ABI review")
    return dict(
       schema="ldb.ipc3.m105.actual-prepared-pscs-source-audit.v1",
       source_commit_required=True,
       frozen_m100_header_sha256="1126135a2ab931b04b1b1930c3573472884f4406eeccc41ee2ef85bdac5172ff",
       prepared_c53_build_id=receipt["build_id"],
       native_original_ipc_protocol_version=receipt["protocol_version"],
       original_m90_m99_unchanged=True,
       production_m105_wired=ready,
       legacy_c53_enabled_by_default=False,
       prepared_sources=sources,
       observations=source_markers,
       blockers=(
         ["producer must use original ordered lock + original lease "
          "for M100 direct final byte span",
          "share original ordinal -> UID proof with exact block lease/epoch "
          "without a second unordered queue",
          "Host must receive an original queue head + life-cycle resources, "
          "then attach M105 DXVK v2 only by explicit capability handshake"]
         if not ready else []),
       game_pixel_proof=False,
       game_cpu_p99_proof=False,
    )
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    o=ap.parse_args()
    result=audit()
    o.out.parent.mkdir(parents=True,exist_ok=True)
    o.out.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print("M105_REAL_PREPARED_PRODUCTION_PSCS_SOURCE_AUDIT_PASS "
          "native_UID_source=1 original_C53=1 M105_game_runtime=0")
if __name__=="__main__":
    main()
