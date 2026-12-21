#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Fast fail-closed receipt tests. MOCK input, never DXVK or game proof."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]/"scripts"))
from run_s3_dxvk261_native_staging import parse
HASH="68af1b8b6b256d8f"
BASE={
"enabled":1,"swvp":0,"behavior_flags":68,"vb_bytes":1048576,"writes":2,
"effective_discard":2,"logical_discard_bytes":2097152,
"staging_requests":0,"staging_requested_bytes":0,"wait_checks":0,
"wait_buffer":0,"wait_texture":0,"wait_other":0,"fence_wait":0,
"fence_qpc":0,"frequency":10000000,"colored":4753,"pixel_hash":HASH,
}
def fixture(**change):
    vals={**BASE,**change}
    return ("S3_REAL_DXVK261_PUBLIC_D3D9_RECEIPT "+" ".join(
        f"{k}={v}" for k,v in vals.items())+"\n"+
        "S3_REAL_DXVK261_PUBLIC_D3D9_FULL_PIXEL_PASS\n")
def reject(fn):
    try:fn()
    except RuntimeError:return
    raise AssertionError("S3 invalid official 2.6.1 original D3D9 receipt passed")
def main():
    a=fixture()
    ref=(int(HASH,16),4753)
    assert parse(a,True,True,False,ref)["effective_discard"]==2
    b=fixture(enabled=0,effective_discard=0,logical_discard_bytes=0)
    assert parse(b,False,True,False,ref)["staging_requests"]==0
    c=fixture(effective_discard=0,logical_discard_bytes=0,
              staging_requests=2,staging_requested_bytes=2097152,
              wait_checks=2,wait_buffer=2)
    assert parse(c,True,False,False,ref)["wait_buffer"]==2
    d=fixture(swvp=1,behavior_flags=36,effective_discard=0,
              logical_discard_bytes=0)
    assert parse(d,True,True,True,ref)["effective_discard"]==0
    reject(lambda:parse("",True,True,False))
    reject(lambda:parse(a+a,True,True,False))
    reject(lambda:parse(a.replace("writes=2","writes=3"),True,True,False))
    reject(lambda:parse(a.replace("enabled=1","enabled=0"),True,True,False))
    reject(lambda:parse(a.replace("behavior_flags=68","behavior_flags=32"),
                        True,True,False))
    reject(lambda:parse(a.replace("effective_discard=2","effective_discard=0"),
                        True,True,False))
    reject(lambda:parse(a.replace("logical_discard_bytes=2097152",
                                  "logical_discard_bytes=120"),True,True,False))
    reject(lambda:parse(a.replace("pixel_hash="+HASH,
                                  "pixel_hash=0000000000000000"),
                        True,True,False,ref))
    reject(lambda:parse(a.replace("frequency=10000000","frequency=0"),
                        True,True,False))
    reject(lambda:parse(a.replace("wait_checks=0","wait_checks=2"),
                        True,True,False))
    reject(lambda:parse(a.replace("colored=4753","colored=0"),
                        True,True,False))
    reject(lambda:parse(a.replace(
        "S3_REAL_DXVK261_PUBLIC_D3D9_FULL_PIXEL_PASS",""),True,True,False))
    reject(lambda:parse(a.replace("fence_wait=0","fence_wait=-1"),
                        True,True,False))
    reject(lambda:parse(a.replace("staging_requests=0","unknown=0"),
                        True,True,False))
    print("S3_OFFICIAL_DXVK261_PUBLIC_D3D9_PARSER_NEGATIVE_CASES_PASS")
if __name__=="__main__":main()
