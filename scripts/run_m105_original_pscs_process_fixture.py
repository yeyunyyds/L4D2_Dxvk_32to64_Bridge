#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real Windows x86 Client DeviceBridge UID source -> x64 Host Queue reader."""
import hashlib
import json
import subprocess
import uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"work/ipc-full-native"
def main():
    guid=str(uuid.uuid4())
    paths=[OUT/"transport-host64.exe",OUT/"transport-client32.exe"]
    tasks=[]
    logs=[]
    for p in paths:
        if not p.is_file():raise RuntimeError("missing actual original Bridge process "+str(p))
    try:
        for p in paths:
            tasks.append(subprocess.Popen([str(p),guid],stdout=subprocess.PIPE,
                 stderr=subprocess.STDOUT,text=True))
        for p in tasks:logs.append(p.communicate(timeout=45)[0])
        print("\n".join(logs),flush=True)
        if any(p.returncode!=0 for p in tasks):
            raise RuntimeError("M105 original source process pair failed")
        assert "M105_ACTUAL_CLIENT32_SOURCE_UID_M101_ORIGINAL_POOL_FIFO_PASS" in logs[1]
        assert "M105_ACTUAL_HOST64_ORIGINAL_QUEUE_M101_UID_PROOF_PASS" in logs[0]
        out=dict(schema="ldb.ipc3.m105.original-client32-host64-real-queue.v1",
             status="actual_original_Pscs_queue_process_fixture",
             source_manifest=json.loads((OUT/"m105-original-production-fixture.json").read_text()),
             client_role="x86",host_role="x64",actual_original_uid_allocator=True,
             original_lease_pool=True,actual_original_fifo=True,
             game_device_rendered=False,original_host_DXVK_dispatch_wired=False,
             client_sha256=hashlib.sha256(paths[1].read_bytes()).hexdigest(),
             host_sha256=hashlib.sha256(paths[0].read_bytes()).hexdigest())
        (OUT/"m105-original-real-queue-result.json").write_text(
           json.dumps(out,indent=2)+"\n",encoding="utf-8")
        print("M105_REAL_ORIGINAL_PSCS_X86_SOURCE_UID_TO_X64_POOL_FIFO_PASS",
              flush=True)
    finally:
        for p in tasks:
            if p.poll() is None:p.kill()
            p.wait(timeout=10)
if __name__=="__main__":
    main()
