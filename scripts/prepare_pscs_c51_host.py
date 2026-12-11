#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C51: enhance optional C50 borrowed Host reader with source resource-ID
resolution and x64 same-process DXVK ABI v3, preserving original IPC bytes.

No game-facing x86 pointer crosses the IPC boundary; the Host snapshots
each UNIQUE resource handle once per matched Native Draw batch.
"""
from pathlib import Path
import hashlib,json,shutil
from prepare_pscs_bridge_adapter import ROOT,UTIL,once

SRC=ROOT/"experiments/ipc-3.0/dxvk-direct"
OUT=ROOT/"work/pscs-c51-host"
def patch():
    manifestPath=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
    manifest=json.loads(manifestPath.read_text(encoding="utf-8"))
    changes={}
    def amend(path,from_,to):
        previous=path.read_text(encoding="utf-8")
        key=path.relative_to(ROOT).as_posix()
        if manifest.get(key,{}).get("after")!=hashlib.sha256(previous.encode()).hexdigest():
            raise ValueError("C51 refuses unmatched C50 source "+key)
        modified=once(previous,from_,to)
        path.write_text(modified,encoding="utf-8",newline="\n")
        manifest[key]["after"]=hashlib.sha256(modified.encode()).hexdigest()
        changes[key]=manifest[key]
    queue=UTIL/"ipc_full/message_queue.h"
    amend(queue,"""h.opcode!=Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive) ||""",
      """h.opcode!=Commands::IDirect3DDevice9Ex_DrawIndexedPrimitive &&
            h.opcode!=Commands::IDirect3DDevice9Ex_SetStreamSource &&
            h.opcode!=Commands::IDirect3DDevice9Ex_SetIndices &&
            h.opcode!=Commands::IDirect3DDevice9Ex_SetVertexShader &&
            h.opcode!=Commands::IDirect3DDevice9Ex_SetPixelShader) ||""")
    server=UTIL.parent/"server/main.cpp"
    amend(server,'#include "ipc_full/c50_bridge_receiver.h"',
      '#include "ipc_full/c50_bridge_receiver.h"\n#include "ipc_full/c51_bridge_receiver.h"')
    substitutions=[
      ("static const bool c50Requested=[]","static const bool c51Requested=[]"),
      ('GetEnvironmentVariableA("LDB_C50_DXVK_DRAW"','GetEnvironmentVariableA("LDB_C51_DXVK_RESOURCES"'),
      ("if(c50Requested && !l4d2_api_wait::enabled","if(c51Requested && !l4d2_api_wait::enabled"),
      ("const int c50=DeviceBridge::drainNativeDxvkBatch(","const int c51=DeviceBridge::drainNativeDxvkBatch("),
      ("reinterpret_cast<ldb_c50::QueryV2>(","reinterpret_cast<ldb_c51::QueryV3>("),
      ('GetProcAddress(ghModule,"LdbDxvkQueryDrawBatchV2")',
       'GetProcAddress(ghModule,"LdbDxvkQueryResourceDrawBatchV3")'),
      ("query(ldb_c50::Abi,ldb_c50::ProtocolFingerprint)",
       "query(ldb_c51::Abi,ldb_c51::Fingerprint)"),
      ("ldb_c50::compatible(receiver)","ldb_c51::compatible(receiver)"),
      ("count>ldb_c50::MaxRecords","count>ldb_c51::MaxRecords"),
      ("std::array<ldb_c50::PerRecordResult,ldb_c50::MaxRecords>",
       "std::array<ldb_c51::PerRecordResult,ldb_c51::MaxRecords>"),
      ("ldb_c50::Status::Ok","ldb_c51::Status::Ok"),
      ("ldb_c50::Status::WrongDevice","ldb_c51::Status::WrongDevice"),
      ("ldb_c50::Status::Unsupported","ldb_c51::Status::Unsupported"),
      ("ldb_c50::Status::BadInput","ldb_c51::Status::BadInput"),
      ('"pscs-c50-draw"','"pscs-c51-resource"'),
      ("if(c50<0)break;\n      if(c50>0)continue;",
       "if(c51<0)break;\n      if(c51>0)continue;"),
    ]
    for before,after in substitutions:
        amend(server,before,after)
    seam="""        uint32_t executed=0;
        const auto status=receiver->submit(found->second,first.object,
          blockBytes,byteCount,count,results.data(),results.size(),&executed);"""
    replacement=r"""        // Build the SIDE-CAR table from Host-local x64 maps ONCE PER
        // DISTINCT (resource-id, type) before invoking DXVK; neither
        // cross-process pointers nor extra D3D9 Setter COM calls are used.
        std::array<ldb_c51::ResourceRef,ldb_c51::MaxRefs> refs{};
        uint32_t refCount=0;
        uint32_t pos=0;
        for(uint32_t i=0;i<count;++i) {
          pscs_core::Header h{};
          std::memcpy(&h,blockBytes+pos,sizeof(h));
          uint32_t body[6]{};
          std::memcpy(body,blockBytes+pos+sizeof(h),h.bytes);
          pos+=uint32_t(sizeof(h))+h.bytes;
          const uint32_t type=ldb_c51::resourceKind(h.opcode);
          if(!type)continue;
          const uint32_t id=ldb_c51::resourceId(h.opcode,body);
          if(!id)continue; // D3D9 null binder is legal.
          bool known=false;
          for(uint32_t j=0;j<refCount;++j)
            if(refs[j].id==id && refs[j].kind==type) {known=true;break;}
          if(known)continue;
          if(refCount>=refs.size())return 0; // no execution, scalar fallback
          IUnknown* pointer=nullptr;
          if(type==ldb_c51::VertexBuffer || type==ldb_c51::IndexBuffer) {
            const auto it=gpD3DResources.find(id);
            if(it==gpD3DResources.end()||!it->second)return 0;
            pointer=static_cast<IUnknown*>(it->second);
          } else if(type==ldb_c51::VertexProgram) {
            const auto it=gpD3DVertexShaders.find(id);
            if(it==gpD3DVertexShaders.end()||!it->second)return 0;
            pointer=static_cast<IUnknown*>(it->second);
          } else if(type==ldb_c51::PixelProgram) {
            const auto it=gpD3DPixelShaders.find(id);
            if(it==gpD3DPixelShaders.end()||!it->second)return 0;
            pointer=static_cast<IUnknown*>(it->second);
          } else return 0;
          refs[refCount++]={id,type,pointer};
        }
        uint32_t executed=0;
        const auto status=receiver->submit(found->second,first.object,
          blockBytes,byteCount,count,refs.data(),refCount,
          results.data(),results.size(),&executed);"""
    amend(server,seam,replacement)
    target=UTIL/"ipc_full/c51_bridge_receiver.h"
    if target.exists():raise RuntimeError("C51 Host sidecar already applied")
    shutil.copyfile(SRC/"c51_bridge_receiver.h",target)
    key=target.relative_to(ROOT).as_posix()
    manifest[key]={"before":hashlib.sha256(b"").hexdigest(),
                   "after":hashlib.sha256(target.read_bytes()).hexdigest()}
    changes[key]=manifest[key]
    manifestPath.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps(changes,indent=2)+"\n",encoding="utf-8")
    print("C51_HOST_RESOURCE_SNAPSHOT_INTO_DXVK_OVERLAY_PASS",len(changes))
if __name__=="__main__":
    patch()
