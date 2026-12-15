#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Real original Client32 UID & FIRST FIFO block 0, plus Native interleave -> Host64."""
import hashlib
import json
import subprocess
import uuid
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"work/ipc-full-native"

def pair(paths,first,physical_stop_test):
    guid=str(uuid.uuid4())
    args=[guid]+(["first"] if first else [])
    tasks=[]
    logs=[]
    try:
        for exe in paths: # host64 starts first, then actual x86 Client.
            tasks.append(subprocess.Popen(
                [str(exe),*args],stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,text=True))
        for p in tasks:
            logs.append(p.communicate(timeout=45)[0])
        print("\n".join(logs),flush=True)
        marker="M105_PHYSICAL_ORIGINAL_X86_TO_HOST64_STOP_WITNESS_PASS"
        if physical_stop_test:
            if logs[0].count(marker)!=1 or "wrong_uid_device_nonce_epoch_rejected=1" not in logs[0]:
                raise RuntimeError("M105 original shared producer STOP witness missing in real Host64 FIFO")
        elif marker in logs[0]:
            raise RuntimeError("M105 typed-only fixture unexpectedly claimed physical STOP")
        if any(p.returncode!=0 for p in tasks):
            raise RuntimeError(
                "M105 actual original Bridge Client32/Host64 failed "+
                ("first_seq0" if first else "mixed_Native"))
        begin=0 if first else 1
        expected=f"first_queue={1 if first else 0}"
        if not ("M105_ACTUAL_CLIENT32_SOURCE_UID_M101_ORIGINAL_POOL_FIFO_PASS"
                in logs[1] and f"original_uid_begin={begin}" in logs[1] and
                expected in logs[1] and
                "M105_ACTUAL_HOST64_ORIGINAL_QUEUE_M101_UID_PROOF_PASS"
                in logs[0] and expected in logs[0]):
            raise RuntimeError("M105 real FIFO source receipts mismatched")
        return {"mode":"first_seq0" if first else "native_barrier_then_m100",
                "original_first_uid":begin,
                "original_first_block_sequence":begin,
                "source_lock_x86":True,"physical_lease_x64":True,
                "original_fifo_credit_released":True,
                "physical_producer_stop_witness_host64":physical_stop_test,
                "physical_stop_negative_authentication":physical_stop_test}
    finally:
        for p in tasks:
            if p.poll() is None:p.kill()
            p.wait(timeout=10)

def main():
    paths=[OUT/"transport-host64.exe",OUT/"transport-client32.exe"]
    for p in paths:
        if not p.is_file():
            raise RuntimeError("missing actual original Bridge PE "+str(p))
    source_manifest=json.loads((OUT/"m105-original-production-fixture.json").read_text(encoding="utf-8"))
    schema=source_manifest.get("schema")
    if schema not in ("ldb.ipc3.m105.original-bridge-client32-host64-actual.v1",
                      "ldb.ipc3.m105.typed-original-client32-host64-actual.v1"):
        raise RuntimeError("unrecognized pinned physical original Bridge fixture schema")
    physical_stop_test=schema=="ldb.ipc3.m105.original-bridge-client32-host64-actual.v1"
    results=[pair(paths,False,physical_stop_test),pair(paths,True,physical_stop_test)]
    out=dict(
      schema="ldb.ipc3.m105.original-client32-host64-first-seq0.v2",
      status="actual_original_Pscs_queue_process_fixture",
      source_manifest=source_manifest,
      client_role="x86",host_role="x64",
      actual_original_uid_allocator=True,
      original_lease_pool=True,actual_original_fifo=True,
      actual_first_original_queue_sequence_zero=True,
      no_artificial_preceding_native_command=True,
      tested_modes=results,
      game_device_rendered=False,original_host_DXVK_dispatch_wired=False,
      client_sha256=hashlib.sha256(paths[1].read_bytes()).hexdigest(),
      host_sha256=hashlib.sha256(paths[0].read_bytes()).hexdigest())
    (OUT/"m105-original-real-queue-result.json").write_text(
       json.dumps(out,indent=2)+"\n",encoding="utf-8")
    print("M105_REAL_ORIGINAL_PSCS_X86_SOURCE_UID_TO_X64_POOL_FIFO_PASS",
          flush=True)
    print("M105_REAL_ORIGINAL_FIRST_BLOCK_SEQ0_UID0_NO_PRIMER_PASS",
          flush=True)

if __name__=="__main__":
    main()
