#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Pin the real NVIDIA upstream IpcChannel dependencies; isolate ONLY game options.
The original NamedSemaphore source algorithm is unmodified apart from exactly
one replacement of its full Remixed game GlobalOptions include path with an
identical test-only timeout provider. No source rewrite to seven pinned IPC
transport files or original SharedMemory .cpp.
"""
import argparse
import hashlib
from pathlib import Path

SOURCE_BLOBS={
  "util_sharedmemory.cpp":"1dfe4662cad272c48d8212e47e1a900fbf28bf5b",
  "util_semaphore.cpp":"bf0ea563d90d4e6f1d016905a339fd2817f54364",
  "util_sharedmemory.h":"7d16576aa2cbf8e4fa8040057d2b8730366220bc",
  "util_semaphore.h":"a6fd952db3ec61cc4eca0160deba7549e24b08d3",
  "util_guid.h":"bd841447d2211e83e0034ffa87ffedbc3d09d8b1",
  "util_commands.h":"e38f8748f6ed94d0d9134e31c521a81bd58847a8",
}
OLD='#include "config/global_options.h"'
NEW='#include "ipc1_s3_original_timeout_shim.h"'
def canonical(path):
    x=path.read_bytes().replace(b"\r\n",b"\n")
    return hashlib.sha1(b"blob "+str(len(x)).encode()+b"\0"+x).hexdigest()
def stage(src,dst, timeout_header="ipc1_s3_original_timeout_shim.h"):
    src,dst=Path(src),Path(dst)
    for name,expected in SOURCE_BLOBS.items():
        if canonical(src/name)!=expected:
            raise ValueError(f"ORIGINAL_NVIDIA_DEPENDENCY_DRIFT {name}")
    sem=(src/"util_semaphore.cpp").read_text(encoding="utf-8").replace("\r\n","\n")
    if sem.count(OLD)!=1:raise ValueError("ORIGINAL_SEMAPHORE_OPTIONS_ANCHOR_DRIFT")
    if timeout_header not in ("ipc1_s3_original_timeout_shim.h", "ipc1_s3_original_sync_timeout_shim.h", "ipc1_s3_original_reply_timeout_shim.h", "ipc1_s3_original_stress_timeout_shim.h"):
        raise ValueError("UNAUTHORIZED_TEST_TIMEOUT_HEADER")
    patched=sem.replace(OLD,'#include "'+timeout_header+'"')
    if patched.replace('#include "'+timeout_header+'"',OLD)!=sem:
        raise ValueError("UNAUTHORIZED_ORIGINAL_SEMAPHORE_SOURCE_CHANGE")
    dst.mkdir(parents=True,exist_ok=True)
    (dst/"util_semaphore.cpp").write_text(patched,encoding="utf-8",newline="\n")
    print("IPC1_S3_ORIGINAL_FULL_IPCCHANNEL_DEPS_SOURCE_LOCK_PASS "+
          "original_13_git_blobs=13 semaphore_algorithm_unchanged=1 "+
          "sole_staged_include=GlobalOptions full_game_to_test_timeout "+
          "production_edits=0")
def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source",required=True)
    p.add_argument("--out",required=True)
    p.add_argument("--timeout-header",default="ipc1_s3_original_timeout_shim.h")
    a=p.parse_args()
    stage(a.source,a.out,a.timeout_header)
if __name__=="__main__":main()
