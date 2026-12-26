#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C50: only the experimental x64 Host forwards a borrowed state->Draw prefix
to DXVK ABI v2. The same original reader/credit/reply machinery remains.
Apply AFTER C46 Host overlay, never to default/production builds.
"""
from pathlib import Path
import hashlib,json,shutil
from prepare_pscs_bridge_adapter import ROOT,UTIL,once

SRC=ROOT/"experiments/ipc-3.0/dxvk-direct"
OUT=ROOT/"work/pscs-c50-host"

def overlay():
    manifestpath=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
    manifest=json.loads(manifestpath.read_text(encoding="utf-8"))
    edits={}
    def amend(path,needle,replacement):
        s=path.read_text(encoding="utf-8")
        key=path.relative_to(ROOT).as_posix()
        if manifest.get(key,{}).get("after")!=hashlib.sha256(s.encode()).hexdigest():
            raise RuntimeError("C50 refuses unmatched C46 prepared source "+key)
        changed=once(s,needle,replacement)
        path.write_text(changed,encoding="utf-8",newline="\n")
        manifest[key]["after"]=hashlib.sha256(changed.encode()).hexdigest()
        edits[key]=manifest[key]

    queue=UTIL/"ipc_full/message_queue.h"
    amend(queue,"uint32_t cursor=start,n=0,owner=0;",
      "uint32_t cursor=start,n=0,owner=0;\n      bool c50HasDraw=false;")
    amend(queue,
      """(h.opcode!=Commands::IDirect3DDevice9Ex_SetRenderState &&
            h.opcode!=Commands::IDirect3DDevice9Ex_SetSamplerState) ||""",
      """(h.opcode!=Commands::IDirect3DDevice9Ex_SetRenderState &&
            h.opcode!=Commands::IDirect3DDevice9Ex_SetSamplerState &&
            h.opcode!=Commands::IDirect3DDevice9Ex_DrawPrimitive &&
            h.opcode!=Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive) ||""")
    amend(queue,"if(!n)owner=h.object;",
      """if(h.opcode==Commands::IDirect3DDevice9Ex_DrawPrimitive ||
           h.opcode==Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive)
          c50HasDraw=true;
        if(!n)owner=h.object;""")
    amend(queue,"if(n<2)return 0; // one call is cheaper on the existing path",
      """// The C50 ABI is deliberately a Draw-containing slice. Even a
      // single Draw is accepted; state-only prefixes stay on old path.
      if(!c50HasDraw)return 0;""")

    server=UTIL.parent/"server/main.cpp"
    amend(server,
      '#include "ipc_full/c45_bridge_receiver.h"',
      '#include "ipc_full/c45_bridge_receiver.h"\n#include "ipc_full/c50_bridge_receiver.h"')
    # Only C46-injected paths contain these exact strings, so baseline
    # ordinary server switch and native scalar handler are untouched.
    replacements=[
      ("static const bool c46Requested=[]","static const bool c50Requested=[]"),
      ('GetEnvironmentVariableA("LDB_C46_DXVK_DIRECT"',
       'GetEnvironmentVariableA("LDB_C50_DXVK_DRAW"'),
      ("if(c46Requested && !l4d2_api_wait::enabled",
       "if(c50Requested && !l4d2_api_wait::enabled"),
      ("const int c46=DeviceBridge::drainNativeDxvkBatch(",
       "const int c50=DeviceBridge::drainNativeDxvkBatch("),
      ("reinterpret_cast<ldb_c45::QueryV1>(",
       "reinterpret_cast<ldb_c50::QueryV2>("),
      ('GetProcAddress(ghModule,"LdbDxvkQueryBatchV1")',
       'GetProcAddress(ghModule,"LdbDxvkQueryDrawBatchV2")'),
      ("query(ldb_c45::Abi,ldb_c45::ProtocolFingerprint)",
       "query(ldb_c50::Abi,ldb_c50::ProtocolFingerprint)"),
      ("ldb_c45::compatible(receiver)","ldb_c50::compatible(receiver)"),
      ("count>ldb_c45::MaxRecords","count>ldb_c50::MaxRecords"),
      ("std::array<ldb_c45::PerRecordResult,ldb_c45::MaxRecords>",
       "std::array<ldb_c50::PerRecordResult,ldb_c50::MaxRecords>"),
      ("ldb_c45::Status::Ok","ldb_c50::Status::Ok"),
      ("ldb_c45::Status::WrongDevice","ldb_c50::Status::WrongDevice"),
      ("ldb_c45::Status::Unsupported","ldb_c50::Status::Unsupported"),
      ("ldb_c45::Status::BadInput","ldb_c50::Status::BadInput"),
      ('"pscs-c46-dxvk"','"pscs-c50-draw"'),
      ("if(c46<0)break;\n      if(c46>0)continue;",
       "if(c50<0)break;\n      if(c50>0)continue;"),
    ]
    for a,b in replacements:
        amend(server,a,b)
    path=UTIL/"ipc_full/c50_bridge_receiver.h"
    if path.exists():raise RuntimeError("C50 Host header already exists")
    shutil.copyfile(SRC/"c50_bridge_receiver.h",path)
    key=path.relative_to(ROOT).as_posix()
    manifest[key]={"before":hashlib.sha256(b"").hexdigest(),
                   "after":hashlib.sha256(path.read_bytes()).hexdigest()}
    edits[key]=manifest[key]
    manifestpath.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps(edits,indent=2)+"\n",encoding="utf-8")
    print("C50_HOST_DIRECT_DRAW_OPTIONAL_OVERLAY_PASS",len(edits),"no default changes")

if __name__=="__main__":
    overlay()
