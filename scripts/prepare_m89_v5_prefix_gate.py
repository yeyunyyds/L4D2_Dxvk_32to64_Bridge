#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M89: avoid double x64 Host resource lookups for shader-less Native prefixes.

M88's independently proven quiet M74 backend remains the accepted retest
baseline. This experiment is a later, separately measured optimization.
"""
import hashlib,json,shutil
from prepare_pscs_bridge_adapter import ROOT,UTIL
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
HOST=UTIL.parent/"server/main.cpp"
SOURCE=ROOT/"experiments/ipc-3.0/core/m89_v5_prefix_gate.h"
TARGET=UTIL/"ipc_full/m89_v5_prefix_gate.h"
OUT=ROOT/"work/m89-v5-prefix-gate"
def once(text,old,new):
    n=text.count(old)
    if n!=1:raise RuntimeError("M89 source-drift "+str(n)+" "+old[:100])
    return text.replace(old,new,1)
def patch(text):
    text=once(text,'#include "ipc_full/m80_host_shader_snapshot.h"',
          '#include "ipc_full/m80_host_shader_snapshot.h"\n'
          '#include "ipc_full/m89_v5_prefix_gate.h"')
    text=once(text,
       """        bool m80Selected=m80Active &&
          ldb_m80::build(blockBytes,byteCount,count,gpD3DResources,""",
       """        // M89 header-only candidate scan: no duplicate Host resource
        // map lookups on the large majority of shader-less v4 prefixes.
        // M80::build / DXVK still validate every actual v5 batch.
        bool m80Selected=m80Active &&
          ldb_m89::eligible(blockBytes,byteCount,count) &&
          ldb_m80::build(blockBytes,byteCount,count,gpD3DResources,""")
    if ("M85_NATIVE_RECEIVER_ROUTE_SESSION" not in text or
        "M74_REAL_HOST_POST_RESET_V4_NONNULL_TEXTURE_DRAW_CONSUMED" in text):
        raise ValueError("M89 requires actual M88 quiet Host and M85 proof")
    return text
def main():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    key=HOST.relative_to(ROOT).as_posix()
    old=HOST.read_text(encoding="utf-8")
    previous=hashlib.sha256(old.encode("utf-8")).hexdigest()
    if manifest.get(key,{}).get("after")!=previous:
        raise RuntimeError("M89 Host not source-locked by M88")
    if TARGET.exists():raise RuntimeError("M89 header already exists")
    new=patch(old)
    shutil.copyfile(SOURCE,TARGET)
    HOST.write_text(new,encoding="utf-8",newline="\n")
    manifest[key]["after"]=hashlib.sha256(new.encode("utf-8")).hexdigest()
    key2=TARGET.relative_to(ROOT).as_posix()
    manifest[key2]={"before":hashlib.sha256(b"").hexdigest(),
                    "after":hashlib.sha256(TARGET.read_bytes()).hexdigest()}
    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps(
        {"host":key,"before":previous,"after":manifest[key]["after"],
         "added_header":manifest[key2]["after"],
         "actual_game_speedup_verified":False},indent=2)+"\n",
        encoding="utf-8")
    print("M89_REAL_HOST_V5_NON_SHADER_PREFIX_DOUBLE_MAP_LOOKUP_AVOIDED_SOURCE_PASS")
if __name__=="__main__":main()
