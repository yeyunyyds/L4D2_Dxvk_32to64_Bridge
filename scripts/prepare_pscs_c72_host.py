#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""S2 C72 isolated Host-only zero-copy adjacent NOOVERWRITE v5 upload overlay.

Runs AFTER the existing C63/C66/C68 overlays. The mode is mutually exclusive
with C66/C68 and requires explicit C63 enablement. It adds no x86 protocol,
new DXVK ABI, direct Client pointers, or main/release changes.
"""
from pathlib import Path
import hashlib
import json
import shutil

from prepare_pscs_bridge_adapter import ROOT, UTIL, once

SOURCE = ROOT / "experiments/ipc-3.0/dxvk-direct"
MANIFEST = ROOT / "work/pscs-native-hotpath/overlay-manifest.json"
OUT = ROOT / "work/pscs-c72-s2-host"


def do():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    server = UTIL.parent / "server/main.cpp"
    key = server.relative_to(ROOT).as_posix()
    original = server.read_text(encoding="utf-8")
    if manifest.get(key, {}).get("after") != hashlib.sha256(
        original.encode()
    ).hexdigest():
        raise RuntimeError("C72 refuses Host not pinned immediately after C68")

    s = once(
        original,
        '#include "ipc_full/c68_host_owned_inplace.h"',
        '#include "ipc_full/c68_host_owned_inplace.h"\n'
        '#include "ipc_full/c72_adjacent_nooverwrite_fusion.h"',
    )
    s = once(
        s,
        "  uint64_t c68AcceptedBatches=0,c68RejectedBatches=0;",
        """  // S2 C72: independent, exclusive, default-off genuine Host path.
  // C66/C68 run unchanged when selected, even if the C72 variable is set.
  const bool c72Requested=c63Requested && !c66Requested && [] {
    char flag[4]{};
    return GetEnvironmentVariableA("LDB_C72_ADJACENT_FUSE_V5",flag,
      sizeof(flag))==1 && flag[0]=='1';
  }();
  uint64_t c72OriginalWrites=0,c72ActualWrites=0;
  uint64_t c72OriginalBytes=0,c72ActualBytes=0;
  uint64_t c72MergedBatches=0,c72FallbackBatches=0;
  uint64_t c68AcceptedBatches=0,c68RejectedBatches=0;""",
    )
    s = once(
        s,
        "        if(!c68Compacted && c66Requested && n>1) {",
        """        // C72 is only used if the original C66/C68 modes are OFF.
        // The two-phase preflight never writes to borrowed or Host bytes.
        bool c72Compacted=false;
        if(c72Requested && n>1) {
          uint32_t fusedCount=0;
          const auto fusion=ldb_c72::fuseAdjacent(
            updates,n,ownedArena,ownedBytes,compact,fusedCount);
          if(fusion==ldb_c72::Status::Fused) {
            actual=compact.data();
            actualCount=fusedCount;
            c72Compacted=true;
          }
        }
        if(!c68Compacted && !c72Compacted && c66Requested && n>1) {""",
    )
    s = once(
        s,
        """        *executed=n;
        if(c68Requested && c68Compacted) {""",
        """        *executed=n;
        if(c72Requested) {
          c72OriginalWrites+=n;
          c72ActualWrites+=actualCount;
          for(uint32_t i=0;i<n;++i)c72OriginalBytes+=updates[i].length;
          for(uint32_t i=0;i<actualCount;++i)
            c72ActualBytes+=actual[i].length;
          if(c72Compacted) {
            ++c72MergedBatches;
            static bool c72PreSeen=false,c72PostSeen=false;
            if(!gC55RealHostResetSeen.load(std::memory_order_acquire)
                  && !c72PreSeen) {
              c72PreSeen=true;
              Logger::info("C72_S2_REAL_HOST_PRE_RESET_ADJACENT_V5_PASS");
            }
            if(gC55RealHostResetSeen.load(std::memory_order_acquire)
                  && !c72PostSeen) {
              c72PostSeen=true;
              Logger::info("C72_S2_REAL_HOST_POST_RESET_ADJACENT_V5_PASS");
            }
          } else ++c72FallbackBatches;
        }
        if(c68Requested && c68Compacted) {""",
    )
    marker = "  // Check if we exited the command processing loop unexpectedly while the bridge is still enabled"
    s = once(
        s,
        marker,
        """#if defined(_WIN64) && defined(LDB_PSCS_C46_HOST_DIRECT)
  if(c72Requested) {
    Logger::info("C72_S2_REAL_HOST_FUSION_SUMMARY original_writes="+
      std::to_string(c72OriginalWrites)+
      " actual_writes="+std::to_string(c72ActualWrites)+
      " original_bytes="+std::to_string(c72OriginalBytes)+
      " actual_bytes="+std::to_string(c72ActualBytes)+
      " merged_batches="+std::to_string(c72MergedBatches)+
      " fallback_batches="+std::to_string(c72FallbackBatches));
  }
#endif
""" + marker,
    )
    server.write_text(s, encoding="utf-8", newline="\n")
    manifest[key]["after"] = hashlib.sha256(s.encode()).hexdigest()
    include = UTIL / "ipc_full/c72_adjacent_nooverwrite_fusion.h"
    if include.exists():
        raise RuntimeError("C72 duplicate Host-only fusion header")
    shutil.copyfile(
        SOURCE / "c72_adjacent_nooverwrite_fusion.h", include
    )
    rel = include.relative_to(ROOT).as_posix()
    manifest[rel] = {
        "before": hashlib.sha256(b"").hexdigest(),
        "after": hashlib.sha256(include.read_bytes()).hexdigest(),
    }
    MANIFEST.write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "overlay-manifest.json").write_text(
        json.dumps({key: manifest[key], rel: manifest[rel]}, indent=2)
        + "\n", encoding="utf-8"
    )
    print("C72_S2_REAL_HOST_OPTIONAL_SPAN_FUSION_OVERLAY_PASS")


if __name__ == "__main__":
    do()
