#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Source-locked actual C53 client32->Host64 staged live-S2/Stop/pool/negative-ACK test.
Build the REAL existing original queue, not a second transport or fake Backend Reset.
"""
import hashlib
import json
import shutil
from pathlib import Path
import prepare_m105_original_reply_process_fixture as parent

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"work/ipc-full-native"
SRC=ROOT/"tests/ipc-3.0/m105_original_reply_reset_fenced_x86_x64_queue.h"

def main():
    parent.main()  # reuses exactly original M C53 extracted+source-pinned native roles
    original=OUT/"ipc_transport.cpp"
    code=original.read_text(encoding="utf-8")
    old='#include "m105_original_reply_x86_x64_queue.h"'
    new='#include "m105_original_reply_reset_fenced_x86_x64_queue.h"'
    if code.count(old)!=1:
        raise RuntimeError("M105 cannot find exactly one original C53 native reply case include")
    original.write_text(code.replace(old,new),encoding="utf-8",newline="\n")
    shutil.copy2(SRC,OUT/SRC.name)
    manifest=OUT/"m105-original-production-fixture.json"
    data=json.loads(manifest.read_text(encoding="utf-8"))
    if data.get("schema")!="ldb.ipc3.m105.typed-original-client32-host64-actual.v1":
        raise RuntimeError("M105 Reset/S2 physical fixture no longer sourced from typed original Bridge")
    data["native_fixture_sha256"]=hashlib.sha256(SRC.read_bytes()).hexdigest()
    data["physical_original_source_stop_and_live_S2"]=True
    data["real_0xfffc_reply_still_S_FALSE_no_owning_Host_S3"]=True
    data["gameplay_tested"]=False
    manifest.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")
    print("M105_ORIGINAL_REAL_STOP_LIVE_S2_SFALSE_C53_PRODUCTION_SOURCE_PASS")
if __name__=="__main__":
    main()
