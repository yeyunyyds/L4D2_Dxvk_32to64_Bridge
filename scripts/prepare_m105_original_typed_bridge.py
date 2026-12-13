#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Stage a default-OFF typed D3D9 mapper on the ACTUAL prepared DeviceBridge.

Run AFTER prepare_pscs_m105_original_upload_transport.py. Applies to disposable
.deps/dxvk-remix/bridge ONLY; never edits game sources or stable repositories.
No gameplay callsite/Host runtime dispatch is installed by this overlay.
"""
import hashlib
import json
from pathlib import Path
from prepare_pscs_bridge_adapter import ROOT, UTIL, once

M105=ROOT/"experiments/ipc-3.0/direct-span"
DEST=UTIL/"ipc_full"
CLIENT=UTIL/"util_bridgecommand.h"
PREV=ROOT/"work/m105-original-pscs-transport-overlay.json"
OUT=ROOT/"work/m105-source-typed-bridge-overlay.json"
# Git blob SHA pins; unchanged S2 canonical mapper and experimental typed method.
EXPECTED_MAPPER="c09efc7d14d253a86cb14a2abda3f71fe055dd93"
EXPECTED_TYPED="d29c7cf1908e0c034d474aad43e2b1aef53851a2"
EXPECTED_M101="7f19b983a0332e611199b60f849703bcc5d275d2"
EXPECTED_RECEIPTS="947dbe9c2d367c9e7f118041bb539cb690033b77"

def sha(b):return hashlib.sha256(b).hexdigest()
def gitblob(b):
    return hashlib.sha1(b"blob "+str(len(b)).encode()+b"\0"+b).hexdigest()
def load_bytes(path):
    return path.read_bytes().replace(b"\r\n",b"\n")
def main():
    receipt=json.loads(PREV.read_text(encoding="utf-8"))
    assert receipt["uses_original_stream_writer_fifo"]
    assert receipt["uses_original_upload_pool"]
    assert receipt["runtime_hook_compiled_by_default"] is False
    assert receipt["gameplay_callsites_connected"] is False
    assert receipt["host_dispatch_connected"] is False
    assert receipt["m101_original_import_git_sha"]==EXPECTED_M101
    key=CLIENT.relative_to(ROOT).as_posix()
    original=CLIENT.read_bytes()
    if sha(original)!=receipt["source_sha"][key]["after"]:
        raise RuntimeError("M105 original DeviceBridge base drift")
    mapper=load_bytes(M105/"m101_d3d9_typed_mapper.h")
    typed=load_bytes(M105/"m105_original_typed_bridge_methods.inl")
    receipts=load_bytes(M105/"m105_source_resource_receipts.h")
    if gitblob(mapper)!=EXPECTED_MAPPER or gitblob(typed)!=EXPECTED_TYPED or gitblob(receipts)!=EXPECTED_RECEIPTS:
        raise RuntimeError("S2 typed contract / M105 source snippet changed")
    existing=DEST/"m101_direct_writer.h"
    # Original transport's staged Writer must be present; do NOT overwrite it.
    ekey=existing.relative_to(ROOT).as_posix()
    if sha(existing.read_bytes())!=receipt["source_sha"][ekey]["after"]:
        raise RuntimeError("M105 original queue-zero Writer overlay drift")
    target=DEST/"m101_d3d9_typed_mapper.h"
    if target.exists():raise RuntimeError("typed mapper already staged")
    target.write_bytes(mapper)
    rtarget=DEST/"m105_source_resource_receipts.h"
    if rtarget.exists():raise RuntimeError("resource receipts already staged")
    rtarget.write_bytes(receipts)
    txt=original.decode("utf-8")
    txt=once(txt,'#include "ipc_full/m101_direct_writer.h"',
       '#include "ipc_full/m101_direct_writer.h"\n'
       '#include "ipc_full/m101_d3d9_typed_mapper.h"')
    # The official M105 method still exists. The new one is added INSIDE
    # the real DeviceBridge class and compiles only with experimental flag.
    txt=once(txt,"  static Result m105SubmitOriginalDirect(",
             typed.decode("utf-8")+"\n  static Result m105SubmitOriginalDirect(")
    if txt.count("static Result m105SubmitOriginalTyped(")!=1:
        raise RuntimeError("new method missing/duplicated")
    CLIENT.write_text(txt,encoding="utf-8",newline="\n")
    OUT.parent.mkdir(parents=True,exist_ok=True)
    OUT.write_text(json.dumps({
      "schema":"ldb.ipc3.m105.actual-original-typed-client.v1",
      "original_source_locked":True,
      "original_writer_mutex_and_uid":True,
      "mapper_git_blob_sha":EXPECTED_MAPPER,
      "typed_method_git_blob_sha":EXPECTED_TYPED,
      "resource_receipts_git_blob_sha":EXPECTED_RECEIPTS,
      "original_writer_git_blob_sha":EXPECTED_M101,
      "new_or_modified_ipc_queues":0,
      "gameplay_callsites_connected":False,
      "host_dispatch_connected":False,
      "runtime_default_enabled":False,
      "source_sha":{key:{"before":sha(original),"after":sha(CLIENT.read_bytes())},
        target.relative_to(ROOT).as_posix():{"before":None,"after":sha(mapper)},
        rtarget.relative_to(ROOT).as_posix():{"before":None,"after":sha(receipts)}}
    },sort_keys=True,indent=2)+"\n",encoding="utf-8")
    print("M105_ACTUAL_TYPED_DEVICEBRIDGE_STAGED_PASS source_uid=original "
          "mapper=S2 same_lock=1 game_hook=0 host_dispatch=0 default_off=1")
if __name__=="__main__":main()
