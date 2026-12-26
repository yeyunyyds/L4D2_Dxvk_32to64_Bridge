#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C66 optional real x64 Host upload coalescer AFTER the passing C63 overlay.

Only the x64 Host receives this transform. Default-off C63 remains exactly
the already validated 152-logical-writes/8-submits path. The upstream
x86 IPC protocol and all original Bridge/DXVK v3-v5 interfaces are unchanged.
"""
from pathlib import Path
import hashlib,json,shutil
from prepare_pscs_bridge_adapter import ROOT,UTIL,once

SOURCE=ROOT/"experiments/ipc-3.0/dxvk-direct"
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
OUT=ROOT/"work/pscs-c66-host"

def do():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    server=UTIL.parent/"server/main.cpp"
    key=server.relative_to(ROOT).as_posix()
    original=server.read_text(encoding="utf-8")
    if manifest.get(key,{}).get("after")!=hashlib.sha256(
            original.encode()).hexdigest():
        raise RuntimeError("C66 refuses non-C63 pinned Host source")

    s=once(original,'#include "ipc_full/c63_host_upload_queue.h"',
         '#include "ipc_full/c63_host_upload_queue.h"\n'
         '#include "ipc_full/c65_discard_patch_coalescer.h"')
    s=once(s,"  ldb_c63::Pending c63Pending;",
       """  // Only enable 19-to-2 optimization when the already-proven C63
  // Client batching path is also explicitly enabled. Never auto-enable.
  const bool c66Requested=c63Requested && [] {
    char flag[4]{};
    return GetEnvironmentVariableA("LDB_C66_MERGE_UPLOAD_V5",flag,
      sizeof(flag))==1 && flag[0]=='1';
  }();
  const bool c66Proof=[] {
    char flag[4]{};
    return GetEnvironmentVariableA("LDB_C66_HOST_PROOF",flag,
      sizeof(flag))==1 && flag[0]=='1';
  }();
  uint64_t c66OriginalWrites=0,c66ActualWrites=0;
  uint64_t c66OriginalBytes=0,c66ActualBytes=0;
  uint64_t c66MergedBatches=0,c66FallbackBatches=0;
  uint64_t c66MergeQpcTicks=0,c66DxvkQpcTicks=0;
  ldb_c63::Pending c63Pending;""")
    before="""      [&](const ldb_c62::Update* updates,uint32_t n,uint32_t* executed){
        std::array<ldb_c62::Result,ldb_c62::MaxUpdates> results{};
        const auto status=receiver->submit(device,1u,updates,n,
          results.data(),static_cast<uint32_t>(results.size()),executed);
        if(status==ldb_c62::Status::Ok) {
          for(uint32_t i=0;i<n;++i)
            if(results[i].id!=updates[i].id ||
               FAILED(static_cast<HRESULT>(results[i].hresult)))
              return ldb_c62::Status::PartialFailure;
        }
        return status;
      });"""
    after=r"""      [&](const ldb_c62::Update* updates,uint32_t n,uint32_t* executed) {
        // C66: original C63 queue resolves all Host-local COM pointers
        // BEFORE this callback. All input byte spans are owned by its
        // stable byte arena, never by a borrowed x86 IPC buffer.
        LARGE_INTEGER c66MergeStart{},c66MergeEnd{},c66SubmitEnd{};
        if(c66Requested)QueryPerformanceCounter(&c66MergeStart);
        const ldb_c62::Update* actual=updates;
        uint32_t actualCount=n;
        std::vector<ldb_c65::Output> merged;
        std::array<ldb_c62::Update,ldb_c62::MaxUpdates> compact{};
        if(c66Requested && n>1) {
          std::array<ldb_c65::Input,ldb_c62::MaxUpdates> input{};
          for(uint32_t i=0;i<n;++i)
            input[i]={updates[i].id,updates[i].kind,
              updates[i].offset,updates[i].length,updates[i].flags,
              updates[i].data};
          if(ldb_c65::coalesce(input.data(),n,merged)==
                 ldb_c65::Status::Safe &&
             merged.size()>=1 && merged.size()<n) {
            bool mapping=true;
            for(uint32_t i=0;i<merged.size();++i) {
              const auto& u=merged[i];
              IUnknown* owner=nullptr;
              for(uint32_t j=0;j<n;++j)
                if(updates[j].id==u.id && updates[j].kind==u.kind) {
                  owner=updates[j].hostLocal;break;
                }
              if(!owner || u.bytes.empty() ||
                 u.bytes.size()>ldb_c62::MaxSingleBytes) {
                mapping=false;break;
              }
              compact[i]={u.id,u.kind,u.offset,
                static_cast<uint32_t>(u.bytes.size()),u.flags,
                owner,u.bytes.data()};
            }
            if(mapping) {
              actual=compact.data();
              actualCount=static_cast<uint32_t>(merged.size());
            }
          }
        }
        if(c66Requested) {
          QueryPerformanceCounter(&c66MergeEnd);
          if(c66MergeEnd.QuadPart>=c66MergeStart.QuadPart)
            c66MergeQpcTicks+=static_cast<uint64_t>(
              c66MergeEnd.QuadPart-c66MergeStart.QuadPart);
        }
        std::array<ldb_c62::Result,ldb_c62::MaxUpdates> results{};
        uint32_t deviceExecuted=0;
        const auto status=receiver->submit(device,1u,actual,actualCount,
          results.data(),static_cast<uint32_t>(results.size()),
          &deviceExecuted);
        if(c66Requested) {
          QueryPerformanceCounter(&c66SubmitEnd);
          if(c66SubmitEnd.QuadPart>=c66MergeEnd.QuadPart)
            c66DxvkQpcTicks+=static_cast<uint64_t>(
              c66SubmitEnd.QuadPart-c66MergeEnd.QuadPart);
        }
        if(status!=ldb_c62::Status::Ok ||
           deviceExecuted!=actualCount) {
          // Fail closed even if partial DXVK writes occurred. In particular
          // do NOT retry merged records via legacy scalar D3D9 Lock/Unlock.
          *executed=deviceExecuted;
          return status==ldb_c62::Status::Ok ?
            ldb_c62::Status::PartialFailure:status;
        }
        for(uint32_t i=0;i<actualCount;++i) {
          if(results[i].id!=actual[i].id ||
             FAILED(static_cast<HRESULT>(results[i].hresult))) {
            *executed=deviceExecuted;
            return ldb_c62::Status::PartialFailure;
          }
        }
        // A successful compacted submission commits ALL original logical
        // Unlock records. C63's full batch acknowledgement needs n, not
        // the smaller count of actual DXVK buffer uploads.
        *executed=n;
        if(c66Requested) {
          c66OriginalWrites+=n;
          c66ActualWrites+=actualCount;
          for(uint32_t i=0;i<n;++i)c66OriginalBytes+=updates[i].length;
          for(uint32_t i=0;i<actualCount;++i)c66ActualBytes+=actual[i].length;
          if(actualCount<n) {
            ++c66MergedBatches;
            if(c66Proof && n==19 && actualCount==2) {
              Logger::info("C66_REAL_HOST_19_TO_2_V5_UPLOAD_PASS "
                "original=19 actual=2");
              static bool c66PreSeen=false,c66PostSeen=false;
              if(!gC55RealHostResetSeen.load(std::memory_order_acquire)
                    && !c66PreSeen) {
                c66PreSeen=true;
                Logger::info("C66_REAL_HOST_PRE_RESET_19_TO_2_V5_PASS");
              }
              if(gC55RealHostResetSeen.load(std::memory_order_acquire)
                    && !c66PostSeen) {
                c66PostSeen=true;
                Logger::info("C66_REAL_HOST_POST_RESET_19_TO_2_V5_PASS");
              }
            }
          }else ++c66FallbackBatches;
        }
        return ldb_c62::Status::Ok;
      });"""
    s=once(s,before,after)
    marker='  // Check if we exited the command processing loop unexpectedly while the bridge is still enabled'
    s=once(s,marker,
       """#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  if(c66Requested) {
    LARGE_INTEGER c66Frequency{};
    QueryPerformanceFrequency(&c66Frequency);
    const double msPerTick=c66Frequency.QuadPart>0 ?
      1000.0/static_cast<double>(c66Frequency.QuadPart):0.0;
    Logger::info("C66_REAL_HOST_MERGED_UPLOAD_SUMMARY original_writes="+
      std::to_string(c66OriginalWrites)+
      " actual_writes="+std::to_string(c66ActualWrites)+
      " merged_batches="+std::to_string(c66MergedBatches)+
      " fallback_batches="+std::to_string(c66FallbackBatches)+
      " original_bytes="+std::to_string(c66OriginalBytes)+
      " actual_bytes="+std::to_string(c66ActualBytes)+
      " merge_cpu_ms="+std::to_string(c66MergeQpcTicks*msPerTick)+
      " dxvk_submit_ms="+std::to_string(c66DxvkQpcTicks*msPerTick));
  }
#endif
"""+marker)
    server.write_text(s,encoding="utf-8",newline="\n")
    manifest[key]["after"]=hashlib.sha256(s.encode()).hexdigest()
    include=UTIL/"ipc_full/c65_discard_patch_coalescer.h"
    if include.exists():
        raise RuntimeError("C66 duplicate Host-only coalescer header")
    shutil.copyfile(SOURCE/"c65_discard_patch_coalescer.h",include)
    rel=include.relative_to(ROOT).as_posix()
    manifest[rel]={"before":hashlib.sha256(b"").hexdigest(),
                   "after":hashlib.sha256(include.read_bytes()).hexdigest()}
    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps(
      {key:manifest[key],rel:manifest[rel]},indent=2)+"\n",encoding="utf-8")
    print("C66_REAL_HOST_OPT_IN_19_TO_2_V5_COALESCER_OVERLAY_PASS",2)

if __name__=="__main__":
    do()
