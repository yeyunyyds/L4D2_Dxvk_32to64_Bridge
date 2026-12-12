#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fast strict S3 V5 metadata/size/full-pixel gate. No fake DXVK evidence."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"scripts"))
from run_s3_dxvk_discard_size_sweep import inspect, MIB

HASH="68af1b8b6b256d8f"
def fixture(size,fence=None):
    if fence is None:fence=3 if size==48 else 0
    fields=[
      ("enabled",1),("sweep_mib",size),("v5_before",16),("v5_after",17),
      ("discard_calls",4),("discard_buffer_bytes",4*size*MIB),
      ("throttle_calls",4),("soft_flush",4 if fence else 0),
      ("hard_flush",0),("fence_wait",fence),("peak_alloc",4*size*MIB+534),
      ("forced_flush_qpc",0),("fence_wait_qpc",fence*536),
      ("caller_qpc",1986),("frequency",10000000)]
    receipt="S3_REAL_DXVK_DISC_THROTTLE_RECEIPT "+" ".join(
      f"{key}={value}" for key,value in fields)+"\n"
    frames="".join(
      f"S3_REAL_DXVK_DYNAMIC_VB_IB_SINGLE_LOCK_PIXEL_PARITY_PASS "
      f"cycle={n} updates=19 colored=4753 hash={HASH}\n"
      for n in range(4))
    return receipt+frames+"S3_REAL_DXVK_DISCARD_SIZE_SWEEP_PIXEL_AND_COUNTERS_PASS\n"
def rejects(fn):
    try:fn()
    except RuntimeError:return
    raise AssertionError("S3 sweep parser accepted unsafe/invalid data")
def main():
    large=fixture(48)
    stats,frames=inspect(large,48,None)
    assert stats["fence_wait"]==3 and len(frames)==4
    assert stats["discard_buffer_bytes"]==4*48*MIB
    small=fixture(1)
    assert inspect(small,1,frames)[0]["fence_wait"]==0
    assert inspect(fixture(24),24,frames)[0]["discard_calls"]==4
    rejects(lambda:inspect("",48,None))
    rejects(lambda:inspect(large+large,48,None))
    rejects(lambda:inspect(large,16,None))
    rejects(lambda:inspect(large.replace("discard_calls=4","discard_calls=3"),48,None))
    rejects(lambda:inspect(large.replace("v5_after=17","v5_after=16"),48,None))
    rejects(lambda:inspect(large.replace("fence_wait=3","fence_wait=0"),48,None))
    rejects(lambda:inspect(large.replace("peak_alloc=201327126","peak_alloc=1"),48,None))
    rejects(lambda:inspect(large.replace("enabled=1","enabled=0"),48,None))
    rejects(lambda:inspect(large.replace("frequency=10000000","frequency=0"),48,None))
    rejects(lambda:inspect(large.replace("cycle=3","cycle=2"),48,None))
    rejects(lambda:inspect(large.replace(HASH,"0000000000000000"),48,frames))
    rejects(lambda:inspect(large.replace("colored=4753","colored=0"),48,None))
    rejects(lambda:inspect(large.replace(
        "S3_REAL_DXVK_DISCARD_SIZE_SWEEP_PIXEL_AND_COUNTERS_PASS",""),48,None))
    rejects(lambda:inspect(large.replace("soft_flush=4","soft_flush=5"),48,None))
    print("S3_SIZE_SWEEP_PARSER_17_POSITIVE_NEGATIVE_GATES_PASS")
if __name__=="__main__":main()
