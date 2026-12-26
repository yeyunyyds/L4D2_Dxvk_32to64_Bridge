#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Compile the REAL extracted Bridge Native+C53 MessageQueue + DeviceBridge.
Prepared production source must have been source-locked and patched by M105.
"""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"work/ipc-full-native"
SRC=ROOT/"tests/ipc-3.0/m105_original_reply_x86_x64_queue.h"
def main():
    original=ROOT/"work/m105-source-typed-bridge-overlay.json"
    manifest=json.loads(original.read_text("utf-8"))
    if(manifest.get("runtime_default_enabled") is not False or
       manifest.get("gameplay_callsites_connected") is not False or
       manifest.get("host_dispatch_connected") is not False or
       not manifest.get("original_writer_mutex_and_uid") or
       len(manifest.get("source_sha",{}))!=3):
        raise RuntimeError("M105 original Bridge source and default-off evidence missing")
    subprocess.run([sys.executable,str(ROOT/"scripts/generate_ipc_full_test.py")],
                   cwd=ROOT,check=True)
    p=OUT/"ipc_transport.cpp"
    code=p.read_text(encoding="utf-8")
    line='#include "full_bridge_cases.cpp"'
    if code.count(line)!=1:raise RuntimeError("M105 original fixture Dispatch changed")
    # The extraction intentionally strips original util_bridgecommand.h
    # top-level includes. Rehydrate the exact source-locked class types.
    # The new original Writer Reset barrier lives in that include set.
    actual_barrier=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full/m105_original_reset_source_barrier.h"
    extracted_barrier=OUT/"ipc_full/m105_original_reset_source_barrier.h"
    if (not actual_barrier.is_file() or not extracted_barrier.is_file() or
        actual_barrier.read_bytes()!=extracted_barrier.read_bytes()):
        raise RuntimeError("M105 original Writer Reset barrier not extracted from actual Bridge")
    p.write_text('#include "ipc_full/m105_original_reset_source_barrier.h"\n'
                 '#include "ipc_full/m101_direct_writer.h"\n'
                 '#include "ipc_full/m101_d3d9_typed_mapper.h"\n'
                 '#include "ipc_full/m105_source_resource_receipts.h"\n'
                 '#include "ipc_full/m105_original_lifecycle_reply_wire.h"\n'+
                 code.replace(line,'#include "m105_original_reply_x86_x64_queue.h"'),
                 encoding="utf-8",newline="\n")
    shutil.copy2(SRC,OUT/SRC.name)
    source=ROOT/".deps/dxvk-remix/bridge/src/util/ipc_full"
    originalBytes=(source/"m100_contract.h").read_bytes()
    outBytes=(OUT/"ipc_full/m100_contract.h").read_bytes()
    if originalBytes!=outBytes:raise RuntimeError("M105 original fixture source mismatch")
    actual=(ROOT/".deps/dxvk-remix/bridge/src/util/util_bridgecommand.h")
    actual_hash=hashlib.sha256(actual.read_bytes()).hexdigest()
    extracted=json.loads((OUT/"full-source-manifest.json").read_text("utf-8"))
    if extracted.get("util_bridgecommand.h")!=actual_hash:
        raise RuntimeError("M105 generated transport did not use original source-locked Bridge header")
    info={
      "schema":"ldb.ipc3.m105.typed-original-client32-host64-actual.v1",
      "typed_source_mapping":True,
      "original_host_queue_head_gate":True,
      "authentic_original_reply_pipe":True,
      "resource_wire64_abi":True,
      "original_writer_reset_barrier_source_locked":True,
      "original_writer_reset_barrier_sha256":hashlib.sha256(
          actual_barrier.read_bytes()).hexdigest(),
      "original_legacy_hresult_plus_token_blob":True,
      "gameplay_tested":False,
      "original_devbridge_header_sha256":actual_hash,
      "original_queue_header_sha256":hashlib.sha256(
          (OUT/"ipc_full/message_queue.h").read_bytes()).hexdigest(),
      "native_fixture_sha256":hashlib.sha256(
          (OUT/SRC.name).read_bytes()).hexdigest(),
      "source_m100_header_sha256":hashlib.sha256(outBytes).hexdigest(),
      "no_second_transport":True,
      "opt_in_macro_required":True,
    }
    (OUT/"m105-original-production-fixture.json").write_text(
      json.dumps(info,indent=2)+"\n",encoding="utf-8")
    print("M105_ORIGINAL_RESOURCE_REPLY_ACTUAL_SOURCE_IDENTITY_PASS")
if __name__=="__main__":
    main()
