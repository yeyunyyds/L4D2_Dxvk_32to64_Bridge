#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate isolated C73 test by instrumenting the existing C62 real DXVK test.

The original C62 test source remains unchanged. The generated test exercises
the same real 4-cycle DXVK image test plus actual v5 cache-hit counts, and
requires rejected bounds/type/device cases to leave stats unchanged.
"""
from pathlib import Path
import argparse
import hashlib

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"tests/ipc-3.0/dxvk-direct/test_c62_real_buffer_upload.cpp"


def replace_exact(source,needle,replacement):
    if source.count(needle)!=1:
        raise RuntimeError("C73 C62 test source anchor drift: "+needle[:90])
    return source.replace(needle,replacement,1)


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--out",type=Path,required=True)
    args=ap.parse_args()
    original=SOURCE.read_text(encoding="utf-8")
    init='  auto query=reinterpret_cast<ldb_c62::Query>(\n'
    s=replace_exact(original,init,
        """  // C73 diagnostics are an independent additive export: v5 ABI unchanged.
  using ReadStats=uint32_t (__cdecl*)(uint64_t*,uint64_t*,uint64_t*);
  auto getStats=reinterpret_cast<ReadStats>(
      GetProcAddress(dll,"LdbDxvkC73GetPreflightStats"));
  require(getStats!=nullptr,"C73 actual DXVK stats export missing");
  uint64_t initialBatches=999,initialFull=999,initialHits=999;
  require(getStats(&initialBatches,&initialFull,&initialHits)==1 &&
          initialBatches==0 && initialFull==0 && initialHits==0,
          "C73 uninitialized or contaminated process counters");
""" + init)
    final='    std::puts("C62_REAL_DXVK_BUFFER_UPLOAD_BATCH_FOUR_LIFECYCLES_PASS");'
    s=replace_exact(original if False else s,final,
        """    uint64_t batches=0,checks=0,hits=0;
    require(getStats(&batches,&checks,&hits)==1,
            "C73 runtime stats read failed");
    // Each of the four real v5 batches has 19 updates and exactly
    // two different Host-owned VB/IB resources. Three invalid probes
    // per cycle must never count as a completed cached preflight.
    require(batches==4 && checks==8 && hits==68,
            "C73 real unique COM checks/cache hits or rejected-batch accounting");
    std::printf("C73_S2_REAL_DXVK_CACHE_COUNTS_PASS batches=%llu "
                "unique_checks=%llu cache_hits=%llu\\n",
                static_cast<unsigned long long>(batches),
                static_cast<unsigned long long>(checks),
                static_cast<unsigned long long>(hits));
""" + final)
    target=args.out.resolve()
    target.parent.mkdir(parents=True,exist_ok=True)
    target.write_text(s,encoding="utf-8",newline="\n")
    print("C73_S2_SOURCE_DERIVED_REAL_DXVK_TEST_PASS",
          hashlib.sha256(original.encode()).hexdigest(),
          hashlib.sha256(s.encode()).hexdigest())


if __name__=="__main__":
    main()
