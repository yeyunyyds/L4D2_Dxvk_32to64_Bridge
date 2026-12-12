#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Strict fail-closed synthetic-negative parser contract for real S3 mixed CI.

This is a MOCK ONLY for parser accuracy. It never substitutes a genuine
x64 DXVK process/pixels/real original COM/LockDevice execution.
"""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"scripts"))
from run_s3_dxvk_discard_mixed_bins import parsed, MIB

HASH="68af1b8b6b256d8f"
def receipt(enabled):
    values={
      "enabled":int(enabled),"writes":6,
      "bin4_calls":2 if enabled else 0,
      "bin6_calls":2 if enabled else 0,
      "bin7_calls":2 if enabled else 0,
      "bin4_bytes":16*MIB if enabled else 0,
      "bin6_bytes":48*MIB if enabled else 0,
      "bin7_bytes":96*MIB if enabled else 0,
      "bin4_fence":1 if enabled else 0,
      "bin6_fence":2 if enabled else 0,
      "bin7_fence":3 if enabled else 0,
      "original_fence":6 if enabled else 0,
      "attributed_fence":6 if enabled else 0,
      "original_qpc":180 if enabled else 0,
      "attributed_qpc":180 if enabled else 0
    }
    return ("S3_REAL_DXVK_MIXED_BIN_RECEIPT "+" ".join(
      k+"="+str(v) for k,v in values.items())+"\n"+ "".join(
      "S3_REAL_DXVK_DYNAMIC_VB_IB_SINGLE_LOCK_PIXEL_PARITY_PASS "
      f"cycle={i} updates=19 colored=4753 hash={HASH}\n" for i in range(4))+
      "S3_REAL_DXVK_INTERLEAVED_SIZE_MULTI_OBJECT_V5_FULL_PIXEL_PASS\n")
def reject(fn):
    try:fn()
    except RuntimeError:return
    raise AssertionError("S3 mixed size parser accepted malformed synthetic receipt")
def main():
    on=receipt(True)
    off=receipt(False)
    stats,images=parsed(on,True,None)
    assert stats["bin7_calls"]==2 and len(images)==4
    assert parsed(off,False,images)[0]["bin7_calls"]==0
    reject(lambda:parsed("",True))
    reject(lambda:parsed(on+on,True))
    reject(lambda:parsed(on,False))
    reject(lambda:parsed(off,True))
    reject(lambda:parsed(on.replace("writes=6","writes=5"),True))
    reject(lambda:parsed(on.replace("bin6_calls=2","bin6_calls=1"),True))
    reject(lambda:parsed(on.replace("bin7_bytes="+str(96*MIB),
                                    "bin7_bytes=360"),True))
    reject(lambda:parsed(on.replace("original_qpc=180","original_qpc=179"),True))
    reject(lambda:parsed(on.replace("original_fence=6","original_fence=5"),True))
    reject(lambda:parsed(on.replace("bin4_fence=1","bin4_fence=0"),True))
    reject(lambda:parsed(on.replace("cycle=3","cycle=2"),True))
    reject(lambda:parsed(on.replace(HASH,"0000000000000000"),True,images))
    reject(lambda:parsed(on.replace("colored=4753","colored=0"),True))
    reject(lambda:parsed(on.replace(
      "S3_REAL_DXVK_INTERLEAVED_SIZE_MULTI_OBJECT_V5_FULL_PIXEL_PASS",""),True))
    reject(lambda:parsed(on.replace("bin4_calls=2","unexpected=2"),True))
    print("S3_MIXED_SIZE_RECEIPT_PARSER_POSITIVE_NEGATIVE_CASES_PASS")
if __name__=="__main__":main()
