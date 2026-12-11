#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""C68 isolated x64 Host in-place owned-arena optimization AFTER C66.
Preserves the x86 wire, default-off C63/C66, v5 ABI and no-scalar-replay rule.
"""
from pathlib import Path
import hashlib,json,shutil
from prepare_pscs_bridge_adapter import ROOT,UTIL,once

SOURCE=ROOT/"experiments/ipc-3.0/dxvk-direct"
MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
OUT=ROOT/"work/pscs-c68-host"

def do():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    server=UTIL.parent/"server/main.cpp"
    key=server.relative_to(ROOT).as_posix()
    original=server.read_text(encoding="utf-8")
    if manifest.get(key,{}).get("after")!=hashlib.sha256(
            original.encode()).hexdigest():
        raise RuntimeError("C68 refuses non-C66 pinned Host source")
    s=once(original,'#include "ipc_full/c65_discard_patch_coalescer.h"',
        '#include "ipc_full/c65_discard_patch_coalescer.h"\n'
        '#include "ipc_full/c68_host_owned_inplace.h"')
    s=once(s,"  uint64_t c66OriginalWrites=0,c66ActualWrites=0;",
        """  // Only the explicitly requested C63 + C66 Host path can use C68.
  // Every other mode preserves its existing allocated-copy behavior.
  const bool c68Requested=c66Requested && [] {
    char flag[4]{};
    return GetEnvironmentVariableA("LDB_C68_INPLACE_UPLOAD_V5",flag,
      sizeof(flag))==1 && flag[0]=='1';
  }();
  uint64_t c68AcceptedBatches=0,c68RejectedBatches=0;
  uint64_t c66OriginalWrites=0,c66ActualWrites=0;""")
    s=once(s,"const auto outcome=c63Pending.flush(",
        "const auto outcome=c63Pending.flushWithArena(")
    s=once(s,
        "[&](const ldb_c62::Update* updates,uint32_t n,uint32_t* executed) {",
        "[&](const ldb_c62::Update* updates,uint32_t n,uint32_t* executed,\n"
        "          uint8_t* ownedArena,size_t ownedBytes) {")
    s=once(s,
        "        if(c66Requested && n>1) {",
        """        // Strict two-phase preflight: no original payload is modified
        // until ALL ids, COM identity, bounds, flags and C63 arena
        // provenance are verified. The successful view points directly
        // into the already-owned C63 arena until synchronous v5 returns.
        bool c68Compacted=false;
        if(c68Requested && n>1) {
          uint32_t reduced=0;
          if(ldb_c68::coalesceOwned(updates,n,ownedArena,ownedBytes,
                                    compact,reduced)) {
            actual=compact.data();
            actualCount=reduced;
            c68Compacted=true;
          } else ++c68RejectedBatches;
        }
        if(!c68Compacted && c66Requested && n>1) {""")
    s=once(s,
        """        *executed=n;
        if(c66Requested) {""",
        """        *executed=n;
        if(c68Requested && c68Compacted) {
          ++c68AcceptedBatches;
          if(c66Proof && n==19 && actualCount==2) {
            Logger::info("C68_REAL_HOST_19_TO_2_INPLACE_V5_PASS");
            static bool c68PreSeen=false,c68PostSeen=false;
            if(!gC55RealHostResetSeen.load(std::memory_order_acquire)
                  && !c68PreSeen) {
              c68PreSeen=true;
              Logger::info("C68_REAL_HOST_PRE_RESET_INPLACE_V5_PASS");
            }
            if(gC55RealHostResetSeen.load(std::memory_order_acquire)
                  && !c68PostSeen) {
              c68PostSeen=true;
              Logger::info("C68_REAL_HOST_POST_RESET_INPLACE_V5_PASS");
            }
          }
        }
        if(c66Requested) {""")
    marker="  // Check if we exited the command processing loop unexpectedly while the bridge is still enabled"
    s=once(s,marker,
        """#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  if(c68Requested) {
    Logger::info("C68_REAL_HOST_INPLACE_UPLOAD_SUMMARY accepted_batches="+
      std::to_string(c68AcceptedBatches)+
      " rejected_batches="+std::to_string(c68RejectedBatches));
  }
#endif
"""+marker)
    server.write_text(s,encoding="utf-8",newline="\n")
    manifest[key]["after"]=hashlib.sha256(s.encode()).hexdigest()
    include=UTIL/"ipc_full/c68_host_owned_inplace.h"
    if include.exists():
        raise RuntimeError("C68 duplicate Host-only coalescer header")
    shutil.copyfile(SOURCE/"c68_host_owned_inplace.h",include)
    rel=include.relative_to(ROOT).as_posix()
    manifest[rel]={"before":hashlib.sha256(b"").hexdigest(),
                   "after":hashlib.sha256(include.read_bytes()).hexdigest()}
    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(
        json.dumps({key:manifest[key],rel:manifest[rel]},indent=2)+"\n",
        encoding="utf-8")
    print("C68_HOST_INPLACE_OWNED_ARENA_OPT_IN_OVERLAY_PASS")

if __name__=="__main__":
    do()
