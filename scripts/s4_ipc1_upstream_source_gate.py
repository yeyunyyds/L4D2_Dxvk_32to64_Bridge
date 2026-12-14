#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Independent S4 IPC1 source/provenance auditor. Never claims a successful game build."""
import argparse,hashlib,json,re
from pathlib import Path
SCHEMA="ldb.s4.ipc1.upstream-audit.v1"
UPSTREAM_SHA="9aa74f8dfad2188efbd0f717c64d9f8fa909787e"
BASELINE_SHA="939bf4f102d5339fca0360f2f55a7267a64e2091"
FILENAMES={
"util_ipcchannel.h":"462334e4ff77762bab0aaf8c5841a3191bae3821",
"util_atomiccircularqueue.h":"4be48dacb9e519919f7fe823e411584b656c52b5",
"util_blockingcircularqueue.h":"3ed228a9889d109c7d867830406cfdc79ed0c542",
"util_circularqueue.h":"e4a513ffb4c15e75cddcbeddaa5c3375474205c6",
"util_circularbuffer.h":"79310b6cf624e11fb6974999622a545280fe2dd4",
"util_bridgecommand.cpp":"a3bed63a88cbff78b5db8b7213b4373ea50bc8ec",
"util_bridgecommand.h":"a555f8cbb84d5b02e4c93b05b63ca6c50cd92f38"}
def blob(raw):
    return hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
def verify(upstream,compiled=None):
    entries={};good=True
    for name,expected in FILENAMES.items():
        p=upstream/"bridge/src/util"/name
        if not p.is_file():
            entries[name]={"expected_upstream_git_blob":expected,"observed_upstream_git_blob":None,
                           "upstream_exact":False,"compiled_git_blob":None,"compiled_exact":None}
            good=False;continue
        source=blob(p.read_bytes())
        equal=(source==expected);good=good and equal
        compiled_sha=None;compiled_exact=None
        if compiled is not None:
            target=compiled/name
            if target.is_file():
                compiled_sha=blob(target.read_bytes())
                compiled_exact=(compiled_sha==expected)
            else:compiled_exact=False
        entries[name]={"expected_upstream_git_blob":expected,"observed_upstream_git_blob":source,
                       "upstream_exact":equal,"compiled_git_blob":compiled_sha,
                       "compiled_exact":compiled_exact}
    prepared=(compiled is not None and all(v["compiled_exact"] is True for v in entries.values()))
    status=("SOURCE_DRIFT_REFUSE" if not good else
            "UPSTREAM_REFERENCE_VERIFIED_ONLY" if compiled is None else
            "ALL_SEVEN_COMPILED_FILES_BYTE_EXACT" if prepared else
            "PREPARED_INPUT_DIFFERENCE_NEEDS_DECLARED_ADAPTER_REVIEW")
    return {"schema":SCHEMA,"upstream_commit":UPSTREAM_SHA,"ldb_baseline_commit":BASELINE_SHA,
      "source_status":status,"all_upstream_blobs_exact":bool(good),
      "all_compiled_blobs_exact":bool(prepared),"entries":entries,
      "compiled_client32_and_host64_proven":False,
      "native_shortcut_disabled_proven":False,"official_dxvk261_matched_proven":False,
      "game_correctness_proven":False,"perf_fps_p99_eligible":False,
      "ipc1_outperforms_v138_proven":False}
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--upstream-root",required=True,type=Path)
    p.add_argument("--compiled-util-dir",type=Path)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    report=verify(a.upstream_root,a.compiled_util_dir)
    a.out.write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf8")
    print(report["source_status"])
    return 0 if report["all_upstream_blobs_exact"] else 2
if __name__=="__main__":raise SystemExit(main())
