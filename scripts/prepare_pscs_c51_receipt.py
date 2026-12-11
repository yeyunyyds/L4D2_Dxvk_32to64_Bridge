#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C51 fail-closed, non-releasable matched x64 Host + DXVK Resource Draw ABI v3."""
import hashlib,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RECEIPT=ROOT/"work/ipc-full-build.json"
BASE=".deps/dxvk-remix/bridge/"
SOURCE=tuple(BASE+p for p in
    ("src/util/ipc_full/c45_bridge_receiver.h",
     "src/util/ipc_full/c50_bridge_receiver.h",
     "src/util/ipc_full/c51_bridge_receiver.h",
     "src/server/main.cpp",
     "src/util/ipc_full/message_queue.h",
     "src/util/util_bridgecommand.h"))
HOST_DIRECT="LDB_PSCS_C46_HOST_DIRECT=1"

def freeze(receipt,files):
    if receipt.get("variant")!="pscs-native" or receipt.get("gameplay_validated") is not False:
        raise ValueError("C51 must derive from a fresh unvalidated Native source")
    protocol=receipt.get("protocol_source_sha256","")
    if len(protocol)!=64 or any(ch not in "0123456789abcdef" for ch in protocol):
        raise ValueError("C51 protocol hash mismatch")
    sources=receipt.get("source_hashes",{})
    for key in SOURCE:
        if key not in files or sources.get(key)!=hashlib.sha256(files[key]).hexdigest():
            raise ValueError("C51 source not frozen "+key)
    host=files[BASE+"src/server/main.cpp"]
    queue=files[BASE+"src/util/ipc_full/message_queue.h"]
    if (b"LdbDxvkQueryResourceDrawBatchV3" not in host or
        b'LDB_C51_DXVK_RESOURCES' not in host or
        b"c50HasDraw" not in queue or
        b"drainNativeDxvkBatch" not in queue or
        b"gpD3DResources.find" not in host or b"gpD3DVertexShaders.find" not in host):
        raise ValueError("C51 Host-local resource snapshot path absent")
    identity=hashlib.sha256((protocol+"|C51|native+Resource+Draw|host64|"+
        "LdbDxvkQueryResourceDrawBatchV3").encode()).hexdigest()
    result=dict(receipt)
    result.update(variant="pscs-native-c51-dxvk-resource-host",
        build_id="ldb-pscs-c51-resource+"+identity[:16],
        host_direct_compile_definition=HOST_DIRECT,
        host_direct_runtime_toggle="LDB_C51_DXVK_RESOURCES=1",
        dxvk_receiver_abi="LdbDxvkQueryResourceDrawBatchV3",
        dxvk_receiver_protocol_fingerprint="0xC5106963",
        direct_backend_default_enabled=False,
        supports_native_draw=True,
        supports_resource_snapshot=True,
        dxvk_custom_build_required=True,
        game_tested=False,gameplay_validated=False,release_version=None,
        install_document="docs/IPC-3.0-CANDIDATE51-RESOURCE-DRAW.md")
    return result

def main():
    receipt=json.loads(RECEIPT.read_text(encoding="utf-8"))
    files={key:(ROOT/key).read_bytes() for key in SOURCE}
    frozen=freeze(receipt,files)
    RECEIPT.write_text(json.dumps(frozen,indent=2)+"\n",encoding="utf-8")
    print("C51_MATCHED_HOST_RESOURCE_RECEIPT_PASS",frozen["build_id"])
if __name__=="__main__":
    main()
