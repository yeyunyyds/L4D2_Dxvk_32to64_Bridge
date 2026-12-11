#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Freeze C46 explicitly opt-in Host-only DXVK receiver identity."""
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
RECEIPT=ROOT/"work/ipc-full-build.json"
RECEIVER=".deps/dxvk-remix/bridge/src/util/ipc_full/c45_bridge_receiver.h"
SERVER=".deps/dxvk-remix/bridge/src/server/main.cpp"
QUEUE=".deps/dxvk-remix/bridge/src/util/ipc_full/message_queue.h"
BRIDGE=".deps/dxvk-remix/bridge/src/util/util_bridgecommand.h"
SWITCH="LDB_PSCS_C46_HOST_DIRECT=1"

def freeze(receipt:dict,files:dict)->dict:
    if receipt.get("variant")!="pscs-native" or receipt.get("gameplay_validated"):
        raise ValueError("C46 must derive only from unvalidated PSCS Native")
    protocol=receipt.get("protocol_source_sha256","")
    if len(protocol)!=64 or any(c not in "0123456789abcdef" for c in protocol):
        raise ValueError("C46 invalid frozen protocol digest")
    sources=receipt.get("source_hashes",{})
    for name in (RECEIVER,SERVER,QUEUE,BRIDGE):
        content=files.get(name)
        if content is None or sources.get(name)!=hashlib.sha256(content).hexdigest():
            raise ValueError("C46 frozen source mismatch: "+name)
    if b"drainNativeDxvkBatch" not in files[SERVER] or b"drainNativeDxvkBatch" not in files[QUEUE]:
        raise ValueError("C46 Host batch implementation absent")
    if b"LdbDxvkQueryBatchV1" not in files[SERVER]:
        raise ValueError("C46 DXVK capability negotiation absent")
    if b"LDB_PSCS_C46_HOST_DIRECT" not in files[BRIDGE]:
        raise ValueError("C46 sole reader gate absent")
    ident=hashlib.sha256((receipt["protocol_source_sha256"]+"|"+SWITCH+
         "|host64-only|LdbDxvkQueryBatchV1").encode()).hexdigest()
    result=dict(receipt)
    result.update(variant="pscs-native-c46-dxvk-host",
       build_id="ldb-pscs-c46-host+"+ident[:16],
       host_direct_compile_definition=SWITCH,
       host_direct_runtime_toggle="LDB_C46_DXVK_DIRECT=1",
       dxvk_receiver_abi="LdbDxvkQueryBatchV1",
       dxvk_receiver_protocol_fingerprint="0xC4506963",
       direct_backend_default_enabled=False,
       game_tested=False,gameplay_validated=False,release_version=None,
       install_document="docs/IPC-3.0-CANDIDATE46-HOST-INTEGRATION.md")
    return result

def main():
    receipt=json.loads(RECEIPT.read_text(encoding="utf-8"))
    rootfiles={key:(ROOT/key).read_bytes() for key in (RECEIVER,SERVER,QUEUE,BRIDGE)}
    new=freeze(receipt,rootfiles)
    RECEIPT.write_text(json.dumps(new,indent=2)+"\n",encoding="utf-8")
    print("C46_FROZEN_HOST_RECEIPT_PASS",new["build_id"])

if __name__=="__main__":
    main()
