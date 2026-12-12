#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""M78 S3 genuine x64 Host readout after M75 and after all Host overlays.

Original S3 DXVK hist/fence counters are read only at graceful Host exit.
No source/ABI/batch/replay changes. M75 route identity ties same-process
readout to actual observed x64 Host session. Fail closed on source drift.
"""
import hashlib
import json
from pathlib import Path
import shutil
from prepare_pscs_bridge_adapter import ROOT, UTIL

MANIFEST=ROOT/"work/pscs-native-hotpath/overlay-manifest.json"
SOURCE=ROOT/"experiments/ipc-3.0/dxvk-direct"
OUT=ROOT/"work/m78-s3-host"

def replace(s,old,new):
    n=s.count(old)
    if n!=1:
        raise RuntimeError("M78 S3 Host source lock failed, count="+str(n)+" "+old[:120])
    return s.replace(old,new,1)

def main():
    manifest=json.loads(MANIFEST.read_text(encoding="utf-8"))
    host=UTIL.parent/"server/main.cpp"
    key=host.relative_to(ROOT).as_posix()
    original=host.read_text(encoding="utf-8")
    if manifest.get(key,{}).get("after")!=hashlib.sha256(original.encode()).hexdigest():
        raise RuntimeError("M78 S3 Host refuses source other than prepared M75+C68")
    s=replace(original,
        '#include "ipc_full/m75_host_route_counters.h"',
        '#include "ipc_full/m75_host_route_counters.h"\n'
        '#include "ipc_full/m78_s3_host_readout.h"')
    anchor="""  Logger::info(std::string("M75_ROUTE_SESSION ") + gM75Routes.json(
    gUniqueIdentifier.toString(),GetCurrentProcessId(),gM75ExpandedSummary()));"""
    s=replace(s,anchor,anchor+"""
  // M78 original DXVK resource-size and GPU-fence evidence. Exactly one
  // query after the M75 shutdown snapshot. Missing exports stay null.
  // gM75Routes device token and session identity are NOT profile guesses.
  Logger::info(std::string("M78_S3_DXVK_SESSION ") +
    ldb_m78_s3::json(ghModule,gUniqueIdentifier.toString(),
                     GetCurrentProcessId(),gM75Routes.snapshot().device_token));""")
    host.write_text(s,encoding="utf-8",newline="\n")
    manifest[key]["after"]=hashlib.sha256(s.encode()).hexdigest()
    changes={key:manifest[key]}
    for name in ("m78_s3_host_readout.h","s3_dxvk_discard_throttle_probe.h",
                 "s3_dxvk_discard_size_bins.h"):
        dest=UTIL/"ipc_full"/name
        if dest.exists():raise RuntimeError("M78 S3 refuses replacing prior Host helper "+name)
        shutil.copyfile(SOURCE/name,dest)
        k=dest.relative_to(ROOT).as_posix()
        manifest[k]={"before":hashlib.sha256(b"").hexdigest(),
                     "after":hashlib.sha256(dest.read_bytes()).hexdigest()}
        changes[k]=manifest[k]
    MANIFEST.write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"overlay-manifest.json").write_text(json.dumps(changes,indent=2)+"\n",
                                              encoding="utf-8")
    print("M78_S3_HOST_ACTUAL_LOADED_DXVK_SNAPSHOT_AT_SINGLE_SHUTDOWN_SOURCE_PASS",
          len(changes))

if __name__=="__main__":main()
